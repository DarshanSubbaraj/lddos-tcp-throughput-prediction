"""Combine canonical ns-3 event logs with schema and provenance checks."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Combine ns-3 *.events.csv files without mixing other evidence.")
    parser.add_argument("batch", type=Path, help="Batch directory containing evidence/")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    inputs = sorted((args.batch / "evidence").glob("*.events.csv"))
    if not inputs:
        raise SystemExit(f"No event CSVs found in {args.batch / 'evidence'}")
    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite existing output: {args.output}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    source_header: list[str] | None = None
    sources: list[dict[str, object]] = []
    total_rows = 0
    with args.output.open("w", newline="", encoding="utf-8") as output_handle:
        writer: csv.DictWriter | None = None
        for path in inputs:
            with path.open("r", newline="", encoding="utf-8") as input_handle:
                reader = csv.DictReader(input_handle)
                if reader.fieldnames is None:
                    raise ValueError(f"Missing header: {path}")
                if source_header is None:
                    if "run_id" in reader.fieldnames:
                        raise ValueError(f"Source event log already contains run_id: {path}")
                    source_header = reader.fieldnames
                    writer = csv.DictWriter(output_handle, fieldnames=["run_id", *source_header])
                    writer.writeheader()
                elif reader.fieldnames != source_header:
                    raise ValueError(f"Schema mismatch: {path}")
                run_id = path.name.removesuffix(".events.csv")
                rows = 0
                assert writer is not None
                for row in reader:
                    writer.writerow({"run_id": run_id, **row})
                    rows += 1
            sources.append({"filename": path.name, "rows": rows, "sha256": sha256(path)})
            total_rows += rows

    manifest = args.output.with_suffix(".manifest.json")
    manifest.write_text(json.dumps({
        "kind": "ns3_event_log_combined_snapshot",
        "source_batch": str(args.batch),
        "source_file_count": len(inputs),
        "total_rows": total_rows,
        "output_sha256": sha256(args.output),
        "sources": sources,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Combined {len(inputs)} event files with {total_rows} event rows")
    print(args.output)
    print(manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
