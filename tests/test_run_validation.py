import json
from pathlib import Path

import pandas as pd

from lddos_research.run_validation import _is_controlled_calibration, finalize_run


def test_controlled_calibration_mode_names_are_strictly_validated():
    assert _is_controlled_calibration("Calibration")
    assert _is_controlled_calibration("CalibrationP500")
    assert not _is_controlled_calibration("Pilot")


def test_finalize_accepts_complete_synthetic_run(tmp_path: Path):
    run = tmp_path / "run"
    run.mkdir()
    manifest = {
        "run_id": "benign-r01",
        "measurement_s": 0.15,
        "sample_interval_s": 0.05,
        "active_attackers": 0,
        "burst_rate_pps": 0,
        "attack_duty_cycle": 0,
    }
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (run / "qdisc.txt").write_text("qdisc tbf\nqdisc netem delay 20ms loss 0.1%", encoding="utf-8")
    for attacker_id in range(1, 5):
        (run / f"attacker_{attacker_id}.json").write_text(
            json.dumps({"attacker_id": attacker_id, "active": False}), encoding="utf-8"
        )
    pd.DataFrame({
        "timestamp_ns": [50_000_000, 100_000_000, 150_000_000],
        "monotonic_ns": [50_000_000, 100_000_000, 150_000_000],
        "sample_elapsed_s": [0.05, 0.05, 0.05],
        "run_id": ["benign-r01"] * 3,
        "scenario_class": ["benign"] * 3,
        "condition_id": ["benign"] * 3,
        "attack_treatment_active": [0] * 3,
        "attack_burst_active": [0] * 3,
        "sample_index": [0, 1, 2],
        "segment_id": [0, 0, 0],
        "cwnd_bytes": [1000, 1100, 1200],
        "rtt_ms": [40, 41, 42],
        "rttvar_ms": [2, 2, 2],
        "retransmits_delta": [0, 0, 1],
        "acked_bytes_delta": [500_000, 506_250, 493_750],
        "throughput_mbps": [80, 81, 79],
        "attack_achieved_pps": [0, 0, 0],
    }).to_csv(run / "raw.csv", index=False)

    result = finalize_run(
        run_dir=run, accepted_dir=tmp_path / "accepted", quarantine_dir=tmp_path / "quarantine"
    )
    assert result["status"] == "accepted"
    assert (tmp_path / "accepted" / "benign-r01.csv").exists()


def test_finalize_accepts_windows_powershell_utf8_bom(tmp_path: Path):
    run = tmp_path / "run"
    run.mkdir()
    manifest = {
        "run_id": "benign-bom",
        "attempt_id": "attempt-001",
        "measurement_s": 0.05,
        "sample_interval_s": 0.05,
        "active_attackers": 0,
        "burst_rate_pps": 0,
        "attack_duty_cycle": 0,
    }
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8-sig")
    (run / "qdisc.txt").write_text("qdisc tbf\nqdisc netem delay 20ms loss 0.1%", encoding="utf-8")
    for attacker_id in range(1, 5):
        (run / f"attacker_{attacker_id}.json").write_text(
            json.dumps({"attacker_id": attacker_id, "active": False}), encoding="utf-8-sig"
        )
    pd.DataFrame({
        "timestamp_ns": [50_000_000], "monotonic_ns": [50_000_000],
        "sample_elapsed_s": [0.05],
        "run_id": ["benign-bom"],
        "scenario_class": ["benign"], "condition_id": ["benign"],
        "attack_treatment_active": [0], "attack_burst_active": [0],
        "sample_index": [0], "segment_id": [0], "cwnd_bytes": [1000],
        "rtt_ms": [40], "rttvar_ms": [2], "retransmits_delta": [0],
        "acked_bytes_delta": [500_000],
        "throughput_mbps": [80], "attack_achieved_pps": [0],
    }).to_csv(run / "raw.csv", index=False)
    result = finalize_run(
        run_dir=run, accepted_dir=tmp_path / "accepted", quarantine_dir=tmp_path / "quarantine"
    )
    assert result["status"] == "accepted"


