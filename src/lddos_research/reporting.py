from __future__ import annotations

import hashlib
import json
import platform
from pathlib import Path
import subprocess
import sys
from typing import Any


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_revision(root: str | Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def evidence_manifest(
    *, config_path: str | Path, data_files: list[str | Path], seed: int, root: str | Path
) -> dict[str, Any]:
    return {
        "config": {"path": str(config_path), "sha256": sha256_file(config_path)},
        "data": [{"path": str(path), "sha256": sha256_file(path)} for path in data_files],
        "seed": seed,
        "git_revision": code_revision(root),
        "environment": {"python": sys.version, "platform": platform.platform()},
    }


def write_json_atomic(payload: dict, output: str | Path) -> None:
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    temporary.replace(destination)

