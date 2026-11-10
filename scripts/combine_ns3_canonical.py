"""Stream a fixed snapshot of canonical ns-3 CSVs into one combined CSV."""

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
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    canonical = args.batch / "canonical"
    inputs = sorted(canonical.glob("*.csv"))
    if not inputs:
        raise SystemExit(f"No canonical CSVs found in {canonical}")
    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite existing output: {args.output}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    source_rows: list[dict[str, object]] = []
    total_rows = 0
    expected_header: list[str] | None = None

    with args.output.open("w", newline="", encoding="utf-8") as output_handle:
        writer: csv.DictWriter | None = None
        for input_path in inputs:
            with input_path.open("r", newline="", encoding="utf-8") as input_handle:
                reader = csv.DictReader(input_handle)
                if reader.fieldnames is None:
                    raise ValueError(f"Missing CSV header: {input_path}")
                if expected_header is None:
                    expected_header = reader.fieldnames
                    writer = csv.DictWriter(output_handle, fieldnames=expected_header)
                    writer.writeheader()
                elif reader.fieldnames != expected_header:
                    raise ValueError(f"Schema mismatch: {input_path}")

                rows = 0
                assert writer is not None
                for row in reader:
                    writer.writerow(row)
                    rows += 1
                total_rows += rows
                source_rows.append({
                    "filename": input_path.name,
                    "rows": rows,
                    "sha256": sha256(input_path),
                })

    manifest_path = args.output.with_suffix(".manifest.json")
    manifest_path.write_text(
        json.dumps(
            {
                "kind": "canonical_ns3_combined_snapshot",
                "source_batch": str(args.batch),
                "source_file_count": len(inputs),
                "total_rows": total_rows,
                "output_sha256": sha256(args.output),
                "sources": source_rows,
            },
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(f"Combined {len(inputs)} canonical CSVs with {total_rows} rows")
    print(args.output)
    print(manifest_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
