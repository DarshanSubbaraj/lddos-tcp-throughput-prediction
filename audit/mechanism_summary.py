from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(r"C:\Users\Darsh\.codex\.chatgpt-projects\g-p-6ad22a8db6688191a07f499ebc0f2687\lddos_rebuild")
BATCHES = {
    "s1": ROOT / "data/ns3/v6-20261018T145630Z",
    "s2": ROOT / "data/ns3/v6-stage2-20261019T165725",
    "s3": ROOT / "data/ns3/v6-stage3-20261019T160000Z",
}


cells = pd.read_csv(ROOT / "configs/v6_cell_matrix_DRAFT.csv")
records: list[dict[str, object]] = []

for stage, batch in BATCHES.items():
    for path in sorted((batch / "canonical").glob("*.csv")):
        frame = pd.read_csv(
            path,
            usecols=[
                "timestamp_ns", "run_id", "condition_id", "tcp_variant",
                "traffic_pattern", "attack_treatment_active", "throughput_mbps",
            ],
        )
        rid = path.stem
        pattern = str(frame.traffic_pattern.iloc[0])
        treatment = frame.attack_treatment_active.eq(1)
        if treatment.any():
            onset_ns = int(frame.loc[treatment, "timestamp_ns"].min())
            end_ns = int(frame.loc[treatment, "timestamp_ns"].max())
            mean_goodput = float(frame.loc[treatment, "throughput_mbps"].mean())
        else:
            # Benign runs contain the same 20-s pre-evaluation interval followed by
            # 120 s of evaluation.  Use the final 2,400 samples as the evaluation period.
            eval_frame = frame.tail(2400)
            onset_ns = int(eval_frame.timestamp_ns.min())
            end_ns = int(eval_frame.timestamp_ns.max())
            mean_goodput = float(eval_frame.throughput_mbps.mean())

        event_path = batch / "evidence" / f"{rid}.events.csv"
        events = pd.read_csv(event_path)
        expiry = events.loc[events.event_type.eq("rto_expiry")].copy()
        if len(expiry):
            expiry["timestamp_ns"] = pd.to_numeric(expiry.timestamp_ns)
            inside = expiry.timestamp_ns.between(onset_ns, end_ns, inclusive="both")
            onset = expiry.timestamp_ns.between(onset_ns, onset_ns + 5_000_000_000, inclusive="left")
            steady = expiry.timestamp_ns.between(onset_ns + 5_000_000_000, end_ns, inclusive="both")
            backoff = pd.to_numeric(expiry.backoff_count, errors="coerce")
        else:
            inside = pd.Series([], dtype=bool)
            onset = pd.Series([], dtype=bool)
            steady = pd.Series([], dtype=bool)
            backoff = pd.Series([], dtype=float)

        records.append(
            {
                "stage": stage,
                "run_id": rid,
                "cell_id": str(frame.condition_id.iloc[0]),
                "tcp_variant": str(frame.tcp_variant.iloc[0]),
                "condition": pattern if pattern != "none" else "benign",
                "mean_goodput_mbps": mean_goodput,
                "rto_all": int(len(expiry)),
                "rto_eval": int(inside.sum()),
                "rto_onset": int(onset.sum()),
                "rto_steady": int(steady.sum()),
                "max_backoff": int(backoff.max()) if backoff.notna().any() else 0,
            }
        )

runs = pd.DataFrame(records)
runs = runs.merge(cells, on=["stage", "cell_id", "tcp_variant"], how="left", validate="many_to_one", suffixes=("", "_cell"))
if runs.condition_cell.notna().any():
    runs["condition"] = runs.condition_cell.fillna(runs.condition)

cell_means = (
    runs.groupby(["stage", "cell_id"], as_index=False)
    .agg(
        tcp_variant=("tcp_variant", "first"),
        condition=("condition", "first"),
        goodput=("mean_goodput_mbps", "mean"),
        runs=("run_id", "size"),
        rto_onset_events=("rto_onset", "sum"),
        rto_steady_events=("rto_steady", "sum"),
    )
    .merge(cells, on=["stage", "cell_id", "tcp_variant", "condition"], how="left", validate="one_to_one")
)


