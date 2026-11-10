from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np
import pandas as pd


SENSOR_FEATURE_COLUMNS = (
    "cwnd_bytes",
    "rtt_ms",
    "rttvar_ms",
    "retransmits_delta",
)
TARGET_COLUMN = "throughput_mbps"
TCP_DIAGNOSTIC_COLUMNS = (
    "tcp_rto_us",
    "tcp_ca_state",
    "tcp_retransmits_current",
    "tcp_unacked",
    "tcp_sacked",
    "tcp_lost",
    "tcp_delivery_rate_bps",
    "tcp_total_retrans",
    "tcp_backoff",
    "tcp_state",
)
DEFAULT_MODEL_FEATURE_COLUMNS = (*SENSOR_FEATURE_COLUMNS, TARGET_COLUMN)
METADATA_ONLY_COLUMNS = (
    "attack_requested_pps",
    "attack_achieved_pps",
    "attack_period_s",
    "attack_duty_cycle",
    "attack_burst_packets",
    "active_attackers",
    "traffic_pattern",
    "attack_phase_s",
    "pre_attack_baseline_s",
    "condition_id",
    "attack_treatment_active",
    "attack_burst_active",
    "attack_overlap_fraction",
    "segment_id",
)
REQUIRED_COLUMNS = (
    "timestamp_ns",
    "monotonic_ns",
    "sample_elapsed_s",
    "run_id",
    "scenario_class",
    "condition_id",
    "sample_index",
    "segment_id",
    "attack_treatment_active",
    "attack_burst_active",
    *SENSOR_FEATURE_COLUMNS,
    "acked_bytes_delta",
    TARGET_COLUMN,
)


@dataclass(frozen=True)
class ValidationIssue:
    severity: str
    code: str
    message: str


