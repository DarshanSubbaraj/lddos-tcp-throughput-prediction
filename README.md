# LDDoS-aware TCP throughput research

Reproducible implementation and analysis materials for **LDDoS-Aware TCP Throughput Prediction
Using a Hybrid TCN-BiLSTM Framework with Multi-Parameter Congestion Feature Fusion**.

The project uses ns-3 to collect TCP-observable congestion measurements under benign, constant,
periodic, and aperiodic UDP traffic. The archived primary analysis forecasts receiver goodput
with complete experimental conditions assigned to train, validation, or test. Its test partition
contains 24 held-out conditions. Attack-configuration labels are metadata, not model inputs. This
repository describes condition-held-out forecasting and controlled transport analysis; it does not
present the manuscript's work as an attack-detection evaluation.

## Repository layout

- `configs/` — frozen-as-executed V6 collection matrices and runnable experiment configuration.
- `ns3/` — the ns-3 scenario source and build notes.
- `scripts/` — dataset validation, audit, generation, and training utilities.
- `src/lddos_research/` — reusable validation, splitting, sequence, baseline, and metric code.
- `tests/` — leakage and protocol checks.
- `docs/` — V6 design, data dictionary, claim ledger, and Git/data guidance.
- `notebooks/` and `colab/` — exploratory and Google Colab training entry points.
- `audit/` — retained small audit reports and figures.
- `paper/` — manuscript source and submission materials.
- `data/` — local, ignored experiment outputs; see `data/final_v6_manifest.md`.

## Final V6 collection

The realized V6 collection contains 1,660 ns-3 runs across 166 conditions (4,784,184 rows in the
three canonical combined CSVs). Matrix totals and phase counts are summarized in
[`docs/v6_design.md`](docs/v6_design.md); data filenames, row counts, and SHA-256 checksums are in
[`data/final_v6_manifest.md`](data/final_v6_manifest.md).

The large CSVs and their detailed evidence are intentionally excluded from Git. Keep them in a
durable external dataset archive, then restore them at the paths in the manifest before training
or auditing. Direct RTO claims require event evidence; throughput modelling uses only
TCP-observable, causally available features.

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev,ml]"
.venv\Scripts\python -m pytest
```

For V6 ns-3 collection under WSL2, use the documented runner from this directory:

```powershell
.\ns3-v6.ps1 -Ns3Root /home/<user>/src/ns-3.46.1 -Plan
```

The realized design and primary condition-held-out split are documented in
[`docs/v6_design.md`](docs/v6_design.md). The earlier proposal is retained separately as
[`docs/v6_design_proposal.md`](docs/v6_design_proposal.md). Never merge synthetic smoke data with
real ns-3 data in a reported evaluation.

## Scientific safeguards

- For the archived primary forecasting analysis, split by complete experimental condition before
  fitting preprocessing or constructing sequences. The saved `prep_main/run_splits.csv` is the
  authoritative record.
- Fit imputers, scalers, thresholds, and calibrators on training/validation runs only.
- Never construct a sequence across an experiment boundary.
- Use measured timestamps and achieved traffic rate as evidence, not requested configuration.
- Retain raw counters and document every derived unit.
- Report run-level uncertainty, not only pooled-window metrics.
- Save the code revision, configuration, seed, split manifest, and metric definitions with every
  result.

## Uploading the repository

Read [`docs/GIT_UPLOAD.md`](docs/GIT_UPLOAD.md) before the first push. It explains exactly which
materials are versioned and why the 1.9 GB final dataset must be stored separately.

See [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md) for the verified contents of the
published Zenodo v1.0.0 archives and the source-to-checkpoint replay limitation.

For the verified Stage 1--3 collection source and exact Zenodo transfer contents, use
[`docs/ZENODO_TRANSFER.md`](docs/ZENODO_TRANSFER.md).

## Archived data and results

The V6 collection and model-analysis artifacts are publicly archived in two files at
[Zenodo record 24116528](https://doi.org/10.5281/zenodo.24116528). The collection archive contains
the combined stage CSVs, event evidence, run summaries, matrices, and checksums. The analysis
archive contains split manifests, prepared analysis datasets and scaler metadata, checkpoints,
predictions, per-run metrics, artifact hashes, and the captured environment. Both v1.0.0 archives
also contain older README/checklist text and matrix filenames marked `DRAFT`; these embedded
documents are stale and are superseded by the current GitHub documentation. Exact source snapshots
matching the primary run's recorded hashes are not included, so exact source-to-checkpoint replay
is not established. See [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md) for the inventory.

Source code and documentation are maintained at
[DarshanSubbaraj/lddos-tcp-throughput-prediction](https://github.com/DarshanSubbaraj/lddos-tcp-throughput-prediction).
