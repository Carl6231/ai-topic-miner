#!/usr/bin/env python3
"""Build the IMIF20 method-revision submission package.

The builder keeps prose, tables, figures and audit outputs separable. It does
not interact with the journal portal and cannot perform a final submission.
"""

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
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reports" / "manuscript_package_v13_method_revision"
SOURCE = PACKAGE / "manuscript_source.md"
ANALYSIS = PACKAGE / "analysis"
TABLES = PACKAGE / "tables"
FIGURES = PACKAGE / "figures"
FILES = PACKAGE / "submission_files"
SUBMISSION_FIGURES = FILES / "figures"
SUBMISSION_SUPPLEMENT = FILES / "supplementary_figures"

TITLE = "Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023"
RUNNING_TITLE = "Child survival and carbon-energy trajectories"
KEYWORDS = "child survival; under-five mortality; carbon emissions; energy use; trajectory analysis; health informatics"
GITHUB = "https://github.com/Carl6231/ai-topic-miner"
DESIGN_PRESET = "narrative_proposal"
DESIGN_OVERRIDES = {
    "journal_manuscript": "Arial 10.5 pt; 1.33 lines; left aligned; black headings; Letter portrait with 1-inch margins",
    "journal_title_block": "proposal_centerpiece pattern adapted to scientific title-page metadata",
    "landscape_table_sheet": "Letter landscape; 1-inch margins; 9-inch fixed-width tables",
}
AI_DECLARATION = (
    "During revision, the authors used OpenAI Codex (GPT-5) to assist with code "
    "generation, statistical workflow implementation, language editing and document "
    "formatting. No generative-image model was used to create or alter research "
    "figures. The authors reviewed the relevant tool terms, confirmed suitability "
    "for publication, checked and revised all generated code and text, independently "
    "verified the analytical outputs and references, and take full responsibility "
    "for the originality, accuracy and integrity of the article. The AI tool is not "
    "listed as an author."
)

MAIN_FIGURES = {
    1: FIGURES / "Figure_0_auditable_method_workflow.png",
    2: FIGURES / "Figure_1_annual_trajectories_breakpoints.png",
    3: FIGURES / "Figure_2_uncertainty_benchmarks_time_validation.png",
    4: FIGURES / "Figure_4_kaya_panel_gamm.png",
}
SUPPLEMENTARY_FIGURES = {
    "S1": FIGURES / "Figure_3_simulation_recovery.png",
    "S2": FIGURES / "Figure_5_mixture_spatial.png",
    "S3": FIGURES / "Figure_6_causal_policy_gate.png",
}
TABLE_FILES = {
    1: TABLES / "Table_1_trajectory_states_uncertainty.csv",
    2: TABLES / "Table_2_benchmark_time_validation.csv",
    3: TABLES / "Table_3_simulation_recovery.csv",
    4: TABLES / "Table_4_kaya_panel_gamm.csv",
    5: TABLES / "Table_5_mixture_spatial.csv",
    6: TABLES / "Table_6_policy_identification_gate.csv",
}
TABLE_TITLES = {
    1: "Annual-trajectory states and paired block-bootstrap uncertainty",
    2: "Agreement with benchmark methods and alternative time windows",
    3: "Nine-state classification and breakpoint recovery in simulation",
    4: "Kaya decomposition and longitudinal associational models",
    5: "Latent trajectory structure and spatial dependence",
    6: "Carbon-pricing policy-design identification gate",
}
TABLE_WEIGHTS = {
    1: [1.55, 0.35, 1.15, 1.15, 1.0, 0.95, 0.65],
    2: [1.25, 1.65, 0.85, 0.4, 1.0, 0.75],
    3: [1.35, 0.85, 0.85, 0.85, 0.85, 0.85, 0.85, 0.85],
    4: [1.05, 1.75, 1.05, 1.05, 0.65, 0.65, 1.8],
    5: [1.1, 2.0, 1.65, 0.6, 0.45, 2.2],
    6: [1.9, 1.55, 1.45, 0.75, 2.55],
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def set_run_font(
    run,
    size: float = 10.5,
    *,
    bold: bool | None = None,
    italic: bool | None = None,
    color: str = "000000",
) -> None:
    run.font.name = "Arial"
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:ascii"), "Arial")
    rfonts.set(qn("w:hAnsi"), "Arial")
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
    set_run_font(run, 8.5, color="666666")


def configure_styles(doc: Document, *, landscape: bool = False) -> None:
    for section in doc.sections:
        if landscape:
            section.orientation = WD_ORIENT.LANDSCAPE
            section.page_width = Inches(11)
            section.page_height = Inches(8.5)
        else:
            section.page_width = Inches(8.5)
            section.page_height = Inches(11)
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)
        section.header_distance = Inches(0.492)
        section.footer_distance = Inches(0.492)
        add_page_number(section)

    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:ascii"), "Arial")
    normal._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), "Arial")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    normal.paragraph_format.line_spacing = 1.33
    normal.paragraph_format.widow_control = True

    style_tokens = {
        "Title": (16, 0, 10),
        "Heading 1": (14, 16, 8),
        "Heading 2": (11.5, 12, 6),
    }
    for name, (size, before, after) in style_tokens.items():
        style = doc.styles[name]
        style.font.name = "Arial"
        style._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:ascii"), "Arial")
        style._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), "Arial")
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.bold = True
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True


