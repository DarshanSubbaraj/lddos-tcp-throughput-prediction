from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


HERE = Path(__file__).resolve().parent
OUT = HERE / "LDDoS Stable IEEE Journal Paper.docx"


def set_columns(section, count=2, space_twips=300):
    sect_pr = section._sectPr
    cols = sect_pr.first_child_found_in("w:cols")
    if cols is None:
        cols = OxmlElement("w:cols")
        sect_pr.append(cols)
    cols.set(qn("w:num"), str(count))
    cols.set(qn("w:space"), str(space_twips))


def set_cell_margins(cell, top=50, start=65, bottom=50, end=65):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def shade_cell(cell, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def set_cell_border(cell, color="808080", size="8"):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), size)
        node.set(qn("w:color"), color)
        borders.append(node)


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_keep_with_next(paragraph, enabled=True):
    paragraph.paragraph_format.keep_with_next = enabled


def set_keep_together(paragraph, enabled=True):
    paragraph.paragraph_format.keep_together = enabled


def add_field(paragraph, instruction):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, text, end])


def paragraph(doc, text, *, lead=None, italic=False, center=False, first_line=True, size=10.0):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
    para.paragraph_format.line_spacing = 1.0
    para.paragraph_format.space_after = Pt(3.2)
    if first_line and not center:
        para.paragraph_format.first_line_indent = Inches(0.16)
    if lead and text.startswith(lead):
        r = para.add_run(lead)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r = para.add_run(text[len(lead):])
    else:
        r = para.add_run(text)
    r.italic = italic
    r.font.name = "Times New Roman"
    r.font.size = Pt(size)
    return para


def heading(doc, text, level=1):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER if level == 1 else WD_ALIGN_PARAGRAPH.LEFT
    para.paragraph_format.space_before = Pt(7 if level == 1 else 4)
    para.paragraph_format.space_after = Pt(2)
    para.paragraph_format.keep_with_next = True
    run = para.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(9.5 if level == 1 else 9.25)
    run.bold = True
    if level == 2:
        run.italic = True
    return para


def bullet(doc, text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    para.paragraph_format.left_indent = Inches(0.16)
    para.paragraph_format.first_line_indent = Inches(-0.12)
    para.paragraph_format.space_after = Pt(1.5)
    para.paragraph_format.line_spacing = 1.0
    r = para.add_run("• ")
    r.font.name = "Times New Roman"
    r.font.size = Pt(9.5)
    r = para.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(9.5)
    return para


def table(doc, headers, rows, widths=None):
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = True
    set_repeat_table_header(tbl.rows[0])
    for i, header in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.text = ""
        set_cell_margins(cell)
        shade_cell(cell, "D9E2F3")
        set_cell_border(cell, "666666", "6")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(str(header))
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(7.3)
    for ri, row in enumerate(rows):
        cells = tbl.add_row().cells
        for i, value in enumerate(row):
            cell = cells[i]
            cell.text = ""
            set_cell_margins(cell)
            set_cell_border(cell, "999999", "4")
            if ri % 2:
                shade_cell(cell, "F4F6F8")
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(value))
            r.font.name = "Times New Roman"
            r.font.size = Pt(7.1)
    if widths:
        for row in tbl.rows:
            for cell, width in zip(row.cells, widths):
                cell.width = Inches(width)
    return tbl


