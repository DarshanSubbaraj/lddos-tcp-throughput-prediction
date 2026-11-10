"""
test_pipeline.py -- unit + integration tests for preprocess.py.  Run:  !python test_pipeline.py
Everything runs on tiny generated data (no Drive access needed). Exit code 1 on any failure.
"""
import os, subprocess, sys, tempfile, traceback
import numpy as np
import pandas as pd

import preprocess as P

HERE = os.path.dirname(os.path.abspath(__file__))


def mk_df(rid, n, cond="c0", pat="periodic", stage=1, jump_at=None, time_jump_only=False):
    """Mirrors the REAL schema: sample_elapsed_s = per-sample DURATION (~0.05 s, constant-ish),
    monotonic_ns = cumulative clock in nanoseconds (50 ms steps)."""
    idx = np.arange(n)
    si = idx.copy()
    mono = (idx * 50_000_000).astype(np.int64) + 10 ** 15
    if jump_at is not None:                      # gap inside ONE segment
        if not time_jump_only:
            si[jump_at:] += 50                   # index jumps ...
        mono[jump_at:] += 2_500_000_000          # ... and the clock jumps 2.5 s
    return pd.DataFrame(dict(
        run_id=rid, condition_id=cond, traffic_pattern=pat, stage=np.int8(stage),
        sample_index=si, segment_id=0, sample_elapsed_s=0.05, monotonic_ns=mono,
        attack_treatment_active=0.0, attack_burst_observed=0.0,
        rtt_ms=si.astype(np.float32), throughput_mbps=(si * 10).astype(np.float32),
        data_source="synthetic"))


FEATS = ["rtt_ms", "throughput_mbps"]


def test_window_contents():
    df = mk_df("r", 40)
    W, cuts = P.make_windows(df, FEATS, {"r": "train"}, window=8, horizon=3, stride=2, dt=0.05, ma_k=4)
    d = W["train"]
    assert cuts == 0 and len(d["y"]) == 15, (cuts, len(d["y"]))
    assert np.array_equal(d["X"][0, :, 0], np.arange(8))
    assert d["y"][0] == 10 * (7 + 3) and d["last"][0] == 70
    assert np.isclose(d["ma"][0], np.mean([40, 50, 60, 70]))
    # target is always `horizon` steps after the last input step, never inside the window
    assert np.all(d["y"] / 10 - d["X"][:, -1, 0] == 3)


def test_no_window_crosses_gap():
    df = mk_df("r", 100, jump_at=50)
    W, cuts = P.make_windows(df, FEATS, {"r": "train"}, window=8, horizon=3, stride=2, dt=0.05, ma_k=4)
    d = W["train"]
    assert cuts == 1, cuts
    assert len(d["y"]) == 40, len(d["y"])                       # 20 per contiguous piece
    assert np.all(np.diff(d["X"][:, :, 0], axis=1) == 1), "window spans a gap"
    assert np.all(d["y"] / 10 - d["X"][:, -1, 0] == 3), "target taken across a gap"


def test_time_gap_without_index_gap():
    df = mk_df("r", 100, jump_at=50, time_jump_only=True)       # index continuous, clock jumps
    W, cuts = P.make_windows(df, FEATS, {"r": "train"}, window=8, horizon=3, stride=2, dt=0.05,
                             ma_k=4, use_mono=True)
    assert cuts == 1 and len(W["train"]["y"]) == 40, (cuts, len(W["train"]["y"]))
    W2, cuts2 = P.make_windows(df, FEATS, {"r": "train"}, window=8, horizon=3, stride=2, dt=0.05,
                               ma_k=4, use_mono=False)          # clock ignored -> no cut
    assert cuts2 == 0


def test_cadence_uses_value_not_diff():
    # the bug this guards: diff() of a per-sample duration is ~0, so it must NOT be used as cadence
    df = mk_df("r", 200)
    df["sample_elapsed_s"] = 0.05 + 1e-6 * np.sin(np.arange(200))       # jittery constant, as in real data
    dt, use_mono = P.check_sampling(df, 0.05, 0.005)
    assert abs(dt - 0.05) < 1e-4 and use_mono
    df2 = df.copy(); df2["monotonic_ns"] = df2["monotonic_ns"] // 1000  # wrong unit -> clock disabled, no crash
    dt2, use2 = P.check_sampling(df2, 0.05, 0.005)
    assert abs(dt2 - 0.05) < 1e-4 and not use2
    df3 = df.drop(columns=["monotonic_ns"])                              # column absent -> still fine
    assert P.check_sampling(df3, 0.05, 0.005)[1] is False


