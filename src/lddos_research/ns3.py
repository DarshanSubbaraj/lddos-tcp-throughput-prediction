from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import math
import random
import tomllib
from typing import Any

import pandas as pd

from .schema import validate_frame


@dataclass(frozen=True)
class Ns3RunSpec:
    run_id: str
    repetition: int
    seed: int
    tcp_variant: str
    condition_id: str
    scenario_class: str
    pattern: str
    period_s: float
    duty_cycle: float
    peak_pps_per_attacker: float
    constant_pps_per_attacker: float
    phase_s: float
    tcp_start_offset_s: float
    attack_onset_offset_s: float


@dataclass(frozen=True)
class V6RunSpec:
    """One immutable row from the pre-registered v6 run matrix."""

    run_id: str
    cell_id: str
    stage: str
    repetition: int
    seed: int
    tcp_variant: str
    min_rto_s: float
    condition: str
    scenario_class: str
    pattern: str
    attacker_count: int
    peak_pps_per_attacker: float
    constant_pps_per_attacker: float
    period_s: float
    duty_cycle: float
    phase_s: float
    attack_onset_offset_s: float


def build_v6_run_specs(
    cell_csv: str | Path,
    run_csv: str | Path,
    *,
    payload_bytes: int = 1400,
    bottleneck_mbps: float = 100.0,
    attacker_count: int = 2,
) -> list[V6RunSpec]:
    """Expand the frozen v6 cell/run matrices into simulator-ready specifications.

    The matrices remain the authority for experimental identity and repetition. Derived
    simulator parameters are computed from the cell's aggregate peak and mean fields;
    schedule fields are never used as model features.
    """
    cells = pd.read_csv(cell_csv, dtype=str).set_index("cell_id")
    runs = pd.read_csv(run_csv, dtype=str)
    required_cells = {"stage", "tcp_variant", "min_rto_ms", "condition", "rho_nominal",
                      "peak_pps_total", "period_ms", "duty", "mean_pps"}
    missing = sorted(required_cells.difference(cells.columns))
    if missing:
        raise ValueError(f"v6 cell matrix missing columns: {missing}")
    required_runs = {"run_id", "cell_id", "stage", "rep", "seed", "tcp_variant", "condition"}
    missing = sorted(required_runs.difference(runs.columns))
    if missing:
        raise ValueError(f"v6 run matrix missing columns: {missing}")
    if runs["run_id"].duplicated().any() or runs["seed"].duplicated().any():
        raise ValueError("v6 run matrix contains duplicate run IDs or seeds")
    if not set(runs["cell_id"]).issubset(set(cells.index)):
        raise ValueError("v6 run matrix contains an unknown cell_id")

    specs: list[V6RunSpec] = []
    for row in runs.to_dict("records"):
        cell = cells.loc[row["cell_id"]].to_dict()
        if row["stage"] != cell["stage"] or row["tcp_variant"] != cell["tcp_variant"]:
            raise ValueError(f"run/cell identity mismatch for {row['run_id']}")
        condition = str(cell["condition"])
        pattern = {"benign": "none", "constant": "constant",
                   "periodic": "periodic", "aperiodic": "aperiodic"}.get(condition)
        if pattern is None:
            raise ValueError(f"Unsupported v6 condition: {condition}")
        period_s = float(cell["period_ms"] or 0) / 1000.0
        duty = float(cell["duty"] or 0)
        peak_total = float(cell["peak_pps_total"] or 0)
        mean_total = float(cell["mean_pps"] or 0)
        if pattern in {"periodic", "aperiodic"}:
            if period_s <= 0 or not 0 < duty < 1 or peak_total <= 0:
                raise ValueError(f"Invalid periodic parameters for {row['run_id']}")
            # Independent deterministic streams; the frozen seeds are clustered
            # by cell, so low-order seed digits must not determine phase.
            phase = random.Random(int(row["seed"]) * 10 + 1).random() * period_s
            onset_offset = random.Random(int(row["seed"]) * 10 + 2).uniform(0.0, 10.0)
        else:
            phase = 0.0
            onset_offset = 0.0
        specs.append(V6RunSpec(
            run_id=str(row["run_id"]), cell_id=str(row["cell_id"]), stage=str(row["stage"]),
            repetition=int(row["rep"]), seed=int(row["seed"]),
            tcp_variant=str(row["tcp_variant"]), min_rto_s=float(cell["min_rto_ms"]) / 1000.0,
            condition=condition,
            scenario_class="benign" if condition == "benign" else condition,
            pattern=pattern,
            attacker_count=0 if condition == "benign" else attacker_count,
            peak_pps_per_attacker=peak_total / attacker_count if attacker_count else 0.0,
            constant_pps_per_attacker=mean_total / attacker_count if attacker_count else 0.0,
            period_s=period_s, duty_cycle=duty, phase_s=phase,
            attack_onset_offset_s=onset_offset,
        ))
    expected = len(cells) * 10
    if len(specs) != expected:
        raise ValueError(f"v6 run matrix has {len(specs)} rows; expected {expected}")
    return specs


