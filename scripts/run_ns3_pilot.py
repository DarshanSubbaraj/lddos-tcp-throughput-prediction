#!/usr/bin/env python3
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lddos_research.ns3 import (  # noqa: E402
    build_run_specs,
    load_ns3_config,
    sha256_file,
    validate_ns3_csv,
    write_manifest,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Resumable ns-3 LDDoS mechanism pilot")
    parser.add_argument("--ns3-root", type=Path, help="ns-3 source directory containing ./ns3")
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "ns3_pilot.toml")
    parser.add_argument("--batch", help="Batch name; omitted resumes the newest incomplete batch")
    parser.add_argument("--new-batch", action="store_true", help="Start a new independent batch")
    parser.add_argument("--quick", action="store_true", help="Run only repetition 1")
    parser.add_argument("--plan", action="store_true", help="Validate and print the run plan only")
    return parser.parse_args()


def choose_batch(output_root: Path, requested: str | None, new_batch: bool) -> Path:
    if requested:
        return output_root / requested
    if not new_batch and output_root.exists():
        candidates = sorted(output_root.glob("ns3-pilot-*"), reverse=True)
        for candidate in candidates:
            state_path = candidate / "state.json"
            if state_path.exists():
                state = json.loads(state_path.read_text(encoding="utf-8"))
                if state.get("status") != "complete":
                    return candidate
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return output_root / f"ns3-pilot-{stamp}"


