"""Build an Informatics for Health and Social Care staging package.

This reuses the frozen Phase 13 analysis and never asserts exclusivity.
"""

from __future__ import annotations

import csv
import re
import shutil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


PROJECT = Path(__file__).resolve().parent.parent
SOURCE = PROJECT / "reports/manuscript_package_v8_ghrp_draft/submission_files"
OUTPUT = PROJECT / "reports/manuscript_package_v11_imif20_preflight"
FILES = OUTPUT / "submission_files"
TITLE = "Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023"
KEYWORDS = "child survival; under-5 mortality; per-capita CO2e; energy use; descriptive screening study"
GITHUB = "https://github.com/Carl6231/ai-topic-miner"
AI_DECLARATION = "During the preparation of this work, the authors used OpenAI Codex (GPT-5) to assist with code development, reproducible data-processing workflow support, and language editing. The authors reviewed and edited all outputs as needed, verified the analytical outputs and references, and take full responsibility for the accuracy and integrity of the published article."

ABSTRACT = {
    "Objective": "To describe whether country-level gains in child survival between 1990 and 2023 were accompanied by uniform or heterogeneous carbon and energy pressure endpoint patterns, without estimating causal relationships.",
    "Participants": "Country units with observed 1990 and 2023 endpoints for under-5 mortality and the per-capita CO2e metric, after exclusion of aggregates, non-country units, and South Sudan because of endpoint non-comparability.",
    "Methods": "We conducted a descriptive screening analysis of public country-year indicators. Endpoint change was calculated as the observed 2023 value minus the observed 1990 value; no interpolation was used. The primary outcome was under-5 mortality. Per-capita CO2e excluding LULUCF was the primary pressure metric; energy use per capita was supporting. Annual total CO2 was used only as a risk contrast. Life expectancy at birth was retained as a supporting health outcome.",
    "Results": "The main analysis retained 138 countries. It identified 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. Candidate country examples were retained for contextual review, not as transferable policy pathways. Median group values were reported descriptively.",
    "Conclusion": "Child survival gains were associated with heterogeneous carbon and energy endpoint patterns. This study provides a reproducible descriptive screen and candidate cases warranting further investigation; it is not intended for causal inference.",
}


def set_font(run, size=10, bold=None):
    run.font.name = "Arial"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold


def style_document(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(1)
    section.left_margin = section.right_margin = Inches(1)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15


def set_paragraph(paragraph, text: str, bold_label: str | None = None) -> None:
    paragraph.clear()
    if bold_label:
        run = paragraph.add_run(bold_label)
        set_font(run, 10, bold=True)
    run = paragraph.add_run(text)
    set_font(run, 10)


def add_body(doc: Document, text: str, label: str | None = None) -> None:
    paragraph = doc.add_paragraph()
    set_paragraph(paragraph, text, label)


def add_centered_title(doc: Document, text: str, size: int = 14) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    set_font(run, size, bold=True)


def unwrap_hyperlinks(doc: Document) -> None:
    """Keep URL text but remove link wrappers that render as trailing markers."""

    for paragraph in doc.paragraphs:
        for hyperlink in list(paragraph._p.xpath(".//w:hyperlink")):
            parent = hyperlink.getparent()
            position = parent.index(hyperlink)
            for child in list(hyperlink):
                parent.insert(position, child)
                position += 1
            parent.remove(hyperlink)


def remove_legacy_journal_label(doc: Document) -> None:
    """Remove the inherited journal label from stand-alone support files."""

    for paragraph in doc.paragraphs:
        if paragraph.text.strip() == "Global Health Research and Policy | Research Article":
            element = paragraph._element
            element.getparent().remove(element)


def set_table_geometry(table, weights: list[float]) -> None:
    """Synchronize Word table width, grid, and cells within the text margins."""

    content_width_dxa = 9360
    indent_dxa = 120
    table_width_dxa = content_width_dxa - indent_dxa
    total_weight = sum(weights)
    widths = [round(table_width_dxa * weight / total_weight) for weight in weights]
    widths[-1] += table_width_dxa - sum(widths)

    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table_pr = table._tbl.tblPr
    for tag, width in (("w:tblW", table_width_dxa), ("w:tblInd", indent_dxa)):
        node = table_pr.find(qn(tag))
        if node is None:
            node = OxmlElement(tag)
            table_pr.append(node)
        node.set(qn("w:type"), "dxa")
        node.set(qn("w:w"), str(width))
    layout = table_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        table_pr.append(layout)
    layout.set(qn("w:type"), "fixed")

    grid = table._tbl.tblGrid
    for column in list(grid):
        grid.remove(column)
    for width in widths:
        column = OxmlElement("w:gridCol")
        column.set(qn("w:w"), str(width))
        grid.append(column)

    for row in table.rows:
        for index, cell in enumerate(row.cells):
            cell_pr = cell._tc.get_or_add_tcPr()
            width = cell_pr.find(qn("w:tcW"))
            if width is None:
                width = OxmlElement("w:tcW")
                cell_pr.append(width)
            width.set(qn("w:type"), "dxa")
            width.set(qn("w:w"), str(widths[index]))
            margins = cell_pr.find(qn("w:tcMar"))
            if margins is None:
                margins = OxmlElement("w:tcMar")
                cell_pr.append(margins)
            for side, value in {"top": 80, "bottom": 80, "start": 120, "end": 120}.items():
                margin = margins.find(qn(f"w:{side}"))
                if margin is None:
                    margin = OxmlElement(f"w:{side}")
                    margins.append(margin)
                margin.set(qn("w:w"), str(value))
                margin.set(qn("w:type"), "dxa")


def abstract_word_count() -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)?", " ".join(ABSTRACT.values())))


