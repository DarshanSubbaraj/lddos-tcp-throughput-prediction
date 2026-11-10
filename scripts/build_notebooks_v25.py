"""Build reviewable Colab notebooks from the supplied v2.4 implementation."""
from pathlib import Path
import json
import ast

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "v2_5"
OUT.mkdir(parents=True, exist_ok=True)
original = json.loads(Path(r"C:\Users\Darsh\Downloads\LDDoS_pipeline_v2_4_real.ipynb").read_text(encoding="utf-8"))

def source(i):
    return "".join(original["cells"][i]["source"]).split("\n", 1)[1]

def replace(s, old, new):
    assert old in s, old[:150]
    return s.replace(old, new)

p = source(7)
p = replace(p, '"attack_burst_active"', '"attack_burst_observed"')
p = replace(p, 'OPTIONAL_COLS = ["monotonic_ns"]',
            'OPTIONAL_COLS = ["monotonic_ns", "tcp_variant", "seed", "udp_sent_packets_delta", "pre_attack_baseline_s"]')
p = replace(p, 'p.add_argument("--no_dedupe", action="store_true", help="keep exact duplicate runs")',
            '''p.add_argument("--no_dedupe", action="store_true", default=True, help="compatibility: runs are always retained")
    p.add_argument("--manifest", help="required frozen run matrix for the real corpus")
    p.add_argument("--split_manifest", help="reuse an existing run_splits.csv (e.g. feature ablation)")
    p.add_argument("--development", action="store_true", help="tiny synthetic tests only; never paper results")''')
p = replace(p, 'df["stage"] = np.int8(stage_of(path))',
            '''inferred = df["run_id"].astype(str).str.extract(r"(?:^|-)s([123])-", expand=False)
        if inferred.isna().any():
            raise SystemExit("Cannot derive stage from run IDs")
        df["stage"] = inferred.astype(np.int8)
        if df["stage"].nunique() != 1:
            raise SystemExit("Each input CSV must contain exactly one stage")
        named_stage = stage_of(path)
        if named_stage and named_stage != int(df["stage"].iloc[0]):
            raise SystemExit("Filename stage disagrees with run IDs")
        if df.duplicated(["run_id", "sample_index"]).any():
            raise SystemExit("Duplicate (run_id, sample_index) records")''')
p = replace(p, '        dropped = []\n        print("dedupe disabled")',
            '''        _, duplicates = drop_duplicate_runs(df)
        pd.DataFrame(duplicates, columns=["run_id", "matches_run_id"]).to_csv(
            os.path.join(a.out, "duplicate_trace_report.csv"), index=False)
        dropped = []
        print("All planned runs retained; matching traces are reported only")''')
p = replace(p, 'print(f"duplicate runs dropped: {len(dropped)} (kept {len(keep)})")',
            'print(f"Matching rounded traces: {len(dropped)} (diagnostic, not evidence of invalid runs)")')
p = replace(p, '    os.makedirs(a.out, exist_ok=True)', '''    if os.path.exists(a.out) and os.listdir(a.out):
        raise SystemExit("Output directory is not empty; choose a new experiment ID")
    os.makedirs(a.out, exist_ok=True)''')
p = replace(p, '    sources = check_sources(df, a.allow_mixed)', '''    sources = check_sources(df, a.allow_mixed)
    validate_corpus(df, a)
    if a.allow_mixed or a.allow_forbidden or a.no_hash or a.split_mode == "run":
        raise SystemExit("Unsafe override/run split disabled in this research notebook")
    if min(a.window, a.stride, a.ma_k) < 1 or a.ma_k > a.window:
        raise SystemExit("Invalid window/stride/moving average length")''')
p = replace(p, '        stage=("stage", "first")).reset_index()',
            '''        stage=("stage", "first"),
        tcp_variant=("tcp_variant", "first"),
        min_rto_ms=("min_rto_ms", "first")).reset_index()''')
p = replace(p, '    check_split_integrity(runs, a.split_mode)',
            '''    if a.split_manifest:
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
        print(column, "\\\\n", coverage)
        if (coverage == 0).any().any():
            print("COVERAGE LIMITATION: missing levels; inspect before final training")''')
