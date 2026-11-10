# Git upload guide

## What belongs in Git

Commit the reproducible implementation and small research artefacts:

- `src/`, `scripts/`, `tests/`, `configs/`, `ns3/`, and `docker/`;
- `docs/`, `notebooks/`, and `colab/`;
- the paper source/materials in `paper/`;
- small audit reports in `audit/`; and
- the root runners (`ns3-v6.ps1`, `ns3-pilot.ps1`, and `pilot.ps1`).

## What must stay out of Git

`data/` holds the final V6 experiment exports (about 1.9 GB) and local evidence. Standard Git
hosting rejects files above 100 MB, so the repository ignores this directory except its README
and dataset manifest. Use a durable dataset location and record its DOI, release URL, or access
instructions here when one is available.

Model checkpoints and generated predictions are also excluded because they are reproducible
outputs, not source material.

## First upload

From the repository root:

```powershell
git status
git add .
git status
git commit -m "Initial reproducible LDDoS V6 research pipeline"
git remote add origin <YOUR-EMPTY-GIT-REPOSITORY-URL>
git push -u origin main
```

Before committing, confirm that none of the three large CSVs listed in
[`../data/final_v6_manifest.md`](../data/final_v6_manifest.md) appears under **Changes to be
committed**. If one appears, stop and check `.gitignore` rather than attempting to push it.

## Reproducing on another machine

Clone the repository, create a Python environment from `pyproject.toml`, restore the ns-3
environment described in the V6 documentation, and copy the retained data from its external
archive into the exact paths listed in the dataset manifest. Verify each SHA-256 value before
running audits or training.
