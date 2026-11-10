"""Create provenance for a completed combined canonical CSV snapshot."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import OrderedDict
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("combined", type=Path)
    parser.add_argument("canonical", type=Path)
    args = parser.parse_args()

    run_rows: OrderedDict[str, int] = OrderedDict()
    total_rows = 0
    with args.combined.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or "run_id" not in reader.fieldnames:
            raise SystemExit("Combined CSV is missing a run_id column")
        for row in reader:
            run_id = row["run_id"]
            run_rows[run_id] = run_rows.get(run_id, 0) + 1
            total_rows += 1

    sources = []
    for run_id, rows in run_rows.items():
        source = args.canonical / f"{run_id}.csv"
        if not source.exists():
            raise SystemExit(f"Canonical source is missing: {source}")
        sources.append({"filename": source.name, "rows": rows, "sha256": sha256(source)})

    manifest = {
        "kind": "canonical_ns3_combined_snapshot",
        "source_batch": str(args.canonical.parent),
        "source_file_count": len(sources),
        "total_rows": total_rows,
        "output_sha256": sha256(args.combined),
        "sources": sources,
    }
    manifest_path = args.combined.with_suffix(".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(sources)} runs and {total_rows} rows")
    print(manifest_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