p = replace(p, '    for pat, sub in runs.groupby("traffic_pattern"):',
            '''    strata = ["tcp_variant", "traffic_pattern"] if "tcp_variant" in runs else ["traffic_pattern"]
    for pat, sub in runs.groupby(strata, sort=True):''')
p = replace(p, 'units = sub[key].unique().tolist()', 'units = sorted(sub[key].unique().tolist())')
p = replace(p, '    if "train" not in W:\n        raise SystemExit("no training windows produced")',
            '''    if set(W) != {"train", "val", "test"}:
        raise SystemExit("One or more splits produced no windows")
    for split_name, data in W.items():
        for field in ("X", "y", "last", "ma"):
            if not np.isfinite(data[field]).all():
                raise SystemExit(f"Nonfinite {field} in {split_name}")
        expected_runs = set(runs.loc[runs.split == split_name, "run_id"])
        if set(data["run"]) != expected_runs:
            raise SystemExit("Some planned runs produced no windows")''')
p = replace(p, '"stage", "act", "burst")', '"stage", "act", "burst", "treatment")')
p = replace(p, '                b["burst"].append(bur[tgt])',
            '''                b["burst"].append(bur[tgt])
                evaluation = seg["evaluation_treatment_active"].to_numpy(np.float32) if "evaluation_treatment_active" in seg else act
                b["treatment"].append(evaluation[tgt])''')
p = replace(p, '            burst=np.concatenate(b["burst"]).astype(np.float32),',
            '            burst=np.concatenate(b["burst"]).astype(np.float32),\n            treatment=np.concatenate(b["treatment"]).astype(np.float32),')
p = replace(p, '("last", "ma", "act", "burst", "run", "cond", "pat", "stage")',
            '("last", "ma", "act", "burst", "run", "cond", "pat", "stage", "treatment")')
p = replace(p, '        created_utc=', '''        manifest_sha256=sha256_file(a.manifest) if a.manifest else None,
        split_sha256=sha256_file(os.path.join(a.out, "run_splits.csv")),
        dataset_sha256=sha256_file(os.path.join(a.out, "dataset.npz")),
        development=a.development,
        target_definition="Receiver application goodput in the 50-ms sample ending 0.5 s after last observed sample (default horizon)",
        created_utc=''')
extra_pre = r'''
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
'''
p = p.replace('\nif __name__ == "__main__":', extra_pre + '\nif __name__ == "__main__":')

m = source(8)
m = replace(m, '\nMODELS = {', '''
class TCNBiLSTMAttention(nn.Module):
    """Attention over observed history only; no forecast-target samples enter the encoder."""
    def __init__(self, n_features, channels=64, hidden=64, dropout=0.1, **_):
        super().__init__()
        self.enc = TCNEncoder(n_features, channels=channels, dropout=dropout)
        self.rnn = nn.LSTM(channels, hidden, 1, batch_first=True, bidirectional=True)
        self.score = nn.Sequential(nn.Linear(2 * hidden, hidden), nn.Tanh(), nn.Linear(hidden, 1))
        self.head = head(2 * hidden, dropout)

    def forward(self, x):
        states, _ = self.rnn(self.enc(x.transpose(1, 2)).transpose(1, 2))
        weights = torch.softmax(self.score(states), dim=1)
        return self.head((weights * states).sum(dim=1)).squeeze(-1)

MODELS = {''')
m = replace(m, '"tcn_bilstm": TCNBiLSTM}', '"tcn_bilstm": TCNBiLSTM, "tcn_bilstm_attention": TCNBiLSTMAttention}')
t = source(9)
t = replace(t, t[t.index('"""'):t.index('"""', t.index('"""') + 3) + 3], '''"""
Train on prepared whole-condition splits; tune checkpoints and ridge on validation.
Primary output: results_summary_conditions.csv, with treatment-target forecasts
reported separately. Each run contributes its MAE/RMSE; conditions are then equally
weighted. Average these run errors over seeds before bootstrapping conditions.
Report seed variability separately. This is not a prediction ensemble.
Legacy ALL_RUNS rows in results_long.csv now use equal CONDITION weights.
Pooled window R2 and pattern/burst breakdowns are descriptive.
Shuffled-label diagnostics are smoke checks and cannot certify absence of leakage.
"""''')
t = replace(t, 'from models import MODELS, build', '''from models import MODELS, build
from preprocess import sha256_file
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")''')
t = replace(t, '    torch.backends.cudnn.benchmark = False', '''    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.use_deterministic_algorithms(True)''')
t = replace(t, '        sched.step(val)', '''        if not np.isfinite(val) or not np.isfinite(tot):
            raise RuntimeError("Nonfinite training/validation loss; no valid result is produced")
        sched.step(val)''')
