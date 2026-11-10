# ns-3 Shrew/LDDoS mechanism pilot

This pilot is a new simulation experiment. It does not alter, replace, or silently combine the
existing Docker measurements. Its first purpose is mechanism identification, not model training.

## Why these four conditions

Every TCP variant and seed receives the same four treatments:

1. `benign`: no competing UDP traffic.
2. `constant-matched`: continuous UDP with the same mean offered packet rate as the periodic cases.
3. `periodic-near-rto`: short overload bursts aligned to the explicitly configured 500 ms MinRTO.
4. `periodic-off-rto`: equal-mean and equal-duty periodic traffic at 325 ms.

The periodic peak is approximately 228.5 Mbit/s including IPv4/UDP headers, so it can overflow a
100 Mbit/s bottleneck. Its average is approximately 22.85 Mbit/s, below the predeclared 30% ceiling.
This separates a low-average periodic mechanism from ordinary sustained congestion. The 50 ms
observation interval is retained because the shortest on-window is 32.5 ms and because the current
model interface uses that grid; raw simulator events remain more precise than this export grid.

The candidate label is deliberately `lddos_candidate`, not `lddos`. A run earns a mechanism label
only after batch analysis shows that near-RTO periodic traffic produces repeatable queue overflow,
TCP congestion/backoff evidence, and goodput degradation beyond both the matched constant control
and the off-RTO periodic control.

## Install and run

Use a native Ubuntu installation or WSL2, not Docker Desktop's Linux VM, for the ns-3 experiment.
Download and build the ns-3 release recorded in `configs/ns3_pilot.toml`. From PowerShell, first
inspect the complete plan without running anything:

```powershell
.\ns3-pilot.ps1 -Plan
```

Then run one seed across all conditions and both TCP variants:

```powershell
.\ns3-pilot.ps1 -Ns3Root /home/<user>/ns-3.46.1 -WslPython /path/to/venv/bin/python -Quick
```

If all eight runs are accepted, resume the same batch and complete the 40-run pilot:

```powershell
.\ns3-pilot.ps1 -Ns3Root /home/<user>/ns-3.46.1 -WslPython /path/to/venv/bin/python
```

The runner records a successful quick gate as `quick_complete`, then the command without `-Quick`
expands that same batch to the full plan. The first eight accepted CSVs are hash-checked and skipped.
Use `-NewBatch` only for an intentionally new independent experiment.

## Output and scientific limitations

Accepted CSVs are written under `data/ns3/<batch>/canonical/`; logs, per-run manifests, and the
simulator summary are under that batch's `evidence/` and `work/` directories. Simulation time is
explicitly marked as relative time and must never be interpreted as Unix wall time.

Schema-v4 exports `acked_bytes_delta` as a compatibility alias for receiver-delivered TCP bytes.
Accordingly, `throughput_mbps` is receiver goodput, not an endpoint ACK counter. `rttvar_ms` is an
EWMA absolute deviation derived from the ns-3 RTT trace. `retransmits_delta` counts sender TCP
retransmission trace events in each interval. The TCP sender and receiver buffers are explicitly
sized above twice the approximate bottleneck bandwidth-delay product so the legitimate flow can
fill the bottleneck instead of becoming socket-buffer limited. `queue_tcp_drops_delta` and
`queue_udp_drops_delta` are classified from the explicit bottleneck `FifoQueueDisc` Drop trace;
`queue_other_drops_delta` records non-IPv4/TCP/UDP items. `tcp_loss_state_entries_delta` counts
entries into ns-3 `CA_LOSS`. This is a defensible RTO/loss-state proxy because ns-3 documents
`CA_LOSS` as RTO-timeout or SACK-reneging state, but it is not a direct RTO-expiration callback.
The pilot must therefore report this field as zero when no loss-state entry occurs, rather than
claiming that a fixed `tcp_rto_us` value proves a timeout.

The v4 export also records `device_queue_packets`, device-queue TCP/UDP/other drops, and
interval-level UDP sent/received packets and bytes. The bottleneck device queue is set to a
minimal one-packet queue so the declared 300-packet FifoQueueDisc is the only substantial
buffer. TCP MSS is explicitly set to 1,448 bytes. Repetition-specific TCP start and attack-onset
jitters are recorded in the run manifest and are not model features.
`attack_burst_active` remains the analytic schedule label; `attack_burst_observed` is set from
actual interval UDP transmissions and should be used when aligning packet effects to bursts.
The v4 factorial gate keeps the declared 20-second pre-treatment baseline fixed; repetition
variation comes from TCP start jitter and periodic phase, so treatment onset must remain at the
declared boundary.

The separate v5 RTO calibration uses 4,000 packets/s per attacker at 25% duty (2,000 aggregate
mean packets/s), with 500 ms near-RTO and 325 ms off-RTO periods. Its `analysis_label` is blank
outside an active treatment window, `lddos_candidate` or `constant_control` during treatment,
and `benign` for no-attack runs; it is an analysis label, never a model feature. v5 runs include a one-second post-measurement
UDP drain tail. `attack_receiver_achieved_pps` is computed only through measurement end; the
summary separately reports packets received during the drain.

For instrumentation validation, run the scenario directly with `--positiveControl=true` and
`--outageDuration=2.0`. A valid positive control must show CA_LOSS entries, an RTO above the
configured 500 ms minimum, and a roughly 500 ms goodput stall. This control is not part of the
factorial training dataset.

Do not pool ns-3 rows with Docker rows as if they were exchangeable observations. Train and report
simulation and native-Linux domains separately, then use cross-domain validation to evaluate
generalization.
