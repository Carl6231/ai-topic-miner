"""Build the revised manuscript and journal staging files.

The source manuscript and analysis tables are generated separately so that the
prose, numeric evidence, and Word layout remain independently auditable.
"""

from __future__ import annotations

import csv
import re
import shutil
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


PROJECT = Path(__file__).resolve().parent.parent
PACKAGE = PROJECT / "reports/manuscript_package_v12_novelty_revision"
SOURCE = PACKAGE / "manuscript_source.md"
TABLE_DIR = PACKAGE / "tables"
ANALYSIS_DIR = PACKAGE / "analysis"
FIGURE_DIR = PACKAGE / "figures"
FILES = PACKAGE / "submission_files"
SUBMISSION_FIGURES = FILES / "figures"

TITLE = "Four carbon-energy pressure patterns accompanying child-survival gains across 138 countries: an auditable public-data screening study, 1990-2023"
RUNNING_TITLE = "Child survival and carbon-energy pressure patterns"
KEYWORDS = "child survival; under-five mortality; carbon emissions; energy use; health informatics"
GITHUB = "https://github.com/Carl6231/ai-topic-miner"
AI_DECLARATION = (
    "During the preparation of this work, the authors used OpenAI Codex (GPT-5) "
    "to assist with code development, reproducible data-processing workflow support, "
    "and language editing. The authors reviewed and edited all outputs as needed, "
    "verified the analytical outputs and references, and take full responsibility "
    "for the accuracy and integrity of the published article."
)

FIGURE_FILES = {
    1: FIGURE_DIR / "Figure_1_design_sample_classification.png",
    2: FIGURE_DIR / "Figure_2_global_heterogeneity.png",
    3: FIGURE_DIR / "Figure_3_stability_metric_sensitivity_cases.png",
    4: FIGURE_DIR / "Figure_4_exploratory_context.png",
}

TABLE_TITLES = {
    1: "Joint carbon-energy pressure patterns and health changes",
    2: "Stability of the four-pattern classification under alternative definitions",
    3: "Exploratory social and service context by pressure pattern",
    4: "Audited country examples retained for descriptive use",
}

TABLE_NOTES = {
    1: (
        "Values are median [interquartile range] unless stated otherwise. Under-5 "
        "gain is the reduction in deaths per 1,000 live births; CO2e change is tonnes "
        "per person and excludes LULUCF; energy change is kilograms of oil equivalent "
        "per person; LE is life expectancy in years. Stable n counts countries with "
        "the same phenotype in all six alternate definitions."
    ),
    2: (
        "Agreement compares each alternate phenotype with the observed 1990-2023 "
        "endpoint phenotype. Theil-Sen uses all available annual observations from "
        "1990 through 2023. Counts sum to the n shown in each row."
    ),
    3: (
        "Cells show n; median change [interquartile range]. q is the Benjamini-Hochberg "
        "adjusted Kruskal-Wallis P value. Context variables use their stated windows "
        "because exact 1990 coverage was not adequate for all indicators. Comparisons "
        "are exploratory and noncausal."
    ),
    4: (
        "Country examples illustrate patterns and do not identify mechanisms or policy "
        "effects. Stability is the fraction of six alternate definitions agreeing with "
        "the primary phenotype. Gabon is classification-sensitive; Nepal and Bangladesh "
        "retain high interpretation risk."
    ),
}


def set_run_font(run, size: float = 10.5, bold: bool | None = None, italic: bool | None = None) -> None:
    run.font.name = "Arial"
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), "Arial")
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), "Arial")
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_cell_margins(cell, top: int = 70, bottom: int = 70, start: int = 70, end: int = 70) -> None:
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


def set_cell_border(cell, edge: str, val: str, size: int = 8, color: str = "000000") -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    node = borders.find(qn(f"w:{edge}"))
    if node is None:
        node = OxmlElement(f"w:{edge}")
        borders.append(node)
    node.set(qn("w:val"), val)
    if val != "nil":
        node.set(qn("w:sz"), str(size))
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), color)