def test_finalize_quarantines_sustained_throughput_above_bottleneck_tolerance(tmp_path: Path):
    run = tmp_path / "run"
    run.mkdir()
    manifest = {
        "run_id": "benign-spike",
        "attempt_id": "attempt-001",
        "measurement_s": 0.1,
        "sample_interval_s": 0.05,
        "active_attackers": 0,
        "burst_rate_pps": 0,
        "attack_duty_cycle": 0,
        "bottleneck_rate": "100mbit",
    }
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (run / "qdisc.txt").write_text(
        "qdisc tbf\nqdisc netem delay 20ms loss 0.1%", encoding="utf-8"
    )
    for attacker_id in range(1, 5):
        (run / f"attacker_{attacker_id}.json").write_text(
            json.dumps({"attacker_id": attacker_id, "active": False}), encoding="utf-8"
        )
    pd.DataFrame({
        "timestamp_ns": [50_000_000, 100_000_000],
        "monotonic_ns": [50_000_000, 100_000_000],
        "sample_elapsed_s": [0.05, 0.05],
        "run_id": ["benign-spike"] * 2,
        "scenario_class": ["benign"] * 2,
        "condition_id": ["benign"] * 2,
        "attack_treatment_active": [0] * 2,
        "attack_burst_active": [0] * 2,
        "sample_index": [0, 1],
        "segment_id": [0, 0],
        "cwnd_bytes": [1000, 1100],
        "rtt_ms": [40, 41],
        "rttvar_ms": [2, 2],
        "retransmits_delta": [0, 0],
        "acked_bytes_delta": [937_500, 937_500],
        "throughput_mbps": [150, 150],
        "attack_achieved_pps": [0, 0],
    }).to_csv(run / "raw.csv", index=False)

    result = finalize_run(
        run_dir=run, accepted_dir=tmp_path / "accepted", quarantine_dir=tmp_path / "quarantine"
    )
    assert result["status"] == "quarantined"
    assert any("sustained one-second throughput" in reason for reason in result["reasons"])
    assert not (tmp_path / "accepted" / "benign-spike.csv").exists()


def test_finalize_quarantines_incomplete_attacker_summary_instead_of_crashing(tmp_path: Path):
    run = tmp_path / "run"
    run.mkdir()
    manifest = {
        "run_id": "interrupted-run",
        "attempt_id": "attempt-001",
        "measurement_s": 0.05,
        "sample_interval_s": 0.05,
        "active_attackers": 0,
        "burst_rate_pps": 0,
        "attack_duty_cycle": 0,
        "bottleneck_rate": "100mbit",
    }
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (run / "qdisc.txt").write_text(
        "qdisc tbf\nqdisc netem delay 20ms loss 0.1%", encoding="utf-8"
    )
    (run / "attacker_1.json").write_text("", encoding="utf-8")
    for attacker_id in range(2, 5):
        (run / f"attacker_{attacker_id}.json").write_text(
            json.dumps({"attacker_id": attacker_id, "active": False}), encoding="utf-8"
        )
    pd.DataFrame({
        "timestamp_ns": [50_000_000],
        "monotonic_ns": [50_000_000],
        "sample_elapsed_s": [0.05],
        "run_id": ["interrupted-run"],
        "scenario_class": ["benign"],
        "condition_id": ["benign"],
        "attack_treatment_active": [0],
        "attack_burst_active": [0],
        "sample_index": [0],
        "segment_id": [0],
        "cwnd_bytes": [1000],
        "rtt_ms": [40],
        "rttvar_ms": [2],
        "retransmits_delta": [0],
        "acked_bytes_delta": [500_000],
        "throughput_mbps": [80],
    }).to_csv(run / "raw.csv", index=False)

    result = finalize_run(
        run_dir=run, accepted_dir=tmp_path / "accepted", quarantine_dir=tmp_path / "quarantine"
    )
    assert result["status"] == "quarantined"
    assert any("attacker_1.json is unreadable or incomplete" in item for item in result["reasons"])


