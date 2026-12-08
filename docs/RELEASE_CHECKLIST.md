# Public artifact inventory and remaining limits

This document describes the contents verified in the public GitHub repository and Zenodo v1.0.0 record (DOI 10.5281/zenodo.24116528). The Zenodo record contains two files. Their embedded documentation predates the current condition-held-out forecasting description; the record should be superseded by a corrected Zenodo version when the project owner deposits one.

## GitHub repository

The repository contains the simulator and runners, V6 collection matrices (`configs/v6_cell_matrix.csv` and `configs/v6_run_matrix.csv`), design documentation, analysis and training code, and manuscript materials. The matrices describe 166 conditions and 1,660 runs. The exact Python source snapshots named by the primary run's source hashes are not present; current source files have different hashes. GitHub therefore does not provide exact source-to-checkpoint replay for the archived primary analysis.

## Zenodo v1.0.0 files

| File | Verified contents | Important qualification |
|---|---|---|
| `v6-ns3-collection.zip` | Three combined stage CSVs; event evidence and event manifests; run summaries and audit outputs; cell/run matrices; checksums; README and design/transfer documentation. | The embedded README and matrix filenames still describe the earlier run-level-split/draft status. The files are superseded by the corrected GitHub documentation and matrix names. |
| `v6-model-analysis-results.zip` | Main and cross-phase split manifests; prepared analysis datasets and scaler metadata; model checkpoints; saved predictions; per-run metrics/results; artifact hashes; captured Python environment; statistical analysis manifest; README and release checklist. | The embedded README and checklist are stale and contain release-gate language that predates the published deposit. The archives do not contain the exact source snapshots whose hashes are recorded for the primary run. |

The main forecasting split in `prep_main/run_splits.csv` assigns complete conditions to partitions: training 1,180 runs/118 conditions, validation 240/24, and test 240/24. No condition crosses partitions; the test conditions are distributed across Stages 1, 2, and 3 as 12, 5, and 7. The saved split metadata records condition-level splitting.

## Reproducibility boundary

The corpus and analysis outputs are publicly downloadable and support inspection of the experiment, split, predictions, metrics, checkpoints, and software environment. Exact replay of the primary training run is not established because the run-matched source snapshots are missing and their recorded hashes differ from the current public source. The retained training record also omits some settings reported as unavailable in the manuscript. Do not infer missing hyperparameters from defaults.

The Zenodo files are immutable within the published version. To make the Zenodo record itself consistent with this inventory, deposit a new version containing corrected embedded README/checklist/design text and the matrices under their corrected names, then update the DOI/version note here and in the manuscript. Until that deposit is made, describe v1.0.0 as containing the artifacts above **and** the stale embedded documentation noted in this file.
