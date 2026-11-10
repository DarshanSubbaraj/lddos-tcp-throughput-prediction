# Local research data

This directory is deliberately excluded from Git. It contains large experiment outputs that
exceed standard Git hosting limits and should be shared through a dataset archive, Google Drive,
Zenodo, or Git LFS only when the quota and access policy have been decided.

The retained final ns-3 V6 exports are catalogued in
[`final_v6_manifest.md`](final_v6_manifest.md). The three combined CSVs are the training-ready
canonical data files. They are not synthetic data and must never be mixed with any synthetic
smoke data for a reported result.

Before analysis on another machine, verify the SHA-256 value in the manifest. The source code,
frozen design, runner, audit scripts, and data schema are versioned in this repository so the
collection can be reproduced without committing the raw data.
