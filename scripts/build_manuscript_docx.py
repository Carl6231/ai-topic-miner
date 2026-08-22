#!/usr/bin/env python3
"""Create the journal-neutral DOCX from the canonical Markdown manuscript."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor, Twips


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "reports/ars_pipeline/stage5_finalize/manuscript_final_canonical.md"
OUTPUT = ROOT / "reports/ars_pipeline/stage5_finalize/WASH_Energy_Double_Gaps_Manuscript.docx"
FIGURES = ROOT / "reports/dhs_cross_scale/publication/figures"
DOCUMENT_FORMAT = "journal-neutral"
DOC_SKILL = Path(
    "/Users/lizhenhan/.codex/plugins/cache/openai-primary-runtime/"
    "documents/26.805.11740/skills/documents"
)
sys.path.insert(0, str(DOC_SKILL / "scripts"))
from table_geometry import apply_table_geometry, column_widths_from_weights  # noqa: E402


INK = RGBColor(0x21, 0x2F, 0x3A)
HEADING = RGBColor(0x2E, 0x5B, 0x75)
HEADING_DARK = RGBColor(0x1F, 0x4D, 0x78)
MUTED = RGBColor(0x66, 0x70, 0x7A)
HEADER_FILL = "F2F5F7"
PRIMARY_FILL = "EDF5F8"
SIGNAL_FILL = "EDF6F2"
MISMATCH_FILL = "FFF1E5"
GRID = "B8C1C8"
RULE = "51616D"


def set_run_font(run, size: float = 11, *, bold=None, italic=None, color=INK) -> None:
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:ascii"), "Times New Roman")
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), "Times New Roman")
    run.font.size = Pt(size)
    run.font.color.rgb = color
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def configure_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    if DOCUMENT_FORMAT == "anonymous-twocol":
        normal.font.size = Pt(9.5)
        normal.font.color.rgb = RGBColor(0, 0, 0)
        normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    else:
        normal.font.size = Pt(12 if DOCUMENT_FORMAT == "sci" else 11)
        normal.font.color.rgb = RGBColor(0, 0, 0) if DOCUMENT_FORMAT == "sci" else INK
        normal.paragraph_format.alignment = (
            WD_ALIGN_PARAGRAPH.LEFT
            if DOCUMENT_FORMAT == "sci"
            else WD_ALIGN_PARAGRAPH.JUSTIFY
        )
    normal.paragraph_format.space_before = Pt(0)
    if DOCUMENT_FORMAT == "anonymous-twocol":
        normal.paragraph_format.space_after = Pt(4)
        normal.paragraph_format.line_spacing = 1.05
    else:
        normal.paragraph_format.space_after = Pt(0 if DOCUMENT_FORMAT == "sci" else 8)
        normal.paragraph_format.line_spacing = 2.0 if DOCUMENT_FORMAT == "sci" else 1.333

    if DOCUMENT_FORMAT == "anonymous-twocol":
        tokens = {
            "Heading 1": (12.5, HEADING_DARK, 10, 4),
            "Heading 2": (10.5, HEADING_DARK, 8, 3),
            "Heading 3": (9.5, RGBColor(0, 0, 0), 6, 2),
        }
    elif DOCUMENT_FORMAT == "sci":
        tokens = {
            "Heading 1": (12, RGBColor(0, 0, 0), 12, 6),
            "Heading 2": (12, RGBColor(0, 0, 0), 10, 4),
            "Heading 3": (12, RGBColor(0, 0, 0), 8, 4),
        }
    else:
        tokens = {
            "Heading 1": (15, HEADING, 16, 8),
            "Heading 2": (12.5, HEADING, 12, 6),
            "Heading 3": (11.5, HEADING_DARK, 8, 4),
        }
    for name, (size, color, before, after) in tokens.items():
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.line_spacing = 1.0
        style.paragraph_format.keep_with_next = True
        style.font.italic = False
        if DOCUMENT_FORMAT == "sci" and name == "Heading 2":
            style.font.italic = False
        if DOCUMENT_FORMAT == "sci" and name == "Heading 3":
            style.font.bold = False
            style.font.italic = True
        if DOCUMENT_FORMAT == "anonymous-twocol" and name == "Heading 3":
            style.font.bold = False
            style.font.italic = True


def add_continuous_line_numbers(section) -> None:
    sect_pr = section._sectPr
    line_numbers = sect_pr.find(qn("w:lnNumType"))
    if line_numbers is None:
        line_numbers = OxmlElement("w:lnNumType")
        sect_pr.append(line_numbers)
    line_numbers.set(qn("w:countBy"), "1")
    line_numbers.set(qn("w:restart"), "continuous")
    line_numbers.set(qn("w:distance"), "360")


def set_section_columns(section, columns: int = 1) -> None:
    sect_pr = section._sectPr
    cols = sect_pr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        doc_grid = sect_pr.find(qn("w:docGrid"))
        if doc_grid is None:
            sect_pr.append(cols)
        else:
            sect_pr.insert(list(sect_pr).index(doc_grid), cols)
    cols.set(qn("w:num"), str(columns))
    cols.set(qn("w:equalWidth"), "1")
    cols.set(qn("w:space"), "346" if columns == 2 else "0")


def configure_section(section, *, landscape: bool = False, columns: int = 1) -> None:
    if landscape:
        section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width = Inches(11)
        section.page_height = Inches(8.5)
    else:
        section.orientation = WD_ORIENT.PORTRAIT
        section.page_width = Inches(8.5)
        section.page_height = Inches(11)
    if DOCUMENT_FORMAT == "anonymous-twocol":
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.7)
        section.left_margin = Inches(0.7 if not landscape else 0.65)
        section.right_margin = Inches(0.7 if not landscape else 0.65)
        section.header_distance = Inches(0.3)
        section.footer_distance = Inches(0.3)
        set_section_columns(section, columns)
    else:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)
        section.header_distance = Inches(0.492)
        section.footer_distance = Inches(0.492)
    if DOCUMENT_FORMAT == "sci":
        add_continuous_line_numbers(section)


def add_page_field(paragraph, *, alignment=WD_ALIGN_PARAGRAPH.CENTER) -> None:
    paragraph.alignment = alignment
    run = paragraph.add_run()
    set_run_font(run, 9, color=MUTED)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, text, end])


def set_header_footer(section, *, first: bool = False) -> None:
    section.different_first_page_header_footer = first
    header = section.header
    header.is_linked_to_previous = False
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_after = Pt(0)
    if DOCUMENT_FORMAT == "anonymous-twocol":
        r = p.add_run("WASH–Energy Double Gaps and Childhood Diarrhoea  |  Page ")
        set_run_font(r, 8, color=MUTED)
        add_page_field(p, alignment=WD_ALIGN_PARAGRAPH.RIGHT)
    elif DOCUMENT_FORMAT == "sci":
        r = p.add_run("Page ")
        set_run_font(r, 10, color=RGBColor(0, 0, 0))
        add_page_field(p, alignment=WD_ALIGN_PARAGRAPH.RIGHT)
    else:
        r = p.add_run("WASH–Energy Double Gaps and Childhood Diarrhoea")
        set_run_font(r, 8.5, color=MUTED)
    footer = section.footer
    footer.is_linked_to_previous = False
    if DOCUMENT_FORMAT not in {"sci", "anonymous-twocol"}:
        add_page_field(footer.paragraphs[0])
    if first and DOCUMENT_FORMAT != "sci":
        first_footer = section.first_page_footer
        first_footer.is_linked_to_previous = False
        add_page_field(first_footer.paragraphs[0])


def shade_cell(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_border(
    cell,
    edge: str,
    *,
    value: str = "single",
    size: str = "4",
    color: str = GRID,
) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    border = borders.find(qn(f"w:{edge}"))
    if border is None:
        border = OxmlElement(f"w:{edge}")
        borders.append(border)
    border.set(qn("w:val"), value)
    if value != "nil":
        border.set(qn("w:sz"), size)
        border.set(qn("w:color"), color)


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    settings = {
        "top": ("single", "8", RULE),
        "bottom": ("single", "8", RULE),
        "left": ("nil", "0", GRID),
        "right": ("nil", "0", GRID),
        "insideH": ("nil", "0", GRID),
        "insideV": ("nil", "0", GRID),
    }
    for edge, (value, size, color) in settings.items():
        el = borders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            borders.append(el)
        el.set(qn("w:val"), value)
        if value != "nil":
            el.set(qn("w:sz"), size)
            el.set(qn("w:color"), color)


def repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    marker = OxmlElement("w:tblHeader")
    marker.set(qn("w:val"), "true")
    tr_pr.append(marker)


def add_inline_runs(paragraph, text: str, *, size: float = 11) -> None:
    pattern = re.compile(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+?`)")
    pos = 0
    for match in pattern.finditer(text):
        if match.start() > pos:
            set_run_font(paragraph.add_run(text[pos : match.start()]), size)
        token = match.group(0)
        if token.startswith("**"):
            set_run_font(paragraph.add_run(token[2:-2]), size, bold=True)
        elif token.startswith("*"):
            set_run_font(paragraph.add_run(token[1:-1]), size, italic=True)
        else:
            set_run_font(paragraph.add_run(token[1:-1]), size)
        pos = match.end()
    if pos < len(text):
        set_run_font(paragraph.add_run(text[pos:]), size)


def add_paragraph(doc, text: str, *, reference: bool = False, caption: bool = False) -> None:
    p = doc.add_paragraph()
    if reference:
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        p.paragraph_format.space_after = Pt(
            1.5 if DOCUMENT_FORMAT == "anonymous-twocol" else (0 if DOCUMENT_FORMAT == "sci" else 4)
        )
        p.paragraph_format.line_spacing = (
            1.05 if DOCUMENT_FORMAT == "anonymous-twocol" else (1.5 if DOCUMENT_FORMAT == "sci" else 1.0)
        )
        add_inline_runs(
            p,
            text,
            size=8.3 if DOCUMENT_FORMAT == "anonymous-twocol" else (10.5 if DOCUMENT_FORMAT == "sci" else 9.5),
        )
    elif caption:
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.15 if DOCUMENT_FORMAT == "sci" else 1.0
        p.paragraph_format.keep_with_next = False
        add_inline_runs(
            p,
            text,
            size=8.4 if DOCUMENT_FORMAT == "anonymous-twocol" else (10 if DOCUMENT_FORMAT == "sci" else 9),
        )
    else:
        add_inline_runs(p, text, size=9.5 if DOCUMENT_FORMAT == "anonymous-twocol" else 11)


def weights_for_table(index: int, ncols: int) -> list[float]:
    patterns = {
        1: [1, 1],
        2: [1.0, 1.35, 0.9, 1.1, 0.9, 1.05, 1.05],
        3: [1.0, 0.8, 0.7, 0.8, 0.8, 1.4, 1.0, 1.0],
        4: [2.2, 0.5, 0.4, 1.45, 1.0, 0.6, 0.6, 0.7],
        5: [1.1, 1.1, 1.1, 1.0, 1.1, 1.1, 1.0],
        6: [1.8, 1.0, 0.5, 1.4, 0.7, 0.7],
    }
    weights = patterns.get(index, [1] * ncols)
    if len(weights) != ncols:
        raise ValueError(f"table {index} expected {len(weights)} columns, got {ncols}")
    return weights


def table_group_key(table_index: int, values: list[str]) -> str:
    if table_index in (2, 3):
        match = re.match(r"([A-Z]+)", values[0])
        return match.group(1) if match else values[0]
    if table_index == 4:
        label = values[0]
        if label.startswith("Primary"):
            return "primary"
        if label.startswith(("Broad", "DHS", "No socioeconomic", "v023")):
            return "sensitivity"
        if label.startswith(("Strict ARI", "Negative control")):
            return "secondary_outcome"
        if label.startswith(("Urban", "Rural")):
            return "subgroup"
        return "secondary_contrast"
    if table_index == 5:
        return values[0].split()[0]
    if table_index == 6:
        return values[1]
    return "all"


def left_aligned_columns(table_index: int) -> set[int]:
    return {
        1: {0, 1},
        2: {0, 1},
        3: {0},
        4: {0, 1},
        5: {0, 3, 6},
        6: {0, 1},
    }.get(table_index, {0})


def add_markdown_table(doc, block: list[str], table_index: int, width_dxa: int) -> None:
    parsed = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in block]
    data = [parsed[0]] + parsed[2:]
    ncols = len(data[0])
    table = doc.add_table(rows=len(data), cols=ncols)
    set_table_borders(table)
    table.style = "Table Grid"
    previous_group: str | None = None
    for row_idx, values in enumerate(data):
        row = table.rows[row_idx]
        if row_idx == 0:
            repeat_header(row)
        group = table_group_key(table_index, values) if row_idx > 0 else None
        group_changed = (
            row_idx > 1
            and group is not None
            and previous_group is not None
            and group != previous_group
        )
        for col_idx, value in enumerate(values):
            cell = row.cells[col_idx]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_idx == 0:
                shade_cell(cell, HEADER_FILL)
                set_cell_border(
                    cell,
                    "bottom",
                    value="single",
                    size="6",
                    color=RULE,
                )
            elif group_changed:
                set_cell_border(
                    cell,
                    "top",
                    value="single",
                    size="4",
                    color=GRID,
                )
            if table_index == 4 and row_idx == 1:
                shade_cell(cell, PRIMARY_FILL)
            if (
                table_index == 5
                and row_idx > 0
                and value == "mismatched"
            ):
                shade_cell(cell, MISMATCH_FILL)
            if (
                table_index == 6
                and row_idx > 0
                and values[-1] not in {"", "—"}
                and float(values[-1]) <= 0.05
            ):
                shade_cell(cell, SIGNAL_FILL)
            p = cell.paragraphs[0]
            if row_idx == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif col_idx in left_aligned_columns(table_index):
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            add_inline_runs(p, value, size=8.5 if table_index == 1 else 7.6)
            for run in p.runs:
                if row_idx == 0:
                    run.bold = True
                elif table_index == 4 and row_idx == 1:
                    run.bold = True
                elif (
                    table_index == 6
                    and values[-1] not in {"", "—"}
                    and float(values[-1]) <= 0.05
                ):
                    run.bold = True
        if DOCUMENT_FORMAT == "anonymous-twocol" and table_index == 1:
            tr_pr = row._tr.get_or_add_trPr()
            if tr_pr.find(qn("w:cantSplit")) is None:
                tr_pr.append(OxmlElement("w:cantSplit"))
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = row_idx < len(data) - 1
        if row_idx > 0:
            previous_group = group
    widths = column_widths_from_weights(weights_for_table(table_index, ncols), width_dxa)
    apply_table_geometry(
        table,
        widths,
        table_width_dxa=width_dxa,
        indent_dxa=120,
        cell_margins_dxa={
            "top": 60 if DOCUMENT_FORMAT == "anonymous-twocol" and table_index >= 2 else 90,
            "bottom": 60 if DOCUMENT_FORMAT == "anonymous-twocol" and table_index >= 2 else 90,
            "start": 120,
            "end": 120,
        },
    )
    after = doc.add_paragraph()
    after.paragraph_format.space_after = Pt(2)


FIGURE_PLATES = [
    (
        "Figure 1",
        "Study architecture, survey coverage, exposure definition, and evidence boundary",
        "figure_1_study_architecture.png",
        "Study architecture linking household surveys to national annual indicators through disclosure-safe summaries, with participant gates, four measured service components, a four-state exposure matrix, and a noncausal interpretation boundary.",
    ),
    (
        "Figure 2",
        "Survey landscape of exposure composition, data support, and childhood morbidity",
        "figure_2_survey_landscape.png",
        "Survey landscape showing coverage and morbidity heatmaps, unweighted four-state record composition, sample support, classification coverage, analysis availability, and country-specific double-gap and diarrhoea trajectories.",
    ),
    (
        "Figure 3",
        "Primary survey associations, pooled transportability, and influence",
        "figure_3_primary_association.png",
        "Forest plot of survey-specific adjusted prevalence ratios with pooled confidence and prediction intervals, country prevalence profiles, leave-one-survey-out and leave-one-country-out analyses, and meta-analysis evidence summaries.",
    ),
    (
        "Figure 4",
        "Robustness, classification extremes, diagnostic outcomes, and secondary contrasts",
        "figure_4_robustness_diagnostics.png",
        "Robustness estimates, unknown-exposure assignment extremes, diagnostic outcomes, four-state contrasts, subgroup and interaction evidence, and false-discovery-rate decisions.",
    ),
    (
        "Figure 5",
        "Cross-scale concordance, mismatch, and country trajectories",
        "figure_5_cross_scale_concordance.png",
        "Cross-scale infrastructure, morbidity, mortality, and association concordance with four rank correlations, interval direction classifications, and five country trajectories.",
    ),
    (
        "Extended Data Figure 1",
        "Country-specific infrastructure and morbidity–mortality profiles",
        "extended_data_figure_1_country_profiles.png",
        "Ten country panels showing household and national infrastructure trajectories and survey-year-specific diarrhoea versus diarrhoeal mortality profiles for Kenya, Liberia, Niger, Nepal, and Zambia.",
    ),
]


def add_figure_plate(doc: Document, label: str, title: str, filename: str, alt_text: str) -> None:
    caption = doc.add_paragraph()
    caption.alignment = WD_ALIGN_PARAGRAPH.LEFT
    caption.paragraph_format.keep_with_next = True
    caption.paragraph_format.space_after = Pt(6)
    run = caption.add_run(f"{label}. {title}")
    set_run_font(
        run,
        9.5 if DOCUMENT_FORMAT == "anonymous-twocol" else 10.5,
        bold=True,
        color=RGBColor(0, 0, 0),
    )

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run()
    shape = run.add_picture(
        str(FIGURES / filename),
        width=Inches(7.0 if DOCUMENT_FORMAT == "anonymous-twocol" else 6.35),
    )
    doc_pr = shape._inline.docPr
    doc_pr.set("descr", alt_text)
    doc_pr.set("title", f"{label}. {title}")


def add_figure_plates(doc: Document) -> None:
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section(section, landscape=False)
    set_header_footer(section)
    heading = doc.add_paragraph("Figures", style="Heading 1")
    heading.paragraph_format.page_break_before = False
    for index, plate in enumerate(FIGURE_PLATES):
        if index > 0:
            doc.add_page_break()
        add_figure_plate(doc, *plate)


def parse_markdown(doc: Document, text: str) -> None:
    lines = text.splitlines()
    i = 0
    table_index = 0
    in_references = False
    first_title = True
    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            i += 1
            continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            table_index += 1
            if DOCUMENT_FORMAT == "anonymous-twocol" and table_index == 1:
                width = 4800
            else:
                width = 9360 if table_index == 1 else 12960
            add_markdown_table(doc, block, table_index, width)
            continue
        if line == "## Tables":
            section = doc.add_section(WD_SECTION.NEW_PAGE)
            configure_section(section, landscape=True)
            set_header_footer(section)
            p = doc.add_paragraph("Tables", style="Heading 1")
            p.paragraph_format.page_break_before = False
            i += 1
            continue
        if line == "## Figure legends":
            section = doc.add_section(WD_SECTION.NEW_PAGE)
            configure_section(section, landscape=False)
            set_header_footer(section)
            doc.add_paragraph("Figure legends", style="Heading 1")
            i += 1
            continue
        if line.startswith("# "):
            if DOCUMENT_FORMAT in {"sci", "anonymous-twocol"}:
                article_type = doc.add_paragraph()
                article_type.alignment = WD_ALIGN_PARAGRAPH.CENTER
                article_type.paragraph_format.space_after = Pt(
                    8 if DOCUMENT_FORMAT == "anonymous-twocol" else 12
                )
                r = article_type.add_run("ORIGINAL ARTICLE")
                set_run_font(
                    r,
                    8.5 if DOCUMENT_FORMAT == "anonymous-twocol" else 11,
                    bold=True,
                    color=HEADING_DARK if DOCUMENT_FORMAT == "anonymous-twocol" else RGBColor(0, 0, 0),
                )
            p = doc.add_paragraph()
            if DOCUMENT_FORMAT in {"sci", "anonymous-twocol"}:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(
                10 if DOCUMENT_FORMAT == "anonymous-twocol" else (18 if DOCUMENT_FORMAT == "sci" else 8)
            )
            p.paragraph_format.keep_with_next = True
            r = p.add_run(line[2:])
            set_run_font(
                r,
                17.5 if DOCUMENT_FORMAT == "anonymous-twocol" else (16 if DOCUMENT_FORMAT == "sci" else 18),
                bold=True,
                color=RGBColor(0, 0, 0),
            )
            first_title = False
            i += 1
            continue
        if line.startswith("### References"):
            in_references = True
            doc.add_paragraph("References", style="Heading 1")
            i += 1
            continue
        if line.startswith("## "):
            in_references = False
            if DOCUMENT_FORMAT == "anonymous-twocol" and line == "## Introduction":
                section = doc.add_section(WD_SECTION.CONTINUOUS)
                configure_section(section, landscape=False, columns=2)
                set_header_footer(section)
            p = doc.add_paragraph(line[3:], style="Heading 1")
            if DOCUMENT_FORMAT == "sci" and line == "## Abstract":
                p.paragraph_format.page_break_before = True
            i += 1
            continue
        if line.startswith("### "):
            p = doc.add_paragraph(line[4:], style="Heading 2")
            if (
                DOCUMENT_FORMAT != "anonymous-twocol"
                and line.startswith(("### Table 3.", "### Table 4.", "### Table 5."))
            ):
                p.paragraph_format.page_break_before = True
            i += 1
            continue
        if line.startswith("#### "):
            doc.add_paragraph(line[5:], style="Heading 3")
            i += 1
            continue
        if line.startswith("<!--"):
            i += 1
            continue
        figure_match = re.match(
            r"^\*\*(?:Figure [1-5]|Extended Data Figure 1)\.",
            line,
        )
        if figure_match:
            add_paragraph(doc, line, caption=True)
            i += 1
            continue
        if line.startswith(
            (
                "**Authors:**",
                "**Affiliation a:**",
                "**Affiliation b:**",
                "**Corresponding author:**",
                "**Co-corresponding author:**",
            )
        ):
            if DOCUMENT_FORMAT == "anonymous-twocol":
                i += 1
                continue
            p = doc.add_paragraph()
            p.alignment = (
                WD_ALIGN_PARAGRAPH.CENTER
                if DOCUMENT_FORMAT == "sci"
                else WD_ALIGN_PARAGRAPH.LEFT
            )
            p.paragraph_format.space_after = Pt(6 if DOCUMENT_FORMAT == "sci" else 2)
            p.paragraph_format.line_spacing = 1.15 if DOCUMENT_FORMAT == "sci" else 1.0
            add_inline_runs(p, line, size=10.5)
            i += 1
            continue

        paragraph_lines = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(("#", "|", "<!--")):
            if lines[i].startswith(("**Figure ", "**Extended Data Figure ")):
                break
            paragraph_lines.append(lines[i].strip())
            i += 1
        text_block = " ".join(paragraph_lines)
        is_reference = in_references and bool(re.match(r"^[0-9]+\. ", text_block))
        is_caption = text_block.startswith("**Note:**") or text_block.startswith("**Box 1.")
        if "SHA-256" in text_block:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = 1.0
            add_inline_runs(p, text_block, size=9.5)
        else:
            add_paragraph(doc, text_block, reference=is_reference, caption=is_caption)
            if DOCUMENT_FORMAT == "anonymous-twocol" and text_block.startswith("**Box 1."):
                doc.paragraphs[-1].paragraph_format.keep_with_next = True


def add_document_properties(doc: Document, title: str) -> None:
    props = doc.core_properties
    props.title = title
    props.subject = "Journal-neutral observational global-health manuscript"
    props.author = (
        ""
        if DOCUMENT_FORMAT == "anonymous-twocol"
        else "Huifang Zhang; Mingwu Chen; Jiahua Pan; Xuzhong Zhang; Zhenhan Li; Haoquan Zhou"
    )
    props.last_modified_by = ""
    props.keywords = "DHS, WASH, household energy, childhood diarrhoea, complex surveys"
    props.comments = (
        "Anonymous manuscript prepared for peer review."
        if DOCUMENT_FORMAT == "anonymous-twocol"
        else (
            "Internal pre-submission manuscript; individual CRediT roles, funding, "
            "competing interests, ethics, and journal fields remain pending."
        )
    )


def main() -> None:
    global DOCUMENT_FORMAT, FIGURES
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--figures", type=Path, default=FIGURES)
    parser.add_argument(
        "--format",
        choices=("journal-neutral", "sci", "anonymous-twocol"),
        default="journal-neutral",
        help="Use 'sci' for a conventional submission-ready biomedical manuscript layout.",
    )
    args = parser.parse_args()
    FIGURES = args.figures
    DOCUMENT_FORMAT = args.format

    source = args.source.read_text(encoding="utf-8")
    if DOCUMENT_FORMAT == "anonymous-twocol":
        identity_prefixes = (
            "**Authors:**",
            "**Affiliation a:**",
            "**Affiliation b:**",
            "**Corresponding author:**",
            "**Co-corresponding author:**",
        )
        source = "\n".join(
            line for line in source.splitlines() if not line.startswith(identity_prefixes)
        )
        source = source.replace(
            "Institutional ethics/IRB determination from Guangzhou Medical University:",
            "Institutional ethics/IRB determination from the authors’ institution:",
        )
        source = source.replace(
            "**PENDING AUTHOR CONFIRMATION.**",
            "Withheld for double-anonymized peer review.",
        )
        source = source.replace(
            "**PENDING INDIVIDUAL CRediT ROLE CONFIRMATION; AUTHOR LIST AND ORDER CONFIRMED.**",
            "Author names and individual CRediT roles are omitted from this anonymized manuscript.",
        )
    title = next(
        line[2:] for line in source.splitlines() if line.startswith("# ")
    )
    doc = Document()
    configure_styles(doc)
    configure_section(doc.sections[0])
    set_header_footer(doc.sections[0], first=True)
    add_document_properties(doc, title)
    parse_markdown(doc, source)
    add_figure_plates(doc)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(args.output)
    print(f"PASS_DOCX_BUILD {args.output}")


if __name__ == "__main__":
    main()