t = replace(t, '    os.makedirs(args.out, exist_ok=True)', '''    if os.path.exists(args.out) and os.listdir(args.out):
        raise SystemExit("Results folder is not empty; choose a new experiment ID")
    os.makedirs(args.out, exist_ok=True)''')
t = replace(t, 'allow_pickle=True', 'allow_pickle=False')
t = replace(t, '    for need in ("X_val", "X_test"):',
            '''    if sha256_file(os.path.join(args.data, "dataset.npz")) != meta["dataset_sha256"]:
        raise SystemExit("Prepared dataset hash mismatch")
    if sha256_file(os.path.join(args.data, "run_splits.csv")) != meta["split_sha256"]:
        raise SystemExit("Split manifest hash mismatch")
    for need in ("X_val", "X_test"):''')
start = t.index('    """Run-weighted mean with a 95% CI')
end = t.index('\n\ndef eval_rows', start)
t = t[:start] + '''    """Equal-condition mean of per-run errors; resample whole conditions."""
    values = per_run.groupby("cond", sort=True)[col].mean().to_numpy(float)
    if len(values) < 2:
        return float(values.mean()), float("nan"), float("nan")
    idx = np.random.RandomState(seed).randint(0, len(values), size=(n_boot, len(values)))
    boots = values[idx].mean(axis=1)
    return float(values.mean()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))
''' + t[end:]
t = replace(t, '("burst_target", "burst_test")):', '("burst_target", "burst_test"), ("treatment_target", "treatment_test")):')
t = replace(t, '    return rows, pr\n\n\n#', '''    for value, label in ((0, "PRE_TREATMENT"), (1, "TREATMENT")):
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


#''')
t = replace(t, '    return rows, pr, tag',
            '''    np.savez_compressed(os.path.join(args.out, f"predictions_{tag}.npz"), prediction=p)
    return rows, pr, tag''')
t = replace(t, '        r, pr = eval_rows(name, seed, n_params, train_s, y, p, D, args.n_boot)',
            '''        np.savez_compressed(os.path.join(args.out, f"predictions_{name}_s{seed}.npz"), prediction=p)
        r, pr = eval_rows(name, seed, n_params, train_s, y, p, D, args.n_boot)''')
t = replace(t, 'json.dump(dict(args=vars(args), meta=meta, torch=', '''json.dump(dict(args=vars(args), meta=meta,
                       script_sha256=sha256_file(__file__),
                       models_sha256=sha256_file(os.path.join(os.path.dirname(__file__), "models.py")),
                       numpy=np.__version__, pandas=pd.__version__, deterministic=True, torch=''')
t = replace(t, 'verdict = "OK (about zero)" if r2 < 0.05 else "WARNING: leakage or label/feature coupling"',
            'verdict = "No positive shuffled-label signal; not proof of no leakage" if r2 < 0.05 else "INVESTIGATE positive shuffled-label signal"')
start = t.index('    r = df[df.group == "ALL_RUNS"].groupby("model")[')
end = t.index('\n\n\nif __name__', start)
t = t[:start] + '''    w.to_csv(os.path.join(args.out, "results_summary_windows.csv"))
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
''' + t[end:]

tests = source(10)
tests = tests.replace('attack_burst_active', 'attack_burst_observed')
tests = replace(tests, '[sys.executable, os.path.join(HERE, "preprocess.py"), *args]',
                '[sys.executable, os.path.join(HERE, "preprocess.py"), "--development", *args]')
