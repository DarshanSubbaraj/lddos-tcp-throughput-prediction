import pandas as pd
import pytest

from lddos_research.preprocessing import TrainOnlyStandardizer


def test_scaler_fit_is_train_only_and_overlap_is_detected():
    train = pd.DataFrame({
        "run_id": ["train"] * 3,
        "x": [1.0, 2.0, 3.0],
        "throughput_mbps": [10.0, 20.0, 30.0],
    })
    test = pd.DataFrame({
        "run_id": ["test"], "x": [1000.0], "throughput_mbps": [1000.0]
    })
    scaler = TrainOnlyStandardizer(("x",), "throughput_mbps").fit(train)
    transformed = scaler.transform(test, require_unseen_runs=True)
    assert transformed.loc[0, "x"] > 100
    with pytest.raises(ValueError, match="overlaps"):
        scaler.transform(train, require_unseen_runs=True)


def test_target_can_be_a_causal_history_feature_without_double_scaling():
    train = pd.DataFrame({
        "run_id": ["a", "a", "a"],
        "throughput_mbps": [10.0, 20.0, 30.0],
    })
    scaler = TrainOnlyStandardizer(("throughput_mbps",), "throughput_mbps").fit(train)
    transformed = scaler.transform(train)
    assert transformed["throughput_mbps"].round(6).tolist() == [-1.224745, 0.0, 1.224745]


def test_integer_feature_columns_are_promoted_before_float_assignment():
    train = pd.DataFrame({
        "run_id": ["a", "a", "a"],
        "cwnd_bytes": pd.Series([1000, 2000, 3000], dtype="int64"),
        "throughput_mbps": [10.0, 20.0, 30.0],
    })
    scaler = TrainOnlyStandardizer(("cwnd_bytes",), "throughput_mbps").fit(train)
    transformed = scaler.transform(train)
    assert transformed["cwnd_bytes"].dtype == "float64"
    assert transformed["cwnd_bytes"].round(6).tolist() == [-1.224745, 0.0, 1.224745]

