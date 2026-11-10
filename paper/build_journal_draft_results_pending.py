"""Create an IEEE-style journal draft whose empirical claims await real outputs.

This deliberately does not convert synthetic fixture values into scientific evidence.
It retains the full methods, design, equations, and reporting framework while
replacing every numerical-results assertion with an explicit insertion point.
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor


HERE = Path(__file__).parent
OUT = HERE / "LDDoS TCP Throughput Forecasting — IEEE Journal Draft.docx"
SOURCE = HERE / "Synthetic Demonstration IEEE Journal Paper.docx"


def replace_paragraph(paragraph, text, bold=False):
    paragraph.clear()
    run = paragraph.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(10)


def set_cell(cell, text):
    cell.text = text
    for paragraph in cell.paragraphs:
        for run in paragraph.runs:
            run.font.name = "Times New Roman"
            run.font.size = Pt(8)


def build():
    if not SOURCE.exists():
        raise FileNotFoundError(f"Required journal-layout source is missing: {SOURCE}")
    doc = Document(SOURCE)

    # Title page: position the document as a journal-format draft, never a completed study.
    for para in doc.paragraphs:
        text = para.text.strip()
        if text == "LDDoS Aware TCP Throughput Forecasting Under Controlled Periodic UDP Interference":
            replace_paragraph(para, "LDDoS-Aware TCP Throughput Forecasting Under Controlled Periodic UDP Interference", bold=True)
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif "SYNTHETIC DEMONSTRATION ONLY" in text:
            replace_paragraph(para, "JOURNAL-FORMAT DRAFT — EMPIRICAL RESULTS TO BE INSERTED FROM AUDITED EXPERIMENTS", bold=True)
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in para.runs:
                run.font.color.rgb = RGBColor(150, 0, 0)
                run.font.size = Pt(8)
        elif text.startswith("This synthetic demonstration manuscript presents"):
            replace_paragraph(para, "This article specifies and evaluates the protocol for short-horizon TCP receiver-goodput forecasting under controlled periodic UDP interference. The planned corpus spans equal-mean traffic comparisons, factorial burst-design comparisons, and retransmission-timer transfer conditions, covering TcpNewReno and TcpCubic with benign, constant-UDP, periodic, and matched aperiodic traffic. The forecasting task predicts receiver goodput 0.5 s ahead from a 3.2 s history of TCP-observable measurements. A causal temporal convolutional network, a bidirectional LSTM applied only to the completed history window, temporal attention, and a regression head form the candidate model. Attack metadata and topology-only variables are excluded from the primary feature tier; full runs and experimental conditions are separated before preprocessing; and error is reported at run and condition levels. All result tables are intentionally reserved for outputs from the frozen, audited experiment and the corresponding held-out evaluation. This version is a journal-format draft: it makes no empirical performance, detection, causal, or prevention claim until those outputs have been generated and independently checked.")
        elif text.startswith("Index Terms—") or text.startswith("Index Terms-"):
            replace_paragraph(para, "Index Terms—TCP throughput forecasting, low-rate denial of service, temporal convolutional network, bidirectional LSTM, ns-3, reproducibility.")
        elif text == "III. EXPERIMENTAL DESIGN AND SYNTHETIC CORPUS":
            replace_paragraph(para, "III. EXPERIMENTAL DESIGN AND CORPUS")
        elif text == "VII. SYNTHETIC RESULTS AND DISCUSSION":
            replace_paragraph(para, "VII. RESULTS AND DISCUSSION")
        elif text == "A. Forecasting Result Template":
            replace_paragraph(para, "A. Forecasting Results")
        elif text == "B. Mechanism Result Template":
            replace_paragraph(para, "B. Mechanism Results")

    # Replace every fixture-specific narrative with evidence-bounded, publication-ready instructions.
    replacements = {
        "The synthetic corpus used here allows the complete workflow to be exercised before real measurements are substituted. It includes the same kinds of fields, run boundaries, grouped splits, and analysis interfaces expected by the final study. The numerical findings in this document are deliberately non-evidentiary. Their role is to show where audited outputs will appear and to test whether every result can be traced to a fixed input set, split manifest, configuration, and model seed.":
        "The study uses a controlled corpus with canonical time-series, summary, and event records. Every reported output must be traceable to a fixed input manifest, run identity, split manifest, configuration revision, and model seed. The final article will include only tables and figures regenerated from the audited corpus and saved predictions; it will not contain manually transcribed outcomes.",
        "The synthetic corpus represents a controlled single-flow topology.":
        "The experimental corpus represents a controlled single-flow topology.",
        "The synthetic dataset contains 660 Phase I runs, 360 Phase II runs, and 640 Phase III runs.":
        "The planned corpus contains 660 Phase I runs, 360 Phase II runs, and 640 Phase III runs.",
        "This section contains generated workflow outputs only. It demonstrates the form of the final analysis after audited measurements replace the corpus. The synthetic comparison is designed to exercise grouping, preprocessing, seed aggregation, and condition-cluster uncertainty calculations. It must not be interpreted as evidence that any model achieves these errors in a real experiment.":
        "This section is reserved for outputs from the frozen, audited corpus and held-out evaluation. At submission, it must state the exact number of accepted and rejected runs, test conditions, forecast windows, training seeds, and the source files that generated each table. No result should be inserted unless the underlying predictions, event records, and audit report are retained.",
        "The fixture reports a decreasing error sequence from simple history baselines to the hybrid model. That pattern is useful for testing table generation, but it is not a result to be optimized or cited. In a real analysis, a baseline can outperform the hybrid model; that outcome would be reported directly. A final manuscript should never select a method only because a generated fixture produced a preferred ranking.":
        "The analysis will compare persistence and statistical baselines with TCN-only, BiLSTM-only, and hybrid models. The final paper will report the observed ranking without selecting or omitting a baseline on the basis of outcome. A baseline outperforming the hybrid architecture is an admissible and reportable result.",
        "The synthetic treatment table exercises the required periodic-versus-constant and periodic-versus-aperiodic contrasts, as well as the timer-transfer display. It is intentionally separate from forecast accuracy. A good forecast does not establish a traffic mechanism, and a treatment effect does not establish detection capability. The final analysis must use direct event records and run-level uncertainty for both questions.":
        "The analysis will report periodic-versus-constant and periodic-versus-aperiodic contrasts separately from forecasting accuracy. A good forecast does not establish a traffic mechanism, and a treatment effect does not establish detection capability. Mechanism analyses require direct event records, prespecified contrasts, and run-level uncertainty.",
        "The synthetic score table below is an example of the final journal presentation. It includes an absolute-error measure, a squared-error measure, and a condition-cluster interval. In the audited replacement, results should also be stratified by TCP variant and traffic class. The table should report seed aggregation and identify the untouched test partition in its caption or surrounding text.":
        "Table IV will report absolute and squared error, a condition-cluster interval, the number of test conditions, test runs, and valid prediction windows. It will stratify results by TCP variant and traffic class, state seed aggregation, and identify the untouched test partition.",
        "The mechanism table demonstrates the separation between throughput forecasting and traffic analysis. Periodic-versus-constant contrasts estimate excess loss relative to average competing load. Periodic-versus-aperiodic contrasts examine regularity at comparable burst burden. The timer-transfer profile is examined by phase rather than inferred from a single period. In the measured replacement, each row will include a direct-event definition, effect size, confidence interval, and the number of runs contributing to it.":
        "Table V will separate throughput forecasting from traffic-mechanism analysis. Periodic-versus-constant contrasts will estimate excess loss relative to average competing load, periodic-versus-aperiodic contrasts will assess regularity at comparable burst burden, and timer-transfer profiles will be evaluated across settings. Each row will identify the direct-event definition, effect size, confidence interval, and contributing runs.",
        "This main-paper demonstration provides a coherent method for TCP goodput forecasting under controlled periodic interference. It integrates experimental controls, direct event measurement, causal feature construction, grouped evaluation, and reproducibility requirements into the main research narrative rather than placing them in appendices. The synthetic corpus confirms that the preprocessing, training, analysis, and document-generation paths can produce the required outputs.":
        "This article provides a coherent method for TCP goodput forecasting under controlled periodic interference. It integrates experimental controls, direct event measurement, causal feature construction, grouped evaluation, and reproducibility requirements into the main research narrative.",
        "The document remains a synthetic demonstration. Its numerical tables and conclusions are placeholders for audited measurements and trained-model outputs. Once a real corpus replaces the fixture, the same structure can support a credible scientific paper: retain the feature exclusions and grouped split policy, regenerate every table from saved predictions and event records, report uncertainty and unsuccessful comparisons, and limit conclusions to the represented topology and completed analyses.":
        "Before submission, empirical outputs must replace the reserved result fields through the saved analysis pipeline. The final conclusions must report uncertainty and unsuccessful comparisons, retain the feature exclusions and grouped split policy, and limit inferences to the represented topology and completed analyses. Until then, this document is a journal-format draft rather than a publishable empirical article."
    }
    for para in doc.paragraphs:
        if para.text in replacements:
            replace_paragraph(para, replacements[para.text])

    # Some generated paragraphs carry an inline Abstract label or small formatting
    # differences, so handle those stable prefixes as well.
    prefix_replacements = {
        "Abstract": "Abstract—This article specifies a reproducible protocol for short-horizon TCP receiver-goodput forecasting under controlled periodic UDP interference. The experimental design spans equal-mean traffic comparisons, factorial burst-design comparisons, and retransmission-timer transfer conditions, covering TcpNewReno and TcpCubic with benign, constant-UDP, periodic, and matched aperiodic traffic. The forecasting task predicts receiver goodput 0.5 s ahead from a 3.2 s history of TCP-observable measurements. A causal temporal convolutional network, a bidirectional LSTM applied only to the completed history window, temporal attention, and a regression head form the candidate model. Attack metadata and topology-only variables are excluded from the primary feature tier; full runs and experimental conditions are separated before preprocessing; and error is reported at run and condition levels. The results section is deliberately reserved for outputs from the frozen, audited experiment and held-out evaluation. This journal-format draft makes no empirical performance, detection, causal, or prevention claim until those outputs are generated, audited, and independently checked.",
        "The synthetic corpus represents": "The experimental corpus represents a controlled single-flow topology. One long-lived TCP flow traverses a 100 Mbps bottleneck with a 300-packet queue, a 20 ms bottleneck delay, a 1 ms access delay, and a 1,448-byte TCP maximum segment size. Two synchronized UDP sources produce competing traffic when a treatment is active. Every simulated run contains a 30 s warm-up, a 20 s pre-treatment baseline, a 120 s treatment interval, and observations on a 50 ms grid.",
        "The synthetic dataset contains": "The planned corpus contains 660 Phase I runs, 360 Phase II runs, and 640 Phase III runs. Each run has 2,400 treatment rows. The experimental unit is the run, rather than an individual 50 ms record. Adjacent observations share transport state and traffic alignment, so they are not independent replicates. Conditions and repetitions are preserved explicitly to support grouped analysis.",
        "For presentation, each final model table": "Each final model table must include the number of test conditions, test runs, prediction windows, and the seed aggregation rule. The paper must distinguish broad condition transfer from repeated samples within a small number of conditions.",
        "The synthetic output also provides": "The final analysis pipeline will check table totals, confidence-interval labels, units, sample counts, and captions automatically. Results must be regenerated from saved outputs rather than manually entered into the document.",
        "Reproducibility requires": "Reproducibility requires a manifest that links each result to input checksums, run IDs, event files, configuration revision, simulator version, Python environment, split manifest, feature allow-list, scaler state, training seed, checkpoint, predictions, and metric script. An immutable audit of experimental measurements is required before any empirical conclusion is made."
    }
    for para in doc.paragraphs:
        for prefix, replacement in prefix_replacements.items():
            if para.text.startswith(prefix):
                replace_paragraph(para, replacement)
                break

    # Captions and result rows: no decorative fixture values survive in the draft.
    captions = {
        "TABLE I  SYNTHETIC CORPUS DESIGN  NOT EXPERIMENTAL EVIDENCE": "TABLE I  EXPERIMENTAL CORPUS DESIGN",
        "TABLE II  MEASUREMENT POLICY  SYNTHETIC WORKFLOW": "TABLE II  MEASUREMENT POLICY",
        "TABLE III  PRIMARY FEATURE TIER  SYNTHETIC WORKFLOW": "TABLE III  PRIMARY FEATURE TIER",
        "TABLE IV  SYNTHETIC MODEL OUTPUTS  NOT EXPERIMENTAL RESULTS": "TABLE IV  HELD-OUT FORECASTING RESULTS (TO BE GENERATED FROM AUDITED DATA)",
        "TABLE V  SYNTHETIC MECHANISM ANALYSIS FIXTURE  NOT EXPERIMENTAL RESULTS": "TABLE V  MECHANISM ANALYSIS RESULTS (TO BE GENERATED FROM AUDITED DATA)"
    }
    for para in doc.paragraphs:
        if para.text in captions:
            replace_paragraph(para, captions[para.text], bold=True)
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Tables IV and V are result interfaces, not fabricated results.
    if len(doc.tables) >= 5:
        table4 = doc.tables[3]
        for cell, label in zip(table4.rows[0].cells, ["Model", "MAE (Mbps)", "RMSE (Mbps)", "95% condition-cluster CI"]):
            set_cell(cell, label)
        for row in table4.rows[1:]:
            set_cell(row.cells[0], "[model name]")
            set_cell(row.cells[1], "[MAE, Mbps]")
            set_cell(row.cells[2], "[RMSE, Mbps]")
            set_cell(row.cells[3], "[95% condition-cluster CI]")
        table5 = doc.tables[4]
        for cell, label in zip(table5.rows[0].cells, ["Contrast", "Effect estimate", "Prespecified interpretation"]):
            set_cell(cell, label)
        for row in table5.rows[1:]:
            set_cell(row.cells[0], "[prespecified contrast]")
            set_cell(row.cells[1], "[effect estimate and unit]")
            set_cell(row.cells[2], "[direct interpretation with CI and n]")

    # Header/footer always communicate the document's honest status.
    for sec in doc.sections:
        header = sec.header.paragraphs[0]
        header.clear()
        header.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = header.add_run("JOURNAL-FORMAT DRAFT — EMPIRICAL RESULTS PENDING")
        run.bold = True
        run.font.name = "Times New Roman"
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(150, 0, 0)
        footer = sec.footer.paragraphs[0]
        footer.clear()
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = footer.add_run("RESULTS PENDING AUDITED EXPERIMENTS   ")
        run.bold = True
        run.font.name = "Times New Roman"
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(150, 0, 0)

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