def describe(values: pd.Series) -> dict[str, float | int]:
    x = pd.to_numeric(values, errors="coerce").dropna().to_numpy(float)
    return {
        "n": int(len(x)),
        "mean": float(np.mean(x)),
        "median": float(np.median(x)),
        "min": float(np.min(x)),
        "max": float(np.max(x)),
    }


report: dict[str, object] = {}
attacked = runs[runs.condition.ne("benign")]
report["rto"] = {
    "attacked_runs": int(len(attacked)),
    "runs_with_onset_rto": int(attacked.rto_onset.gt(0).sum()),
    "onset_rto_events": int(attacked.rto_onset.sum()),
    "runs_with_steady_rto": int(attacked.rto_steady.gt(0).sum()),
    "steady_rto_events": int(attacked.rto_steady.sum()),
    "runs_with_two_or_more_steady_rto": int(attacked.rto_steady.ge(2).sum()),
    "runs_with_backoff_at_least_2": int(attacked.max_backoff.ge(2).sum()),
    "by_stage": {},
    "by_condition": {},
}
for key, part in attacked.groupby("stage"):
    report["rto"]["by_stage"][key] = {
        "runs": int(len(part)),
        "onset_incidence": int(part.rto_onset.gt(0).sum()),
        "onset_events": int(part.rto_onset.sum()),
        "steady_incidence": int(part.rto_steady.gt(0).sum()),
        "steady_events": int(part.rto_steady.sum()),
    }
for key, part in attacked.groupby(["stage", "condition"]):
    report["rto"]["by_condition"]["|".join(key)] = {
        "runs": int(len(part)),
        "onset_incidence": int(part.rto_onset.gt(0).sum()),
        "onset_events": int(part.rto_onset.sum()),
        "steady_incidence": int(part.rto_steady.gt(0).sum()),
        "steady_events": int(part.rto_steady.sum()),
    }

# Stage I periodic versus equal-mean constant controls, matched by TCP variant.
s1 = cell_means[cell_means.stage.eq("s1")]
s1_const = s1[s1.condition.eq("constant")][["tcp_variant", "goodput"]].rename(columns={"goodput": "constant_goodput"})
s1_periodic = s1[s1.condition.eq("periodic")].merge(s1_const, on="tcp_variant", validate="many_to_one")
s1_periodic["periodic_minus_constant"] = s1_periodic.goodput - s1_periodic.constant_goodput

# Stage I periodic versus exactly matched aperiodic twins.
keys = ["tcp_variant", "min_rto_ms", "peak_pps_total", "period_ms", "burst_ms", "mean_pps"]
s1p = s1[s1.condition.eq("periodic")].copy()
s1a = s1[s1.condition.eq("aperiodic")].copy()
twins = s1p.merge(s1a, on=keys, suffixes=("_periodic", "_aperiodic"), validate="one_to_one")
twins["periodic_minus_aperiodic"] = twins.goodput_periodic - twins.goodput_aperiodic

report["stage1_contrasts"] = {
    "periodic_cells": int(len(s1_periodic)),
    "constant_control_cells": int(len(s1_const)),
    "periodic_goodput": describe(s1_periodic.goodput),
    "constant_goodput_across_variants": describe(s1_const.constant_goodput),
    "periodic_minus_constant": describe(s1_periodic.periodic_minus_constant),
    "matched_periodic_aperiodic_pairs": int(len(twins)),
    "matched_periodic_goodput": describe(twins.goodput_periodic),
    "matched_aperiodic_goodput": describe(twins.goodput_aperiodic),
    "periodic_minus_aperiodic": describe(twins.periodic_minus_aperiodic),
    "periodic_lower_than_aperiodic_pairs": int(twins.periodic_minus_aperiodic.lt(0).sum()),
}

# Stage II: match each periodic cell to its TCP-specific constant control by mean load.
s2 = cell_means[cell_means.stage.eq("s2")]
s2p = s2[s2.condition.eq("periodic")].copy()
s2c = s2[s2.condition.eq("constant")].copy()
matched_rows = []
for _, row in s2p.iterrows():
    candidate = s2c[(s2c.tcp_variant.eq(row.tcp_variant)) & np.isclose(s2c.mean_mbps.astype(float), float(row.mean_mbps), atol=0.05)]
    if len(candidate) != 1:
        raise RuntimeError(f"Stage II control match failed for {row.cell_id}: {len(candidate)}")
    control = candidate.iloc[0]
    rec = row.to_dict()
    rec["constant_goodput"] = float(control.goodput)
    rec["periodic_minus_constant"] = float(row.goodput - control.goodput)
    matched_rows.append(rec)