def test_condition_split_disjoint():
    rows = [dict(run_id=f"r{c}-{k}", condition_id=f"c{c}", traffic_pattern="periodic" if c < 8 else "constant",
                 stage=1) for c in range(12) for k in range(3)]
    runs = pd.DataFrame(rows)
    split = P.assign_splits(runs, "condition", 0.15, 0.15, seed=1)
    runs["split"] = runs["run_id"].map(split)
    P.check_split_integrity(runs, "condition")                  # raises on leak
    assert set(runs["split"]) >= {"train", "val", "test"}


def test_stage_split():
    rows = [dict(run_id=f"s{s}-c{c}-{k}", condition_id=f"s{s}-c{c}", traffic_pattern="periodic", stage=s)
            for s in (1, 2, 3) for c in range(6) for k in range(2)]
    runs = pd.DataFrame(rows)
    split = P.assign_stage_splits(runs, [1], [2], 0.15, seed=1)
    runs["split"] = runs["run_id"].map(split)
    assert set(runs.loc[runs.stage == 2, "split"]) == {"test"}
    assert runs.loc[runs.stage == 1, "split"].isin(["train", "val"]).all()
    assert runs.loc[runs.stage == 3, "split"].isna().all()      # unused stage is excluded
    assert (runs.loc[runs.stage == 1, "split"] == "val").any()


def test_dedupe_rules():
    rng = np.random.RandomState(0)
    base = rng.rand(1500).astype(np.float32)

    def run(rid, cond, series):
        return pd.DataFrame(dict(run_id=rid, condition_id=cond, throughput_mbps=series,
                                 rtt_ms=series, cwnd_bytes=series, retransmits_delta=series))
    late = base.copy(); late[1200:] += 1.0                      # same first 1000 rows, differs later
    df = pd.concat([run("a", "c1", base), run("b", "c1", base),          # exact copy, same condition
                    run("c", "c2", base),                                # same series, other condition
                    run("d", "c1", late)], ignore_index=True)            # NOT a duplicate
    kept, dropped = P.drop_duplicate_runs(df)
    assert [d[0] for d in dropped] == ["b"], dropped
    assert set(kept["run_id"]) == {"a", "c", "d"}


def mk_fake_csv(path, stage, seed):
    rng = np.random.RandomState(seed)
    rows, k = [], 0
    for pat, ncond in {"periodic": 6, "aperiodic": 4, "constant": 3, "benign": 3}.items():
        for c in range(ncond):
            for r in range(3):
                n, k = 500, k + 1
                t = np.arange(n)
                act = (t >= 200).astype(int) if pat != "benign" else np.zeros(n, int)
                thr = 95 + rng.randn(n)
                thr = np.where(act == 1, thr * (0.4 + 0.1 * c) * (0.8 + 0.4 * rng.rand(n)), thr)
                rows.append(pd.DataFrame(dict(
                    run_id=f"s{stage}-r{k}", condition_id=f"s{stage}-{pat}-{c}", traffic_pattern=pat,
                    sample_index=t, segment_id=0, sample_elapsed_s=0.05 + 1e-6 * rng.randn(n),
                    monotonic_ns=(t * 50_000_000 + 10 ** 15 * k).astype(np.int64),
                    attack_treatment_active=act, attack_burst_observed=(act & (t % 10 < 3)),
                    cwnd_bytes=rng.rand(n) * 3e5, rtt_ms=50 + rng.rand(n) * 5, rttvar_ms=rng.rand(n),
                    retransmits_delta=rng.poisson(0.2, n), throughput_mbps=thr, data_source="synthetic")))
    pd.concat(rows).to_csv(path, index=False)


def run_pre(args):
    return subprocess.run([sys.executable, os.path.join(HERE, "preprocess.py"), "--development", *args],
                          capture_output=True, text=True)