def set_core_properties(doc: Document, title: str, *, blinded: bool) -> None:
    properties = doc.core_properties
    properties.title = title
    properties.subject = "Research Paper"
    properties.keywords = KEYWORDS
    properties.author = "" if blinded else "Zhenhan Li"
    properties.last_modified_by = ""
    properties.category = ""
    properties.comments = ""


def add_body(
    doc: Document,
    text: str,
    *,
    label: str | None = None,
    size: float = 10.5,
    alignment: int | None = None,
) -> None:
    paragraph = doc.add_paragraph()
    if alignment is not None:
        paragraph.alignment = alignment
    if label:
        run = paragraph.add_run(label)
        set_run_font(run, size, bold=True)
    run = paragraph.add_run(text)
    set_run_font(run, size)


def extract_legends(lines: list[str]) -> tuple[dict[int, str], dict[str, str]]:
    main: dict[int, str] = {}
    supplementary: dict[str, str] = {}
    in_legends = False
    for raw in lines:
        line = raw.strip()
        if line == "## Figure legends":
            in_legends = True
            continue
        if not in_legends or not line:
            continue
        match = re.match(r"Figure (\d+)\.\s+(.*)", line)
        if match:
            main[int(match.group(1))] = match.group(2)
            continue
        match = re.match(r"Supplementary Figure (S\d+)\.\s+(.*)", line)
        if match:
            supplementary[match.group(1)] = match.group(2)
    return main, supplementary


def add_labeled_paragraph(doc: Document, text: str, *, reference: bool = False) -> None:
    paragraph = doc.add_paragraph()
    match = re.match(r"^([^:]{1,80}:)\s+(.*)$", text)
    labels = {"Objective", "Participants", "Methods", "Results", "Conclusion", "Keywords"}
    if match and match.group(1).rstrip(":") in labels:
        first = paragraph.add_run(match.group(1) + " ")
        set_run_font(first, 10.5, bold=True)
        second = paragraph.add_run(match.group(2))
        set_run_font(second, 10.5)
    else:
        run = paragraph.add_run(text)
        set_run_font(run, 9.5 if reference else 10.5)
    if reference:
        paragraph.paragraph_format.left_indent = Inches(0.22)
        paragraph.paragraph_format.first_line_indent = Inches(-0.22)
        paragraph.paragraph_format.space_after = Pt(4)
        paragraph.paragraph_format.line_spacing = 1.15


def add_caption(doc: Document, label: str, legend: str, *, size: float = 8.5) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(8)
    first = paragraph.add_run(label + ". ")
    set_run_font(first, size, bold=True)
    second = paragraph.add_run(legend)
    set_run_font(second, size)


def add_figure(doc: Document, number: int, legend: str) -> None:
    if number != 1:
        doc.add_page_break()
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    path = MAIN_FIGURES[number]
    width = Inches(6.35 if number == 1 else 5.75)
    picture = paragraph.add_run().add_picture(str(path), width=width)
    picture._inline.docPr.set("title", f"Figure {number}")
    picture._inline.docPr.set("descr", legend)
    add_caption(doc, f"Figure {number}", legend)


def add_table_placeholder(doc: Document, number: int) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(10)
    paragraph.paragraph_format.space_after = Pt(10)
    run = paragraph.add_run(f"[Table {number} near here]")
    set_run_font(run, 10, bold=True, color="555555")


