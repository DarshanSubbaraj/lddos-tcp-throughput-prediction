"""Read-only structural and design audit for an ns-3 V6 Stage 2 batch."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    parser.add_argument("--run-matrix", type=Path, default=Path("configs/v6_run_matrix_DRAFT.csv"))
    parser.add_argument("--cell-matrix", type=Path, default=Path("configs/v6_cell_matrix_DRAFT.csv"))
    args = parser.parse_args()

    runs = pd.read_csv(args.run_matrix)
    cells = pd.read_csv(args.cell_matrix)
    expected = runs[runs.stage.eq("s2")].copy()
    stage_cells = cells[cells.stage.eq("s2")].copy()
    files = sorted((args.batch / "canonical").glob("*.csv"))
    actual_ids = {path.stem for path in files}
    expected_ids = set(expected.run_id)
    problems: list[str] = []
    headers: Counter[tuple[str, ...]] = Counter()
    row_counts: Counter[int] = Counter()
    event_types: Counter[str] = Counter()
    rto_events = 0
    rto_inside_treatment = 0
    rto_outside_treatment = 0
    burst_observation_mismatches = 0
    nonzero_uid_residuals: list[str] = []
    run_records: list[dict[str, object]] = []

    expected_by_run = expected.set_index("run_id")
    for path in files:
        frame = pd.read_csv(path)
        rid = path.stem
        headers[tuple(frame.columns)] += 1
        row_counts[len(frame)] += 1
        if rid not in expected_by_run.index:
            problems.append(f"unexpected_run:{rid}")
            continue
        spec = expected_by_run.loc[rid]
        for col, exp in (("run_id", rid), ("condition_id", spec.cell_id),
                         ("tcp_variant", spec.tcp_variant), ("seed", spec.seed),
                         ("data_source", "ns3")):
            observed = set(frame[col].astype(str)) if col != "seed" else set(frame[col].astype(int))
            wanted = {str(exp)} if col != "seed" else {int(exp)}
            if observed != wanted:
                problems.append(f"identity:{rid}:{col}")
        # Onset is randomized, so the pre-treatment portion varies by up to
        # ten seconds.  Treatment itself must remain exactly 2,400 samples.
        if not 2800 <= len(frame) <= 3000:
            problems.append(f"row_count_outside_jitter_window:{rid}:{len(frame)}")
        if frame.duplicated().any():
            problems.append(f"duplicate_full_row:{rid}")
        if frame.duplicated(["sample_index"]).any() or frame.duplicated(["timestamp_ns"]).any():
            problems.append(f"duplicate_index_or_timestamp:{rid}")
        spacing = frame.timestamp_ns.diff().dropna()
        if len(spacing) != len(frame) - 1 or not (spacing == 50_000_000).all():
            problems.append(f"timestamp_grid:{rid}")
        if int(frame.attack_treatment_active.sum()) != 2400:
            problems.append(f"treatment_rows:{rid}")
        if str(frame.traffic_pattern.iloc[0]) == "periodic":
            observed = frame.attack_burst_observed.gt(0)
            transmitted = frame.udp_sent_packets_delta.gt(0)
            mismatch = int((observed != transmitted).sum())
            burst_observation_mismatches += mismatch
            if mismatch:
                problems.append(f"burst_observation_mismatch:{rid}:{mismatch}")
        nulls = frame.isna().sum()
        unexpected_nulls = int(nulls.drop(labels=["analysis_label"], errors="ignore").sum())
        if unexpected_nulls:
            problems.append(f"unexpected_nulls:{rid}:{unexpected_nulls}")
        numeric = frame.select_dtypes(include=[np.number])
        if not np.isfinite(numeric.to_numpy()).all():
            problems.append(f"nonfinite_numeric:{rid}")
        if (frame.throughput_mbps < 0).any() or (frame.cwnd_bytes < 0).any() or (frame.tcp_rto_us <= 0).any():
            problems.append(f"invalid_transport_value:{rid}")
        event_path = args.batch / "evidence" / f"{rid}.events.csv"
        if not event_path.exists():
            problems.append(f"missing_event_log:{rid}")
            event_count = None
        else:
            events = pd.read_csv(event_path)
            if "event_type" not in events:
                problems.append(f"event_schema:{rid}")
                event_count = None
            else:
                types = events.event_type.dropna().astype(str)
                event_types.update(types)
                event_count = int((types == "rto_expiry").sum())
                rto_events += event_count
                expiry_times = events.loc[events.event_type.eq("rto_expiry"), "timestamp_ns"]
                treatment_times = frame.loc[frame.attack_treatment_active.eq(1), "timestamp_ns"]
                within = expiry_times.between(treatment_times.min(), treatment_times.max(), inclusive="both")
                rto_inside_treatment += int(within.sum())
                rto_outside_treatment += int((~within).sum())
        summary_path = args.batch / "work" / f"{rid}.summary.json"
        if not summary_path.exists():
            problems.append(f"missing_summary:{rid}")
        else:
            residual = json.loads(summary_path.read_text()).get("udp_uid_residual_packets")
            if residual != 0:
                nonzero_uid_residuals.append(f"{rid}:{residual}")
                problems.append(f"udp_uid_residual:{rid}:{residual}")
        run_records.append({
            "run_id": rid,
            "condition_id": str(spec.cell_id),
            "tcp_variant": str(spec.tcp_variant),
            "seed": int(spec.seed),
            "direct_rto_events": event_count,
            "mean_goodput_mbps": float(frame.loc[frame.attack_treatment_active.eq(1), "throughput_mbps"].mean()),
            "achieved_pps": float(frame.attack_achieved_pps.iloc[0]),
        })

    records = pd.DataFrame(run_records)
    expected_cells = set(stage_cells.cell_id)
    actual_cells = set(records.condition_id)
    balance = records.groupby(["tcp_variant", "condition_id"]).size().to_dict()
    bad_balance = {f"{a}|{b}": int(n) for (a, b), n in balance.items() if n != 10}
    if bad_balance:
        problems.append("unbalanced_repetitions")

    periodic = stage_cells[stage_cells.condition.eq("periodic")]
    controls = stage_cells[stage_cells.condition.eq("constant")]
    match_errors = []
    for _, row in periodic.iterrows():
        control = controls[(controls.tcp_variant == row.tcp_variant) &
                           (np.isclose(controls.mean_mbps, row.mean_mbps, rtol=0, atol=0.05))]
        if len(control) != 1:
            match_errors.append(str(row.cell_id))
    if match_errors:
        problems.append("unmatched_or_ambiguous_constant_controls")

    report = {
        "batch": str(args.batch),
        "expected_stage2_runs": int(len(expected)),
        "canonical_files": int(len(files)),
        "missing_run_ids": sorted(expected_ids - actual_ids),
        "extra_run_ids": sorted(actual_ids - expected_ids),
        "unique_headers": int(len(headers)),
        "row_count_distribution": {str(k): int(v) for k, v in row_counts.items()},
        "expected_stage2_cells": int(len(expected_cells)),
        "observed_stage2_cells": int(len(actual_cells)),
        "bad_repetition_cells": bad_balance,
        "control_matching_failures": match_errors,
        "direct_rto_events_total": int(rto_events),
        "direct_rto_events_inside_treatment": int(rto_inside_treatment),
        "direct_rto_events_outside_treatment": int(rto_outside_treatment),
        "event_type_counts": dict(sorted(event_types.items())),
        "periodic_burst_observation_mismatch_rows": int(burst_observation_mismatches),
        "nonzero_udp_uid_residuals": nonzero_uid_residuals,
        "mean_goodput_by_variant_mbps": records.groupby("tcp_variant").mean_goodput_mbps.agg(["mean", "min", "max"]).round(6).to_dict(),
        "problems": problems,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
