# Final V6 dataset manifest

These are the retained canonical combined exports. Individual run-level canonical CSV files
were intentionally removed after verification to reduce file count; each combined file can be
partitioned by `run_id` if per-run files are needed again.

| Stage | Local file | Runs | Rows | Size | SHA-256 |
|---|---|---:|---:|---:|---|
| Stage 1 | `data/ns3/v6-20261018T145630Z/v6_stage1_combined.csv` | 660 | 1,905,441 | 764.78 MB | `c8477363ed8f548d123af0c4adf65d5ab2d126993adee2d31016e0c146ab800c` |
| Stage 2 | `data/ns3/v6-stage2-20261019T165725/v6_stage2_canonical_combined.csv` | 360 | 1,030,899 | 408.37 MB | `104636c1b5796e7d0d1f0ef3a12fc9d2dc7ee874ebd015ca0057d07b80ea3c59` |
| Stage 3 | `data/ns3/v6-stage3-20261019T160000Z/v6_stage3_canonical_combined.csv` | 640 | 1,847,844 | 737.49 MB | `b6731087263906108484289766da703ea2b103a1cea552e2fdd01ef75c0e270c` |

Total: 1,660 runs and 4,784,184 rows.

Each CSV has 48 columns and is accompanied locally by event evidence and run summaries. The
combined CSVs are the primary inputs for model development; direct RTO-event claims require the
corresponding event evidence.
