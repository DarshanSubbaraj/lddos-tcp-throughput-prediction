# Paper v4 research record

## Purpose

This file governs the replacement manuscript for the earlier `Research Paper v003 (1).docx`. The new paper is a forecasting study grounded in the completed ns-3 V6 Stage 1 dataset. It does not repeat the earlier Docker testbed description, four-attacker topology, 192-configuration claim, MPCFF label, or unverified model metrics.

## Current evidence boundary

The completed batch is `data/ns3/v6-20261018T145630Z`.

- Stage 1 contains 660 accepted canonical CSV files and no rejected runs.
- The planned design is 66 Stage 1 cells with 10 repetitions per cell.
- Each attack treatment has a 120-second treatment interval sampled on a 50 ms grid; each CSV also preserves the baseline and required run metadata.
- Evidence files include run summaries and event logs. The paper treats direct RTO events as event-log evidence, not as an inference from a congestion-state proxy.
- Stages 2 and 3, and the final trained forecasting results, are not reported as completed evidence in Paper v4.

## What the manuscript claims

The paper studies whether a model can forecast receiver goodput 0.5 seconds ahead from a 3.2-second history of TCP-observable signals in the controlled conditions represented by Stage 1. The implemented candidate is a causal TCN followed by a BiLSTM and temporal attention. Bidirectionality is limited to samples already present in the history window.

The paper does not claim an operational detector, an LDDoS prevention mechanism, generalization to the public Internet, universal RTO lock-up, or a causal effect of period independent of burst length before the relevant Stage 2 and Stage 3 analyses are complete.

## Features and leakage policy

The forecasting feature tier contains only sender or receiver TCP measurements that would exist by the end of the input window:

- congestion window in bytes;
- RTT and RTT variation;
- retransmission count over the sample interval; and
- past receiver goodput.

The following are excluded from model inputs: `run_id`, seed, timestamps, sample index, labels, attack schedule fields, requested or achieved attack rates, UDP counters, queue values, drop counters, attacker counts, TCP congestion-state labels, and other experiment metadata. Preprocessing is fit on training runs only. Windows never cross run or segment boundaries.

## Evaluation protocol

The final forecasting experiment must hold out complete runs and, for the primary generalization result, complete experimental conditions. It must report per-run MAE and RMSE as primary errors, R-squared as a secondary descriptive metric, and condition-cluster bootstrap confidence intervals. Results must be compared with persistence and other declared non-neural baselines, plus standalone TCN, LSTM, BiLSTM, and CNN-BiLSTM variants. All final numbers require at least three training seeds and one untouched test evaluation.

## Update sequence

1. Keep the completed Stage 1 batch immutable and retain its manifests, summaries, event logs, source revision, and hashes.
2. Run the leakage checks and train the forecasting models only on Stage 1 canonical data.
3. Replace the result placeholders with script-generated tables and figures.
4. Add Stage 2 results before claiming that period matters after accounting for burst duration and peak rate.
5. Add Stage 3 results before claiming that any observed timing effect scales with the minimum RTO.
6. Verify every bibliographic reference against its original publication or DOI before submission.

## Manuscript outputs

- `paper/Research Paper v004.docx` is the review-ready rewritten manuscript.
- The earlier `Research Paper v003 (1).docx` remains a historical reference and is not modified.