def load_ns3_config(path: str | Path) -> dict[str, Any]:
    with Path(path).open("rb") as handle:
        config = tomllib.load(handle)
    validate_ns3_config(config)
    return config


def _wire_mbps(pps: float, payload_bytes: int) -> float:
    # IPv4 + UDP headers are included; L2 overhead is intentionally excluded.
    return pps * (payload_bytes + 28) * 8.0 / 1e6


def validate_ns3_config(config: dict[str, Any]) -> None:
    required = {"protocol", "network", "timing", "traffic", "conditions", "acceptance"}
    missing = required.difference(config)
    if missing:
        raise ValueError(f"Missing ns-3 configuration sections: {sorted(missing)}")

    timing = config["timing"]
    for key in ("warmup_s", "measurement_s", "sample_interval_s", "tcp_min_rto_s"):
        if float(timing[key]) <= 0:
            raise ValueError(f"timing.{key} must be positive")
    if not 0 <= float(timing["pre_attack_baseline_s"]) < float(timing["measurement_s"]):
        raise ValueError("pre_attack_baseline_s must be inside the measurement window")
    for key in ("tcp_start_jitter_s", "attack_onset_jitter_s"):
        if float(timing.get(key, 0.0)) < 0:
            raise ValueError(f"timing.{key} cannot be negative")

    protocol = config["protocol"]
    if int(protocol["repetitions"]) < 2:
        raise ValueError("At least two independent repetitions are required")
    if not protocol["tcp_variants"]:
        raise ValueError("At least one TCP variant is required")

    conditions = config["conditions"]
    ids = [item["id"] for item in conditions]
    if len(ids) != len(set(ids)):
        raise ValueError("Condition IDs must be unique")
    required_patterns = {"none", "constant", "periodic"}
    if required_patterns.difference(item["pattern"] for item in conditions):
        raise ValueError("The pilot requires benign, matched-constant, and periodic controls")

    traffic = config["traffic"]
    attackers = int(traffic["attacker_count"])
    payload = int(traffic["payload_bytes"])
    peak_pps = float(traffic["periodic_peak_pps_per_attacker"])
    target_pps = float(traffic["target_average_pps_total"])
    if min(attackers, payload, peak_pps, target_pps) <= 0:
        raise ValueError("Traffic parameters must be positive")

    averages: list[float] = []
    periodic_periods: list[float] = []
    for condition in conditions:
        pattern = condition["pattern"]
        period = float(condition["period_s"])
        duty = float(condition["duty_cycle"])
        if pattern == "none":
            if period != 0 or duty != 0:
                raise ValueError("Benign condition must have zero period and duty cycle")
            continue
        if pattern == "constant":
            if period != 0 or duty != 1:
                raise ValueError("Constant control must use period=0 and duty_cycle=1")
            averages.append(target_pps)
            continue
        if period <= 0 or not 0 < duty < 1:
            raise ValueError("Periodic conditions require positive period and duty in (0, 1)")
        if float(timing["sample_interval_s"]) > period / 4:
            raise ValueError("Sampling must provide at least four samples per shortest period")
        average_pps = attackers * peak_pps * duty
        averages.append(average_pps)
        periodic_periods.append(period)

    relative_tolerance = float(config["acceptance"]["average_load_relative_tolerance"])
    if any(not math.isclose(value, target_pps, rel_tol=relative_tolerance) for value in averages):
        raise ValueError("Constant and periodic treatments must have equal average offered load")

    average_mbps = _wire_mbps(target_pps, payload)
    bottleneck = float(config["network"]["bottleneck_mbps"])
    max_fraction = float(config["acceptance"]["maximum_average_attack_fraction_of_bottleneck"])
    if average_mbps >= bottleneck * max_fraction:
        raise ValueError("Average attack load is too high to qualify as the declared low-rate pilot")
    peak_mbps = _wire_mbps(attackers * peak_pps, payload)
    minimum_tcp_utilization = float(
        config["acceptance"].get("minimum_benign_tcp_utilization", 0.90)
    )
    if peak_mbps + bottleneck * minimum_tcp_utilization <= bottleneck:
        raise ValueError(
            "Periodic on-burst load plus the declared benign TCP utilization must exceed the bottleneck"
        )

    network = config["network"]
    tcp_buffer_bytes = int(network["tcp_buffer_bytes"])
    approximate_rtt_s = 2.0 * (
        float(network["bottleneck_delay_ms"]) + 2.0 * float(network["access_delay_ms"])
    ) / 1000.0
    bandwidth_delay_product = bottleneck * 1e6 / 8.0 * approximate_rtt_s
    if tcp_buffer_bytes < 2.0 * bandwidth_delay_product:
        raise ValueError(
            "network.tcp_buffer_bytes must be at least twice the approximate bottleneck BDP"
        )

    min_rto = float(timing["tcp_min_rto_s"])
    if not any(math.isclose(period, min_rto, abs_tol=1e-12) for period in periodic_periods):
        raise ValueError("One periodic condition must be explicitly aligned with configured MinRTO")
    if not any(not math.isclose(period, min_rto, rel_tol=0.2) for period in periodic_periods):
        raise ValueError("One periodic timing control must be separated from MinRTO")