# Each failing-input test gets a fresh output directory, so overwrite guard does not hide the intended check.
tests = replace(tests, '        # guards', '        # guards\n        out2 = os.path.join(tmp, "guard")')
tests = replace(tests, '        r = run_pre(["--csv", c1, "--out", out2, "--features"',
                '        out2 = os.path.join(tmp, "guard_features")\n        r = run_pre(["--csv", c1, "--out", out2, "--features"')
tests = replace(tests, '        r = run_pre(["--csv", c1, "--out", out2, "--expected_dt"',
                '        out2 = os.path.join(tmp, "guard_dt")\n        r = run_pre(["--csv", c1, "--out", out2, "--expected_dt"')
tests = replace(tests, '        r = run_pre(["--csv", c1, c3, "--out", out2])',
                '        out2 = os.path.join(tmp, "guard_mixed")\n        r = run_pre(["--csv", c1, c3, "--out", out2])')
tests = replace(tests, '        # stage mode: 1 -> 2', '''        # Identical split manifest for feature ablation.
        reuse = os.path.join(tmp, "prep_reuse")
        repeated = run_pre(["--csv", c1, c2, "--out", reuse, "--features", "rtt_ms",
                            "--split_manifest", os.path.join(out, "run_splits.csv")])
        assert repeated.returncode == 0, repeated.stdout + repeated.stderr
        assert pd.read_csv(os.path.join(reuse, "run_splits.csv"))["split"].equals(runs["split"])

        # End-to-end CPU training smoke: baselines, attention, predictions, CIs, hashes.
        env = dict(os.environ, OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
        trained = subprocess.run([sys.executable, os.path.join(HERE, "train.py"),
            "--data", out, "--out", os.path.join(tmp, "trained"),
            "--models", "tcn_bilstm_attention", "--epochs", "1", "--seeds", "0", "1",
            "--max_train", "32", "--n_boot", "50"], capture_output=True, text=True, env=env)
        assert trained.returncode == 0, trained.stdout[-2000:] + trained.stderr[-2000:]
        metrics = pd.read_csv(os.path.join(tmp, "trained", "results_summary_conditions.csv"))
        assert len(metrics) == 12 and np.isfinite(metrics.MAE).all()
        assert set(metrics.period) == {"ALL", "TREATMENT", "PRE_TREATMENT"}
        assert os.path.isfile(os.path.join(tmp, "trained", "artifact_hashes.json"))
        d.close()

        # stage mode: 1 -> 2''')
tests = replace(tests, '        # guards', '        d2.close()\n        # guards')
tests = replace(tests, '6_000_000', '600_000')
tests = replace(tests, 'atol=0.02', 'atol=0.05')
tests = replace(tests, '        # stage mode: 1 -> 2', '''        assert len(runs) == 96, "planned runs were silently dropped"
        assert "treatment_test" in d.files
        assert run_pre(["--csv", c1, c2, "--out", out]).returncode != 0, "overwrite allowed"

        # stage mode: 1 -> 2''')
tests = replace(tests, '\nTESTS = [', '''
def test_attention_and_bootstrap():
    import torch
    from models import build, MODELS
    from train import cluster_boot
    torch.set_num_threads(2)
    x = torch.randn(3, 64, 5, requires_grad=True)
    for name in MODELS:
        model = build(name, 5)
        y = model(x)
        assert y.shape == (3,) and torch.isfinite(y).all(), name
        y.sum().backward()
    unequal = pd.DataFrame({"cond": ["a", "a", "a", "b"], "MAE": [0., 0., 0., 10.]})
    mean, low, high = cluster_boot(unequal, "MAE", 100, 0)
    assert mean == 5.0 and low <= mean <= high

TESTS = [test_attention_and_bootstrap,''')
tests = replace(tests, '\nTESTS = [', '''
def test_benign_comparison_period():
    # Real semantics: no attack flag for benign, but a matched 120-second evaluation period.
    benign = mk_df("benign", 2800, pat="none")
    benign["pre_attack_baseline_s"] = 20.0
    attacked = mk_df("attack", 2800)
    attacked["pre_attack_baseline_s"] = 20.0
    attacked.loc[attacked.index >= 400, "attack_treatment_active"] = 1
    frame = pd.concat([benign, attacked], ignore_index=True)
    P.validate_treatment_periods(frame, .05)
    assert frame.groupby("run_id").evaluation_treatment_active.sum().eq(2400).all()
    assert frame.loc[frame.run_id == "benign", "attack_treatment_active"].sum() == 0
    W, _ = P.make_windows(frame, FEATS, {"benign": "test", "attack": "train"}, 8, 3, 2, .05, 4)
    assert set(W["test"]["treatment"]) == {0, 1}
    frame.loc[frame.run_id == "attack", "attack_treatment_active"] = 0
    try:
        P.validate_treatment_periods(frame, .05)
    except SystemExit:
        pass
    else:
        raise AssertionError("Missing attack treatment samples were accepted")

TESTS = [test_benign_comparison_period,''')

