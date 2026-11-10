import pandas as pd

from lddos_research.schema import validate_frame


def valid_frame():
    return pd.DataFrame({
        "timestamp_ns": [0, 50_000_000, 100_000_000],
        "monotonic_ns": [0, 50_000_000, 100_000_000],
        "sample_elapsed_s": [0.05, 0.05, 0.05],
        "run_id": ["r1"] * 3,
        "scenario_class": ["benign"] * 3,
        "condition_id": ["benign"] * 3,
        "attack_treatment_active": [0] * 3,
        "attack_burst_active": [0] * 3,
        "attack_overlap_fraction": [0.0] * 3,
        "sample_index": [0, 1, 2],
        "segment_id": [0, 0, 0],
        "cwnd_bytes": [1000, 1100, 1200],
        "rtt_ms": [40, 41, 42],
        "rttvar_ms": [2, 2, 2],
        "retransmits_delta": [0, 0, 1],
        "acked_bytes_delta": [500_000, 506_250, 493_750],
        "throughput_mbps": [80, 81, 79],
    })


def test_valid_frame_passes():
    assert validate_frame(valid_frame(), 0.05) == []


def test_duplicate_sample_is_fatal():
    frame = valid_frame()
    frame.loc[2, "sample_index"] = 1
    issues = validate_frame(frame, 0.05)
    assert any(issue.code == "duplicate_samples" and issue.severity == "fatal" for issue in issues)


def test_single_catch_up_interval_is_fatal_even_when_median_is_correct():
    frame = valid_frame()
    frame["monotonic_ns"] = [0, 99_990_000, 100_000_000]
    issues = validate_frame(frame, 0.05)
    assert any(
        issue.code == "sampling_interval_out_of_bounds" and issue.severity == "fatal"
        for issue in issues
    )


def test_explicit_gap_between_counter_segments_is_not_a_timing_error():
    frame = valid_frame()
    frame.loc[2, "sample_index"] = 4
    frame.loc[2, "segment_id"] = 1
    frame.loc[2, "timestamp_ns"] = 250_000_000
    frame.loc[2, "monotonic_ns"] = 250_000_000
    issues = validate_frame(frame, 0.05)
    assert not [issue for issue in issues if issue.severity in {"fatal", "error"}]


def test_overlap_fraction_must_match_binary_burst_label():
    frame = valid_frame()
    frame.loc[1, "attack_treatment_active"] = 1
    frame.loc[1, "attack_overlap_fraction"] = 0.4
    issues = validate_frame(frame, 0.05)
    assert any(issue.code == "inconsistent_attack_overlap" for issue in issues)


def test_valid_fractional_overlap_passes():
    frame = valid_frame()
    frame.loc[1, "attack_treatment_active"] = 1
    frame.loc[1, "attack_burst_active"] = 1
    frame.loc[1, "attack_overlap_fraction"] = 0.4
    assert validate_frame(frame, 0.05) == []

