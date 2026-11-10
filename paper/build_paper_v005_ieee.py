from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUT = Path(__file__).with_name("Research Paper v005 IEEE Draft.docx")


def set_columns(section, count=2, space_twips=360):
    sect_pr = section._sectPr
    cols = sect_pr.first_child_found_in("w:cols")
    if cols is None:
        cols = OxmlElement("w:cols")
        sect_pr.append(cols)
    cols.set(qn("w:num"), str(count))
    cols.set(qn("w:space"), str(space_twips))


def add_field(paragraph, instruction):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)


def p(doc, text, *, bold_lead=None, italic=False, style=None):
    para = doc.add_paragraph(style=style)
    para.paragraph_format.space_after = Pt(4)
    para.paragraph_format.line_spacing = 1.0
    if bold_lead and text.startswith(bold_lead):
        r = para.add_run(bold_lead)
        r.bold = True
        r = para.add_run(text[len(bold_lead):])
        r.italic = italic
    else:
        r = para.add_run(text)
        r.italic = italic
    return para


def h(doc, text, level=1):
    para = doc.add_heading(text, level=level)
    para.paragraph_format.space_before = Pt(8 if level == 1 else 5)
    para.paragraph_format.space_after = Pt(2)
    return para


def compact_table(doc, headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    for i, text in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(text)
        run.bold = True
        run.font.size = Pt(7.5)
        run.font.color.rgb = RGBColor(255, 255, 255)
        shade = OxmlElement("w:shd")
        shade.set(qn("w:fill"), "1F4E79")
        cell._tc.get_or_add_tcPr().append(shade)
    for row_i, row in enumerate(rows):
        cells = t.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(text))
            r.font.size = Pt(7.5)
            cells[i].paragraphs[0].paragraph_format.space_after = Pt(0)
            if row_i % 2:
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "EDF4FA")
                cells[i]._tc.get_or_add_tcPr().append(shade)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def build():
    doc = Document()
    first = doc.sections[0]
    first.top_margin = Inches(0.55)
    first.bottom_margin = Inches(0.55)
    first.left_margin = Inches(0.62)
    first.right_margin = Inches(0.62)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(9)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    for name in ["Title", "Heading 1", "Heading 2", "Heading 3"]:
        s = doc.styles[name]
        s.font.name = "Times New Roman"
        s.font.color.rgb = RGBColor(0, 0, 0)
    doc.styles["Title"].font.size = Pt(18)
    doc.styles["Heading 1"].font.size = Pt(10)
    doc.styles["Heading 2"].font.size = Pt(9)

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(4)
    title.add_run("LDDoS Aware TCP Throughput Forecasting Under Controlled Periodic UDP Interference")
    author = doc.add_paragraph()
    author.alignment = WD_ALIGN_PARAGRAPH.CENTER
    author.paragraph_format.space_after = Pt(8)
    author.add_run("S. Darshan\nVellore Institute of Technology Chennai")

    abst = doc.add_paragraph()
    abst.paragraph_format.space_after = Pt(4)
    r = abst.add_run("Abstract—")
    r.bold = True
    abst.add_run("Periodic low-rate traffic can produce transient congestion patterns whose impact on TCP depends on burst timing, rate, transport behavior, and bottleneck conditions. This paper presents a reproducible, evidence-bounded study of short-horizon TCP receiver-goodput forecasting under controlled periodic UDP interference. The completed ns-3 Stage 1 dataset contains 660 accepted runs from 66 cells with ten repetitions per cell. It includes TcpNewReno and TcpCubic, benign and equal-mean constant-UDP controls, periodic schedules, and matched aperiodic schedules. A causal temporal convolutional network followed by a bidirectional LSTM and temporal attention forecasts goodput 0.5 s ahead from a 3.2 s history of TCP-observable measurements. The contribution is the controlled dataset and a protocol that excludes attack metadata from model inputs, keeps runs and conditions separate across splits, and reports uncertainty at the condition level. The paper reports data-acquisition completeness and the preregistered evaluation design; it does not claim predictive accuracy, attack detection, RTO causality, or prevention effectiveness before the corresponding analyses are executed.")
    keys = doc.add_paragraph()
    keys.paragraph_format.space_after = Pt(8)
    r = keys.add_run("Index Terms—")
    r.bold = True
    keys.add_run("low-rate denial of service, TCP throughput, ns-3, time-series forecasting, temporal convolutional network, BiLSTM, reproducibility.")

    # A two-column research-paper body begins on the next page, which avoids fragile
    # floating elements while retaining an IEEE-style two-column body.
    body = doc.add_section(WD_SECTION.NEW_PAGE)
    body.top_margin = Inches(0.55)
    body.bottom_margin = Inches(0.55)
    body.left_margin = Inches(0.62)
    body.right_margin = Inches(0.62)
    set_columns(body, 2)

    h(doc, "I. INTRODUCTION")
    p(doc, "Low-rate TCP-targeted denial-of-service research has shown that periodic bursts can interfere with transport recovery [1]. That mechanism is conditional, not universal. It must be evaluated against transport variants, burst timing, burst duration, peak rate, and realistic control traffic. A model trained on windows from a poorly controlled experiment can also report implausibly strong performance if it learns run identity, attack schedule metadata, or neighboring samples from the same run.")
    p(doc, "This paper treats the task as throughput forecasting rather than attack classification. Given a 3.2 s history of measurements that would be available at a prediction time, the model forecasts legitimate receiver goodput 0.5 s later. The scope is restricted to the controlled ns-3 conditions represented in the completed V6 Stage 1 dataset. No claim is made about operational attack detection, prevention, public-Internet deployment, universal Shrew behavior, or untested topologies.")
    p(doc, "The earlier v003 manuscript is preserved as a historical draft. It described a Docker testbed, four attackers, 192 configurations, a separate MPCFF module, and finished performance and prevention results. Those statements are not supported by the preserved V6 evidence or the implemented model. This replacement manuscript corrects the record rather than restating those claims.")

    h(doc, "II. RELATED WORK")
    p(doc, "Kuzmanovic and Knightly introduced periodic low-rate TCP-targeted traffic as a mechanism that can exploit retransmission behavior [1]. Padhye et al. provided a classical model relating TCP throughput to loss and round-trip time [2]. Both works motivate measurement of goodput, RTT, retransmissions, and timeout evidence, but neither eliminates the need for direct instrumentation in a new topology.")
    p(doc, "Causal temporal convolutional networks offer a finite historical receptive field, while recurrent networks summarize temporal dependencies. Bai et al. provide a widely used evaluation of convolutional and recurrent sequence models [3], and LSTMs were introduced by Hochreiter and Schmidhuber [4]. This study does not present the hybrid model as inherently novel. Its contribution is a controlled forecasting protocol that makes a fair comparison with baselines possible.")

    h(doc, "III. RESEARCH QUESTIONS AND CLAIMS")
    p(doc, "RQ1: Can TCP-observable history forecast receiver goodput 0.5 s ahead for unseen runs and unseen Stage 1 conditions? RQ2: Does the proposed TCN-BiLSTM improve forecast error over declared persistence, smoothed-history, and standalone neural baselines under the same split? RQ3: How does forecast error vary across TCP variant and traffic class?")
    p(doc, "The following claims are intentionally deferred. A claim that period matters independently of burst duration requires the Stage 2 factorial experiment. A claim that a timing effect scales with minimum RTO requires Stage 3. A claim that periodic traffic produces RTO-mediated degradation requires event-log analysis with uncertainty. A prevention claim requires a predeclared controller evaluated in closed loop.")

    h(doc, "IV. EXPERIMENTAL DESIGN")
    p(doc, "The simulator is ns-3.46.1 in WSL. One long-lived TCP flow traverses a 100 Mbps bottleneck with a 300-packet queue, 20 ms bottleneck delay, 1 ms access delay, and an MSS of 1,448 bytes. Two UDP attackers transmit synchronously when the traffic condition is active. Attack rate denotes aggregate payload rate across both attackers. Every run has a 30 s warm-up, a 20 s baseline, a 120 s treatment interval, and 50 ms observations.")
    compact_table(doc, ["Factor", "Stage 1 levels"], [
        ["TCP", "TcpNewReno; TcpCubic"],
        ["Controls", "Benign; constant UDP at equal mean load"],
        ["Schedules", "Periodic; matched aperiodic twins"],
        ["Peak rate", "Aggregate rho 1.0, 1.25, 1.5; v5-equivalent 0.896 anchor"],
        ["Period", "125 to 1000 ms grid"],
        ["Minimum RTO", "500 ms"],
        ["Replication", "10 runs per cell; 66 cells; 660 runs"]
    ])
    p(doc, "At equal mean load, duty cycle equals mean rate divided by peak rate, and burst duration equals period multiplied by duty cycle. Period and burst duration are therefore coupled in Stage 1. The matched aperiodic conditions test periodicity against irregular bursts with the same nominal burst length, peak, and mean. They do not replace the Stage 2 factorial analysis required for an independent period effect.")

    h(doc, "V. DATASET AND INSTRUMENTATION")
    p(doc, "The completed batch is stored at `data/ns3/v6-20261018T145630Z`. Its state file records 660 accepted runs and zero rejected runs, and the canonical directory contains one CSV per accepted run. The run matrix defines 66 Stage 1 cells and ten repetitions per cell. These facts establish acquisition completeness; they are not evidence of a model result or a transport mechanism by themselves.")
    p(doc, "Canonical observations include congestion-window bytes, RTT, RTT variation, interval retransmissions, acknowledged bytes, receiver goodput, and execution metadata. Separate event logs preserve burst timing, congestion transitions, and direct RTO-expiry records. Congestion-state entries are never substituted for direct RTO evidence. The event log, summary JSON, canonical CSV, and cell/run matrices must remain linked by run identifier and file hash.")

    h(doc, "VI. FORECASTING FORMULATION")
    p(doc, "For each prediction cutoff t, the feature vector contains only values observable by t: congestion-window bytes, RTT, RTT variation, interval retransmissions, and past receiver goodput. The target is receiver goodput at t + 10 samples. A 64-sample input window spans 3.2 s, and the horizon is 0.5 s. Window construction occurs after splitting and never crosses a run or missing-data segment boundary.")
    p(doc, "The implemented model contains three causal temporal convolution blocks with 32, 32, and 64 channels at dilations 1, 2, and 4. A one-layer BiLSTM with 64 hidden units per direction processes the encoded history, then temporal attention and a regression head generate the forecast. Bidirectionality is restricted to the observed history window. No future sample is an input to the model. The model is labelled TCN-BiLSTM with temporal attention; it is not labelled MPCFF because no independent feature-fusion module is implemented.")

    h(doc, "VII. EVALUATION PROTOCOL")
    p(doc, "The primary evaluation holds out entire experimental conditions. The allocation is determined before fitting preprocessing and is stratified by TCP variant and traffic class where cell counts permit. An additional run-held-out split can measure interpolation across repetitions, but it must not be presented as condition generalization. Preprocessing parameters, early stopping, and model selection are fit only on training and validation data.")
    compact_table(doc, ["Risk", "Required control"], [
        ["Metadata leakage", "Exclude IDs, timestamps, labels, seeds, schedule fields, requested and achieved rates, UDP counters, attacker count, queue state, and drop counters."],
        ["Window leakage", "Split full runs and conditions before scaling or window creation."],
        ["Serial correlation", "Compute errors per run and bootstrap at the condition level."],
        ["Metric instability", "Use per-run MAE and RMSE as primary metrics; treat R-squared as secondary; do not use MAPE as a primary metric near stalls."],
        ["Seed selection", "Train at least three seeds and report their distribution, not the best result."],
        ["Architecture bias", "Compare against persistence, smoothed-history, standalone TCN, LSTM, BiLSTM, and CNN-BiLSTM variants with the same split."]
    ])
    p(doc, "Attack detection is not inferred from low forecast error. If classification is later studied, labels must be excluded from features, the class definition must be declared before training, and test conditions must remain untouched. Similarly, a throughput forecast is not a mitigation mechanism.")

    h(doc, "VIII. RESULTS STATUS")
    p(doc, "The current empirical result is the audited data-acquisition record: 660 accepted Stage 1 runs, zero rejected runs, and a complete canonical file inventory. This supports reproducible training and analysis within the stated topology. It does not support a numerical accuracy claim until the training pipeline generates predictions and a held-out evaluation table.")
    p(doc, "The final version must populate this section only from versioned outputs: per-run MAE and RMSE; condition-cluster confidence intervals; performance by TCP variant and traffic class; comparisons to each baseline; training-seed variation; and error traces for representative held-out runs. If the hybrid model does not improve the primary metric with uncertainty intervals excluding no difference, the paper must report that result plainly.")
    p(doc, "Direct RTO-event rates, onset versus steady-state summaries, periodic-versus-aperiodic comparisons, and treatment-effect confidence intervals also remain pending analysis. These results should be reported regardless of whether they show repeated timeouts. A clean negative result is scientifically informative and must not be replaced with a stronger narrative.")

    h(doc, "IX. THREATS TO VALIDITY")
    p(doc, "The study uses a single bottleneck topology, one TCP flow, two synchronized UDP attackers, two TCP variants, and a fixed queue. It cannot establish performance for real networks, multiple competing TCP flows, adaptive attackers, other queue-management schemes, or other operating systems. The 50 ms grid supports the forecast input, while the event log remains the evidence source for bursts shorter than one sample interval.")
    p(doc, "Stage 1 fixes the minimum RTO at 500 ms and couples period with burst duration under fixed mean load. It cannot establish RTO scaling or isolate period from burst duration. Because windows from the same run are correlated, pooled window statistics would overstate certainty. The prescribed run- and condition-level analysis is therefore mandatory.")

    h(doc, "X. REPRODUCIBILITY")
    p(doc, "Every reported result must retain the canonical input manifest, SHA-256 hashes, accepted and rejected run IDs, source and configuration revision, ns-3 and Python versions, split manifest, feature allow-list, scaler state, training seed, checkpoint, predictions, and metric code. Synthetic data may be used to test the pipeline but must never contribute to a reported scientific result. Earlier V5 and Docker records are retained for diagnostic history and are not mixed with V6 Stage 1 training or testing.")

    h(doc, "XI. CONCLUSION")
    p(doc, "This manuscript defines a credible basis for LDDoS-aware TCP throughput forecasting: a completed controlled dataset, a model whose implemented architecture is described accurately, and an evaluation protocol designed to resist leakage and overclaiming. The final scientific contribution will depend on the held-out model evaluation and the planned Stage 2 and Stage 3 experiments. Until then, the strongest defensible claim is that the study has produced an auditable Stage 1 foundation for those tests.")

    h(doc, "REFERENCES")
    for ref in [
        "[1] A. Kuzmanovic and E. W. Knightly, “Low-rate TCP-targeted denial of service attacks: The Shrew vs. the Mice and Elephants,” in Proc. ACM SIGCOMM, 2003, doi: 10.1145/863955.863966.",
        "[2] J. Padhye, V. Firoiu, D. Towsley, and J. Kurose, “Modeling TCP throughput: A simple model and its empirical validation,” in Proc. ACM SIGCOMM, 1998, pp. 303–314, doi: 10.1145/285237.285291.",
        "[3] S. Bai, J. Z. Kolter, and V. Koltun, “An empirical evaluation of generic convolutional and recurrent networks for sequence modeling,” arXiv:1803.01271, 2018.",
        "[4] S. Hochreiter and J. Schmidhuber, “Long short-term memory,” Neural Computation, vol. 9, no. 8, pp. 1735–1780, 1997, doi: 10.1162/neco.1997.9.8.1735.",
        "[5] ns-3 Consortium, ns-3.46.1 documentation and source, software documentation used for the experiment implementation."
    ]:
        p(doc, ref)

    for section in doc.sections:
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer.add_run("Research Paper v005 IEEE Draft   ")
        add_field(footer, "PAGE")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
