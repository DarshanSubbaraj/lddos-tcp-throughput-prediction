# V6 design (DRAFT for approval, not frozen)

Status: replaces the earlier V6 outline. Nothing here is frozen until the decisions in section 14 are answered. Items marked **PROPOSED** are defaults I chose; they need your approval.

## 1. Claim

At equal mean attack load, RTO-mediated TCP degradation depends on the relationship between attack period, burst duration, attack peak rate and minimum RTO.

V6 does not assume that sustained Shrew lock-up will occur. "No RTO effect at any setting" is an allowed outcome.

## 2. What v5 established (inputs to this design, from the CSVs)

- Peak was 8,000 pps = 89.6 Mbps payload, i.e. 0.896x the 100 Mbps bottleneck. Bursts squeezed TCP; they did not overflow the queue on their own.
- Goodput fell 52-68% versus benign at 22.4% mean load, but via cwnd suppression, not timeouts.
- Direct RTO signature: 7/20 near-RTO runs (Cubic 5/5, NewReno 2/5), exactly one CA_LOSS each, 1.10-1.45 s after onset. 0/10 off-RTO. No run had more than 1 CA_LOSS. 0/40 lock-up.
- Benign and constant cells were essentially deterministic across reps (SD of mean <= 0.003 Mbps).
- `attack_burst_active`, `attack_overlap_fraction` and `attack_phase_s` were offset from real transmission by exactly one burst length.
- 250/500 ms windowed goodput exceeded link capacity (up to 128.5 / 110.4 Mbps).

v5 stays frozen and is never mixed with v6 in training or testing. It is used only as a regression target (gate G1).

## 3. Factors

| Factor | Levels |
|---|---|
| TCP variant | TcpNewReno, TcpCubic |
| Minimum RTO | 200, 500, 1000 ms |
| Peak rate rho (aggregate, payload basis, x 100 Mbps) | 1.0, 1.25, 1.5 (plus v5 anchor 0.896) |
| Period ratio T / minRTO | 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0 |
| Burst length B | derived from mean-matching, or crossed explicitly (Stage 2) |

Fixed: 2 UDP attackers, 1 TCP flow, 100 Mbps bottleneck, 300-packet queue, MSS 1,448, payload 1,400, ns-3.46.1 (WSL), 120 s treatment, 20 s baseline, 30 s warmup, 50 ms grid.

**Peak definition.** rho = aggregate peak payload rate / 100 Mbps. Capacity is 8,928.6 pps at 1,400-byte payloads. Per-attacker pps is 4,464 / 5,580 / 6,696, giving totals 8,928 / 11,160 / 13,392 and effective rho 0.99994 / 1.2499 / 1.4999. Log the on-wire (IP) basis as well; it is at least 2% higher.

**Mean load.** Fixed at 2,000 pps (22.4 Mbps, 22.4% of the link, below the 30% limit) wherever "equal mean" is claimed. Duty = mean / peak = 0.2240 / 0.1792 / 0.1493.

**The identity that forces the design.** With mean fixed, B = T x duty, so period, burst length and peak cannot all vary independently. Stage 1 varies (T, rho) with B derived. Stage 2 crosses (T, B, rho) and lets the mean vary, so every Stage 2 periodic cell has a constant control at its own mean.

## 4. Stages (draft matrix: `v6_cell_matrix_DRAFT.csv`, `v6_run_matrix_DRAFT.csv`)

| Stage | Purpose | Cells | Runs (10 reps) |
|---|---|---|---|
| 0 | Instrumentation gate (excluded from confirmatory analysis) | n/a | about 90 |
| 1 | minRTO 500: rho x period grid, aperiodic twins, controls, v5 anchor | 66 | 660 |
| 2 | minRTO 500: cross T x B x rho, mean varies (<= 30 Mbps) | 36 | 360 |
| 3 | minRTO transfer (200, 1000), rho 1.0 and 1.5, full ratio grid, controls | 64 | 640 |
| Confirmatory total | | 166 | **1,660** |

**Stage 1 cells (per TCP variant).** Benign; constant at 22.4 Mbps; v5 anchor (8,000 pps, T=500, B=125 ms); 21 periodic cells (3 rho x 7 ratios); 9 aperiodic twins (3 rho x ratios 0.5, 1.0, 2.0).

Burst lengths (ms), T = 125 / 250 / 375 / 500 / 625 / 750 / 1000 ms:

| rho | B (ms) |
|---|---|
| 1.0 | 28.0, 56.0, 84.0, 112.0, 140.0, 168.0, 224.0 |
| 1.25 | 22.4, 44.8, 67.2, 89.6, 112.0, 134.4, 179.2 |
| 1.5 | 18.7, 37.3, 56.0, 74.7, 93.3, 112.0, 149.3 |

**Aperiodic twin (new, my addition).** Same B, peak and mean as the periodic cell, but start-to-start intervals drawn from U(0.5T, 1.5T) (mean T). This isolates whether periodic alignment matters or burstiness alone does. Neither earlier plan had this control. It costs 180 runs; remove it if budget forces.