def build_run_specs(config: dict[str, Any]) -> list[Ns3RunSpec]:
    traffic = config["traffic"]
    attackers = int(traffic["attacker_count"])
    target_pps = float(traffic["target_average_pps_total"])
    constant_pps = target_pps / attackers
    peak_pps = float(traffic["periodic_peak_pps_per_attacker"])
    specs: list[Ns3RunSpec] = []
    for repetition in range(1, int(config["protocol"]["repetitions"]) + 1):
        repetition_rng = random.Random(70_000 + repetition)
        tcp_start_offset_s = 0.1 + repetition_rng.uniform(
            0.0, float(config["timing"].get("tcp_start_jitter_s", 0.0))
        )
        onset_jitter = float(config["timing"].get("attack_onset_jitter_s", 0.0))
        attack_onset_offset_s = repetition_rng.uniform(-onset_jitter, onset_jitter)
        for tcp_index, tcp_variant in enumerate(config["protocol"]["tcp_variants"]):
            for condition_index, condition in enumerate(config["conditions"]):
                seed = 10_000 + repetition * 100 + tcp_index * 10 + condition_index
                run_id = f"ns3-r{repetition:02d}-{tcp_variant.lower()}-{condition['id']}"
                period_s = float(condition["period_s"])
                phase_s = random.Random(seed).uniform(0.0, period_s) if period_s else 0.0
                specs.append(Ns3RunSpec(
                    run_id=run_id,
                    repetition=repetition,
                    seed=seed,
                    tcp_variant=str(tcp_variant),
                    condition_id=str(condition["id"]),
                    scenario_class=str(condition["scenario_class"]),
                    pattern=str(condition["pattern"]),
                    period_s=period_s,
                    duty_cycle=float(condition["duty_cycle"]),
                    peak_pps_per_attacker=peak_pps,
                    constant_pps_per_attacker=constant_pps,
                    phase_s=phase_s,
                    tcp_start_offset_s=tcp_start_offset_s,
                    attack_onset_offset_s=attack_onset_offset_s,
                ))
    return specs


