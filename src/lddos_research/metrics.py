from __future__ import annotations

import math

import numpy as np


def regression_metrics(y_true, y_pred) -> dict[str, float]:
    truth = np.asarray(y_true, dtype=float)
    pred = np.asarray(y_pred, dtype=float)
    if truth.shape != pred.shape or truth.size == 0:
        raise ValueError("Predictions and targets must be non-empty and have the same shape")
    error = pred - truth
    mse = float(np.mean(error**2))
    mae = float(np.mean(np.abs(error)))
    rmse = math.sqrt(mse)
    denominator = float(np.sum((truth - truth.mean()) ** 2))
    r2 = float("nan") if denominator == 0 else 1 - float(np.sum(error**2)) / denominator
    nonzero = np.abs(truth) > 1e-12
    mape = float(np.mean(np.abs(error[nonzero] / truth[nonzero])) * 100) if nonzero.any() else float("nan")
    return {"mse": mse, "rmse": rmse, "mae": mae, "mape_pct": mape, "r2": r2}


def classification_metrics(y_true, scores, threshold: float) -> dict[str, float]:
    truth = np.asarray(y_true, dtype=int)
    predicted = np.asarray(scores, dtype=float) >= threshold
    if truth.shape != predicted.shape or truth.size == 0 or not np.isin(truth, [0, 1]).all():
        raise ValueError("Binary labels and scores must be non-empty and aligned")
    tp = int(((truth == 1) & predicted).sum())
    tn = int(((truth == 0) & ~predicted).sum())
    fp = int(((truth == 0) & predicted).sum())
    fn = int(((truth == 1) & ~predicted).sum())
    safe = lambda a, b: float(a / b) if b else float("nan")
    return {
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "precision": safe(tp, tp + fp),
        "recall": safe(tp, tp + fn),
        "specificity": safe(tn, tn + fp),
        "false_positive_rate": safe(fp, fp + tn),
        "accuracy": safe(tp + tn, truth.size),
        "f1": safe(2 * tp, 2 * tp + fp + fn),
    }


def calibrate_quantile_threshold(validation_benign_scores, false_positive_rate: float) -> float:
    scores = np.asarray(validation_benign_scores, dtype=float)
    if scores.size == 0 or not 0 < false_positive_rate < 1:
        raise ValueError("Need benign validation scores and an FPR strictly between zero and one")
    return float(np.quantile(scores, 1 - false_positive_rate, method="higher"))

