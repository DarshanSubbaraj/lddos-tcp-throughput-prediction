"""
Train on prepared whole-condition splits; tune checkpoints and ridge on validation.
Primary output: results_summary_conditions.csv, with treatment-target forecasts
reported separately. Each run contributes its MAE/RMSE; conditions are then equally
weighted. Average these run errors over seeds before bootstrapping conditions.
Report seed variability separately. This is not a prediction ensemble.
Legacy ALL_RUNS rows in results_long.csv now use equal CONDITION weights.
Pooled window R2 and pattern/burst breakdowns are descriptive.
Shuffled-label diagnostics are smoke checks and cannot certify absence of leakage.
"""
import argparse, json, os, platform, random, time
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset

from models import MODELS, build
from preprocess import sha256_file
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")


def parse_args(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True, help="folder written by preprocess.py")
    p.add_argument("--out", required=True)
    p.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--batch", type=int, default=256)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--wd", type=float, default=1e-4)
    p.add_argument("--patience", type=int, default=6, help="early stopping; use 999 to disable")
    p.add_argument("--seeds", type=int, nargs="+", default=[0], help="several seeds -> mean/sd")
    p.add_argument("--max_train", type=int, default=0, help="subsample train windows (debug)")
    p.add_argument("--n_boot", type=int, default=2000)
    p.add_argument("--leak_test", action="store_true", help="also train on shuffled labels")
    p.add_argument("--leak_only", action="store_true", help="run only the leak test")
    p.add_argument("--resume", action="store_true", help="continue an interrupted matching experiment")
    return p.parse_args(argv)


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.use_deterministic_algorithms(True)


# ------------------------------------------------------------------ metrics
def metrics(y, p):
    err = p - y
    ss_res, ss_tot = float((err ** 2).sum()), float(((y - y.mean()) ** 2).sum())
    return dict(MAE=float(np.abs(err).mean()), RMSE=float(np.sqrt((err ** 2).mean())),
                R2=1 - ss_res / ss_tot if ss_tot > 0 else float("nan"), n=int(len(y)))


def per_run_table(y, p, D):
    df = pd.DataFrame({"run": D["run_test"], "cond": D["cond_test"], "pat": D["pat_test"],
                       "ae": np.abs(p - y), "se": (p - y) ** 2})
    out = df.groupby("run", sort=False).agg(
        cond=("cond", "first"), pat=("pat", "first"), n=("ae", "size"),
        MAE=("ae", "mean"), mse=("se", "mean")).reset_index()
    out["RMSE"] = np.sqrt(out.pop("mse"))
    return out