def source_word_counts(lines: list[str]) -> tuple[int, int]:
    text = "\n".join(lines)
    abstract = text.split("## Abstract", 1)[1].split("Keywords:", 1)[0]
    abstract = re.sub(r"^(Objective|Participants|Methods|Results|Conclusion):\s*", "", abstract, flags=re.M)
    abstract_words = len(re.findall(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", abstract))
    main = text.split("## Introduction", 1)[1].split("## References", 1)[0]
    main = re.sub(r"\{\{(?:FIGURE|TABLE)_\d+\}\}", "", main)
    body_words = len(re.findall(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", main))
    return abstract_words, body_words


def build_manuscript(lines: list[str], legends: dict[int, str]) -> Path:
    doc = Document()
    configure_styles(doc)
    reference_mode = False
    in_legends = False
    for raw in lines:
        line = raw.strip()
        if line == "## Figure legends":
            in_legends = True
            continue
        if in_legends or not line:
            continue
        if line.startswith("# "):
            paragraph = doc.add_paragraph(style="Title")
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = paragraph.add_run(line[2:])
            set_run_font(run, 16, bold=True)
            sub = doc.add_paragraph()
            sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_run_font(sub.add_run("Research Paper"), 10, italic=True, color="555555")
            continue
        if line.startswith("## "):
            heading = line[3:]
            reference_mode = heading == "References"
            doc.add_paragraph(heading, style="Heading 1")
            continue
        if line.startswith("### "):
            doc.add_paragraph(line[4:], style="Heading 2")
            continue
        match = re.fullmatch(r"\{\{FIGURE_(\d+)\}\}", line)
        if match:
            number = int(match.group(1))
            add_figure(doc, number, legends[number])
            continue
        match = re.fullmatch(r"\{\{TABLE_(\d+)\}\}", line)
        if match:
            add_table_placeholder(doc, int(match.group(1)))
            continue
        add_labeled_paragraph(doc, line, reference=reference_mode)

    set_core_properties(doc, TITLE, blinded=True)
    path = FILES / "IMIF20_Method_Revision_Manuscript_v1.docx"
    doc.save(path)
    return path


def set_cell_margins(cell, top: int = 80, bottom: int = 80, start: int = 120, end: int = 120) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    margins = tc_pr.find(qn("w:tcMar"))
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tc_pr.append(margins)
    for side, value in {"top": top, "bottom": bottom, "start": start, "end": end}.items():
        node = margins.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_cell_border(cell, edge: str, value: str, *, size: int = 8) -> None:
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
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), "000000")


def set_repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    node = OxmlElement("w:tblHeader")
    node.set(qn("w:val"), "true")
    tr_pr.append(node)


def set_table_geometry(table, weights: list[float], width_dxa: int = 12600) -> None:
    total = sum(weights)
    widths = [round(width_dxa * weight / total) for weight in weights]
    widths[-1] += width_dxa - sum(widths)
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table_pr = table._tbl.tblPr
    for tag, value in (("w:tblW", width_dxa), ("w:tblInd", 120)):
        node = table_pr.find(qn(tag))
        if node is None:
            node = OxmlElement(tag)
            table_pr.append(node)
        node.set(qn("w:type"), "dxa")
        node.set(qn("w:w"), str(value))
    layout = table_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        table_pr.append(layout)
    layout.set(qn("w:type"), "fixed")
    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)
    for row_index, row in enumerate(table.rows):
        for column_index, cell in enumerate(row.cells):
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tc_pr = cell._tc.get_or_add_tcPr()
            tcw = tc_pr.find(qn("w:tcW"))
            if tcw is None:
                tcw = OxmlElement("w:tcW")
                tc_pr.append(tcw)
            tcw.set(qn("w:type"), "dxa")
            tcw.set(qn("w:w"), str(widths[column_index]))
            set_cell_margins(cell)
            for edge in ("left", "right", "insideH", "insideV"):
                set_cell_border(cell, edge, "nil")
            set_cell_border(cell, "top", "single" if row_index == 0 else "nil", size=10)
            set_cell_border(cell, "bottom", "single" if row_index in {0, len(table.rows) - 1} else "nil", size=8 if row_index == 0 else 10)


def add_table(doc: Document, number: int, notes: dict[str, str]) -> None:
    if number > 1:
        doc.add_page_break()
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.left_indent = Inches(0)
    title.paragraph_format.right_indent = Inches(0)
    title.paragraph_format.keep_with_next = True
    set_run_font(title.add_run(f"Table {number}. "), 11, bold=True)
    set_run_font(title.add_run(TABLE_TITLES[number]), 11, bold=True)
    frame = pd.read_csv(TABLE_FILES[number], dtype=str, keep_default_na=False)
    table = doc.add_table(rows=1, cols=len(frame.columns))
    set_repeat_header(table.rows[0])
    for index, header in enumerate(frame.columns):
        paragraph = table.rows[0].cells[index].paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        set_run_font(paragraph.add_run(str(header)), 8, bold=True)
    for values in frame.itertuples(index=False, name=None):
        cells = table.add_row().cells
        for index, value in enumerate(values):
            paragraph = cells[index].paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT if index in {0, 1, len(values) - 1} else WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            visible = str(value).replace("_", "_\u200b").replace("|", "|\u200b")
            set_run_font(paragraph.add_run(visible), 7.6)
    set_table_geometry(table, TABLE_WEIGHTS[number])
    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(4)
    note.paragraph_format.space_after = Pt(6)
    note.paragraph_format.line_spacing = 1.0
    set_run_font(note.add_run("Note. "), 8, bold=True)
    set_run_font(note.add_run(notes[f"Table {number}"]), 8)


def build_tables() -> Path:
    doc = Document()
    configure_styles(doc, landscape=True)
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(title.add_run("Tables"), 16, bold=True)
    notes = json.loads((TABLES / "table_notes.json").read_text(encoding="utf-8"))
    for number in range(1, 7):
        add_table(doc, number, notes)
    set_core_properties(doc, "Tables for " + TITLE, blinded=True)
    path = FILES / "IMIF20_Method_Revision_Tables_v1.docx"
    doc.save(path)
    return path


def build_legends(main: dict[int, str], supplementary: dict[str, str]) -> Path:
    doc = Document()
    configure_styles(doc)
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(title.add_run("Figure legends"), 16, bold=True)
    for number in range(1, 5):
        add_caption(doc, f"Figure {number}", main[number], size=9.5)
    for key in ["S1", "S2", "S3"]:
        add_caption(doc, f"Supplementary Figure {key}", supplementary[key], size=9.5)
    set_core_properties(doc, "Figure legends for " + TITLE, blinded=True)
    path = FILES / "IMIF20_Method_Revision_Figure_Legends_v1.docx"
    doc.save(path)
    return path


def build_title_page(abstract_words: int, body_words: int) -> Path:
    doc = Document()
    configure_styles(doc)
    add_body(doc, "Informatics for Health and Social Care | Research Paper", size=10, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(10)
    title.paragraph_format.space_after = Pt(14)
    set_run_font(title.add_run(TITLE), 18, bold=True)
    authors = doc.add_paragraph()
    authors.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for text, mark in [
        ("Huifang Zhang", "a"),
        (", Mingwu Chen", "a"),
        (", Jiahua Pan", "a"),
        (", Xuzhong Zhang", "a"),
        (", Zhenhan Li", "b*"),
        (", Haoquan Zho", "a†"),
    ]:
        set_run_font(authors.add_run(text), 10.5)
        sup = authors.add_run(mark)
        set_run_font(sup, 8)
        sup.font.superscript = True
    add_body(doc, "Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, No. 17 Lujiang Road, Luyang District, Hefei 230001, Anhui, China.", label="a ")
    add_body(doc, "Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China.", label="b ")
    add_body(doc, "Zhenhan Li, Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, Guangzhou 510260, Guangdong, China. Email: lizhenhan20@gmail.com.", label="* Designated corresponding author: ")
    add_body(doc, "Haoquan Zho, Department of Pediatrics, The First Affiliated Hospital of USTC, Hefei 230001, Anhui, China. Email: zhouhq@ustc.edu.cn. Zhenhan Li remains the sole journal-designated corresponding author.", label="† Co-correspondence note: ")
    add_body(doc, "Huifang Zhang, zhangjiang1024@163.com; Mingwu Chen, chenmingwu01@163.com; Jiahua Pan, panjiahua1960@qq.com; Xuzhong Zhang, zhxzhong1983@163.com; Zhenhan Li, lizhenhan20@gmail.com; Haoquan Zho, zhouhq@ustc.edu.cn.", label="Author emails: ")
    add_body(doc, RUNNING_TITLE, label="Running title: ")
    add_body(doc, KEYWORDS, label="Keywords: ")
    add_body(doc, f"Abstract: {abstract_words}; main text excluding abstract and references: approximately {body_words}; main figures: 4; supplementary figures: 3; tables: 6.", label="Counts: ")
    doc.add_paragraph("Authors' contributions", style="Heading 1")
    add_body(doc, "Conceptualization, methodology, data curation, formal analysis, visualization, and writing - original draft: Zhenhan Li. Clinical interpretation: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, and Haoquan Zho. Writing - review and editing: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, Zhenhan Li, and Haoquan Zho. Supervision: Haoquan Zho. All authors read and approved the final manuscript.")
    doc.add_paragraph("Funding", style="Heading 1")
    add_body(doc, "This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.")
    doc.add_paragraph("Competing interests", style="Heading 1")
    add_body(doc, "The authors declare no competing interests.")
    doc.add_paragraph("Ethics and informed consent", style="Heading 1")
    add_body(doc, "Not applicable. The study used only public, non-identifiable national annual data and did not involve human participants, identifiable personal information, informed consent or ethics approval.")
    doc.add_paragraph("Declaration of generative AI", style="Heading 1")
    add_body(doc, AI_DECLARATION)
    set_core_properties(doc, TITLE, blinded=False)
    path = FILES / "IMIF20_Method_Revision_Title_Page_v1.docx"
    doc.save(path)
    return path


def build_cover_letter() -> Path:
    doc = Document()
    configure_styles(doc)
    add_body(doc, "Dear Editor,")
    add_body(doc, f"Please consider our manuscript, \"{TITLE},\" as a Research Paper in Informatics for Health and Social Care.")
    add_body(doc, "The revision presents an auditable information-transformation framework for public child-survival, carbon and energy indicators. Complete 1990-2023 annual trajectories are represented by a constrained linear or one-breakpoint model, an explicit practical-stability band, magnitude and shape fields, and paired block-bootstrap membership probabilities. Benchmark methods, time windows and simulation reveal where a country label is robust and where it is not.")
    add_body(doc, "The informatics contribution is reinforced by a JSON Schema, country-level JSON Lines records, input and output hashes, and automated validation. Kaya accounting, fixed-effects and nonlinear longitudinal models, Gaussian-mixture trajectories and spatial models are reported behind an associational boundary. A matched carbon-pricing design returned NOT_IDENTIFIED because balance and pretrend gates failed; the manuscript makes no causal policy-effect claim.")
    add_body(doc, "We believe this work is relevant to the journal's interest in how health-related data are collected, transformed and made useful. We also recognize the remaining scope risk: the study uses population-level public indicators rather than personal care records or a clinical information system, and we invite editorial assessment on that basis.")
    add_body(doc, "All six authors approved the target journal, author order, affiliations, emails, contribution statement and designated corresponding author. The prior Children submission (children-4469324) was rejected and is no longer under consideration, so this manuscript is not under review elsewhere. The authors selected the standard publishing agreement. Funding, competing-interest, ethics, data, code and generative-AI declarations are included.")
    add_body(doc, "Sincerely,")
    add_body(doc, "Zhenhan Li")
    add_body(doc, "Designated corresponding author")
    add_body(doc, "lizhenhan20@gmail.com")
    set_core_properties(doc, "Cover letter for " + TITLE, blinded=False)
    path = FILES / "IMIF20_Method_Revision_Cover_Letter_v1.docx"
    doc.save(path)
    return path


def copy_figures() -> list[Path]:
    SUBMISSION_FIGURES.mkdir(parents=True, exist_ok=True)
    SUBMISSION_SUPPLEMENT.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    for number, source in MAIN_FIGURES.items():
        for suffix in (".png", ".pdf"):
            src = source.with_suffix(suffix)
            dst = SUBMISSION_FIGURES / f"Figure_{number}{suffix}"
            shutil.copy2(src, dst)
            outputs.append(dst)
    for key, source in SUPPLEMENTARY_FIGURES.items():
        for suffix in (".png", ".pdf"):
            src = source.with_suffix(suffix)
            dst = SUBMISSION_SUPPLEMENT / f"Supplementary_Figure_{key}{suffix}"
            shutil.copy2(src, dst)
            outputs.append(dst)
    return outputs


def build_supplement_zip() -> Path:
    path = FILES / "IMIF20_Method_Revision_Supplementary_Data_v1.zip"
    members = [
        *sorted(ANALYSIS.iterdir()),
        *sorted(TABLES.iterdir()),
        ROOT / "schemas" / "advanced_country_audit.schema.json",
        ROOT / "src" / "topic_miner" / "advanced_methods.py",
        ROOT / "src" / "topic_miner" / "causal_policy.py",
        ROOT / "scripts" / "phase16_advanced_methods.py",
        ROOT / "scripts" / "phase17_causal_policy_design.py",
        ROOT / "scripts" / "phase18_method_revision_figures.py",
        ROOT / "scripts" / "phase19_method_flow_schematic.py",
        ROOT / "scripts" / "phase20_method_revision_tables.py",
        ROOT / "tests" / "test_advanced_methods.py",
        ROOT / "tests" / "test_causal_policy.py",
        ROOT / "data" / "raw" / "worldbank_carbon_pricing" / "verified_country_policy_adoption_2026.csv",
        ROOT / "data" / "raw" / "worldbank_carbon_pricing" / "source_manifest.json",
    ]
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for member in members:
            if member.is_file():
                archive.write(member, member.relative_to(ROOT))
    return path


def write_metadata(abstract_words: int, body_words: int) -> Path:
    text = f"""# Informatics for Health and Social Care portal metadata - method revision

## Article

- Type: Research Paper
- Title: {TITLE}
- Running title: {RUNNING_TITLE}
- Keywords: {KEYWORDS}
- Structured abstract: {abstract_words} words
- Main-text word count excluding abstract and references: approximately {body_words}
- Main figures: 4; supplementary figures: 3; editable tables: 6

## Correspondence

- Portal and publishing-agreement corresponding author: Zhenhan Li, lizhenhan20@gmail.com
- Title-page co-correspondence note: Haoquan Zho, zhouhq@ustc.edu.cn

## Declarations

- Funding: This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.
- Competing interests: The authors declare no competing interests.
- Ethics and informed consent: not applicable; public, non-identifiable national annual data only.
- Data and code: World Bank, Our World in Data, Natural Earth and {GITHUB}
- Generative AI: {AI_DECLARATION}
- Publishing choice: standard publishing agreement.
- Exclusive submission: Children manuscript children-4469324 was rejected and is no longer under consideration.

## Identification and scope boundaries

- Primary study: descriptive ecological screening.
- Panel, GAMM, mixture and spatial extensions: associational only.
- Carbon-pricing design: NOT_IDENTIFIED because maximum absolute SMD was 0.752 and the joint primary pretrend test had p=0.0076.
- Journal fit: the manuscript emphasizes information transformation, provenance and reusable public-health audit records, but population-level rather than personal care data remain a desk-fit risk.

## Stop boundary

The files are staged for PDF preflight only. No final portal declaration or Submit control has been used.
"""
    path = PACKAGE / "IMIF20_Method_Revision_Portal_Metadata.md"
    path.write_text(text, encoding="utf-8")
    return path


def write_build_manifest(paths: list[Path]) -> Path:
    payload = {
        "builder": "scripts/build_imif20_method_revision.py",
        "design_preset": DESIGN_PRESET,
        "named_overrides": DESIGN_OVERRIDES,
        "stop_boundary": "before final portal declarations and Submit",
        "files": [
            {
                "path": str(path.relative_to(ROOT)),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for path in paths
        ],
    }
    path = PACKAGE / "submission_build_manifest.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def main() -> None:
    FILES.mkdir(parents=True, exist_ok=True)
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    main_legends, supplementary_legends = extract_legends(lines)
    abstract_words, body_words = source_word_counts(lines)
    if abstract_words != 200:
        raise RuntimeError(f"Structured abstract must be 200 words, found {abstract_words}")
    if set(main_legends) != set(MAIN_FIGURES):
        raise RuntimeError("Main figure legends and files differ")
    if set(supplementary_legends) != set(SUPPLEMENTARY_FIGURES):
        raise RuntimeError("Supplementary figure legends and files differ")
    paths = [
        build_manuscript(lines, main_legends),
        build_title_page(abstract_words, body_words),
        build_tables(),
        build_legends(main_legends, supplementary_legends),
        build_cover_letter(),
        build_supplement_zip(),
        write_metadata(abstract_words, body_words),
        *copy_figures(),
    ]
    write_build_manifest(paths)
    with (PACKAGE / "submission_file_inventory.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["file", "bytes", "sha256"])
        for path in paths:
            writer.writerow([path.relative_to(PACKAGE), path.stat().st_size, sha256(path)])


if __name__ == "__main__":
    main()
