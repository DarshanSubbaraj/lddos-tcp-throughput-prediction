from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .schema import assert_no_metadata_features


@dataclass(frozen=True)
class SequenceBatch:
    x: np.ndarray
    y: np.ndarray
    run_ids: np.ndarray
    target_indices: np.ndarray


def build_sequences(
    frame: pd.DataFrame,
    *,
    feature_columns: tuple[str, ...],
    target_column: str,
    history_steps: int,
    horizon_steps: int,
) -> SequenceBatch:
    assert_no_metadata_features(feature_columns)
    if history_steps < 1 or horizon_steps < 1:
        raise ValueError("history_steps and horizon_steps must be positive")

    xs: list[np.ndarray] = []
    ys: list[float] = []
    run_ids: list[str] = []
    target_indices: list[int] = []
    grouping = ["run_id", "segment_id"] if "segment_id" in frame.columns else ["run_id"]
    for group_value, run in frame.groupby(grouping, sort=False):
        run_id = group_value[0] if isinstance(group_value, tuple) else group_value
        run = run.sort_values("sample_index")
        features = run.loc[:, feature_columns].to_numpy(dtype=np.float32)
        target = run[target_column].to_numpy(dtype=np.float32)
        indices = run["sample_index"].to_numpy(dtype=np.int64)
        first_target = history_steps + horizon_steps - 1
        for target_pos in range(first_target, len(run)):
            end = target_pos - horizon_steps + 1
            start = end - history_steps
            xs.append(features[start:end])
            ys.append(float(target[target_pos]))
            run_ids.append(str(run_id))
            target_indices.append(int(indices[target_pos]))

    shape = (0, history_steps, len(feature_columns))
    return SequenceBatch(
        x=np.stack(xs) if xs else np.empty(shape, dtype=np.float32),
        y=np.asarray(ys, dtype=np.float32),
        run_ids=np.asarray(run_ids, dtype=object),
        target_indices=np.asarray(target_indices, dtype=np.int64),
    )

