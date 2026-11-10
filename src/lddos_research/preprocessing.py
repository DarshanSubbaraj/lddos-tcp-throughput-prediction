from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from .schema import assert_no_metadata_features


@dataclass
class TrainOnlyStandardizer:
    feature_columns: tuple[str, ...]
    target_column: str

    def __post_init__(self):
        assert_no_metadata_features(self.feature_columns)
        self.feature_scaler = StandardScaler()
        self.target_scaler = StandardScaler()
        self._fitted_run_ids: frozenset[str] | None = None

    def fit(self, training: pd.DataFrame) -> "TrainOnlyStandardizer":
        if training.empty:
            raise ValueError("Training frame is empty")
        self.feature_scaler.fit(training.loc[:, self.feature_columns])
        self.target_scaler.fit(training.loc[:, [self.target_column]])
        self._fitted_run_ids = frozenset(training["run_id"].astype(str).unique())
        return self

    def transform(self, frame: pd.DataFrame, *, require_unseen_runs: bool = False) -> pd.DataFrame:
        if self._fitted_run_ids is None:
            raise RuntimeError("Standardizer has not been fit")
        if require_unseen_runs and self._fitted_run_ids.intersection(frame["run_id"].astype(str).unique()):
            raise ValueError("Evaluation frame overlaps scaler-fitting runs")
        result = frame.copy()
        # pandas 3 rejects assigning floating-point standardized values into integer columns.
        # Convert only the transformed columns, preserving identifiers and metadata dtypes.
        transformed_columns = set(self.feature_columns) | {self.target_column}
        result = result.astype({column: "float64" for column in transformed_columns})
        result.loc[:, self.feature_columns] = self.feature_scaler.transform(
            frame.loc[:, self.feature_columns]
        )
        result.loc[:, self.target_column] = self.target_scaler.transform(
            frame.loc[:, [self.target_column]]
        ).ravel()
        return result

    def inverse_target(self, values) -> np.ndarray:
        return self.target_scaler.inverse_transform(np.asarray(values).reshape(-1, 1)).ravel()

