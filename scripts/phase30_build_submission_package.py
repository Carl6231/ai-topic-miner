#!/usr/bin/env python3
"""Build the v14 IMIF20 submission package without touching the journal portal."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reports" / "manuscript_package_v14_certainty_stability_reconstruction"
SOURCE = PACKAGE / "manuscript_source.md"
LEGENDS = PACKAGE / "figure_legends.md"
TABLES = PACKAGE / "tables"
SUPPLEMENTARY_TABLES = PACKAGE / "supplementary_tables"
FIGURES = PACKAGE / "figures"
SUPPLEMENTARY_FIGURES = PACKAGE / "supplementary_figures"
ANALYSIS = PACKAGE / "analysis"
FIGURE_SOURCE_DATA = PACKAGE / "figure_source_data"
FILES = PACKAGE / "submission_files"
DOC_AUDITS = PACKAGE / "document_audits"

TITLE = (
    "Classification certainty is not temporal stability: machine-readable carbon-energy "
    "evidence states accompanying child-survival gains, 1990-2023"
)
RUNNING_TITLE = "Certainty and temporal stability of evidence states"
KEYWORDS = (
    "health informatics; child survival; under-five mortality; carbon emissions; "
    "energy use; uncertainty; temporal stability; machine-readable evidence"
)
GITHUB = "https://github.com/Carl6231/ai-topic-miner"
DESIGN_PRESET = "narrative_proposal"
DESIGN_OVERRIDES = {
    "journal_manuscript": (
        "Times New Roman 12 pt; double spaced; continuous line numbers; Letter portrait "
        "with 1-inch margins; separate title page, tables and figures"
    ),
    "title_page": "scientific title block with plain black hierarchy and no decorative graphics",
    "tables": "Times New Roman 8-9 pt; Letter landscape; three-line table rules",
}

FUNDING = (
    "This research did not receive any specific grant from funding agencies in the public, "
    "commercial, or not-for-profit sectors."
)
COI = "The authors declare no competing interests."
ETHICS = (
    "Not applicable. The study used only public, non-identifiable national annual data and "
    "did not involve human participants, identifiable personal information, informed consent "
    "or ethics approval."
)
CONTRIBUTIONS = (
    "Conceptualization, methodology, data curation, formal analysis, visualization, and "
    "writing - original draft: Zhenhan Li. Clinical interpretation: Huifang Zhang, Mingwu "
    "Chen, Jiahua Pan, Xuzhong Zhang, and Haoquan Zho. Writing - review and editing: Huifang "
    "Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, Zhenhan Li, and Haoquan Zho. Supervision: "
    "Haoquan Zho. All authors read and approved the final manuscript."
)
AI_DECLARATION = (
    "During revision, the authors used OpenAI Codex (GPT-5) to assist with code generation, "
    "statistical workflow implementation, language editing and document formatting. No "
    "generative-image model was used to create or alter research figures. The authors reviewed "
    "the relevant tool terms, confirmed suitability for publication, checked and revised all "
    "generated code and text, independently verified the analytical outputs and references, "
    "and take full responsibility for the originality, accuracy and integrity of the article. "
    "The AI tool is not listed as an author."
)

AUTHORS = [
    ("Huifang Zhang", "a", "zhangjiang1024@163.com"),
    ("Mingwu Chen", "a", "chenmingwu01@163.com"),
    ("Jiahua Pan", "a", "panjiahua1960@qq.com"),
    ("Xuzhong Zhang", "a", "zhxzhong1983@163.com"),
    ("Zhenhan Li", "b*", "lizhenhan20@gmail.com"),
    ("Haoquan Zho", "a†", "zhouhq@ustc.edu.cn"),
]
AFFILIATION_A = (
    "Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life "
    "Sciences and Medicine, University of Science and Technology of China, No. 17 Lujiang "
    "Road, Luyang District, Hefei 230001, Anhui, China."
)
AFFILIATION_B = (
    "Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, "
    "250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China."
)

MAIN_FIGURES = {
    1: FIGURES / "figure_1_evidence_lifecycle",
    2: FIGURES / "figure_2_certainty_stability_plane",
    3: FIGURES / "figure_3_transition_matrices",
    4: FIGURES / "figure_4_simulation_gates",
}
SUPP_FIGURES = {
    "S1": SUPPLEMENTARY_FIGURES / "figure_s1_window_states_certainty",
    "S2": SUPPLEMENTARY_FIGURES / "figure_s2_sensitivity_summary",
    "S3": SUPPLEMENTARY_FIGURES / "figure_s3_rolling_windows",
    "S4": SUPPLEMENTARY_FIGURES / "figure_s4_simulation_cells",
}
TABLE_FILES = {
    1: TABLES / "table_1_window_state_summary.csv",
    2: TABLES / "table_2_primary_certainty_stability_results.csv",
    3: TABLES / "table_3_simulation_validation_gates.csv",
    4: TABLES / "table_4_evidence_gate_validation.csv",
}
TABLE_TITLES = {
    1: "Country states and high-certainty counts by analysis window",
    2: "Primary certainty-stability results",
    3: "Prespecified simulation validation gates",
    4: "Machine-readable evidence and claim-gate validation",
}
TABLE_NOTES = {
    1: (
        "Percentages use 138 countries as the denominator. High certainty requires assigned-state "
        "probability at least 0.80 and agreement between the fitted and modal states."
    ),
    2: (
        "Wilson intervals are reported for the two prespecified proportions. The all-country hard "
        "agreement is descriptive. Temporal stability is distribution overlap, not a causal transition."
    ),
    3: (
        "Each pooled complete-data gate contains 900 simulated datasets. The failed sensitivity gate "
        "prohibits validated-transition language for empirical results."
    ),
    4: (
        "Unsafe attempts include causal, policy-effect, permanent-type, strict-decoupling, mechanistic "
        "and validated-transition claims. Corruption tests cover probability, state, category, provenance "
        "and claim-ceiling fields."
    ),
}
TABLE_WEIGHTS = {
    1: [2.4, 1.25, 1.0, 1.25, 1.0, 1.25, 1.0],
    2: [1.7, 2.25, 0.7, 0.8, 0.95, 1.35],
    3: [2.15, 0.8, 0.8, 0.95, 1.35, 1.2, 0.7],
    4: [2.8, 0.8, 0.8, 1.2],
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def set_run_font(run, size: float = 12, *, bold=None, italic=None, color: str = "000000") -> None:
    run.font.name = "Times New Roman"
    fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    fonts.set(qn("w:ascii"), "Times New Roman")
    fonts.set(qn("w:hAnsi"), "Times New Roman")
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def add_page_number(section) -> None:
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instruction, separate, text, end])
    set_run_font(run, 9, color="555555")


def add_line_numbers(section) -> None:
    sect_pr = section._sectPr
    node = sect_pr.find(qn("w:lnNumType"))
    if node is None:
        node = OxmlElement("w:lnNumType")
        sect_pr.append(node)
    node.set(qn("w:countBy"), "1")
    node.set(qn("w:restart"), "continuous")
    node.set(qn("w:distance"), "360")


def configure_doc(doc: Document, *, landscape: bool = False, line_numbers: bool = False, header: str = "") -> None:
    for section in doc.sections:
        if landscape:
            section.orientation = WD_ORIENT.LANDSCAPE
            section.page_width = Inches(11)
            section.page_height = Inches(8.5)
            section.left_margin = Inches(0.65)
            section.right_margin = Inches(0.65)
        else:
            section.page_width = Inches(8.5)
            section.page_height = Inches(11)
            section.left_margin = Inches(1)
            section.right_margin = Inches(1)
        section.top_margin = Inches(0.85)
        section.bottom_margin = Inches(0.85)
        section.header_distance = Inches(0.35)
        section.footer_distance = Inches(0.4)
        add_page_number(section)
        if line_numbers:
            add_line_numbers(section)
        if header:
            hp = section.header.paragraphs[0]
            hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            set_run_font(hp.add_run(header), 8.5, color="555555")

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    fonts = normal._element.get_or_add_rPr().get_or_add_rFonts()
    fonts.set(qn("w:ascii"), "Times New Roman")
    fonts.set(qn("w:hAnsi"), "Times New Roman")
    normal.font.size = Pt(12)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.DOUBLE
    normal.paragraph_format.widow_control = True
    for name, size, before, after in [
        ("Title", 16, 0, 12),
        ("Heading 1", 14, 14, 6),
        ("Heading 2", 12, 10, 4),
    ]:
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        fonts = style._element.get_or_add_rPr().get_or_add_rFonts()
        fonts.set(qn("w:ascii"), "Times New Roman")
        fonts.set(qn("w:hAnsi"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True


def configure_compact_prose(doc: Document, *, size: float = 11, spacing: float = 1.15, after: float = 6) -> None:
    normal = doc.styles["Normal"]
    normal.font.size = Pt(size)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    normal.paragraph_format.line_spacing = spacing
    normal.paragraph_format.space_after = Pt(after)


def set_core_properties(doc: Document, title: str, *, blinded: bool) -> None:
    props = doc.core_properties
    props.title = title
    props.subject = "Research Paper"
    props.keywords = KEYWORDS
    props.author = "" if blinded else "Zhenhan Li"
    props.last_modified_by = ""
    props.comments = ""


def add_rich_text(paragraph, text: str, *, size: float = 12, reference: bool = False) -> None:
    replacements = {
        r"\(d\)": "d",
        r"\(i\)": "i",
        r"\(w\)": "w",
        r"\(s\)": "s",
        r"\(r\)": "r",
        r"\(\Delta_{idw}=\hat y_{last}/\hat y_{first}-1\)": "Δᵢdw = ŷlast / ŷfirst − 1",
        r"\(\Delta<-0.05\)": "Δ < −0.05",
        r"\(-0.05\leq\Delta\leq0.05\)": "−0.05 ≤ Δ ≤ 0.05",
        r"\(\Delta>0.05\)": "Δ > 0.05",
        r"\(\hat s_{iw}\)": "ŝᵢw",
        r"\(p_{iw}(s)\)": "pᵢw(s)",
        r"\(C_{iw}=p_{iw}(\hat s_{iw})\)": "Cᵢw = pᵢw(ŝᵢw)",
        r"\(C_{iw}\geq0.80\)": "Cᵢw ≥ 0.80",
        r"\(T_i\geq0.80\)": "Tᵢ ≥ 0.80",
        r"\(T_i\leq0.20\)": "Tᵢ ≤ 0.20",
        r"\(T_i\)": "Tᵢ",
        r"\(p_{i,early}(s)p_{i,late}(r)\)": "pᵢ,early(s) pᵢ,late(r)",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    text = text.replace("+/-", "±").replace("`", "")
    text = re.sub(r"\\\((.*?)\\\)", lambda match: match.group(1).replace("\\geq", "≥").replace("\\leq", "≤").replace("\\", ""), text)
    pattern = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*)")
    for part in pattern.split(text):
        if not part:
            continue
        bold = part.startswith("**") and part.endswith("**")
        italic = not bold and part.startswith("*") and part.endswith("*")
        visible = part[2:-2] if bold else (part[1:-1] if italic else part)
        set_run_font(paragraph.add_run(visible), 10.5 if reference else size, bold=bold, italic=italic)


def add_body(doc: Document, text: str, *, label: str | None = None, size: float = 12, alignment=None) -> None:
    paragraph = doc.add_paragraph()
    if alignment is not None:
        paragraph.alignment = alignment
    if label:
        set_run_font(paragraph.add_run(label), size, bold=True)
    add_rich_text(paragraph, text, size=size)


def add_callout(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(8)
    paragraph.paragraph_format.space_after = Pt(8)
    set_run_font(paragraph.add_run(f"[{text} near here]"), 10.5, italic=True, color="555555")


def clean_equation(text: str) -> str:
    compact = " ".join(text.replace("\\[", "").replace("\\]", "").split())
    if "\\log y_t" in compact:
        return "log yₜ = α + β₁t + β₂ max(0, t − τ) + εₜ"
    if "\\Delta_{idw}" in compact:
        return "Δᵢdw = ŷlast / ŷfirst − 1"
    if "T_i=" in compact:
        return "Tᵢ = ∑ₛ₌₁⁹ pᵢ,early(s) pᵢ,late(s)"
    return compact.replace("\\", "")


def source_counts(text: str) -> tuple[int, int]:
    abstract = text.split("## Abstract", 1)[1].split("## Introduction", 1)[0]
    abstract = re.sub(r"\*\*[^:]+:\*\*", "", abstract)
    abstract_words = len(re.findall(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", abstract))
    body = text.split("## Introduction", 1)[1].split("## References", 1)[0]
    body_words = len(re.findall(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", body))
    return abstract_words, body_words


def build_manuscript() -> Path:
    doc = Document()
    configure_doc(doc, line_numbers=True, header="Anonymous manuscript | " + RUNNING_TITLE)
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    reference_mode = False
    skip_section = False
    equation: list[str] = []
    callouts = {
        "Machine-readable evidence states and claim control": ["Figure 1"],
        "Cohort and time-indexed state context": ["Table 1", "Supplementary Figure S1"],
        "Within-window certainty did not imply between-period stability": ["Figure 2", "Figure 3", "Table 2"],
        "Sensitivity analyses": ["Supplementary Figures S2-S3", "Supplementary Tables S2-S3"],
        "Simulation performance required a claim downgrade": ["Figure 4", "Table 3", "Supplementary Figure S4"],
        "Evidence-state and claim-gate validation": ["Table 4"],
    }
    for raw in lines:
        line = raw.strip()
        if line == "\\[":
            equation = [line]
            continue
        if equation:
            equation.append(line)
            if line == "\\]":
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.space_after = Pt(6)
                set_run_font(p.add_run(clean_equation(" ".join(equation))), 12, italic=True)
                equation = []
            continue
        if line.startswith("# "):
            p = doc.add_paragraph(style="Title")
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_run_font(p.add_run(line[2:]), 16, bold=True)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_run_font(p.add_run("Research Paper | Anonymous manuscript"), 11, italic=True, color="555555")
            continue
        if line.startswith("## "):
            heading = line[3:]
            skip_section = heading == "Authors' contributions"
            if skip_section:
                continue
            reference_mode = heading == "References"
            doc.add_paragraph(heading, style="Heading 1")
            continue
        if line.startswith("### "):
            if skip_section:
                continue
            heading = line[4:]
            doc.add_paragraph(heading, style="Heading 2")
            for callout in callouts.get(heading, []):
                add_callout(doc, callout)
            continue
        if skip_section or not line:
            continue
        p = doc.add_paragraph()
        if reference_mode:
            p.paragraph_format.left_indent = Inches(0.25)
            p.paragraph_format.first_line_indent = Inches(-0.25)
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_after = Pt(5)
        add_rich_text(p, line, reference=reference_mode)
    set_core_properties(doc, TITLE, blinded=True)
    path = FILES / "IMIF20_v14_Blinded_Manuscript.docx"
    doc.save(path)
    return path


def set_repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:tblHeader")) is None:
        node = OxmlElement("w:tblHeader")
        node.set(qn("w:val"), "true")
        tr_pr.append(node)


def set_cell_border(cell, edge: str, value: str, size: int = 8) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    node = borders.find(qn(f"w:{edge}"))
    if node is None:
        node = OxmlElement(f"w:{edge}")
        borders.append(node)
    node.set(qn("w:val"), value)
    if value != "nil":
        node.set(qn("w:sz"), str(size))
        node.set(qn("w:color"), "000000")


def add_table(doc: Document, number: int) -> None:
    if number > 1:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    set_run_font(p.add_run(f"Table {number}. {TABLE_TITLES[number]}"), 11, bold=True)
    frame = pd.read_csv(TABLE_FILES[number], dtype=str, keep_default_na=False)
    table = doc.add_table(rows=1, cols=len(frame.columns))
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_repeat_header(table.rows[0])
    weights = TABLE_WEIGHTS[number]
    total = sum(weights)
    widths = [Inches(9.5 * weight / total) for weight in weights]
    for j, header in enumerate(frame.columns):
        cell = table.rows[0].cells[j]
        cell.width = widths[j]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.0
        set_run_font(p.add_run(header), 8.3, bold=True)
    for values in frame.itertuples(index=False, name=None):
        cells = table.add_row().cells
        for j, value in enumerate(values):
            cells[j].width = widths[j]
            cells[j].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cells[j].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j < 2 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_after = Pt(0)
            visible = str(value).replace("_", "_\u200b").replace("|", "|\u200b")
            set_run_font(p.add_run(visible), 7.8)
    for row_index, row in enumerate(table.rows):
        for cell in row.cells:
            for edge in ("left", "right", "insideH", "insideV"):
                set_cell_border(cell, edge, "nil")
            set_cell_border(cell, "top", "single" if row_index == 0 else "nil", 10)
            set_cell_border(cell, "bottom", "single" if row_index in {0, len(table.rows) - 1} else "nil", 8)
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(4)
    set_run_font(p.add_run("Note. "), 8.3, bold=True)
    set_run_font(p.add_run(TABLE_NOTES[number]), 8.3)


def build_tables() -> Path:
    doc = Document()
    configure_doc(doc, landscape=True, header="Tables | " + RUNNING_TITLE)
    p = doc.add_paragraph(style="Title")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("Tables"), 16, bold=True)
    for number in range(1, 5):
        add_table(doc, number)
    set_core_properties(doc, "Tables for " + TITLE, blinded=True)
    path = FILES / "IMIF20_v14_Tables.docx"
    doc.save(path)
    return path


def parse_legends() -> tuple[dict[int, str], dict[str, str]]:
    main: dict[int, str] = {}
    supp: dict[str, str] = {}
    current: tuple[str, str] | None = None
    chunks: list[str] = []
    for raw in LEGENDS.read_text(encoding="utf-8").splitlines() + ["## END"]:
        line = raw.strip()
        match = re.match(r"## Figure (\d+)\.\s+(.*)", line)
        smatch = re.match(r"## Supplementary Figure (S\d+)\.\s+(.*)", line)
        if match or smatch or line == "## END":
            if current:
                label, title = current
                legend = title + (" " + " ".join(chunks) if chunks else "")
                (supp if label.startswith("S") else main)[label if label.startswith("S") else int(label)] = legend
            chunks = []
            if match:
                current = (match.group(1), match.group(2))
            elif smatch:
                current = (smatch.group(1), smatch.group(2))
            else:
                current = None
            continue
        if line and not line.startswith("#"):
            chunks.append(line)
    return main, supp


def build_legends(main: dict[int, str], supp: dict[str, str]) -> Path:
    doc = Document()
    configure_doc(doc, header="Figure legends | " + RUNNING_TITLE)
    p = doc.add_paragraph(style="Title")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("Figure legends"), 16, bold=True)
    for number in range(1, 5):
        add_body(doc, main[number], label=f"Figure {number}. ", size=10.5)
    for key in ["S1", "S2", "S3", "S4"]:
        add_body(doc, supp[key], label=f"Supplementary Figure {key}. ", size=10.5)
    set_core_properties(doc, "Figure legends for " + TITLE, blinded=True)
    path = FILES / "IMIF20_v14_Figure_Legends.docx"
    doc.save(path)
    return path


def build_title_page(abstract_words: int, body_words: int) -> Path:
    doc = Document()
    configure_doc(doc, header="Title page | Informatics for Health and Social Care")
    configure_compact_prose(doc, size=11, spacing=1.15, after=5)
    add_body(doc, "Informatics for Health and Social Care | Research Paper", size=11, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(12)
    set_run_font(p.add_run(TITLE), 17, bold=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for index, (name, mark, _) in enumerate(AUTHORS):
        if index:
            set_run_font(p.add_run(", "), 12)
        set_run_font(p.add_run(name), 12)
        sup = p.add_run(mark)
        set_run_font(sup, 8.5)
        sup.font.superscript = True
    add_body(doc, AFFILIATION_A, label="a ")
    add_body(doc, AFFILIATION_B, label="b ")
    add_body(
        doc,
        "Zhenhan Li, Department of Orthopedics, The Second Affiliated Hospital of Guangzhou "
        "Medical University, Guangzhou 510260, Guangdong, China. Email: lizhenhan20@gmail.com.",
        label="* Designated corresponding author: ",
    )
    add_body(
        doc,
        "Haoquan Zho, Department of Pediatrics, The First Affiliated Hospital of USTC, Hefei "
        "230001, Anhui, China. Email: zhouhq@ustc.edu.cn. Zhenhan Li remains the sole "
        "journal-designated corresponding author.",
        label="† Co-correspondence note: ",
    )
    add_body(doc, "; ".join(f"{name}: {email}" for name, _, email in AUTHORS) + ".", label="Author emails: ")
    add_body(doc, RUNNING_TITLE, label="Running title: ")
    add_body(doc, KEYWORDS, label="Keywords: ")
    add_body(
        doc,
        f"Abstract: {abstract_words} words; main text excluding abstract and references: approximately "
        f"{body_words} words; main figures: 4; supplementary figures: 4; main tables: 4; "
        "supplementary tables/data objects: 6.",
        label="Counts: ",
    )
    for heading, body in [
        ("Authors' contributions", CONTRIBUTIONS),
        ("Funding", FUNDING),
        ("Competing interests", COI),
        ("Ethics approval and informed consent", ETHICS),
        ("Declaration of generative AI and AI-assisted technologies", AI_DECLARATION),
    ]:
        doc.add_paragraph(heading, style="Heading 1")
        add_body(doc, body)
    set_core_properties(doc, TITLE, blinded=False)
    path = FILES / "IMIF20_v14_Title_Page.docx"
    doc.save(path)
    return path


def build_cover_letter() -> Path:
    doc = Document()
    configure_doc(doc, header="Cover letter | 18 July 2026")
    configure_compact_prose(doc, size=11, spacing=1.15, after=7)
    add_body(doc, "18 July 2026")
    add_body(doc, "Professor Gabriela Mustata Wilson")
    add_body(doc, "Editor-in-Chief")
    add_body(doc, "Informatics for Health and Social Care")
    add_body(doc, "Dear Professor Wilson,")
    add_body(doc, f"Please consider our manuscript, \"{TITLE},\" as a Research Paper in Informatics for Health and Social Care.")
    add_body(
        doc,
        "The manuscript addresses an information-representation problem: a country-level carbon-energy "
        "classification can be certain within one observation interval yet unsupported as a stable label "
        "across intervals. We separate these evidence dimensions and release time-indexed records containing "
        "complete state probabilities, provenance and a machine-readable claim ceiling."
    )
    add_body(
        doc,
        "Among 78 countries classified with high certainty in both 1990-2006 and 2007-2023, 49 had different "
        "states and state-distribution overlap no greater than 0.20. Prespecified simulation passed four of five "
        "gates but failed the genuine-shift sensitivity gate, so all empirical transition language is explicitly "
        "exploratory. The article makes no causal, mechanistic, policy-effect or permanent-country-type claim."
    )
    add_body(
        doc,
        "The informatics contribution concerns the representation, structure and lifecycle of public-health "
        "information: schema validation, reconstruction, failure injection and declared language permissions "
        "make an adverse validation result operational for downstream use. The study uses population-level "
        "public indicators rather than personal records or a deployed care system; we submit with awareness "
        "that the editor must assess this scope fit."
    )
    add_body(
        doc,
        "All six authors approved the journal, article type, author order, affiliations, emails, contributions "
        "and Zhenhan Li as the designated corresponding author. The prior Children submission, manuscript "
        "children-4469324, was rejected and is no longer under consideration; the manuscript is not under "
        "consideration elsewhere. Funding, competing-interest, ethics, data, code and AI-use declarations are "
        "included. No generative-image model was used for the research figures."
    )
    add_body(doc, "Sincerely,")
    add_body(doc, "Zhenhan Li")
    add_body(doc, "Designated corresponding author")
    add_body(doc, "lizhenhan20@gmail.com")
    set_core_properties(doc, "Cover letter for " + TITLE, blinded=False)
    path = FILES / "IMIF20_v14_Cover_Letter.docx"
    doc.save(path)
    return path


def copy_figures(main_legends: dict[int, str], supp_legends: dict[str, str]) -> tuple[list[Path], Path]:
    main_dir = FILES / "figures"
    supp_dir = FILES / "supplementary_figures"
    main_dir.mkdir(parents=True, exist_ok=True)
    supp_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    rows: list[list[str]] = []
    for number, stem in MAIN_FIGURES.items():
        for suffix in [".png", ".pdf", ".svg"]:
            dst = main_dir / f"Figure_{number}{suffix}"
            shutil.copy2(stem.with_suffix(suffix), dst)
            outputs.append(dst)
        rows.append([f"Figure {number}", main_legends[number].split(". ", 1)[0], main_legends[number]])
    for key, stem in SUPP_FIGURES.items():
        for suffix in [".png", ".pdf", ".svg"]:
            dst = supp_dir / f"Supplementary_Figure_{key}{suffix}"
            shutil.copy2(stem.with_suffix(suffix), dst)
            outputs.append(dst)
        rows.append([f"Supplementary Figure {key}", supp_legends[key].split(". ", 1)[0], supp_legends[key]])
    alt_path = FILES / "figure_alt_text.csv"
    with alt_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["figure", "short_title", "alt_text"])
        writer.writerows(rows)
    return outputs, alt_path


def build_supplement_zip() -> Path:
    path = FILES / "IMIF20_v14_Supplementary_Data.zip"
    members = [
        *sorted(SUPPLEMENTARY_TABLES.iterdir()),
        *sorted(FIGURE_SOURCE_DATA.iterdir()),
        ANALYSIS / "evidence_state_records.jsonl",
        ANALYSIS / "evidence_state_index.csv",
        ANALYSIS / "evidence_state_manifest.json",
        ANALYSIS / "simulation_gate.json",
        ANALYSIS / "simulation_gate_table.csv",
        ANALYSIS / "claim_gate_contract.md",
        ANALYSIS / "claim_gate_audit.csv",
        PACKAGE / "protocol" / "statistical_analysis_protocol.json",
        PACKAGE / "protocol" / "statistical_analysis_protocol.lock.json",
        ROOT / "schemas" / "v14_evidence_state.schema.json",
        ROOT / "scripts" / "phase25_build_evidence_states.py",
        ROOT / "scripts" / "phase25_verify_evidence_states.py",
        ROOT / "scripts" / "phase25_claim_gate_failure_injection.py",
        ROOT / "scripts" / "phase28_build_figures_tables.py",
    ]
    readme = PACKAGE / "supplementary_package_readme.txt"
    readme.write_text(
        "Supplementary data for v14 certainty-stability reconstruction.\n"
        "The package contains six labelled supplementary tables/data objects, figure source data, "
        "country evidence records, schema/protocol files and selected reproducibility scripts.\n"
        f"Public working repository: {GITHUB}\n"
        "The repository is not represented as a permanent DOI archive.\n",
        encoding="utf-8",
    )
    members.insert(0, readme)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for member in members:
            if member.is_file():
                archive.write(member, member.relative_to(ROOT))
    return path


def extract_abstract() -> str:
    text = SOURCE.read_text(encoding="utf-8")
    abstract = text.split("## Abstract", 1)[1].split("## Introduction", 1)[0].strip()
    abstract = re.sub(r"\*\*([^*]+):\*\*", r"\1:", abstract)
    return "\n\n".join(line.strip() for line in abstract.splitlines() if line.strip())


def write_portal_metadata(abstract_words: int, body_words: int) -> tuple[Path, Path]:
    author_lines = "\n".join(
        f"- {index}. {name} | affiliation {mark.rstrip('*†')} | {email}"
        for index, (name, mark, email) in enumerate(AUTHORS, 1)
    )
    md = f"""# IMIF20 v14 portal-fill sheet

