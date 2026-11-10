from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import random

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from .config import load_config
from .metrics import regression_metrics
from .model import TCNBiLSTM, torch
from .preprocessing import TrainOnlyStandardizer
from .reporting import evidence_manifest, write_json_atomic
from .schema import validate_frame
from .sequences import build_sequences
from .split import grouped_stratified_split


def set_determinism(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)


def _load_csvs(paths: list[str | Path]) -> pd.DataFrame:
    if not paths:
        raise ValueError("At least one canonical CSV is required")
    return pd.concat((pd.read_csv(path) for path in paths), ignore_index=True)


def _predict(model, loader, device) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    predictions, targets, positions = [], [], []
    model.eval()
    with torch.no_grad():
        for x, y, pos in loader:
            predictions.append(model(x.to(device)).cpu().numpy())
            targets.append(y.numpy())
            positions.append(pos.numpy())
    return np.concatenate(predictions), np.concatenate(targets), np.concatenate(positions)


def train_forecaster(
    *,
    config_path: str | Path,
    data_paths: list[str | Path],
    output_dir: str | Path,
    epochs: int = 100,
    patience: int = 12,
    batch_size: int = 256,
) -> dict:
    config = load_config(config_path)
    seed = int(config.raw["master_seed"])
    set_determinism(seed)
    data = _load_csvs(data_paths)
    issues = validate_frame(data, config.sample_interval_s)
    blocking = [asdict(issue) for issue in issues if issue.severity in {"fatal", "error"}]
    if blocking:
        raise ValueError(f"Canonical data failed validation: {json.dumps(blocking, indent=2)}")

    split_cfg = config.raw["split"]
    group_key = str(split_cfg["group_key"])
    stratify_key = str(split_cfg["stratify_key"])
    manifest = grouped_stratified_split(
        data[[group_key, stratify_key]],
        seed=seed,
        train_fraction=float(split_cfg["train_fraction"]),
        validation_fraction=float(split_cfg["validation_fraction"]),
        group_key=group_key,
        stratify_key=stratify_key,
    )
    feature_columns = tuple(config.raw["forecast"]["features"])
    target_column = str(config.raw["forecast"]["target"])
    raw = {}
    scaled = {}
    for name, ids in (("train", manifest.train), ("validation", manifest.validation), ("test", manifest.test)):
        raw[name] = data[data["run_id"].astype(str).isin(ids)].copy()

    standardizer = TrainOnlyStandardizer(feature_columns, target_column).fit(raw["train"])
    scaled["train"] = standardizer.transform(raw["train"])
    scaled["validation"] = standardizer.transform(raw["validation"], require_unseen_runs=True)
    scaled["test"] = standardizer.transform(raw["test"], require_unseen_runs=True)

    batches = {
        name: build_sequences(
            frame,
            feature_columns=feature_columns,
            target_column=target_column,
            history_steps=config.history_steps,
            horizon_steps=config.horizon_steps,
        )
        for name, frame in scaled.items()
    }
    if any(batch.y.size == 0 for batch in batches.values()):
        raise ValueError("Every split must produce at least one sequence")

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    split_payload = {name: list(getattr(manifest, name)) for name in ("train", "validation", "test")}
    write_json_atomic(split_payload, output / "split_manifest.json")
    write_json_atomic({
        "feature_mean": standardizer.feature_scaler.mean_.tolist(),
        "feature_scale": standardizer.feature_scaler.scale_.tolist(),
        "target_mean": standardizer.target_scaler.mean_.tolist(),
        "target_scale": standardizer.target_scaler.scale_.tolist(),
    }, output / "scaler.json")
    write_json_atomic(
        evidence_manifest(
            config_path=config_path, data_files=data_paths, seed=seed, root=Path(__file__).parents[2]
        ),
        output / "evidence_manifest.json",
    )

    from torch.utils.data import DataLoader, TensorDataset

    loaders = {}
    for name, batch in batches.items():
        dataset = TensorDataset(
            torch.from_numpy(batch.x), torch.from_numpy(batch.y), torch.arange(batch.y.size)
        )
        generator = torch.Generator().manual_seed(seed)
        loaders[name] = DataLoader(
            dataset, batch_size=batch_size, shuffle=name == "train", generator=generator
        )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = TCNBiLSTM(input_features=len(feature_columns)).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    criterion = torch.nn.MSELoss()
    best_loss = float("inf")
    best_state = None
    stale = 0
    history = []
    for epoch in range(1, epochs + 1):
        model.train()
        train_losses = []
        for x, y, _ in loaders["train"]:
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(x.to(device)), y.to(device))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            train_losses.append(float(loss.detach().cpu()))
        validation_pred, validation_y, _ = _predict(model, loaders["validation"], device)
        validation_loss = float(np.mean((validation_pred - validation_y) ** 2))
        history.append({
            "epoch": epoch,
            "train_mse_scaled": float(np.mean(train_losses)),
            "validation_mse_scaled": validation_loss,
        })
        if validation_loss < best_loss - 1e-8:
            best_loss = validation_loss
            best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
            stale = 0
            torch.save({
                "epoch": epoch,
                "state_dict": best_state,
                "optimizer_state_dict": optimizer.state_dict(),
                "features": feature_columns,
                "best_validation_mse_scaled": best_loss,
                "history": history,
                "seed": seed,
            }, output / "best_checkpoint.pt")
        else:
            stale += 1
            if stale >= patience:
                break
    if best_state is None:
        raise RuntimeError("Training produced no checkpoint")
    model.load_state_dict(best_state)

    torch.save({"state_dict": best_state, "features": feature_columns}, output / "model.pt")

    throughput_feature = feature_columns.index(target_column)
    ridge = Ridge(alpha=1.0).fit(
        batches["train"].x.reshape(batches["train"].x.shape[0], -1), batches["train"].y
    )
    results = {
        "history": history,
        "best_validation_mse_scaled": best_loss,
        "metrics": {},
        "metric_unit": "Mbit/s except MAPE (%) and R2 (unitless)",
    }
    for name in ("validation", "test"):
        prediction, truth, _ = _predict(model, loaders[name], device)
        prediction = standardizer.inverse_target(prediction)
        truth = standardizer.inverse_target(truth)
        persistence_scaled = batches[name].x[:, -1, throughput_feature]
        mean_scaled = batches[name].x[:, :, throughput_feature].mean(axis=1)
        ridge_scaled = ridge.predict(batches[name].x.reshape(batches[name].x.shape[0], -1))
        baseline_predictions = {
            "persistence": standardizer.inverse_target(persistence_scaled),
            "historical_mean": standardizer.inverse_target(mean_scaled),
            "ridge": standardizer.inverse_target(ridge_scaled),
        }
        results["metrics"][name] = {
            "tcn_bilstm": regression_metrics(truth, prediction),
            **{key: regression_metrics(truth, value) for key, value in baseline_predictions.items()},
        }
        predictions = pd.DataFrame({
            "run_id": batches[name].run_ids,
            "target_sample_index": batches[name].target_indices,
            "truth_mbps": truth,
            "prediction_mbps": prediction,
            "persistence_mbps": baseline_predictions["persistence"],
            "historical_mean_mbps": baseline_predictions["historical_mean"],
            "ridge_mbps": baseline_predictions["ridge"],
        })
        predictions.to_csv(output / f"{name}_predictions.csv", index=False)

    results["evidence"] = evidence_manifest(
        config_path=config_path, data_files=data_paths, seed=seed, root=Path(__file__).parents[2]
    )
    write_json_atomic(results, output / "results.json")
    return results

