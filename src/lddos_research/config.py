from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import math
import tomllib


@dataclass(frozen=True)
class ExperimentConfig:
    raw: dict

    @property
    def sample_interval_s(self) -> float:
        return float(self.raw["timing"]["sample_interval_s"])

    @property
    def minimum_period_s(self) -> float:
        return min(map(float, self.raw["grid"]["period_s"]))

    @property
    def history_steps(self) -> int:
        return round(float(self.raw["forecast"]["history_s"]) / self.sample_interval_s)

    @property
    def horizon_steps(self) -> int:
        return round(float(self.raw["forecast"]["horizon_s"]) / self.sample_interval_s)

    @property
    def attack_configurations(self) -> int:
        grid = self.raw["grid"]
        return math.prod(len(grid[k]) for k in (
            "active_attackers", "burst_rate_pps", "duty_cycle", "period_s"
        ))


def load_config(path: str | Path) -> ExperimentConfig:
    with Path(path).open("rb") as handle:
        config = ExperimentConfig(tomllib.load(handle))
    validate_config(config)
    return config


def validate_config(config: ExperimentConfig) -> None:
    raw = config.raw
    required = {"network", "timing", "traffic", "grid", "forecast", "split"}
    missing = required.difference(raw)
    if missing:
        raise ValueError(f"Missing configuration sections: {sorted(missing)}")

    timing = raw["timing"]
    if min(float(timing[k]) for k in ("warmup_s", "measurement_s", "sample_interval_s")) <= 0:
        raise ValueError("Timing values must be positive")
    if config.sample_interval_s > config.minimum_period_s / 4:
        raise ValueError("Sampling must provide at least four observations per shortest period")
    pre_attack_s = float(timing.get("pre_attack_baseline_s", 0))
    if not 0 <= pre_attack_s < float(timing["measurement_s"]):
        raise ValueError("pre_attack_baseline_s must be within the measurement window")
    if any(not 0 < float(value) < 1 for value in raw["grid"]["duty_cycle"]):
        raise ValueError("Every duty cycle must be strictly between zero and one")

    network = raw["network"]
    if float(network["bottleneck_mbps"]) <= 0:
        raise ValueError("Bottleneck capacity must be positive")
    if not 0 <= float(network["packet_loss_pct"]) <= 100:
        raise ValueError("packet_loss_pct must be in [0, 100]")
    traffic = raw["traffic"]
    payload_with_ip_udp = float(traffic["payload_bytes"]) + 28.0
    minimum_burst_mbps = min(
        float(attackers) * float(rate) * payload_with_ip_udp * 8.0 / 1e6
        for attackers in raw["grid"]["active_attackers"]
        for rate in raw["grid"]["burst_rate_pps"]
    )
    if minimum_burst_mbps <= float(network["bottleneck_mbps"]):
        raise ValueError("Every LDDoS on-burst rate must exceed the bottleneck capacity")

    split = raw["split"]
    fractions = [float(split[k]) for k in (
        "train_fraction", "validation_fraction", "test_fraction"
    )]
    if not math.isclose(sum(fractions), 1.0, abs_tol=1e-9):
        raise ValueError("Split fractions must sum to one")
    if any(x <= 0 for x in fractions):
        raise ValueError("Every split must be non-empty")

    if config.history_steps < 1 or config.horizon_steps < 1:
        raise ValueError("History and horizon must each contain at least one sample")