s2m = pd.DataFrame(matched_rows)

stage2_profiles = {}
for factor in ["rho_nominal", "period_ms", "burst_ms", "mean_mbps", "tcp_variant"]:
    rows = []
    for level, part in s2m.groupby(factor):
        rows.append({
            "level": str(level),
            "cells": int(len(part)),
            "periodic_goodput_mean": float(part.goodput.mean()),
            "periodic_minus_constant_mean": float(part.periodic_minus_constant.mean()),
        })
    stage2_profiles[factor] = rows
report["stage2"] = {
    "matched_periodic_cells": int(len(s2m)),
    "periodic_minus_constant": describe(s2m.periodic_minus_constant),
    "periodic_lower_than_constant_cells": int(s2m.periodic_minus_constant.lt(0).sum()),
    "profiles": stage2_profiles,
}

# Stage III: equal-mean constant controls by TCP variant and minRTO.
s3 = cell_means[cell_means.stage.eq("s3")]
s3p = s3[s3.condition.eq("periodic")].copy()
s3c = s3[s3.condition.eq("constant")][["tcp_variant", "min_rto_ms", "goodput"]].rename(columns={"goodput": "constant_goodput"})
s3m = s3p.merge(s3c, on=["tcp_variant", "min_rto_ms"], validate="many_to_one")
s3m["periodic_minus_constant"] = s3m.goodput - s3m.constant_goodput
stage3_profiles = {}
for factor in ["min_rto_ms", "rho_nominal", "period_over_minrto", "tcp_variant"]:
    rows = []
    for level, part in s3m.groupby(factor):
        rows.append({
            "level": str(level),
            "cells": int(len(part)),
            "periodic_goodput_mean": float(part.goodput.mean()),
            "periodic_minus_constant_mean": float(part.periodic_minus_constant.mean()),
            "steady_rto_events": int(part.rto_steady_events.sum()),
        })
    stage3_profiles[factor] = rows
report["stage3"] = {
    "periodic_cells": int(len(s3m)),
    "periodic_minus_constant": describe(s3m.periodic_minus_constant),
    "periodic_lower_than_constant_cells": int(s3m.periodic_minus_constant.lt(0).sum()),
    "profiles": stage3_profiles,
}

# Run-level Stage III RTO profiles. These distinguish runs with any steady-state
# expiry from the total number of expiry events and from consecutive backoff.
s3_runs = runs[(runs.stage.eq("s3")) & (runs.condition.eq("periodic"))].copy()
run_profile_rows = []
for factors, part in s3_runs.groupby(["min_rto_ms", "rho_nominal", "period_over_minrto"]):
    min_rto, rho, ratio = factors
    run_profile_rows.append({
        "min_rto_ms": int(min_rto),
        "rho": float(rho),
        "period_over_minrto": float(ratio),
        "runs": int(len(part)),
        "runs_with_steady_rto": int(part.rto_steady.gt(0).sum()),
        "runs_with_two_or_more_steady_rto": int(part.rto_steady.ge(2).sum()),
        "steady_rto_events": int(part.rto_steady.sum()),
        "runs_with_backoff_at_least_2": int(part.max_backoff.ge(2).sum()),
        "mean_goodput_mbps": float(part.mean_goodput_mbps.mean()),
    })
report["stage3"]["run_level_rto_profiles"] = run_profile_rows

report["benign_rto"] = {
    "runs": int(runs.condition.eq("benign").sum()),
    "onset_incidence": int(runs.loc[runs.condition.eq("benign"), "rto_onset"].gt(0).sum()),
    "onset_events": int(runs.loc[runs.condition.eq("benign"), "rto_onset"].sum()),
    "steady_incidence": int(runs.loc[runs.condition.eq("benign"), "rto_steady"].gt(0).sum()),
    "steady_events": int(runs.loc[runs.condition.eq("benign"), "rto_steady"].sum()),
}

print(json.dumps(report, indent=2, sort_keys=True))

