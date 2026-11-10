# LDDoS forecasting notebooks v2.5

## Treatment-flag correction (v2.5.1)

Use `LDDoS_pipeline_v2_5_1_real.ipynb` for the corrected release.
Benign (`traffic_pattern=none`) runs must have zero attack-active samples.
Interference runs must have 2,400. A separate evaluation flag identifies the
nominal 120-second period in benign controls from timestamps and recorded
`pre_attack_baseline_s`. Original attack labels are unchanged. This avoids both
rejecting valid controls and omitting controls from treatment-period comparisons.
This correction passed a regression test and checks on all 60 local benign runs
plus six interference runs spanning the three stages.

Open `LDDoS_pipeline_v2_5_real.ipynb` in Google Colab and select a GPU runtime.
The training notebook includes all required Python scripts and the figures.
`LDDoS_visuals_v2_5.ipynb` is optional: use it later to regenerate figures from the
saved experiment. Set its `EXP` path to the experiment path printed by training.

## Drive inputs

Place these four files under `/content/gdrive/MyDrive/LLDoS/real_data/`:

- `ns3_stage1.csv`: complete canonical Stage 1 CSV, retaining `run_id`.
- `ns3_stage2.csv`: complete canonical Stage 2 CSV, retaining `run_id`.
- `ns3_stage3.csv`: complete canonical Stage 3 CSV, retaining `run_id`.
- `v6_run_matrix_DRAFT.csv`: exact run matrix used for collection. The historical
  filename is retained; the notebook hashes its contents and compares every run.

Expected runs: 660 + 360 + 640 = 1,660. Use complete canonical files including
baseline and treatment samples. Event CSVs are audit evidence, not model inputs.

## Protocol and corrections

- All runs are retained; matching rounded traces receive a diagnostic report.
- Stage comes from run IDs and is checked against the manifest and filename.
- Input values, run metadata, seeds, treatment counts, sample cadence and observed
  burst flags are checked. This does not replace event-log or scientific gate audits.
- Whole conditions are split, stratified by TCP variant and traffic pattern.
  Fixed seed 42 produces the same split; coverage tables expose missing levels.
  With the supplied matrix, the pooled split has 1,180 training, 240 validation,
  and 240 test runs, representing every stage, variant, minRTO and traffic category.
  Coverage of every cross-product combination is not guaranteed.
- The sender-feature ablation uses the exact main split manifest.
- Scaling uses training data only. A 64-sample history forecasts the individual
  50-ms receiver-goodput sample ending 10 samples after the last input sample.
  This is not the average goodput over the next 0.5 seconds.
- Seven architectures include a new TCN–BiLSTM–Attention model. The plain hybrid
  remains an attention ablation. Attention and BiLSTM only use observed history.
- Persistence, moving average and validation-tuned ridge are included.
- Report treatment-target forecasts as primary, with pre-treatment and whole-run
  summaries separately. Precise onset/steady-state metrics require actual recorded
  onset times and are not implemented in these notebooks.
- Primary MAE/RMSE: compute each run's error, average runs within condition, then
  average conditions equally. Mean per-run RMSE is not pooled RMSE.
- Average errors across training seeds before condition bootstrap. These CIs describe
  variation over held-out conditions for the fitted seeds. Seed SD is separate.
  No averaged CI bounds and no implicit ensemble.
- New experiment folders, hashes, saved predictions, source copies and package
  inventory prevent accidental mixing. Nonempty output folders cause an error.
- Visualization verifies saved artifacts; traces use the first held-out run by
  lexical run ID for each pattern. Traces and pooled scatter plots are descriptive.

Five seeds and four protocols can require substantial Colab time. To debug, create
a separate experiment with one seed and two epochs. Completed experiment directories
are intentionally not overwritten. Verified `--resume` mode checks the dataset,
model implementation, hyperparameters and seed list, skips completed model/seed
artifacts, and restarts only an incomplete model/seed from its beginning.

## Final statistical analysis

After `results_main_merged`, `results_s1_to_s2`, `results_s12_to_s3`, and
`results_nothr` have completed, upload and run
`LDDoS_final_statistical_analysis.ipynb`. It audits hashes and model/seed
completeness before performing condition-paired inference, Holm correction,
cross-phase summaries, and the throughput-history ablation. The notebook refuses
incomplete result folders and does not modify training artifacts. Its default
analysis label is exploratory; change that label only when a frozen protocol
documents the exact contrasts and multiplicity family before results were viewed.

After that analysis succeeds, run `LDDoS_final_results_visualization.ipynb`.
It verifies the statistical and training artifact hashes and exports five principal
journal figures: the main condition-balanced model comparison, cross-phase
generalization, throughput-history ablation, primary-model subgroup performance,
and deterministically selected forecast traces. It also exports prediction/residual
density and learning-curve supplements. Every figure is written as vector PDF and
400-dpi PNG with a caption table, selection record, and hash manifest. Seed-mean
predictions are confined to explicitly descriptive plots; inferential values remain
condition-level results from the statistical-analysis notebook.

## Scientific boundaries

ns-3 data are controlled simulation evidence. Forecast accuracy does not establish
attack detection, RTO causality, prevention effectiveness or real-network validity.
Identical control outcomes are retained and must be described when interpreting
replicates. Avoid test-guided architecture changes; use validation for development.

These notebooks contain no invented performance results. GPU compatibility and
full-corpus training must still be verified in the chosen Colab runtime.