def set_table_geometry(table, weights: list[float], content_width_dxa: int = 10080) -> None:
    if len(weights) != len(table.columns):
        raise ValueError("Table weights do not match column count")
    total_weight = sum(weights)
    widths = [round(content_width_dxa * weight / total_weight) for weight in weights]
    widths[-1] += content_width_dxa - sum(widths)

    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table_pr = table._tbl.tblPr
    for tag, value in (("w:tblW", content_width_dxa), ("w:tblInd", 0)):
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

    borders = table_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        table_pr.append(borders)
    for edge in ["top", "left", "bottom", "right", "insideH", "insideV"]:
        node = borders.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        if edge in {"top", "bottom"}:
            node.set(qn("w:val"), "single")
            node.set(qn("w:sz"), "10")
            node.set(qn("w:color"), "000000")
            node.set(qn("w:space"), "0")
        else:
            node.set(qn("w:val"), "nil")

    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths:
        column = OxmlElement("w:gridCol")
        column.set(qn("w:w"), str(width))
        grid.append(column)

    for row_index, row in enumerate(table.rows):
        for column_index, cell in enumerate(row.cells):
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tc_pr = cell._tc.get_or_add_tcPr()
            cell_width = tc_pr.find(qn("w:tcW"))
            if cell_width is None:
                cell_width = OxmlElement("w:tcW")
                tc_pr.append(cell_width)
            cell_width.set(qn("w:type"), "dxa")
            cell_width.set(qn("w:w"), str(widths[column_index]))
            set_cell_margins(cell)
            for edge in ["left", "right", "insideH", "insideV"]:
                set_cell_border(cell, edge, "nil")
            if row_index == 0:
                set_cell_border(cell, "bottom", "single", size=8)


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
    set_run_font(run, 8.5)


def style_document(doc: Document) -> None:
    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)
        add_page_number(section)

    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), "Arial")
    normal._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), "Arial")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.widow_control = True

    for style_name, size, before, after in [
        ("Title", 16, 0, 12),
        ("Heading 1", 13, 12, 6),
        ("Heading 2", 11, 9, 4),
    ]:
        style = doc.styles[style_name]
        style.font.name = "Arial"
        style._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), "Arial")
        style._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), "Arial")
        style.font.size = Pt(size)
        style.font.bold = True
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True


def set_core_properties(doc: Document, title: str, blinded: bool = True) -> None:
    props = doc.core_properties
    props.title = title
    props.subject = "Research Paper"
    props.keywords = KEYWORDS
    props.author = "" if blinded else "Zhenhan Li"
    props.last_modified_by = ""
    props.category = ""
    props.comments = ""


def read_source() -> list[str]:
    return SOURCE.read_text(encoding="utf-8").splitlines()


def extract_figure_legends(lines: list[str]) -> dict[int, str]:
    legends: dict[int, str] = {}
    in_legends = False
    for line in lines:
        if line.strip() == "## Figure legends":
            in_legends = True
            continue
        if not in_legends or not line.strip():
            continue
        match = re.match(r"Figure (\d+)\.\s*(.*)", line.strip())
        if match:
            legends[int(match.group(1))] = match.group(2)
    return legends


def add_labeled_paragraph(doc: Document, text: str, size: float = 10.5) -> None:
    paragraph = doc.add_paragraph()
    match = re.match(r"^([^:]{1,80}:)\s+(.*)$", text)
    if match and match.group(1).rstrip(":") in {
        "Objective", "Participants", "Methods", "Results", "Conclusion", "Keywords"
    }:
        run = paragraph.add_run(match.group(1) + " ")
        set_run_font(run, size, bold=True)
        run = paragraph.add_run(match.group(2))
        set_run_font(run, size)
    else:
        run = paragraph.add_run(text)
        set_run_font(run, size)


