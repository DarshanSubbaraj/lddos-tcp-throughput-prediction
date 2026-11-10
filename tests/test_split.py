import pandas as pd

from lddos_research.split import grouped_stratified_split


def test_group_split_is_disjoint_deterministic_and_stratified():
    runs = pd.DataFrame({
        "run_id": [f"benign-{i}" for i in range(10)] + [f"attack-{i}" for i in range(10)],
        "scenario_class": ["benign"] * 10 + ["lddos"] * 10,
    })
    first = grouped_stratified_split(
        runs, seed=7, train_fraction=0.7, validation_fraction=0.15
    )
    second = grouped_stratified_split(
        runs, seed=7, train_fraction=0.7, validation_fraction=0.15
    )
    first.assert_disjoint()
    assert first == second
    assert len(first.train) == 14
    assert len(first.validation) == 4
    assert len(first.test) == 2

