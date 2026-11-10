# Canonical data dictionary

One row represents one sampling interval in one run. Raw data must be append-only.

| Column | Unit | Role |
|---|---:|---|
| `timestamp_ns` | ns since Unix epoch | stable wall-time estimate derived from the experiment-start epoch and monotonic clock; use `monotonic_ns` for within-run timing |
| `monotonic_ns` | ns on container monotonic clock | interval timing and ordering within a run |
| `sample_elapsed_s` | s | actual monotonic elapsed time used in throughput arithmetic |
| `run_id` | text | immutable experiment/repetition identifier |
| `scenario_class` | category | `benign`, `lddos`, or named non-LDDoS control |
| `condition_id` | category | exact treatment cell, such as `lddos-p200ms`; split-stratification metadata |
| `sample_index` | integer | monotonically increasing within run |
| `segment_id` | integer | increments after a missed grid deadline; sequences may not cross segments |
| `cwnd_bytes` | bytes | raw sender congestion window |
| `rtt_ms` | ms | sender RTT estimate |
| `rttvar_ms` | ms | sender RTT variation estimate |
| `retransmits_delta` | count/interval | retransmission counter increment |
| `packets_sent_delta` | count/interval | sent packet counter increment |
| `acked_bytes_delta` | bytes/interval | acknowledged legitimate-flow byte counter increment |
| `packets_lost_delta` | count/interval | optional directly measured loss counter increment |
| `loss_pct` | percent | optional `100 * lost / sent`; never inferred from retransmissions |
| `throughput_mbps` | Mbit/s | `acked_bytes_delta * 8 / measured_elapsed_s / 1e6` |
| `attack_requested_pps` | packet/s | metadata only |
| `attack_achieved_pps` | packet/s | server-received average over the treatment interval; metadata only |
| `attack_period_s` | s | label/metadata only; never a feature |
| `attack_duty_cycle` | fraction | label/metadata only; never a feature |
| `analysis_label` | categorical | blank outside treatment; `lddos_candidate`, `constant_control`, or `benign` during treatment; exclude from model features |
| `attack_burst_packets` | count | derived label/metadata only; never a feature |
| `active_attackers` | count | label/metadata only; never a feature |
| `attack_treatment_active` | binary | 1 when any part of the row's measured interval overlaps the UDP treatment; ground-truth metadata only |
| `attack_burst_active` | binary | 1 when the measured interval overlaps a scheduled periodic on-burst (or active constant UDP); metadata only |
| `attack_overlap_fraction` | fraction [0, 1] | fraction of the complete measurement interval overlapping scheduled attack activity; metadata only |
| `traffic_pattern` | category | `none`, `constant`, or `periodic`; metadata only |
| `attack_phase_s` | s | randomized phase offset relative to the baseline boundary |
| `pre_attack_baseline_s` | s | benign measurement duration before UDP treatment begins |

`attack_achieved_pps` is the aggregate packet rate received by the server, not the requested rate
or sender-side `send()` success rate. Per-interval delivered counts are retained in each run's
evidence directory. Receiver rate is not required to equal offered rate because bottleneck loss is
part of the treatment; the validator checks the sender's offered rate separately and records a
delivery ratio.

Requested attack settings are not substitutes for measurements. All feature columns must be
available to the proposed online system at prediction time.

`loss_pct` is excluded from the default model until a directly measured, interval-aligned loss
source is present. TCP retransmissions must never be renamed as packet loss.

