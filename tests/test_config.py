from pathlib import Path

from lddos_research.config import load_config


ROOT = Path(__file__).parents[1]


def test_protocol_is_internally_consistent():
    config = load_config(ROOT / "configs" / "experiment.toml")
    assert config.attack_configurations == 3
    assert config.history_steps == 40
    assert config.horizon_steps == 5
    assert config.sample_interval_s <= config.minimum_period_s / 4

