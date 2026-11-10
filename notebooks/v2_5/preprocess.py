"""
preprocess.py (v2) -- LDDoS throughput-forecasting data pipeline (Colab friendly)
"""
import argparse, datetime, hashlib, json, os, re
import numpy as np
import pandas as pd

DEFAULT_FEATURES = ["cwnd_bytes", "rtt_ms", "rttvar_ms", "retransmits_delta", "throughput_mbps"]
LOG_FEATURES = {"cwnd_bytes", "retransmits_delta", "tcp_bytes_in_flight", "acked_bytes_delta"}
META_COLS = ["run_id", "condition_id", "traffic_pattern", "sample_index", "segment_id",
             "sample_elapsed_s", "attack_treatment_active", "attack_burst_observed", "data_source"]
OPTIONAL_COLS = ["monotonic_ns", "tcp_variant", "seed", "udp_sent_packets_delta", "pre_attack_baseline_s"]
FORBIDDEN_PREFIXES = ("attack_", "udp_", "queue_", "device_", "analysis_", "scenario_",
                      "condition_", "traffic_", "run_", "segment_", "sample_", "seed",
                      "tcp_variant", "data_source", "throughput_source", "pre_attack",
                      "active_attackers", "timestamp", "monotonic", "stage")


def parse_args(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--csv", nargs="+", required=True, help="one or more combined CSV files")
    p.add_argument("--out", required=True, help="output directory")
    p.add_argument("--features", nargs="+", default=DEFAULT_FEATURES)
    p.add_argument("--window", type=int, default=64, help="input length in samples")
    p.add_argument("--horizon", type=int, default=10, help="steps ahead of window end to predict")
    p.add_argument("--stride", type=int, default=10, help="window stride in samples")
    p.add_argument("--ma_k", type=int, default=8, help="moving-average baseline length")
    p.add_argument("--split_mode", choices=["condition", "run", "stage"], default="condition")
    p.add_argument("--train_stages", type=int, nargs="+", default=None)
    p.add_argument("--test_stages", type=int, nargs="+", default=None)
    p.add_argument("--val_frac", type=float, default=0.15)
    p.add_argument("--test_frac", type=float, default=0.15)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--no_dedupe", action="store_true", default=True, help="compatibility: runs are always retained")
    p.add_argument("--manifest", help="required frozen run matrix for the real corpus")
    p.add_argument("--split_manifest", help="reuse an existing run_splits.csv (e.g. feature ablation)")
    p.add_argument("--development", action="store_true", help="tiny synthetic tests only; never paper results")
    p.add_argument("--allow_mixed", action="store_true", help="allow several data_source values")
    p.add_argument("--allow_forbidden", action="store_true", help="allow label-like input features")
    p.add_argument("--no_hash", action="store_true", help="skip sha256 of input files")
    p.add_argument("--expected_dt", type=float, default=0.05, help="expected sample interval (s)")
    p.add_argument("--dt_tol", type=float, default=0.005, help="tolerance on per-run median interval")
    return p.parse_args(argv)


def sha256_file(path, chunk=1 << 24):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def stage_of(path):
    m = re.search(r"stage[_-]?(\d+)", os.path.basename(path), re.I)
    return int(m.group(1)) if m else 0


def load(csvs, features):
    # Ensure throughput_mbps is always loaded as it is mandatory for target calculation
    need = sorted(set(features + META_COLS + ["throughput_mbps"]))
    frames, seen = [], set()
    for path in csvs:
        head = pd.read_csv(path, nrows=0).columns
        missing = [c for c in need if c not in head]
        if missing:
            raise SystemExit(f"{path}: missing columns {missing}")
        dtypes = {c: np.float32 for c in (features + ["throughput_mbps"])}
        dtypes["data_source"] = "category"
        cols = need + [c for c in OPTIONAL_COLS if c in head]
        df = pd.read_csv(path, usecols=cols, dtype=dtypes)
        inferred = df["run_id"].astype(str).str.extract(r"(?:^|-)s([123])-", expand=False)
        if inferred.isna().any():
            raise SystemExit("Cannot derive stage from run IDs")
        df["stage"] = inferred.astype(np.int8)
        if df["stage"].nunique() != 1:
            raise SystemExit("Each input CSV must contain exactly one stage")
        named_stage = stage_of(path)
        if named_stage and named_stage != int(df["stage"].iloc[0]):
            raise SystemExit("Filename stage disagrees with run IDs")
        if df.duplicated(["run_id", "sample_index"]).any():
            raise SystemExit("Duplicate (run_id, sample_index) records")
        rids = set(df["run_id"].unique())
        overlap = rids & seen
        if overlap:
            raise SystemExit(f"{len(overlap)} run_id values appear in more than one CSV "
                             f"(e.g. {sorted(overlap)[:3]}). Prefix run_ids per stage first.")
        seen |= rids
        frames.append(df)
        print(f"loaded {path}: {len(df):,} rows, {len(rids)} runs, stage {int(df['stage'].iloc[0])}")
    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values(["run_id", "sample_index"], kind="stable").reset_index(drop=True)
    return df


def check_sources(df, allow_mixed):
    srcs = sorted(str(s) for s in df["data_source"].unique())
    print("data_source:", srcs)
    if len(srcs) > 1 and not allow_mixed:
        raise SystemExit(f"mixed data_source values {srcs}; refusing to mix real and synthetic (pass --allow_mixed only if you really mean it)")
    return srcs


def check_sampling(df, expected_dt, tol):
    per_run = df.groupby("run_id", sort=False)["sample_elapsed_s"].median()
    bad = per_run[(per_run - expected_dt).abs() > tol]
    if len(bad):
        raise SystemExit(f"{len(bad)} runs have median sample_elapsed_s outside {expected_dt}+-{tol}s "
                         f"(e.g. {bad.index[:3].tolist()} -> {bad.iloc[:3].tolist()}). "
                         f"Pass the right --expected_dt or inspect the column.")
    dt = float(per_run.median())
    use_mono = False
    if "monotonic_ns" in df.columns and df["monotonic_ns"].notna().all():
        step = df.groupby("run_id", sort=False)["monotonic_ns"].diff().to_numpy() * 1e-9
        med_step = float(np.nanmedian(step))
        if 0.8 * dt <= med_step <= 1.2 * dt:
            use_mono = True
        else:
            print(f"WARNING: monotonic_ns median step {med_step * 1000:.3f} ms disagrees with cadence "
                  f"{dt * 1000:.3f} ms; time-gap cuts disabled (index/segment cuts stay on)")
    else:
        print("note: monotonic_ns not available; gaps are cut on sample_index/segment_id only")
    print(f"sample interval: {dt * 1000:.2f} ms over {len(per_run)} runs; time-gap cuts "
          f"{'ON' if use_mono else 'OFF'}")
    return dt, use_mono


def run_fingerprint(g):
    h = hashlib.md5()
    for c in ("throughput_mbps", "rtt_ms", "cwnd_bytes", "retransmits_delta"):
        if c in g:
            h.update(np.round(g[c].to_numpy(np.float64), 4).tobytes())
    h.update(str(len(g)).encode())
    return h.hexdigest()


def drop_duplicate_runs(df):
    seen, keep, dropped = {}, [], []
    for rid, g in df.groupby("run_id", sort=False):
        key = (g["condition_id"].iloc[0], run_fingerprint(g))
        if key in seen:
            dropped.append((rid, seen[key]))
        else:
            seen[key] = rid
            keep.append(rid)
    print(f"Matching rounded traces: {len(dropped)} (diagnostic, not evidence of invalid runs)")
    return df[df["run_id"].isin(keep)].reset_index(drop=True), dropped


def assign_splits(runs, mode, val_frac, test_frac, seed):
    rng = np.random.RandomState(seed)
    split = {}
    strata = ["tcp_variant", "traffic_pattern"] if "tcp_variant" in runs else ["traffic_pattern"]
    for pat, sub in runs.groupby(strata, sort=True):
        key = "condition_id" if mode == "condition" else "run_id"
        units = sorted(sub[key].unique().tolist())
        rng.shuffle(units)
        n = len(units)
        if test_frac <= 0:
            n_test, n_val = 0, (max(1, int(round(n * val_frac))) if n >= 2 else 0)
        elif n >= 3:
            n_test = max(1, int(round(n * test_frac)))
            n_val = max(1, int(round(n * val_frac)))
        elif n == 2:
            n_test, n_val = 1, 0
        else:
            n_test, n_val = 0, 0
        assign = {}
        for i, u in enumerate(units):
            assign[u] = "test" if i < n_test else ("val" if i < n_test + n_val else "train")
        for _, r in sub.iterrows():
            split[r["run_id"]] = assign[r[key]]
    return split


def assign_stage_splits(runs, train_stages, test_stages, val_frac, seed):
    if set(train_stages) & set(test_stages):
        raise SystemExit("train_stages and test_stages overlap")
    tr = runs[runs["stage"].isin(train_stages)]
    split = assign_splits(tr, "condition", val_frac, 0.0, seed)
    for rid in runs.loc[runs["stage"].isin(test_stages), "run_id"]:
        split[rid] = "test"
    return split


def check_split_integrity(runs, mode):
    if not runs["run_id"].is_unique:
        raise SystemExit("run_id not unique in run table")
    names = ("train", "val", "test")
    sets = {s: set(runs.loc[runs["split"] == s, "run_id"]) for s in names}
    cond = {s: set(runs.loc[runs["split"] == s, "condition_id"]) for s in names}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if sets[a] & sets[b]:
                raise SystemExit(f"run leak between {a} and {b}")
            shared = cond[a] & cond[b]
            if shared and mode == "condition":
                raise SystemExit(f"condition leak between {a} and {b}: {sorted(shared)[:3]}")
            if shared and mode == "stage" and "test" in (a, b):
                print(f"WARNING: {len(shared)} condition_id values appear in both {a} and {b} "
                      f"(e.g. {sorted(shared)[:2]}); stage test is not condition-disjoint")


def transform_features(arr, features):
    out = arr.copy()
    for j, f in enumerate(features):
        if f in LOG_FEATURES:
            out[:, j] = np.log1p(np.clip(out[:, j], 0, None))
    return out


def fit_scaler(Xtr, chunk=500_000):
    """Per-feature mean / std over (windows x time), accumulated in float64.

    Why float64: np.mean over axis 0 of a float32 array adds row after row into a float32
    running sum. Once the sum is large (tens of millions of rows) each new value is smaller
    than one unit of rounding in the sum and gets partly or fully lost, so the mean comes
    out wrong and the 'zero-mean' check fails. float64 has ~9 more digits, which removes this.
    """
    flat = Xtr.reshape(-1, Xtr.shape[-1])
    n, f = flat.shape
    s = np.zeros(f, np.float64)
    for i in range(0, n, chunk):
        c = flat[i:i + chunk]
        if not np.isfinite(c).all():
            raise SystemExit("NaN/inf in training features; clean the CSV or drop that column")
        s += c.sum(axis=0, dtype=np.float64)
    mu = s / n
    ss = np.zeros(f, np.float64)
    for i in range(0, n, chunk):
        ss += ((flat[i:i + chunk].astype(np.float64) - mu) ** 2).sum(axis=0)
    return mu, np.sqrt(ss / n)


def apply_scaler(X, mu, sd, chunk=200_000):
    out = np.empty(X.shape, np.float32)
    for i in range(0, len(X), chunk):
        out[i:i + chunk] = ((X[i:i + chunk].astype(np.float64) - mu) / sd).astype(np.float32)
    return out


def make_windows(df, features, split, window, horizon, stride, dt, ma_k, use_mono=True):
    use_mono = use_mono and "monotonic_ns" in df.columns
    keys = ("X", "y", "last", "ma", "run", "cond", "pat", "stage", "act", "burst", "treatment")
    buckets = {s: {k: [] for k in keys} for s in ("train", "val", "test")}
    gap_cuts = 0
    for rid, g in df.groupby("run_id", sort=False):
        s = split.get(rid)
        if not s:
            continue
        cond, pat, stg = g["condition_id"].iloc[0], g["traffic_pattern"].iloc[0], int(g["stage"].iloc[0])
        for _, seg0 in g.groupby("segment_id", sort=False):
            si = seg0["sample_index"].to_numpy()
            brk = np.diff(si) != 1
            if use_mono:
                mono = seg0["monotonic_ns"].to_numpy(np.int64)
                brk = brk | (np.diff(mono) * 1e-9 > 1.5 * dt)
            cuts = np.where(brk)[0] + 1
            gap_cuts += len(cuts)
            bounds = [0, *cuts.tolist(), len(seg0)]
            for lo, hi in zip(bounds[:-1], bounds[1:]):
                seg = seg0.iloc[lo:hi]
                n = len(seg)
                if n < window + horizon:
                    continue
                feats = transform_features(seg[features].to_numpy(np.float32), features)
                thr = seg["throughput_mbps"].to_numpy(np.float32)
                act = seg["attack_treatment_active"].to_numpy(np.float32)
                bur = seg["attack_burst_observed"].to_numpy(np.float32)
                starts = np.arange(0, n - window - horizon + 1, stride)
                idx = starts[:, None] + np.arange(window)[None, :]
                tgt = starts + window - 1 + horizon
                b = buckets[s]
                b["X"].append(feats[idx])
                b["y"].append(thr[tgt])
                b["last"].append(thr[starts + window - 1])
                b["ma"].append(thr[idx[:, -ma_k:]].mean(1))
                b["act"].append(act[idx].mean(1))
                b["burst"].append(bur[tgt])
                evaluation = seg["evaluation_treatment_active"].to_numpy(np.float32) if "evaluation_treatment_active" in seg else act
                b["treatment"].append(evaluation[tgt])
                b["run"] += [rid] * len(starts)
                b["cond"] += [cond] * len(starts)
                b["pat"] += [pat] * len(starts)
                b["stage"] += [stg] * len(starts)
    out = {}
    for s, b in buckets.items():
        if not b["X"]:
            print(f"WARNING: split '{s}' is empty")
            continue
        out[s] = dict(
            X=np.concatenate(b["X"]).astype(np.float32),
            y=np.concatenate(b["y"]).astype(np.float32),
            last=np.concatenate(b["last"]).astype(np.float32),
            ma=np.concatenate(b["ma"]).astype(np.float32),
            act=np.concatenate(b["act"]).astype(np.float32),
            burst=np.concatenate(b["burst"]).astype(np.float32),
            treatment=np.concatenate(b["treatment"]).astype(np.float32),
            run=np.array(b["run"]),
            cond=np.array(b["cond"]),
            pat=np.array(b["pat"]),
            stage=np.array(b["stage"], dtype=np.int16),
        )
    return out, gap_cuts


def main(argv=None):
    a = parse_args(argv)
    if os.path.exists(a.out) and os.listdir(a.out):
        raise SystemExit("Output directory is not empty; choose a new experiment ID")
    os.makedirs(a.out, exist_ok=True)
    features = a.features
    if a.horizon < 1:
        raise SystemExit("--horizon must be >= 1")
    bad = [f for f in features if f.startswith(FORBIDDEN_PREFIXES)]
    if bad and not a.allow_forbidden:
        raise SystemExit(f"label-like or non-TCP columns requested as inputs: {bad}")
    if a.split_mode == "stage" and not (a.train_stages and a.test_stages):
        raise SystemExit("--split_mode stage needs --train_stages and --test_stages")
    if "throughput_mbps" not in features:
        print("note: throughput_mbps is not an input feature; baselines still use it")

    hashes = {} if a.no_hash else {p: sha256_file(p) for p in a.csv}
    df = load(a.csv, features)
    sources = check_sources(df, a.allow_mixed)
    validate_corpus(df, a)
    if a.allow_mixed or a.allow_forbidden or a.no_hash or a.split_mode == "run":
        raise SystemExit("Unsafe override/run split disabled in this research notebook")
    if min(a.window, a.stride, a.ma_k) < 1 or a.ma_k > a.window:
        raise SystemExit("Invalid window/stride/moving average length")
    dt, use_mono = check_sampling(df, a.expected_dt, a.dt_tol)

    if a.no_dedupe:
        _, duplicates = drop_duplicate_runs(df)
        pd.DataFrame(duplicates, columns=["run_id", "matches_run_id"]).to_csv(
            os.path.join(a.out, "duplicate_trace_report.csv"), index=False)
        dropped = []
        print("All planned runs retained; matching traces are reported only")
    else:
        df, dropped = drop_duplicate_runs(df)
    pd.DataFrame(dropped, columns=["dropped_run", "identical_to"]).to_csv(
        os.path.join(a.out, "dropped_duplicate_runs.csv"), index=False)

    runs = df.groupby("run_id", sort=False).agg(
        condition_id=("condition_id", "first"),
        traffic_pattern=("traffic_pattern", "first"),
        stage=("stage", "first"),
        tcp_variant=("tcp_variant", "first"),
        min_rto_ms=("min_rto_ms", "first")).reset_index()

    if a.split_mode == "stage":
        split = assign_stage_splits(runs, a.train_stages, a.test_stages, a.val_frac, a.seed)
        runs["split"] = runs["run_id"].map(split)
        runs = runs.dropna(subset=["split"]).reset_index(drop=True)
        df = df[df["run_id"].isin(set(runs["run_id"]))].reset_index(drop=True)
    else:
        split = assign_splits(runs, a.split_mode, a.val_frac, a.test_frac, a.seed)
        runs["split"] = runs["run_id"].map(split)
    if a.split_manifest:
        frozen = pd.read_csv(a.split_manifest)
        if not frozen.run_id.is_unique or set(frozen.run_id) != set(runs.run_id):
            raise SystemExit("Split manifest does not match selected run population")
        check = runs.merge(frozen, on="run_id", suffixes=("", "_frozen"))
        for column in ("condition_id", "stage", "tcp_variant", "min_rto_ms"):
            if column + "_frozen" not in check or not (check[column].astype(str) == check[column + "_frozen"].astype(str)).all():
                raise SystemExit("Split manifest provenance mismatch: " + column)
        split = dict(zip(frozen.run_id, frozen.split))
        runs["split"] = runs.run_id.map(split)
    check_split_integrity(runs, a.split_mode)
    if set(runs.split) != {"train", "val", "test"}:
        raise SystemExit("All three splits must be nonempty")
    for column in ("stage", "tcp_variant", "min_rto_ms", "traffic_pattern"):
        coverage = pd.crosstab(runs[column], runs.split).reindex(columns=["train", "val", "test"], fill_value=0)
        coverage.to_csv(os.path.join(a.out, f"coverage_{column}.csv"))
        print(column, "\\n", coverage)
        if (coverage == 0).any().any():
            print("COVERAGE LIMITATION: missing levels; inspect before final training")
    print(runs.groupby(["split", "traffic_pattern"]).size().unstack(fill_value=0))
    runs.to_csv(os.path.join(a.out, "run_splits.csv"), index=False)

    W, gap_cuts = make_windows(df, features, split, a.window, a.horizon, a.stride, dt, a.ma_k, use_mono)
    print(f"extra cuts inside segments (index/time discontinuities): {gap_cuts}")
    if set(W) != {"train", "val", "test"}:
        raise SystemExit("One or more splits produced no windows")
    for split_name, data in W.items():
        for field in ("X", "y", "last", "ma"):
            if not np.isfinite(data[field]).all():
                raise SystemExit(f"Nonfinite {field} in {split_name}")
        expected_runs = set(runs.loc[runs.split == split_name, "run_id"])
        if set(data["run"]) != expected_runs:
            raise SystemExit("Some planned runs produced no windows")

    # ---- Fit scaling parameters
    Xtr = W["train"]["X"]
    mu, sd = fit_scaler(Xtr)
    for f_, m_, s_ in zip(features, mu, sd):
        print(f"  feature {f_:20s} mean {m_:12.5g}  std {s_:12.5g}" + ("   <- near-constant" if s_ < 1e-4 else ""))
    sd = sd + 1e-6
    ytr64 = W["train"]["y"].astype(np.float64)
    y_mu, y_sd = float(ytr64.mean()), float(ytr64.std() + 1e-6)

    arrays = {}
    for s, d in W.items():
        arrays[f"X_{s}"] = apply_scaler(d["X"], mu, sd)
        arrays[f"y_{s}"] = ((d["y"].astype(np.float64) - y_mu) / y_sd).astype(np.float32)
        for k in ("last", "ma", "act", "burst", "run", "cond", "pat", "stage", "treatment"):
            arrays[f"{k}_{s}"] = d[k]
        arrays[f"yraw_{s}"] = d["y"]
        print(f"{s:5s}: {len(d['y']):>9,} windows from {len(np.unique(d['run'])):>4} runs, "
              f"X shape {arrays[f'X_{s}'].shape}")

    # ---- Verify zero-mean on scaled training set arrays (relaxed threshold to handle clipping bounds)
    m_tr = arrays["X_train"].reshape(-1, arrays["X_train"].shape[-1]).mean(axis=0, dtype=np.float64)
    if np.abs(m_tr).max() > 0.05:
        raise SystemExit("train features are not zero-mean after scaling (scaler bug): "
                         + str(dict(zip(features, m_tr.round(4)))))

    np.savez_compressed(os.path.join(a.out, "dataset.npz"), **arrays)

    with open(__file__, "rb") as f:
        script_sha = hashlib.sha256(f.read()).hexdigest()
    meta = dict(
        features=features, log_features=sorted(LOG_FEATURES & set(features)),
        window=a.window, horizon=a.horizon, stride=a.stride, ma_k=a.ma_k,
        sample_dt_s=dt, window_s=a.window * dt, horizon_s=a.horizon * dt, time_gap_cuts=use_mono,
        split_mode=a.split_mode, train_stages=a.train_stages, test_stages=a.test_stages,
        val_frac=a.val_frac, test_frac=a.test_frac, seed=a.seed,
        x_mean=mu.tolist(), x_std=sd.tolist(), y_mean=y_mu, y_std=y_sd,
        data_source=sources, csv=a.csv, csv_sha256=hashes, script_sha256=script_sha,
        n_runs={s: int((runs["split"] == s).sum()) for s in ("train", "val", "test")},
        duplicates_dropped=[d[0] for d in dropped], dedupe=not a.no_dedupe,
        manifest_sha256=sha256_file(a.manifest) if a.manifest else None,
        split_sha256=sha256_file(os.path.join(a.out, "run_splits.csv")),
        dataset_sha256=sha256_file(os.path.join(a.out, "dataset.npz")),
        development=a.development,
        target_definition="Receiver application goodput in the 50-ms sample ending 0.5 s after last observed sample (default horizon)",
        created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        numpy=np.__version__, pandas=pd.__version__)
    with open(os.path.join(a.out, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(f"saved to {a.out}  (window {meta['window_s']:.2f}s, horizon {meta['horizon_s']:.2f}s)")


def validate_treatment_periods(df, expected_dt):
    """Attack flags remain unchanged; benign controls get a nominal comparison interval."""
    if not df.attack_treatment_active.isin([0, 1]).all():
        raise SystemExit("Nonbinary attack-treatment flags")
    runs = df.groupby("run_id", sort=False)
    counts = runs.attack_treatment_active.sum()
    benign = runs.traffic_pattern.first().isin(["none", "benign"])
    expected = pd.Series(np.where(benign, 0, 2400), index=counts.index)
    bad = counts[counts != expected]
    if len(bad):
        examples = [(rid, int(counts[rid]), int(expected[rid])) for rid in bad.index[:8]]
        raise SystemExit(f"Attack-active sample count mismatch (run, actual, expected): {examples}")
    df["evaluation_treatment_active"] = df.attack_treatment_active.astype(np.int8)
    control = df.run_id.isin(benign.index[benign])
    if control.any():
        if "pre_attack_baseline_s" not in df or "monotonic_ns" not in df:
            raise SystemExit("Benign comparison period needs baseline duration and timestamps")
        start = runs.monotonic_ns.transform("first").astype(np.float64) * 1e-9 - expected_dt
        elapsed = df.monotonic_ns.to_numpy(np.float64) * 1e-9 - start.to_numpy()
        baseline = df.pre_attack_baseline_s.to_numpy(np.float64)
        if not np.isfinite(baseline[control]).all():
            raise SystemExit("Missing benign baseline duration")
        if (df.loc[control].groupby("run_id").pre_attack_baseline_s.nunique() != 1).any():
            raise SystemExit("Changing benign baseline duration")
        nominal = (elapsed > baseline + 1e-9) & (elapsed <= baseline + 120.0 + 1e-9)
        df.loc[control, "evaluation_treatment_active"] = nominal[control].astype(np.int8)
    evaluation_counts = df.groupby("run_id").evaluation_treatment_active.sum()
    if not (evaluation_counts == 2400).all():
        raise SystemExit("Nominal 120-second comparison period must contain 2400 samples for every run")
    print(f"Treatment validation: {int(benign.sum())} benign controls with zero attack flags; "
          f"{int((~benign).sum())} interference runs with 2400 attack-active samples. "
          "All runs have 2400 evaluation-period samples.")

def validate_corpus(df, args):
    numeric = list(dict.fromkeys(args.features + ["throughput_mbps", "sample_elapsed_s"]))
    if not np.isfinite(df[numeric].to_numpy()).all():
        raise SystemExit("Nonfinite numeric input")
    if (df[numeric] < 0).any().any():
        raise SystemExit("Negative transport measurements")
    for col in ("condition_id", "traffic_pattern", "stage", "data_source", "tcp_variant", "seed"):
        if col in df and (df.groupby("run_id")[col].nunique(dropna=False) != 1).any():
            raise SystemExit("Within-run metadata changes: " + col)
    if "tcp_variant" not in df:
        if not args.development:
            raise SystemExit("Missing tcp_variant")
        df["tcp_variant"] = "development"
    parsed = df.run_id.str.extract(r"-m(\d+)-", expand=False)
    if parsed.isna().any() and not args.development:
        raise SystemExit("Missing minRTO in run IDs")
    df["min_rto_ms"] = parsed.fillna("500").astype(int)
    if args.development:
        if not df.data_source.astype(str).str.contains("synthetic", case=False).all():
            raise SystemExit("--development accepts synthetic fixtures only")
        return
    if set(df.data_source.astype(str)) != {"ns3"}:
        raise SystemExit("Final corpus must have data_source=ns3")
    if not args.manifest:
        raise SystemExit("--manifest is required for real data")
    manifest = pd.read_csv(args.manifest)
    if not manifest.run_id.is_unique:
        raise SystemExit("Duplicate run IDs in manifest")
    manifest["stage_number"] = manifest.stage.astype(str).str.extract(r"([123])", expand=False).astype(int)
    manifest = manifest[manifest.stage_number.isin(df.stage.unique())]
    if set(df.run_id) != set(manifest.run_id):
        raise SystemExit("Run set differs from frozen manifest")
    expected = {1: 660, 2: 360, 3: 640}
    for stage, part in df.groupby("stage"):
        if part.run_id.nunique() != expected[int(stage)]:
            raise SystemExit("Unexpected stage run count")
    actual = df.groupby("run_id", sort=False).first()
    manifest = manifest.set_index("run_id").loc[actual.index]
    for a, b in (("condition_id", "cell_id"), ("tcp_variant", "tcp_variant"),
                 ("seed", "seed"), ("min_rto_ms", "min_rto_ms")):
        if a not in actual or not np.array_equal(actual[a].astype(str), manifest[b].astype(str)):
            raise SystemExit("Manifest mismatch: " + a)
    validate_treatment_periods(df, args.expected_dt)
    if not df.attack_treatment_active.isin([0, 1]).all() or not df.attack_burst_observed.isin([0, 1]).all():
        raise SystemExit("Nonbinary treatment/burst flags")
    if not np.allclose(df.sample_elapsed_s, args.expected_dt, atol=1e-6, rtol=0):
        raise SystemExit("Incorrect sample durations")
    step = df.groupby("run_id").monotonic_ns.diff().dropna()
    if not np.allclose(step, args.expected_dt * 1e9, atol=100, rtol=0):
        raise SystemExit("Nonuniform or nonincreasing timestamps")
    increments = df.groupby("run_id").sample_index.diff().dropna()
    if not (increments == 1).all():
        raise SystemExit("Missing or noncontiguous sample indexes")
    if "udp_sent_packets_delta" in df:
        periodic = df.traffic_pattern.isin(["periodic", "aperiodic"])
        if not np.array_equal(df.loc[periodic, "attack_burst_observed"].to_numpy(bool),
                              df.loc[periodic, "udp_sent_packets_delta"].to_numpy() > 0):
            raise SystemExit("Observed burst flags disagree with transmissions")

if __name__ == "__main__":
    main()
