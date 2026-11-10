from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def audit_legacy(input_dir: str | Path) -> dict:
    paths = sorted(Path(input_dir).glob("dataset_*.csv"))
    result: dict = {"dataset_files": len(paths), "files": [], "aggregate": {}}
    frames = []
    for path in paths:
        frame = pd.read_csv(path)
        frame["_source_file"] = path.name
        frames.append(frame)
        result["files"].append({"name": path.name, "rows": len(frame)})
    if not frames:
        result["fatal"] = "No dataset_*.csv files found"
        return result

    data = pd.concat(frames, ignore_index=True)
    aggregate = result["aggregate"]
    aggregate["rows"] = int(len(data))
    aggregate["unique_experiment_ids"] = int(data["experiment_id"].nunique())
    aggregate["negative_elapsed_rows"] = int((data["elapsed_s"] < 0).sum())
    aggregate["elapsed_over_60_rows"] = int((data["elapsed_s"] > 60).sum())
    aggregate["throughput_over_100_rows"] = int((data["throughput_mbps"] > 100).sum())
    aggregate["throughput_min"] = float(data["throughput_mbps"].min())
    aggregate["throughput_max"] = float(data["throughput_mbps"].max())
    aggregate["warnings"] = [
        "Legacy cwnd_segments is not accepted as cwnd_bytes without remeasurement.",
        "Legacy pkt_loss_pct is retransmission-derived and is not accepted as measured packet loss.",
        "Legacy rows are audit evidence only; they are not silently converted into canonical data.",
    ]
    return result


def write_audit(report: dict, output: str | Path) -> None:
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")