def cluster_boot(per_run, col, n_boot, seed):
    """Equal-condition mean of per-run errors; resample whole conditions."""
    values = per_run.groupby("cond", sort=True)[col].mean().to_numpy(float)
    if len(values) < 2:
        return float(values.mean()), float("nan"), float("nan")
    idx = np.random.RandomState(seed).randint(0, len(values), size=(n_boot, len(values)))
    boots = values[idx].mean(axis=1)
    return float(values.mean()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def eval_rows(name, seed, n_params, train_s, y, p, D, n_boot):
    rows = [dict(model=name, seed=seed, group="ALL_WINDOWS", params=n_params,
                 train_s=train_s, **metrics(y, p))]
    pr = per_run_table(y, p, D)
    r = dict(model=name, seed=seed, group="ALL_RUNS", params=n_params, train_s=np.nan, n=len(pr))
    for col in ("MAE", "RMSE"):
        m, lo, hi = cluster_boot(pr, col, n_boot, seed)
        r[col], r[f"{col}_lo"], r[f"{col}_hi"] = m, lo, hi
    rows.append(r)
    for grp_name, key in (("pattern", "pat_test"), ("burst_target", "burst_test"), ("treatment_target", "treatment_test")):
        for g in np.unique(D[key]):
            m = D[key] == g
            rows.append(dict(model=name, seed=seed, group=f"{grp_name}={g}", params=n_params,
                             train_s=np.nan, **metrics(y[m], p[m])))
    for value, label in ((0, "PRE_TREATMENT"), (1, "TREATMENT")):
        mask = D["treatment_test"] == value
        if not mask.any():
            continue
        subset = {k: v[mask] for k, v in D.items() if k.endswith("_test")}
        period_pr = per_run_table(y[mask], p[mask], subset)
        row = dict(model=name, seed=seed, group=label, params=n_params, n=len(period_pr), train_s=np.nan)
        for col in ("MAE", "RMSE"):
            row[col], row[col + "_lo"], row[col + "_hi"] = cluster_boot(period_pr, col, n_boot, seed)
        rows.append(row)
    return rows, pr


# ------------------------------------------------------------------ baselines
def ridge_baseline(D, meta):
    """Ridge on the flattened scaled window; penalty chosen on VALIDATION."""
    Xtr = D["X_train"]
    n, d = len(Xtr), Xtr.shape[1] * Xtr.shape[2] + 1
    XtX, Xty = np.zeros((d, d)), np.zeros(d)
    for i in range(0, n, 50000):
        xb = Xtr[i:i + 50000].reshape(len(Xtr[i:i + 50000]), -1).astype(np.float64)
        xb = np.hstack([xb, np.ones((len(xb), 1))])
        XtX += xb.T @ xb
        Xty += xb.T @ D["y_train"][i:i + 50000].astype(np.float64)

    def pred(X, w):
        return X.reshape(len(X), -1).astype(np.float32) @ w[:-1].astype(np.float32) + np.float32(w[-1])

    best = None
    for lam in (1e-2, 1.0, 1e2, 1e4):
        reg = lam * np.eye(d)
        reg[-1, -1] = 0.0
        w = np.linalg.solve(XtX + reg, Xty)
        rmse = float(np.sqrt(((pred(D["X_val"], w) - D["y_val"]) ** 2).mean()))
        if best is None or rmse < best[0]:
            best = (rmse, lam, w)
    _, lam, w = best
    return pred(D["X_test"], w) * meta["y_std"] + meta["y_mean"], lam


# ------------------------------------------------------------------ neural training
@torch.no_grad()
def predict(model, X, device, batch=1024):
    model.eval()
    out = []
    for i in range(0, len(X), batch):
        xb = torch.from_numpy(X[i:i + batch]).to(device)
        out.append(model(xb).float().cpu().numpy())
    return np.concatenate(out)


def train_one(name, D, meta, args, seed, device, shuffle_labels=False, epochs=None):
    set_seed(seed)
    n_epochs = epochs or args.epochs
    n_feat = D["X_train"].shape[-1]
    model = build(name, n_feat).to(device)
    n_params = sum(p.numel() for p in model.parameters())

    rng = np.random.RandomState(seed)
    Xtr, ytr, yva = D["X_train"], D["y_train"], D["y_val"]
    if args.max_train and len(Xtr) > args.max_train:
        sel = rng.choice(len(Xtr), args.max_train, replace=False)
        Xtr, ytr = Xtr[sel], ytr[sel]
    if shuffle_labels:                                   # leak test: destroy the X -> y link
        ytr, yva = rng.permutation(ytr), rng.permutation(yva)
    loader = DataLoader(TensorDataset(torch.from_numpy(Xtr), torch.from_numpy(np.ascontiguousarray(ytr))),
                        batch_size=args.batch, shuffle=True, drop_last=False)

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.wd)
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, factor=0.5, patience=2)
    loss_fn = nn.SmoothL1Loss()
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler(enabled=use_amp)

    best, best_state, bad, history = float("inf"), None, 0, []
    t0 = time.time()
    for ep in range(1, n_epochs + 1):
        model.train()
        tot, nb = 0.0, 0
        for xb, yb in loader:
            xb, yb = xb.to(device), yb.to(device)
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device.type, enabled=use_amp):
                loss = loss_fn(model(xb), yb)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt); scaler.update()
            tot += loss.item(); nb += 1
        pv = predict(model, D["X_val"], device)
        val = float(F.smooth_l1_loss(torch.from_numpy(pv), torch.from_numpy(np.ascontiguousarray(yva))))
        if not np.isfinite(val) or not np.isfinite(tot):
            raise RuntimeError("Nonfinite training/validation loss; no valid result is produced")
        sched.step(val)
        history.append(dict(epoch=ep, train=tot / max(1, nb), val=val, lr=opt.param_groups[0]["lr"]))
        print(f"  [{name} s{seed}] ep {ep:02d} train {tot / max(1, nb):.4f} val {val:.4f}")
        if val < best - 1e-5:
            best, bad = val, 0
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= args.patience:
                print("  early stop"); break
    if best_state is None:
        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    tag = f"{name}{'_SHUFFLED' if shuffle_labels else ''}_s{seed}"
    torch.save(best_state, os.path.join(args.out, f"ckpt_{tag}.pt"))
    pd.DataFrame(history).to_csv(os.path.join(args.out, f"history_{tag}.csv"), index=False)

    p = predict(model, D["X_test"], device) * meta["y_std"] + meta["y_mean"]
    rows, pr = eval_rows(name, seed, n_params, time.time() - t0, D["yraw_test"], p, D, args.n_boot)
    np.savez_compressed(os.path.join(args.out, f"predictions_{tag}.npz"), prediction=p)
    return rows, pr, tag