def validate_ns3_csv(csv_path: str | Path, config: dict[str, Any], spec: Ns3RunSpec) -> list[str]:
    frame = pd.read_csv(csv_path)
    problems = [f"{issue.severity}:{issue.code}:{issue.message}" for issue in
                validate_frame(frame, float(config["timing"]["sample_interval_s"]))]
    expected = {
        "run_id": spec.run_id,
        "condition_id": spec.condition_id,
        "scenario_class": spec.scenario_class,
    }
    for column, value in expected.items():
        if column not in frame or set(frame[column].astype(str)) != {value}:
            problems.append(f"fatal:identity:{column} does not match run specification")
    minimum = int(config["acceptance"]["minimum_rows_per_run"])
    maximum = int(config["acceptance"]["maximum_rows_per_run"])
    if not minimum <= len(frame) <= maximum:
        problems.append(f"fatal:row_count:found {len(frame)} rows; expected {minimum}..{maximum}")
    if "data_source" not in frame or set(frame["data_source"].astype(str)) != {"ns3"}:
        problems.append("fatal:provenance:data_source must be ns3")
    if "tcp_rto_us" not in frame or not (frame["tcp_rto_us"] > 0).all():
        problems.append("fatal:tcp_rto:tcp_rto_us must be positive in every row")
    required_v3 = {
        "queue_tcp_drops_delta",
        "queue_udp_drops_delta",
        "queue_other_drops_delta",
        "tcp_loss_state_entries_delta",
    }
    missing_v3 = sorted(required_v3.difference(frame.columns))
    if missing_v3:
        problems.append(f"fatal:instrumentation:protocol v3 requires columns: {missing_v3}")
    else:
        if (frame[list(required_v3)] < 0).any().any():
            problems.append("fatal:instrumentation:drop and loss-state deltas must be non-negative")
    required_v4 = {
        "device_queue_packets",
        "device_tcp_drops_delta",
        "device_udp_drops_delta",
        "device_other_drops_delta",
        "udp_sent_packets_delta",
        "udp_sent_bytes_delta",
        "udp_received_packets_delta",
        "udp_received_bytes_delta",
    }
    missing_v4 = sorted(required_v4.difference(frame.columns))
    if missing_v4:
        problems.append(f"fatal:instrumentation:protocol v4 requires columns: {missing_v4}")
    elif (frame[list(required_v4)] < 0).any().any():
        problems.append("fatal:instrumentation:device and UDP counters must be non-negative")
    schema_version = int(config["protocol"].get("schema_version", 1))
    if schema_version >= 5 and "analysis_label" not in frame.columns:
        problems.append("fatal:metadata:protocol v5 requires analysis_label")
    return problems


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_manifest(
    path: str | Path,
    *,
    config_path: str | Path,
    scenario_path: str | Path,
    csv_path: str | Path,
    spec: Ns3RunSpec,
    command: list[str],
    ns3_version: str,
    validation_problems: list[str],
) -> None:
    payload = {
        "status": "accepted" if not validation_problems else "rejected",
        "run_spec": spec.__dict__,
        "engine": {"name": "ns-3", "version": ns3_version},
        "timebase": "simulation_relative_ns",
        "throughput_measurement": "receiver_application_goodput",
        "acked_bytes_delta_semantics": "compatibility alias for receiver-delivered TCP bytes",
        "retransmits_delta_semantics": "sender_tcp_retransmission_trace_events_per_interval",
        "queue_drop_semantics": "FifoQueueDisc Drop trace classified by IPv4 transport protocol",
        "tcp_loss_state_semantics": (
            "CA_LOSS state entries; ns-3 documents CA_LOSS as RTO-timeout or SACK-reneging "
            "state, not a direct RTO-expiration callback"
        ),
        "command": command,
        "hashes": {
            "config_sha256": sha256_file(config_path),
            "scenario_sha256": sha256_file(scenario_path),
            "csv_sha256": sha256_file(csv_path),
        },
        "validation_problems": validation_problems,
    }
    Path(path).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
