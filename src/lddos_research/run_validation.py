from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from .schema import TCP_DIAGNOSTIC_COLUMNS, validate_frame


def _is_controlled_calibration(mode: object) -> bool:
    return str(mode).lower() in {"calibration", "calibrationp500"}


def _rate_to_mbps(rate: object) -> float:
    text = str(rate).strip().lower()
    suffixes = (("gbit", 1000.0), ("mbit", 1.0), ("kbit", 0.001))
    for suffix, multiplier in suffixes:
        if text.endswith(suffix):
            return float(text.removesuffix(suffix).strip()) * multiplier
    raise ValueError(f"Unsupported bottleneck rate: {rate!r}")


def finalize_run(
    *,
    run_dir: str | Path,
    accepted_dir: str | Path,
    quarantine_dir: str | Path,
) -> dict:
    source = Path(run_dir)
    manifest_path = source / "manifest.json"
    raw_path = source / "raw.csv"
    qdisc_path = source / "qdisc.txt"
    reasons: list[str] = []
    warnings: list[str] = []
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing run manifest: {manifest_path}")
    # Windows PowerShell 5 writes a BOM for `Set-Content -Encoding utf8`.
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    schema_version = int(manifest.get("schema_version", 1))
    run_id = str(manifest["run_id"])
    attempt_id = str(manifest.get("attempt_id", "attempt-001"))
    expected_rows = round(float(manifest["measurement_s"]) / float(manifest["sample_interval_s"]))

    if not raw_path.exists():
        reasons.append("raw.csv is missing")
        frame = pd.DataFrame()
    else:
        frame = pd.read_csv(raw_path)

    summaries = []
    for attacker_id in range(1, 5):
        path = source / f"attacker_{attacker_id}.json"
        if not path.exists():
            reasons.append(f"attacker_{attacker_id}.json is missing")
            continue
        try:
            summaries.append(json.loads(path.read_text(encoding="utf-8-sig")))
        except (json.JSONDecodeError, OSError, UnicodeError) as error:
            reasons.append(
                f"attacker_{attacker_id}.json is unreadable or incomplete: "
                f"{type(error).__name__}"
            )

    active = [item for item in summaries if item.get("active")]
    if len(active) != int(manifest["active_attackers"]):
        reasons.append(
            f"expected {manifest['active_attackers']} active attacker summaries, found {len(active)}"
        )
    sender_pps = float(sum(
        float(item.get("sender_average_pps", item.get("achieved_average_pps", 0)))
        for item in active
    ))
    scheduled_packets = sum(
        int(item.get("sent_packets", 0)) + int(item.get("skipped_late_packets", 0))
        for item in active
    )
    skipped_late_packets = sum(int(item.get("skipped_late_packets", 0)) for item in active)
    skipped_fraction = skipped_late_packets / scheduled_packets if scheduled_packets else 0.0
    if skipped_fraction > 0.01:
        warnings.append(
            f"sender skipped {skipped_late_packets}/{scheduled_packets} scheduled packets "
            "because their deadlines were missed"
        )
    if skipped_fraction > 0.10:
        reasons.append("sender skipped more than 10% of scheduled packets")
    controlled_calibration = _is_controlled_calibration(manifest.get("mode", ""))
    if controlled_calibration and skipped_fraction >= 0.01:
        reasons.append("calibration sender missed at least 1% of scheduled packet deadlines")
    expected_average_pps = (
        float(manifest["active_attackers"])
        * float(manifest["burst_rate_pps"])
        * float(manifest["attack_duty_cycle"])
    )
    achieved_pps = sender_pps
    server_summary_path = source / "server_summary.json"
    server_intervals_path = source / "attack_received.csv"
    server_summary: dict = {}
    if schema_version >= 5:
        if not server_summary_path.exists():
            reasons.append("server_summary.json is missing")
        else:
            try:
                server_summary = json.loads(server_summary_path.read_text(encoding="utf-8-sig"))
                achieved_pps = float(server_summary["received_average_pps"])
            except (json.JSONDecodeError, KeyError, TypeError, ValueError, OSError) as error:
                reasons.append(f"server_summary.json is invalid: {type(error).__name__}")
        if not server_intervals_path.exists():
            reasons.append("attack_received.csv is missing")
        else:
            try:
                received_intervals = pd.read_csv(server_intervals_path)
                required_server_columns = {
                    "attack_interval_index", "received_packets", "received_bytes", "received_pps"
                }
                if not required_server_columns.issubset(received_intervals.columns):
                    reasons.append("attack_received.csv has missing columns")
                elif server_summary and int(received_intervals["received_packets"].sum()) != int(
                    server_summary["received_packets"]
                ):
                    reasons.append("server interval packet counts do not match server summary")
            except (OSError, ValueError, KeyError) as error:
                reasons.append(f"attack_received.csv is invalid: {type(error).__name__}")

    if expected_average_pps:
        relative_error = abs(sender_pps - expected_average_pps) / expected_average_pps
        if relative_error > 0.10:
            reasons.append(
                f"sender attack rate differs by {relative_error:.1%}: "
                f"expected {expected_average_pps:.3f}, measured {sender_pps:.3f} packet/s"
            )
        if controlled_calibration and relative_error > 0.05:
            reasons.append("calibration sender rate differs from target by more than 5%")
        if schema_version >= 5 and achieved_pps <= 0:
            reasons.append("active attack delivered no packets to the server")
        # A matched constant control should arrive near its target rate. A periodic
        # calibration burst is intentionally designed to overflow the queue, so a
        # lower receiver rate is causal evidence rather than a collection failure;
        # its offered/sender rate is validated separately above.
        if (
            schema_version >= 5
            and controlled_calibration
            and str(manifest.get("traffic_pattern", "")).lower() == "constant"
        ):
            delivered_relative_error = abs(achieved_pps - expected_average_pps) / expected_average_pps
            if delivered_relative_error > 0.05:
                reasons.append("calibration delivered attack rate differs from target by more than 5%")
        delivery_slack_pps = 1.0 / max(float(manifest.get("attack_duration_s", 1.0)), 1e-9)
        if schema_version >= 5 and achieved_pps > sender_pps + delivery_slack_pps:
            reasons.append(
                f"server received rate {achieved_pps:.3f} packet/s exceeds sender rate "
                f"{sender_pps:.3f} packet/s"
            )
    elif achieved_pps != 0:
        reasons.append(f"benign run emitted {achieved_pps:.3f} attack packet/s")

    if not frame.empty:
        frame["attack_achieved_pps"] = achieved_pps
        if schema_version >= 8 and "attack_overlap_fraction" not in frame:
            reasons.append("schema 8 requires attack_overlap_fraction")
        if schema_version >= 9:
            missing_diagnostics = sorted(set(TCP_DIAGNOSTIC_COLUMNS).difference(frame.columns))
            if missing_diagnostics:
                reasons.append(f"schema 9 requires TCP diagnostics: {missing_diagnostics}")
        issues = validate_frame(frame, float(manifest["sample_interval_s"]))
        reasons.extend(
            f"{issue.severity}:{issue.code}:{issue.message}"
            for issue in issues if issue.severity in {"fatal", "error"}
        )
        missing_rows = expected_rows - len(frame)
        maximum_missing_rows = max(2, int(expected_rows * 0.005))
        if missing_rows < 0:
            reasons.append(f"expected at most {expected_rows} rows, found {len(frame)}")
        elif missing_rows > maximum_missing_rows:
            reasons.append(
                f"expected {expected_rows} rows, found {len(frame)}; {missing_rows} missing "
                f"grid points exceeds the limit of {maximum_missing_rows}"
            )
        elif missing_rows:
            warnings.append(
                f"retained {len(frame)}/{expected_rows} scheduled rows after explicitly skipping "
                f"{missing_rows} missed grid points"
            )
        if frame["run_id"].astype(str).nunique() != 1 or str(frame["run_id"].iloc[0]) != run_id:
            reasons.append("CSV run_id does not match manifest")
        if frame["scenario_class"].astype(str).nunique() != 1:
            reasons.append("CSV contains more than one scenario_class")
        if schema_version >= 5 and (
            frame["condition_id"].astype(str).nunique() != 1
            or str(frame["condition_id"].iloc[0]) != str(manifest.get("condition_id", ""))
        ):
            reasons.append("CSV condition_id does not match manifest")
        if not frame["sample_index"].is_monotonic_increasing or frame["sample_index"].duplicated().any():
            reasons.append("sample_index is not strictly increasing")
        if schema_version >= 8:
            wall_delta = np.diff(frame["timestamp_ns"].to_numpy(dtype=np.int64))
            monotonic_delta = np.diff(frame["monotonic_ns"].to_numpy(dtype=np.int64))
            if (wall_delta <= 0).any():
                reasons.append("schema 8 timestamp_ns must be strictly increasing")
            if len(wall_delta) and np.max(np.abs(wall_delta - monotonic_delta)) > 1_000:
                reasons.append(
                    "schema 8 timestamp_ns must track monotonic_ns within 1 microsecond"
                )
        for _, segment in frame.groupby("segment_id", sort=False):
            if len(segment) <= 1:
                continue
            intervals = np.diff(segment["monotonic_ns"].to_numpy(dtype=np.int64)) / 1e9
            expected_interval = float(manifest["sample_interval_s"])
            outside = (intervals < expected_interval * 0.5) | (intervals > expected_interval * 1.5)
            if outside.any():
                reasons.append(
                    f"{int(outside.sum())} sampling intervals are outside "
                    f"[{expected_interval * 0.5:.6f}, {expected_interval * 1.5:.6f}]s"
                )
        if "bottleneck_rate" in manifest:
            bottleneck_mbps = _rate_to_mbps(manifest["bottleneck_rate"])
            maximum_allowed = bottleneck_mbps * 1.25
            window_rows = max(1, round(1.0 / float(manifest["sample_interval_s"])))
            if len(frame) < window_rows:
                sustained = pd.Series([float(frame["throughput_mbps"].mean())])
            else:
                sustained = frame["throughput_mbps"].rolling(window_rows).mean().dropna()
            excessive = sustained > maximum_allowed
            if excessive.any():
                reasons.append(
                    f"{int(excessive.sum())} sustained one-second throughput windows exceed "
                    f"{maximum_allowed:.3f} Mbps for the {bottleneck_mbps:.3f} Mbps bottleneck; "
                    f"observed maximum sustained mean {float(sustained.max()):.3f} Mbps"
                )

    if not qdisc_path.exists():
        reasons.append("qdisc evidence is missing")
    else:
        qdisc = qdisc_path.read_text(encoding="utf-8", errors="replace").lower()
        for marker in ("tbf", "netem", "delay", "loss"):
            if marker not in qdisc:
                reasons.append(f"qdisc evidence does not contain {marker!r}")
        if schema_version >= 9:
            expected_queue_marker = (
                f"configured_queue_limit_packets={int(manifest['queue_limit_packets'])}"
            )
            if expected_queue_marker not in qdisc:
                reasons.append("qdisc evidence does not confirm the configured queue limit")
            if bool(manifest.get("disable_offload")):
                for marker in (
                    "tcp-segmentation-offload: off",
                    "generic-segmentation-offload: off",
                    "generic-receive-offload: off",
                ):
                    if marker not in qdisc:
                        reasons.append(f"qdisc evidence does not confirm {marker!r}")
    qdisc_after_path = source / "qdisc_after.txt"
    if schema_version >= 5:
        if not qdisc_after_path.exists():
            reasons.append("post-run qdisc evidence is missing")
        else:
            qdisc_after = qdisc_after_path.read_text(encoding="utf-8", errors="replace").lower()
            for marker in ("tbf", "netem", "sent"):
                if marker not in qdisc_after:
                    reasons.append(f"post-run qdisc evidence does not contain {marker!r}")

    accepted = not reasons
    destination_root = Path(accepted_dir if accepted else quarantine_dir)
    destination_root.mkdir(parents=True, exist_ok=True)
    artifact_name = run_id if accepted else f"{run_id}-{attempt_id}"
    destination_csv = destination_root / f"{artifact_name}.csv"
    if not frame.empty:
        frame.to_csv(destination_csv, index=False)
    shutil.copy2(manifest_path, destination_root / f"{artifact_name}.manifest.json")
    if accepted and schema_version >= 5:
        evidence_root = destination_root / "evidence" / artifact_name
        evidence_root.mkdir(parents=True, exist_ok=True)
        for evidence_path in (
            qdisc_path, qdisc_after_path, server_summary_path, server_intervals_path,
            *(source / f"attacker_{attacker_id}.json" for attacker_id in range(1, 5)),
        ):
            if evidence_path.exists():
                shutil.copy2(evidence_path, evidence_root / evidence_path.name)
    report = {
        "run_id": run_id,
        "status": "accepted" if accepted else "quarantined",
        "rows": int(len(frame)),
        "expected_rows": expected_rows,
        "expected_average_attack_pps": expected_average_pps,
        "achieved_average_attack_pps": achieved_pps,
        "sender_average_attack_pps": sender_pps,
        "attack_delivery_ratio": achieved_pps / sender_pps if sender_pps else None,
        "reasons": reasons,
        "warnings": warnings,
        "canonical_csv": str(destination_csv) if not frame.empty else None,
    }
    (source / "validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if accepted and schema_version >= 5:
        shutil.copy2(source / "validation.json", evidence_root / "validation.json")
    return report

