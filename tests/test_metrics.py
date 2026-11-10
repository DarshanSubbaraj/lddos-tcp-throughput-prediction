import math

import numpy as np

from lddos_research.metrics import classification_metrics, regression_metrics


def test_regression_metric_arithmetic():
    result = regression_metrics([1, 2, 3], [2, 2, 1])
    assert math.isclose(result["mse"], 5 / 3)
    assert math.isclose(result["rmse"] ** 2, result["mse"])
    assert math.isclose(result["mae"], 1.0)


def test_confusion_matrix_metrics_are_consistent():
    result = classification_metrics([0, 0, 1, 1], [0.1, 0.8, 0.7, 0.9], 0.5)
    assert (result["tp"], result["tn"], result["fp"], result["fn"]) == (2, 1, 1, 0)
    assert math.isclose(result["recall"], 1.0)
    assert math.isclose(result["false_positive_rate"], 0.5)