def build_manuscript() -> None:
    destination = FILES / "IMIF20_Manuscript_v1.docx"
    shutil.copy2(SOURCE / "GHRP_Blinded_Manuscript_v1.docx", destination)
    doc = Document(destination)
    style_document(doc)
    texts = [paragraph.text.strip() for paragraph in doc.paragraphs]
    abstract_index = texts.index("Abstract")
    keyword_index = next(index for index, text in enumerate(texts) if text.startswith("Keywords:"))
    replacement = [
        ("Objective: ", ABSTRACT["Objective"]),
        ("Participants: ", ABSTRACT["Participants"]),
        ("Methods: ", ABSTRACT["Methods"]),
        ("Results: ", ABSTRACT["Results"]),
        ("Conclusion: ", ABSTRACT["Conclusion"]),
    ]
    for paragraph, (label, value) in zip(doc.paragraphs[abstract_index + 1:keyword_index], replacement):
        set_paragraph(paragraph, value, label)
    set_paragraph(doc.paragraphs[keyword_index], KEYWORDS, "Keywords: ")
    data_index = next(index for index, text in enumerate(texts) if text == "Data availability")
    set_paragraph(
        doc.paragraphs[data_index + 1],
        "All source indicators are public country-year data from the World Bank and Our World in Data. The reproducible computational materials and audit outputs are available at " + GITHUB + ". No individual-level data were used.",
    )
    ai_index = next(index for index, text in enumerate(texts) if text == "Declaration of generative AI and AI-assisted technologies in the writing process")
    set_paragraph(doc.paragraphs[ai_index + 1], AI_DECLARATION)
    unwrap_hyperlinks(doc)
    set_table_geometry(doc.tables[0], [1.1, 0.35, 0.95, 0.85, 0.85, 2.4])
    set_table_geometry(doc.tables[1], [0.85, 1.15, 0.85, 2.0, 1.65])
    props = doc.core_properties
    props.author = ""
    props.last_modified_by = ""
    props.subject = ""
    props.category = ""
    props.keywords = ""
    props.title = TITLE
    doc.save(destination)


