from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUTPUT = Path(__file__).with_name("Research Paper v004.docx")


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def cell_text(cell, text, bold=False):
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(text)
    r.bold = bold
    r.font.size = Pt(8.5)


def table(doc, headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    for i, header in enumerate(headers):
        cell_text(t.rows[0].cells[i], header, True)
        shade(t.rows[0].cells[i], "1F4E79")
        for run in t.rows[0].cells[i].paragraphs[0].runs:
            run.font.color.rgb = RGBColor(255, 255, 255)
            run.font.bold = True
    for row_index, row in enumerate(rows):
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cell_text(cells[i], str(value))
            if row_index % 2:
                shade(cells[i], "EAF2F8")
    if widths:
        for row in t.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Inches(width)
    doc.add_paragraph()
    return t


def heading(doc, text, level=1):
    p = doc.add_heading(text, level)
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    return p


def para(doc, text, italic=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.08
    r = p.add_run(text)
    r.italic = italic
    return p


def bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        p.add_run(item)


def build():
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.72)
    section.bottom_margin = Inches(0.72)
    section.left_margin = Inches(0.78)
    section.right_margin = Inches(0.78)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(5)
    for style_name in ["Title", "Heading 1", "Heading 2", "Heading 3"]:
        style = doc.styles[style_name]
        style.font.name = "Times New Roman"
        style.font.color.rgb = None

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("LDDoS Aware TCP Throughput Forecasting Under Controlled Periodic UDP Interference")
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run("A reproducible ns-3 Stage 1 study and evaluation protocol").italic = True
    author = doc.add_paragraph()
    author.alignment = WD_ALIGN_PARAGRAPH.CENTER
    author.add_run("S. Darshan\nVellore Institute of Technology Chennai")

    heading(doc, "Abstract", 1)
    para(doc, "Low-rate denial-of-service research often describes periodic traffic as a mechanism that can interfere with TCP recovery, but this mechanism is sensitive to traffic timing, burst intensity, transport implementation, and bottleneck conditions. A forecasting model trained on poorly controlled traces can therefore appear accurate by learning experiment metadata or by seeing near-duplicate windows from the same run in both training and test data. This paper defines a reproducible study of short-horizon TCP goodput forecasting under controlled periodic UDP interference. The completed ns-3 Stage 1 acquisition contains 660 accepted runs from 66 experimental cells, with ten repetitions per cell. It varies TCP NewReno and CUBIC, periodic and aperiodic burst schedules, equal-mean constant UDP controls, a benign control, peak-rate settings, and burst periods while holding the minimum retransmission timeout at 500 ms. Each run records 50 ms TCP and goodput measurements, a canonical run identity, and a separate event log. The proposed forecasting model uses only historical TCP-observable features and predicts receiver goodput 0.5 s ahead from a 3.2 s input window. The implemented architecture is a causal temporal convolutional network followed by a bidirectional LSTM and temporal attention; bidirectionality is confined to the observed history. This manuscript reports the completed dataset scope and a leakage-resistant evaluation protocol. It intentionally does not report predictive accuracy, detection accuracy, or prevention effectiveness before the corresponding training and closed-loop experiments are completed. The result is a falsifiable base paper whose empirical claims remain traceable to canonical runs, source code, split manifests, and event evidence.")
    para(doc, "Index Terms—low-rate denial of service, TCP throughput forecasting, ns-3, temporal convolutional network, bidirectional LSTM, reproducibility, time-series regression.")

    heading(doc, "1 Introduction", 1)
    para(doc, "TCP goodput changes when congestion control responds to delay, loss, and competing traffic. Periodic interference is a useful stressor because it can create short congestion episodes that are difficult to characterize using average offered load alone. The classic low-rate TCP-targeted denial-of-service literature showed that carefully timed bursts can interact with retransmission behavior, but it does not follow that every periodic burst train produces sustained timeout-driven denial of service. That distinction is central to the present study.")
    para(doc, "The earlier version of this paper mixed an unverified Docker testbed description, an unsupported four-attacker topology, an architecture label not implemented in the codebase, and completed-model results that were not traceable to a preserved experiment. This revision replaces those claims with the ns-3 V6 Stage 1 record and a forecasting protocol that prevents the most common forms of time-series leakage.")
    para(doc, "The research question is deliberately narrow: given only information available by the end of a 3.2 s history window, can a model forecast the legitimate TCP receiver goodput 0.5 s later for held-out runs and held-out experimental conditions represented by the controlled study? This is a regression question. It is not a claim that the model detects attacks, prevents attacks, or generalizes to arbitrary operational networks.")

    heading(doc, "2 Contributions and Claim Boundary", 1)
    bullets(doc, [
        "A traceable Stage 1 dataset of 660 accepted ns-3 runs from 66 cells and ten repetitions per cell, with canonical CSV files, run summaries, and event logs.",
        "A controlled comparison among benign traffic, equal-mean constant UDP traffic, periodic burst traffic, and matched aperiodic burst traffic under TcpNewReno and TcpCubic.",
        "An implemented forecasting architecture consisting of causal TCN blocks, a BiLSTM over the observed history, temporal attention, and a scalar regression head.",
        "A leakage-resistant protocol that excludes attack metadata and topology-only variables, separates complete runs before preprocessing, and reserves condition-level generalization for the primary result.",
        "An evidence boundary that distinguishes data-acquisition integrity from mechanistic RTO conclusions, model accuracy, attack detection, and prevention claims."
    ])
    para(doc, "The study can support conclusions only inside the stated single-flow ns-3 topology. Stages 2 and 3 are required before attributing an effect to period after separating burst duration and peak rate, or before testing whether any timing effect scales with the minimum RTO. A closed-loop controller experiment is required before any prevention claim.", italic=True)

    heading(doc, "3 Related Work", 1)
    para(doc, "Kuzmanovic and Knightly introduced low-rate TCP-targeted denial-of-service traffic as a periodic-burst mechanism that can exploit transport recovery behavior. Their work motivates the controlled timing factors in this study, but it does not justify assuming sustained lock-up in every implementation or topology. Padhye and colleagues provided a classical throughput model linking TCP performance to loss and round-trip time. That model remains a useful analytical baseline, while the present target is a short-horizon time-series forecast under non-stationary interference.")
    para(doc, "Temporal convolutional networks provide causal receptive fields over recent histories, and recurrent models provide a complementary way to summarize sequential observations. The model used here combines these mechanisms, but architecture novelty is not treated as a result. The primary scientific contribution is the controlled dataset and evaluation design. Any superiority claim over simpler baselines must be supported by the final held-out evaluation.")

    heading(doc, "4 Controlled Experiment", 1)
    para(doc, "The simulator is ns-3.46.1 running in WSL. Each experiment has one long-lived TCP flow across a 100 Mbps bottleneck with a 300-packet queue, 1,448-byte TCP maximum segment size, 20 ms bottleneck delay, and 1 ms access delay. Two UDP attackers transmit simultaneously when an attack condition is active. The reported attack rate is aggregate payload rate across both attackers. The design uses a 30 s warm-up, 20 s pre-attack baseline, 120 s treatment period, and 50 ms sampling grid.")
    table(doc,
          ["Component", "Stage 1 setting"],
          [
              ["TCP variants", "TcpNewReno and TcpCubic"],
              ["Controls", "Benign and equal-mean constant UDP"],
              ["Burst schedules", "Periodic schedules and matched aperiodic twins"],
              ["Mean attack load", "22.4 Mbps aggregate where equal-mean comparisons are made"],
              ["Periodic peak levels", "Aggregate rho 1.0, 1.25, and 1.5 times 100 Mbps, plus a v5-equivalent 0.896 anchor"],
              ["Period grid", "125, 250, 375, 500, 625, 750, and 1000 ms for the periodic grid"],
              ["Minimum RTO", "500 ms in Stage 1"],
              ["Replications", "Ten planned repetitions per experimental cell"]
          ], [1.8, 4.9])
    para(doc, "For fixed mean load, burst duration is determined by period and peak rate. Therefore, Stage 1 cannot establish a causal period effect independently of burst duration. Its periodic-versus-aperiodic twins test whether regular timing matters beyond matched burstiness in the included cells. Stage 2 is the planned factorial extension that varies period, burst duration, and peak rate more independently. Stage 3 changes the minimum RTO to test timing transfer. Neither extension is reported as complete here.")

    heading(doc, "5 Dataset, Instrumentation, and Provenance", 1)
    para(doc, "The completed Stage 1 batch is stored as `data/ns3/v6-20261018T145630Z`. Its state record lists 660 accepted runs and zero rejected runs; the canonical directory contains 660 CSV files. The experimental matrix specifies 66 cells and the run matrix specifies ten repetitions per cell. The count confirms acquisition completeness for Stage 1, but it is not evidence of model accuracy or of a particular attack mechanism.")
    table(doc,
          ["Record", "Use in analysis", "Not eligible as a forecasting feature"],
          [
              ["Canonical 50 ms CSV", "Time-aligned TCP and receiver-goodput observations", "Run identity, labels, attack configuration, queue and UDP metadata"],
              ["Run summary", "Structural validation and per-run reconciliation", "Any fields derived from the target or future interval"],
              ["Event log", "Burst timing and direct RTO-expiry analysis", "Events occurring after the prediction cutoff"],
              ["Run and cell matrix", "Split assignment, stratification, provenance", "Seeds, condition identifiers, schedule parameters"]
          ], [1.45, 2.7, 2.6])
    para(doc, "The receiver application supplies the goodput target. Direct RTO expiry is represented by event-log records, whereas congestion-state entries are treated as a proxy only. Raw canonical files remain immutable after acceptance. Derived datasets, split manifests, scalers, predictions, metrics, and figures must carry a configuration hash, code revision, input-file manifest, random seed, and environment record.")

    heading(doc, "6 Forecasting Method", 1)
    para(doc, "Let x(t) contain only the measurements available at or before sample t: congestion-window bytes, RTT, RTT variation, interval retransmissions, and past receiver goodput. The target is receiver goodput at t + 10 samples, which is 0.5 s ahead on the 50 ms grid. Every example uses the 64 samples ending at t, or 3.2 s of history. A sequence cannot cross a run boundary or a declared missing-data segment.")
    para(doc, "The implemented TCN-BiLSTM model has three causal temporal blocks with 32, 32, and 64 channels and dilations 1, 2, and 4. A one-layer BiLSTM with 64 hidden units in each direction processes the encoded history. Temporal attention then forms a context vector for a small regression head. The backward LSTM direction never sees observations after t; it only summarizes the already-observed 64-sample window. This makes the use of bidirectionality compatible with the stated forecast horizon.")
    para(doc, "The model is not described as MPCFF because the implementation does not contain a separate multi-parameter feature-fusion module. Its temporal attention is not a substitute for feature-level attention. Claims about an additional fusion mechanism must wait until that mechanism exists in versioned code and is evaluated against an otherwise matched model.")

    heading(doc, "7 Evaluation Protocol", 1)
    para(doc, "All split decisions occur before fitting imputers, scalers, or sequence models. The primary result uses complete condition groups held out from training and validation, stratified by traffic class and TCP variant as far as the cell counts allow. A secondary result may hold out complete repetitions within conditions, but it must be labelled interpolation rather than condition generalization. No sample from a held-out run may influence feature normalization, hyperparameter selection, early stopping, calibration, or threshold choice.")
    table(doc,
          ["Element", "Required practice"],
          [
              ["Features", "Use only the five TCP-observable historical features; exclude labels, schedule fields, requested or achieved rates, UDP counters, queue fields, timestamps, IDs, and seeds."],
              ["Sequences", "Build windows independently inside each run and segment after the split is fixed."],
              ["Scaling", "Fit on training observations only; apply unchanged to validation and test observations."],
              ["Baselines", "At least persistence, a simple smoothed-history baseline, and declared standalone neural comparators."],
              ["Metrics", "Compute MAE and RMSE per run as primary measures; report R-squared as secondary; use condition-cluster bootstrap confidence intervals."],
              ["Model selection", "Tune only on validation conditions; evaluate the untouched test set once for each training seed."],
              ["Robustness", "Use at least three training seeds and report the distribution, not only the best seed."]
          ], [1.45, 5.3])
    para(doc, "MAPE is not a primary metric because short low-goodput periods make percentage errors unstable. Any classification or detection analysis is separate from the throughput forecast and must use labels that are excluded from the features. A regressor is not a prevention system; no mitigation conclusion may be drawn without a predeclared controller and a closed-loop evaluation.")

    heading(doc, "8 Stage 1 Results and Reporting Status", 1)
    para(doc, "The completed result at the time of this revision is data acquisition completeness: 660 accepted Stage 1 runs, zero rejected runs, and one canonical CSV per accepted run. This establishes that the dataset is available for the defined analysis workflow. The dataset contains benign, constant, periodic, and aperiodic conditions under both transport variants, so it is suitable for testing whether a forecasting model remains accurate across the represented controlled conditions.")
    para(doc, "This paper deliberately leaves the following result cells unfilled: held-out MAE, RMSE, R-squared, baseline comparisons, ablations, error by traffic class, error by TCP variant, and confidence intervals. Those quantities must be generated from the canonical data by the versioned training pipeline. They must not be copied from the earlier manuscript or estimated by visual inspection. The same discipline applies to direct RTO-event rates and periodic-versus-aperiodic treatment effects: the event logs permit those analyses, but the aggregate tests and their uncertainty intervals are not yet reported in this version.")
    table(doc,
          ["Claim", "Status in this manuscript", "Requirement before claiming it"],
          [
              ["Stage 1 data collection completed", "Supported", "State record, canonical file count, and audit record"],
              ["Forecasting accuracy of TCN-BiLSTM", "Not yet reported", "Three-seed held-out evaluation with baselines and CIs"],
              ["Period effect independent of burst duration", "Not yet supported", "Stage 2 factorial analysis"],
              ["Timing effect scales with minimum RTO", "Not yet supported", "Stage 3 transfer analysis"],
              ["Detection capability", "Out of scope", "Separate label, split, calibration, and evaluation protocol"],
              ["Prevention capability", "Out of scope", "Predeclared closed-loop controller experiment"]
          ], [2.0, 1.55, 3.2])

    heading(doc, "9 Threats to Validity", 1)
    para(doc, "The evidence comes from a single controlled topology with one TCP flow, two synchronized UDP attackers, fixed link capacity, a fixed queue size, and two congestion-control variants. It should not be interpreted as an estimate of performance on the public Internet, in multi-flow traffic, under different active queue management policies, or against adaptive attackers. The 50 ms measurement grid is appropriate for the forecasting input but does not replace the event log for bursts shorter than a sample interval.")
    para(doc, "Stage 1 holds the minimum RTO at 500 ms. It can describe results within that setting but cannot establish that any observed phenomenon is RTO-scaled. At fixed mean load, period and burst duration are mathematically coupled. Stage 2 is necessary for a period claim independent of burst length. Repeated samples inside one run are serially correlated, so window-level pooled errors must never be treated as independent replication.")

    heading(doc, "10 Reproducibility and Data Availability", 1)
    para(doc, "The project repository contains the Stage 1 canonical data, evidence logs, V6 matrices, ns-3 runner, audit script, model definition, sequence constructor, split utility, and Colab training notebook. The paper should cite a versioned repository archive and an immutable data archive before submission. The release must include a file manifest with SHA-256 checksums, accepted and rejected run IDs, configuration and source hashes, Python and ns-3 versions, split manifests, training configuration, seed list, and generated metric tables.")
    para(doc, "The legacy Docker collector and earlier pilot batches are retained for diagnostic history but are not mixed with V6 Stage 1 model training or test evaluation. Synthetic data may be used for pipeline development only and must never contribute to a reported scientific metric.")

    heading(doc, "11 Conclusion", 1)
    para(doc, "This revision turns the project into a testable throughput-forecasting study rather than a collection of unsupported architecture and prevention claims. The completed Stage 1 ns-3 record provides a controlled, auditable basis for model training. The paper’s substantive model results remain contingent on a leakage-resistant held-out evaluation, and its stronger mechanism claims remain contingent on the planned Stage 2 and Stage 3 analyses. Reporting those boundaries explicitly is necessary for a credible result, whether the final model succeeds or fails to outperform its baselines.")

    heading(doc, "References", 1)
    refs = [
        "[1] A. Kuzmanovic and E. W. Knightly, “Low-rate TCP-targeted denial of service attacks: The Shrew vs. the Mice and Elephants,” Proceedings of ACM SIGCOMM, 2003, doi: 10.1145/863955.863966.",
        "[2] J. Padhye, V. Firoiu, D. Towsley, and J. Kurose, “Modeling TCP throughput: A simple model and its empirical validation,” Proceedings of ACM SIGCOMM, 1998, pp. 303–314, doi: 10.1145/285237.285291.",
        "[3] S. Bai, J. Z. Kolter, and V. Koltun, “An empirical evaluation of generic convolutional and recurrent networks for sequence modeling,” arXiv:1803.01271, 2018.",
        "[4] S. Hochreiter and J. Schmidhuber, “Long short-term memory,” Neural Computation, vol. 9, no. 8, pp. 1735–1780, 1997, doi: 10.1162/neco.1997.9.8.1735.",
        "[5] ns-3 Consortium, “ns-3.46.1 documentation and source,” software documentation, accessed for the experiment implementation."
    ]
    for ref in refs:
        para(doc, ref)

    heading(doc, "Appendix A Reporting Checklist", 1)
    table(doc,
          ["Before submission", "Evidence to archive"],
          [
              ["Final dataset identity", "Canonical batch path, file manifest, hashes, accepted and rejected run IDs"],
              ["Model results", "Per-run predictions, metrics by seed, baseline outputs, bootstrap code and CIs"],
              ["Leakage checks", "Feature allow-list, split manifest, scaler fit record, sequence-boundary tests"],
              ["Mechanism analyses", "Event-log aggregation, onset and steady-state definitions, statistical tests"],
              ["References", "Verified DOI or primary-source record for every retained citation"]
          ], [2.0, 4.75])

    for sec in doc.sections:
        footer = sec.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer.add_run("Research Paper v004 | Evidence-bounded Stage 1 manuscript")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