def validate_frame(frame: pd.DataFrame, expected_interval_s: float) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    missing = sorted(set(REQUIRED_COLUMNS).difference(frame.columns))
    if missing:
        return [ValidationIssue("fatal", "missing_columns", f"Missing columns: {missing}")]

    if frame.empty:
        return [ValidationIssue("fatal", "empty", "Dataset contains no rows")]

    if frame[list(REQUIRED_COLUMNS)].isna().any().any():
        issues.append(ValidationIssue("error", "missing_values", "Required columns contain nulls"))

    duplicated = frame.duplicated(["run_id", "sample_index"]).sum()
    if duplicated:
        issues.append(ValidationIssue(
            "fatal", "duplicate_samples", f"Found {int(duplicated)} duplicate run/sample keys"
        ))

    if (frame["sample_index"] < 0).any():
        issues.append(ValidationIssue("fatal", "negative_index", "sample_index cannot be negative"))

    numeric = (*SENSOR_FEATURE_COLUMNS, TARGET_COLUMN)
    values = frame[list(numeric)].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        issues.append(ValidationIssue("fatal", "non_finite", "Features/target must be finite"))
    if (frame[[
        "cwnd_bytes", "rtt_ms", "rttvar_ms", "retransmits_delta",
        "acked_bytes_delta", "sample_elapsed_s", TARGET_COLUMN,
    ]] < 0).any().any():
        issues.append(ValidationIssue("fatal", "negative_measurement", "Physical measurements are negative"))
    drop_diagnostic_columns = [
        column for column in (
            "queue_drops_delta",
            "queue_tcp_drops_delta",
            "queue_udp_drops_delta",
            "queue_other_drops_delta",
            "tcp_loss_state_entries_delta",
        ) if column in frame
    ]
    if drop_diagnostic_columns and (frame[drop_diagnostic_columns] < 0).any().any():
        issues.append(ValidationIssue(
            "fatal", "negative_queue_diagnostic", "Queue/drop diagnostics must be non-negative"
        ))
    present_diagnostics = [column for column in TCP_DIAGNOSTIC_COLUMNS if column in frame]
    if present_diagnostics:
        diagnostics = frame[present_diagnostics].to_numpy(dtype=float)
        if not np.isfinite(diagnostics).all() or (diagnostics < 0).any():
            issues.append(ValidationIssue(
                "fatal", "invalid_tcp_diagnostics",
                "TCP diagnostic fields must be finite and non-negative",
            ))
    if "loss_pct" in frame and ((frame["loss_pct"] < 0) | (frame["loss_pct"] > 100)).any():
        issues.append(ValidationIssue("fatal", "invalid_loss", "loss_pct must be in [0, 100]"))
    for label_column in ("attack_treatment_active", "attack_burst_active", "attack_burst_observed"):
        if label_column not in frame:
            continue
        if not frame[label_column].isin([0, 1]).all():
            issues.append(ValidationIssue(
                "fatal", "invalid_binary_label", f"{label_column} must contain only 0 or 1"
            ))
    if (frame["attack_burst_active"] > frame["attack_treatment_active"]).any():
        issues.append(ValidationIssue(
            "fatal", "inconsistent_attack_labels",
            "attack_burst_active cannot be one when attack_treatment_active is zero",
        ))
    if "attack_overlap_fraction" in frame:
        overlap = frame["attack_overlap_fraction"].to_numpy(dtype=float)
        if not np.isfinite(overlap).all() or ((overlap < 0) | (overlap > 1)).any():
            issues.append(ValidationIssue(
                "fatal", "invalid_attack_overlap",
                "attack_overlap_fraction must be finite and within [0, 1]",
            ))
        else:
            # attack_burst_active is transmission-derived ground truth. It may
            # differ from the analytical schedule overlap at a sample boundary;
            # the overlap remains a diagnostic schedule estimate.
            treatment = frame["attack_treatment_active"].to_numpy(dtype=np.int64)
            if ((overlap > 0) & (treatment == 0)).any():
                issues.append(ValidationIssue(
                    "fatal", "overlap_without_treatment",
                    "attack_overlap_fraction cannot be positive outside treatment",
                ))

    for run_id, run in frame.groupby("run_id", sort=False):
        ordered = run.sort_values("sample_index")
        indices = ordered["sample_index"].to_numpy(dtype=np.int64)
        if len(indices) > 1 and (np.diff(indices) <= 0).any():
            issues.append(ValidationIssue("fatal", "unordered_index", f"Unordered run {run_id}"))
        segments = ordered["segment_id"].to_numpy(dtype=np.int64)
        if (segments < 0).any() or (len(segments) > 1 and (np.diff(segments) < 0).any()):
            issues.append(ValidationIssue(
                "fatal", "invalid_segment_id", f"Non-monotonic segment_id in {run_id}"
            ))
        elapsed = ordered["sample_elapsed_s"].to_numpy(dtype=float)
        expected_throughput = (
            ordered["acked_bytes_delta"].to_numpy(dtype=float) * 8.0 / elapsed / 1e6
        )
        if not np.allclose(
            expected_throughput,
            ordered[TARGET_COLUMN].to_numpy(dtype=float),
            rtol=1e-8,
            atol=1e-8,
        ):
            issues.append(ValidationIssue(
                "fatal", "throughput_arithmetic",
                f"Run {run_id} throughput does not match acknowledged bytes and elapsed time",
            ))
        minimum = expected_interval_s * 0.5
        maximum = expected_interval_s * 1.5
        elapsed_outside = (elapsed < minimum) | (elapsed > maximum)
        if elapsed_outside.any():
            issues.append(ValidationIssue(
                "fatal", "sample_elapsed_out_of_bounds",
                f"Run {run_id} has {int(elapsed_outside.sum())} elapsed values outside "
                f"[{minimum:.6g}, {maximum:.6g}]s",
            ))
        for segment_id, segment in ordered.groupby("segment_id", sort=False):
            timestamps = segment["monotonic_ns"].to_numpy(dtype=np.int64)
            wall_timestamps = segment["timestamp_ns"].to_numpy(dtype=np.int64)
            segment_elapsed = segment["sample_elapsed_s"].to_numpy(dtype=float)
            if len(timestamps) <= 1:
                continue
            delta_s = np.diff(timestamps) / 1e9
            if (delta_s <= 0).any():
                issues.append(ValidationIssue(
                    "fatal", "non_monotonic_time",
                    f"Non-increasing timestamp in {run_id} segment {segment_id}",
                ))
            median = float(np.median(delta_s))
            if abs(median - expected_interval_s) > expected_interval_s * 0.2:
                issues.append(ValidationIssue(
                    "error", "sampling_drift",
                    f"Run {run_id} segment {segment_id} median interval {median:.6g}s, "
                    f"expected {expected_interval_s}s",
                ))
            outside = (delta_s < minimum) | (delta_s > maximum)
            if outside.any():
                issues.append(ValidationIssue(
                    "fatal", "sampling_interval_out_of_bounds",
                    f"Run {run_id} segment {segment_id} has {int(outside.sum())} intervals outside "
                    f"[{minimum:.6g}, {maximum:.6g}]s; observed range "
                    f"[{float(delta_s.min()):.6g}, {float(delta_s.max()):.6g}]s",
                ))
            if not np.allclose(segment_elapsed[1:], delta_s, rtol=1e-6, atol=1e-6):
                issues.append(ValidationIssue(
                    "fatal", "elapsed_timestamp_mismatch",
                    f"Run {run_id} segment {segment_id} sample_elapsed_s disagrees with "
                    "monotonic timestamps",
                ))
            wall_delta_s = np.diff(wall_timestamps) / 1e9
            if (wall_delta_s <= 0).any():
                issues.append(ValidationIssue(
                    "warning", "wall_clock_non_monotonic",
                    f"Run {run_id} has non-increasing Unix-epoch timestamps; "
                    "use monotonic_ns for within-run timing",
                ))
            wall_drift_s = float((wall_timestamps[-1] - wall_timestamps[0]) / 1e9 - delta_s.sum())
            if abs(wall_drift_s) > expected_interval_s:
                issues.append(ValidationIssue(
                    "warning", "wall_clock_drift",
                    f"Run {run_id} wall clock drifted {wall_drift_s:.6g}s relative to monotonic time",
                ))
    return issues


def assert_no_metadata_features(feature_columns: Iterable[str]) -> None:
    leaked = sorted(set(feature_columns).intersection(METADATA_ONLY_COLUMNS))
    if leaked:
        raise ValueError(f"Oracle attack metadata cannot be model features: {leaked}")

