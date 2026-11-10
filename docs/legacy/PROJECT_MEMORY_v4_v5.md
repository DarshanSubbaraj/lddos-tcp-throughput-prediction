# LDDoS Research Rebuild Memory

## Scope

- Active rebuild: `C:\Users\Darsh\.codex\.chatgpt-projects\g-p-6ad22a8db6688191a07f499ebc0f2687\lddos_rebuild`.
- Legacy `C:\Darshan\SRIP\lddos_docker` is out of scope and must remain untouched.
- Final model training will use Google Colab and only accepted, audited exports.

## Current ns-3 state

- Engine: ns-3.46.1 under WSL2; Docker data is not pooled with ns-3 rows.
- Corrected pilot is protocol v4 in `configs/ns3_pilot.toml`; v3 outputs are archived exploratory evidence.
- C++ scenario: `ns3/scratch/lddos-rebuild-pilot.cc`.
- v4 exports sender TCP retransmission events, explicit FifoQueueDisc occupancy, device queue occupancy, qdisc/device TCP/UDP/other drops, interval UDP sent/received packets and bytes, and `tcp_loss_state_entries_delta`.
- v4 also exports `attack_burst_observed`, derived from actual interval UDP transmissions; `attack_burst_active` remains the analytic schedule label.
- `CA_LOSS` is a loss-state proxy: ns-3 documents it as RTO-timeout or SACK-reneging state. It is not a direct RTO-expiration callback. A fixed `tcp_rto_us` value alone must never be described as proof of a timeout.
- TCP buffers are 4 MiB and MSS is explicitly 1,448 bytes. The bottleneck FifoQueueDisc is 300 packets; the underlying device queue is minimal (1 packet) so the declared qdisc is the only substantial buffer.

## Verification completed

- ns-3 build succeeds after v3 instrumentation.
- Short v4 smoke run succeeds: 200 rows, MSS-sized goodput, qdisc max occupancy 300, and exact UDP accounting (14,998 sent = 9,832 received + 5,166 qdisc drops).
- v4 positive-control smoke succeeds: one CA_LOSS entry, RTO rises to 2,000,000 us, and a 30-sample (1.5 s) zero-goodput run; this validates the loss/timeout instrumentation.
- The v4 factorial gate keeps the declared 20-second pre-treatment baseline fixed. Randomization is through TCP start jitter and periodic phase; attack-onset jitter is disabled so the baseline is not silently shortened.
- Targeted Python tests: 9 passed with workspace-local basetemp.
- The prior 8-row quick batch `data/ns3/ns3-pilot-20261017T154923Z` is superseded schema-v1 diagnostic evidence and must not be used for final training.

## Scientific gate before full collection

1. Run a fresh v4 quick batch: one repetition, both TCP variants, all four conditions.
2. Confirm all 8 CSVs are accepted and contain the v4 instrumentation columns.
3. Audit per-condition TCP/UDP drops, retransmissions, CA_LOSS entries, achieved attack rate, goodput, and baseline identity.
4. Do not gate on the hoped-for treatment ordering. Require instrumentation validity and timeout-mechanism engagement; use the 40 runs to estimate treatment variation.
5. Full collection is 5 repetitions x 2 TCP variants x 4 conditions = 40 runs; split by run, never by individual rows.

## v5 calibration result

- Separate v5 configuration: `configs/ns3_rto_v5_pilot.toml`.
- Accepted quick gate: `data/ns3/ns3-pilot-20261017T201931Z`.
- Parameters: 4,000 peak pps per attacker, 25% duty, 2,000 aggregate mean pps; near period 500 ms; off period 325 ms; MSS 1,448; one 300-packet qdisc layer.
- Near-RTO produced one CA_LOSS entry and 1-second RTO in both NewReno and CUBIC. Off-RTO produced zero CA_LOSS in both. Near-RTO goodput was lower than off-RTO in both.
- This is sufficient to proceed to a separate 40-run v5 collection, while preserving v4 and earlier v5 batches as historical evidence.