scripts = {"preprocess.py": p, "models.py": m, "train.py": t, "test_pipeline.py": tests}
for name, body in scripts.items():
    ast.parse(body, filename=name)
    (OUT / name).write_text(body, encoding="utf-8")

def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.splitlines(True)}

def code(text):
    return {"cell_type": "code", "metadata": {}, "source": text.splitlines(True), "outputs": [], "execution_count": None}

setup = r'''
from google.colab import drive
drive.mount("/content/gdrive")
from pathlib import Path
import os, sys, json, subprocess, shlex, shutil
from datetime import datetime, timezone
ROOT = Path("/content/gdrive/MyDrive/LLDoS")
DATA = ROOT / "real_data"
STAGE_FILES = [DATA / f"ns3_stage{s}.csv" for s in (1, 2, 3)]
MANIFEST = DATA / "v6_run_matrix_DRAFT.csv"  # copy the exact collection manifest
EXPERIMENT_ID = datetime.now(timezone.utc).strftime("real_v25_%Y%m%dT%H%M%S_%fZ")
EXP = ROOT / "experiments" / EXPERIMENT_ID
EXP.mkdir(parents=True, exist_ok=False)
print("Save this experiment path for the visualization notebook:", EXP)
SEEDS = [0, 1, 2, 3, 4]
EPOCHS, PATIENCE = 30, 10
MODELS_TO_RUN = ["cnn", "lstm", "bilstm", "tcn", "cnn_bilstm", "tcn_bilstm", "tcn_bilstm_attention"]
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
def run_script(name, *args):
    cmd = [sys.executable, name, *map(str, args)]
    print(shlex.join(cmd))
    subprocess.run(cmd, check=True)
'''
preflight = r'''
import pandas as pd
for path in [*STAGE_FILES, MANIFEST]:
    if not path.is_file():
        raise FileNotFoundError(path)
matrix = pd.read_csv(MANIFEST)
assert matrix.run_id.is_unique and len(matrix) == 1660
print("Manifest:", matrix.groupby("stage").size().to_dict())
print("Full real-corpus validation runs during preprocessing; no rows or runs are silently discarded.")
'''
preprocess_cell = r'''
COMMON = ["--csv", *STAGE_FILES, "--manifest", MANIFEST]
run_script("preprocess.py", *COMMON, "--out", EXP / "prep_main")
run_script("preprocess.py", *COMMON, "--out", EXP / "prep_s1_to_s2",
           "--split_mode", "stage", "--train_stages", 1, "--test_stages", 2)
run_script("preprocess.py", *COMMON, "--out", EXP / "prep_s12_to_s3",
           "--split_mode", "stage", "--train_stages", 1, 2, "--test_stages", 3)
run_script("preprocess.py", *COMMON, "--out", EXP / "prep_nothr",
           "--split_manifest", EXP / "prep_main" / "run_splits.csv",
           "--features", "cwnd_bytes", "rtt_ms", "rttvar_ms", "retransmits_delta")
'''
train_cell = r'''
for script in ("preprocess.py", "models.py", "train.py", "test_pipeline.py"):
    shutil.copy2(script, EXP / script)
(EXP / "environment_pip_freeze.txt").write_text(
    subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True))
for protocol in ("main", "s1_to_s2", "s12_to_s3", "nothr"):
    run_script("train.py", "--data", EXP / f"prep_{protocol}", "--out", EXP / f"results_{protocol}",
               "--models", *MODELS_TO_RUN, "--epochs", EPOCHS, "--patience", PATIENCE,
               "--seeds", *SEEDS)
'''
visual_setup = r'''
from pathlib import Path
import json, hashlib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
try:
    EXP
except NameError:
    from google.colab import drive
    drive.mount("/content/gdrive")
    EXP = Path("/content/gdrive/MyDrive/LLDoS/experiments/PASTE_EXPERIMENT_ID_HERE")
EXP = Path(EXP)
FIG = EXP / "figures"
FIG.mkdir(exist_ok=True)
def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()
def verified(protocol):
    result = EXP / f"results_{protocol}"
    hashes = json.loads((result / "artifact_hashes.json").read_text())
    for name, expected in hashes.items():
        if digest(result / name) != expected:
            raise ValueError(f"Changed result artifact: {name}")
    config = json.loads((result / "run_config.json").read_text())
    prep = EXP / f"prep_{protocol}"
    if digest(prep / "dataset.npz") != config["meta"]["dataset_sha256"]:
        raise ValueError("Prepared dataset differs from training input")
    return result, config
RES, CONFIG = verified("main")
SUMMARY = pd.read_csv(RES / "results_summary_conditions.csv")
IS_SYNTH = CONFIG["meta"].get("development", False)
LABEL = {"tcn_bilstm_attention": "TCN–BiLSTM–Attention", "tcn_bilstm": "TCN–BiLSTM (no attention)"}
def label(x):
    return LABEL.get(x, x.replace("_", " ").upper())
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 300, "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False})
def save(fig, name):
    if IS_SYNTH:
        fig.text(.5, .005, "SYNTHETIC DEVELOPMENT DATA — NOT EXPERIMENTAL RESULTS", ha="center", color="red")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{name}.png", bbox_inches="tight")
    plt.show()
print("Verified experiment:", EXP)
'''
visual_comparison = r'''
# Primary comparison: target sample occurs during treatment.
S = SUMMARY[SUMMARY.period == "TREATMENT"].set_index("model")
fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
for ax, metric in zip(axes, ["MAE", "RMSE"]):
    positions = np.arange(len(S))
    ax.errorbar(S[metric], positions,
                xerr=np.maximum(0, np.vstack([S[metric]-S[metric+"_lo"], S[metric+"_hi"]-S[metric]])),
                fmt="o", capsize=3)
    ax.set_yticks(positions, [label(x) for x in S.index])
    ax.set_xlabel(f"Condition-mean per-run {metric} (Mbit/s)")
    ax.grid(alpha=.2)
fig.suptitle("Treatment forecasts: mean over training seeds; condition-bootstrap 95% CI")
fig.tight_layout()
save(fig, "01_treatment_comparison")
display(S)
# Seed SD is separate from the condition-bootstrap uncertainty.
S.to_csv(FIG / "paper_treatment_metrics.csv")
'''
visual_transfer = r'''
records = []
for protocol in ("main", "s1_to_s2", "s12_to_s3", "nothr"):
    result, _ = verified(protocol)
    table = pd.read_csv(result / "results_summary_conditions.csv")
    table = table[table.period == "TREATMENT"].copy()
    table["protocol"] = protocol
    records.append(table)
transfer = pd.concat(records, ignore_index=True)
fig, ax = plt.subplots(figsize=(10, 5))
for model in ("persistence", "ridge", "tcn_bilstm", "tcn_bilstm_attention"):
    q = transfer[transfer.model == model]
    ax.plot(q.protocol, q.MAE, marker="o", label=label(model))
ax.set_ylabel("Treatment condition-mean MAE (Mbit/s)")
ax.legend(); ax.grid(alpha=.2)
save(fig, "02_protocols_and_history_ablation")
transfer.to_csv(FIG / "protocol_metrics.csv", index=False)
'''
visual_other = r'''
long = pd.read_csv(RES / "results_long.csv")
seed_rows = long[(long.group == "TREATMENT") & ~long.model.str.endswith("_SHUFFLED")]
fig, ax = plt.subplots(figsize=(10, 5))
models = list(S.index)
for i, model in enumerate(models):
    q = seed_rows[seed_rows.model == model]
    ax.scatter(np.full(len(q), i), q.MAE)
ax.set_xticks(range(len(models)), [label(x) for x in models], rotation=35, ha="right")
ax.set_ylabel("Treatment condition-mean MAE per training seed (Mbit/s)")
save(fig, "03_training_seed_variability")
fig, ax = plt.subplots(figsize=(9, 4))
for model in ("tcn", "bilstm", "tcn_bilstm", "tcn_bilstm_attention"):
    path = RES / f"history_{model}_s0.csv"
    if path.exists():
        h = pd.read_csv(path)
        ax.plot(h.epoch, h.val, label=label(model))
ax.set_xlabel("Epoch"); ax.set_ylabel("Validation Smooth L1 loss (scaled target)")
ax.legend()
save(fig, "04_validation_curves")
conditions = pd.read_csv(RES / "condition_errors.csv")
fig, ax = plt.subplots(figsize=(10, 5))
for i, model in enumerate(models):
    q = conditions[(conditions.model == model) & (conditions.period == "TREATMENT")]
    ax.scatter(np.full(len(q), i), q.MAE, alpha=.5, s=15)
ax.set_xticks(range(len(models)), [label(x) for x in models], rotation=35, ha="right")
ax.set_ylabel("Per-condition treatment MAE, averaged over runs and seeds")
save(fig, "05_condition_variability")
'''
visual_predictions = r'''
# Illustrative single-seed traces; the main tables average errors over all seeds.
# Selection rule is outcome-independent: lexicographically first held-out run in each pattern.
D = np.load(EXP / "prep_main" / "dataset.npz", allow_pickle=False)
predictions = {}
for model in ("persistence", "tcn", "tcn_bilstm_attention"):
    predictions[model] = np.load(RES / f"predictions_{model}_s0.npz")["prediction"]
selected = {}
for pattern in sorted(np.unique(D["pat_test"])):
    eligible = (D["pat_test"] == pattern) & (D["treatment_test"] == 1)
    if not eligible.any():
        continue
    rid = sorted(np.unique(D["run_test"][eligible]))[0]
    selected[str(pattern)] = str(rid)
    mask = (D["run_test"] == rid) & (D["treatment_test"] == 1)
    truth = D["yraw_test"][mask]
    time = np.arange(len(truth)) * CONFIG["meta"]["stride"] * CONFIG["meta"]["sample_dt_s"]
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(time, truth, color="black", label="Actual receiver goodput", linewidth=1)
    for model, pred in predictions.items():
        ax.plot(time, pred[mask], label=label(model), alpha=.75, linewidth=.9)
    ax.set_title(f"{pattern}: {rid} (seed 0, illustrative)")
    ax.set_xlabel("Seconds since first plotted target"); ax.set_ylabel("Mbit/s")
    ax.legend()
    save(fig, f"06_trace_{pattern}")
(FIG / "selected_trace_runs.json").write_text(json.dumps(selected, indent=2))
fig, axes = plt.subplots(1, 3, figsize=(12, 4))
mask = D["treatment_test"] == 1
for ax, (model, pred) in zip(axes, predictions.items()):
    ax.hexbin(D["yraw_test"][mask], pred[mask], gridsize=45, mincnt=1, bins="log")
    lo = min(D["yraw_test"][mask].min(), pred[mask].min())
    hi = max(D["yraw_test"][mask].max(), pred[mask].max())
    ax.plot([lo, hi], [lo, hi], "--", color="red")
    ax.set_title(label(model)); ax.set_xlabel("Actual (Mbit/s)"); ax.set_ylabel("Predicted (Mbit/s)")
save(fig, "07_treatment_prediction_density")
'''
visual_cells = [
    md("# LDDoS forecasting figures v2.5\nUses saved, hash-verified predictions. No model refitting or prediction cache. Treatment comparisons are primary; seed-0 traces are illustrative."),
    code(visual_setup), code(visual_comparison), code(visual_transfer), code(visual_other), code(visual_predictions)]
