# Token-efficient multi-model collaboration

Do not upload the full repository or repeat the whole paper in every model. Give each model one
bounded evidence packet and require structured deltas. ChatGPT/Codex remains the integrator and
accepts suggestions only after executable or source-level verification.

## Gemini Pro: literature and novelty assistant

Send `CLAIM_LEDGER.md`, the abstract/method section, and the final model specification—not raw
data or notebooks—with this prompt:

> Find primary peer-reviewed sources that directly bear on each claim in the attached ledger.
> Return a table with DOI/URL, exact supported claim, study setting, dataset, baselines, and the
> limitation that prevents overgeneralization. Flag unverifiable or retracted sources. Then compare
> the implemented TCN-BiLSTM with the closest three methods and state what novelty, if any, remains.
> Do not rewrite prose and do not invent citations. Maximum 1,200 words.

## Claude: methods and statistics assistant

Send `experiment.toml`, `DATA_DICTIONARY.md`, `CLAIM_LEDGER.md`, and generated metric/split
manifests with this prompt:

> Act as a methods co-investigator. Audit this protocol for leakage, pseudoreplication, invalid
> controls, insufficient temporal resolution, confounding, metric misuse, and unsupported causal or
> prevention claims. Separate provable defects from questions requiring raw data. For every defect,
> propose the smallest executable test or protocol change. Output only a severity-ranked table and
> a go/no-go checklist. Maximum 1,200 words.

## Integration rule

Store each response with model/date/prompt metadata. Convert accepted suggestions into tests,
protocol revisions, or claim-ledger changes. A model's agreement is not evidence; the resulting
data, code, and cited primary source are evidence.