def save_state(path: Path, *, status: str, total: int, accepted: list[str], rejected: list[str]) -> None:
    payload = {
        "status": status,
        "planned_runs": total,
        "accepted_runs": accepted,
        "rejected_runs": rejected,
        "updated_utc": datetime.now(timezone.utc).isoformat(),
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def ns3_version(ns3_root: Path) -> str:
    git_result = subprocess.run(
        ["git", "describe", "--always", "--dirty", "--tags"], cwd=ns3_root,
        text=True, capture_output=True, check=False,
    )
    if git_result.returncode == 0 and git_result.stdout.strip():
        return git_result.stdout.strip()
    version_file = ns3_root / "VERSION"
    if version_file.exists():
        return version_file.read_text(encoding="utf-8").strip()
    return "unknown"


def known_managed_scenario_hashes(output_root: Path) -> set[str]:
    hashes: set[str] = set()
    if not output_root.exists():
        return hashes
    for manifest in output_root.glob("ns3-pilot-*/evidence/*.json"):
        try:
            payload = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        value = payload.get("hashes", {}).get("scenario_sha256")
        if isinstance(value, str):
            hashes.add(value)
    return hashes


def main() -> int:
    args = parse_args()
    config = load_ns3_config(args.config)
    specs = build_run_specs(config)
    if args.quick:
        specs = [spec for spec in specs if spec.repetition == 1]
    random.Random(20261017).shuffle(specs)

    print(f"Validated protocol: {len(specs)} runs")
    for spec in specs:
        print(f"  {spec.run_id}: {spec.condition_id}, {spec.tcp_variant}, seed={spec.seed}")
    if args.plan:
        return 0
    if args.ns3_root is None:
        raise SystemExit("--ns3-root is required unless --plan is used")

    ns3_root = args.ns3_root.resolve()
    ns3_executable = ns3_root / "ns3"
    if not ns3_executable.exists():
        raise SystemExit(f"No ns3 launcher found at {ns3_executable}")

    source = ROOT / "ns3" / "scratch" / "lddos-rebuild-pilot.cc"
    target = ns3_root / "scratch" / source.name
    output_root = ROOT / "data" / "ns3"
    if target.exists() and sha256_file(target) != sha256_file(source):
        if sha256_file(target) not in known_managed_scenario_hashes(output_root):
            raise SystemExit(
                f"Refusing to overwrite an unmanaged different file at {target}; "
                "remove or rename it explicitly"
            )
    shutil.copy2(source, target)

    batch = choose_batch(output_root, args.batch, args.new_batch)
    canonical = batch / "canonical"
    work = batch / "work"
    evidence = batch / "evidence"
    for directory in (canonical, work, evidence):
        directory.mkdir(parents=True, exist_ok=True)
    state_path = batch / "state.json"
    accepted: list[str] = []
    rejected: list[str] = []
    save_state(state_path, status="running", total=len(specs), accepted=accepted, rejected=rejected)

    installed_ns3_version = ns3_version(ns3_root)
    expected_ns3_version = str(config["protocol"]["ns3_release"])
    accepted_version_strings = {expected_ns3_version, f"ns-{expected_ns3_version}"}
    if installed_ns3_version not in accepted_version_strings:
        raise SystemExit(
            f"Expected exact ns-3 {expected_ns3_version}, found {installed_ns3_version}. "
            "Use a clean checkout of the pinned release."
        )
    timing = config["timing"]
    network = config["network"]
    traffic = config["traffic"]

    for spec in specs:
        final_csv = canonical / f"{spec.run_id}.csv"
        manifest = evidence / f"{spec.run_id}.json"
        if final_csv.exists() and manifest.exists():
            old = json.loads(manifest.read_text(encoding="utf-8"))
            if old.get("status") == "accepted" and old.get("hashes", {}).get("csv_sha256") == sha256_file(final_csv):
                print(f"SKIP accepted {spec.run_id}")
                accepted.append(spec.run_id)
                continue

        temporary_csv = work / f"{spec.run_id}.csv"
        summary_json = work / f"{spec.run_id}.summary.json"
        for stale in (temporary_csv, summary_json):
            if stale.exists():
                stale.unlink()
        program_args = [
            f"--runId={spec.run_id}", f"--seed={spec.seed}",
            f"--tcpVariant={spec.tcp_variant}", f"--conditionId={spec.condition_id}",
            f"--scenarioClass={spec.scenario_class}", f"--pattern={spec.pattern}",
            f"--period={spec.period_s}", f"--dutyCycle={spec.duty_cycle}",
            f"--phase={spec.phase_s}", f"--peakPps={spec.peak_pps_per_attacker}",
            f"--constantPps={spec.constant_pps_per_attacker}",
            f"--attackerCount={traffic['attacker_count']}",
            f"--payloadBytes={traffic['payload_bytes']}",
            f"--bottleneckMbps={network['bottleneck_mbps']}",
            f"--bottleneckDelayMs={network['bottleneck_delay_ms']}",
            f"--accessMbps={network['access_mbps']}",
            f"--accessDelayMs={network['access_delay_ms']}",
            f"--queuePackets={network['queue_packets']}",
            f"--tcpBufferBytes={network['tcp_buffer_bytes']}",
            f"--tcpMssBytes={network['tcp_mss_bytes']}",
            f"--tcpStartOffset={spec.tcp_start_offset_s}",
            f"--attackOnsetOffset={spec.attack_onset_offset_s}",
            f"--warmup={timing['warmup_s']}",
            f"--measurement={timing['measurement_s']}",
            f"--preAttack={timing['pre_attack_baseline_s']}",
            f"--sampleInterval={timing['sample_interval_s']}",
            f"--minRto={timing['tcp_min_rto_s']}",
            f"--outputCsv={temporary_csv}", f"--summaryJson={summary_json}",
        ]
        invocation = "scratch/lddos-rebuild-pilot " + " ".join(program_args)
        command = [str(ns3_executable), "run", invocation]
        print(f"RUN {spec.run_id}")
        result = subprocess.run(command, cwd=ns3_root, text=True, capture_output=True, check=False)
        log = evidence / f"{spec.run_id}.log"
        log.write_text(result.stdout + result.stderr, encoding="utf-8")

        problems: list[str] = []
        if result.returncode != 0:
            problems.append(f"fatal:simulator_exit:ns-3 returned {result.returncode}")
        if not temporary_csv.exists():
            problems.append("fatal:missing_csv:simulator did not produce its CSV")
        else:
            problems.extend(validate_ns3_csv(temporary_csv, config, spec))
        if not summary_json.exists():
            problems.append("fatal:missing_summary:simulator did not produce provenance summary")

        if not problems:
            shutil.move(str(temporary_csv), final_csv)
            csv_for_manifest = final_csv
            accepted.append(spec.run_id)
            print(f"ACCEPT {spec.run_id}")
        else:
            csv_for_manifest = temporary_csv
            rejected.append(spec.run_id)
            print(f"REJECT {spec.run_id}: {'; '.join(problems)}")
        if csv_for_manifest.exists():
            write_manifest(
                manifest, config_path=args.config, scenario_path=source,
                csv_path=csv_for_manifest, spec=spec, command=command,
                ns3_version=installed_ns3_version, validation_problems=problems,
            )
        save_state(
            state_path, status="running", total=len(specs), accepted=accepted, rejected=rejected
        )

    if len(accepted) == len(specs):
        status = "quick_complete" if args.quick else "complete"
    else:
        status = "needs_attention"
    save_state(state_path, status=status, total=len(specs), accepted=accepted, rejected=rejected)
    print(f"Batch {batch.name}: {len(accepted)} accepted, {len(rejected)} rejected")
    return 0 if status in {"quick_complete", "complete"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