def main(argv=None):
    args = parse_args(argv)
    occupied = os.path.exists(args.out) and bool(os.listdir(args.out))
    if occupied and not args.resume:
        raise SystemExit("Results folder is not empty; pass --resume only for this exact experiment")
    os.makedirs(args.out, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("device:", device)

    D = dict(np.load(os.path.join(args.data, "dataset.npz"), allow_pickle=False))
    meta = json.load(open(os.path.join(args.data, "meta.json")))
    if sha256_file(os.path.join(args.data, "dataset.npz")) != meta["dataset_sha256"]:
        raise SystemExit("Prepared dataset hash mismatch")
    if sha256_file(os.path.join(args.data, "run_splits.csv")) != meta["split_sha256"]:
        raise SystemExit("Split manifest hash mismatch")
    for need in ("X_val", "X_test"):
        if need not in D:
            raise SystemExit(f"{need} missing: split is empty, rerun preprocess")
    print({k: v.shape for k, v in D.items() if k.startswith("X_")})
    print(f"features {meta['features']} | window {meta['window_s']:.2f}s | "
          f"horizon {meta['horizon_s']:.2f}s | split {meta['split_mode']} | data {meta['data_source']}")
    if "synthetic" in [str(s).lower() for s in meta["data_source"]]:
        print("*" * 70, "\n* SYNTHETIC DATA: pipeline debugging only. Do NOT report these numbers.\n" + "*" * 70)

    config_path = os.path.join(args.out, "run_config.json")
    model_sha = sha256_file(os.path.join(os.path.dirname(__file__), "models.py"))
    config = dict(args=vars(args), meta=meta, script_sha256=sha256_file(__file__),
                  models_sha256=model_sha, numpy=np.__version__, pandas=pd.__version__,
                  deterministic=True, torch=torch.__version__, python=platform.python_version(),
                  device=str(device), gpu=torch.cuda.get_device_name(0) if device.type == "cuda" else None)
    if occupied:
        results_path = os.path.join(args.out, "results_long.csv")
        if not os.path.isfile(config_path) or not os.path.isfile(results_path):
            raise SystemExit("Cannot resume: run_config.json or results_long.csv is missing")
        previous = json.load(open(config_path))
        if previous["meta"].get("dataset_sha256") != meta.get("dataset_sha256"):
            raise SystemExit("Cannot resume: prepared dataset changed")
        for key in ("models", "epochs", "batch", "lr", "wd", "patience", "seeds", "max_train"):
            if previous["args"].get(key) != vars(args).get(key):
                raise SystemExit(f"Cannot resume: argument changed: {key}")
        if previous.get("models_sha256") != model_sha:
            raise SystemExit("Cannot resume: model implementation changed")
        print("RESUME verified: dataset, model, hyperparameters and seeds match", flush=True)
    else:
        with open(config_path, "w") as f:
            json.dump(config, f, indent=2)

    y = D["yraw_test"]
    if occupied:
        rows = pd.read_csv(os.path.join(args.out, "results_long.csv")).to_dict("records")
        print(f"Loaded {len(rows)} completed metric rows", flush=True)
    else:
        rows = []
    tables = {}

    def completed(name, seed):
        frame = pd.DataFrame(rows)
        have_rows = len(frame) and ((frame["model"] == name) & (frame["seed"] == seed)).any()
        paths = [f"predictions_{name}_s{seed}.npz", f"per_run_{name}_s{seed}.csv"]
        if name in MODELS:
            paths += [f"ckpt_{name}_s{seed}.pt", f"history_{name}_s{seed}.csv"]
        return bool(have_rows) and all(os.path.isfile(os.path.join(args.out, p)) for p in paths)

    def add(name, seed, n_params, train_s, p):
        np.savez_compressed(os.path.join(args.out, f"predictions_{name}_s{seed}.npz"), prediction=p)
        r, pr = eval_rows(name, seed, n_params, train_s, y, p, D, args.n_boot)
        rows.extend(r)
        pr.to_csv(os.path.join(args.out, f"per_run_{name}_s{seed}.csv"), index=False)

    for name, prediction in (("persistence", D["last_test"]),
                             (f"moving_avg{meta['ma_k']}", D["ma_test"])):
        if completed(name, 0):
            print(f"SKIP completed {name}", flush=True)
        else:
            add(name, 0, 0, 0.0, prediction)
    if completed("ridge", 0):
        print("SKIP completed ridge", flush=True)
    else:
        p_ridge, lam = ridge_baseline(D, meta)
        add("ridge", 0, int(np.prod(D["X_train"].shape[1:])) + 1, 0.0, p_ridge)
        print(f"ridge done (lambda {lam:g} chosen on validation)", flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(args.out, "results_long.csv"), index=False)

    if args.leak_test or args.leak_only:
        name = args.models[0]
        print(f"== LEAK TEST: {name} on SHUFFLED labels")
        r, _, _ = train_one(name, D, meta, args, 0, device, shuffle_labels=True, epochs=min(5, args.epochs))
        for row in r:
            row["model"] = f"{name}_SHUFFLED"
        r2 = [row for row in r if row["group"] == "ALL_WINDOWS"][0]["R2"]
        verdict = "No positive shuffled-label signal; not proof of no leakage" if r2 < 0.05 else "INVESTIGATE positive shuffled-label signal"
        print(f"LEAK TEST test R2 = {r2:.4f}  -> {verdict}")
        rows += r
        if args.leak_only:
            pd.DataFrame(rows).to_csv(os.path.join(args.out, "results_long.csv"), index=False)
            return

    for name in args.models:
        for seed in args.seeds:
            if completed(name, seed):
                print(f"SKIP completed {name} seed {seed}", flush=True)
                continue
            print(f"== {name} seed {seed}", flush=True)
            r, pr, tag = train_one(name, D, meta, args, seed, device)
            rows += r
            pr.to_csv(os.path.join(args.out, f"per_run_{tag}.csv"), index=False)
            pd.DataFrame(rows).to_csv(os.path.join(args.out, "results_long.csv"), index=False)

    df = pd.DataFrame(rows)
    df = df[~df["model"].str.endswith("_SHUFFLED")]
    multi = len(args.seeds) > 1
    w = df[df.group == "ALL_WINDOWS"].groupby("model")[["MAE", "RMSE", "R2", "params"]].agg(
        ["mean", "std"] if multi else ["mean"])
    w.to_csv(os.path.join(args.out, "results_summary_windows.csv"))
    summarize_predictions(args, D, meta)
    inventory = {}
    for filename in sorted(os.listdir(args.out)):
        path = os.path.join(args.out, filename)
        if os.path.isfile(path):
            inventory[filename] = sha256_file(path)
    with open(os.path.join(args.out, "artifact_hashes.json"), "w") as f:
        json.dump(inventory, f, indent=2)
    print("Completed. Primary: results_summary_conditions.csv; seed SD is reported separately.")


def summarize_predictions(args, D, meta):
    """Average per-run errors over fitted seeds BEFORE condition bootstrap.
    This estimates mean single-fit performance, not an ensemble's error.
    CIs describe condition variability conditional on these training seeds.
    """
    y = D["yraw_test"]
    output, condition_rows = [], []
    names = ["persistence", f"moving_avg{meta['ma_k']}", "ridge", *args.models]
    for name in names:
        seeds = args.seeds if name in MODELS else [0]
        predictions = [np.load(os.path.join(args.out, f"predictions_{name}_s{s}.npz"))["prediction"] for s in seeds]
        for period, mask in (("ALL", np.ones(len(y), bool)), ("TREATMENT", D["treatment_test"] == 1),
                             ("PRE_TREATMENT", D["treatment_test"] == 0)):
            if not mask.any():
                continue
            subset = {k: v[mask] for k, v in D.items() if k.endswith("_test")}
            tables = [per_run_table(y[mask], pred[mask], subset) for pred in predictions]
            averaged = pd.concat(tables).groupby(["run", "cond"], as_index=False)[["MAE", "RMSE"]].mean()
            row = dict(model=name, period=period, n_runs=len(averaged),
                       n_conditions=averaged.cond.nunique(), n_seeds=len(seeds))
            for col in ("MAE", "RMSE"):
                row[col], row[col + "_lo"], row[col + "_hi"] = cluster_boot(averaged, col, args.n_boot, 2026)
                seed_values = [q.groupby("cond")[col].mean().mean() for q in tables]
                row[col + "_seed_sd"] = float(np.std(seed_values, ddof=1)) if len(seeds) > 1 else np.nan
            output.append(row)
            by_condition = averaged.groupby("cond", as_index=False)[["MAE", "RMSE"]].mean()
            by_condition["model"], by_condition["period"] = name, period
            condition_rows.append(by_condition)
    summary = pd.DataFrame(output)
    summary.to_csv(os.path.join(args.out, "results_summary_conditions.csv"), index=False)
    pd.concat(condition_rows).to_csv(os.path.join(args.out, "condition_errors.csv"), index=False)
    print(summary.round(4).to_string(index=False))



if __name__ == "__main__":
    main()
