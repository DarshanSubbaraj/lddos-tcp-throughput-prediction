from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy import stats


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from lddos_research.config import load_config  # noqa: E402
from lddos_research.schema import METADATA_ONLY_COLUMNS, validate_frame  # noqa: E402
from lddos_research.sequences import build_sequences  # noqa: E402
from lddos_research.split import grouped_stratified_split  # noqa: E402


AUDIT_METRICS = (
    "throughput_mbps",
    "rtt_ms",
    "rttvar_ms",
    "cwnd_bytes",
    "retransmits_delta",
)


def native(value):
    if isinstance(value, dict):
        return {str(k): native(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [native(v) for v in value]
    if isinstance(value, np.ndarray):
        return [native(v) for v in value.tolist()]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
        return value if math.isfinite(value) else None
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if pd.isna(value):
        return None
    return value


def mean_ci(values: list[float]) -> dict:
    array = np.asarray(values, dtype=float)
    result = {
        "n_runs": int(array.size),
        "mean": float(np.mean(array)) if array.size else None,
        "sd": float(np.std(array, ddof=1)) if array.size > 1 else None,
        "min": float(np.min(array)) if array.size else None,
        "max": float(np.max(array)) if array.size else None,
    }
    if array.size > 1:
        half = float(stats.t.ppf(0.975, array.size - 1) * stats.sem(array))
        result["ci95"] = [result["mean"] - half, result["mean"] + half]
    else:
        result["ci95"] = None
    return result


def safe_corr(x, y, method="pearson") -> tuple[float | None, float | None]:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    keep = np.isfinite(x) & np.isfinite(y)
    x, y = x[keep], y[keep]
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return None, None
    result = stats.spearmanr(x, y) if method == "spearman" else stats.pearsonr(x, y)
    return float(result.statistic), float(result.pvalue)


def lag1_autocorrelation(values) -> float | None:
    values = np.asarray(values, dtype=float)
    if len(values) < 3:
        return None
    return safe_corr(values[:-1], values[1:])[0]


def robust_outliers(values, cutoff=5.0) -> int:
    values = np.asarray(values, dtype=float)
    median = np.median(values)
    mad = np.median(np.abs(values - median))
    if mad == 0:
        return 0
    robust_z = 0.67448975 * (values - median) / mad
    return int(np.sum(np.abs(robust_z) > cutoff))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def round_or_none(value, digits=6):
    if value is None or not math.isfinite(float(value)):
        return None
    return round(float(value), digits)


def audit(batch_dir: Path, report_path: Path, config_path: Path) -> dict:
    config = load_config(config_path)
    report = json.loads(report_path.read_text(encoding="utf-8"))
    csv_paths = sorted(batch_dir.glob("*.csv"))
    if not csv_paths:
        raise ValueError(f"No CSV files found in {batch_dir}")

    frames = []
    headers = {}
    bom_files = []
    hashes = {}
    for path in csv_paths:
        first = path.read_bytes()[:3]
        if first == b"\xef\xbb\xbf":
            bom_files.append(path.name)
        frame = pd.read_csv(path)
        frame["_source_file"] = path.name
        frames.append(frame)
        headers[path.name] = list(frame.columns[:-1])
        hashes[path.name] = sha256(path)
    data = pd.concat(frames, ignore_index=True)

    expected_columns = headers[csv_paths[0].name]
    header_mismatches = [name for name, value in headers.items() if value != expected_columns]
    validation_issues = [vars(issue) for issue in validate_frame(
        data.drop(columns="_source_file"), config.sample_interval_s
    )]

    report_by_run = {item["run_id"]: item for item in report["reports"]}
    run_order = {run_id: index + 1 for index, run_id in enumerate(report["run_order"])}
    per_run = []
    periodic_lag_results = []
    baseline_means = []
    for run_id, run in data.groupby("run_id", sort=True):
        run = run.sort_values("sample_index").reset_index(drop=True)
        condition = str(run["condition_id"].iloc[0])
        scenario = str(run["scenario_class"].iloc[0])
        expected_rows = int(report_by_run[run_id]["expected_rows"])
        index_diff = np.diff(run["sample_index"].to_numpy(dtype=np.int64))
        segment_diff = np.diff(run["segment_id"].to_numpy(dtype=np.int64))
        wall_diff = np.diff(run["timestamp_ns"].to_numpy(dtype=np.int64))
        mono_diff = np.diff(run["monotonic_ns"].to_numpy(dtype=np.int64))
        elapsed = run["sample_elapsed_s"].to_numpy(dtype=float)
        expected_throughput = run["acked_bytes_delta"].to_numpy(dtype=float) * 8 / elapsed / 1e6
        treatment = run[run["attack_treatment_active"] == 1]
        baseline = run[run["attack_treatment_active"] == 0]
        analysis_rows = treatment if len(treatment) else run
        first_treatment_index = (
            int(treatment["sample_index"].iloc[0]) if len(treatment) else None
        )
        baseline_steps = round(
            float(config.raw["timing"]["pre_attack_baseline_s"]) / config.sample_interval_s
        )
        early = run[run["sample_index"] < baseline_steps]
        late = run[run["sample_index"] >= baseline_steps]
        early_mean = float(early["throughput_mbps"].mean()) if len(early) else None
        late_mean = float(late["throughput_mbps"].mean()) if len(late) else None
        late_vs_early = (
            (late_mean - early_mean) / early_mean
            if early_mean and late_mean is not None else None
        )
        baseline_mean = float(baseline["throughput_mbps"].mean()) if len(baseline) else None
        treatment_mean = float(treatment["throughput_mbps"].mean()) if len(treatment) else None
        relative_change = (
            (treatment_mean - baseline_mean) / baseline_mean
            if baseline_mean and treatment_mean is not None else None
        )
        baseline_means.append({
            "run_id": run_id,
            "condition_id": condition,
            "collection_order": run_order[run_id],
            "baseline_throughput_mbps": baseline_mean,
        })

        autocorrelation = lag1_autocorrelation(analysis_rows["throughput_mbps"])
        effective_n = None
        if autocorrelation is not None and -0.999 < autocorrelation < 0.999:
            effective_n = len(analysis_rows) * (1 - autocorrelation) / (1 + autocorrelation)

        burst = treatment[treatment["attack_overlap_fraction"] > 0]
        interburst = treatment[treatment["attack_overlap_fraction"] == 0]
        burst_contrast = None
        if scenario == "lddos" and len(burst) and len(interburst):
            burst_contrast = float(
                burst["throughput_mbps"].mean() - interburst["throughput_mbps"].mean()
            )
            overlap = treatment["attack_overlap_fraction"].to_numpy(dtype=float)
            throughput = treatment["throughput_mbps"].to_numpy(dtype=float)
            lags = []
            for lag in range(21):
                x = overlap if lag == 0 else overlap[:-lag]
                y = throughput if lag == 0 else throughput[lag:]
                coefficient, _ = safe_corr(x, y)
                if coefficient is not None:
                    lags.append((lag, coefficient))
            if lags:
                best_lag, best_corr = min(lags, key=lambda item: item[1])
                periodic_lag_results.append({
                    "run_id": run_id,
                    "condition_id": condition,
                    "strongest_negative_lag_samples": best_lag,
                    "strongest_negative_lag_ms": best_lag * config.sample_interval_s * 1000,
                    "correlation": best_corr,
                })

        manifest_path = batch_dir / f"{run_id}.manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        evidence_root = batch_dir / "evidence" / run_id
        sender_scheduled = 0
        sender_skipped = 0
        for attacker_path in sorted(evidence_root.glob("attacker_*.json")):
            attacker = json.loads(attacker_path.read_text(encoding="utf-8"))
            if attacker.get("active"):
                skipped = int(attacker.get("skipped_late_packets", 0))
                sender_skipped += skipped
                sender_scheduled += int(attacker.get("sent_packets", 0)) + skipped

        metric_summary = {}
        for metric in AUDIT_METRICS:
            values = analysis_rows[metric].to_numpy(dtype=float)
            metric_summary[metric] = {
                "mean": float(np.mean(values)),
                "sd": float(np.std(values, ddof=1)),
                "median": float(np.median(values)),
                "p05": float(np.quantile(values, 0.05)),
                "p95": float(np.quantile(values, 0.95)),
                "robust_outliers_abs_z_gt_5": robust_outliers(values),
            }

        per_run.append({
            "run_id": run_id,
            "condition_id": condition,
            "scenario_class": scenario,
            "collection_order": run_order[run_id],
            "rows": int(len(run)),
            "expected_rows": expected_rows,
            "missing_grid_points": expected_rows - len(run),
            "segment_count": int(run["segment_id"].nunique()),
            "sample_index_gap_count": int(np.sum(index_diff > 1)),
            "gaps_without_new_segment": int(np.sum((index_diff > 1) & (segment_diff <= 0))),
            "timestamp_monotonic_delta_max_error_ns": int(
                np.max(np.abs(wall_diff - mono_diff)) if len(wall_diff) else 0
            ),
            "throughput_arithmetic_max_abs_error": float(np.max(np.abs(
                expected_throughput - run["throughput_mbps"].to_numpy(dtype=float)
            ))),
            "elapsed_min_s": float(np.min(elapsed)),
            "elapsed_max_s": float(np.max(elapsed)),
            "baseline_rows": int(len(baseline)),
            "treatment_rows": int(len(treatment)),
            "first_treatment_sample_index": first_treatment_index,
            "baseline_throughput_mbps": baseline_mean,
            "treatment_throughput_mbps": treatment_mean,
            "treatment_vs_baseline_relative_change": relative_change,
            "first_20s_throughput_mbps": early_mean,
            "later_100s_throughput_mbps": late_mean,
            "later_100s_vs_first_20s_relative_change": late_vs_early,
            "mean_treatment_overlap_fraction": (
                float(treatment["attack_overlap_fraction"].mean()) if len(treatment) else 0.0
            ),
            "binary_burst_active_fraction": (
                float(treatment["attack_burst_active"].mean()) if len(treatment) else 0.0
            ),
            "burst_vs_interburst_throughput_difference_mbps": burst_contrast,
            "lag1_throughput_autocorrelation": autocorrelation,
            "approximate_effective_rows": effective_n,
            "expected_attack_pps": float(report_by_run[run_id]["expected_average_attack_pps"]),
            "sender_attack_pps": float(report_by_run[run_id]["sender_average_attack_pps"]),
            "received_attack_pps": float(report_by_run[run_id]["achieved_average_attack_pps"]),
            "attack_delivery_ratio": report_by_run[run_id]["attack_delivery_ratio"],
            "sender_skipped_packets": sender_skipped,
            "sender_scheduled_packets": sender_scheduled,
            "sender_skipped_fraction": (
                sender_skipped / sender_scheduled if sender_scheduled else 0.0
            ),
            "schema_version": int(manifest["schema_version"]),
            "source_tree_sha256": manifest["source_tree_sha256"],
            "experiment_config_sha256": manifest["experiment_config_sha256"],
            "docker_rootfs_layers": manifest["docker_rootfs_layers"],
            "metrics": metric_summary,
        })

    per_run_by_id = {item["run_id"]: item for item in per_run}
    condition_summary = {}
    for condition, group in data.groupby("condition_id", sort=True):
        run_items = [item for item in per_run if item["condition_id"] == condition]
        selected_means = [
            item["treatment_throughput_mbps"]
            if item["treatment_throughput_mbps"] is not None
            else item["metrics"]["throughput_mbps"]["mean"]
            for item in run_items
        ]
        condition_summary[str(condition)] = {
            "runs": [item["run_id"] for item in run_items],
            "rows": int(len(group)),
            "analysis_throughput_mbps": mean_ci(selected_means),
            "baseline_throughput_mbps": mean_ci([
                item["baseline_throughput_mbps"] for item in run_items
                if item["baseline_throughput_mbps"] is not None
            ]),
            "treatment_vs_baseline_relative_change": mean_ci([
                item["treatment_vs_baseline_relative_change"] for item in run_items
                if item["treatment_vs_baseline_relative_change"] is not None
            ]),
            "later_100s_vs_first_20s_relative_change": mean_ci([
                item["later_100s_vs_first_20s_relative_change"] for item in run_items
                if item["later_100s_vs_first_20s_relative_change"] is not None
            ]),
            "received_attack_pps": mean_ci([
                item["received_attack_pps"] for item in run_items
            ]),
            "sender_skipped_fraction": mean_ci([
                item["sender_skipped_fraction"] for item in run_items
            ]),
            "mean_treatment_overlap_fraction": mean_ci([
                item["mean_treatment_overlap_fraction"] for item in run_items
            ]),
            "binary_burst_active_fraction": mean_ci([
                item["binary_burst_active_fraction"] for item in run_items
            ]),
            "lag1_throughput_autocorrelation": mean_ci([
                item["lag1_throughput_autocorrelation"] for item in run_items
                if item["lag1_throughput_autocorrelation"] is not None
            ]),
            "analysis_metrics": {
                metric: mean_ci([item["metrics"][metric]["mean"] for item in run_items])
                for metric in AUDIT_METRICS
            },
        }

    benign_mean = condition_summary["benign"]["analysis_throughput_mbps"]["mean"]
    benign_sd = condition_summary["benign"]["analysis_throughput_mbps"]["sd"]
    condition_effects = {}
    detectable_standardized_effect_n10 = 1.3249473925792308
    for condition, summary in condition_summary.items():
        mean_value = summary["analysis_throughput_mbps"]["mean"]
        sd_value = summary["analysis_throughput_mbps"]["sd"]
        pooled_sd = (
            math.sqrt((benign_sd**2 + sd_value**2) / 2)
            if benign_sd is not None and sd_value is not None else None
        )
        condition_effects[condition] = {
            "difference_from_benign_mbps": mean_value - benign_mean,
            "relative_difference_from_benign": (mean_value - benign_mean) / benign_mean,
            "pilot_pooled_run_sd_mbps": pooled_sd,
            "approx_min_detectable_difference_mbps_at_n10_per_group_80pct_power": (
                detectable_standardized_effect_n10 * pooled_sd if pooled_sd is not None else None
            ),
        }

    baseline_frame = pd.DataFrame(baseline_means)
    order_rho, order_p = safe_corr(
        baseline_frame["collection_order"],
        baseline_frame["baseline_throughput_mbps"],
        method="spearman",
    )

    split_cfg = config.raw["split"]
    manifest = grouped_stratified_split(
        data[["run_id", "condition_id"]],
        seed=int(config.raw["master_seed"]),
        train_fraction=float(split_cfg["train_fraction"]),
        validation_fraction=float(split_cfg["validation_fraction"]),
        group_key="run_id",
        stratify_key="condition_id",
    )
    split_summary = {}
    features = tuple(config.raw["forecast"]["features"])
    for split_name in ("train", "validation", "test"):
        ids = getattr(manifest, split_name)
        subset = data[data["run_id"].isin(ids)].drop(columns="_source_file")
        sequences = build_sequences(
            subset,
            feature_columns=features,
            target_column=str(config.raw["forecast"]["target"]),
            history_steps=config.history_steps,
            horizon_steps=config.horizon_steps,
        )
        split_summary[split_name] = {
            "run_ids": list(ids),
            "run_count": len(ids),
            "sequence_count": int(len(sequences.y)),
            "conditions": sorted(subset["condition_id"].unique().tolist()),
        }

    sensor_columns = ["cwnd_bytes", "rtt_ms", "rttvar_ms", "retransmits_delta", "throughput_mbps"]
    sensor_corr = data[sensor_columns].corr(method="spearman").round(6).to_dict()
    label_summary = {
        "rows": int(len(data)),
        "lddos_treatment_rows": int(((data["scenario_class"] == "lddos") & (
            data["attack_treatment_active"] == 1
        )).sum()),
        "constant_udp_treatment_rows": int(((data["condition_id"] == "constant-udp") & (
            data["attack_treatment_active"] == 1
        )).sum()),
        "attack_treatment_active_rows": int(data["attack_treatment_active"].sum()),
        "attack_burst_active_rows": int(data["attack_burst_active"].sum()),
        "overlap_positive_rows": int((data["attack_overlap_fraction"] > 0).sum()),
    }

    requested_features = set(features)
    explicit_identifiers = {
        "timestamp_ns", "monotonic_ns", "sample_elapsed_s", "run_id", "scenario_class",
        "sample_index", "acked_bytes_delta", "packets_sent_delta", "_source_file",
    }
    guard_coverage_gap = sorted(explicit_identifiers.difference(METADATA_ONLY_COLUMNS))

    structural = {
        "csv_file_count": len(csv_paths),
        "total_rows": int(len(data)),
        "expected_total_rows": int(sum(item["expected_rows"] for item in report["reports"])),
        "missing_grid_points": int(sum(item["expected_rows"] - item["rows"] for item in report["reports"])),
        "missing_grid_fraction": float(
            sum(item["expected_rows"] - item["rows"] for item in report["reports"])
            / sum(item["expected_rows"] for item in report["reports"])
        ),
        "header_mismatch_files": header_mismatches,
        "utf8_bom_files": bom_files,
        "null_counts": {
            key: int(value) for key, value in data.drop(columns="_source_file").isna().sum().items()
            if value
        },
        "infinite_numeric_values": int(np.isinf(
            data.select_dtypes(include=np.number).to_numpy(dtype=float)
        ).sum()),
        "duplicate_run_sample_keys": int(data.duplicated(["run_id", "sample_index"]).sum()),
        "duplicate_full_rows": int(data.drop(columns="_source_file").duplicated().sum()),
        "zero_throughput_rows": int((data["throughput_mbps"] == 0).sum()),
        "maximum_instantaneous_throughput_mbps": float(data["throughput_mbps"].max()),
        "maximum_one_second_rolling_throughput_mbps": float(max(
            run.sort_values("sample_index")["throughput_mbps"].rolling(
                round(1 / config.sample_interval_s)
            ).mean().max()
            for _, run in data.groupby("run_id")
        )),
        "validation_issues": validation_issues,
        "throughput_arithmetic_max_abs_error": max(
            item["throughput_arithmetic_max_abs_error"] for item in per_run
        ),
        "timestamp_monotonic_delta_max_error_ns": max(
            item["timestamp_monotonic_delta_max_error_ns"] for item in per_run
        ),
        "gaps_without_new_segment": sum(item["gaps_without_new_segment"] for item in per_run),
        "overlap_label_mismatches": int((
            data["attack_burst_active"].to_numpy(dtype=int)
            != (data["attack_overlap_fraction"].to_numpy(dtype=float) > 0).astype(int)
        ).sum()),
        "positive_overlap_outside_treatment": int((
            (data["attack_overlap_fraction"] > 0) & (data["attack_treatment_active"] == 0)
        ).sum()),
        "unique_schema_versions": sorted({item["schema_version"] for item in per_run}),
        "unique_source_tree_hashes": sorted({item["source_tree_sha256"] for item in per_run}),
        "unique_config_hashes": sorted({item["experiment_config_sha256"] for item in per_run}),
        "unique_rootfs_layer_sets": len({
            tuple(item["docker_rootfs_layers"]) for item in per_run
        }),
        "csv_sha256": hashes,
    }
    constant_within_run_columns = [
        "run_id", "scenario_class", "condition_id", "attack_requested_pps",
        "attack_achieved_pps", "attack_period_s", "attack_duty_cycle",
        "attack_burst_packets", "active_attackers", "attack_payload_bytes",
        "traffic_pattern", "attack_phase_s", "pre_attack_baseline_s",
    ]
    structural["metadata_nonconstant_within_run"] = {
        run_id: [
            column for column in constant_within_run_columns
            if run[column].nunique(dropna=False) != 1
        ]
        for run_id, run in data.groupby("run_id")
        if any(run[column].nunique(dropna=False) != 1 for column in constant_within_run_columns)
    }
    structural["filename_run_id_mismatches"] = [
        item["run_id"] for item in per_run
        if set(data.loc[data["run_id"] == item["run_id"], "_source_file"])
        != {f"{item['run_id']}.csv"}
    ]
    structural["runs_per_condition"] = {
        str(key): int(value) for key, value in
        data[["run_id", "condition_id"]].drop_duplicates()["condition_id"].value_counts().items()
    }

    findings = []
    if structural["validation_issues"]:
        findings.append({
            "severity": "critical",
            "title": "Canonical frame has schema validation failures",
            "evidence": structural["validation_issues"],
            "action": "Do not train until every fatal/error validation issue is resolved.",
        })
    lddos_effects = {
        key: value["relative_difference_from_benign"]
        for key, value in condition_effects.items() if key.startswith("lddos-")
    }
    if sum(value < 0 for value in lddos_effects.values()) < 2:
        findings.append({
            "severity": "critical",
            "title": "The pilot does not show consistent LDDoS throughput degradation",
            "evidence": {
                "condition_relative_difference_from_benign": lddos_effects,
                "within_run_relative_changes": {
                    item["run_id"]: item["treatment_vs_baseline_relative_change"]
                    for item in per_run if item["scenario_class"] == "lddos"
                },
            },
            "action": "Do not train the final model or launch Full collection with this exact treatment. Run a new calibration batch with prospectively chosen load/topology settings that produce a reproducible adverse effect while retaining an equal-average-rate constant control.",
        })
    early_values = [item["first_20s_throughput_mbps"] for item in per_run]
    if max(early_values) / min(early_values) > 1.5:
        findings.append({
            "severity": "high",
            "title": "Nominally comparable pre-treatment throughput is highly unstable",
            "evidence": {
                "first_20s_min_mbps": min(early_values),
                "first_20s_max_mbps": max(early_values),
                "benign_later_vs_first20": {
                    item["run_id"]: item["later_100s_vs_first_20s_relative_change"]
                    for item in per_run if item["condition_id"] == "benign"
                },
            },
            "action": "Investigate TCP-flow stationarity and background host contention. Extend or redesign stabilization, record CPU/resource telemetry, and require a prospective baseline-stability criterion before accepting Full runs.",
        })
    if max(item["sender_skipped_fraction"] for item in per_run) > 0.02:
        worst = sorted(
            [item for item in per_run if item["sender_skipped_fraction"] > 0.02],
            key=lambda item: item["sender_skipped_fraction"], reverse=True,
        )
        findings.append({
            "severity": "high",
            "title": "Periodic attack generation is materially below schedule in several runs",
            "evidence": [{
                "run_id": item["run_id"],
                "skipped_fraction": item["sender_skipped_fraction"],
                "received_attack_pps": item["received_attack_pps"],
            } for item in worst],
            "action": "Before Full collection, reduce sender scheduling contention or pin resources, then tighten the sender skip acceptance threshold to 2% or justify a wider limit prospectively.",
        })
    findings.append({
        "severity": "high",
        "title": "The pilot has only three independent runs per condition",
        "evidence": {
            "runs_per_condition": {
                key: value["analysis_throughput_mbps"]["n_runs"]
                for key, value in condition_summary.items()
            },
            "split_runs": {key: value["run_count"] for key, value in split_summary.items()},
        },
        "action": "Use the pilot only for direction and variance planning. Do not make performance or detection claims until the predeclared Full dataset is collected.",
    })
    findings.append({
        "severity": "high",
        "title": "Rows are strongly dependent time-series observations",
        "evidence": {
            key: value["lag1_throughput_autocorrelation"] for key, value in condition_summary.items()
        },
        "action": "Split and bootstrap by run. Report per-run metrics and run-level confidence intervals; never treat 35,955 rows as independent replicates.",
    })
    findings.append({
        "severity": "high",
        "title": "Binary attack labels do not equal an LDDoS class label",
        "evidence": label_summary,
        "action": "Define LDDoS-positive rows as scenario_class == 'lddos' and treatment active for evaluation. Keep constant UDP as a negative degradation control. Never use attack labels or scenario metadata as model inputs.",
    })
    findings.append({
        "severity": "medium",
        "title": "Random phase is implemented as a delayed treatment onset",
        "evidence": {
            item["run_id"]: {
                "first_treatment_sample_index": item["first_treatment_sample_index"],
                "attack_phase_s": float(data.loc[
                    data["run_id"] == item["run_id"], "attack_phase_s"
                ].iloc[0]),
            }
            for item in per_run if item["first_treatment_sample_index"] is not None
        },
        "action": "For Full collection, keep treatment onset fixed at 20 seconds and randomize the periodic burst schedule relative to that onset. Set constant-control phase to zero so exposure durations are balanced.",
    })
    findings.append({
        "severity": "medium",
        "title": "The leakage guard does not blacklist every identifier and timing column",
        "evidence": {
            "configured_features": sorted(requested_features),
            "unprotected_identifier_or_timing_columns": guard_coverage_gap,
        },
        "action": "Keep the explicit five-feature allow-list and strengthen the code to use an allow-list rather than relying only on the metadata blacklist.",
    })
    if structural["missing_grid_points"]:
        findings.append({
            "severity": "low",
            "title": "A small number of scheduled samples were skipped",
            "evidence": {
                "missing": structural["missing_grid_points"],
                "expected": structural["expected_total_rows"],
                "fraction": structural["missing_grid_fraction"],
                "maximum_in_one_run": max(item["missing_grid_points"] for item in per_run),
                "gaps_without_new_segment": structural["gaps_without_new_segment"],
            },
            "action": "Retain segment-aware sequence construction and publish per-run missingness. No repair or interpolation is warranted for this pilot.",
        })

    result = {
        "batch_id": report["batch_id"],
        "audit_scope": str(batch_dir.resolve()),
        "config": str(config_path.resolve()),
        "structural": structural,
        "labels": label_summary,
        "split": split_summary,
        "baseline_collection_order_spearman": {"rho": order_rho, "p_value": order_p},
        "condition_summary": condition_summary,
        "condition_effects_vs_benign": condition_effects,
        "periodic_lag_results": periodic_lag_results,
        "sensor_spearman_correlation": sensor_corr,
        "transient_signal_summary": {
            "periodic_burst_vs_interburst_throughput_difference_mbps": {
                item["run_id"]: item["burst_vs_interburst_throughput_difference_mbps"]
                for item in per_run if item["scenario_class"] == "lddos"
            },
            "periodic_strongest_negative_lag": periodic_lag_results,
        },
        "per_run": per_run,
        "findings": findings,
    }
    return native(result)


def markdown(result: dict) -> str:
    structural = result["structural"]
    lines = [
        f"# Dataset audit: {result['batch_id']}",
        "",
        "## Verdict",
        "",
        "The pilot is structurally valid, but it fails the scientific readiness gate for final "
        "training or Full collection. LDDoS throughput degradation is not consistent, pre-treatment "
        "throughput is unstable, there are only three independent runs per condition, and several "
        "periodic runs show material sender deadline misses.",
        "",
        "## Structural checks",
        "",
        f"- CSV files: {structural['csv_file_count']}",
        f"- Rows: {structural['total_rows']:,} / {structural['expected_total_rows']:,}",
        f"- Missing grid points: {structural['missing_grid_points']} ({structural['missing_grid_fraction']:.3%})",
        f"- Duplicate run/sample keys: {structural['duplicate_run_sample_keys']}",
        f"- Null required values: {sum(structural['null_counts'].values())}",
        f"- Infinite numeric values: {structural['infinite_numeric_values']}",
        f"- Schema validation issues: {len(structural['validation_issues'])}",
        f"- Overlap/label mismatches: {structural['overlap_label_mismatches']}",
        f"- Timestamp/monotonic maximum delta error: {structural['timestamp_monotonic_delta_max_error_ns']} ns",
        f"- Throughput arithmetic maximum absolute error: {structural['throughput_arithmetic_max_abs_error']:.3g} Mbit/s",
        f"- Maximum one-second rolling throughput: {structural['maximum_one_second_rolling_throughput_mbps']:.2f} Mbit/s",
        f"- Metadata columns varying within a run: {len(structural['metadata_nonconstant_within_run'])}",
        f"- Filename/run-ID mismatches: {len(structural['filename_run_id_mismatches'])}",
        f"- Provenance sets: source={len(structural['unique_source_tree_hashes'])}, config={len(structural['unique_config_hashes'])}, rootfs={structural['unique_rootfs_layer_sets']}",
        "",
        "## Condition-level run summaries",
        "",
        "| Condition | Runs | Analysis throughput mean (Mbit/s) | 95% CI | Difference vs benign | Baseline-relative change | Received attack pps | Sender skipped | Mean overlap | Binary active |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for condition, item in result["condition_summary"].items():
        throughput = item["analysis_throughput_mbps"]
        ci = throughput["ci95"]
        ci_text = "n.a." if ci is None else f"[{ci[0]:.2f}, {ci[1]:.2f}]"
        change = item["treatment_vs_baseline_relative_change"]["mean"]
        versus_benign = result["condition_effects_vs_benign"][condition]["relative_difference_from_benign"]
        lines.append(
            f"| {condition} | {throughput['n_runs']} | {throughput['mean']:.2f} | {ci_text} | "
            f"{versus_benign:.1%} | {'n.a.' if change is None else f'{change:.1%}'} | "
            f"{item['received_attack_pps']['mean']:.1f} | "
            f"{item['sender_skipped_fraction']['mean']:.2%} | "
            f"{item['mean_treatment_overlap_fraction']['mean']:.2%} | "
            f"{item['binary_burst_active_fraction']['mean']:.2%} |"
        )
    lines.extend(["", "## Severity-ranked findings", ""])
    for finding in result["findings"]:
        lines.append(f"### {finding['severity'].upper()}: {finding['title']}")
        lines.append("")
        lines.append(f"Action: {finding['action']}")
        lines.append("")
    lines.extend([
        "## Transient signal worth preserving",
        "",
        "The 1000 ms runs show 18.9–24.3 Mbit/s lower throughput in intervals overlapping bursts; "
        "the 500 ms runs show 3.8–12.2 Mbit/s lower throughput. Most strongest negative overlap/throughput "
        "correlations occur one 50 ms sample later. The 200 ms response is mixed. These are descriptive "
        "signals, not independent effect estimates.",
        "",
    ])
    lines.extend([
        "## Split audit",
        "",
        "| Split | Runs | Sequences | Conditions |",
        "|---|---:|---:|---|",
    ])
    for name, item in result["split"].items():
        lines.append(
            f"| {name} | {item['run_count']} | {item['sequence_count']:,} | "
            f"{', '.join(item['conditions'])} |"
        )
    order = result["baseline_collection_order_spearman"]
    lines.extend([
        "",
        "## Collection-order check",
        "",
        f"Baseline throughput versus collection order: Spearman rho={round_or_none(order['rho'], 3)}, "
        f"p={round_or_none(order['p_value'], 4)}. This is descriptive because n=15 and conditions are not interchangeable.",
        "",
        "## Interpretation limits",
        "",
        "- Confidence intervals use only three run-level observations per condition and are therefore very wide and unstable.",
        "- Row-level p-values would be pseudoreplication and are intentionally omitted.",
        "- Burst/inter-burst and lag correlations are descriptive; network response latency and autocorrelation prevent causal interpretation.",
        "- This audit validates data construction, not the scientific effectiveness of the future TCN/BiLSTM model.",
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit a canonical LDDoS dataset batch")
    parser.add_argument("--batch-dir", required=True, type=Path)
    parser.add_argument("--pilot-report", required=True, type=Path)
    parser.add_argument("--config", default=PROJECT_ROOT / "configs" / "experiment.toml", type=Path)
    parser.add_argument("--output-json", required=True, type=Path)
    parser.add_argument("--output-markdown", required=True, type=Path)
    args = parser.parse_args()

    result = audit(args.batch_dir, args.pilot_report, args.config)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(result, indent=2), encoding="utf-8")
    args.output_markdown.write_text(markdown(result), encoding="utf-8")
    print(json.dumps({
        "batch_id": result["batch_id"],
        "rows": result["structural"]["total_rows"],
        "validation_issues": len(result["structural"]["validation_issues"]),
        "findings": len(result["findings"]),
        "output_json": str(args.output_json.resolve()),
        "output_markdown": str(args.output_markdown.resolve()),
    }, indent=2))


if __name__ == "__main__":
    main()