**Stage 2 grid.** T in {250, 500, 1000} ms, B in {40, 80, 160} ms, rho in {1.0, 1.5}, minus combinations whose mean exceeds 30 Mbps. That leaves 12 periodic cells per variant. Means: rho 1.0 gives 4, 8, 16 Mbps; rho 1.5 gives 6, 12, 24 Mbps. Six constant controls per variant, matched to within 0.4%.

**Stage 3 grids.** minRTO 200: T = 50, 100, 150, 200, 250, 300, 400 ms. minRTO 1000: T = 250, 500, 750, 1000, 1250, 1500, 2000 ms. Benign and constant controls at each minRTO. Because B is proportional to T at fixed mean, this stage tests whether the vulnerable period scales with minRTO (RTO-tied) or stays at a fixed absolute time (RTT- or buffer-tied). It does not separate B from T inside one minRTO; Stage 2 does that.

**Execution order** is 1, 2, 3 regardless of outcomes. No outcome-dependent skipping. The only permitted stop is the gate feasibility rule (G6).

## 5. Randomization

- One seed per run (draft: 700001 upward, all unique) and four separate RNG streams: TCP start, attack phase, attack onset, aperiodic gaps. Log all stream assignments.
- Attack onset jitter must be non-zero (v5 had 0). Range **PROPOSED**: attack start = baseline end + U(0, 10 s), plus a random phase within the period.
- Do not assume randomization works. Gate G4 tests it.

## 6. Required instrumentation

Event log per run (not only the 50 ms grid):

- RTO expiry timestamp, RTO value before and after, backoff count
- cwnd and ssthresh before and after each timeout
- congestion-state transitions
- exact burst start and end times (sender side), per-burst sent, received and dropped packets
- queue drops by protocol (queue and device)
- TCP flow count, RNG stream assignments
- measurement-end and drain accounting (drain-received packets per run)

Check which trace sources exist in ns-3.46.1 for RTO expiry; a small source patch may be needed. I have not verified this.

Remove or fix the schedule-flag offset. If any schedule field is kept, add an in-simulation assertion that it matches actual transmission within one packet interval.

`CA_LOSS` remains a proxy only. Timeout evidence comes from the event log.

## 7. Outcomes

Windows: burn-in = first 5 s after onset (**PROPOSED**). Report onset (0-5 s) and steady state (after 5 s) separately everywhere.

Primary:

1. Steady-state RTO expirations per burst (from the event log).
2. Excess goodput loss = goodput(constant at same mean, same variant, same minRTO) minus goodput(periodic), over the steady-state treatment mean.

Secondary: time from burst onset to RTO; cwnd collapse events (cwnd to 1 MSS); retransmission rate; stall fraction; backoff-count distribution; share of excess loss attributable to RTO downtime.

Rate summaries use whole-treatment means or non-overlapping 2 s windows. 250 ms windows are used only to detect stalls (windows under 1 Mbps). 50 ms samples are never rate estimates.

**Sustained lock-up (PROPOSED, direct):** in one run, at least 10 steady-state RTO expirations, at least 3 expirations with backoff count 2 or more, and at least 10% of steady-state 250 ms windows under 1 Mbps.

Degenerate runs (mean goodput under 1 Mbps) are reported, never excluded. They may be the phenomenon of interest.

## 8. Hypotheses and falsification

Confirmatory (family of H1-H3, per TCP variant, so 6 tests; Holm correction at familywise 0.05; run-level permutation tests; paired by rep where pairing exists; effect sizes with bootstrap CIs over runs):

- **H1 peak rate.** At T = minRTO, steady-state RTO rate is higher at rho 1.5 than at rho 1.0. Support: rate ratio at least 2 with CI excluding 1 (**PROPOSED**). Falsified if no increase.
- **H2 minRTO scaling.** The steady-state RTO-rate profile over T/minRTO peaks at the same ratio (within one grid step) for minRTO 200, 500 and 1000, and the profile is not flat (max/median at least 2, **PROPOSED**). Falsified if the peak sits at a fixed absolute period regardless of minRTO, or the profile is flat.
- **H3 periodicity beyond burstiness and burst length.** At T = minRTO, periodic cells show higher steady-state RTO rate and excess loss than their aperiodic twins, and the T effect remains after B and rho are included (Stage 2 regression with T, B, rho). Falsified if aperiodic twins match periodic, or B alone explains the effect.

Exploratory (no confirmatory claim): RTO share of excess loss, Cubic vs NewReno, peak-rate effect on excess loss without RTO, onset-event incidence.

## 9. Pre-collection gate (Stage 0, about 90 runs, discarded from confirmatory analysis)

