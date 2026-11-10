from __future__ import annotations

import numpy as np


def persistence(history_throughput: np.ndarray) -> np.ndarray:
    values = np.asarray(history_throughput, dtype=float)
    if values.ndim != 2 or values.shape[1] == 0:
        raise ValueError("Expected [samples, history] throughput array")
    return values[:, -1]


def historical_mean(history_throughput: np.ndarray) -> np.ndarray:
    values = np.asarray(history_throughput, dtype=float)
    if values.ndim != 2 or values.shape[1] == 0:
        raise ValueError("Expected [samples, history] throughput array")
    return values.mean(axis=1)