## Article

- Journal: Informatics for Health and Social Care
- Article type: Research Paper
- Title: {TITLE}
- Running title: {RUNNING_TITLE}
- Keywords: {KEYWORDS}
- Abstract word count: {abstract_words}
- Main-text word count excluding abstract and references: approximately {body_words}

## Abstract

{extract_abstract()}

## Authors in portal order

{author_lines}

- Affiliation a: {AFFILIATION_A}
- Affiliation b: {AFFILIATION_B}
- Sole portal-designated corresponding author: Zhenhan Li, lizhenhan20@gmail.com
- Title-page co-correspondence note: Haoquan Zho, zhouhq@ustc.edu.cn

## Confirmed declarations

- Funding: {FUNDING}
- Competing interests: {COI}
- Ethics and consent: {ETHICS}
- Data and code: public World Bank primary data; broader repository documents public OWID assets; {GITHUB}; no permanent DOI archive claimed.
- Generative AI: {AI_DECLARATION}
- Exclusive-submission status: Children manuscript children-4469324 was rejected and is no longer under consideration.

## Confirmed publication route

- Publication agreement/open access: STANDARD NON-OPEN-ACCESS PUBLICATION. The author confirmed this choice on 18 July 2026. The journal's official page states that this standard route does not carry an APC.
- Suggested or opposed reviewers: supply only if the portal requires them; use verified real scholars and conflict screening, never invented identities.