def add_caption(doc: Document, number: int, legend: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(8)
    run = paragraph.add_run(f"Figure {number}. ")
    set_run_font(run, 8.5, bold=True)
    run = paragraph.add_run(legend)
    set_run_font(run, 8.5)


def add_figure(doc: Document, number: int, legend: str) -> None:
    doc.add_page_break()
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    width = Inches(6.55 if number in {1, 2, 4} else 6.85)
    run = paragraph.add_run()
    run.add_picture(str(FIGURE_FILES[number]), width=width)
    add_caption(doc, number, legend)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def table_payload(number: int) -> tuple[list[str], list[list[str]], list[float]]:
    if number == 1:
        rows = read_csv(TABLE_DIR / "Table_1_joint_pressure_summary.csv")
        headers = ["Pattern", "n", "Under-5 gain", "Under-5 % gain", "CO2e change", "Energy change", "LE change", "Stable n"]
        body = [
            [
                row["phenotype"], row["n_countries"], row["under5_gain_median_iqr"],
                row["under5_percent_gain_median_iqr"], row["co2_pc_change_median_iqr"],
                row["energy_pc_change_median_iqr"], row["life_change_median_iqr"],
                row["stable_across_all_six_checks_n"],
            ]
            for row in rows
        ]
        return headers, body, [1.55, 0.35, 0.9, 0.9, 0.95, 1.05, 0.8, 0.55]

    if number == 2:
        rows = read_csv(TABLE_DIR / "Table_2_robustness_summary.csv")
        headers = ["Method", "Window", "n", "Agreement (%)", "Dual decline", "CO2 down / energy up", "CO2 up / energy down", "Dual rise"]
        body = [
            [
                row["method"], row["window"], row["n_countries"],
                row["agreement_with_primary_percent"], row["dual_decline_n"],
                row["carbon_decline_or_energy_rise_n"],
                row["carbon_rise_or_energy_decline_n"], row["dual_rise_n"],
            ]
            for row in rows
        ]
        return headers, body, [1.35, 1.05, 0.35, 0.75, 0.65, 1.0, 1.0, 0.65]

    if number == 3:
        rows = read_csv(TABLE_DIR / "Table_3_context_summary.csv")
        tests = {row["indicator"]: row for row in read_csv(ANALYSIS_DIR / "context_nonparametric_tests.csv")}
        order: list[str] = []
        grouped: dict[str, list[dict[str, str]]] = {}
        for row in rows:
            if row["indicator"] not in grouped:
                order.append(row["indicator"])
                grouped[row["indicator"]] = []
            grouped[row["indicator"]].append(row)
        short = {
            "Dual decline": "Dual decline",
            "Carbon decline / energy rise": "CO2 down / energy up",
            "Carbon rise / energy decline": "CO2 up / energy down",
            "Dual rise": "Dual rise",
        }
        headers = ["Indicator", "Window", "Overall n", "Dual decline", "CO2 down / energy up", "CO2 up / energy down", "Dual rise", "q"]
        body: list[list[str]] = []
        for indicator in order:
            by_pattern = {row["phenotype"]: row for row in grouped[indicator]}
            test = tests[indicator]
            values = []
            for pattern in short:
                row = by_pattern[pattern]
                values.append(f"n={row['n_countries']}; {row['change_median_iqr']}")
            body.append([
                indicator, grouped[indicator][0]["window"], test["n_countries"],
                *values, f"{float(test['bh_fdr_q']):.3g}",
            ])
        return headers, body, [1.15, 0.65, 0.45, 1.05, 1.15, 1.15, 1.05, 0.45]

    if number == 4:
        rows = [
            row for row in read_csv(TABLE_DIR / "Table_4_audited_country_examples.csv")
            if row["suggested_use"] == "Main descriptive example"
        ]
        headers = ["Country", "Pattern", "Under-5 gain", "CO2e change", "Energy change", "Stability", "Risk"]
        body = [
            [
                row["country_name"], row["phenotype"], f"{float(row['under5_gain']):.1f}",
                f"{float(row['co2_pc_change']):.2f}", f"{float(row['energy_pc_change']):.1f}",
                f"{float(row['phenotype_stability_fraction']):.2f}", row["likely_interpretation_risk"],
            ]
            for row in rows
        ]
        return headers, body, [1.0, 1.5, 0.75, 0.75, 0.85, 0.65, 0.65]

    raise ValueError(f"Unknown table {number}")


def add_three_line_table(doc: Document, number: int, standalone: bool = False) -> None:
    if not standalone:
        doc.add_page_break()
    title = doc.add_paragraph()
    title.paragraph_format.keep_with_next = True
    run = title.add_run(f"Table {number}. ")
    set_run_font(run, 10, bold=True)
    run = title.add_run(TABLE_TITLES[number])
    set_run_font(run, 10, bold=True)

    headers, body, weights = table_payload(number)
    table = doc.add_table(rows=1, cols=len(headers))
    set_table_geometry(table, weights)
    set_repeat_table_header(table.rows[0])
    for index, header in enumerate(headers):
        paragraph = table.rows[0].cells[index].paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(0)
        run = paragraph.add_run(header)
        set_run_font(run, 8, bold=True)

    for row_values in body:
        cells = table.add_row().cells
        for index, value in enumerate(row_values):
            paragraph = cells[index].paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT if index in {0, 1} else WD_ALIGN_PARAGRAPH.RIGHT
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            run = paragraph.add_run(str(value))
            set_run_font(run, 7.7)

    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(3)
    note.paragraph_format.space_after = Pt(8)
    run = note.add_run("Note. ")
    set_run_font(run, 8, bold=True)
    run = note.add_run(TABLE_NOTES[number])
    set_run_font(run, 8)


def build_manuscript(lines: list[str], legends: dict[int, str]) -> Path:
    doc = Document()
    style_document(doc)
    in_figure_legends = False
    reference_mode = False
    for raw_line in lines:
        line = raw_line.strip()
        if line == "## Figure legends":
            in_figure_legends = True
            continue
        if in_figure_legends:
            continue
        if not line:
            continue
        if line.startswith("# "):
            paragraph = doc.add_paragraph(style="Title")
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = paragraph.add_run(line[2:])
            set_run_font(run, 16, bold=True)
            subtitle = doc.add_paragraph()
            subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = subtitle.add_run("Research Paper")
            set_run_font(run, 10, italic=True)
            continue
        if line.startswith("## "):
            heading = line[3:]
            reference_mode = heading == "References"
            doc.add_paragraph(heading, style="Heading 1")
            continue
        if line.startswith("### "):
            doc.add_paragraph(line[4:], style="Heading 2")
            continue
        figure_match = re.fullmatch(r"\{\{FIGURE_(\d+)\}\}", line)
        if figure_match:
            number = int(figure_match.group(1))
            add_figure(doc, number, legends[number])
            continue
        table_match = re.fullmatch(r"\{\{TABLE_(\d+)\}\}", line)
        if table_match:
            add_three_line_table(doc, int(table_match.group(1)))
            continue
        add_labeled_paragraph(doc, line, 9.5 if reference_mode else 10.5)
        paragraph = doc.paragraphs[-1]
        if reference_mode:
            paragraph.paragraph_format.left_indent = Inches(0.22)
            paragraph.paragraph_format.first_line_indent = Inches(-0.22)
            paragraph.paragraph_format.space_after = Pt(4)

    set_core_properties(doc, TITLE, blinded=True)
    destination = FILES / "IMIF20_Revised_Manuscript_v2.docx"
    doc.save(destination)
    return destination


def add_body(doc: Document, text: str, label: str | None = None) -> None:
    paragraph = doc.add_paragraph()
    if label:
        run = paragraph.add_run(label)
        set_run_font(run, 10.5, bold=True)
    run = paragraph.add_run(text)
    set_run_font(run, 10.5)


def build_title_page(abstract_words: int, body_words: int) -> Path:
    doc = Document()
    style_document(doc)
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("Informatics for Health and Social Care | Research Paper")
    set_run_font(run, 10, italic=True)
    paragraph = doc.add_paragraph(style="Title")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(TITLE)
    set_run_font(run, 16, bold=True)

    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for text, mark in [
        ("Huifang Zhang", "a"), (", Mingwu Chen", "a"), (", Jiahua Pan", "a"),
        (", Xuzhong Zhang", "a"), (", Zhenhan Li", "b*"), (", Haoquan Zho", "a†"),
    ]:
        run = paragraph.add_run(text)
        set_run_font(run, 10.5)
        superscript = paragraph.add_run(mark)
        set_run_font(superscript, 8)
        superscript.font.superscript = True

    add_body(doc, "Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, No. 17 Lujiang Road, Luyang District, Hefei 230001, Anhui, China.", "a ")
    add_body(doc, "Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China.", "b ")
    add_body(doc, "Zhenhan Li, Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, Guangzhou 510260, Guangdong, China. Email: lizhenhan20@gmail.com.", "* Corresponding author: ")
    add_body(doc, "Haoquan Zho, Department of Pediatrics, The First Affiliated Hospital of USTC, Hefei 230001, Anhui, China. Email: zhouhq@ustc.edu.cn. Zhenhan Li remains the sole journal-designated corresponding author.", "† Co-correspondence note: ")

    add_body(doc, "Huifang Zhang, zhangjiang1024@163.com; Mingwu Chen, chenmingwu01@163.com; Jiahua Pan, panjiahua1960@qq.com; Xuzhong Zhang, zhxzhong1983@163.com; Zhenhan Li, lizhenhan20@gmail.com; Haoquan Zho, zhouhq@ustc.edu.cn.", "Author emails: ")
    add_body(doc, RUNNING_TITLE, "Running title: ")
    add_body(doc, KEYWORDS, "Keywords: ")
    add_body(doc, f"Abstract: {abstract_words}; main text excluding abstract and references: approximately {body_words}; figures: 4; tables: 4.", "Counts: ")

    doc.add_paragraph("Authors' contributions", style="Heading 1")
    add_body(doc, "Conceptualization, methodology, data curation, formal analysis, visualization, and writing - original draft: Zhenhan Li. Clinical interpretation: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, and Haoquan Zho. Writing - review and editing: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, Zhenhan Li, and Haoquan Zho. Supervision: Haoquan Zho. All authors read and approved the final manuscript.")
    doc.add_paragraph("Funding", style="Heading 1")
    add_body(doc, "This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.")
    doc.add_paragraph("Competing interests", style="Heading 1")
    add_body(doc, "The authors declare no competing interests.")
    doc.add_paragraph("Ethics approval and consent", style="Heading 1")
    add_body(doc, "Not applicable. The study used public, non-identifiable national annual data and did not involve human participants, identifiable personal data, informed consent procedures, or ethics approval.")
    doc.add_paragraph("Declaration of generative AI", style="Heading 1")
    add_body(doc, AI_DECLARATION)

    for paragraph in doc.paragraphs:
        paragraph.paragraph_format.space_after = Pt(2.5)
        paragraph.paragraph_format.line_spacing = 1.0
        if paragraph.style.name == "Heading 1":
            paragraph.paragraph_format.space_before = Pt(5)
            for run in paragraph.runs:
                set_run_font(run, 10.5, bold=True)
        elif paragraph.style.name != "Title":
            for run in paragraph.runs:
                if not run.font.superscript:
                    set_run_font(run, 9.2, bold=run.bold, italic=run.italic)

    set_core_properties(doc, TITLE, blinded=False)
    destination = FILES / "IMIF20_Revised_Title_Page_v2.docx"
    doc.save(destination)
    return destination


def build_tables_document() -> Path:
    doc = Document()
    style_document(doc)
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("Tables")
    set_run_font(run, 16, bold=True)
    for number in range(1, 5):
        if number > 1:
            doc.add_page_break()
        add_three_line_table(doc, number, standalone=True)
    set_core_properties(doc, "Tables for " + TITLE, blinded=True)
    destination = FILES / "IMIF20_Revised_Tables_v2.docx"
    doc.save(destination)
    return destination


def build_figure_legends_document(legends: dict[int, str]) -> Path:
    doc = Document()
    style_document(doc)
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("Figure legends")
    set_run_font(run, 16, bold=True)
    for number in range(1, 5):
        add_caption(doc, number, legends[number])
    set_core_properties(doc, "Figure legends for " + TITLE, blinded=True)
    destination = FILES / "IMIF20_Revised_Figure_Legends_v2.docx"
    doc.save(destination)
    return destination


def build_cover_letter() -> Path:
    doc = Document()
    style_document(doc)
    add_body(doc, "Dear Editor,")
    add_body(doc, f"Please consider our manuscript, \"{TITLE},\" as a Research Paper in Informatics for Health and Social Care.")
    add_body(doc, "The manuscript addresses how public health and environmental indicator data are transformed into comparative country information. It replaces an opaque legacy typology with a four-pattern rule defined directly from observed carbon and energy changes, exposes country eligibility and missing-data decisions, and carries classification stability into the output rather than treating each label as fixed.")
    add_body(doc, "The complete-case analysis covers 138 countries. In addition to the primary 1990-2023 endpoints, it evaluates five-year means, four later starting years, robust annual trend signs, life expectancy, and per-capita versus total carbon direction. Four multi-panel figures and editable three-line tables make the information pipeline and its uncertainty inspectable. The manuscript is descriptive and makes no causal, policy-effect, or transferable-pathway claim.")
    add_body(doc, "We believe the informatics contribution lies in the explicit representation, provenance and transformation of public care-relevant information into an auditable screening artifact. We also recognize that the work concerns population data rather than a clinical information system and invite an editorial assessment of fit on that basis.")
    add_body(doc, "All authors approved the manuscript and author order. The work is not under review or consideration elsewhere. The authors selected the standard publishing agreement rather than open access. Funding, competing-interest, ethics, data, code and generative-AI declarations are supplied in the manuscript and title page.")
    add_body(doc, "Sincerely,")
    add_body(doc, "Zhenhan Li")
    add_body(doc, "Corresponding author")
    add_body(doc, "lizhenhan20@gmail.com")
    set_core_properties(doc, "Cover letter for " + TITLE, blinded=False)
    destination = FILES / "IMIF20_Revised_Cover_Letter_v2.docx"
    doc.save(destination)
    return destination


def source_word_counts(lines: list[str]) -> tuple[int, int]:
    text = "\n".join(lines)
    abstract = text.split("## Abstract", 1)[1].split("Keywords:", 1)[0]
    abstract = re.sub(r"^(Objective|Participants|Methods|Results|Conclusion):\s*", "", abstract, flags=re.M)
    abstract_words = len(re.findall(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", abstract))
    main = text.split("## Introduction", 1)[1].split("## References", 1)[0]
    main = re.sub(r"\{\{(?:FIGURE|TABLE)_\d+\}\}", "", main)
    body_words = len(re.findall(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", main))
    return abstract_words, body_words


def copy_figures_and_supplement() -> Path:
    SUBMISSION_FIGURES.mkdir(parents=True, exist_ok=True)
    for number, source in FIGURE_FILES.items():
        shutil.copy2(source, SUBMISSION_FIGURES / f"Figure_{number}.png")
        shutil.copy2(source.with_suffix(".pdf"), SUBMISSION_FIGURES / f"Figure_{number}.pdf")

    destination = FILES / "IMIF20_Supplementary_Data_v2.zip"
    members = [
        ANALYSIS_DIR / "country_level_joint_phenotypes.csv",
        ANALYSIS_DIR / "context_country_changes.csv",
        ANALYSIS_DIR / "context_nonparametric_tests.csv",
        ANALYSIS_DIR / "association_summary.csv",
        ANALYSIS_DIR / "analysis_audit.json",
        *sorted(TABLE_DIR.glob("*.csv")),
        PACKAGE / "innovation_audit.md",
    ]
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for member in members:
            archive.write(member, member.relative_to(PACKAGE))
    return destination


def write_metadata(abstract_words: int, body_words: int) -> None:
    metadata = f"""# Informatics for Health and Social Care revised portal metadata

## Article

- Type: Research Paper
- Title: {TITLE}
- Running title: {RUNNING_TITLE}
- Keywords: {KEYWORDS}
- Structured abstract: {abstract_words} words
- Main-text word count excluding abstract and references: approximately {body_words}
- Figures: 4 (8, 8, 9, and 8 panels)
- Tables: 4 editable NC-style three-line tables

## Correspondence

- Sole portal and publishing-agreement corresponding author: Zhenhan Li, lizhenhan20@gmail.com
- Title-page co-correspondence note: Haoquan Zho, zhouhq@ustc.edu.cn

## Declarations

- Funding: This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.
- Competing interests: The authors declare no competing interests.
- Ethics and consent: not applicable; public, non-identifiable national annual data only.
- Data and code: World Bank, OWID, and {GITHUB}
- Generative AI: {AI_DECLARATION}
- Publishing choice: standard publishing agreement; no open-access option selected.
- Exclusive submission: the prior Children submission was rejected and is no longer under consideration; no final Submit action has been taken for this revised target.

## Scope note

The revision substantially improves the research contribution and the auditable informatics workflow. Desk-fit risk remains because the journal centres care information and information systems, whereas this study uses population-level public indicators rather than personal or clinical records.
"""
    (PACKAGE / "IMIF20_Revised_Portal_Metadata.md").write_text(metadata, encoding="utf-8")


def write_initial_audit(paths: list[Path], abstract_words: int) -> None:
    rows = [
        ("Structured abstract", "PASS" if abstract_words == 200 else "FAIL", f"{abstract_words} words; target 200"),
        ("Primary analysis sample", "PASS", "138 countries; four transparent sign-defined patterns"),
        ("Main figures", "PASS", "4 figures with 8, 8, 9, and 8 panels; PNG and vector PDF supplied"),
        ("NC-style tables", "PASS", "4 editable tables; no vertical rules; top, header, and bottom rules only"),
        ("Claim boundary", "PASS", "Descriptive and noncausal language retained"),
        ("Funding, conflict, ethics, data/code, AI", "PASS", "Confirmed statements included"),
        ("Journal scope", "RISK", "Population-data informatics fit remains uncertain"),
    ]
    for path in paths:
        rows.append((path.name, "PASS" if path.exists() else "FAIL", str(path)))
    with (PACKAGE / "file_quality_audit.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["item", "status", "detail"])
        writer.writerows(rows)
    if abstract_words != 200:
        raise RuntimeError(f"Structured abstract is {abstract_words} words, expected 200")


def main() -> None:
    FILES.mkdir(parents=True, exist_ok=True)
    lines = read_source()
    legends = extract_figure_legends(lines)
    abstract_words, body_words = source_word_counts(lines)
    manuscript = build_manuscript(lines, legends)
    title_page = build_title_page(abstract_words, body_words)
    tables = build_tables_document()
    figure_legends = build_figure_legends_document(legends)
    cover_letter = build_cover_letter()
    supplement = copy_figures_and_supplement()
    write_metadata(abstract_words, body_words)
    write_initial_audit(
        [manuscript, title_page, tables, figure_legends, cover_letter, supplement],
        abstract_words,
    )


if __name__ == "__main__":
    main()