def test_finalize_schema_v5_requires_and_preserves_receiver_evidence(tmp_path: Path):
    run = tmp_path / "run-v5"
    run.mkdir()
    manifest = {
        "schema_version": 5,
        "run_id": "benign-v5-r01",
        "condition_id": "benign",
        "measurement_s": 0.05,
        "sample_interval_s": 0.05,
        "active_attackers": 0,
        "burst_rate_pps": 0,
        "attack_duty_cycle": 0,
    }
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (run / "qdisc.txt").write_text(
        "qdisc tbf\nqdisc netem delay 20ms loss 0.1%", encoding="utf-8"
    )
    (run / "qdisc_after.txt").write_text(
        "qdisc tbf Sent 100 bytes\nqdisc netem Sent 100 bytes", encoding="utf-8"
    )
    (run / "server_summary.json").write_text(
        json.dumps({"received_packets": 0, "received_average_pps": 0}), encoding="utf-8"
    )
    pd.DataFrame({
        "attack_interval_index": [0], "received_packets": [0],
        "received_bytes": [0], "received_pps": [0],
    }).to_csv(run / "attack_received.csv", index=False)
    for attacker_id in range(1, 5):
        (run / f"attacker_{attacker_id}.json").write_text(
            json.dumps({"attacker_id": attacker_id, "active": False}), encoding="utf-8"
        )
    pd.DataFrame({
        "timestamp_ns": [50_000_000], "monotonic_ns": [50_000_000],
        "sample_elapsed_s": [0.05], "run_id": ["benign-v5-r01"],
        "scenario_class": ["benign"], "condition_id": ["benign"],
        "attack_treatment_active": [0], "attack_burst_active": [0],
        "sample_index": [0], "cwnd_bytes": [1000], "rtt_ms": [40],
        "segment_id": [0],
        "rttvar_ms": [2], "retransmits_delta": [0], "acked_bytes_delta": [500_000],
        "throughput_mbps": [80], "attack_achieved_pps": [0],
    }).to_csv(run / "raw.csv", index=False)

    accepted = tmp_path / "accepted"
    result = finalize_run(
        run_dir=run, accepted_dir=accepted, quarantine_dir=tmp_path / "quarantine"
    )
    assert result["status"] == "accepted"
    evidence = accepted / "evidence" / "benign-v5-r01"
    assert (evidence / "server_summary.json").exists()
    assert (evidence / "attack_received.csv").exists()
    assert (evidence / "validation.json").exists()


def test_finalize_schema_v8_requires_overlap_fraction(tmp_path: Path):
    run = tmp_path / "run-v8"
    run.mkdir()
    manifest = {
        "schema_version": 8,
        "run_id": "benign-v8-r01",
        "condition_id": "benign",
        "measurement_s": 0.05,
        "sample_interval_s": 0.05,
        "active_attackers": 0,
        "burst_rate_pps": 0,
        "attack_duty_cycle": 0,
    }
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    pd.DataFrame({
        "timestamp_ns": [50_000_000], "monotonic_ns": [50_000_000],
        "sample_elapsed_s": [0.05], "run_id": ["benign-v8-r01"],
        "scenario_class": ["benign"], "condition_id": ["benign"],
        "attack_treatment_active": [0], "attack_burst_active": [0],
        "sample_index": [0], "segment_id": [0], "cwnd_bytes": [1000],
        "rtt_ms": [40], "rttvar_ms": [2], "retransmits_delta": [0],
        "acked_bytes_delta": [500_000], "throughput_mbps": [80],
    }).to_csv(run / "raw.csv", index=False)

    result = finalize_run(
        run_dir=run, accepted_dir=tmp_path / "accepted", quarantine_dir=tmp_path / "quarantine"
    )
    assert "schema 8 requires attack_overlap_fraction" in result["reasons"]

