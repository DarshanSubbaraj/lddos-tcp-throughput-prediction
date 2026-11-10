# Network experiment runner

This directory specifies the corrected topology for newly collected data. It is intentionally
separate from the legacy Docker environment.

The bottleneck must report and verify all three configured impairments before a run begins:

1. 100 Mbit/s rate limit;
2. 20 ms one-way delay;
3. 0.1% random packet loss.

Pre/post `tc -s qdisc` output, the built image ID and root-filesystem layers, stable hashes of the
source/build inputs and in-image executables, monotonic-derived Unix timestamps, requested attack
parameters, sender-offered and server-received packet rates, and relevant kernel/TCP settings are
written into each run's manifest and evidence bundle. A run failing verification is invalid, not a
candidate for silent cleanup.

Collection resolution is 50 ms because a 1 s interval cannot identify 200–500 ms periodic
behaviour. Warm-up is benign and excluded from saved measurement rows; non-smoke runs use 30 seconds.
Each non-benign run also contains a 20-second measured benign baseline before a randomized treatment
phase. Every row records the fraction of its interval that overlaps an active attack burst. Cooldown
rows are excluded.

## One-command runner on Windows

Start Docker Desktop in Linux-container mode, then run from the project directory:

```powershell
.\pilot.ps1 -Mode Smoke
```

The smoke run takes roughly one minute and must pass before the research pilot:

```powershell
.\pilot.ps1
```

After the pilot is audited, generate the predeclared final dataset with:

```powershell
.\pilot.ps1 -Mode Full
```

Resumption is automatic. Re-running the same command uses the current incomplete batch, skips every
accepted run, and retries only unfinished or quarantined runs. Each retry is retained as a separate
`attempt-NNN` directory. To intentionally start a new independent batch, use:

```powershell
.\pilot.ps1 -NewBatch
```

The pilot runs five conditions with three independent repetitions (15 runs total): benign,
equal-average-rate constant UDP, and LDDoS at 200, 500, and 1000 ms periods. The smoke mode runs
one repetition of benign, constant UDP, and 200 ms LDDoS. Accepted CSV files are written
under `data/canonical/<batch>/`; invalid runs go under `runs/<batch>/quarantine/`. The command exits
with code 2 when any run is quarantined. Raw logs, attacker summaries, manifests, and qdisc evidence
remain under `runs/<batch>/staging/` for diagnosis.

Full mode runs 10 repetitions of eight conditions (80 runs), adding capacity reduction, increased
delay, and increased random loss as non-LDDoS degradation controls. Its state is independent from
Smoke and Pilot, and it is the only runner mode intended for final inference.

The runner builds the shared `lddos-rebuild-runner:local` image exactly once. All seven services
reuse that image, preventing parallel Compose builds from racing to export the same tag.

The runner measures TCP goodput from acknowledged bytes in Linux `TCP_INFO`; it does not treat
socket-buffer writes as delivered throughput. Congestion window is stored in bytes. Requested and
sender-offered attack rates are preserved separately from the server-received achieved rate.

Sampling uses Linux's monotonic clock. A missed deadline is skipped and starts a new segment; the
collector never emits rapid catch-up rows. Validation quarantines a run when more than the
predeclared 0.5% of grid points are missing, applies the timing bound to every emitted interval, and
rejects physically implausible sustained goodput relative to the configured bottleneck. Each row
retains the acknowledged-byte delta used to calculate goodput.