## Stop boundary

Local files and local PDF proof are prepared. No upload, author approval, final declaration, or Submit action has been performed. Stop before final Submit.
"""
    md_path = PACKAGE / "IMIF20_v14_Portal_Metadata.md"
    md_path.write_text(md, encoding="utf-8")
    payload = {
        "journal": "Informatics for Health and Social Care",
        "article_type": "Research Paper",
        "title": TITLE,
        "running_title": RUNNING_TITLE,
        "keywords": [value.strip() for value in KEYWORDS.split(";")],
        "abstract": extract_abstract(),
        "authors": [
            {"order": i, "name": name, "affiliation": mark.rstrip("*†"), "email": email}
            for i, (name, mark, email) in enumerate(AUTHORS, 1)
        ],
        "corresponding_author": "Zhenhan Li",
        "co_correspondence_title_page_only": "Haoquan Zho",
        "funding": FUNDING,
        "competing_interests": COI,
        "ethics_and_consent": ETHICS,
        "ai_declaration": AI_DECLARATION,
        "data_code_repository": GITHUB,
        "open_access_choice": "STANDARD_NON_OPEN_ACCESS_NO_APC",
        "stop_boundary": "BEFORE_UPLOAD_APPROVAL_AND_FINAL_SUBMIT",
    }
    json_path = PACKAGE / "IMIF20_v14_Portal_Metadata.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return md_path, json_path


def write_audit_stub(path: Path, *, blinded: bool) -> Path:
    doc = Document(path)
    audit = {
        "file": str(path.relative_to(ROOT)),
        "design_preset": DESIGN_PRESET,
        "named_overrides": DESIGN_OVERRIDES,
        "paragraphs": len(doc.paragraphs),
        "tables": len(doc.tables),
        "inline_shapes": len(doc.inline_shapes),
        "core_author_blank": not bool(doc.core_properties.author) if blinded else None,
        "table_first_rows_marked_as_headers": all(
            table.rows[0]._tr.get_or_add_trPr().find(qn("w:tblHeader")) is not None
            for table in doc.tables
            if table.rows
        ),
        "status": "PENDING_PACKAGED_A11Y_AUDIT",
    }
    out = DOC_AUDITS / f"{path.stem}_a11y.json"
    out.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    return out


def write_manifest(paths: list[Path]) -> tuple[Path, Path]:
    records = [
        {"path": str(path.relative_to(PACKAGE)), "bytes": path.stat().st_size, "sha256": sha256(path)}
        for path in paths
    ]
    manifest = {
        "builder": "scripts/phase30_build_submission_package.py",
        "design_preset": DESIGN_PRESET,
        "named_overrides": DESIGN_OVERRIDES,
        "target_journal": "Informatics for Health and Social Care",
        "article_type": "Research Paper",
        "open_access_choice": "STANDARD_NON_OPEN_ACCESS_NO_APC",
        "stop_boundary": "before upload, author approval, final declarations and Submit",
        "files": records,
    }
    json_path = PACKAGE / "submission_build_manifest.json"
    json_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    csv_path = PACKAGE / "submission_file_inventory.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["file", "bytes", "sha256"])
        for record in records:
            writer.writerow([record["path"], record["bytes"], record["sha256"]])
    return json_path, csv_path


def main() -> None:
    FILES.mkdir(parents=True, exist_ok=True)
    DOC_AUDITS.mkdir(parents=True, exist_ok=True)
    text = SOURCE.read_text(encoding="utf-8")
    if not text.startswith("# " + TITLE):
        raise RuntimeError("Authoritative manuscript title differs from the locked title")
    abstract_words, body_words = source_counts(text)
    if not 150 <= abstract_words <= 300:
        raise RuntimeError(f"Unexpected abstract length: {abstract_words}")
    main_legends, supp_legends = parse_legends()
    if set(main_legends) != set(MAIN_FIGURES) or set(supp_legends) != set(SUPP_FIGURES):
        raise RuntimeError("Figure legend and file inventories differ")
    docs = [
        build_manuscript(),
        build_title_page(abstract_words, body_words),
        build_tables(),
        build_legends(main_legends, supp_legends),
        build_cover_letter(),
    ]
    figure_files, alt_file = copy_figures(main_legends, supp_legends)
    supplement = build_supplement_zip()
    metadata = list(write_portal_metadata(abstract_words, body_words))
    for path in docs:
        write_audit_stub(path, blinded="Blinded" in path.name or "Tables" in path.name or "Legends" in path.name)
    manifest_inputs = [*docs, supplement, alt_file, *metadata, *figure_files]
    write_manifest(manifest_inputs)


if __name__ == "__main__":
    main()
