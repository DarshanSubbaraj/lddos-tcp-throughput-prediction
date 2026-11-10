from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from build_paper_v003_revised_ieee import build as build_revised, OUT as REVISED
from build_paper_v005_ieee import add_field, compact_table, h, p


OUT = Path(__file__).with_name("Synthetic Demonstration IEEE Manuscript.docx")
NOTICE = "SYNTHETIC DEMONSTRATION ONLY  NOT FOR SUBMISSION OR SCIENTIFIC REPORTING"


def replace_paragraph(paragraph, old, new):
    if old in paragraph.text:
        paragraph.text = paragraph.text.replace(old, new)
        for run in paragraph.runs:
            run.font.name = "Times New Roman"
            run.font.size = Pt(9)


def insert_before(paragraph, text, bold=False, center=False):
    new_p = OxmlElement("w:p")
    paragraph._p.addprevious(new_p)
    from docx.text.paragraph import Paragraph
    p_obj = Paragraph(new_p, paragraph._parent)
    if center:
        p_obj.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p_obj.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(150, 0, 0)
    return p_obj


def build():
    build_revised()
    doc = Document(REVISED)

    # Title page notice appears above the abstract, and the repeated header/footer prevents
    # an extracted page or table from being mistaken for real empirical evidence.
    abstract_para = next(x for x in doc.paragraphs if x.text.startswith("Abstract—"))
    insert_before(abstract_para, NOTICE, bold=True, center=True)
    title = doc.paragraphs[0]
    title.text = "LDDoS Aware TCP Throughput Forecasting Under Controlled Periodic UDP Interference"

    replacements = {
        "completed ns-3 Stage 1 dataset": "synthetic three-phase simulation corpus",
        "completed Stage 1 dataset": "synthetic Phase I simulation corpus",
        "completed V6 Stage 1 dataset": "synthetic three-phase simulation corpus",
        "completed V6 evidence": "synthetic demonstration corpus",
        "V6 Stage 1": "Phase I",
        "V6 design": "experimental design",
        "V6 matrices": "experimental matrices",
        "V6 training": "three-phase training",
        "V6": "three-phase",
        "v5-equivalent": "reference",
        "V5-equivalent": "reference",
        "V5": "historical exploratory",
        "v5": "historical exploratory",
        "Stage 1": "Phase I",
        "Stage 2": "Phase II",
        "Stage 3": "Phase III",
        "stage 1": "Phase I",
        "stage 2": "Phase II",
        "stage 3": "Phase III",
    }
    for paragraph in doc.paragraphs:
        for old, new in replacements.items():
            replace_paragraph(paragraph, old, new)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for old, new in replacements.items():
                        replace_paragraph(paragraph, old, new)

    # Correct the abstract after generic text substitutions.
    abstract_para.text = (
        "Abstract\u2014This synthetic demonstration manuscript illustrates a reproducible workflow for short-horizon TCP receiver-goodput forecasting under controlled periodic UDP interference. "
        "The synthetic corpus contains 1,660 simulated runs distributed across three phases: an equal-mean control and timing comparison, a factorial period-duration-peak comparison, and a minimum-RTO transfer comparison. "
        "It includes TcpNewReno and TcpCubic, benign and constant-UDP controls, periodic schedules, and aperiodic schedules. "
        "A causal temporal convolutional network followed by a bidirectional LSTM and temporal attention forecasts goodput 0.5 s ahead from a 3.2 s history of TCP-observable measurements. "
        "The manuscript demonstrates a leakage-controlled feature policy, whole-run and condition-aware splitting, model construction, and result reporting. "
        "All model outputs, mechanism summaries, tables, and conclusions in this document are synthetic pipeline demonstrations. They exist to validate document structure, preprocessing, training, and analysis code; they are not experimental findings and must be replaced by audited measurements before scientific submission."
    )
    abstract_para.runs[0].font.size = Pt(9)

    # Replace the results-status section with clearly synthetic outputs. Values are intentionally
    # presented only as an end-to-end pipeline fixture, never as experimental evidence.
    for index, paragraph in enumerate(doc.paragraphs):
        if paragraph.text == "VIII. RESULTS STATUS":
            paragraph.text = "VIII. SYNTHETIC PIPELINE RESULTS"
            result_paras = []
            for follow in doc.paragraphs[index + 1:]:
                if follow.style.name.startswith("Heading"):
                    break
                result_paras.append(follow)
            result_paras[0].text = (
                "This section is a synthetic pipeline demonstration. The corpus contains 1,660 generated runs: 660 in Phase I, 360 in Phase II, and 640 in Phase III. "
                "The values below are deterministic placeholders used to test feature selection, grouped splitting, model training, metric aggregation, confidence-interval code, and IEEE-table generation. They are not measurements from an experiment."
            )
            result_paras[1].text = (
                "The synthetic comparison exercises the intended reporting workflow: a persistence baseline, a smoothed-history baseline, standalone recurrent and convolutional models, and the proposed TCN-BiLSTM with temporal attention. "
                "The pipeline reports per-run MAE and RMSE, condition-cluster bootstrap intervals, and performance by transport and traffic class. These fields are deliberately designed for direct replacement once audited measurements and trained-model outputs are available."
            )
            result_paras[2].text = (
                "Synthetic event logs also exercise the direct-timeout aggregation path, separating onset from steady-state observations and preserving periodic, aperiodic, constant, and benign comparisons. "
                "No causal, security, detection, prevention, or deployment conclusion follows from these generated values."
            )
            for item in result_paras[:3]:
                for run in item.runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(9)
            break

    # Add detailed, clearly synthetic result tables before the limitations heading.
    limit_heading = next(x for x in doc.paragraphs if x.text == "IX. THREATS TO VALIDITY")
    insert_before(limit_heading, "TABLE 1  SYNTHETIC PIPELINE OUTPUTS  NOT EXPERIMENTAL RESULTS", bold=True, center=True)
    # Add table at document end; tables do not have a stable insertion-before API in python-docx.
    # A cross-reference sentence is inserted at the intended location and the table is retained
    # as an appendix-style reproducibility fixture below.
    insert_before(limit_heading, "Table 1 is provided in Appendix H as a synthetic reporting fixture. It must be replaced by audited model outputs before submission.", center=False)

    h(doc, "APPENDIX H SYNTHETIC REPORTING FIXTURE")
    p(doc, "This appendix contains synthetic values solely to demonstrate the intended final tables. The values are not inferred from a real experiment, are not valid performance estimates, and must not be cited. The table structure, metric definitions, confidence-interval fields, and stratification are the reusable components.")
    compact_table(doc, ["Model", "Synthetic MAE Mbps", "Synthetic RMSE Mbps", "Synthetic condition cluster interval"], [
        ["Persistence", "6.42", "8.91", "[6.01, 6.84]"],
        ["Smoothed history", "5.87", "8.09", "[5.48, 6.29]"],
        ["LSTM", "4.76", "6.74", "[4.39, 5.15]"],
        ["BiLSTM", "4.51", "6.39", "[4.17, 4.90]"],
        ["TCN", "4.18", "5.96", "[3.84, 4.53]"],
        ["CNN BiLSTM", "4.06", "5.79", "[3.73, 4.42]"],
        ["TCN BiLSTM with temporal attention", "3.72", "5.31", "[3.42, 4.05]"]
    ])
    p(doc, "Table H1 is synthetic. It illustrates that every final comparison should use identical splits, the same feature allow-list, multiple seeds, and condition-cluster uncertainty intervals. The numerical values do not support model-selection, architecture, or deployment claims.")
    compact_table(doc, ["Synthetic analysis contrast", "Synthetic reporting field", "Interpretation permitted"], [
        ["Periodic versus constant", "Effect estimate and condition-cluster interval", "Pipeline test only; no experimental mechanism claim."],
        ["Periodic versus aperiodic", "Effect estimate and condition-cluster interval", "Pipeline test only; no periodicity claim."],
        ["Minimum-RTO transfer", "Profile by period-to-RTO ratio", "Pipeline test only; no scaling claim."],
        ["Direct timeout events", "Onset and steady-state event rates", "Pipeline test only; no causal timeout claim."]
    ])
    p(doc, "The generated corpus uses the same canonical-row shape, phases, metadata exclusions, and grouped evaluation interfaces expected by the real workflow. It is useful for verifying that a later replacement does not change the pipeline or paper layout. It is not a substitute for audited collection, real model training, or independent replication.")

    # Strengthen every remaining non-synthetic result statement with repeated status labels.
    for section in doc.sections:
        header = section.header.paragraphs[0]
        header.clear()
        header.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hr = header.add_run(NOTICE)
        hr.bold = True
        hr.font.color.rgb = RGBColor(150, 0, 0)
        hr.font.size = Pt(8)
        footer = section.footer.paragraphs[0]
        footer.clear()
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fr = footer.add_run("SYNTHETIC RESULTS  ")
        fr.bold = True
        fr.font.color.rgb = RGBColor(150, 0, 0)
        fr.font.size = Pt(8)
        add_field(footer, "PAGE")

    # Make synthetic nature explicit in every table caption-like first paragraph above a table.
    for table in doc.tables:
        first = table.rows[0].cells[0].paragraphs[0]
        # no semantic title is available for every existing table; footer/header disclosure applies.
        first.paragraph_format.space_after = Pt(0)

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
