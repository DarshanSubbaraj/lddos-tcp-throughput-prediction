from pathlib import Path

import pandas as pd

from lddos_research.ns3 import build_run_specs, load_ns3_config, validate_ns3_csv


CONFIG = Path(__file__).parents[1] / "configs" / "ns3_pilot.toml"


def test_ns3_protocol_is_balanced_and_factorial():
    config = load_ns3_config(CONFIG)
    specs = build_run_specs(config)
    assert len(specs) == 5 * 2 * 4
    assert len({spec.run_id for spec in specs}) == len(specs)
    for repetition in range(1, 6):
        subset = [spec for spec in specs if spec.repetition == repetition]
        assert {spec.condition_id for spec in subset} == {
            "benign", "constant-matched", "periodic-near-rto", "periodic-off-rto"
        }
        assert {spec.tcp_variant for spec in subset} == {"TcpNewReno", "TcpCubic"}


def test_ns3_average_treatments_are_exactly_matched():
    config = load_ns3_config(CONFIG)
    attackers = config["traffic"]["attacker_count"]
    averages = []
    for spec in build_run_specs(config)[:8]:
        if spec.pattern == "constant":
            averages.append(spec.constant_pps_per_attacker * attackers)
        elif spec.pattern == "periodic":
            averages.append(spec.peak_pps_per_attacker * attackers * spec.duty_cycle)
    assert set(averages) == {2000.0}


def test_ns3_csv_validator_accepts_canonical_simulation_frame(tmp_path):
    config = load_ns3_config(CONFIG)
    config["acceptance"]["minimum_rows_per_run"] = 3
    config["acceptance"]["maximum_rows_per_run"] = 3
    spec = build_run_specs(config)[0]
    frame = pd.DataFrame({
        "timestamp_ns": [50_000_000, 100_000_000, 150_000_000],
        "monotonic_ns": [50_000_000, 100_000_000, 150_000_000],
        "sample_elapsed_s": [0.05, 0.05, 0.05],
        "run_id": [spec.run_id] * 3,
        "scenario_class": [spec.scenario_class] * 3,
        "condition_id": [spec.condition_id] * 3,
        "sample_index": [0, 1, 2],
        "segment_id": [0, 0, 0],
        "attack_treatment_active": [0, 0, 0],
        "attack_burst_active": [0, 0, 0],
        "attack_overlap_fraction": [0.0, 0.0, 0.0],
        "cwnd_bytes": [14000, 15000, 16000],
        "rtt_ms": [42.0, 42.0, 42.0],
        "rttvar_ms": [1.0, 1.0, 1.0],
        "retransmits_delta": [0, 0, 0],
        "acked_bytes_delta": [500000, 500000, 500000],
        "throughput_mbps": [80.0, 80.0, 80.0],
        "tcp_rto_us": [500000.0, 500000.0, 500000.0],
        "queue_tcp_drops_delta": [0, 0, 0],
        "queue_udp_drops_delta": [0, 0, 0],
        "queue_other_drops_delta": [0, 0, 0],
        "tcp_loss_state_entries_delta": [0, 0, 0],
        "device_queue_packets": [0, 0, 0],
        "device_tcp_drops_delta": [0, 0, 0],
        "device_udp_drops_delta": [0, 0, 0],
        "device_other_drops_delta": [0, 0, 0],
        "udp_sent_packets_delta": [0, 0, 0],
        "udp_sent_bytes_delta": [0, 0, 0],
        "udp_received_packets_delta": [0, 0, 0],
        "udp_received_bytes_delta": [0, 0, 0],
        "data_source": ["ns3"] * 3,
    })
    path = tmp_path / "run.csv"
    frame.to_csv(path, index=False)
    assert validate_ns3_csv(path, config, spec) == []
