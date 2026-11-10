# V6 collection transfer manifest

The project folder is the source of truth for the final V6 collection. Do not use
`data-20261110T155346Z-1-001.zip` as a release source because it does not contain the Stage 3
combined corpus.

The prepared archives were published as [Zenodo record 24116528](https://doi.org/10.5281/zenodo.24116528).
The contents of a published record are immutable. Create a new Zenodo version if a corrected
archive or additional file must be released.

## Prepared upload files

The following checked ZIP files are ready in `data/zenodo_packages/`. They are intentionally
ignored by Git.

| File | Size | Contents | SHA-256 |
|---|---:|---|---|
| `v6-ns3-collection.zip` | 165.73 MB | 6,669 files: real Stage 1--3 corpus, evidence, summaries, matrices, documentation, and file hashes. No synthetic data. | `6976cb9d23385b8004ea81f8198b901d505566f99c82bdfcf48c6f239d617ecb` |
| `v6-model-analysis-results.zip` | 259.06 MB | 483 files: four authoritative preparation/result sets, predictions, metrics, checkpoints, environment capture, and file hashes. No synthetic data. | `ae65407079756370947242e58142432ed587161cbc64071dbe45171be531e0a2` |

## Verified collection files

| Stage | Corpus file | Runs | Corpus size | SHA-256 | Per-run events | Per-run summaries |
|---|---|---:|---:|---|---:|---:|
| 1 | `data/ns3/v6-20261018T145630Z/v6_stage1_combined.csv` | 660 | 764.78 MB | `c8477363ed8f548d123af0c4adf65d5ab2d126993adee2d31016e0c146ab800c` | 660 | 660 |
| 2 | `data/ns3/v6-stage2-20261019T165725/v6_stage2_canonical_combined.csv` | 360 | 408.37 MB | `104636c1b5796e7d0d1f0ef3a12fc9d2dc7ee874ebd015ca0057d07b80ea3c59` | 360 | 360 |
| 3 | `data/ns3/v6-stage3-20261019T160000Z/v6_stage3_canonical_combined.csv` | 640 | 737.49 MB | `b6731087263906108484289766da703ea2b103a1cea552e2fdd01ef75c0e270c` | 640 | 640 |

The three corpus files contain 1,660 accepted runs. Each time series remains identifiable by
`run_id`. Event files are in each stage's `evidence/` folder. Per-run simulator summaries are in
each stage's `work/` folder.

## Zenodo deposit contents

Upload only real ns-3 V6 data. Do not include `data/synthetic_v6*`.

```text
v6-ns3-collection/
  README.md
  SHA256SUMS.txt
  stage1/v6_stage1_combined.csv
  stage1/evidence/
  stage1/work/*.summary.json
  stage2/v6_stage2_canonical_combined.csv
  stage2/evidence/
  stage2/work/*.summary.json
  stage3/v6_stage3_canonical_combined.csv
  stage3/evidence/
  stage3/work/*.summary.json
  v6_cell_matrix.csv
  v6_run_matrix.csv
```

The currently retained combined CSVs are the authoritative corpus. If a reviewer specifically
requires separate canonical files, reconstruct them from the combined CSV by `run_id` in a
separate release subfolder and publish a checksum manifest for those reconstructed files.

## Analysis-results archive

The recovered original model outputs are in
`data/analysis_results/real_v25_20261020T102127_684927Z/`. Deposit only these authoritative
folders:

```text
prep_main/                  results_main_merged/
prep_s1_to_s2/              results_s1_to_s2/
prep_s12_to_s3/             results_s12_to_s3/
prep_nothr/                 results_nothr/
environment_pip_freeze.txt
```

The `prep_*` folders contain split manifests, prepared datasets, feature definitions, and scaler
parameters in `meta.json`. The `results_*` folders contain predictions, per-run metrics, condition
errors, summaries, and checkpoints. Do not deposit duplicate/older result folders such as
`results_main`, `results_nothr_before_attention`, or `worker_*`. The hashes in
`audit/uploaded_final_stats_v4_20261020/final_statistical_analysis_v4/analysis_manifest.json`
have been verified against the recovered authoritative files.

For a single DOI, upload both prepared ZIP files to the same Zenodo draft. A separate linked
analysis-results record is optional only if you want the model outputs versioned independently.
