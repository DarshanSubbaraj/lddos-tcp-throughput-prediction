from pathlib import Path

from lddos_research.ns3 import build_v6_run_specs


ROOT = Path(__file__).parents[1]


def test_v6_matrix_expands_without_identity_or_seed_collisions():
    specs = build_v6_run_specs(
        ROOT / "configs" / "v6_cell_matrix_DRAFT.csv",
        ROOT / "configs" / "v6_run_matrix_DRAFT.csv",
    )
    assert len(specs) == 1660
    assert len({s.run_id for s in specs}) == 1660
    assert len({s.seed for s in specs}) == 1660
    assert {s.stage for s in specs} == {"s1", "s2", "s3"}
    assert {s.tcp_variant for s in specs} == {"TcpNewReno", "TcpCubic"}


def test_v6_g6_cells_are_rto_aligned_and_use_three_repetitions():
    specs = build_v6_run_specs(
        ROOT / "configs" / "v6_cell_matrix_DRAFT.csv",
        ROOT / "configs" / "v6_run_matrix_DRAFT.csv",
    )
    selected = [s for s in specs if s.stage == "s1" and s.condition == "periodic"
                and abs(s.period_s - s.min_rto_s) < 1e-9 and s.repetition <= 3
                and "rho0.896" not in s.cell_id]
    assert len(selected) == 18
    assert {s.peak_pps_per_attacker * 2 for s in selected} == {8928.0, 11160.0, 13392.0}
