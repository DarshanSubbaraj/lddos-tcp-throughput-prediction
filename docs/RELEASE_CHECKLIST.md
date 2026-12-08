# Reproducibility release checklist

This checklist separates artefacts that are currently present from artefacts that must be restored
before a public V6 research release. It is a release gate, not a claim that every item below has
been archived.

## Present in this repository

| Item | Location | Status |
|---|---|---|
| V6 cell matrix, 166 cells | `configs/v6_cell_matrix.csv` | Present; frozen as the realized collection design. |
| V6 run matrix, 1,660 runs | `configs/v6_run_matrix.csv` | Present; maps run ID, condition, repetition, seed, and RNG streams. |
| ns-3 simulator and runner | `ns3/`, `scripts/run_ns3_v6*.py`, `ns3-v6.ps1` | Present. |
| Dataset validation and collection audit | `src/lddos_research/`, `scripts/audit_ns3_batch.py`, `scripts/audit_stage2_deep.py` | Present. |
| Leakage-aware preprocessing and windowing | `notebooks/v2_5/preprocess.py`, `src/lddos_research/` | Present. |
| Ten-model comparison code | `notebooks/v2_5/models.py`, `notebooks/v2_5/train.py` | Present: three baselines and seven neural architectures. |
| Evaluation, condition-balanced metrics, bootstrap, and statistics scripts | `notebooks/v2_5/train.py`, `scripts/build_final_stats_notebook.py`, `audit/` | Present. |
| Figure and table generation materials | `scripts/build_final_*_notebook.py`, `audit/` | Present. |
| Hashes of the three combined V6 CSVs | `data/final_v6_manifest.md` | Present. |
| Git usage and dataset boundary | `README.md`, `docs/GIT_UPLOAD.md` | Present. |

## Present locally but destined for Zenodo, not Git

The local `data/ns3/` directory contains the three canonical combined V6 CSVs, event evidence,
and run summaries. The combined corpus contains all 1,660 runs and is checksummed in
`data/final_v6_manifest.md`. The recovered model outputs are in
`data/analysis_results/real_v25_20261020T102127_684927Z/`. Both locations are excluded from Git.

## Required before a public, fully reproducible release

| Required artefact | Current state | Required action |
|---|---|---|
| Per-run canonical CSV export | Not present as separate files. It was deliberately removed after the combined files were verified. | Reconstruct it from each combined CSV by `run_id`, then include it in the Zenodo archive or document the combined corpus as the authoritative format. |
| One public corpus archive | Not assembled. | Upload the combined data, event CSVs, run summaries, and an SHA-256 manifest to one versioned Zenodo record. |
| Main and cross-phase split manifests | Main split recovered in `prep_main/run_splits.csv`; cross-phase manifests retained in the corresponding `prep_*` folders. | Keep the manifests with the analysis results. The main split assigns complete conditions to partitions (118 train, 24 validation, 24 test). |
| Saved predictions and per-run metric files | Recovered locally in the four authoritative `results_*` folders. Their summaries and condition errors match the retained analysis manifest. | Include those folders in the Zenodo analysis-results archive. |
| Training-only scaler states | Recovered in each `prep_*/meta.json` as feature/target scaling parameters. | Include the four `prep_*` folders and document that scaler states are stored in metadata. |
| Complete locked environment | Recovered as `environment_pip_freeze.txt`. | Include it in the Zenodo analysis-results archive. |
| Software/data licence | Not selected. | Choose the intended licences before publication. MIT for code and CC BY 4.0 for data are possible choices, but the project owner must make that legal decision. |

## Known analysis environment evidence

The main forecasting split manifest reports `split_mode: condition`, 1,180 training runs, 240 validation runs, and 240 test runs. The 24 test conditions are disjoint from training and validation conditions. This confirms the split protocol in the archived manifest, not exact source-to-checkpoint replay.

The retained analysis manifest records Python 3.13.16, NumPy 2.1.3, pandas 2.2.3, and SciPy
1.16.3 for the exploratory statistical analysis. The recovered `environment_pip_freeze.txt`
contains the complete captured Python-package environment for the training run.

## Release layout

Use GitHub for this repository: source code, frozen matrices, documentation, small audit outputs,
and manuscript sources. Use Zenodo for a versioned dataset archive with this layout:

```text
v6-release/
  canonical_combined/       # three checksummed training CSVs
  canonical_per_run/        # optional reconstructed run-level CSVs
  event_evidence/           # RTO, burst, and accounting event CSVs
  run_summaries/
  analysis_results/         # recovered predictions, metrics, splits, scaler metadata, checkpoints
  SHA256SUMS.txt
  README.md
```

Do not cite final model performance or mechanism findings publicly until every item in the
second table is restored, checksummed, and deposited.
