from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Pt

from build_paper_v005_ieee import OUT as BASE, build as build_base, compact_table, h, p


OUT = Path(__file__).with_name("Research Paper v003 Revised IEEE.docx")


def page_break(doc):
    run = doc.add_paragraph().add_run()
    run.add_break(WD_BREAK.PAGE)


def section_text(doc, title, paragraphs):
    h(doc, title)
    for text in paragraphs:
        p(doc, text)


def build():
    # Build the corrected main paper first. This retains the v003 research topic,
    # motivation, related-work purpose, and section flow while replacing unsupported claims.
    build_base()
    doc = Document(BASE)

    page_break(doc)
    section_text(doc, "APPENDIX A EXPERIMENT EXECUTION AND DATA ACCEPTANCE", [
        "This appendix records the acquisition rules that distinguish the V6 Stage 1 dataset from the earlier exploratory Docker and V5 material. The analytical dataset consists only of canonical CSV files in the completed Stage 1 batch. Pilot, calibration, legacy Docker, retry, quarantined, and synthetic files are retained for diagnostic history but cannot be mixed into a scientific training or test result. This separation prevents an apparently larger dataset from silently combining incompatible topologies, schemas, collection mechanisms, or labels.",
        "The Stage 1 design contains 66 cells and ten repetitions per cell, giving 660 planned runs. The batch state records 660 accepted runs and zero rejected runs, and the canonical directory contains 660 CSV files. The accepted-run state is an acquisition statement. It means that the collector and batch validator accepted each planned run; it does not establish an attack effect, an RTO mechanism, or a learning result. Those questions require their own analyses.",
        "Each run has a 30 s warm-up, a 20 s pre-treatment baseline, and a 120 s treatment interval. The 50 ms sampling grid yields 2,400 treatment observations for a non-benign treatment. The baseline is preserved because it provides a within-run reference and makes it possible to inspect onset behavior separately from the steady-state portion of a treatment. Shorter windows may be useful for detecting stalls, but the paper does not interpret a 50 ms receiver interval as an instantaneous link-rate estimate.",
        "The experimental unit is the run, not an individual 50 ms row. Rows from one run share TCP state, traffic timing, and initialization conditions. Treating thousands of adjacent rows as independent replicates would create artificially narrow uncertainty intervals. The ten repetitions per cell are the source of repeated experimental evidence. The analysis therefore aggregates or resamples at the run and condition level as appropriate.",
        "Traffic conditions include a benign control, an equal-mean constant UDP control, periodic burst conditions, a v5-equivalent anchor, and matched aperiodic burst twins. The constant control is required because it separates the average offered load from burst timing. The aperiodic twin is required because it tests whether regular timing adds a difference beyond irregular traffic with comparable burst length, peak rate, and mean rate. Neither control can establish a period effect independent of burst duration when fixed mean load mathematically couples duration to period.",
        "The aggregate peak-rate parameter rho is defined on payload rate relative to the 100 Mbps bottleneck. With two attackers, each attacker transmits one half of the aggregate offered payload rate. The mean 22.4 Mbps control is also aggregate. Reporting the basis explicitly avoids a common error in which the reader interprets rho or mean traffic as a per-attacker quantity and doubles the intended load.",
        "The collection protocol uses distinct random streams for TCP start, attack phase, attack onset, and aperiodic gaps. Their assignments are preserved with the run record. Randomization is not evidence by itself; it protects against time-order confounding and allows repetitions to explore different initial alignments. Any analysis that depends on phase, onset, or aperiodic schedule must use these records only for experimental interpretation, never as a forecasting feature.",
        "The event log is the authority for mechanisms that occur between 50 ms samples. It records direct RTO-expiry events, congestion transitions, and burst timing. A loss-state transition or a rise in the measured RTO field is not equivalent to direct RTO expiry. The manuscript therefore reports such fields as contextual signals and reserves timeout counts, episodes, and rates for event-log analysis.",
        "A run is rejected for structural or accounting failure, not because its observed goodput is inconvenient. Structural failures include inconsistent timing, missing required evidence, schema violations, duplicate records, invalid accounting residuals, or incompatible metadata. A very low-goodput run is scientifically relevant and must be retained unless it fails an independently stated structural criterion. This rule prevents outcome-dependent data cleaning.",
        "Before any final publication, a machine-readable manifest should list the SHA-256 checksum of each canonical CSV, event log, summary JSON, simulator source, runner, configuration, analysis program, and trained checkpoint. The manifest should also record the V6 matrices, environment versions, accepted and rejected IDs, and the git revision. A reviewer must be able to trace each row of every final result table to a specific immutable input set."
    ])
    compact_table(doc, ["Collection item", "Required interpretation"], [
        ["Canonical CSV", "Eligible source for feature and target construction after validation."],
        ["Event log", "Authority for direct timeout and burst-timing evidence."],
        ["Run summary", "Per-run reconciliation and structural diagnostics."],
        ["Matrices and manifests", "Design provenance, split grouping, and reproducibility."],
        ["Legacy or synthetic data", "Diagnostic or pipeline-development material only; excluded from scientific metrics."]
    ])

    page_break(doc)
    section_text(doc, "APPENDIX B FEATURE GOVERNANCE AND FORECASTING CAUSALITY", [
        "A forecasting paper must distinguish an observed predictor from an experiment label. The primary feature tier is deliberately small: congestion-window bytes, smoothed RTT, RTT variation, retransmissions observed during the current sample interval, and past receiver goodput. These features are available at the endpoint by the input cutoff or are derived from endpoint observations that end at that cutoff. The target is future receiver goodput, not a label derived from future traffic metadata.",
        "The following fields are categorically excluded from all forecasting inputs: run identifier, condition identifier, seed, timestamp, sample index, segment index, analysis label, requested or achieved attack rate, attack period, duty cycle, attack phase, attacker count, attack-treatment flag, burst-active flag, burst-observed flag, UDP packet counters, queue occupancy, drop counters, TCP congestion-state labels, and direct RTO-event fields. Some of these fields may be useful for causal analysis of the experiment, but their use as predictors would allow the model to infer the experimental condition instead of forecasting TCP behavior.",
        "The exclusion of queue and UDP variables is intentional. They are router- or attacker-side observables in this topology, not guaranteed endpoint signals. Including them would change the deployment question from endpoint forecasting to instrumented-topology forecasting. A future paper may define a separate router-assisted feature tier, but it must report it as a distinct setting rather than pooling it with an endpoint-only model.",
        "A 64-sample history ends at prediction cutoff t. The target lies ten samples later, at t plus 0.5 s. The history consists only of samples at or before t. The causal TCN construction ensures that each temporal convolution uses only earlier positions within that observed history. The BiLSTM is bidirectional only within the frozen 64-sample history; it does not access the target interval. This distinction is necessary because ordinary bidirectional sequence labeling can leak future information, whereas bidirectional encoding of an already completed observation window does not.",
        "Missing observations must be handled without fabricating a smooth continuation. If a collector records a gap, the gap begins a new segment. Sequence construction is performed independently within each `(run_id, segment_id)` group. Interpolation across an outage could let a model exploit a target-adjacent value that would not be available in a real forecast. The final data-preparation log must state the number of excluded windows and their reasons.",
        "All normalization is fit on training observations only. A mean, standard deviation, clipping threshold, imputation value, or feature-selection decision computed from test conditions would leak information about their distribution. The saved scaler state must be associated with the exact split manifest. The same rule applies to hyperparameter search, early stopping, feature ablations, and visual error inspection.",
        "The output target is receiver-application goodput. It is not sender offered load, requested attack rate, acknowledged bytes before the cutoff, or a throughput value averaged using future samples. The final documentation must describe its numerator, denominator, measurement window, and receiver process. Goodput is selected because it represents data delivered to the legitimate receiver rather than packet emission by the sender or attacker.",
        "The model uses temporal attention to summarize encoded history. Attention weights may be inspected descriptively but do not prove causal feature importance. A claim that a feature improves prediction requires a predeclared ablation run with identical splits, tuning budget, and training seeds. A claim that a feature causes an attack effect requires an experimental design, not attention visualization."
    ])
    compact_table(doc, ["Variable class", "Forecasting use", "Reason"], [
        ["TCP endpoint history", "Allowed", "Observable at or before the prediction cutoff."],
        ["Past receiver goodput", "Allowed", "Autoregressive history, not the future target."],
        ["Attack and condition metadata", "Forbidden", "Would reveal the experiment rather than TCP dynamics."],
        ["UDP and queue counters", "Forbidden in primary tier", "Not endpoint-observable and topology-specific."],
        ["Future event-log entries", "Forbidden", "Occur after the forecast cutoff."],
        ["Event logs before cutoff", "Mechanism analysis only", "Not included unless a separately declared feature tier permits them."]
    ])

    page_break(doc)
    section_text(doc, "APPENDIX C STATISTICAL ANALYSIS AND RESULT TEMPLATES", [
        "The main forecast comparison uses an untouched test set after model selection. The primary split should hold out complete experimental conditions, not just repetitions, so that test performance answers a useful question: whether the forecasting model transfers to a condition it did not use for fitting or tuning. Because the number of cells per traffic class is finite, the exact allocation and random seed must be recorded in a split manifest before training.",
        "A secondary split may hold out runs within conditions. It estimates repeat-level interpolation and can be useful for diagnosing whether a model memorizes a condition. It is not a substitute for the condition-held-out result. The manuscript should label both results clearly, report the number of conditions and runs in every partition, and state if a traffic class cannot be represented in a partition because of the predeclared grouping constraint.",
        "For each run r, let y be the future goodput target and y-hat the corresponding prediction. Mean absolute error is the average of absolute differences within the run. Root mean squared error is the square root of the average squared difference within the run. These run-level scores are then summarized across the appropriate condition groups. R-squared may be reported as a descriptive secondary value, but it can be misleading when a condition has limited target variance. MAPE is not primary because the denominator becomes unstable near stalls.",
        "Uncertainty intervals should be obtained through a condition-cluster bootstrap. Each resample draws conditions with replacement and includes all held-out runs within a selected condition. This preserves dependence among windows from a run and among repetitions of a condition. A window-level bootstrap would treat adjacent 50 ms samples as independent and would overstate precision.",
        "The persistence baseline predicts the last observed goodput. A smoothed-history baseline predicts from a declared moving or exponentially weighted history. Neural comparators include standalone TCN, LSTM, BiLSTM, and CNN-BiLSTM variants when each is implemented and tuned under the same resource budget. The final paper must state the tuning range, selected hyperparameters, parameter count, training epochs, stopping rule, optimizer, batch size, hardware, and inference procedure for every model.",
        "Each architecture is trained with at least three random seeds. The paper reports the distribution across seeds and not only the seed with the most favorable validation result. When comparing models, use the same split manifests, feature set, scaling procedure, loss function, and target construction. Otherwise an observed difference cannot be attributed to the architecture.",
        "The final result section has four required tables: an exact split inventory; per-run and aggregate errors for every baseline; errors stratified by TCP variant and traffic class; and an ablation table. It also has three required figures: a held-out time-series plot with input cutoff and target horizon marked; an error distribution by condition; and a calibration or residual plot. These outputs must be regenerated from saved predictions rather than manually transcribed.",
        "Mechanism analyses are distinct from forecasting analyses. For direct RTO events, report onset and steady-state intervals separately, define the five-second burn-in relative to actual onset, and count event-log expiries per burst or per unit treatment time. Compare periodic runs with equal-mean constant controls and matched aperiodic twins. State effect sizes and confidence intervals even if the result is null.",
        "The planned Stage 2 grid is required to model the separate contributions of period, burst duration, and peak rate. The planned Stage 3 grid is required to test whether a peak in the response profile follows the ratio of period to minimum RTO rather than a fixed absolute period. Until those analyses exist, Stage 1 results must not be presented as proof of a general RTO synchronization law.",
        "The following result slots remain intentionally unfilled in this revision: final MAE, RMSE, R-squared, baseline ranking, architecture ablations, feature ablations, direct RTO rates, treatment effects, and inference latency. A blank result is more rigorous than an unverifiable number. The manuscript becomes submission-ready only after these slots are filled by a reproducible training and analysis run."
    ])
    compact_table(doc, ["Final result table", "Minimum contents"], [
        ["Split inventory", "Cell IDs, run IDs, traffic class, TCP variant, partition, and split seed."],
        ["Forecast accuracy", "Per-run MAE and RMSE, aggregate estimates, condition-cluster CIs, and three training seeds."],
        ["Baselines", "Same target, features, split, and evaluation procedure for every model."],
        ["Ablation", "One component removed at a time with unchanged split and tuning budget."],
        ["Mechanism evidence", "Event-log definition, onset/steady-state intervals, rates, effect sizes, and CIs."]
    ])

    page_break(doc)
    section_text(doc, "APPENDIX D LIMITATIONS AND CLAIM LEDGER", [
        "A strong paper does not expand its claim beyond its design. The present topology has one legitimate TCP flow and two synchronized UDP attackers. This simplification permits controlled comparison but omits fair sharing among multiple TCP flows, heterogeneous RTTs, reverse-path effects, adaptive attackers, middleboxes, wireless loss, active queue management, and production measurement noise. These are limitations, not defects to be hidden.",
        "The phrase LDDoS-aware is used here to describe the traffic setting and forecasting objective. It does not mean that the model has identified an adversary, attributed causality, or blocked malicious traffic. A model may forecast a goodput decline accurately even when the cause is benign cross traffic. Detection requires a separate label definition and false-positive analysis. Prevention requires a controller that changes network behavior and a closed-loop comparison against a baseline controller.",
        "TCP NewReno and CUBIC are included because transport algorithms may react differently to loss and delay. The paper must report results by variant rather than pooling them into one score that can hide failure on one transport. Likewise, benign, constant, periodic, and aperiodic conditions must be reported separately. An overall average can be included only with the underlying strata and weights disclosed.",
        "The study records direct RTO events because a loss-state transition, retransmission, or elevated RTO value is not enough to establish an expiry. The existence of periodic traffic does not guarantee an RTO-mediated mechanism. If the event log shows no sustained steady-state expiries, that negative result narrows the scientific conclusion but does not invalidate the throughput-forecasting task.",
        "The V6 design is a controlled simulator study. The simulator can provide precise timing and instrumentation that are difficult to obtain in production networks, but it does not establish external validity by itself. A future external validation must use a separately collected trace set, preserve its own provenance, and avoid tuning on the held-out deployment environment.",
        "The paper’s references should be checked one by one against primary publications or DOI records before submission. Detection and throughput-prediction papers should not be compared through raw accuracy numbers when their datasets, labels, targets, traffic conditions, and splits differ. The literature review should identify the task difference, not claim numerical superiority across incomparable studies.",
        "The repository must preserve unfavorable outcomes. A rejected run is retained with its rejection reason; a valid low-goodput run is retained; a model that fails to outperform persistence is reported. This policy is important because network experiments contain natural variability, and selective removal of inconvenient outcomes would make both mechanism and forecasting conclusions unreliable."
    ])
    compact_table(doc, ["Claim", "Status now", "Evidence needed"], [
        ["Stage 1 collection completed", "Supported", "State record, accepted IDs, canonical file inventory, validation logs."],
        ["Forecasting model is accurate", "Pending", "Held-out condition evaluation, baselines, three seeds, and CIs."],
        ["Period effect independent of burst duration", "Pending", "Stage 2 factorial analysis."],
        ["Timing scales with minimum RTO", "Pending", "Stage 3 transfer analysis."],
        ["LDDoS detection", "Out of scope", "Separate classification design and calibration."],
        ["Attack prevention", "Out of scope", "Predeclared closed-loop controller experiment."],
        ["Real-world generalization", "Not established", "Independent deployment or external validation." ]
    ])

    page_break(doc)
    section_text(doc, "APPENDIX E STAGE 1 CONDITION CATALOGUE", [
        "Stage 1 is organized by TCP variant and traffic condition. For each variant, the experiment includes one benign control and one equal-mean constant-UDP control. These are followed by a v5-equivalent periodic anchor, a periodic grid that crosses three aggregate peak-rate levels with seven periods, and matched aperiodic twins for selected periods. The design is balanced at ten repetitions per cell. This catalogue explains the source of the 66 cells without presenting a parameter label as a model feature.",
        "The periodic grid uses aggregate rho values of 1.0, 1.25, and 1.5. For a 100 Mbps payload-basis bottleneck and 1,400-byte UDP payloads, the aggregate packet rates are approximately 8,928, 11,160, and 13,392 packets per second. Each of the two attackers emits half of the aggregate rate. The equal-mean control uses 2,000 packets per second in aggregate, or approximately 22.4 Mbps payload rate. These values are experimental specifications and remain excluded from the primary forecasting inputs.",
        "The period ratios are represented in Stage 1 through periods of 125, 250, 375, 500, 625, 750, and 1,000 ms while the minimum RTO is 500 ms. At fixed equal mean load, duty cycles are 0.2240, 0.1792, and 0.1493 for rho 1.0, 1.25, and 1.5 respectively. Burst durations consequently differ across both period and rho. The design should therefore report period, burst duration, peak rate, and mean rate together in every condition-level result.",
        "Aperiodic twins retain peak rate, mean rate, and nominal burst duration while drawing start-to-start gaps from a uniform interval around the corresponding periodic interval. They test whether regular timing changes the result relative to irregular bursting in the selected twin cells. Their interpretation remains limited because any random schedule produces a distribution of realized gaps; the event log is required to summarize realized burst counts and timings.",
        "The v5-equivalent anchor retains the earlier payload peak of 8,000 packets per second, a 500 ms period, and a 125 ms burst duration. It is a regression reference, not an additional confirmation of the earlier mechanism claim. It permits the new simulator path to be compared with historical exploratory behavior while ensuring that V5 data are not mixed into the V6 training or test set.",
        "The controls and twins create a stronger scientific comparison than a simple benign-versus-attack contrast. Benign traffic tests the uncongested reference. Constant traffic tests the effect of average competing load. Aperiodic traffic tests irregular burstiness. Periodic traffic tests the complete controlled schedule. The final analysis should compare each pair with the appropriate matched transport variant, mean rate, and replication structure.",
        "The condition catalogue is intentionally limited to the completed Stage 1 design. It does not describe Stage 2 or Stage 3 as completed data. Stage 2 is planned to vary period, burst duration, and peak rate more independently, while Stage 3 is planned to change the minimum RTO. Their matrices should be versioned separately and reported only after collection and audit."
    ])
    compact_table(doc, ["Condition family per TCP variant", "Cells", "Purpose"], [
        ["Benign", "1", "Uncongested reference and baseline behavior."],
        ["Constant UDP at 22.4 Mbps", "1", "Controls equal mean competing load."],
        ["V5-equivalent periodic anchor", "1", "Regression reference; not mixed with V5 rows."],
        ["Periodic rho by period grid", "21", "Examines controlled timing and peak combinations."],
        ["Aperiodic twins", "9", "Compares regular timing with irregular matched bursting."],
        ["Total", "33 per variant; 66 overall", "Ten repetitions per cell produce 660 runs."]
    ])

    page_break(doc)
    section_text(doc, "APPENDIX F DIRECT RTO AND GOODPUT ANALYSIS PROTOCOL", [
        "The transport-mechanism analysis begins with a clear event definition. One direct RTO event is one TCP retransmission-timer expiry recorded in the event log for the legitimate TCP flow. The log records the event time, the timer value where available, and associated transport state. A retransmission delta observed on the 50 ms grid is not by itself an RTO event because retransmission may follow other loss-recovery paths.",
        "The treatment is divided into onset and steady-state windows. Onset consists of the first five seconds following the actual attack onset used in the run. Steady state begins five seconds after onset and continues to treatment end. The actual onset must be read from the recorded schedule or event log, not assumed to occur at a fixed sample index. This distinction prevents a short start-up transient from being described as sustained behavior.",
        "For each run, report the number of RTO expiries during onset and steady state, the number of observed bursts in each interval, the expiry rate per burst, the time from burst onset to expiry, and the distribution of consecutive-expiry backoff counts. When a burst is truncated by treatment end, retain and flag it rather than silently removing it. If the experiment records a drain interval, include it only for packet accounting, not for treatment goodput.",
        "Goodput is summarized using the whole treatment or non-overlapping two-second windows. The 50 ms values are retained as time-series observations for forecasting but should not be treated as independent rate estimates. Windows shorter than 250 ms can show delivered bytes that appear to exceed nominal link capacity because of queueing and alignment. This is not evidence that the configured link capacity was violated; it is a reason to use longer windows for rate summaries.",
        "The primary contrast for an equal-mean periodic condition is the matching constant condition with the same TCP variant and minimum RTO. The excess-goodput-loss quantity is the constant-control goodput minus the periodic-condition goodput. Positive values indicate lower periodic goodput within that matched comparison. The aperiodic twin contrast is similarly reported at matched peak, nominal burst duration, and mean rate.",
        "A sustained lock-up designation, if used at all, must be fully predeclared and based on direct event-log criteria. It must not be inferred from an isolated congestion-state event, a brief sub-1 Mbps observation, or an average loss of goodput. If the required pattern is not observed, the paper should state that it was not observed in this topology. A negative mechanism result does not prevent a forecasting analysis, because the target remains receiver goodput.",
        "Confidence intervals for treatment contrasts are obtained over runs or conditions, not 50 ms rows. The analysis reports every valid run, including very low-goodput runs, and identifies structural exclusions separately. The script producing the aggregate table must link back to the event files and canonical CSVs used in each calculation."
    ])
    compact_table(doc, ["Quantity", "Definition", "Evidence source"], [
        ["Direct RTO expiry", "One logged retransmission-timer expiry for the TCP flow.", "Event log"],
        ["Onset interval", "First 5 s after actual recorded attack onset.", "Schedule and event record"],
        ["Steady state", "Treatment time after the onset interval.", "Canonical timing and event log"],
        ["Goodput", "Legitimate receiver application delivery rate.", "Canonical receiver-goodput field"],
        ["Excess goodput loss", "Matched constant-control mean minus periodic-condition mean.", "Condition-level analysis"],
        ["Congestion-state entry", "Contextual proxy only; not a direct timeout count.", "Canonical TCP state field"]
    ])

    page_break(doc)
    section_text(doc, "APPENDIX G SUBMISSION READINESS CHECKLIST", [
        "The revised manuscript is a detailed evidence-bounded draft, not a substitute for the final model evaluation. Before submission, the authors should regenerate all tables from a versioned result directory and replace the Results Status section with empirical tables rather than hand-entered narrative. The original v003 numerical results must not be reused unless their exact underlying artifacts can be independently reproduced under the corrected protocol.",
        "The final paper should include a data-availability statement that names the immutable archive location, a code-availability statement that names the release tag or commit, and an ethics or responsible-use statement appropriate for controlled denial-of-service simulation. The paper should state that the experiments use simulated traffic in an isolated topology and do not provide instructions for attacking production systems.",
        "Every reference retained from v003 must be cross-checked against its original publication page, DOI, author list, venue, year, and page numbers. Literature comparisons should remain qualitative unless datasets and evaluation protocols are genuinely comparable. The final bibliography must use the target IEEE venue style and should include only sources actually cited in the paper.",
        "Finally, the manuscript should be rendered with the target IEEE Word or LaTeX template before submission. The current document uses an IEEE-style title block, abstract, references, two-column body, Roman-numeral headings, and numbered appendices. A venue-specific template may require changes to author blocks, page limits, funding acknowledgments, copyright notice, and figure placement."
    ])
    compact_table(doc, ["Submission item", "Completion criterion"], [
        ["Data audit", "Canonical manifest, structural audit report, and event-log reconciliation archived."],
        ["Forecast evaluation", "Held-out condition results, baselines, three seeds, per-run errors, and CIs generated."],
        ["Mechanism analysis", "Direct RTO and goodput contrasts reported with definitions and uncertainty."],
        ["Reference audit", "Every retained reference verified against a primary bibliographic source."],
        ["Template check", "Rendered in the selected IEEE venue template and visually inspected."],
        ["Claim check", "Abstract, conclusion, tables, and captions match the preserved evidence exactly."]
    ])

    # Rewrite the footer so this copy is clearly distinct from the original and v005.
    for section in doc.sections:
        footer = section.footer.paragraphs[0]
        footer.clear()
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer.add_run("Research Paper v003 Revised IEEE Manuscript   ")
        from build_paper_v005_ieee import add_field
        add_field(footer, "PAGE")

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
