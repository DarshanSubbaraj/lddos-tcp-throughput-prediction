"""Validate and merge the three-account main-protocol training outputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd


EARLY = ["cnn", "lstm", "bilstm", "tcn", "cnn_bilstm"]
BASELINES = ["persistence", "moving_avg8", "ridge"]
SEEDS = [0, 1, 2, 3, 4]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_source(path):
    required = ["run_config.json", "results_long.csv"]
    missing = [name for name in required if not (path / name).is_file()]
    if missing:
        raise RuntimeError(f"{path}: missing {missing}")
    return json.loads((path / "run_config.json").read_text()), pd.read_csv(path / "results_long.csv")


def validate_model(path, table, model, seeds, n_predictions):
    primary = table[(table.model == model) & (table.group == "ALL_WINDOWS")]
    observed = sorted(primary.seed.astype(int).tolist())
    if observed != seeds:
        raise RuntimeError(f"{path}: {model} seeds {observed}, expected {seeds}")
    for seed in seeds:
        names = [f"predictions_{model}_s{seed}.npz", f"per_run_{model}_s{seed}.csv"]
        if model not in BASELINES:
            names += [f"ckpt_{model}_s{seed}.pt", f"history_{model}_s{seed}.csv"]
        for name in names:
            artifact = path / name
            if not artifact.is_file() or artifact.stat().st_size == 0:
                raise RuntimeError(f"Missing/empty artifact: {artifact}")
        prediction = np.load(path / f"predictions_{model}_s{seed}.npz")["prediction"]
        if prediction.shape != (n_predictions,) or not np.isfinite(prediction).all():
            raise RuntimeError(f"Invalid predictions: {model} seed {seed}")


def copy_model(source, destination, model, seeds):
    for seed in seeds:
        for prefix, suffix in (("predictions", ".npz"), ("per_run", ".csv"),
                               ("ckpt", ".pt"), ("history", ".csv")):
            path = source / f"{prefix}_{model}_s{seed}{suffix}"
            if path.is_file():
                shutil.copy2(path, destination / path.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--account-a", default="results_main")
    parser.add_argument("--account-b", default="worker_account2_tcn_hybrids_main")
    parser.add_argument("--account-c", default="worker_accountC_attention_main")
    parser.add_argument("--output", default="results_main_merged")
    args = parser.parse_args()

    experiment = Path(args.experiment).resolve()
    paths = {
        "A": experiment / args.account_a,
        "B": experiment / args.account_b,
        "C": experiment / args.account_c,
    }
    output = experiment / args.output
    if output.exists():
        raise RuntimeError(f"Refusing to overwrite existing merge: {output}")

    configs, tables = {}, {}
    for label, path in paths.items():
        configs[label], tables[label] = load_source(path)

    expected_dataset = configs["A"]["meta"]["dataset_sha256"]
    expected_model_code = configs["A"]["models_sha256"]
    comparable = ("epochs", "batch", "lr", "wd", "patience", "seeds", "max_train")
    for label in ("B", "C"):
        if configs[label]["meta"].get("dataset_sha256") != expected_dataset:
            raise RuntimeError(f"Account {label}: dataset hash mismatch")
        if configs[label].get("models_sha256") != expected_model_code:
            raise RuntimeError(f"Account {label}: model-code hash mismatch")
        for key in comparable:
            if configs[label]["args"].get(key) != configs["A"]["args"].get(key):
                raise RuntimeError(f"Account {label}: hyperparameter mismatch: {key}")

    dataset = np.load(experiment / "prep_main" / "dataset.npz", allow_pickle=False)
    n_predictions = len(dataset["yraw_test"])
    dataset.close()

    for model in BASELINES:
        validate_model(paths["A"], tables["A"], model, [0], n_predictions)
    for model in EARLY:
        validate_model(paths["A"], tables["A"], model, SEEDS, n_predictions)
    validate_model(paths["B"], tables["B"], "tcn_bilstm", SEEDS, n_predictions)
    validate_model(paths["C"], tables["C"], "tcn_bilstm_attention", SEEDS, n_predictions)

    shutil.copytree(paths["A"], output)
    copy_model(paths["B"], output, "tcn_bilstm", SEEDS)
    copy_model(paths["C"], output, "tcn_bilstm_attention", SEEDS)

    selected = [tables["A"][tables["A"].model.isin(BASELINES + EARLY)],
                tables["B"][tables["B"].model == "tcn_bilstm"],
                tables["C"][tables["C"].model == "tcn_bilstm_attention"]]
    merged = pd.concat(selected, ignore_index=True)
    keys = ["model", "seed", "group"]
    duplicates = merged.duplicated(keys, keep=False)
    if duplicates.any():
        raise RuntimeError("Duplicate metric rows:\n" + merged.loc[duplicates, keys].to_string(index=False))
    merged.to_csv(output / "results_long.csv", index=False)

    config = configs["A"]
    config["args"]["out"] = str(output)
    (output / "run_config.json").write_text(json.dumps(config, indent=2))
    manifest = {
        "sources": {label: str(path) for label, path in paths.items()},
        "source_results_sha256": {
            label: sha256(path / "results_long.csv") for label, path in paths.items()
        },
        "dataset_sha256": expected_dataset,
        "models_sha256": expected_model_code,
        "assignments": {"A": BASELINES + EARLY, "B": ["tcn_bilstm"],
                        "C": ["tcn_bilstm_attention"]},
    }
    (output / "parallel_merge_manifest.json").write_text(json.dumps(manifest, indent=2))

    train = experiment / "train.py"
    if "--resume" not in train.read_text():
        raise RuntimeError("Experiment train.py does not support verified resume/finalization")
    a = config["args"]
    command = [sys.executable, "-u", str(train), "--data", str(experiment / "prep_main"),
               "--out", str(output), "--models", *a["models"], "--epochs", str(a["epochs"]),
               "--batch", str(a["batch"]), "--lr", str(a["lr"]), "--wd", str(a["wd"]),
               "--patience", str(a["patience"]), "--seeds", *map(str, a["seeds"]),
               "--max_train", str(a["max_train"]), "--n_boot", str(a["n_boot"]), "--resume"]
    environment = os.environ.copy()
    environment["PYTHONUNBUFFERED"] = "1"
    completed = subprocess.run(command, cwd=experiment, env=environment)
    if completed.returncode:
        raise RuntimeError("Merged-summary finalization failed; source folders remain unchanged")
    for name in ("results_summary_conditions.csv", "results_summary_windows.csv",
                 "condition_errors.csv", "artifact_hashes.json"):
        if not (output / name).is_file():
            raise RuntimeError(f"Finalization did not create {name}")
    print(f"MERGE COMPLETE: {output}")


if __name__ == "__main__":
    main()