| Gate | Test | Pass |
|---|---|---|
| G1 v5 regression | v5 config on new code: 3 reps each benign and constant per variant; 5 reps near-RTO per variant | Benign 96.08 (NR) / 96.40 (Cubic) and constant 74.02 / 74.36 within 0.05 Mbps; near-RTO within the v5 range widened by 0.5 Mbps (NR 31.02-31.49, Cubic 36.14-36.75) |
| G2 burst timing | Logged bursts vs first/last UDP transmit times | Match within one packet interval; packets per burst = peak x B within 1 |
| G3 accounting | sent = meas-received + drain-received + drops | Residual exactly 0 in every run |
| G4 randomization | One cell (rho 1.5, T = minRTO), both variants, 5 reps each for: TCP start only, phase only, onset only, aperiodic gaps/seed only, all (50 runs) | Each declared source changes run-level outcomes beyond numerical noise; otherwise add randomization before Stage 1. Used to set reps (power rule written before Stage 1). |
| G5 instrumentation | RTO events, ssthresh, backoff logged | RTO expirations reconcile with loss-state entries |
| G6 feasibility | rho 1.0, 1.25, 1.5 at T = minRTO, 3 reps per variant | Decision made in advance: if no steady-state RTO expirations occur at rho 1.5 in any smoke cell, STOP and revise the setup (queue, flows, burst parameters) before Stage 1. This gate answers feasibility only, not any hypothesis. |

## 10. Model targets

Choose one primary target; labels and feature exclusions differ.

| Target | Label source | Role |
|---|---|---|
| T1 attack presence (benign vs any attack) | Run matrix | Sanity baseline |
| **T2 periodic attack** (periodic vs constant / aperiodic / benign) | Run matrix | **Recommended primary**; matches the timing claim |
| T3 TCP degradation | Goodput threshold from the event/summary data | Secondary |
| T4 RTO engagement (steady state) | Event log | Secondary |
| T5 sustained lock-up | Event log | Only if at least 20 positive runs across at least 3 cells; otherwise report "not observed" |

Labels come from the run matrix or event log, never from model features. Pre-treatment rows are labeled explicitly (benign / pre-attack), not null; onset rows are flagged.

Feature exclusions: everything in the v5 exclusion list (labels, identifiers, schedule fields, requested/achieved rate, UDP counters, UDP drops, timestamps, indices, seeds), plus per target: T3 excludes throughput and acked bytes; T4 excludes cwnd, RTO, congestion state, loss-state entries and retransmissions; T3/T4 exclude any field in the label definition. Declare a feature-availability tier (sender-side TCP, receiver-side, router-side) before training.

Splits are by complete run, 60/20/20, stratified by stage, variant and condition. Held-out generalization sets (excluded from train and validation): unseen reps, unseen period ratios (**PROPOSED**: 0.75x and 1.5x), unseen minRTO (**PROPOSED**: 1000 ms), unseen Stage 2 (T, B) cells.

Caution: v5 benign and constant cells were nearly deterministic, so separating them is easy. Detector scores must be reported against trivial baselines. Aperiodic twins are the hard negative. A noisy-benign control (for example Poisson cross traffic) is not in this matrix; see decision 8.

## 11. Acceptance criteria before analysis

- Every planned run accepted; zero schema or accounting failures (residual exactly 0)
- All seeds and RNG streams unique; no duplicate rows; exact timing grid
- Event log and 50 ms CSV reconcile
- Manifest with hashes of source, config, run matrix and analysis plan, plus project git commit (v5 had none)
- Control cells and aperiodic twins implemented as specified
- Train/test separation by run verified
- **Not** an acceptance criterion: "no degenerate runs". Reject only runs that fail the structural checks above.

## 12. Claims V6 can support if pre-registered criteria are met

- Periodic traffic degrades TCP more than equal-mean constant traffic (already shown in v5; V6 tests it across peaks and timings)
- The effect survives burst-length and peak matching, and exceeds aperiodic bursts with the same B, peak and mean
- RTO engagement depends on the period / minRTO relationship
- Reproducibility across TCP variants and repetitions

Not supported by V6 regardless of outcome: real networks, multiple flows or topologies, universal Shrew behavior, deployment-ready detector performance.

## 13. Budget

Confirmatory 1,660 runs plus about 90 gate runs, about 1,750 total. From the v5 timestamps (manifest 03:04 IST, state complete 03:46 IST, 32 new runs), v5 ran at most about 1.3 min per run, giving up to roughly 38 hours serial. This is an upper-bound estimate that assumes collection began at manifest creation; higher peak rates and event logging may slow runs. Parallelization is possible.

## 14. Decisions needed from you

1. rho on a payload basis (as drafted) or on-wire basis?
2. Mean load fixed at 22.4 Mbps (v5 value), or another value up to the 30% cap?
3. Keep the aperiodic twins (+180 runs)?
4. Approve PROPOSED thresholds: 5 s burn-in, lock-up definition, rate ratio 2, flat-profile ratio 2, onset jitter U(0, 10 s).
5. Reps: 10 provisional (set by the G4 power rule), or 20?
6. 50 ms grid kept. Bursts under 50 ms occur (Stage 1 down to 18.7 ms, Stage 3 down to 7.5 ms), so their timing comes from the event log only. Acceptable?
7. Primary model target: T2 recommended.
8. Add a noisy-benign (Poisson) control?
9. Sweep period grid: 7 ratios as drafted, or fewer?
