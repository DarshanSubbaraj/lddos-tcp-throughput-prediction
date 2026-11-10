from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    args = parser.parse_args()
    batch = args.batch
    files = sorted((batch / "canonical").glob("*.csv"))
    issues: list[str] = []
    rows: list[dict] = []
    seeds: list[int] = []
    for path in files:
        frame = pd.read_csv(path)
        run_id = path.stem
        treatment_rows = int(frame["attack_treatment_active"].sum())
        expected_treatment_rows = 0 if str(frame["traffic_pattern"].iloc[0]) == "none" else 2400
        if treatment_rows != expected_treatment_rows:
            issues.append(f"{run_id}: treatment_rows={treatment_rows},expected={expected_treatment_rows}")
        if frame.duplicated().any():
            issues.append(f"{run_id}: duplicate rows")
        treatment = frame[frame["attack_treatment_active"] == 1]
        if len(treatment) > 1:
            delta = treatment["timestamp_ns"].diff().dropna()
            if len(delta) != 2399 or set(delta) != {50_000_000}:
                issues.append(f"{run_id}: treatment timestamp spacing")
        allowed_nulls = frame["analysis_label"].isna().sum()
        if frame.isna().sum().sum() != allowed_nulls:
            issues.append(f"{run_id}: unexpected nulls")
        seeds.extend(frame["seed"].dropna().astype(int).unique().tolist())
        summary = json.loads((batch / "work" / f"{run_id}.summary.json").read_text())
        residual = int(summary.get("udp_uid_residual_packets", -1))
        if residual != 0:
            issues.append(f"{run_id}: UDP UID residual={residual}")
        treatment = frame[frame["attack_treatment_active"] == 1]
        analysis = treatment if len(treatment) else frame
        periodic = frame[frame["attack_burst_observed"] > 0]
        duty = float(frame["attack_duty_cycle"].iloc[0])
        requested_mean_pps = float(frame["attack_requested_pps"].iloc[0])
        inferred_peak_pps = (requested_mean_pps / duty) if duty > 0 else None
        observed_peak_pps = (
            float((periodic["udp_sent_packets_delta"].astype(float) / 0.05).max())
            if len(periodic) else None
        )
        event_path = batch / "evidence" / f"{run_id}.events.csv"
        direct_rto_events = 0
        event_types = ""
        if event_path.exists():
            events = pd.read_csv(event_path)
            event_types = ";".join(sorted(events["event_type"].dropna().astype(str).unique()))
            direct_rto_events = int((events["event_type"] == "rto_expiry").sum())
        rto_engaged = bool(
            ((analysis["tcp_loss_state_entries_delta"] > 0)
             & (analysis["cwnd_bytes"] == 1448)
             & (analysis["tcp_rto_us"] > 500000)).any()
        )
        rows.append({
            "run_id": run_id,
            "tcp_variant": str(frame["tcp_variant"].iloc[0]),
            "condition_id": str(frame["condition_id"].iloc[0]),
            "rows": len(frame),
            "mean_goodput_mbps": analysis["throughput_mbps"].mean(),
            "median_goodput_mbps": analysis["throughput_mbps"].median(),
            "below_1mbps_fraction": (analysis["throughput_mbps"] < 1).mean(),
            "ca_loss_entries": int(analysis["tcp_loss_state_entries_delta"].sum()),
            "max_rto_us": float(analysis["tcp_rto_us"].max()),
            "rto_engaged": rto_engaged,
            "retransmissions": int(analysis["retransmits_delta"].sum()),
            "achieved_pps": float(frame["attack_achieved_pps"].iloc[0]),
            "requested_mean_pps": requested_mean_pps,
            "inferred_aggregate_peak_pps": inferred_peak_pps,
            "observed_burst_sample_peak_pps": observed_peak_pps,
            "direct_rto_events": direct_rto_events,
            "event_types": event_types,
            "observed_burst_rows": int((frame["attack_burst_observed"] > 0).sum()),
            "schedule_burst_rows": int((frame["attack_burst_active"] > 0).sum()),
        })
    result = pd.DataFrame(rows)
    print(f"files={len(files)}")
    print(f"unique_seeds={len(set(seeds))}")
    print(f"issues={issues}")
    print("cell_counts=")
    print(result.groupby(["tcp_variant", "condition_id"]).size().to_string())
    print("cell_summary=")
    print(result.groupby(["tcp_variant", "condition_id"])[
        ["mean_goodput_mbps", "below_1mbps_fraction", "ca_loss_entries", "max_rto_us", "achieved_pps"]
    ].agg(["count", "mean", "min", "max"]).to_string())
    print("rto_engagement=")
    print(result.groupby(["tcp_variant", "condition_id"])["rto_engaged"].sum().to_string())
    print("direct_rto_events=")
    print(result.groupby(["tcp_variant", "condition_id"])["direct_rto_events"].sum().to_string())
    print("peak_rate_check=")
    print(result[["run_id", "requested_mean_pps", "inferred_aggregate_peak_pps",
                  "observed_burst_sample_peak_pps", "event_types"]].to_string(index=False))
    degenerate = result[(result.mean_goodput_mbps < 1) | (result.below_1mbps_fraction > 0.5)]
    print(f"degenerate_runs={len(degenerate)}")
    result.to_csv(batch / "audit_per_run.csv", index=False)
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