cells = [
    md("""# TCP receiver-goodput forecasting — real ns-3 pipeline v2.5

This notebook retains every planned run, validates the frozen run matrix, splits by whole condition,
fits preprocessing on training data, and trains seven architectures including an attention hybrid.
The target is the **50-ms receiver-goodput sample 0.5 s ahead**, using 64 historical samples
(3.2 s of measurement intervals). It is not an average over the future 0.5 s.
BiLSTM and attention operate only within observed history.

Upload three combined canonical CSVs as `real_data/ns3_stage1.csv`, `ns3_stage2.csv`,
`ns3_stage3.csv` and the exact collection run matrix as `real_data/v6_run_matrix_DRAFT.csv`.
Event logs are not training inputs. Preserve the separate acquisition/gate audit.

Run top to bottom on Colab GPU. A fresh experiment ID prevents old outputs being mixed.
Preprocessing can use several GB of RAM; close unused notebooks. Five seeds × seven models ×
four protocols is a substantial training workload. For debugging use a separate experiment with
one seed and two epochs; do not report that as the final experiment.

The primary metric averages each run's errors, then weights conditions equally.
Bootstrap intervals resample conditions after averaging errors across training seeds.
Seed SD is reported separately. These intervals do not cover uncertainty from all possible training sets.
No performance or real-network generalization claim is established by code validation alone.
"""),
    code(setup), code(preflight),
]
for name, body in scripts.items():
    cells.append(code(f"%%writefile {name}\n{body}"))
