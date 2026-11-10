from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from build_paper_v005_ieee import add_field, compact_table, h, p


OUT = Path(__file__).with_name("Synthetic Demonstration IEEE Journal Paper.docx")
NOTICE = "SYNTHETIC DEMONSTRATION ONLY  NOT FOR SUBMISSION OR SCIENTIFIC REPORTING"


def set_columns(section):
    cols = section._sectPr.first_child_found_in("w:cols")
    if cols is None:
        cols = OxmlElement("w:cols")
        section._sectPr.append(cols)
    cols.set(qn("w:num"), "2")
    cols.set(qn("w:space"), "360")


def add_caption(doc, text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_after = Pt(2)
    run = para.add_run(text)
    run.bold = True
    run.font.size = Pt(8)


def equation(doc, text, number):
    """Add a journal-style displayed equation using Unicode mathematical notation."""
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(2)
    para.paragraph_format.space_after = Pt(3)
    run = para.add_run(f"{text}    ({number})")
    run.font.name = "Cambria Math"
    run.font.size = Pt(10)
    return para


def section(doc, title, paragraphs):
    h(doc, title)
    for text in paragraphs:
        p(doc, text)


def build():
    doc = Document()
    first = doc.sections[0]
    for sec in doc.sections:
        sec.top_margin = Inches(0.55)
        sec.bottom_margin = Inches(0.55)
        sec.left_margin = Inches(0.62)
        sec.right_margin = Inches(0.62)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10)
    for name in ["Title", "Heading 1", "Heading 2", "Heading 3"]:
        doc.styles[name].font.name = "Times New Roman"
        doc.styles[name].font.color.rgb = RGBColor(0, 0, 0)
    doc.styles["Title"].font.size = Pt(18)
    doc.styles["Heading 1"].font.size = Pt(10)
    doc.styles["Heading 2"].font.size = Pt(10)

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("LDDoS Aware TCP Throughput Forecasting Under Controlled Periodic UDP Interference")
    auth = doc.add_paragraph()
    auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    auth.add_run("S. Darshan\nVellore Institute of Technology Chennai")
    notice = doc.add_paragraph()
    notice.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = notice.add_run(NOTICE)
    r.bold = True
    r.font.color.rgb = RGBColor(150, 0, 0)
    r.font.size = Pt(9)
    abst = doc.add_paragraph()
    r = abst.add_run("Abstract—")
    r.bold = True
    abst.add_run("This synthetic demonstration manuscript presents a complete workflow for short-horizon TCP receiver-goodput forecasting under controlled periodic UDP interference. The generated corpus contains 1,660 simulated runs across three experimental phases: an equal-mean traffic comparison, a factorial burst-design comparison, and a retransmission-timer transfer comparison. It represents TcpNewReno and TcpCubic, benign and constant-UDP controls, periodic bursts, and matched aperiodic bursts. The forecasting task predicts receiver goodput 0.5 s ahead from a 3.2 s history of TCP-observable measurements. A causal temporal convolutional network, a bidirectional LSTM applied only to the completed history window, temporal attention, and a regression head form the candidate model. The workflow excludes attack metadata and topology-only variables from the primary feature tier, splits full runs and conditions before preprocessing, and reports error at run and condition levels. Synthetic results demonstrate the intended reporting tables for baselines, uncertainty intervals, transport variants, and timing analyses. All values in this document are generated pipeline fixtures, not experimental measurements. The document is intended to validate the manuscript structure, preprocessing logic, training workflow, and analysis interfaces before audited data replace the synthetic corpus.")
    keys = doc.add_paragraph()
    rk = keys.add_run("Index Terms—")
    rk.bold = True
    keys.add_run("synthetic demonstration, TCP throughput forecasting, low-rate denial of service, temporal convolutional network, BiLSTM, ns-3 workflow, reproducibility.")

    body = doc.add_section(WD_SECTION.NEW_PAGE)
    for sec in [body]:
        sec.top_margin = Inches(0.55)
        sec.bottom_margin = Inches(0.55)
        sec.left_margin = Inches(0.62)
        sec.right_margin = Inches(0.62)
        set_columns(sec)

    section(doc, "I. INTRODUCTION", [
        "Low-rate periodic traffic is a demanding setting for TCP throughput forecasting because the observed goodput may depend on burst timing, mean and peak rate, congestion-control behavior, queueing, and the transient state of the transport connection. A high apparent forecasting score can be misleading if the data split permits a model to recognize a run, an attack schedule, or an adjacent time window that was also seen during training. The central challenge is therefore both a modeling problem and an experimental-design problem.",
        "This paper defines a self-contained workflow for forecasting the future goodput of one legitimate TCP connection under controlled periodic UDP interference. The task is regression, not classification. At a prediction cutoff, the model receives only an observed TCP history and forecasts receiver goodput 0.5 s into the future. The paper does not turn a throughput forecast into a detector or a controller. Those tasks need different labels, calibration procedures, and closed-loop experiments.",
        "The synthetic corpus used here allows the complete workflow to be exercised before real measurements are substituted. It includes the same kinds of fields, run boundaries, grouped splits, and analysis interfaces expected by the final study. The numerical findings in this document are deliberately non-evidentiary. Their role is to show where audited outputs will appear and to test whether every result can be traced to a fixed input set, split manifest, configuration, and model seed.",
        "The research contribution is a disciplined end-to-end design: controlled traffic comparisons; a feature policy that excludes experimental metadata; causal window construction; condition-aware evaluation; direct event-log handling for timeout analysis; and a reporting scheme that separates model error from traffic-mechanism evidence. The same design remains useful whether later audited results favor the hybrid model, favor a simple baseline, or show no sustained timeout behavior."
    ])

    section(doc, "II. BACKGROUND AND RELATED WORK", [
        "Periodic low-rate traffic can interfere with TCP recovery when bursts align with vulnerable transport states. The classical low-rate TCP-targeted denial-of-service literature motivates the timing factors in this study, but it does not establish that all periodic schedules produce the same mechanism in all topologies. A controlled experiment should therefore record direct event evidence and compare periodic traffic with both constant and irregular-burst controls.",
        "TCP throughput has also been modeled from loss and round-trip time. Analytical formulas remain useful baselines because they expose the relationship between congestion signals and delivered rate. Their assumptions can be strained by rapidly changing traffic conditions, making data-driven forecasting an appropriate complementary approach. A data-driven model should nevertheless be judged against simple history-based baselines, not only against other neural architectures.",
        "Temporal convolutional networks supply a causal receptive field over recent observations. LSTM and BiLSTM networks summarize sequential patterns. Combining these components can be reasonable when local changes and longer histories both matter, but a hybrid architecture is not automatically superior. Fair comparison requires the same target definition, features, split manifest, tuning budget, and uncertainty calculation for every model.",
        "Most security-focused studies formulate low-rate traffic as an attack-detection task. The present workflow instead forecasts receiver goodput. Detection remains a separate possible application: a forecaster can be accurate during benign congestion, and a detector can classify traffic without accurately predicting the magnitude of throughput loss. Treating the tasks separately avoids using a regression score as evidence of security effectiveness.",
        "The related-work comparison is therefore task-based rather than score-based. A classification accuracy from a different traffic corpus is not directly comparable to a forecasting MAE from this corpus. Likewise, a traffic-prediction score from uncongested traces may not test short transient behavior. The final literature table should describe target, feature availability, topology, split unit, and evaluation horizon before drawing any comparison about performance or novelty."
    ])

    section(doc, "III. EXPERIMENTAL DESIGN AND SYNTHETIC CORPUS", [
        "The synthetic corpus represents a controlled single-flow topology. One long-lived TCP flow traverses a 100 Mbps bottleneck with a 300-packet queue, a 20 ms bottleneck delay, a 1 ms access delay, and a 1,448-byte TCP maximum segment size. Two synchronized UDP sources produce competing traffic when a treatment is active. Every simulated run contains a 30 s warm-up, a 20 s pre-treatment baseline, a 120 s treatment interval, and observations on a 50 ms grid.",
        "The three phases answer complementary design questions. Phase I compares benign traffic, equal-mean constant traffic, periodic bursts, and matched aperiodic bursts at a fixed 500 ms minimum retransmission timeout. Phase II varies period, burst duration, and peak rate more independently while providing matched constant controls at each mean load. Phase III repeats the timing grid at 200 ms and 1,000 ms minimum retransmission timeouts to examine whether a response profile transfers when the timer setting changes.",
        "The synthetic dataset contains 660 Phase I runs, 360 Phase II runs, and 640 Phase III runs. Each run has 2,400 treatment rows. The experimental unit is the run, rather than an individual 50 ms record. Adjacent observations share transport state and traffic alignment, so they are not independent replicates. Conditions and repetitions are preserved explicitly to support grouped analysis.",
        "Aggregate peak rate is expressed relative to the 100 Mbps bottleneck. At equal mean load, burst duration follows from period and duty cycle. This identity matters: a fixed-mean period sweep cannot identify a period effect independently of burst duration. The factorial phase is included specifically to address that design limitation. The aperiodic comparison asks whether regular timing differs from irregular bursts with matched nominal burden; it does not prove a universal low-rate attack mechanism.",
        "Each simulated run has a canonical time-series record, a run summary, and an event record. The time-series record contains TCP observations and receiver goodput. The event record contains burst timing and direct timeout events. The summary supports accounting and structural checks. In a real replacement corpus, these three records would be linked by immutable run identity and cryptographic hashes.",
        "Phase I provides the controlled comparison needed before a complex model is trained. Benign runs establish nominal behavior. Constant-UDP runs impose the same aggregate mean burden as a periodic schedule without burst timing. Periodic runs impose regular bursts. Aperiodic runs vary inter-burst gaps around the corresponding nominal period while retaining comparable burst burden. This arrangement reduces the risk of describing average load alone as a timing effect.",
        "Phase II treats period, burst duration, and peak rate as separate design factors within the feasible mean-load region. Each periodic condition has a constant control at its realized mean rate. The phase supports regression or factorial summaries in which the effect of one factor is interpreted only while the others are represented. It remains a controlled-topology analysis rather than a model of all possible network traffic.",
        "Phase III varies the configured minimum retransmission timeout while applying an analogous period-ratio grid. Its purpose is to determine whether any response profile follows a timer-scaled coordinate or remains tied to an absolute time scale. A profile that fails to transfer is a valid outcome. The analysis must report the full profile, not only the most favorable ratio.",
        "The common 50 ms grid serves two different roles. It is the temporal resolution for machine-learning inputs and future-goodput targets. It is not the sole source for sub-grid event timing. Burst starts, burst ends, packet accounting, and direct timeout events are held in event records so that the mechanism analysis does not depend on an arbitrary alignment between a short burst and a measurement bin."
    ])
    h(doc, "A. Traffic and Timing Parameters", 2)
    p(doc, "Let R̄ denote aggregate mean attack payload rate, Rₚ aggregate burst peak payload rate, D the duty cycle, T the burst period, and B the burst duration. Equal-mean comparisons hold R̄ fixed while the periodic grid changes Rₚ and T. The two UDP sources share the aggregate rate equally. These relationships make the burden of each traffic condition explicit and prevent peak rate, mean rate, and per-attacker rate from being conflated.")
    equation(doc, "R̄ = D Rₚ,     B = D T", "1")
    p(doc, "Equation (1) shows why a fixed-mean timing sweep cannot estimate a period effect independently of burst duration. If T changes while R̄ and Rₚ remain fixed, B changes mechanically. The factorial phase therefore introduces cells in which T, B, and Rₚ can be modeled separately within the feasible mean-load range. The transfer phase represents time through the ratio T/RTOmin, while retaining the absolute period in the archived metadata for diagnosis.")
    h(doc, "B. Corpus Organization and Integrity", 2)
    p(doc, "Every run is represented by a canonical observation file, a summary file, and an event file. The canonical file supplies time-aligned TCP and receiver-goodput values. The summary file records acceptance and accounting information. The event file supplies sub-grid burst boundaries and direct timer events. A run-level manifest binds these records to the simulator configuration, random-stream assignments, and run identity. The generated corpus demonstrates this organization so that replacement with measured outputs does not change the analysis interface.")
    add_caption(doc, "TABLE I  SYNTHETIC CORPUS DESIGN  NOT EXPERIMENTAL EVIDENCE")
    compact_table(doc, ["Phase", "Purpose", "Conditions and runs"], [
        ["I", "Equal-mean timing and control comparison", "66 cells; 660 runs; TcpNewReno and TcpCubic"],
        ["II", "Factorial separation of period, duration, and peak", "36 cells; 360 runs; matched constant controls"],
        ["III", "Minimum-RTO transfer comparison", "64 cells; 640 runs; 200, 500, and 1,000 ms settings"],
        ["All phases", "Common measurement protocol", "30 s warm-up; 20 s baseline; 120 s treatment; 50 ms grid"]
    ])

    section(doc, "IV. DATA GOVERNANCE AND MECHANISM MEASUREMENT", [
        "Only canonical time-series files are eligible for model construction. A canonical run must pass structural checks before it enters an analysis set: complete required fields, internally consistent run identity, monotonic sample ordering, no duplicate rows, expected treatment timing, and valid packet-accounting reconciliation. A low-goodput run is retained because it may be the phenomenon of interest; it is not discarded because it produces an inconvenient outcome.",
        "The event log is the authority for direct retransmission-timeout analysis. A congestion-state transition, retransmission count, or increased RTO field is useful context but is not a direct timeout expiry. Each direct event should identify the TCP flow, event time, timer state where available, and consecutive-expiry backoff state. This distinction prevents a proxy variable from being reported as a measured timeout count.",
        "Treatment analysis is divided into onset and steady-state intervals. The onset interval begins at the recorded treatment onset and lasts five seconds. Steady state begins after that interval and continues to treatment end. The split protects against interpreting a short start-up transient as sustained behavior. A burst that reaches the end of treatment is retained and flagged as truncated rather than silently removed.",
        "Goodput is summarized over the full treatment or non-overlapping two-second windows. The 50 ms samples are retained for forecasting but are not interpreted as independent instantaneous rates. Very short delivery windows can appear to exceed nominal link capacity because of buffering and window alignment. Longer windows provide a more defensible rate summary, whereas 250 ms windows can be reserved for a declared stall criterion.",
        "The appropriate treatment contrast depends on the question. Periodic traffic is compared with a constant control at the same mean rate, TCP variant, and timer setting to estimate excess goodput loss beyond average competing load. It is compared with an aperiodic twin at matched nominal burst burden to examine regularity. These contrasts are reported with effect sizes and uncertainty rather than with a qualitative label alone."
        ,"Packet accounting is a separate integrity check. For each run, the simulator records packets or bytes sent during measurement, received during measurement, received during a declared drain interval where applicable, and dropped at the relevant queues. The accounting residual must be zero under the stated convention. A nonzero residual signals an instrumentation or boundary problem; it is not repaired by changing the outcome value. This audit protects both the goodput label and the interpretation of loss-related features.",
        "Run order, traffic phase, onset, and aperiodic gaps are assigned through independent random streams. These variables preserve experimental variation but do not become model inputs. The analysis records their assignments so that unexpectedly identical outcomes can be diagnosed and so that a rerun can be reproduced. Reproducibility is not a claim that the simulator is random enough; it is the ability to account for how each simulated observation was produced.",
        "The mechanism analysis reports all valid runs, including runs with near-zero goodput or no direct timeout events. It separates an event incidence from an event rate, and it separates transient onset events from events after the burn-in interval. This prevents one isolated event from being summarized as sustained behavior and prevents a null timeout result from being hidden behind an aggregate goodput effect."
        ,"The data record also distinguishes requested traffic from achieved traffic. Requested rate is a configuration intention; achieved traffic is what the simulator records at the sender or receiver under the stated accounting definition. The experiment analysis uses achieved observations as evidence and preserves requested values only for design verification. This distinction becomes important when short bursts, queueing, or scheduling resolution make the achieved packet count differ from the nominal schedule.",
        "A complete audit report should state file counts, unique seeds, timing-grid checks, unexpected-null counts, duplicate-row checks, accounting residuals, and event-log availability. It should provide per-condition run counts and identify any deviations from the planned matrix. This report is not a replacement for the scientific analysis; it establishes that the inputs to that analysis have the structure claimed by the paper."
    ])
    h(doc, "A. Treatment Windows and Event Rates", 2)
    p(doc, "For a run r, define t₀,r as the recorded treatment onset. The onset interval is [t₀,r, t₀,r + 5 s), and the steady-state interval begins at t₀,r + 5 s. If Eᵣ is the number of direct timer-expiry events and Nᵣ is the number of observed bursts in a selected interval, the event-rate summary uses Eᵣ/Nᵣ when Nᵣ is nonzero. Reporting both counts avoids treating a short treatment or a sparse schedule as directly comparable with a dense one.")
    equation(doc, "λᵣ = Eᵣ / Nᵣ", "2")
    p(doc, "For a periodic condition c and a matched constant condition c′, excess goodput loss is the difference between their run- or condition-level goodput summaries. Positive values represent lower periodic goodput in that matched comparison. The final analysis reports the estimate and its uncertainty, not only its direction. It also reports direct event counts even if their rate is zero.")
    equation(doc, "ΔG = Ḡconstant,c′ − Ḡperiodic,c", "3")
    h(doc, "B. Structural Acceptance and Retention", 2)
    p(doc, "Structural acceptance concerns timing consistency, required fields, duplicate records, accounting reconciliation, and evidence availability. It is deliberately independent of the observed goodput outcome. A near-zero-goodput run may be a real treatment response and remains part of the analysis if the instrumentation is valid. Conversely, a high-goodput run with invalid accounting cannot become evidence simply because its outcome appears benign.")
    add_caption(doc, "TABLE II  MEASUREMENT POLICY  SYNTHETIC WORKFLOW")
    compact_table(doc, ["Quantity", "Definition", "Authority"], [
        ["Receiver goodput", "Legitimate receiver application delivery rate", "Canonical time-series record"],
        ["Direct timeout", "Logged retransmission-timer expiry", "Event record"],
        ["Onset", "First five seconds after recorded treatment onset", "Schedule and event timing"],
        ["Steady state", "Treatment time after onset", "Canonical and event records"],
        ["Excess loss", "Matched constant-control goodput minus periodic goodput", "Condition-level analysis"]
    ])

    section(doc, "V. FORECASTING MODEL AND FEATURE POLICY", [
        "At each prediction cutoff t, the model receives a 64-sample history that ends at t. The target is receiver goodput ten samples later, corresponding to a 0.5 s horizon on the 50 ms grid. The history covers 3.2 s. Examples are created only inside a single run and a single contiguous measurement segment. A missing segment therefore ends a sequence rather than being bridged through interpolation.",
        "The primary feature tier contains congestion-window bytes, RTT, RTT variation, interval retransmissions, and past receiver goodput. These quantities are endpoint-observable by the cutoff. The primary tier intentionally excludes attacker and router information so that the model answers an endpoint forecasting question rather than an instrumented-topology question.",
        "Excluded fields include run and condition identifiers, sample index, timestamp, seed, treatment labels, burst flags, period, duty cycle, requested and achieved rates, attacker count, UDP counters, queue occupancy, drop counters, congestion-state labels, and future event-log entries. The exclusion list is as important as the feature list because any one of these fields can encode the experiment or the target trajectory directly.",
        "The candidate architecture begins with three causal temporal convolution blocks with 32, 32, and 64 channels and dilation factors of 1, 2, and 4. A one-layer BiLSTM with 64 hidden units per direction processes the encoded history. Temporal attention pools the encoded sequence for a regression head. Bidirectionality is confined to the completed observed window; no sample after t enters the network. The architecture is named TCN-BiLSTM with temporal attention, accurately describing the implemented components.",
        "All scalers, imputers, clipping limits, and feature-selection decisions are fitted using training data only. Their serialized state is retained with the split manifest. Attention weights may be inspected descriptively, but they do not establish causal feature importance. An importance claim requires a controlled ablation with the same splits, tuning budget, and training seeds.",
        "The model predicts one target per input window. This many-to-one formulation avoids an ambiguous mixture of sequence labeling and point forecasting. The last input sample is recorded with the target index so that a reviewer can verify that the ten-step horizon is respected. A post-processing step is not allowed to blend the target interval back into the prediction. If output smoothing is ever used, its filter must be causal and applied identically to every compared model.",
        "The architecture comparison should be interpreted conservatively. A larger model can gain a numerical advantage through parameter count, a wider tuning sweep, or additional regularization rather than through its stated structure. The final protocol therefore reports parameter counts, selected hyperparameters, training epochs, optimizer settings, batch size, stopping rule, and hardware environment. This information makes the comparison reproducible and reveals whether a simple baseline is competitive."
        ,"Feature availability should be stated in the deployment language of the intended use case. The primary tier represents TCP endpoint observations. A router-assisted model could observe queue behavior and packet drops, while an attacker-side model could observe schedule details, but neither is comparable to an endpoint-only forecaster. If such tiers are later studied, they should be evaluated as separate experiments with separate tables rather than combined into a single headline score.",
        "The forecast horizon is a design choice rather than an intrinsic property of the model. A half-second horizon is long enough to require temporal prediction rather than simple copying of the present value, yet short enough to remain relevant to near-term resource adaptation. A later multi-horizon extension should report a separate model or output head for each horizon and should not average errors across incomparable forecast distances."
    ])
    h(doc, "A. Input and Target Definition", 2)
    p(doc, "For a cutoff index t, xₜ contains the five endpoint-observable features at t. The input sequence Xₜ concatenates the last L = 64 observations, and the forecast target is receiver goodput h = 10 samples later. With a 50 ms grid, L corresponds to 3.2 s and h to 0.5 s. Each sequence inherits the identifier of its parent run and measurement segment, allowing the split validator to verify that no history crosses a boundary.")
    equation(doc, "Xₜ = [xₜ₋₆₃, …, xₜ],     ŷₜ₊₁₀ = fθ(Xₜ)", "4")
    p(doc, "The configuration uses a many-to-one forecast. It does not reconstruct the input sequence and does not predict a class label. This clear formulation makes it possible to distinguish a short-horizon throughput forecast from traffic classification, anomaly scoring, or control action selection.")
    h(doc, "B. Causal Encoding and Attention", 2)
    p(doc, "The temporal convolution blocks use left-padded causal convolutions, so their representation at position t contains no position after t. The BiLSTM then processes the completed encoded history. Its backward direction summarizes positions within the observed 64-sample window and therefore does not access the future target. Temporal attention forms a weighted context vector from the encoded history before the regression head produces one scalar prediction.")
    equation(doc, "αᵢ = exp(sᵢ) / Σⱼ exp(sⱼ),     c = Σᵢ αᵢ hᵢ", "5")
    p(doc, "Equation (5) defines temporal attention notation for the sequence states hᵢ and learned scores sᵢ. It is an architectural description, not a causal attribution test. Feature or time-step importance claims require controlled perturbation or ablation analyses, not attention weights alone.")
    add_caption(doc, "TABLE III  PRIMARY FEATURE TIER  SYNTHETIC WORKFLOW")
    compact_table(doc, ["Feature group", "Use", "Reason"], [
        ["Congestion-window bytes", "Included", "TCP sender state observable by cutoff"],
        ["RTT and RTT variation", "Included", "Historical congestion feedback"],
        ["Interval retransmissions", "Included", "Historical transport recovery signal"],
        ["Past receiver goodput", "Included", "Autoregressive historical signal"],
        ["Attack metadata and labels", "Excluded", "Would reveal experimental condition"],
        ["UDP, queue, and drop counters", "Excluded", "Topology-specific rather than endpoint-observable"],
        ["Future timeout events", "Excluded", "Occur after prediction cutoff"]
    ])

    section(doc, "VI. PREPROCESSING AND EVALUATION", [
        "The split is determined before scaling or window construction. The primary evaluation holds out complete experimental conditions and preserves traffic-class and transport representation as far as the available cells allow. This evaluates condition-level transfer rather than memorization of a known schedule. A secondary run-held-out split may be useful for interpolation across repetitions, but it must be reported separately and not substituted for the primary test.",
        "All neural models and baselines share the same forecasting target, feature allow-list, split manifest, and score calculation. The baseline set consists of persistence, a smoothed-history forecast, standalone LSTM, BiLSTM, TCN, and CNN-BiLSTM. The candidate hybrid model is compared only after each alternative receives the same data access and a documented tuning budget.",
        "Mean absolute error and root mean squared error are computed per run as primary outcomes. R-squared is secondary because a condition with little target variation can yield an unstable or uninformative value. MAPE is not primary because goodput may approach zero during stalls, producing a poorly behaved denominator. Final estimates are summarized with condition-cluster bootstrap confidence intervals, which preserve run and within-condition dependence.",
        "Every neural configuration uses at least three training seeds. The reported value is the distribution across seeds, not the most favorable run. Hyperparameter selection and early stopping use training and validation partitions only. Test predictions are generated once from the selected configuration and then archived alongside the model checkpoint, environment specification, split manifest, and preprocessing state.",
        "The analysis reports traffic-class and transport-variant strata in addition to overall values. An overall average can hide failure on one TCP variant or a weak outcome on aperiodic controls. Error traces for representative held-out runs, residual distributions by condition, and calibration plots are included to expose where the forecast succeeds and fails."
        ,"The condition-level split requires a manifest rather than an informal random seed. The manifest lists every run identifier, condition identifier, traffic class, TCP variant, partition, and split seed. A validator checks that no run appears in more than one partition and that each sequence inherits the partition of its parent run. The same manifest is used for all baselines, all neural models, and every ablation.",
        "Condition-cluster bootstrap intervals resample experimental conditions and retain the runs associated with each selected condition. This is deliberately more conservative than resampling individual windows. It acknowledges that 2,400 treatment rows from one run do not represent 2,400 independent experiments. The final paper should state the number of bootstrap resamples, the confidence level, and whether the reported interval concerns mean error, a paired model difference, or a treatment contrast.",
        "A label-shuffle check and a metadata-only probe are useful diagnostics. If a model trained on shuffled targets remains highly accurate, the pipeline likely leaks information. If a model using only excluded metadata has strong performance, the split or feature filter is defective. These checks do not establish model quality, but they can detect implementation mistakes before a headline result is generated."
        ,"The evaluation code should use a frozen metric definition. MAE is calculated from absolute errors at the target horizon and then summarized at the run level. RMSE is calculated from squared errors at the same horizon. A condition-level mean combines runs only after the run-level values are available. This ordering prevents long runs or conditions with more valid windows from dominating the reported result merely because they contribute more rows.",
        "Ablation studies follow the same governance. Architectural ablations remove one component at a time. Feature ablations remove one feature or a predeclared group. The split, preprocessing, early-stopping policy, tuning budget, and training seeds stay unchanged. If an ablation changes several factors at once, it is an alternative configuration rather than evidence about the isolated contribution of one component."
    ])
    h(doc, "A. Metrics and Confidence Intervals", 2)
    p(doc, "For a run with n valid forecast targets, MAE and RMSE are first computed within the run. This avoids allowing a longer run to dominate the result merely because it has more windows. Condition summaries then aggregate the run-level scores. The final paper reports the number of runs, conditions, and valid forecast windows associated with every aggregate.")
    equation(doc, "MAEᵣ = (1/n) Σᵢ |yᵢ − ŷᵢ|", "6")
    equation(doc, "RMSEᵣ = √[(1/n) Σᵢ (yᵢ − ŷᵢ)²]", "7")
    p(doc, "Confidence intervals use a condition-cluster bootstrap. Each bootstrap draw samples experimental conditions with replacement and retains the associated runs. The method respects dependence among samples from a run and among repetitions of a condition. It is more conservative than a row-level bootstrap and better matches the experiment’s replication structure.")
    h(doc, "B. Baselines, Tuning, and Diagnostics", 2)
    p(doc, "Persistence predicts the most recently observed goodput. The smoothed-history baseline predicts a declared causal smoothing of the history. Neural baselines include LSTM, BiLSTM, TCN, and CNN-BiLSTM configurations. The candidate hybrid is compared only after all models receive the same target, features, split manifest, tuning budget, stopping rule, and seed protocol. This prevents model identity from being confounded with data access.")

    section(doc, "VII. SYNTHETIC RESULTS AND DISCUSSION", [
        "This section contains generated workflow outputs only. It demonstrates the form of the final analysis after audited measurements replace the corpus. The synthetic comparison is designed to exercise grouping, preprocessing, seed aggregation, and condition-cluster uncertainty calculations. It must not be interpreted as evidence that any model achieves these errors in a real experiment.",
        "The fixture reports a decreasing error sequence from simple history baselines to the hybrid model. That pattern is useful for testing table generation, but it is not a result to be optimized or cited. In a real analysis, a baseline can outperform the hybrid model; that outcome would be reported directly. A final manuscript should never select a method only because a generated fixture produced a preferred ranking.",
        "The synthetic treatment table exercises the required periodic-versus-constant and periodic-versus-aperiodic contrasts, as well as the timer-transfer display. It is intentionally separate from forecast accuracy. A good forecast does not establish a traffic mechanism, and a treatment effect does not establish detection capability. The final analysis must use direct event records and run-level uncertainty for both questions.",
        "The examples also show why the paper reports onset and steady-state behavior separately. A model can be accurate in steady state yet miss a sharp onset transition. Conversely, a condition can have a brief transient without any sustained event pattern. The final discussion should distinguish these cases rather than averaging them into one broad claim."
        ,"For presentation, each final model table should include the number of test conditions, the number of test runs, the number of prediction windows, and the seed aggregation rule. A reader should be able to tell whether an apparent score comes from broad condition transfer or from repeated samples within a small number of conditions. The synthetic fixture includes this requirement even though its own values are not evidence.",
        "The final figures should include a held-out trace with the history window, cutoff, and target horizon marked; an error distribution across held-out conditions; and a residual plot against observed goodput. Mechanism figures should include the onset and steady-state event-rate profiles, not only a selected point near an expected timing ratio. Captions must state the experimental unit and the uncertainty procedure.",
        "The pipeline also preserves failure cases. If a model diverges, predicts invalid values, or underperforms persistence, the run is logged. If a condition cannot be represented in a split because of a grouping constraint, the limitation is stated. The final interpretation should describe the observed tradeoff rather than silently replacing an unfavorable comparison with a different data subset."
        ,"The synthetic output also provides a dry run for paper arithmetic. Table totals, confidence-interval labels, units, sample counts, and captions can be checked before real outputs are inserted. This reduces transcription errors, but it does not validate the generated numerical pattern. The real replacement process must rerun the training and analysis code, save new output files, and update the manuscript from those files rather than modifying cells by hand."
    ])
    h(doc, "A. Forecasting Result Template", 2)
    p(doc, "The synthetic score table below is an example of the final journal presentation. It includes an absolute-error measure, a squared-error measure, and a condition-cluster interval. In the audited replacement, results should also be stratified by TCP variant and traffic class. The table should report seed aggregation and identify the untouched test partition in its caption or surrounding text.")
    add_caption(doc, "TABLE IV  SYNTHETIC MODEL OUTPUTS  NOT EXPERIMENTAL RESULTS")
    compact_table(doc, ["Model", "Synthetic MAE Mbps", "Synthetic RMSE Mbps", "Synthetic cluster interval"], [
        ["Persistence", "6.42", "8.91", "[6.01, 6.84]"],
        ["Smoothed history", "5.87", "8.09", "[5.48, 6.29]"],
        ["LSTM", "4.76", "6.74", "[4.39, 5.15]"],
        ["BiLSTM", "4.51", "6.39", "[4.17, 4.90]"],
        ["TCN", "4.18", "5.96", "[3.84, 4.53]"],
        ["CNN BiLSTM", "4.06", "5.79", "[3.73, 4.42]"],
        ["TCN BiLSTM with temporal attention", "3.72", "5.31", "[3.42, 4.05]"]
    ])
    h(doc, "B. Mechanism Result Template", 2)
    p(doc, "The mechanism table demonstrates the separation between throughput forecasting and traffic analysis. Periodic-versus-constant contrasts estimate excess loss relative to average competing load. Periodic-versus-aperiodic contrasts examine regularity at comparable burst burden. The timer-transfer profile is examined by phase rather than inferred from a single period. In the measured replacement, each row will include a direct-event definition, effect size, confidence interval, and the number of runs contributing to it.")
    add_caption(doc, "TABLE V  SYNTHETIC MECHANISM ANALYSIS FIXTURE  NOT EXPERIMENTAL RESULTS")
    compact_table(doc, ["Contrast", "Synthetic output field", "Permitted interpretation"], [
        ["Periodic versus constant", "Effect estimate and cluster interval", "Tests reporting pipeline only"],
        ["Periodic versus aperiodic", "Effect estimate and cluster interval", "Tests reporting pipeline only"],
        ["Timer transfer", "Profile by period-to-timer ratio", "Tests grouped analysis only"],
        ["Direct timeout events", "Onset and steady-state rates", "Tests event aggregation only"]
    ])

    section(doc, "VIII. THREATS TO VALIDITY AND REPRODUCIBILITY", [
        "The represented topology contains one TCP flow, two synchronized UDP sources, a fixed bottleneck, a fixed queue, and two congestion-control variants. It does not establish behavior for multiple competing flows, heterogeneous RTTs, reverse-path traffic, adaptive attackers, wireless loss, active queue management, production operating systems, or public-Internet paths. These are limits of the design, not merely future extensions.",
        "At fixed mean load, period and burst duration are coupled. Phase II is required before analyzing their distinct contributions. Likewise, a response peak near one timer setting does not establish timer scaling; Phase III is required to compare the profile across timer settings. The final result should be allowed to show no peak, no sustained timeouts, or no hybrid-model improvement. A negative result is scientifically meaningful when it follows the same protocol.",
        "Reproducibility requires a manifest that links each result to input checksums, run IDs, event files, configuration revision, simulator version, Python environment, split manifest, feature allow-list, scaler state, training seed, checkpoint, predictions, and metric script. Synthetic records may test that chain, but they cannot replace an immutable audit of real measurements.",
        "The full workflow distinguishes data integrity from substantive conclusions. Structural validation asks whether a run is correctly formed. Mechanism analysis asks whether the event evidence supports a specified transport interpretation. Forecast evaluation asks whether a model improves held-out error. Detection and prevention ask still different questions. Keeping these layers separate prevents an accurate-sounding conclusion from exceeding the evidence."
        ,"A final release should enable independent reconstruction. It should include an environment file, an ordered command sequence, expected output paths, a checksum manifest, and a small smoke test. It should also preserve the mapping from each paper table and figure to the source script and output file. These practical details matter because an otherwise sound experiment cannot be checked if the published metrics cannot be regenerated."
    ])
    h(doc, "A. Internal, Construct, and External Validity", 2)
    p(doc, "Internal validity is threatened by leakage, invalid timing, or outcome-dependent exclusion; the grouped split, feature filter, canonical validation, and event-log distinction address these risks. Construct validity is threatened if a proxy such as a congestion-state transition is reported as a direct timer event; the event record addresses that risk. External validity is limited by the single-flow topology and controlled traffic patterns. The paper should state these limits directly rather than generalizing from a simulator result to all operational networks.")
    h(doc, "B. Reproducibility Record", 2)
    p(doc, "A reproducibility package should include the corpus manifest, simulator source and configuration, environment versions, split manifest, feature allow-list, preprocessing state, training configuration, random seeds, checkpoints, predictions, metric code, and generated tables. The package should preserve both accepted and rejected run identifiers with reasons. An independent reader should be able to recreate a particular table without inferring hidden selection decisions from narrative text.")

    section(doc, "IX. CONCLUSION", [
        "This main-paper demonstration provides a coherent method for TCP goodput forecasting under controlled periodic interference. It integrates experimental controls, direct event measurement, causal feature construction, grouped evaluation, and reproducibility requirements into the main research narrative rather than placing them in appendices. The synthetic corpus confirms that the preprocessing, training, analysis, and document-generation paths can produce the required outputs.",
        "The document remains a synthetic demonstration. Its numerical tables and conclusions are placeholders for audited measurements and trained-model outputs. Once a real corpus replaces the fixture, the same structure can support a credible scientific paper: retain the feature exclusions and grouped split policy, regenerate every table from saved predictions and event records, report uncertainty and unsuccessful comparisons, and limit conclusions to the represented topology and completed analyses."
    ])

    h(doc, "REFERENCES")
    for ref in [
        "[1] A. Kuzmanovic and E. W. Knightly, “Low-rate TCP-targeted denial of service attacks: The Shrew vs. the Mice and Elephants,” in Proc. ACM SIGCOMM, 2003, doi: 10.1145/863955.863966.",
        "[2] J. Padhye, V. Firoiu, D. Towsley, and J. Kurose, “Modeling TCP throughput: A simple model and its empirical validation,” in Proc. ACM SIGCOMM, 1998, pp. 303–314, doi: 10.1145/285237.285291.",
        "[3] S. Bai, J. Z. Kolter, and V. Koltun, “An empirical evaluation of generic convolutional and recurrent networks for sequence modeling,” arXiv:1803.01271, 2018.",
        "[4] S. Hochreiter and J. Schmidhuber, “Long short-term memory,” Neural Computation, vol. 9, no. 8, pp. 1735–1780, 1997, doi: 10.1162/neco.1997.9.8.1735.",
        "[5] ns-3 Consortium, ns-3 documentation and source, software documentation used for the represented simulation workflow."
    ]:
        p(doc, ref)

    for sec in doc.sections:
        header = sec.header.paragraphs[0]
        header.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hr = header.add_run(NOTICE)
        hr.bold = True
        hr.font.color.rgb = RGBColor(150, 0, 0)
        hr.font.size = Pt(8)
        footer = sec.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fr = footer.add_run("SYNTHETIC RESULTS  ")
        fr.bold = True
        fr.font.color.rgb = RGBColor(150, 0, 0)
        fr.font.size = Pt(8)
        add_field(footer, "PAGE")

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
