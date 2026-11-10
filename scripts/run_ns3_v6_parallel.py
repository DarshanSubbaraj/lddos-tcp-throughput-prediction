#!/usr/bin/env python3
"""Resumable parallel V6 runner. Each ns-3 run has isolated output files."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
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


def validate_csv(path: Path, spec: V6RunSpec) -> list[str]:
    if not path.exists():
        return ["missing_csv"]
    frame = pd.read_csv(path)
    problems = [f"{i.severity}:{i.code}:{i.message}" for i in validate_frame(frame, 0.05)]
    expected_treatment_rows = 0 if spec.pattern == "none" else 2400
    if int(frame.get("attack_treatment_active", pd.Series(dtype=int)).sum()) != expected_treatment_rows:
        problems.append(f"treatment_row_count:{expected_treatment_rows}")
    for col, expected in (("run_id", spec.run_id), ("condition_id", spec.cell_id),
                          ("tcp_variant", spec.tcp_variant)):
        if col not in frame or set(frame[col].astype(str)) != {expected}:
            problems.append(f"identity:{col}")
    if "data_source" not in frame or set(frame["data_source"].astype(str)) != {"ns3"}:
        problems.append("provenance:data_source")
    return problems


def run_one(spec: V6RunSpec, ns3_root: Path, batch: Path, source_hash: str) -> tuple[str, str, list[str]]:
    canonical, evidence, work = batch / "canonical", batch / "evidence", batch / "work"
    final_csv = canonical / f"{spec.run_id}.csv"
    if final_csv.exists() and (work / f"{spec.run_id}.summary.json").exists():
        return spec.run_id, "accepted", []
    temporary = work / f"{spec.run_id}.csv"
    summary = work / f"{spec.run_id}.summary.json"
    event_log = evidence / f"{spec.run_id}.events.csv"
    for stale in (temporary, summary, event_log):
        if stale.exists():
            stale.unlink()
    args_ns3 = [
        f"--runId={spec.run_id}", f"--seed={spec.seed}", f"--tcpVariant={spec.tcp_variant}",
        f"--conditionId={spec.cell_id}", f"--scenarioClass={spec.scenario_class}",
        f"--pattern={spec.pattern}", f"--period={spec.period_s}", f"--dutyCycle={spec.duty_cycle}",
        f"--phase={spec.phase_s}", f"--peakPps={spec.peak_pps_per_attacker}",
        f"--constantPps={spec.constant_pps_per_attacker}", "--attackerCount=2", "--payloadBytes=1400",
        "--bottleneckMbps=100", "--bottleneckDelayMs=20", "--accessMbps=1000", "--accessDelayMs=1",
        "--queuePackets=300", "--tcpBufferBytes=4194304", "--tcpMssBytes=1448", "--tcpStartOffset=0.1",
        f"--attackOnsetOffset={spec.attack_onset_offset_s}", "--warmup=30", "--measurement=120",
        "--preAttack=20", "--sampleInterval=0.05", f"--minRto={spec.min_rto_s}",
        f"--outputCsv={temporary}", f"--summaryJson={summary}", f"--eventLog={event_log}",
    ]
    result = subprocess.run([str(ns3_root / "ns3"), "run", "scratch/lddos-rebuild-pilot " + " ".join(args_ns3)],
                            cwd=ns3_root, text=True, capture_output=True, check=False)
    (evidence / f"{spec.run_id}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    problems = [] if result.returncode == 0 else [f"simulator_exit:{result.returncode}"]
    if not problems:
        problems.extend(validate_csv(temporary, spec))
    if not summary.exists():
        problems.append("missing_summary")
    manifest = {"run_spec": spec.__dict__, "returncode": result.returncode,
                "source_sha256": source_hash, "status": "accepted" if not problems else "rejected"}
    if problems:
        manifest["problems"] = problems
    else:
        shutil.move(str(temporary), final_csv)
    (evidence / f"{spec.run_id}.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return spec.run_id, manifest["status"], problems


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--ns3-root", type=Path, required=True)
    p.add_argument("--batch", type=Path, required=True)
    p.add_argument("--stage", choices=["1", "2", "3", "all"], default="1")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--cell-matrix", type=Path, default=ROOT / "configs" / "v6_cell_matrix_DRAFT.csv")
    p.add_argument("--run-matrix", type=Path, default=ROOT / "configs" / "v6_run_matrix_DRAFT.csv")
    a = p.parse_args()
    if a.workers < 1:
        raise SystemExit("--workers must be positive")
    a.batch = a.batch.resolve()
    specs = build_v6_run_specs(a.cell_matrix, a.run_matrix)
    specs = specs if a.stage == "all" else [s for s in specs if s.stage == f"s{a.stage}"]
    if any(s.condition == "aperiodic" for s in specs):
        print("including aperiodic scheduler", flush=True)
    for d in (a.batch / "canonical", a.batch / "evidence", a.batch / "work"):
        d.mkdir(parents=True, exist_ok=True)
    source_hash = sha256_file(ROOT / "ns3" / "scratch" / "lddos-rebuild-pilot.cc")
    target = a.ns3_root / "scratch" / "lddos-rebuild-pilot.cc"
    shutil.copy2(ROOT / "ns3" / "scratch" / "lddos-rebuild-pilot.cc", target)
    accepted = sorted(p.stem for p in (a.batch / "canonical").glob("*.csv"))
    rejected: list[str] = []
    state = a.batch / "state.json"
    state.write_text(json.dumps({"status": "running", "planned_runs": len(specs),
                                 "accepted_runs": accepted, "rejected_runs": []}, indent=2) + "\n")
    print(f"Parallel V6 stage {a.stage}: {len(specs)} runs, {a.workers} workers; batch={a.batch.name}", flush=True)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        futures = [pool.submit(run_one, s, a.ns3_root.resolve(), a.batch, source_hash) for s in specs]
        for n, future in enumerate(as_completed(futures), 1):
            run_id, status, problems = future.result()
            if status == "accepted":
                accepted.append(run_id)
            else:
                rejected.append(run_id)
                print(f"REJECTED {run_id}: {problems}", flush=True)
            state.write_text(json.dumps({"status": "running", "planned_runs": len(specs),
                                         "accepted_runs": sorted(set(accepted)),
                                         "rejected_runs": sorted(set(rejected))}, indent=2) + "\n")
            if n % 10 == 0 or n == len(futures):
                print(f"progress {n}/{len(futures)} accepted={len(set(accepted))} rejected={len(set(rejected))}", flush=True)
    final_status = "complete" if len(set(accepted)) == len(specs) and not rejected else "needs_attention"
    state.write_text(json.dumps({"status": final_status, "planned_runs": len(specs),
                                 "accepted_runs": sorted(set(accepted)),
                                 "rejected_runs": sorted(set(rejected))}, indent=2) + "\n")
    return 0 if final_status == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
