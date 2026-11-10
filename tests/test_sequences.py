import numpy as np
import pandas as pd
import pytest

from lddos_research.sequences import build_sequences


def frame_for_runs():
    rows = []
    for run_id, offset in (("a", 0), ("b", 100)):
        for index in range(6):
            rows.append({
                "run_id": run_id,
                "sample_index": index,
                "f": offset + index,
                "throughput_mbps": offset + index,
            })
    return pd.DataFrame(rows)


def test_sequences_never_cross_run_boundaries():
    batch = build_sequences(
        frame_for_runs(), feature_columns=("f",), target_column="throughput_mbps",
        history_steps=3, horizon_steps=1,
    )
    assert batch.x.shape == (6, 3, 1)
    for sequence, run_id in zip(batch.x[:, :, 0], batch.run_ids, strict=True):
        assert np.all(sequence < 100) if run_id == "a" else np.all(sequence >= 100)


def test_target_horizon_is_strictly_future():
    batch = build_sequences(
        frame_for_runs().query("run_id == 'a'"), feature_columns=("f",),
        target_column="throughput_mbps", history_steps=3, horizon_steps=2,
    )
    assert batch.x[0, -1, 0] == 2
    assert batch.y[0] == 4


def test_oracle_attack_metadata_is_rejected():
    with pytest.raises(ValueError, match="Oracle attack metadata"):
        build_sequences(
            frame_for_runs().assign(attack_period_s=0.2),
            feature_columns=("f", "attack_period_s"), target_column="throughput_mbps",
            history_steps=2, horizon_steps=1,
        )


def test_sequences_never_cross_counter_reset_segments():
    frame = pd.DataFrame({
        "run_id": ["a"] * 8,
        "sample_index": list(range(8)),
        "segment_id": [0] * 4 + [1] * 4,
        "f": list(range(8)),
        "throughput_mbps": list(range(8)),
    })
    batch = build_sequences(
        frame, feature_columns=("f",), target_column="throughput_mbps",
        history_steps=3, horizon_steps=1,
    )
    assert batch.x.shape == (2, 3, 1)
    assert batch.x[:, :, 0].tolist() == [[0, 1, 2], [4, 5, 6]]

