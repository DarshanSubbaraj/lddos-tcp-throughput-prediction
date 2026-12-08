# V6 realized experiment design

Status: **frozen as executed**. This document records the collected V6 design and the archived forecasting split. It is a retrospective design record, not a claim of prospective preregistration. The earlier proposal and its unanswered planning questions are preserved in [`v6_design_proposal.md`](v6_design_proposal.md); proposed alternatives in that document were not the authority for the reported results.

## Collection matrix

The authoritative matrices are [`configs/v6_cell_matrix.csv`](../configs/v6_cell_matrix.csv) and [`configs/v6_run_matrix.csv`](../configs/v6_run_matrix.csv). The cell matrix contains 166 unique conditions and the run matrix contains 1,660 unique runs, with ten repetitions per cell.

| Stage | Conditions | Runs | Scope |
|---|---:|---:|---|
| 1 | 66 | 660 | Equal-mean periodic grid, matched aperiodic schedules, benign and constant controls, anchor |
| 2 | 36 | 360 | Period, burst-duration, and peak effects with matched constant controls |
| 3 | 64 | 640 | Transfer across 200 ms and 1,000 ms minimum-RTO settings |
| **Total** | **166** | **1,660** | Three complementary controlled scopes |

The network scenario uses one long-lived TCP flow and two UDP sources on a 100 Mb/s bottleneck, 300-packet maximum queue, 1,400-byte UDP payloads, and ns-3.46.1. The configured topology and timing are specified in the simulator source and matrix/configuration files. This controlled two-source setup is not a model of all operational LDDoS traffic or network topologies.

## Forecasting analysis and split

The archived primary forecasting analysis uses 50-ms samples, a 64-sample (3.2-s) input window, and a 10-sample (0.5-s) forecast horizon. Inputs are TCP-observable measurements; attack schedule labels are not model features. Preprocessing and target scaling are fit on training data only.

The authoritative split is `prep_main/run_splits.csv` in the archived model-analysis results. It assigns complete conditions, not individual runs, to partitions: 1,180 runs / 118 conditions for training, 240 runs / 24 conditions for validation, and 240 runs / 24 conditions for testing. No condition is shared across partitions. The test set contains 12 Stage 1, 5 Stage 2, and 7 Stage 3 conditions. The split metadata records `split_mode: condition` and seed 42. This analysis split is distinct from the simulation run matrix, which specifies which runs were collected.

Cross-phase transfer analyses use their separately archived split manifests and are not interchangeable with the primary 24-condition test split. Results and statistical procedures are documented in the manuscript and archived analysis outputs.

## Reproducibility boundary

The matrices, condition split manifest, predictions, metrics, model checkpoints, and captured software environment provide a partial audit trail. The exact training and model source snapshots recorded by the primary run are not available in the public repository, and their recorded hashes differ from the current repository files. Therefore the archived outputs cannot be exactly replayed from the current public source. Missing training settings remain disclosed in the manuscript; they are not inferred from defaults.

The release does not establish external validity beyond this simulated topology and traffic design. In particular, it does not demonstrate attack detection, attack attribution, prevention, or real-network effectiveness.
