from __future__ import annotations

from dataclasses import dataclass
import hashlib

import pandas as pd


@dataclass(frozen=True)
class SplitManifest:
    train: tuple[str, ...]
    validation: tuple[str, ...]
    test: tuple[str, ...]

    def assert_disjoint(self) -> None:
        sets = list(map(set, (self.train, self.validation, self.test)))
        if sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2]:
            raise AssertionError("A run appears in more than one split")


def _score(seed: int, run_id: str) -> float:
    digest = hashlib.sha256(f"{seed}:{run_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def grouped_stratified_split(
    runs: pd.DataFrame,
    *,
    seed: int,
    train_fraction: float,
    validation_fraction: float,
    group_key: str = "run_id",
    stratify_key: str = "scenario_class",
) -> SplitManifest:
    unique = runs[[group_key, stratify_key]].drop_duplicates()
    counts = unique.groupby(group_key)[stratify_key].nunique()
    if (counts > 1).any():
        raise ValueError("Each run must have exactly one scenario class")

    buckets = {"train": [], "validation": [], "test": []}
    first_cut = train_fraction
    second_cut = train_fraction + validation_fraction
    for stratum, group in unique.groupby(stratify_key, sort=True):
        ids = sorted(group[group_key].astype(str), key=lambda rid: _score(seed, f"{stratum}:{rid}"))
        n = len(ids)
        n_train = round(n * train_fraction)
        n_validation = round(n * validation_fraction)
        if n >= 3:
            n_train = min(max(n_train, 1), n - 2)
            n_validation = min(max(n_validation, 1), n - n_train - 1)
        elif n > 0:
            raise ValueError(f"Stratum {stratum!r} needs at least three runs")
        buckets["train"].extend(ids[:n_train])
        buckets["validation"].extend(ids[n_train:n_train + n_validation])
        buckets["test"].extend(ids[n_train + n_validation:])

    manifest = SplitManifest(*(tuple(sorted(buckets[k])) for k in (
        "train", "validation", "test"
    )))
    manifest.assert_disjoint()
    return manifest

