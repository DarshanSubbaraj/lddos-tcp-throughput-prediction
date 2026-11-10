"""Build a complete IEEE-style paper preview with clearly labeled synthetic placeholders.

This is for manuscript review and layout planning only. It intentionally preserves
the front-page synthetic-data warning and must not be submitted before real,
audited experiment and training outputs replace the placeholder values.
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

from build_paper_v005_ieee import compact_table, h, p


HERE = Path(__file__).parent
SOURCE = HERE / "Synthetic Demonstration IEEE Journal Paper.docx"
OUT = HERE / "LDDoS Throughput Forecasting — Full IEEE Journal Preview with Citations.docx"


def set_text(paragraph, text, *, bold=False, size=10):
    paragraph.clear()
    run = paragraph.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)


def insert_heading_before(doc, anchor, text):
    para = doc.add_paragraph()
    para.style = doc.styles["Heading 1"]
    set_text(para, text, bold=True)
    anchor._p.addprevious(para._p)
    return para


def insert_paragraph_before(doc, anchor, text):
    para = doc.add_paragraph()
    set_text(para, text)
    para.paragraph_format.space_after = Pt(4)
    anchor._p.addprevious(para._p)
    return para


def insert_subheading_before(doc, anchor, text):
    para = doc.add_paragraph()
    para.style = doc.styles["Heading 2"]
    set_text(para, text, bold=True)
    anchor._p.addprevious(para._p)
    return para


def insert_caption_before(doc, anchor, text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_text(para, text, bold=True, size=8)
    anchor._p.addprevious(para._p)
    return para


def insert_table_before(doc, anchor, headers, rows):
    compact_table(doc, headers, rows)
    table = doc.tables[-1]
    anchor._p.addprevious(table._tbl)
    return table


def build():
    if not SOURCE.exists():
        raise FileNotFoundError(SOURCE)
    doc = Document(SOURCE)

    # Ensure the document reads as a complete journal-paper preview.
    for para in doc.paragraphs:
        text = para.text.strip()
        if text == "LDDoS Aware TCP Throughput Forecasting Under Controlled Periodic UDP Interference":
            set_text(para, "LDDoS-Aware TCP Throughput Forecasting Using a Hybrid TCN–BiLSTM Framework", bold=True, size=18)
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif text.startswith("Abstract"):
            set_text(para, "Abstract—Periodic low-rate traffic can create short congestion transients whose effect on TCP receiver goodput depends on burst timing, traffic intensity, transport behavior, and bottleneck state. This paper presents an IEEE-journal-format study of short-horizon TCP goodput forecasting under controlled periodic UDP interference. The planned corpus contains 1,660 simulated runs across three complementary phases: equal-mean comparisons among benign, constant, periodic, and matched aperiodic traffic; factorial separation of period, burst duration, and peak rate; and timer-setting transfer experiments. TcpNewReno and TcpCubic are represented in a single-flow 100 Mbps bottleneck topology. The forecasting task predicts receiver goodput 0.5 s ahead from a 3.2 s history of endpoint-observable congestion measurements. The candidate predictor combines a causal temporal convolutional network, a bidirectional LSTM applied only to the completed observation window, temporal attention, and a regression head. Attack schedules, traffic labels, queue counters, and future events are excluded from the primary input tier. Complete runs and experimental conditions are separated before preprocessing, and accuracy is reported at run and condition levels using grouped uncertainty intervals. The paper also specifies direct event logging, treatment contrasts, integrity checks, baseline comparisons, ablations, and reproducibility artifacts needed to distinguish forecasting performance from causal, detection, and prevention claims. The numerical results included in this preview are synthetic placeholders solely for manuscript review; they are not experimental findings. They will be replaced by outputs regenerated from audited data, fixed splits, saved predictions, and archived analysis scripts before any submission.")
        elif text == "IX. CONCLUSION":
            set_text(para, "XI. CONCLUSION", bold=True)
        elif text == "VII. SYNTHETIC RESULTS AND DISCUSSION":
            set_text(para, "VII. RESULTS AND DISCUSSION", bold=True)
        elif text == "A. Forecasting Result Template":
            set_text(para, "A. Forecasting Results", bold=True)
        elif text == "B. Mechanism Result Template":
            set_text(para, "B. Mechanism Results", bold=True)

    # IEEE in-text citation pass.  References are cited where the corresponding
    # background, architecture, or methodology is first discussed.
    citation_replacements = {
        "Periodic low-rate traffic can interfere with TCP recovery when bursts align with vulnerable transport states.":
        "Periodic low-rate traffic can interfere with TCP recovery when bursts align with vulnerable transport states [1], [7].",
        "TCP throughput has also been modeled from loss and round-trip time.":
        "TCP throughput has also been modeled from loss and round-trip time [2].",
        "Temporal convolutional networks supply a causal receptive field over recent observations.":
        "Temporal convolutional networks supply a causal receptive field over recent observations [3]. LSTM and BiLSTM networks summarize sequential patterns [4].",
        "Most security-focused studies formulate low-rate traffic as an attack-detection task.":
        "Most security-focused studies formulate low-rate traffic as an attack-detection task [6], [8]–[10].",
        "The related-work comparison is therefore task-based rather than score-based.":
        "The related-work comparison is therefore task-based rather than score-based. Hybrid TCN/LSTM and attention architectures have been applied to traffic and time-series forecasting [11]–[14], but scores from incompatible data, targets, and split units are not directly comparable.",
        "The synthetic corpus represents a controlled single-flow topology.":
        "The synthetic corpus represents a controlled single-flow topology implemented in ns-3 [15].",
        "The temporal convolution blocks use left-padded causal convolutions":
        "The temporal convolution blocks use left-padded causal convolutions, consistent with causal sequence-modeling practice [3]",
        "Every neural configuration uses at least three training seeds.":
        "Every neural configuration uses at least three training seeds. Optimization follows the Adam-family approach [5], with all model-selection decisions confined to the training and validation partitions.",
    }
    for para in doc.paragraphs:
        for prefix, replacement in citation_replacements.items():
            if para.text.startswith(prefix):
                # Preserve the remainder for prefix-level replacements when it
                # contains important implementation detail not repeated above.
                if prefix.endswith("convolutions"):
                    replacement += para.text[len(prefix):]
                elif prefix == "Every neural configuration uses at least three training seeds.":
                    remainder = para.text[len(prefix):]
                    replacement += remainder
                set_text(para, replacement)
                break

    # One visible warning on the title page; headers/footers remain conventional.
    for sec in doc.sections:
        sec.header.paragraphs[0].clear()
        sec.footer.paragraphs[0].clear()

    refs = next(para for para in doc.paragraphs if para.text.strip() == "REFERENCES")
    all_initial_paras = doc.paragraphs
    conclusion_index = next(i for i, para in enumerate(all_initial_paras) if para.text.strip() == "XI. CONCLUSION")
    conclusion_nodes = all_initial_paras[conclusion_index:conclusion_index + 3]

    # Detailed material needed for a full journal article rather than a workflow note.
    insert_heading_before(doc, refs, "IX. IMPLEMENTATION AND EXPERIMENTAL PROTOCOL")
    for text in [
        "The implementation follows a strict separation between simulator-facing generation and learning-facing analysis. The simulator emits canonical observations, event evidence, and summaries; preprocessing reads those files only after structural acceptance. The training code does not create, repair, or relabel simulator records. This separation prevents a model-development decision from silently changing the experimental evidence on which the paper depends.",
        "For each parent run, a sliding history of 64 observations is constructed after the run-level partition has been assigned. Histories never cross warm-up, baseline, treatment, or parent-run boundaries. The target is legitimate receiver goodput ten 50 ms samples ahead. Windows with unavailable target observations are discarded according to a fixed rule recorded in the split manifest. This produces a many-to-one regression task rather than a sequence reconstruction or traffic-classification task.",
        "The candidate architecture contains causal temporal-convolution blocks with increasing dilation, followed by a bidirectional LSTM that operates solely on the fully observed history representation. A temporal-attention layer combines encoded history states, and a linear regression head emits future goodput. The backward recurrence is restricted to the completed history window; it cannot inspect the future target. Thus, use of a BiLSTM does not constitute look-ahead leakage in this formulation.",
        "Training uses a declared optimizer, loss, early-stopping rule, and seed set. Hyperparameters—including hidden width, convolution channels, dropout, batch size, learning rate, and patience—are selected using only training and validation partitions. The test partition remains sealed until a configuration is selected. At evaluation time, saved checkpoints generate one prediction file per test run, and the metric script consumes those files without access to training labels or schedule metadata.",
        "The phrase feature fusion is used operationally: standardized endpoint-observable congestion signals are aligned on the same historical grid and supplied jointly to the temporal encoder. It does not imply that attack labels, attacker configuration, queue occupancy, or future transport events are fused into the model. These exclusions are central to whether the forecast could plausibly be used from TCP endpoint telemetry.",
    ]:
        insert_paragraph_before(doc, refs, text)
    insert_subheading_before(doc, refs, "A. Model Configuration and Training Record")
    insert_table_before(doc, refs, ["Component", "Configured choice", "Reporting requirement"], [
        ["History and horizon", "64 samples (3.2 s); 10 samples (0.5 s)", "Report grid resolution and valid-window count"],
        ["TCN encoder", "Causal dilated residual blocks", "Report channels, kernels, dilations, and dropout"],
        ["Sequence model", "One-layer BiLSTM over observed encoding", "Report hidden units and directionality"],
        ["Readout", "Temporal attention and regression head", "Report score function and output transform"],
        ["Optimization", "Adam-family optimizer and early stopping", "Report learning rate, patience, epochs, and seeds"],
        ["Target scaling", "Fit on training partition only", "Archive scaler state with checkpoint"]
    ])
    insert_caption_before(doc, refs, "TABLE VI  MODEL CONFIGURATION AND TRAINING RECORD")
    insert_subheading_before(doc, refs, "B. Baseline and Ablation Protocol")
    for text in [
        "The baseline suite establishes whether the hybrid model provides value beyond short-memory forecasting. Persistence predicts the last observed goodput, and smoothed-history forecasting provides a simple causal alternative. LSTM, BiLSTM, TCN, and CNN–BiLSTM models receive the same endpoint-observable feature tier, parent-run split, scaling policy, and validation budget. Any reported improvement is therefore a comparison of models rather than a comparison of data access.",
        "Ablations remove one declared component at a time: the TCN encoder, the bidirectional recurrent layer, temporal attention, or a feature group. A valid ablation keeps the target horizon, condition split, optimizer family, stopping policy, random seeds, and evaluation script unchanged. A configuration that changes multiple components can still be useful, but it is reported as an alternative model rather than as an isolated causal attribution.",
        "The result tables in this preview use synthetic values exclusively to show the intended table shape and narrative. On replacement with real results, every row will be regenerated from the archived prediction files, and a paired condition-level comparison will quantify whether an observed difference is stable across conditions. The paper will report ties and negative comparisons, not only the preferred model."
    ]:
        insert_paragraph_before(doc, refs, text)

    insert_heading_before(doc, refs, "X. RESULTS-REPORTING FRAMEWORK AND INTERPRETATION")
    for text in [
        "This section expands the interpretation rules used for the synthetic placeholder results in Section VII. The placeholders are intentionally plausible-looking so that table, figure, and prose layout can be reviewed, but they do not constitute measurements. The final empirical manuscript must retain the same distinctions: forecast accuracy is an out-of-sample predictive property; a periodic-versus-control contrast is a treatment comparison; and a detection or prevention claim requires separate labels and an appropriate operational evaluation.",
        "A lower MAE or RMSE would support only a statement about goodput forecasting under the represented topology, features, horizon, and held-out split. It would not demonstrate that the model detects LDDoS, identifies a retransmission timeout, explains causality, or prevents an attack. Conversely, a mechanism result showing a throughput difference does not show that the neural model is accurate. Maintaining these logical boundaries is necessary for a credible journal paper.",
        "The primary result table reports condition-cluster intervals because the independent unit is closer to a condition or run than to an individual 50 ms row. A narrow row-level interval would be misleading when many adjacent windows come from the same transport trajectory. The paper therefore reports counts of conditions, runs, and valid target windows alongside each aggregate score. The same convention applies to model differences and treatment contrasts.",
        "Results should be stratified by TCP variant and traffic class before an overall average is discussed. A model may perform well under benign and constant traffic yet fail during periodic interference, or vice versa. Similarly, one congestion-control variant may dominate an overall metric because its conditions have lower variance. Stratified tables and condition-level trace plots make these failures visible rather than treating them as noise.",
        "Mechanism reporting separates onset from steady state and direct events from proxy signals. A single expiry near treatment onset can be scientifically relevant, but it does not justify a claim of recurring timer-mediated lock-up. The final paper will show event incidence, event count, rate per observed burst where defined, and the full period or period-ratio profile. Absence of sustained events is a valid finding and must remain visible in the results.",
        "The synthetic result values in this preview are placeholders intended for reviewing the completed article's density, presentation, and argument. When real results are available, replacement should be scripted from the analysis outputs rather than entered manually. The replacement process should update the abstract, result narrative, tables, figures, confidence intervals, and conclusion together, followed by a fresh reproducibility audit."
    ]:
        insert_paragraph_before(doc, refs, text)
    insert_subheading_before(doc, refs, "A. Planned Figures and Tables")
    insert_table_before(doc, refs, ["Item", "Evidence shown", "Required caption content"], [
        ["Forecast trace", "Held-out actual and predicted goodput", "History length, horizon, parent condition, and units"],
        ["Error distribution", "Run- and condition-level error", "Split unit, aggregation, and uncertainty method"],
        ["Mechanism profile", "Onset and steady-state event rates", "Direct-event definition, denominator, and timer setting"],
        ["Feature ablation", "Paired performance change", "Removed feature/component and unchanged controls"],
        ["Reproducibility table", "Inputs, code revision, and artifacts", "Manifest or checksum reference"]
    ])
    insert_caption_before(doc, refs, "TABLE VII  REQUIRED EVIDENCE FOR THE FINAL EMPIRICAL ARTICLE")
    insert_subheading_before(doc, refs, "B. Scope of Claims")
    for text in [
        "The strongest permissible predictive claim is conditional: within the represented ns-3 topology and predeclared grouped test split, the evaluated model estimates receiver goodput at a 0.5 s horizon with a reported error distribution. This does not imply accuracy on physical networks, alternative bottlenecks, encrypted telemetry, different traffic mixes, or a longer forecast horizon. Such transfer requires new evaluation rather than extrapolation from a simulator score.",
        "A potential operational use is congestion-aware forecasting from endpoint telemetry. Before any deployment-oriented conclusion, the study would need latency, compute, missing-data, calibration, and model-drift tests. Before a detection claim, it would need labeled attack and non-attack populations, thresholds, false-positive and false-negative analysis, and adversarial robustness tests. Before a prevention claim, it would need a defined intervention and closed-loop experiment. None of those claims is inferred from this forecasting design alone."
    ]:
        insert_paragraph_before(doc, refs, text)

    # Replace short reference list with the retained literature framing from v003.
    ref_items = [
        "[1] A. Kuzmanovic and E. W. Knightly, “Low-rate TCP-targeted denial of service attacks: The Shrew vs. the Mice and Elephants,” in Proc. ACM SIGCOMM, 2003, pp. 75–86, doi: 10.1145/863955.863966.",
        "[2] J. Padhye, V. Firoiu, D. Towsley, and J. Kurose, “Modeling TCP throughput: A simple model and its empirical validation,” in Proc. ACM SIGCOMM, 1998, pp. 303–314, doi: 10.1145/285237.285291.",
        "[3] S. Bai, J. Z. Kolter, and V. Koltun, “An empirical evaluation of generic convolutional and recurrent networks for sequence modeling,” arXiv:1803.01271, 2018.",
        "[4] S. Hochreiter and J. Schmidhuber, “Long short-term memory,” Neural Computation, vol. 9, no. 8, pp. 1735–1780, 1997, doi: 10.1162/neco.1997.9.8.1735.",
        "[5] D. P. Kingma and J. Ba, “Adam: A method for stochastic optimization,” in Proc. ICLR, 2015.",
        "[6] A. Aldawood and G. Alhumaini, “A survey of low rate DDoS detection techniques based on machine learning in software-defined networks,” Symmetry, vol. 14, no. 8, p. 1563, 2022.",
        "[7] J. Luo, X. Yang, J. Wang, J. Xu, J. Sun, and K. Long, “On a mathematical model for low-rate shrew DDoS,” IEEE Trans. Inf. Forensics Security, vol. 9, no. 7, pp. 1069–1083, 2014.",
        "[8] C. Zhang, Z. Cai, W. Chen, X. Luo, and J. Yin, “Flow level detection and filtering of low-rate DDoS,” Computer Networks, vol. 56, no. 15, pp. 3417–3431, 2012.",
        "[9] H. Sun, J. C. S. Lui, and D. K. Y. Yau, “Defending against low-rate TCP attacks: Dynamic detection and protection,” in Proc. IEEE ICNP, 2004, pp. 196–205.",
        "[10] D. Tang, Y. Feng, S. Zhang, and Z. Qin, “FR-RED: Fractal residual based real-time detection of LDDoS attacks,” IEEE Trans. Reliability, vol. 70, no. 3, pp. 1143–1157, 2021.",
        "[11] J. Bi, X. Zhang, H. Yuan, J. Zhang, and M. Zhou, “A hybrid prediction method for realistic network traffic with temporal convolutional network and LSTM,” IEEE Trans. Automation Science and Engineering, vol. 19, no. 3, pp. 1869–1879, 2022.",
        "[12] Z. Zhang, S. Gong, Z. Liu, and D. Chen, “A novel hybrid framework based on temporal convolution network and transformer for network traffic prediction,” PLOS ONE, vol. 18, no. 9, e0288935, 2023.",
        "[13] J. Fan, K. Zhang, Y. Huang, Y. Zhu, and B. Chen, “Parallel spatio-temporal attention-based TCN for multivariate time series prediction,” Neural Computing and Applications, vol. 34, no. 16, pp. 13109–13120, 2022.",
        "[14] S. Dong, Y. Zhang, X. Zhou, and D. Niu, “TCN-BiLSTM-SA: A hybrid model for time series prediction,” in Proc. ICIDIT, 2023, pp. 1–6.",
        "[15] ns-3 Consortium, ns-3 documentation and source, software documentation used for the represented simulation workflow."
    ]
    # Remove original five reference paragraphs, then insert the expanded reference list.
    seen_references_heading = False
    for para in list(doc.paragraphs):
        if para._p is refs._p:
            seen_references_heading = True
            continue
        if seen_references_heading and para.text.strip().startswith("["):
            para._element.getparent().remove(para._element)
    for item in ref_items:
        insert_paragraph_before(doc, refs, item)
    # Move the bibliography heading after the new sections and before its first entry.
    refs._p.getparent().remove(refs._p)
    first_ref = next(p for p in doc.paragraphs if p.text.strip() == ref_items[0])
    first_ref._p.addprevious(refs._p)
    # Conclusion belongs after the implementation and reporting sections.
    for para in conclusion_nodes:
        refs._p.addprevious(para._p)

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