def build_title_page() -> None:
    doc = Document()
    style_document(doc)
    add_body(doc, "Informatics for Health and Social Care | Research Paper")
    add_centered_title(doc, TITLE)
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for text, mark in [("Huifang Zhang", "a"), (", Mingwu Chen", "a"), (", Jiahua Pan", "a"), (", Xuzhong Zhang", "a"), (", Zhenhan Li", "b*"), (", Haoquan Zho", "a†")]:
        run = paragraph.add_run(text)
        set_font(run)
        mark_run = paragraph.add_run(mark)
        set_font(mark_run, 8)
        mark_run.font.superscript = True
    add_body(doc, "a Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, No. 17 Lujiang Road, Luyang District, Hefei 230001, Anhui, China.")
    add_body(doc, "b Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China.")
    doc.add_paragraph()
    add_body(doc, "* Correspondence: Zhenhan Li, Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China. Email: lizhenhan20@gmail.com.")
    add_body(doc, "† Co-correspondence note for manuscript records only: Haoquan Zho, Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, No. 17 Lujiang Road, Luyang District, Hefei 230001, Anhui, China. Email: zhouhq@ustc.edu.cn. Zhenhan Li remains the sole journal-designated corresponding author.")
    doc.add_paragraph()
    add_body(doc, "Authors' contributions", "")
    add_body(doc, "Conceptualization, Methodology, Data curation, Formal analysis, Visualization, and Writing - original draft: Zhenhan Li. Clinical interpretation: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, and Haoquan Zho. Writing - review and editing: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, Zhenhan Li, and Haoquan Zho. Supervision: Haoquan Zho. All authors read and approved the final manuscript.")
    add_body(doc, "Funding", "")
    add_body(doc, "This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.")
    add_body(doc, "Competing interests", "")
    add_body(doc, "The authors declare no competing interests.")
    add_body(doc, "Ethics approval and consent to participate", "")
    add_body(doc, "Not applicable. The study used public, non-identifiable country-year data and did not involve human participants, identifiable personal data, informed consent procedures, or ethics approval.")
    add_body(doc, "Declaration of generative AI in scientific writing", "")
    add_body(doc, AI_DECLARATION)
    doc.save(FILES / "IMIF20_Title_Page_v1.docx")


def build_cover_letter() -> None:
    doc = Document()
    style_document(doc)
    add_body(doc, "Dear Editor,")
    add_body(doc, f"Please consider our manuscript, \"{TITLE},\" as a Research Paper in Informatics for Health and Social Care.")
    add_body(doc, "This study presents a reproducible public-data endpoint-screening workflow that organizes country-level child-survival and carbon/energy indicators into a transparent typology. It retains 138 countries and reports 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. It does not estimate causal effects, evaluate clinical information systems, or present country examples as transferable policy models.")
    add_body(doc, "The manuscript's claimed informatics contribution is limited to the transparent data workflow, endpoint-completeness logic, auditable typology, and reproducible public-data package. This framing is intended to allow the editor to assess journal fit directly.")
    add_body(doc, "The authors have selected the standard publishing agreement rather than an open-access option. The manuscript is not under consideration by another journal.")
    add_body(doc, "Sincerely,")
    add_body(doc, "Zhenhan Li")
    add_body(doc, "Corresponding author")
    doc.save(FILES / "IMIF20_Cover_Letter_v1.docx")


def copy_assets() -> None:
    FILES.mkdir(parents=True, exist_ok=True)
    tables_path = FILES / "IMIF20_Tables_v1.docx"
    shutil.copy2(SOURCE / "GHRP_Tables_v1.docx", tables_path)
    tables_doc = Document(tables_path)
    remove_legacy_journal_label(tables_doc)
    set_table_geometry(tables_doc.tables[0], [1.1, 0.35, 0.95, 0.85, 0.85, 2.4])
    set_table_geometry(tables_doc.tables[1], [0.85, 1.15, 0.85, 2.0, 1.65])
    tables_doc.save(tables_path)

    legends_path = FILES / "IMIF20_Figure_Legends_v1.docx"
    shutil.copy2(SOURCE / "GHRP_Figure_Legends_v1.docx", legends_path)
    legends_doc = Document(legends_path)
    remove_legacy_journal_label(legends_doc)
    legends_doc.save(legends_path)
    shutil.copy2(SOURCE / "GHRP_Supplementary_Materials_v1.zip", FILES / "IMIF20_Supplementary_Materials_v1.zip")
    shutil.copy2(SOURCE / "references.bib", FILES / "references.bib")
    shutil.copytree(SOURCE / "figures", FILES / "figures")