def test_end_to_end():
    with tempfile.TemporaryDirectory() as tmp:
        c1, c2 = os.path.join(tmp, "x_stage1.csv"), os.path.join(tmp, "x_stage2.csv")
        mk_fake_csv(c1, 1, 1); mk_fake_csv(c2, 2, 2)
        out = os.path.join(tmp, "prep")
        r = run_pre(["--csv", c1, c2, "--out", out, "--window", "32", "--horizon", "5", "--stride", "5"])
        assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
        d = np.load(os.path.join(out, "dataset.npz"), allow_pickle=True)
        runs = pd.read_csv(os.path.join(out, "run_splits.csv"))
        tr, va, te = (set(d[f"run_{s}"]) for s in ("train", "val", "test"))
        assert not (tr & va) and not (tr & te) and not (va & te), "run id appears in two splits"
        cond = dict(zip(runs.run_id, runs.condition_id))
        ctr, cte = {cond[r] for r in tr}, {cond[r] for r in te}
        assert not (ctr & cte), "condition leak train/test"
        m = d["X_train"].reshape(-1, d["X_train"].shape[-1])
        assert np.abs(m.mean(0)).max() < 1e-3 and np.abs(m.std(0) - 1).max() < 1e-2, "scaler not train-fit"
        assert np.isfinite(d["yraw_test"]).all()

        # Identical split manifest for feature ablation.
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
        resumed = subprocess.run([sys.executable, os.path.join(HERE, "train.py"),
            "--data", out, "--out", os.path.join(tmp, "trained"), "--resume",
            "--models", "tcn_bilstm_attention", "--epochs", "1", "--seeds", "0", "1",
            "--max_train", "32", "--n_boot", "50"], capture_output=True, text=True, env=env)
        assert resumed.returncode == 0, resumed.stdout[-2000:] + resumed.stderr[-2000:]
        assert "SKIP completed tcn_bilstm_attention seed 0" in resumed.stdout
        assert "SKIP completed tcn_bilstm_attention seed 1" in resumed.stdout
        d.close()

        assert len(runs) == 96, "planned runs were silently dropped"
        assert "treatment_test" in d.files
        assert run_pre(["--csv", c1, c2, "--out", out]).returncode != 0, "overwrite allowed"

        # stage mode: 1 -> 2
        out2 = os.path.join(tmp, "prep_stage")
        r = run_pre(["--csv", c1, c2, "--out", out2, "--window", "32", "--horizon", "5", "--stride", "5",
                     "--split_mode", "stage", "--train_stages", "1", "--test_stages", "2"])
        assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
        d2 = np.load(os.path.join(out2, "dataset.npz"), allow_pickle=True)
        assert set(d2["stage_test"]) == {2} and set(d2["stage_train"]) == {1} and set(d2["stage_val"]) == {1}

        d2.close()
        # guards
        out2 = os.path.join(tmp, "guard")
        r = run_pre(["--csv", c1, c1, "--out", out2])
        assert r.returncode != 0 and "more than one CSV" in (r.stdout + r.stderr), "run_id collision not caught"
        out2 = os.path.join(tmp, "guard_features")
        r = run_pre(["--csv", c1, "--out", out2, "--features", "rtt_ms", "queue_packets"])
        assert r.returncode != 0 and "label-like" in (r.stdout + r.stderr), "forbidden feature not caught"
        out2 = os.path.join(tmp, "guard_dt")
        r = run_pre(["--csv", c1, "--out", out2, "--expected_dt", "0.2"])
        assert r.returncode != 0 and "sample_elapsed_s" in (r.stdout + r.stderr), "cadence not checked"
        df = pd.read_csv(c2); df["data_source"] = "ns3"
        c3 = os.path.join(tmp, "y_stage3.csv"); df["run_id"] = df["run_id"].str.replace("s2", "s3"); df.to_csv(c3, index=False)
        out2 = os.path.join(tmp, "guard_mixed")
        r = run_pre(["--csv", c1, c3, "--out", out2])
        assert r.returncode != 0 and "mixed data_source" in (r.stdout + r.stderr), "mixed sources not caught"


def test_scaler_large_n():
    # regression: float32 axis-0 mean drifts on tens of millions of rows (tiny test data hid it)
    rng = np.random.RandomState(0)
    n = 600_000
    X = np.stack([50 + 5 * rng.randn(n), 12 + 1.5 * rng.randn(n), 1 + 0.5 * rng.rand(n),
                  rng.exponential(0.2, n), 30 + 10 * rng.randn(n)], 1).astype(np.float32).reshape(-1, 10, 5)
    mu, sd = P.fit_scaler(X)
    assert np.allclose(mu, [50, 12, 1.25, 0.2, 30], atol=0.05), mu
    Z = P.apply_scaler(X, mu, sd + 1e-6)
    z = Z.reshape(-1, 5)
    assert np.abs(z.mean(0, dtype=np.float64)).max() < 1e-3 and np.abs(z.std(0, dtype=np.float64) - 1).max() < 1e-2
    const = np.full((1000, 10, 2), 5.3, np.float32)                     # constant feature -> exactly 0
    m2, s2 = P.fit_scaler(const)
    assert np.abs(P.apply_scaler(const, m2, s2 + 1e-6)).max() < 1e-3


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

TESTS = [test_benign_comparison_period,test_attention_and_bootstrap,test_window_contents, test_no_window_crosses_gap, test_time_gap_without_index_gap,
         test_cadence_uses_value_not_diff, test_condition_split_disjoint,
         test_stage_split, test_dedupe_rules, test_scaler_large_n, test_end_to_end]

if __name__ == "__main__":
    failed = 0
    for t in TESTS:
        try:
            t()
            print(f"PASS  {t.__name__}")
        except Exception:
            failed += 1
            print(f"FAIL  {t.__name__}\n{traceback.format_exc()}")
    print(f"\n{len(TESTS) - failed}/{len(TESTS)} tests passed")
    sys.exit(1 if failed else 0)