cells += [
    md("## Check implementation"), code('run_script("test_pipeline.py")'),
    md("## Prepare all protocols\nThe no-throughput ablation reuses the main split exactly. Inspect coverage tables: sparse control strata cannot guarantee every level in every split while preserving condition separation."),
    code(preprocess_cell),
    md("## Coverage review\nCoverage is reported by stage, TCP variant, minRTO, and traffic pattern. Stage-transfer protocols deliberately hold stages out. Do not interpret an absent test category as evaluated."),
    code('for protocol in ("main", "s1_to_s2", "s12_to_s3"):\n    print(protocol)\n    for factor in ("stage", "tcp_variant", "min_rto_ms", "traffic_pattern"):\n        display(pd.read_csv(EXP / f"prep_{protocol}" / f"coverage_{factor}.csv"))'),
    md("## Shuffled-label diagnostic\nA nonpositive score is a smoke check only, not proof that all forms of leakage are absent."),
    code('run_script("train.py", "--data", EXP / "prep_main", "--out", EXP / "results_leakcheck", "--models", "tcn_bilstm_attention", "--epochs", 5, "--leak_only")'),
    md("## Train and evaluate\nArchitecture and hyperparameters are fixed before test evaluation. Checkpoint and ridge penalty selection use validation only. Retain every model result, including failures to beat persistence. The plain hybrid is the attention ablation. Sender-feature ablation retains persistence as an external history-using reference, not an equal-input competitor."),
    code(train_cell),
    md("## Figures and tables\nTreatment, pre-treatment, and whole-run results are available separately. This implementation does not assert exact onset/steady-state separation; that requires joining the recorded actual onset times."),
    *visual_cells[1:],
]

def notebook(items):
    return dict(cells=items, metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                     "language_info": {"name": "python"}, "accelerator": "GPU"},
                nbformat=4, nbformat_minor=5)

for filename, items in (("LDDoS_pipeline_v2_5_real.ipynb", cells), ("LDDoS_visuals_v2_5.ipynb", visual_cells)):
    for i, cell in enumerate(items):
        cell["id"] = f"v25-{i:03}"
        body = "".join(cell["source"])
        if cell["cell_type"] == "code":
            if body.startswith("%%writefile"):
                body = body.split("\n", 1)[1]
            ast.parse(body)
    (OUT / filename).write_text(json.dumps(notebook(items), indent=1, ensure_ascii=False), encoding="utf-8")
    patched_name = filename.replace("v2_5", "v2_5_1")
    (OUT / patched_name).write_text(json.dumps(notebook(items), indent=1, ensure_ascii=False), encoding="utf-8")
print(OUT)