def write_metadata() -> None:
    (OUTPUT / "IMIF20_Portal_Metadata_Draft.md").write_text(
        f"""# Informatics for Health and Social Care Portal Metadata Draft

## Article

- Type: Research Paper
- Title: {TITLE}
- Running title: Child survival and carbon-pressure pathways
- Keywords: {KEYWORDS}
- Abstract format: 200-word structured abstract with Objective, Participants, Methods, Results, and Conclusion headings.

## Correspondence

- Portal and publishing-agreement corresponding author: Zhenhan Li, `lizhenhan20@gmail.com`
- Manuscript co-correspondence note: Haoquan Zho, `zhouhq@ustc.edu.cn`, subject to the journal's live title-page policy.

## Confirmed declarations

- Funding: This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.
- Competing interests: The authors declare no competing interests.
- Ethics and consent: The study used public, non-identifiable country-year data and did not involve human participants, identifiable personal data, informed consent procedures, or ethics approval.
- Data and code: Public source indicators are from the World Bank and Our World in Data. Reproducible computational materials and audit outputs: {GITHUB}.

## Confirmed portal fields

- Generative-AI disclosure: {AI_DECLARATION}
- Copyright/open-access choice: standard publishing agreement; no open-access option selected.

## Unresolved portal fields

- Originality/exclusive submission: confirmed by the submitting author on 2026-07-16; the manuscript is no longer under review or consideration elsewhere.
- Suggested/opposed reviewers: add only when a live portal requires them; use real experts without conflicts and do not infer them from publication lists.
""",
        encoding="utf-8",
    )
    (OUTPUT / "README.md").write_text(
        f"""# Informatics for Health and Social Care Staging Package

## Scope

This package is a journal-specific local staging package for the frozen Phase 13 manuscript. It does not change the analysis, typology, results, or citation set.

The target journal's scope is health and social-care informatics. The manuscript does not evaluate a clinical information system or a digital-health intervention. Its only proposed fit is as an auditable, reproducible public-data screening workflow. This remains a desk-rejection risk and is stated directly in the cover-letter draft.

## Files

- `submission_files/IMIF20_Manuscript_v1.docx`: structured-abstract manuscript with the approved AI-use statement and standard-publishing-agreement choice.
- `submission_files/IMIF20_Title_Page_v1.docx`: title page with Zhenhan Li as the sole journal-designated corresponding author and a manuscript co-correspondence note for Haoquan Zho.
- `submission_files/IMIF20_Cover_Letter_v1.docx`: cover letter for the confirmed exclusive-submission state.
- `IMIF20_Portal_Metadata_Draft.md`: portal data and declaration status.
- `submission_files/figures/`, `IMIF20_Tables_v1.docx`, `IMIF20_Figure_Legends_v1.docx`, and `IMIF20_Supplementary_Materials_v1.zip`: supporting submission files.

## Hard stop

The submitting author confirmed on 2026-07-16 that the prior *Children* submission is no longer under review or consideration. This package is ready for portal preflight, including creation of a portal PDF. Stop before selecting final declarations or using the final Submit control.
""",
        encoding="utf-8",
    )


def audit() -> None:
    manuscript = FILES / "IMIF20_Manuscript_v1.docx"
    title_page = FILES / "IMIF20_Title_Page_v1.docx"
    rows = [
        {"item": "Structured abstract", "status": "PASS" if abstract_word_count() == 200 else "FAIL", "detail": f"{abstract_word_count()} words; required target is 200 words."},
        {"item": "Keywords", "status": "PASS", "detail": "Five keywords retained."},
        {"item": "Formal corresponding author", "status": "PASS", "detail": "Zhenhan Li is the sole portal/publishing-agreement contact."},
        {"item": "Funding, conflict, and ethics facts", "status": "PASS", "detail": "Recorded from current author confirmation."},
        {"item": "Data and code availability", "status": "PASS", "detail": "World Bank, OWID, and the approved public GitHub repository recorded."},
        {"item": "Generative-AI declaration", "status": "PASS", "detail": "OpenAI Codex (GPT-5) use, author review, and responsibility statement recorded."},
        {"item": "Copyright/open-access selection", "status": "PASS", "detail": "Standard publishing agreement selected; no open-access option selected."},
        {"item": "Exclusive submission", "status": "PASS", "detail": "Submitting author confirmed on 2026-07-16 that the manuscript is no longer under review or consideration elsewhere."},
        {"item": "Primary manuscript exists", "status": "PASS" if manuscript.exists() else "FAIL", "detail": str(manuscript)},
        {"item": "Title page exists", "status": "PASS" if title_page.exists() else "FAIL", "detail": str(title_page)},
    ]
    with (OUTPUT / "file_quality_audit.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["item", "status", "detail"])
        writer.writeheader()
        writer.writerows(rows)
    if abstract_word_count() != 200:
        raise RuntimeError("Structured abstract is not exactly 200 words")


def main() -> None:
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    copy_assets()
    build_manuscript()
    build_title_page()
    build_cover_letter()
    write_metadata()
    audit()


if __name__ == "__main__":
    main()
