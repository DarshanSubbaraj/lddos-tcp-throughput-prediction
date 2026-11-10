# Claim ledger

Every manuscript claim must point to a generated artifact and pass the stated gate.

| Claim | Required evidence | Minimum gate | Current status |
|---|---|---|---|
| Future throughput forecasting | Held-out run predictions; persistence, ridge, LSTM, TCN and TCN-BiLSTM baselines | Confidence interval and paired per-run comparison | Not run |
| LDDoS detection | Benign, LDDoS and non-LDDoS degradation runs; threshold fixed on validation set | AUROC/AUPRC plus operating-point precision, recall, FPR and delay | Not run |
| Cross-configuration generalization | Test attack periods/rates absent from training | Separate in-domain and OOD tables | Not run |
| Prevention/mitigation | Closed-loop controller versus no-action and simple-controller baselines | Better goodput/latency without unacceptable false interventions | Not run |
| MPCFF novelty | Implemented feature-fusion module plus parameter-matched ablation | Significant improvement over simpler attention/fusion | Not implemented |

The manuscript must not upgrade “Not run” or offline simulation to an empirical claim.