def caption(doc, text, before=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(1 if before else 2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = before
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(7.5)
    r.bold = before
    return p


def figure_placeholder(doc, number, title, content, height=1.30):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tr_pr = tbl.rows[0]._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)
    cell = tbl.cell(0, 0)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    cell.height = Inches(height)
    set_cell_border(cell, "777777", "8")
    shade_cell(cell, "F2F2F2")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(5)
    r = p.add_run(f"FIGURE {number} PLACEHOLDER")
    r.bold = True
    r.font.name = "Arial"
    r.font.size = Pt(9)
    p2 = cell.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_before = Pt(2)
    p2.paragraph_format.space_after = Pt(8)
    p2.paragraph_format.keep_with_next = True
    r = p2.add_run(content)
    r.font.name = "Arial"
    r.font.size = Pt(7.5)
    r.font.color.rgb = RGBColor(70, 70, 70)
    caption(doc, f"Fig. {number}. {title}")


def equation(doc, expression, number):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    left, right = tbl.rows[0].cells
    left.width = Inches(2.65)
    right.width = Inches(0.35)
    for cell in (left, right):
        cell.text = ""
        set_cell_margins(cell, top=15, start=10, bottom=15, end=10)
    p = left.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(expression)
    r.font.name = "Cambria Math"
    r.font.size = Pt(9.5)
    p = right.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run(f"({number})")
    r.font.name = "Times New Roman"
    r.font.size = Pt(8.5)
    return tbl


def add_reference(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.16)
    p.paragraph_format.first_line_indent = Inches(-0.16)
    p.paragraph_format.space_after = Pt(0.8)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(7.2)


def build():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11)
    sec.top_margin = Inches(0.66)
    sec.bottom_margin = Inches(0.62)
    sec.left_margin = Inches(0.68)
    sec.right_margin = Inches(0.68)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10.0)
    normal.font.color.rgb = RGBColor(0, 0, 0)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(5)
    title.paragraph_format.keep_with_next = True
    r = title.add_run("LDDoS-Aware TCP Throughput Forecasting Using a Hybrid TCN–BiLSTM Framework With Multi-Parameter Congestion Feature Fusion")
    r.font.name = "Times New Roman"
    r.font.size = Pt(18)
    r.bold = True

    author = doc.add_paragraph()
    author.alignment = WD_ALIGN_PARAGRAPH.CENTER
    author.paragraph_format.space_after = Pt(7)
    author.paragraph_format.keep_with_next = True
    r = author.add_run("S. Darshan\nVellore Institute of Technology Chennai")
    r.font.name = "Times New Roman"
    r.font.size = Pt(10)

    abstract = (
        "Abstract—Low-rate distributed denial-of-service traffic can impose recurrent congestion while maintaining a moderate average offered load, making short-horizon transport performance difficult to anticipate from rate alone. This article studies TCP receiver-goodput forecasting under controlled periodic UDP interference and asks whether endpoint-observable congestion history can support accurate prediction without exposing the model to attack schedules, traffic labels, simulator-only queue state, or future events. The corpus contains 1,660 accepted ns-3 runs organized into 166 experimental conditions with ten repetitions per condition. It covers TcpNewReno and TcpCubic, benign and equal-mean constant controls, periodic schedules, matched aperiodic schedules, independent variation of period, burst duration, and peak rate, and minimum retransmission-timeout settings of 200, 500, and 1000 ms. A 64-sample history of congestion window, round-trip time, round-trip-time variation, interval retransmissions, and past goodput is used to forecast the individual receiver-goodput sample 0.5 s ahead. The proposed regressor combines causal dilated temporal convolutions with a bidirectional LSTM applied only to the completed observation window; temporal attention is evaluated as an ablation rather than assumed beneficial. Full experimental conditions are separated before scaling and window construction. Baselines, component ablations, cross-phase transfer tests, five training seeds, per-run metrics, equal condition weighting, condition bootstrap intervals, paired randomization tests, and multiplicity correction define the evaluation. The design supports bounded claims about forecasting in the represented simulation domain; it does not by itself establish attack detection, prevention, retransmission-timeout causality, or real-network validity. Final numerical result fields are reserved for outputs produced by the locked statistical-analysis pipeline."
    )
    paragraph(doc, abstract, lead="Abstract—", first_line=False, size=8.8)
    paragraph(
        doc,
        "Index Terms—Bidirectional long short-term memory, low-rate distributed denial of service, network performance prediction, ns-3, TCP congestion control, temporal convolutional network, time-series forecasting.",
        lead="Index Terms—",
        first_line=False,
        size=8.8,
    )

    body = doc.add_section(WD_SECTION.CONTINUOUS)
    body.top_margin = Inches(0.66)
    body.bottom_margin = Inches(0.62)
    body.left_margin = Inches(0.68)
    body.right_margin = Inches(0.68)
    set_columns(body, 2, 300)

    heading(doc, "I. INTRODUCTION")
    paragraph(doc, "Low-rate TCP-targeted interference differs from conventional flooding because a source can concentrate traffic into short bursts while keeping its long-run average rate modest. When bursts coincide with vulnerable transport states, packet loss, queuing delay, retransmission, and congestion-window contraction can persist beyond the burst itself. The classic Shrew attack demonstrated how periodic traffic may exploit TCP recovery dynamics [1]. That mechanism is influential but conditional: its manifestation depends on the bottleneck, queue, round-trip time, retransmission timer, burst shape, competing traffic, and congestion-control implementation. A sound modern study must therefore avoid treating every periodic throughput reduction as timer lock-up or every low average rate as evidence of stealth.")
    paragraph(doc, "This work addresses a narrower and operationally useful problem: short-horizon prediction of legitimate TCP receiver goodput during controlled interference. Forecasting asks what throughput will be observed after a fixed horizon, given only measurements already available at the prediction cutoff. It is distinct from classifying an attack, inferring an attacker’s parameters, proving a causal transport mechanism, or choosing a mitigation action. This separation is essential because a predictor may be useful even when several mechanisms produce similar congestion signatures, while an accurate classifier may still be a poor quantitative forecaster.")
    paragraph(doc, "The primary task uses a 3.2 s historical window sampled every 50 ms and predicts the individual 50 ms receiver-goodput observation ending 0.5 s after the final input sample. Five endpoint-observable channels summarize recent transport state: congestion-window size, smoothed round-trip time, round-trip-time variation, interval retransmissions, and goodput history. The architecture applies causal temporal convolution to extract multi-scale local dynamics, then a bidirectional LSTM to model interactions across the completed history. Bidirectionality never crosses the prediction cutoff. An optional temporal-attention readout is tested empirically; it is not built into the paper’s novelty claim.")
    paragraph(doc, "The experimental corpus is deliberately broader than a single period-versus-control comparison. Three complementary phases provide equal-mean controls, matched aperiodic schedules, independent variation of period and burst duration, and transport-timer transfer. The complete design contains 166 conditions and 1,660 accepted runs, with ten repetitions per condition and unique run seeds. Whole conditions, not individual time samples, form the primary train, validation, and test units. This policy prevents the model from seeing nearly identical windows from the same parameter cell on both sides of the test boundary.")
    paragraph(doc, "The article makes four contributions:", first_line=False)
    bullet(doc, "A controlled, auditable simulation corpus that distinguishes average competing load, burstiness, strict periodicity, burst geometry, and minimum retransmission-timeout setting.")
    bullet(doc, "A leakage-resistant forecasting formulation that excludes traffic labels and schedule metadata, constructs windows only after grouped partitioning, and limits all recurrent processing to observed history.")
    bullet(doc, "A complete comparison protocol spanning causal and recurrent baselines, component ablations, cross-phase transfer, five training seeds, and a shuffled-label diagnostic.")
    bullet(doc, "An inference plan that aggregates window errors within runs, weights experimental conditions equally, quantifies condition uncertainty, and keeps forecasting evidence separate from transport-mechanism evidence.")
    paragraph(doc, "The remaining sections establish the transport background, formulate the prediction task, describe the simulator and corpus, specify the model and training protocol, define the statistical analysis, reserve structured locations for final results, and delimit the claims that the completed study can support.")

    heading(doc, "II. BACKGROUND AND RELATED WORK")
    heading(doc, "A. Low-Rate Periodic Interference and TCP", 2)
    paragraph(doc, "TCP adjusts its sending behavior in response to acknowledgments, loss, and timer events. Standard congestion-control behavior includes slow start, congestion avoidance, fast retransmit, and fast recovery [2], while retransmission timers are governed by a smoothed round-trip-time estimate, variation, a minimum clock granularity, and exponential backoff [3]. NewReno and CUBIC differ in congestion-window evolution, so identical cross traffic need not produce identical recovery trajectories [4]. These protocol differences motivate stratified reporting rather than a single pooled score.")
    paragraph(doc, "Kuzmanovic and Knightly showed that short periodic bursts can repeatedly disturb TCP at a low average rate [1]. Subsequent literature has investigated detection and characterization of low-rate denial-of-service traffic, often using spectral, entropy, wavelet, or learning-based classifiers. Those studies motivate careful control selection, but classification performance on a particular dataset does not establish forecast accuracy. The present task instead estimates a continuous future endpoint outcome, and its hardest controls are not merely benign traces but equal-mean constant and matched aperiodic traffic that can induce similar aggregate load.")
    heading(doc, "B. Throughput Modeling and Temporal Forecasting", 2)
    paragraph(doc, "Analytical TCP models relate long-run throughput to loss probability, round-trip time, and timeout behavior [5]. Their assumptions are valuable for mechanism reasoning, but short-horizon goodput in a burst-driven queue is nonstationary and history-dependent. A data-driven predictor can complement analytical models by learning transient relationships among congestion window, delay, variability, retransmissions, and recent delivery. The predictor must nevertheless be evaluated outside the experimental conditions used for fitting; otherwise, high accuracy may reflect interpolation among near-duplicate trajectories rather than robust temporal learning.")
    paragraph(doc, "Temporal convolutional networks use causal convolutions and dilation to cover a long receptive field without accessing future samples [7]. LSTM units preserve information through gated state transitions [8], and bidirectional recurrent networks summarize a completed sequence from both temporal directions [9]. Attention mechanisms compute a data-dependent combination of encoded time steps [10]. None of these components is intrinsically superior for the present data. The empirical question is whether the hybrid improves condition-balanced forecast error after controlling access to data, tuning budget, seed count, and early stopping.")
    heading(doc, "C. Research Gap", 2)
    paragraph(doc, "Three gaps motivate this study. First, many LDDoS studies optimize attack recognition rather than quantitative throughput prediction. Second, randomly splitting highly overlapping windows can cause severe leakage because neighboring windows share both measurements and experimental context. Third, architecture papers frequently report pooled sample metrics even though the meaningful independent units are runs and conditions. This article closes those methodological gaps with endpoint-only inputs, whole-condition partitioning, per-run evaluation, and condition-level inference. The novelty is therefore the integrated experimental and evaluative protocol, not a claim that concatenating TCN and BiLSTM layers is itself unprecedented.")
    caption(doc, "TABLE I\nPOSITIONING RELATIVE TO COMMON STUDY TYPES", before=True)
    table(doc, ["Study type", "Typical target", "Common evidence", "This study’s distinction"], [
        ["LDDoS detection", "Traffic class", "Accuracy, F1, ROC", "Continuous future goodput; no attack label as input"],
        ["TCP analytical model", "Long-run throughput", "Closed-form assumptions", "Transient multivariate endpoint history"],
        ["Traffic forecasting", "Aggregate traffic volume", "Random or chronological split", "Condition-held-out legitimate-flow goodput"],
        ["Mechanism experiment", "Loss/RTO response", "Controlled contrasts", "Kept separate from neural forecast evidence"],
        ["Mitigation study", "Post-action utility", "Closed-loop intervention", "Explicitly outside the implemented scope"],
    ])
    paragraph(doc, "The table clarifies why headline scores from adjacent literatures are not directly comparable. A classifier can exploit traffic-generation artifacts unavailable to an endpoint forecaster; an aggregate traffic predictor may average away the collapses of interest; and an analytical throughput equation generally targets a different time scale. Related work is therefore compared by question, information set, split unit, and outcome definition before numerical performance is discussed.")
    heading(doc, "D. Sequence-Model Evaluation in Network Data", 2)
    paragraph(doc, "Network traces combine temporal autocorrelation with hierarchical structure: samples belong to windows, windows to runs, and runs to parameter conditions. Standard random cross-validation assumes exchangeability that is implausible at the window level [15]. Even a chronological split can leak condition identity when repeated simulations share configuration and deterministic dynamics. Grouped condition holdout is consequently a scientific choice rather than a mere software option. It asks whether a learned mapping applies to parameter cells not used in development while retaining enough coverage for model fitting.")
    paragraph(doc, "A second evaluation issue is target imbalance over time. Stable high-goodput periods produce many easy windows, whereas attack onset, collapse, and recovery may occupy fewer samples. Treatment-only reporting and traffic-stratified summaries prevent the easy regime from concealing failures. The study does not rebalance test data or threshold errors after inspection; it presents natural held-out prevalence together with subgroup counts.")

    heading(doc, "III. PROBLEM FORMULATION AND RESEARCH QUESTIONS")
    heading(doc, "A. Forecasting Task", 2)
    paragraph(doc, "Let x_t ∈ R⁵ denote the endpoint-observable vector at sample t and y_t the legitimate receiver-goodput sample in megabits per second. With history length L = 64 and horizon H = 10, the predictor receives only samples ending at t and estimates the target ending H samples later. At a 50 ms sampling interval, L spans 3.2 s and H represents 0.5 s. The target is a single future sample, not the mean of the next 0.5 s. This distinction is retained in every table and caption because averaging the future interval would define a different problem.")
    equation(doc, "ŷₜ₊ᴴ = fθ([xₜ₋ᴸ₊₁, …, xₜ]),     L = 64, H = 10", 1)
    paragraph(doc, "A valid window remains within one parent run and within a continuous observed segment. It never crosses from one run to another, never borrows a future input, and is created only after the parent condition has been assigned to a partition. Timestamps, run identifiers, seeds, traffic categories, attack periods, burst flags, requested and achieved attack rates, UDP counters, queue occupancy, and event-log fields are excluded from the primary input tensor.")
    heading(doc, "B. Choice of Resolution and Horizon", 2)
    paragraph(doc, "The 50 ms grid is a compromise between resolving transport transients and keeping measurement noise and corpus size manageable. It is not used to infer the exact duration of bursts shorter than a sample; event logs serve that purpose. A 64-step history covers several nominal periods for much of the grid and includes enough time for congestion-window contraction and partial recovery. The 10-step horizon is long enough to differ materially from one-step interpolation while remaining relevant to near-term performance management.")
    paragraph(doc, "Alternative targets were considered but define different tasks. Forecasting the mean of the next ten samples would reduce variance and may appear easier, whereas predicting every point in a future sequence would require a multistep loss and decisions about recursive versus direct decoding. The chosen scalar target gives an unambiguous timestamp and supports simple, reproducible baselines. Future work may compare horizon-specific models and probabilistic sequence forecasts without retroactively changing this primary endpoint.")
    heading(doc, "C. Operational Meaning of Feature Fusion", 2)
    paragraph(doc, "Multi-parameter congestion feature fusion means that the five synchronized endpoint channels are standardized with training-only parameters and jointly encoded by the temporal network. Congestion window represents sender permission to transmit; RTT and RTT variation summarize delay and uncertainty; interval retransmissions mark recent recovery pressure; and past goodput provides an autoregressive delivery signal. Fusion does not mean that hidden simulator state or attack metadata is appended to the features. A dedicated no-throughput-history ablation tests whether performance persists when the strongest autoregressive channel is removed.")
    heading(doc, "D. Research Questions", 2)
    paragraph(doc, "RQ1—Predictive utility: How accurately can models using only observed TCP congestion history forecast receiver goodput 0.5 s ahead for completely held-out experimental conditions? RQ2—Architectural value: Does the TCN–BiLSTM reduce condition-balanced MAE relative to persistence, moving-average, ridge, CNN, LSTM, BiLSTM, TCN, and CNN–BiLSTM alternatives under an identical evaluation budget? RQ3—Attention: Does temporal attention improve the plain TCN–BiLSTM, or is it an unnecessary component? RQ4—Transfer: How well do models trained on the equal-mean design transfer to the factorial burst-geometry phase, and how well do models trained on the first two phases transfer to unseen minimum-RTO regimes? RQ5—Feature dependence: How much accuracy is lost when past throughput is withheld? RQ6—Heterogeneity: How do errors vary by TCP variant, traffic family, experimental phase, peak rate, period ratio, and minimum RTO?")
    paragraph(doc, "The primary hypothesis family concerns paired model-error differences on shared held-out conditions. Transport-mechanism hypotheses use direct simulator event evidence and are analyzed separately. A predictive win cannot validate RTO causality, and an RTO finding cannot validate the predictor.")
    heading(doc, "E. Claim-to-Evidence Map", 2)
    paragraph(doc, "A central design principle is that every claim must identify its evidence source, independent unit, and falsifying outcome. The model comparison uses saved predictions on held-out conditions; the feature claim uses a paired ablation on the same split; transfer claims use untouched phases; and transport claims use run-level event and goodput summaries. A claim is weakened, not strengthened, when its prescribed comparison is null or adverse. That outcome remains in the paper rather than being replaced by a post hoc metric or subgroup.")
    caption(doc, "TABLE II\nCLAIM-TO-EVIDENCE REQUIREMENTS", before=True)
    table(doc, ["Claim", "Evidence", "Independent unit", "Disallowed shortcut"], [
        ["Forecast accuracy", "Held-out predictions", "Condition", "Training/validation score"],
        ["Hybrid value", "Paired model errors", "Shared test condition", "Best single seed"],
        ["Attention value", "Plain vs attention hybrid", "Shared test condition", "Weight visualization"],
        ["Feature dependence", "Same-split ablation", "Shared test condition", "Univariate correlation"],
        ["RTO mechanism", "Direct expiry events + controls", "Run/condition", "CA state proxy"],
        ["Prevention", "Closed-loop intervention", "Independent run", "Forecast accuracy alone"],
    ])
    paragraph(doc, "This map also governs wording. “Associated with” is used for observational feature relationships, “improved forecast error” for paired predictive comparisons, and “caused” only for contrasts whose manipulation and controls identify the mechanism within the represented simulator. The paper never substitutes architecture terminology for experimental evidence.")

    heading(doc, "IV. CONTROLLED NETWORK EXPERIMENT")
    heading(doc, "A. Topology and Run Timeline", 2)
    paragraph(doc, "Experiments use ns-3.46.1 with one long-lived TCP flow traversing a single 100 Mbps bottleneck. Access links operate at 1 Gbps with 1 ms propagation delay; the bottleneck contributes 20 ms delay and uses a 300-packet queue. The TCP maximum segment size is 1,448 bytes. Two UDP sources send 1,400-byte payloads and begin bursts synchronously. TcpNewReno and TcpCubic are evaluated separately. The controlled single-flow topology isolates transport response, but it is not intended to emulate the full diversity of operational networks.")
    paragraph(doc, "Each run contains a 30 s warm-up followed by a 20 s pre-treatment baseline. The treatment onset is displaced by an independent U(0, 10 s) jitter after the baseline boundary and, for burst traffic, a randomized phase within the nominal period. The treatment then lasts exactly 120 s. Canonical observations are recorded every 50 ms; event records retain exact burst and timer timestamps that may occur between sample boundaries. The combination prevents the coarse grid from being misused as the sole source of evidence for sub-50 ms bursts.")
    figure_placeholder(doc, 1, "Experimental topology and run timeline. Replace with the final vector diagram; identify the endpoint-observable feature boundary and the event-only instrumentation boundary.", "One TCP sender → access link → 100 Mb/s bottleneck and 300-packet queue → receiver; two synchronized UDP sources compete at the bottleneck. Timeline: 30 s warm-up, 20 s baseline, U(0,10 s) onset jitter, 120 s treatment.", 1.42)
    heading(doc, "B. Traffic Parameterization", 2)
    paragraph(doc, "Attack intensity is defined on an aggregate payload basis across both UDP sources. Let R̄ be mean competing payload rate, R_p the aggregate burst peak, T the start-to-start period, d the duty cycle, and B the burst duration. For the equal-mean phases, R̄ is fixed at 22.4 Mb/s (2,000 packets/s total) and the burst geometry follows")
    equation(doc, "d = R̄ / Rₚ,          B = T d", 2)
    paragraph(doc, "Peak ratios ρ = R_p/100 Mb/s take values 1.0, 1.25, and 1.5, with an additional 0.896 anchor in the equal-mean phase. The integer packet rates are recorded alongside the nominal ratios. Because B is determined by T and d at fixed mean rate, period, burst duration, and peak cannot be interpreted as mutually independent in the equal-mean grid. The second phase therefore varies these factors separately and permits the mean load to change, while providing a constant control at each resulting mean.")
    paragraph(doc, "Matched aperiodic schedules retain nominal burst length, peak, and mean but draw independent start-to-start intervals from U(0.5T, 1.5T). Their first start is randomized from the corresponding stream, both UDP sources remain synchronized, and treatment-end truncation is retained and logged. These conditions distinguish regular timing from generic burstiness without claiming that they reproduce all possible nonperiodic cross traffic.")
    figure_placeholder(doc, 2, "Traffic patterns and three-phase experimental design. Show benign, constant, periodic, and matched aperiodic schedules on a common rate axis, followed by the factors contributed by each phase.", "Panel A: rate-versus-time schematics. Panel B: Phase I equal-mean grid and aperiodic twins; Phase II period × burst duration × peak factorial cells with matched controls; Phase III minimum-RTO transfer grids.", 1.42)
    heading(doc, "C. Three Complementary Experimental Phases", 2)
    caption(doc, "TABLE III\nEXPERIMENTAL CORPUS", before=True)
    table(doc, ["Phase", "Scientific purpose", "Cells", "Runs"], [
        ["I", "Equal-mean periodic grid, matched aperiodic schedules, benign and constant controls, anchor", "66", "660"],
        ["II", "Separate period, burst duration, and peak effects; matched constant controls at each mean", "36", "360"],
        ["III", "Transfer across 200 and 1000 ms minimum RTO settings; ratio grids and controls", "64", "640"],
        ["Total", "Three complementary scopes; ten repetitions per cell", "166", "1,660"],
    ])
    paragraph(doc, "Phase I fixes the minimum RTO at 500 ms. For each TCP variant it contains benign and 22.4 Mb/s constant controls, the anchor schedule, 21 periodic combinations from three peak ratios and seven T/minRTO ratios, and nine matched aperiodic twins. The ratio grid is {0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0}; at 500 ms this corresponds to periods from 125 to 1000 ms.")
    paragraph(doc, "Phase II retains the 500 ms timer but crosses T ∈ {250, 500, 1000} ms, B ∈ {40, 80, 160} ms, and ρ ∈ {1.0, 1.5}, removing combinations whose mean exceeds 30 Mb/s. The retained periodic cells produce means of approximately 4, 8, and 16 Mb/s at ρ = 1.0 and 6, 12, and 24 Mb/s at ρ = 1.5. Each periodic cell is linked to a constant control at the closest integer-packet mean. This phase is the appropriate evidence source for separating period from burst duration and peak.")
    paragraph(doc, "Phase III tests whether the timing profile changes with the configured minimum RTO. The 200 ms grid uses periods 50–400 ms; the 1000 ms grid uses periods 250–2000 ms. Both include ρ = 1.0 and 1.5 plus benign and equal-mean constant controls for each TCP variant. The design can distinguish scaling with T/minRTO from a profile that remains at a fixed absolute period, but it still represents one topology and one queue configuration.")
    heading(doc, "D. Randomization, Replication, and Instrumentation", 2)
    paragraph(doc, "Each run has a unique primary seed and separate random-number streams for TCP start, burst phase, treatment onset, and aperiodic gaps. Ten repetitions are retained per condition even when a control is nearly deterministic; identical or near-identical traces are reported rather than removed. Repetition labels are not treated as independent window-level samples. Instrumentation records canonical time-series fields, per-run summaries, burst start and end events, sent/received/drop accounting, congestion-state changes, and direct retransmission-timeout expiries.")
    paragraph(doc, "Precollection gates verify six properties: regression to reference control behavior, agreement between scheduled and observed burst timing, zero packet-accounting residual, effective randomization, reconciliation between event and sampled records, and feasibility of observing the intended transport stress. Gate runs remain outside the 1,660-run corpus. Structural acceptance is independent of whether a run exhibits high or low goodput, repeated timeouts, or a preferred treatment direction.")
    heading(doc, "E. Outcome Definitions", 2)
    paragraph(doc, "Forecasting outcomes and transport outcomes are intentionally distinct. Forecast accuracy is computed from the future individual receiver-goodput sample. Mechanism analyses use whole-treatment or nonoverlapping longer-window goodput, direct RTO expiries, time from burst onset to expiry, congestion-window collapse to one MSS, retransmission rate, and stall fraction. A 250 ms window below 1 Mb/s may identify a stall, but 250 ms windows are not used as stable rate estimators.")
    paragraph(doc, "For a treatment run, excess goodput loss compares the matched constant control at the same TCP variant, timer setting, and mean competing load with the periodic condition. If Ḡconst and Ḡperiodic denote steady-state treatment means, then")
    equation(doc, "ΔG = Ḡconst − Ḡperiodic", 9)
    paragraph(doc, "Positive ΔG indicates degradation beyond the average-load control. Periodic-versus-aperiodic differences assess regular timing beyond matched burst burden. Direct RTO rates are normalized by observed steady-state bursts where appropriate, and onset and steady state are reported separately. Degenerate low-goodput runs are scientifically meaningful and are not excluded unless they fail a structural acceptance rule.")

    heading(doc, "V. DATASET CONSTRUCTION AND INTEGRITY")
    heading(doc, "A. Canonical Records and Evidence Layers", 2)
    paragraph(doc, "The simulator emits three linked evidence layers. The canonical CSV contains uniformly sampled observations for forecasting. A summary record stores configuration and run-level totals. An event CSV preserves asynchronous events such as actual burst boundaries and direct RTO expiries. Run identifiers connect all three layers to the frozen run matrix. Event records are audit and mechanism evidence; they are not supplied to the forecasting model.")
    paragraph(doc, "The primary feature allow-list contains cwnd_bytes, rtt_ms, rttvar_ms, retransmits_delta, and throughput_mbps. Receiver goodput is defined from acknowledged legitimate bytes over the 50 ms interval. Values may exceed link capacity in a short receiver window because delivery is bursty and interval boundaries are discrete; such samples are not reinterpreted as physical link-rate estimates. Whole-treatment or longer nonoverlapping windows are used when estimating average rates for mechanism analysis.")
    caption(doc, "TABLE IV\nDATA FIELDS AND ANALYTIC ROLES", before=True)
    table(doc, ["Field group", "Examples", "Forecast role"], [
        ["Endpoint history", "cwnd, RTT, RTT variation, retransmissions, past goodput", "Primary inputs"],
        ["Forecast target", "future receiver goodput", "Label only"],
        ["Experimental metadata", "condition, traffic pattern, period, peak, minimum RTO", "Grouping/stratification only"],
        ["Simulator evidence", "queue drops, UDP counts, burst events, RTO events", "Integrity/mechanism only"],
        ["Identity/randomization", "run ID, repetition, seeds, stream assignments", "Audit only"],
    ])
    heading(doc, "B. Structural Acceptance", 2)
    paragraph(doc, "A run is accepted only if its identity and seed match the run matrix, timestamps are monotonic at the declared cadence, required columns and types are present, treatment coverage is consistent with the traffic family, burst observations reconcile with event evidence, and packet-accounting residuals are zero. Benign controls contain no attack-active samples but still contribute the nominal 120 s evaluation interval determined from timestamps. This distinction prevents benign runs from being rejected merely because they contain no attack flag.")
    paragraph(doc, "The complete corpus contains 660, 360, and 640 accepted runs in Phases I, II, and III, respectively. Any future regeneration must produce a new immutable batch and audit record rather than overwriting these files. Data repair, relabeling, or imputation that changes scientific evidence is prohibited inside the training notebook. The preprocessing stage may standardize numeric inputs and discard windows without a valid future target, but it cannot invent simulator observations.")
    heading(doc, "C. Duplicate and Dependence Diagnostics", 2)
    paragraph(doc, "Every run seed is unique, yet deterministic controls may yield identical rounded traces because the modeled path contains little stochastic variation. Such equality is a property of the simulator configuration, not proof of file duplication. The audit therefore reports exact file hashes, rounded-trace groups, seed uniqueness, and metadata consistency separately. Scientific uncertainty is not estimated by pretending that millions of overlapping windows are independent; it is anchored to runs and experimental conditions.")
    heading(doc, "D. Provenance and Version Control", 2)
    paragraph(doc, "The run matrix is the authoritative mapping among condition, repetition, seed, and random streams. Canonical combined files retain run_id during concatenation so every row remains traceable to its original run. Evidence files are combined only for transport audit and retain the same identifier; they are not joined to model inputs. Hash manifests detect accidental modification, partial upload, duplicated concatenation headers, and cross-stage mixing.")
    paragraph(doc, "The training corpus is assembled from the three accepted phases only. Gate data, exploratory pilot batches, synthetic pipeline fixtures, and failed runs are stored separately and excluded by explicit allow-list rather than filename intuition. This rule prevents historical diagnostic data from silently entering the final model. The manuscript reports the exact corpus hashes used by the successful preprocessing experiment.")
    paragraph(doc, "A regenerated stage is never silently substituted for an accepted stage after results are viewed. If a structural fault is discovered, the affected batch receives a documented invalidation reason, the correction changes the versioned implementation, and all dependent preprocessing, training, analysis, tables, and figures are rerun. This provides an auditable boundary between error correction and outcome-driven regeneration.")
    figure_placeholder(doc, 3, "Dataset construction, audit, and leakage-safe partitioning. Replace with the final vector workflow and show where immutable evidence ends and model development begins.", "Run matrix → ns-3 simulation → canonical CSV + summary + event evidence → structural audit → whole-condition split → training-only scaling → within-run windows → saved tensors and split manifest.", 1.36)

    heading(doc, "VI. LEAKAGE-SAFE PREPROCESSING")
    heading(doc, "A. Grouped Partitions", 2)
    paragraph(doc, "The primary pooled protocol assigns complete condition identifiers to training, validation, and test partitions with fixed seed 42, preserving broad coverage of phase, TCP variant, minimum RTO, and traffic family where cell counts permit. The resulting split contains 1,180 training, 240 validation, and 240 test runs. All ten repetitions of a condition remain together. This is stricter than splitting by run and substantially stricter than splitting by window.")
    paragraph(doc, "Two transfer protocols evaluate extrapolation across experimental scope. In the first, Phase I is used for development and Phase II is held out, testing transfer from equal-mean coupled burst geometry to independently varied period and burst duration. In the second, Phases I and II are used for development and Phase III is held out, testing transfer to minimum-RTO settings not represented in the main training design. The transfer sets are not used to select hyperparameters.")
    heading(doc, "B. Scaling and Window Construction", 2)
    paragraph(doc, "Feature location and scale parameters are fitted on training observations only and serialized with the experiment. The same transformation is applied unchanged to validation and test records. Windows are then generated independently within each run. The target scaler, if used, is likewise fitted on training data and inverted before reporting Mbps. Missing or nonfinite values cause an explicit diagnostic; silent forward filling across treatment boundaries is not permitted.")
    paragraph(doc, "The history windows overlap because this maximizes temporal coverage, but predictions are collapsed to run-level errors before inference. The notebook records the parent run, condition, phase, target timestamp, and treatment-period flag for each generated example in a sidecar index that is never presented as a model input. This index makes it possible to verify grouping and to reproduce treatment-only, pre-treatment, and whole-run summaries.")
    heading(doc, "C. Why Conditions Are the Primary Split Unit", 2)
    paragraph(doc, "A run-held-out split would ensure that no exact trajectory appears in more than one partition, but repeated runs from the same condition still share TCP variant, traffic family, rates, timing, queue configuration, and often highly similar dynamics. Such a split measures interpolation to a new repetition of a known cell. That question is useful for deployment in a fixed environment, but it is weaker than the primary question of performance on an unseen cell. The article may report it as a secondary comparison only when clearly labeled.")
    paragraph(doc, "Condition holdout also reduces the influence of simulator determinism. If benign or constant-control repetitions are identical at the measured precision, distributing those repetitions across partitions would allow memorization of a condition-specific trajectory. Keeping the cell intact makes the test more honest, although no finite grid can guarantee transfer to arbitrary parameters. Cross-phase protocols increase the shift further by withholding an entire experimental design family.")
    heading(doc, "D. Leakage Audit", 2)
    paragraph(doc, "Four automated checks precede fitting: no run or condition appears in more than one partition; scaler statistics are calculated only from training rows; every target timestamp is later than its last input timestamp by exactly ten samples; and the tensor channels match the declared allow-list in declared order. A shuffled-label or shuffled-target diagnostic is run in a separate clean result directory. Performance near a meaningful model after permutation would indicate leakage or a defective diagnostic and would block interpretation.")

    heading(doc, "VII. HYBRID TCN–BiLSTM FORECASTER")
    heading(doc, "A. Causal Temporal Convolution", 2)
    paragraph(doc, "The temporal encoder uses three causal residual blocks with channel widths 32, 32, and 64 and dilations 1, 2, and 4. Left padding ensures that the encoded state at a historical index depends only on that index and earlier observations. Residual paths preserve lower-level signals and improve optimization. For encoded sequence z and dilation d, a causal convolutional activation has the form")
    equation(doc, "zₜ⁽ˡ⁾ = σ( b⁽ˡ⁾ + Σₖ Wₖ⁽ˡ⁾ zₜ₋dₗk⁽ˡ⁻¹⁾ )", 3)
    paragraph(doc, "where σ includes the block nonlinearity and regularization. The dilation schedule expands the effective receptive field without requiring a kernel as wide as the entire history. Causality here concerns the observation window; the network still forecasts beyond its final encoded step.")
    heading(doc, "B. Bidirectional Recurrent Encoding", 2)
    paragraph(doc, "A one-layer BiLSTM with 64 hidden units per direction consumes the completed TCN sequence. The forward state summarizes earlier-to-later dependencies, while the backward state summarizes later-to-earlier relationships entirely within the observed 3.2 s history. Their concatenation is")
    equation(doc, "hₜ = [ h⃗ₜ ; h⃖ₜ ],     t ∈ {t−L+1, …, t}", 4)
    paragraph(doc, "This use of bidirectionality does not reveal the future forecast target. It allows an early event in the history to be represented in the context of later observations that are already known at prediction time. A standalone LSTM and standalone BiLSTM determine whether directionality adds value without the convolutional front end.")
    heading(doc, "C. Readout and Attention Ablation", 2)
    paragraph(doc, "The plain hybrid reads the final recurrent representation. The attention variant computes a scalar compatibility score e_i for every observed state, normalizes scores across the history, and forms context c as a convex combination. A regression head maps the selected representation to one goodput value.")
    equation(doc, "αᵢ = exp(eᵢ) / Σⱼ exp(eⱼ),        c = Σᵢ αᵢ hᵢ", 5)
    paragraph(doc, "Attention is evaluated as a component ablation, not treated as an automatic improvement. If its paired MAE difference is negligible or unfavorable, the plain hybrid remains the primary parsimonious model. Attention weights are not interpreted as causal explanations of congestion events.")
    figure_placeholder(doc, 4, "Forecast window and hybrid architecture. Replace with the final model diagram and annotate tensor shapes, causal padding, dilation, observed-history boundary, and 0.5 s forecast horizon.", "Five-channel 64×5 history → standardized input → causal residual TCN blocks (dilations 1,2,4) → one-layer BiLSTM (64 units/direction) → plain or attention readout → scalar goodput forecast at +10 samples.", 1.48)
    heading(doc, "D. Model Scope", 2)
    paragraph(doc, "The architecture is a supervised regressor. It emits neither an attack probability nor a prevention action. Traffic-pattern categories are used only for stratified evaluation. Direct RTO expiries remain event-log outcomes and are never inferred solely from the network’s forecast. These boundaries avoid turning a quantitative performance model into an unsupported security detector.")
    heading(doc, "E. Architectural Alternatives and Parsimony", 2)
    paragraph(doc, "A pure TCN offers parallel computation and a transparent finite receptive field, while recurrent models offer stateful sequence compression. The hybrid is justified only if their combination yields a stable paired benefit. CNN–BiLSTM distinguishes dilation from generic convolutional preprocessing. The attention variant tests adaptive temporal pooling, but adds parameters and interpretive risk. Model selection therefore follows both predictive evidence and parsimony rather than assuming that the longest architecture name is the strongest model.")
    paragraph(doc, "The present design does not use transformers, graph neural networks, or explicit frequency-domain branches. Those models may be appropriate in larger or multi-flow studies, but introducing them would expand tuning degrees of freedom without resolving the more important threats of leakage, dependence, and domain shift. The declared suite is sufficiently diverse to determine whether convolution, recurrence, directionality, dilation, and attention each add value under the same data protocol.")

    heading(doc, "VIII. TRAINING, BASELINES, AND ABLATIONS")
    heading(doc, "A. Optimization", 2)
    paragraph(doc, "Neural models minimize Smooth L1 loss with AdamW optimization [11]. For residual r = ŷ − y and transition parameter β, the loss is quadratic near zero and linear for large errors, limiting the influence of extreme short-window delivery spikes while retaining sensitivity to ordinary deviations:")
    equation(doc, "ℓβ(r) = { r²/(2β), |r|<β ; |r|−β/2, otherwise }", 6)
    paragraph(doc, "Training runs for at most 30 epochs with validation-based early stopping and patience 10. Batch size, learning rate, dropout, channel widths, hidden size, and other settings are recorded in the run configuration. Five fixed training seeds {0,1,2,3,4} quantify optimization variation. No seed is selected because it yields the best test score; all completed seeds contribute to the reported model estimate.")
    heading(doc, "B. Comparison Models", 2)
    caption(doc, "TABLE V\nMODEL SUITE AND SCIENTIFIC ROLE", before=True)
    table(doc, ["Model", "Role in comparison"], [
        ["Persistence", "Tests whether the last observed goodput is sufficient"],
        ["Moving average", "Tests a causal smoothed-history forecast"],
        ["Ridge", "Validation-tuned linear multivariate baseline"],
        ["CNN", "Local convolution without dilation/recurrent memory"],
        ["LSTM / BiLSTM", "Recurrent history encoders without TCN"],
        ["TCN", "Causal dilated convolution without recurrent stage"],
        ["CNN–BiLSTM", "Nondilated convolutional hybrid"],
        ["TCN–BiLSTM", "Primary hybrid without attention"],
        ["TCN–BiLSTM–Attention", "Attention ablation"],
    ])
    paragraph(doc, "All learned models receive the same parent partitions, feature tier, target definition, scaling policy, validation access, maximum epochs, seed set, and metric implementation. Classical baselines are fitted without test feedback. Parameter counts, fitted epochs, wall-clock training time, and inference latency may be reported as secondary efficiency measures, but predictive comparisons remain primary.")
    heading(doc, "C. Feature and Protocol Ablations", 2)
    paragraph(doc, "The no-throughput-history protocol removes throughput_mbps while preserving congestion window, RTT, RTT variation, and retransmissions. It reuses the exact main split manifest, preventing an apparent feature effect from being confounded by different test conditions. Architecture ablations compare TCN, recurrent, hybrid, and attention readouts. Protocol transfer evaluations retain their own development sets and untouched target phases. Any extra exploratory experiment is labeled separately and does not alter the prespecified primary family.")
    heading(doc, "D. Artifact Isolation and Parallel Training", 2)
    paragraph(doc, "Each training worker writes to a unique result directory containing a configuration fingerprint, model source copy, environment inventory, histories, checkpoints, predictions, and per-run metrics. Resume mode is allowed only when the fingerprint matches the existing experiment exactly; an incomplete model-seed pair restarts from its beginning. Parallel accounts never write the same result folder. A deterministic merge checks dataset and split hashes, model identities, seed coverage, duplicate rows, and artifact filenames before producing the consolidated result directory.")
    heading(doc, "E. Hyperparameter Governance and Computational Reporting", 2)
    paragraph(doc, "The architecture family and main evaluation protocols are fixed before test inspection. Hyperparameter choices use training and validation partitions only. If computational constraints prevent a full search, the article reports the fixed configuration and does not imply optimality. Changes motivated by test performance create a new exploratory experiment and do not replace the locked result.")
    caption(doc, "TABLE VI\nTRAINING RECORD REQUIRED FOR EACH NEURAL MODEL", before=True)
    table(doc, ["Item", "Recorded value or artifact"], [
        ["Data identity", "Canonical input hashes and split-manifest hash"],
        ["Architecture", "Layer widths, kernels, dilations, hidden units, dropout, parameter count"],
        ["Optimization", "Loss, optimizer, learning rate, batch size, maximum epochs, patience"],
        ["Randomness", "Training seed, deterministic flags, device and library versions"],
        ["Selection", "Best validation epoch and checkpoint hash"],
        ["Evaluation", "Prediction file, per-run metric file, elapsed time and inference throughput"],
    ])
    paragraph(doc, "Wall-clock time is reported as an implementation characteristic, not as a fair hardware-normalized benchmark when cloud runtimes differ. Peak device memory and inference throughput are measured using a declared batch size. A more complex model is preferred only if its predictive gain is meaningful relative to uncertainty and operational cost.")

    heading(doc, "IX. EVALUATION AND STATISTICAL ANALYSIS")
    heading(doc, "A. Error Metrics", 2)
    paragraph(doc, "The primary metrics are MAE and RMSE in Mbps. For run r with n_r valid targets, they are computed from that run’s forecast errors rather than from a pooled array spanning all runs:")
    equation(doc, "MAEᵣ = (1/nᵣ) Σᵢ |ŷᵣᵢ−yᵣᵢ|,   RMSEᵣ = √[(1/nᵣ) Σᵢ(ŷᵣᵢ−yᵣᵢ)²]", 7)
    paragraph(doc, "Treatment-target forecasts are primary. Pre-treatment and whole-run summaries are reported separately because benign dynamics can otherwise dominate a pooled score. Mean per-run RMSE is explicitly distinguished from a pooled RMSE over all windows. R² may be descriptive but is not a primary metric, and MAPE is avoided because goodput can approach zero.")
    heading(doc, "B. Condition-Balanced Aggregation", 2)
    paragraph(doc, "For model m, run errors are first averaged within experimental condition c and training seed s. Seed-specific condition means are then averaged across the five seeds, after which each held-out condition receives equal weight. If C is the set of test conditions, the reported estimate is")
    equation(doc, "Ēₘ = (1/|C|) Σc∈C [ (1/|S|) Σs∈S (1/nc) Σr∈c Eₘsr ]", 8)
    paragraph(doc, "This estimator prevents conditions that happen to produce more valid windows from dominating the article. Seed standard deviation is reported separately as an optimization-stability descriptor. It is not folded into the condition bootstrap and does not transform five independently trained models into an implicit ensemble.")
    heading(doc, "C. Uncertainty and Paired Tests", 2)
    paragraph(doc, "A percentile bootstrap resamples held-out conditions with replacement and recomputes the equal-condition estimate to obtain a 95% interval [13]. Pairwise model comparisons use condition-level paired differences because models predict the same test conditions. The principal significance test is a two-sided paired sign-flip randomization test; a Wilcoxon signed-rank analysis is a sensitivity check [14]. Holm correction controls the familywise error rate across the declared primary comparisons [12]. Effect estimates and intervals remain more important than a binary rejection label.")
    paragraph(doc, "The statistical notebook refuses incomplete model-seed sets, inconsistent hashes, mixed split manifests, missing prediction files, or duplicated model-seed records. It emits a machine-readable long table, paired contrasts, corrected p-values, condition counts, and provenance hashes. The results-visualization notebook consumes those outputs without recomputing inferential values.")
    figure_placeholder(doc, 5, "Evaluation and statistical-analysis workflow. Replace with the final vector diagram and identify the independent unit at every aggregation step.", "Window errors → per-run MAE/RMSE → run mean within condition and seed → mean across seeds → equal-weight condition estimate → condition bootstrap; shared-condition paired differences → sign-flip test → Holm correction.", 1.38)
    heading(doc, "D. Subgroup and Transfer Analyses", 2)
    paragraph(doc, "Subgroup summaries stratify the primary model by TCP variant, traffic pattern, phase, minimum RTO, peak ratio, and period ratio when sufficient held-out conditions exist. They are descriptive unless included in a declared test family. Cross-phase tables report both absolute error and change relative to the same baselines on the same target phase. A transfer result is not compared directly with the pooled main score because its training domain and test composition differ.")
    heading(doc, "E. Transport-Mechanism Analysis", 2)
    paragraph(doc, "Mechanism analysis uses direct events and whole-treatment summaries rather than model forecasts. Onset is defined as the first 5 s after the realized treatment start; steady state is the remaining interval. RTO expiry counts, backoff sequences, congestion-window collapses, retransmissions, stall fractions, and goodput contrasts are reported by run and condition. Periodic-versus-constant contrasts control average load; periodic-versus-aperiodic contrasts control burst burden and test regularity. Phase II separates period, duration, and peak, while Phase III examines movement of the timing profile across minimum-RTO settings. Forecasting and mechanism test families remain separate.")
    heading(doc, "F. Decision Rules and Sensitivity Analyses", 2)
    paragraph(doc, "The primary model ranking is based on treatment-target MAE. RMSE evaluates large misses and can change the practical interpretation, but it does not replace MAE after results are observed. The declared comparison family includes the primary hybrid against the strongest simple, standalone temporal, and alternative-hybrid baselines, plus the attention ablation. Holm-adjusted p-values and paired effect intervals are shown together.")
    paragraph(doc, "Sensitivity analyses repeat aggregation with median run error, leave-one-condition-out influence checks, and the Wilcoxon signed-rank test. They assess whether the conclusion depends on a few conditions or the sign-flip test. They do not create new primary endpoints. Subgroups with too few conditions for credible uncertainty are shown descriptively or suppressed with the reason stated.")
    paragraph(doc, "The final result audit cross-checks every table against the machine-readable output, verifies that confidence intervals correspond to the displayed estimator, and searches the manuscript for unresolved bracketed fields. Submission is blocked if any figure was generated from a different experiment hash, if a model lacks a declared seed, or if the prose claims a direction inconsistent with the paired table.")

    heading(doc, "X. RESULTS")
    paragraph(doc, "This section is intentionally structured so that all stable prose, definitions, and table shells can be reviewed before the final merged training and statistical outputs are available. Bracketed fields must be populated programmatically from the consolidated artifacts. They must not be estimated from screenshots, copied from partial workers, or filled with synthetic values.")
    heading(doc, "A. Corpus and Split Verification", 2)
    paragraph(doc, "All 1,660 accepted runs are represented in the three canonical stage files and matched to the run matrix. The primary split contains 1,180 training, 240 validation, and 240 test runs. The final analysis must append the exact numbers of valid training, validation, and test windows; the count of held-out conditions; feature-scaler hashes; and any exclusion reason. A zero-exclusion result should still be stated explicitly.")
    caption(doc, "TABLE VII\nPRIMARY HELD-OUT FORECASTING RESULTS", before=True)
    table(doc, ["Model", "MAE, Mb/s", "95% CI", "RMSE, Mb/s", "Seeds"], [
        ["Persistence", "[insert]", "[insert]", "[insert]", "deterministic"],
        ["Moving average", "[insert]", "[insert]", "[insert]", "deterministic"],
        ["Ridge", "[insert]", "[insert]", "[insert]", "deterministic"],
        ["CNN", "[insert]", "[insert]", "[insert]", "5"],
        ["LSTM", "[insert]", "[insert]", "[insert]", "5"],
        ["BiLSTM", "[insert]", "[insert]", "[insert]", "5"],
        ["TCN", "[insert]", "[insert]", "[insert]", "5"],
        ["CNN–BiLSTM", "[insert]", "[insert]", "[insert]", "5"],
        ["TCN–BiLSTM", "[insert]", "[insert]", "[insert]", "5"],
        ["TCN–BiLSTM–Attention", "[insert]", "[insert]", "[insert]", "5"],
    ])
    heading(doc, "B. Main Model Comparison", 2)
    paragraph(doc, "[RESULTS PLACEHOLDER—Replace with the condition-balanced MAE and RMSE ranking, bootstrap intervals, seed variability, and paired differences from the final statistical notebook. State whether the hybrid improves on the strongest nonhybrid baseline and whether attention improves the plain hybrid. Report unfavorable and null comparisons with the same prominence as favorable comparisons.]")
    figure_placeholder(doc, 6, "Condition-balanced main model comparison. Replace with the exported journal figure showing MAE point estimates and 95% condition-bootstrap intervals; retain units and held-out-condition count.", "Final asset: main_model_condition_balanced.pdf / .png. Do not reconstruct values manually from the figure.", 1.48)
    heading(doc, "C. Cross-Phase Generalization", 2)
    caption(doc, "TABLE VIII\nCROSS-PHASE GENERALIZATION", before=True)
    table(doc, ["Protocol", "Model", "MAE, Mb/s", "RMSE, Mb/s", "Conditions"], [
        ["Phase I → Phase II", "[model]", "[insert]", "[insert]", "[insert]"],
        ["Phase I → Phase II", "[strongest baseline]", "[insert]", "[insert]", "[insert]"],
        ["Phases I+II → Phase III", "[model]", "[insert]", "[insert]", "[insert]"],
        ["Phases I+II → Phase III", "[strongest baseline]", "[insert]", "[insert]", "[insert]"],
    ])
    paragraph(doc, "[RESULTS PLACEHOLDER—Describe the error change when burst geometry or minimum-RTO regime is unseen. Distinguish degradation caused by domain shift from differences in target-phase composition. Do not claim generalization beyond the represented simulator factors.]")
    figure_placeholder(doc, 7, "Cross-phase generalization. Replace with the exported comparison for Phase I→II and Phases I+II→III using identical metrics and target-phase baselines.", "Final asset: cross_phase_generalization.pdf / .png. Caption must state development phases and untouched target phase.", 1.46)
    heading(doc, "D. Throughput-History Ablation", 2)
    paragraph(doc, "[RESULTS PLACEHOLDER—Report the paired difference between the full five-feature model and the four-feature no-throughput-history model on the exact same held-out conditions. Explain whether congestion variables alone retain useful predictive information without treating feature ablation as causal attribution.]")
    figure_placeholder(doc, 8, "Throughput-history ablation. Replace with the exported paired full-feature versus no-throughput result and condition-level uncertainty.", "Final asset: throughput_history_ablation.pdf / .png. Display absolute errors and paired change.", 1.40)
    heading(doc, "E. Heterogeneity and Forecast Traces", 2)
    paragraph(doc, "[RESULTS PLACEHOLDER—Summarize performance by TCP variant and traffic family, followed by the most important phase, peak, period-ratio, or timer subgroup. Report the number of conditions behind every subgroup. Discuss representative traces selected deterministically before visual inspection and avoid choosing only visually favorable examples.]")
    figure_placeholder(doc, 9, "Primary-model subgroup performance. Replace with the exported stratified condition-balanced errors and retained sample counts.", "Final asset: primary_model_subgroups.pdf / .png. Required strata: TCP variant, traffic pattern, and phase; optional factors only when supported.", 1.42)
    figure_placeholder(doc, 10, "Deterministically selected held-out forecast traces. Replace with the exported actual-versus-predicted traces for declared traffic categories.", "Final asset: deterministic_forecast_traces.pdf / .png. Identify run ID, condition, phase, TCP variant, horizon, and selection rule in the caption.", 1.54)
    heading(doc, "F. Mechanism Evidence", 2)
    paragraph(doc, "[RESULTS PLACEHOLDER—Report onset and steady-state RTO-expiry incidence, periodic-versus-constant goodput contrasts, periodic-versus-aperiodic contrasts, and Phase II/III factor profiles directly from event and run summaries. State clearly if sustained repeated expiries are absent. Do not infer timer causality from congestion-state proxies or forecast errors.]")

    heading(doc, "XI. DISCUSSION")
    heading(doc, "A. Interpreting Predictive Performance", 2)
    paragraph(doc, "The final discussion should begin with absolute error in relation to the held-out goodput distribution and the forecast horizon, not with a percentage improvement chosen for rhetorical effect. An improvement over persistence indicates that multivariate history contains information beyond the last observation. Improvement over ridge supports nonlinear temporal structure. Improvement over standalone TCN and recurrent baselines supports the hybrid combination under the controlled budget. If the attention variant does not improve paired condition error, the correct conclusion is that attention was unnecessary in this formulation.")
    paragraph(doc, "Good average performance does not guarantee reliable forecasts during severe stalls, onset transients, or particular timer settings. The trace and subgroup figures should therefore identify whether errors concentrate at abrupt collapses, recoveries, or traffic transitions. A large RMSE relative to MAE would indicate sensitivity to a smaller number of substantial misses. Calibration of a point regressor is not claimed unless interval forecasts are added and evaluated explicitly.")
    heading(doc, "B. Feature Dependence and Deployability", 2)
    paragraph(doc, "Past goodput is likely to be a strong autoregressive signal. A small ablation penalty would show that congestion variables retain most of the predictive information; a large penalty would show that the model relies heavily on recent delivery history. Neither outcome invalidates forecasting, but it changes the operational interpretation. All five primary channels are available from endpoint or transport telemetry in the simulation; an actual deployment would still require precise definitions, sampling alignment, missing-data handling, and measurement-overhead evaluation.")
    heading(doc, "C. Generalization Across Experimental Scope", 2)
    paragraph(doc, "Cross-phase performance is a more demanding test than random repetition holdout. Phase II changes the relationship among period, duration, peak, and mean, while Phase III changes the minimum-RTO regime and absolute timing grid. Stable performance would support robustness across the represented parameterization; degradation would reveal sensitivity and motivate broader training. Neither outcome licenses extrapolation to new topologies, traffic mixes, queue disciplines, numbers of flows, or physical networks.")
    heading(doc, "D. Relationship Between Forecasting and LDDoS Mechanisms", 2)
    paragraph(doc, "The phrase LDDoS-aware denotes evaluation under controlled low-rate burst schedules and inclusion of congestion variables that respond to them. It does not mean the model receives an LDDoS label or discovers the attack’s schedule. Mechanism conclusions come from controlled contrasts and direct event logs. Periodic traffic may depress goodput through repeated timer expiry, burst-induced loss that holds the congestion window low, increased delay, or combinations of these processes. The event analysis must determine which mechanisms are supported and may legitimately return a negative result for sustained timer lock-up.")
    heading(doc, "E. Scientific Claim Boundary", 2)
    paragraph(doc, "After final analysis, the strongest defensible statement will have the following form: under the represented ns-3 topology, feature tier, 3.2 s history, 0.5 s horizon, and grouped test protocols, the evaluated model achieved a condition-balanced error distribution and a paired difference relative to declared baselines. Detection would require attack-class labels, threshold selection, false-positive/false-negative analysis, and adversarial tests. Prevention would require a defined intervention and closed-loop comparison. Real-network validity would require external traces or a physical/emulated testbed. Those claims remain outside this article unless new evidence is added.")

    heading(doc, "XII. THREATS TO VALIDITY")
    heading(doc, "A. Internal Validity", 2)
    paragraph(doc, "Potential internal threats include incorrect burst flags, packet-accounting imbalance, inactive randomization streams, mismatch between event and sampled records, and accidental feature leakage. The acquisition gates and preprocessing audits target these risks. Remaining risk arises from simulator implementation assumptions and any unobserved instrumentation defect. Direct event evidence is therefore preferred over proxies, and all accepted batches retain source, configuration, and hash manifests.")
    heading(doc, "B. Construct Validity", 2)
    paragraph(doc, "Receiver goodput is an application-relevant transport outcome, but an individual 50 ms sample is noisy and should not be interpreted as an instantaneous physical link rate. The study forecasts that declared sample because it creates a demanding near-term task. Treatment-level goodput, stalls, RTO expiries, and congestion-window collapse measure different constructs and are analyzed separately. Multi-parameter fusion is limited to the five declared inputs; it is not evidence that every congestion mechanism is measured.")
    heading(doc, "C. Statistical Conclusion Validity", 2)
    paragraph(doc, "Overlapping windows create strong serial dependence, and runs within a condition share parameters. Window-level significance tests would therefore overstate precision. The analysis aggregates within runs and conditions, resamples conditions, and uses paired tests on shared condition units. Ten simulator repetitions do not guarantee ten independent physical-network realizations, especially for deterministic controls. Multiplicity correction applies to the declared primary comparison family; exploratory subgroup findings remain labeled exploratory.")
    heading(doc, "D. External Validity", 2)
    paragraph(doc, "The corpus represents one bottleneck capacity, one queue size and discipline, one long-lived TCP flow, two synchronized UDP sources, two TCP variants, and a finite parameter grid. It does not represent diverse Internet paths, wireless loss, asymmetric routing, application pacing, competing TCP populations, adaptive attackers, encrypted measurement constraints, or implementation-specific operating-system behavior. Simulation offers experimental control, not automatic realism. External validation is a separate research step.")
    heading(doc, "E. Reproducibility Threats", 2)
    paragraph(doc, "Cloud training can be interrupted, executed on different accelerator types, or resumed from partially written folders. Unique worker directories, configuration fingerprints, explicit resume checks, saved source copies, environment inventories, and deterministic merge validation reduce this risk. Exact floating-point equality across hardware is not assumed; the unit of reproducibility is the declared protocol and its tolerance-aware outputs, supported by all intermediate artifacts.")

    heading(doc, "XIII. REPRODUCIBILITY AND ARTIFACT GOVERNANCE")
    paragraph(doc, "A submission-ready artifact should contain the frozen cell and run matrices; simulator source and configuration hashes; accepted/rejected run lists; canonical, summary, and event manifests; gate reports; preprocessing source; feature allow-list; split manifest; scaler states; model source; environment inventory; training configurations; histories and checkpoints; saved predictions; per-run metrics; merged result audit; statistical outputs; figure-selection records; and hashes of every submitted table and figure. Raw data and event evidence are immutable once accepted.")
    paragraph(doc, "The main document should identify software versions, operating environment, sampling interval, window and horizon definitions, random seeds, model count, and all aggregation units. A reproduction should begin from canonical CSVs and the run matrix, not from already prepared tensors, so that data integrity and leakage checks are exercised. Figures and tables should be generated by scripts from machine-readable final outputs. Manual transcription is reserved for prose interpretation and should be checked against the exported values.")
    caption(doc, "TABLE IX\nMINIMUM REPRODUCIBILITY RECORD", before=True)
    table(doc, ["Layer", "Required retained artifacts"], [
        ["Design", "Cell/run matrices, protocol, seeds, factor levels, claim boundaries"],
        ["Simulation", "Source/config hashes, ns-3 version, run states, canonical and event manifests"],
        ["Preprocessing", "Input hashes, feature allow-list, split manifest, scalers, window index"],
        ["Training", "Model source, configs, environment, seeds, histories, checkpoints, predictions"],
        ["Analysis", "Per-run metrics, condition summaries, paired tests, correction family, audit logs"],
        ["Publication", "Generated tables/figures, captions, selection rules, final artifact hashes"],
    ])
    paragraph(doc, "The complete workflow is designed to permit unsuccessful results. A model that fails to beat a baseline, an attention layer that adds no value, a transfer protocol that degrades sharply, or a timer analysis that finds no sustained expiry pattern are all reportable outcomes. Reproducibility is strengthened when the artifact preserves these outcomes rather than silently regenerating or excluding them.")
    heading(doc, "A. Manuscript-Level Verification", 2)
    paragraph(doc, "Before submission, an automated manuscript audit should confirm that every bracketed placeholder has been resolved, every displayed metric matches the final analysis table, and every model name corresponds to a complete five-seed record where required. Captions must state whether uncertainty is across conditions or seeds, whether predictions are seed-specific or averaged only for display, and whether a plot is inferential or descriptive. The abstract and conclusion must be regenerated from the same locked summary rather than edited independently.")
    paragraph(doc, "Citation and terminology checks are equally important. “Throughput” is qualified as receiver goodput when that is the measured quantity; “rate” states its window; “attack” is not used as a ground-truth intent label for benign-looking periodic traffic; and “RTO event” refers only to direct expiry instrumentation. Phase names describe scientific roles and are not software version labels. Internal filenames may remain in the artifact manifest but are not used as scientific concepts in the paper.")
    heading(doc, "B. Minimum Evidence for Release", 2)
    paragraph(doc, "The paper is ready for empirical release only when the main merged training directory, both cross-phase directories, the no-throughput ablation, the statistical notebook, and the visualization notebook complete without audit exceptions. At least one independent reviewer should reproduce headline metrics from saved predictions and verify a sample of run-to-condition mappings. A partial model family or a result recovered only from console output is insufficient.")

    heading(doc, "XIV. IMPLEMENTATION AND OPERATIONAL CONSIDERATIONS")
    heading(doc, "A. Online Forecasting Path", 2)
    paragraph(doc, "At inference time, the endpoint maintains a rolling buffer of the most recent 64 synchronized feature vectors. The archived training scaler transforms this buffer, the model performs one forward pass, and the output is converted to Mbps for the sample ending 0.5 s later. No attack label, period estimate, queue counter, or event log is required. The online pipeline must define how missing telemetry, transport restarts, and changes in sampling cadence invalidate or rebuild the buffer.")
    paragraph(doc, "The operational value of a forecast depends on decision latency and error tolerance. A 0.5 s horizon may support anticipatory telemetry, application adaptation, or a later congestion-management study, but this article does not implement those actions. Any controller must be evaluated end to end because a prediction can change traffic and invalidate the open-loop distribution on which it was trained.")
    heading(doc, "B. Monitoring and Failure Modes", 2)
    paragraph(doc, "A deployed predictor would require input-range monitoring, missingness checks, drift detection, and fallbacks. Congestion-window units, RTT source, retransmission definition, and goodput measurement must match training semantics. Out-of-range timer settings, queue behaviors, or traffic mixtures should trigger an unsupported-domain warning rather than an overconfident estimate. Prediction intervals or conformal calibration are promising extensions but require a separately validated protocol.")
    paragraph(doc, "Common failure modes include lagging abrupt collapses, smoothing rapid recovery, dependence on past throughput, and degraded performance in unseen timer regimes. The final subgroup and trace results should determine which of these are observed. Operational claims should be proportional to worst-case and subgroup behavior, not only the overall mean.")
    heading(doc, "C. Ethical and Security Scope", 2)
    paragraph(doc, "The experiments study defensive measurement and performance prediction in a closed simulator. Publication should provide enough detail for reproduction while avoiding claims that a forecasting model identifies malicious intent. Periodic legitimate applications can resemble attack schedules, and an attack classifier built from simulator labels can create false positives in practice. Human and organizational decisions must therefore not be based on this regressor as if it were an attribution system.")
    heading(doc, "D. Future Validation", 2)
    paragraph(doc, "The next scientific step is external validation across additional capacities, queue disciplines, round-trip times, numbers of TCP flows, unsynchronized and adaptive sources, and operating-system TCP stacks. Emulation or a controlled physical testbed would test simulator-to-system transfer. A later probabilistic forecast could quantify uncertainty, while a separately preregistered detection study could evaluate discrimination, calibration, and false alarms. Closed-loop prevention belongs to a third experiment with safety constraints and an explicit utility function.")

    heading(doc, "XV. CONCLUSION")
    paragraph(doc, "This article establishes a focused framework for forecasting TCP receiver goodput under controlled periodic interference. The contribution combines a 1,660-run, 166-condition simulation corpus with endpoint-observable inputs, a clearly bounded TCN–BiLSTM regressor, whole-condition data partitioning, cross-phase transfer, component and feature ablations, five-seed training, and condition-level inference. The design is intentionally resistant to common failure modes in network-learning studies: schedule leakage, window-level train/test overlap, pooled pseudo-replication, architecture-only novelty claims, and conflation of forecasting with security detection or prevention.")
    paragraph(doc, "[FINAL CONCLUSION PLACEHOLDER—Insert the verified primary MAE and RMSE, strongest paired baseline comparison with corrected inference, attention-ablation outcome, two transfer findings, and throughput-history ablation. End with the bounded ns-3 claim and the next external-validation step. Do not add detection, prevention, RTO-causality, or real-network claims unless supported by separate completed analyses.]")

    heading(doc, "REFERENCES")
    refs = [
        "[1] A. Kuzmanovic and E. W. Knightly, “Low-rate TCP-targeted denial of service attacks: The Shrew vs. the Mice and Elephants,” in Proc. ACM SIGCOMM, 2003, pp. 75–86, doi: 10.1145/863955.863966.",
        "[2] M. Allman, V. Paxson, and E. Blanton, “TCP Congestion Control,” RFC 5681, Sep. 2009, doi: 10.17487/RFC5681.",
        "[3] V. Paxson, M. Allman, J. Chu, and M. Sargent, “Computing TCP’s Retransmission Timer,” RFC 6298, Jun. 2011, doi: 10.17487/RFC6298.",
        "[4] L. Xu, S. Ha, I. Rhee, V. Goel, and L. Eggert, “CUBIC for Fast and Long-Distance Networks,” RFC 9438, Aug. 2023, doi: 10.17487/RFC9438.",
        "[5] J. Padhye, V. Firoiu, D. Towsley, and J. Kurose, “Modeling TCP throughput: A simple model and its empirical validation,” in Proc. ACM SIGCOMM, 1998, pp. 303–314, doi: 10.1145/285237.285291.",
        "[6] T. R. Henderson, M. Lacage, G. F. Riley, C. Dowell, and J. Kopena, “Network simulations with the ns-3 simulator,” in Proc. ACM SIGCOMM Demonstration, 2008.",
        "[7] S. Bai, J. Z. Kolter, and V. Koltun, “An empirical evaluation of generic convolutional and recurrent networks for sequence modeling,” arXiv:1803.01271, 2018.",
        "[8] S. Hochreiter and J. Schmidhuber, “Long short-term memory,” Neural Computation, vol. 9, no. 8, pp. 1735–1780, Nov. 1997, doi: 10.1162/neco.1997.9.8.1735.",
        "[9] M. Schuster and K. K. Paliwal, “Bidirectional recurrent neural networks,” IEEE Trans. Signal Process., vol. 45, no. 11, pp. 2673–2681, Nov. 1997, doi: 10.1109/78.650093.",
        "[10] D. Bahdanau, K. Cho, and Y. Bengio, “Neural machine translation by jointly learning to align and translate,” in Proc. ICLR, 2015.",
        "[11] I. Loshchilov and F. Hutter, “Decoupled weight decay regularization,” in Proc. ICLR, 2019.",
        "[12] S. Holm, “A simple sequentially rejective multiple test procedure,” Scandinavian Journal of Statistics, vol. 6, no. 2, pp. 65–70, 1979.",
        "[13] B. Efron and R. J. Tibshirani, An Introduction to the Bootstrap. New York, NY, USA: Chapman & Hall, 1993.",
        "[14] F. Wilcoxon, “Individual comparisons by ranking methods,” Biometrics Bulletin, vol. 1, no. 6, pp. 80–83, Dec. 1945, doi: 10.2307/3001968.",
        "[15] C. Bergmeir, R. J. Hyndman, and B. Koo, “A note on the validity of cross-validation for evaluating autoregressive time series prediction,” Comput. Statist. Data Anal., vol. 120, pp. 70–83, Apr. 2018, doi: 10.1016/j.csda.2017.11.003.",
        "[16] D. P. Kingma and J. Ba, “Adam: A method for stochastic optimization,” in Proc. ICLR, 2015.",
        "[17] P. J. Huber, “Robust estimation of a location parameter,” Ann. Math. Statist., vol. 35, no. 1, pp. 73–101, Mar. 1964, doi: 10.1214/aoms/1177703732.",
        "[18] W. M. Eddy, Ed., “Transmission Control Protocol (TCP),” RFC 9293, Aug. 2022, doi: 10.17487/RFC9293.",
    ]
    for ref in refs:
        add_reference(doc, ref)

    for index, section in enumerate(doc.sections):
        if index > 0:
            section.header.is_linked_to_previous = False
            section.footer.is_linked_to_previous = False
        header = section.header.paragraphs[0]
        header.clear()
        header.alignment = WD_ALIGN_PARAGRAPH.CENTER
        header.paragraph_format.space_after = Pt(0)
        if index > 0:
            r = header.add_run("LDDoS-AWARE TCP THROUGHPUT FORECASTING")
            r.font.name = "Times New Roman"
            r.font.size = Pt(7.5)
        footer = section.footer.paragraphs[0]
        footer.clear()
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer.paragraph_format.space_after = Pt(0)
        add_field(footer, "PAGE")
        for run in footer.runs:
            run.font.name = "Times New Roman"
            run.font.size = Pt(8)

    core = doc.core_properties
    core.title = "LDDoS-Aware TCP Throughput Forecasting Using a Hybrid TCN–BiLSTM Framework"
    core.subject = "IEEE-style journal article with result and figure placeholders"
    core.author = "S. Darshan"
    core.keywords = "TCP throughput forecasting; LDDoS; TCN; BiLSTM; ns-3"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
