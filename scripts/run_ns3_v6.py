#!/usr/bin/env python3
"""Resumable v6 ns-3 runner driven by the frozen CSV run/cell matrices."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lddos_research.ns3 import V6RunSpec, build_v6_run_specs, sha256_file  # noqa: E402
from lddos_research.schema import validate_frame  # noqa: E402


def args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run the v6 ns-3 design without mixing it with v5/Docker data")
    p.add_argument("--ns3-root", type=Path)
    p.add_argument("--cell-matrix", type=Path, default=ROOT / "configs" / "v6_cell_matrix_DRAFT.csv")
    p.add_argument("--run-matrix", type=Path, default=ROOT / "configs" / "v6_run_matrix_DRAFT.csv")
    p.add_argument("--batch")
    p.add_argument("--new-batch", action="store_true")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--stage", choices=["0", "1", "2", "3", "all"], default="0")
    p.add_argument("--g6", action="store_true", help="Run only periodic G6 feasibility cells")
    return p.parse_args()


def select_specs(specs: list[V6RunSpec], stage: str, g6: bool) -> list[V6RunSpec]:
    if g6:
        # Feasibility gate: rho 1.0/1.25/1.5 at T=minRTO, three reps per TCP variant.
        selected = [s for s in specs if s.stage == "s1" and s.condition == "periodic"
                    and abs(s.period_s - s.min_rto_s) < 1e-9
                    and s.repetition <= 3 and s.cell_id.find("rho0.896") < 0]
        return selected
    if stage == "all":
        return specs
    return [s for s in specs if s.stage == f"s{stage}"]


def print_plan(specs: list[V6RunSpec]) -> None:
    print(f"Validated v6 specifications: {len(specs)} runs")
    for spec in specs:
        print(f"{spec.run_id}: {spec.condition}, {spec.tcp_variant}, minRTO={spec.min_rto_s:g}s, seed={spec.seed}")


def validate_csv(path: Path, spec: V6RunSpec) -> list[str]:
    if not path.exists():
        return ["missing_csv"]
    frame = pd.read_csv(path)
    problems = [f"{issue.severity}:{issue.code}:{issue.message}" for issue in
                validate_frame(frame, 0.05)]
    treatment_rows = int(frame["attack_treatment_active"].sum()) if "attack_treatment_active" in frame else 0
    expected_treatment_rows = 0 if spec.pattern == "none" else 2400
    if treatment_rows != expected_treatment_rows:
        problems.append(f"treatment_row_count:{treatment_rows},expected={expected_treatment_rows}")
    for column, expected in (("run_id", spec.run_id), ("condition_id", spec.cell_id),
                             ("tcp_variant", spec.tcp_variant)):
        if column not in frame or set(frame[column].astype(str)) != {expected}:
            problems.append(f"identity:{column}")
    if "data_source" not in frame or set(frame["data_source"].astype(str)) != {"ns3"}:
        problems.append("provenance:data_source")
    if "tcp_rto_us" not in frame or not (frame["tcp_rto_us"] > 0).all():
        problems.append("instrumentation:tcp_rto_us")
    return problems


def main() -> int:
    cli = args()
    all_specs = build_v6_run_specs(cli.cell_matrix, cli.run_matrix)
    specs = select_specs(all_specs, cli.stage, cli.g6)
    print_plan(specs)
    if cli.plan:
        return 0
    if cli.ns3_root is None:
        raise SystemExit("--ns3-root is required unless --plan is used")
    ns3_root = cli.ns3_root.resolve()
    ns3 = ns3_root / "ns3"
    if not ns3.exists():
        raise SystemExit(f"No ns-3 launcher found at {ns3}")
    source = ROOT / "ns3" / "scratch" / "lddos-rebuild-pilot.cc"
    target = ns3_root / "scratch" / source.name
    if target.exists() and sha256_file(target) != sha256_file(source):
        raise SystemExit(f"Refusing to overwrite different simulator source at {target}")
    shutil.copy2(source, target)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    batch = ROOT / "data" / "ns3" / (cli.batch or f"v6-{stamp}")
    canonical, evidence, work = batch / "canonical", batch / "evidence", batch / "work"
    for directory in (canonical, evidence, work):
        directory.mkdir(parents=True, exist_ok=True)
    state_path = batch / "state.json"
    accepted, rejected = [], []
    state_path.write_text(json.dumps({"status": "running", "planned_runs": len(specs)}, indent=2) + "\n", encoding="utf-8")

    for spec in specs:
        final_csv = canonical / f"{spec.run_id}.csv"
        summary = work / f"{spec.run_id}.summary.json"
        if final_csv.exists() and summary.exists():
            accepted.append(spec.run_id)
            print(f"SKIP accepted {spec.run_id}")
            continue
        temporary = work / f"{spec.run_id}.csv"
        event_log = evidence / f"{spec.run_id}.events.csv"
        for stale in (temporary, summary):
            if stale.exists(): stale.unlink()
        args_ns3 = [
            f"--runId={spec.run_id}", f"--seed={spec.seed}", f"--tcpVariant={spec.tcp_variant}",
            f"--conditionId={spec.cell_id}", f"--scenarioClass={spec.scenario_class}",
            f"--pattern={spec.pattern}", f"--period={spec.period_s}", f"--dutyCycle={spec.duty_cycle}",
            f"--phase={spec.phase_s}", f"--peakPps={spec.peak_pps_per_attacker}",
            f"--constantPps={spec.constant_pps_per_attacker}", "--attackerCount=2", "--payloadBytes=1400",
            "--bottleneckMbps=100", "--bottleneckDelayMs=20", "--accessMbps=1000", "--accessDelayMs=1",
            "--queuePackets=300", "--tcpBufferBytes=4194304", "--tcpMssBytes=1448",
            "--tcpStartOffset=0.1", f"--attackOnsetOffset={spec.attack_onset_offset_s}",
            "--warmup=30", "--measurement=120",
            "--preAttack=20", "--sampleInterval=0.05", f"--minRto={spec.min_rto_s}",
            f"--outputCsv={temporary}", f"--summaryJson={summary}", f"--eventLog={event_log}",
        ]
        result = subprocess.run([str(ns3), "run", "scratch/lddos-rebuild-pilot " + " ".join(args_ns3)],
                                cwd=ns3_root, text=True, capture_output=True, check=False)
        (evidence / f"{spec.run_id}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        manifest = {"run_spec": spec.__dict__, "returncode": result.returncode,
                    "source_sha256": sha256_file(source), "cell_matrix_sha256": sha256_file(cli.cell_matrix),
                    "run_matrix_sha256": sha256_file(cli.run_matrix)}
        problems = [] if result.returncode == 0 else [f"simulator_exit:{result.returncode}"]
        if not problems:
            problems.extend(validate_csv(temporary, spec))
        if not summary.exists():
            problems.append("missing_summary")
        if not problems:
            shutil.move(str(temporary), final_csv)
            accepted.append(spec.run_id)
            manifest["status"] = "accepted"
        else:
            rejected.append(spec.run_id)
            manifest["status"] = "rejected"
            manifest["problems"] = problems
        (evidence / f"{spec.run_id}.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        state_path.write_text(json.dumps({"status": "running", "planned_runs": len(specs),
                                          "accepted_runs": accepted, "rejected_runs": rejected}, indent=2) + "\n", encoding="utf-8")

    status = "complete" if len(accepted) == len(specs) else "needs_attention"
    state_path.write_text(json.dumps({"status": status, "planned_runs": len(specs),
                                      "accepted_runs": accepted, "rejected_runs": rejected}, indent=2) + "\n", encoding="utf-8")
    print(f"Batch {batch.name}: {len(accepted)} accepted, {len(rejected)} rejected")
    return 0 if status == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
