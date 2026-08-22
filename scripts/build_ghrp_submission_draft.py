"""Build a journal-specific, double-anonymized GHRP submission draft.

This script packages the frozen Phase 13 manuscript without changing the
analysis.  It intentionally does not create a final-submission-ready title
page or cover letter while the same work is pending at another journal.
"""

from __future__ import annotations

import csv
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


PROJECT = Path(__file__).resolve().parent.parent
SOURCE_PACKAGE = PROJECT / "reports/manuscript_package_v7_submission_draft"
SOURCE = SOURCE_PACKAGE / "children_main_manuscript_source.md"
REFERENCE_DOC = SOURCE_PACKAGE / "children_reference.docx"
CSL = SOURCE_PACKAGE / "children_numeric.csl"
BIB = PROJECT / "reports/manuscript_package_v4/references.bib"
OUTPUT = PROJECT / "reports/manuscript_package_v8_ghrp_draft"
FILES = OUTPUT / "submission_files"
FIGURES = FILES / "figures"
SUPPLEMENTARY = FILES / "supplementary"

TITLE = "Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023"
KEYWORDS = "child survival; under-5 mortality; per-capita CO2e; energy use; descriptive screening study"


def set_font(run, size=10, bold=None, italic=None):
    run.font.name = "Arial"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def style_document(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    for name, size in [("Title", 15), ("Heading 1", 13), ("Heading 2", 11), ("Heading 3", 10)]:
        style = doc.styles[name]
        style.font.name = "Arial"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
        style.font.size = Pt(size)
        style.font.bold = True
        style.paragraph_format.space_before = Pt(10)
        style.paragraph_format.space_after = Pt(5)


def add_title(doc: Document, text: str, subtitle: str | None = None) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    set_font(run, 15, bold=True)
    if subtitle:
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(subtitle)
        set_font(run, 9, italic=True)


def add_body(doc: Document, text: str, label: str | None = None) -> None:
    paragraph = doc.add_paragraph()
    if label:
        run = paragraph.add_run(label)
        set_font(run, 10, bold=True)
    run = paragraph.add_run(text)
    set_font(run, 10)


def clear_docx_identity(path: Path) -> None:
    doc = Document(path)
    props = doc.core_properties
    props.author = ""
    props.last_modified_by = ""
    props.comments = ""
    props.subject = ""
    props.category = ""
    props.keywords = ""
    props.title = TITLE
    doc.save(path)


def write_blinded_markdown() -> Path:
    source = SOURCE.read_text(encoding="utf-8")
    body = source.split("## 1. Introduction", 1)[1]
    body = "## 1. Introduction" + body.split("## Author Contributions", 1)[0]
    abstract = """## Abstract

**Background:** Child survival improved in many countries from 1990 to 2023, but the carbon and energy pressure endpoint patterns accompanying those gains may be heterogeneous. We examined how observed endpoint patterns differed across countries without estimating causal relationships.

**Methods:** We conducted a descriptive screening study using public country-year indicators already processed in the ai-topic-miner workflow. The analysis compared observed 1990 and 2023 endpoints rather than fitting a trajectory model. The primary outcome was under-5 mortality. The primary pressure metric was per-capita CO2e excluding LULUCF, with energy use per capita as a supporting pressure metric. Annual total CO2 was retained only as a risk contrast because it is more sensitive to population scale and national economic size than per-person pressure.

**Results:** After excluding aggregates, endpoint-incomplete countries, and South Sudan because of endpoint non-comparability, the main analysis retained 138 countries. The screen identified 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. Candidate examples remain provisional and require country-context review before prominent manuscript use.

**Conclusions:** Child survival gains were associated with heterogeneous carbon and energy endpoint patterns. This descriptive screening study is not intended for causal inference and identifies candidate cases warranting further investigation.

**Keywords:** """ + KEYWORDS + "\n"
    body = body.replace("## 2. Materials and Methods", "## 2. Methods")
    body = body.replace(
        "### 2.1. Data sources and variables\n\nThe workflow used",
        "### 2.1. Study design and data sources\n\nThis was a descriptive endpoint-screening analysis of existing public country-year indicators. It did not fit a trajectory model and was not intended for causal inference. The workflow used",
    )
    body = body.replace("### 2.2. Study sample", "### 2.2. Study sample and variables")
    body = body.replace("### 2.3. Endpoint calculations", "### 2.3. Endpoint calculations and screening analysis")
    body = body.replace("## 3. Results", "## 3. Results")
    body = body.replace("## 4. Discussion", "## 4. Discussion")
    body = body.replace("## 5. Limitations", "## 5. Limitations")
    body = body.replace("## 6. Conclusions", "## 6. Conclusions")
    body = re.sub(
        r"\n### 2\.6\. Use of generative AI and AI-assisted technologies\n\n.*?(?=\n## 3\. Results)",
        "\n",
        body,
        flags=re.DOTALL,
    )
    body = body.replace(
        "The Phase 13 rulebook locks the manuscript-facing typology by mapping the existing Phase 5 labels in `reports/child_health_pressure_typology.csv`. `absolute_decoupling_like` and `relative_decoupling_like` map to `low_pressure_child_survival_gain`; `pressure_intensive_health_gain` maps to `pressure_intensive_child_survival_gain`; and transition-economy or special historical cases map to `transition_or_special_case`.",
        "The manuscript-facing typology was deterministically mapped from the existing screening labels. `absolute_decoupling_like` and `relative_decoupling_like` map to `low_pressure_child_survival_gain`; `pressure_intensive_health_gain` maps to `pressure_intensive_child_survival_gain`; and transition-economy or special historical cases map to `transition_or_special_case`.",
    )
    body = body.replace(
        "The final submission package supports a conservative manuscript framing:",
        "This analysis supports a conservative interpretation:",
    )
    declaration = """
## Data availability

All source indicators are public country-year data from the World Bank and Our World in Data. The reproducible computational materials and audit outputs will be made available in a public repository upon acceptance. No individual-level data were used.

## Declaration of generative AI and AI-assisted technologies in the writing process

During the preparation of this work, the authors used OpenAI Codex to assist with code development, data-processing workflow support, and language editing. After using this tool, the authors reviewed and edited the content as needed and take full responsibility for the content of the published article.

## References
"""
    output = OUTPUT / "GHRP_Blinded_Manuscript_v1.md"
    output.write_text(f"# {TITLE}\n\n{abstract}\n{body.rstrip()}\n{declaration}", encoding="utf-8")
    return output


def build_blinded_manuscript() -> None:
    markdown = write_blinded_markdown()
    path = FILES / "GHRP_Blinded_Manuscript_v1.docx"
    command = [
        "pandoc", str(markdown), "--from", "markdown", "--citeproc",
        "--bibliography", str(BIB), "--csl", str(CSL),
        "--reference-doc", str(REFERENCE_DOC), "--output", str(path),
    ]
    subprocess.run(command, check=True)
    append_tables_and_legends(path)
    clear_docx_identity(path)


def summary_rows() -> list[list[str]]:
    with (PROJECT / "reports/final_main_results_table.csv").open(encoding="utf-8") as handle:
        summary = list(csv.DictReader(handle))
    return [[
        row["typology_v2"].replace("_", " "), row["n_countries"],
        f'{float(row["median_under5_change"]):.2f}',
        f'{float(row["median_percap_co2e_change"]):.2f}',
        f'{float(row["median_energy_change"]):.2f}',
        f'{row["interpretation"]} {row["caveat"]}',
    ] for row in summary]


def case_rows() -> list[list[str]]:
    with (PROJECT / "reports/manuscript_package_v6/final_case_selection_table.csv").open(encoding="utf-8") as handle:
        cases = [row for row in csv.DictReader(handle) if row["final_role"] in {"main_example", "contrast_example"}]
    return [[
        row["country_name"], row["typology"].replace("_", " "),
        row["final_role"].replace("_", " "), row["key_evidence"], row["caveat"],
    ] for row in cases]


def append_tables_and_legends(path: Path) -> None:
    doc = Document(path)
    style_document(doc)
    doc.add_page_break()
    add_body(doc, "Table 1. Study sample and typology summary.", "")
    add_table(
        doc,
        ["Typology", "n", "Median under-5 change", "Median CO2e change", "Median energy change", "Interpretation / caveat"],
        summary_rows(),
        [1.1, 0.35, 0.95, 0.85, 0.85, 2.4],
    )
    add_body(doc, "Observed endpoint changes are 2023 minus 1990. This descriptive screen is not intended for causal inference.")
    doc.add_page_break()
    add_body(doc, "Table 2. Main descriptive and contrast examples.", "")
    add_table(
        doc,
        ["Country", "Typology", "Role", "Key evidence", "Caveat"],
        case_rows(),
        [0.85, 1.15, 0.85, 2.0, 1.65],
    )
    add_body(doc, "These candidate cases are descriptive illustrations and are not transferable policy pathways. The complete case-eligibility and sensitivity records are retained as supplementary files.")
    doc.add_page_break()
    add_body(doc, "Figure legends", "")
    for label, legend in [
        ("Figure 1.", "Efficiency-frontier screening scatter for under-5 mortality endpoint change and per-capita CO2e endpoint change. Each point represents one eligible country. The plot is descriptive and does not estimate mechanisms or policy effects."),
        ("Figure 2.", "Counts of countries in the manuscript-facing typology. The categories summarize co-observed endpoints from 1990 to 2023 and do not identify transferable development pathways."),
        ("Figure 3.", "Selected descriptive and contrast country trajectories for Romania, the United States, Czechia, Nepal, and Bangladesh. Curves provide visual context, are not a formal trajectory model, and do not establish causal interpretation."),
        ("Figure S1.", "Sensitivity comparison after exclusions and typology consolidation. Transition/special cases are shown for transparency and require separate historical interpretation. This descriptive sensitivity check does not establish causal interpretation."),
    ]:
        add_body(doc, legend, f"{label} ")
    doc.save(path)


def add_table_borders(table) -> None:
    table_pr = table._tbl.tblPr
    borders = table_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        table_pr.append(borders)
    for edge, value in [("top", "single"), ("left", "nil"), ("bottom", "single"), ("right", "nil"), ("insideH", "single"), ("insideV", "nil")]:
        tag = qn(f"w:{edge}")
        node = borders.find(tag)
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        node.set(qn("w:val"), value)
        node.set(qn("w:sz"), "4")
        node.set(qn("w:color"), "808080")


def set_table_widths(table, widths: list[float]) -> None:
    table.autofit = False
    table.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for row in table.rows:
        for index, cell in enumerate(row.cells):
            cell.width = Inches(widths[index])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                for run in paragraph.runs:
                    set_font(run, 8)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], widths: list[float]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    for cell, header in zip(table.rows[0].cells, headers):
        cell.text = header
        for run in cell.paragraphs[0].runs:
            set_font(run, 8, bold=True)
    for values in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, values):
            cell.text = value
    add_table_borders(table)
    set_table_widths(table, widths)


def build_tables() -> None:
    doc = Document()
    style_document(doc)
    add_title(doc, "Tables", "Global Health Research and Policy | Research Article")
    add_body(doc, "Table 1. Study sample and typology summary.", "")
    add_table(doc, ["Typology", "n", "Median under-5 change", "Median CO2e change", "Median energy change", "Interpretation / caveat"], summary_rows(), [1.1, 0.35, 0.95, 0.85, 0.85, 2.4])
    add_body(doc, "Observed endpoint changes are 2023 minus 1990. This descriptive screen is not intended for causal inference.")
    doc.add_page_break()
    add_body(doc, "Table 2. Main descriptive and contrast examples.", "")
    add_table(doc, ["Country", "Typology", "Role", "Key evidence", "Caveat"], case_rows(), [0.85, 1.15, 0.85, 2.0, 1.65])
    add_body(doc, "These candidate cases are descriptive illustrations and are not transferable policy pathways. The complete case-eligibility and sensitivity records are retained as supplementary files.")
    doc.save(FILES / "GHRP_Tables_v1.docx")


def build_title_page() -> None:
    doc = Document()
    style_document(doc)
    add_title(doc, "PROVISIONAL TITLE PAGE - NOT FOR UPLOAD", "Global Health Research and Policy | Research Article")
    add_body(doc, "This page is deliberately provisional. The journal requires one corresponding author. The author group must select that person before portal upload. It must not be uploaded or used for final submission while the identical work remains under review at Children.")
    doc.add_paragraph()
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(TITLE)
    set_font(run, 14, bold=True)
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for text, superscript in [("Huifang Zhang", "a"), (", Mingwu Chen", "a"), (", Jiahua Pan", "a"), (", Xuzhong Zhang", "a"), (", Zhenhan Li", "b"), (", Haoquan Zho", "a")]:
        run = paragraph.add_run(text)
        set_font(run, 10)
        run = paragraph.add_run(superscript)
        run.font.superscript = True
        set_font(run, 8)
    add_body(doc, "a Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, Hefei, Anhui, China. Full postal-address details require author confirmation.")
    add_body(doc, "b Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China.")
    doc.add_paragraph()
    add_body(doc, "Corresponding author: [AUTHOR GROUP MUST SELECT ONE CORRESPONDING AUTHOR FOR GLOBAL HEALTH RESEARCH AND POLICY BEFORE THIS FILE IS UPLOADED].")
    add_body(doc, "Available confirmed contact records: Zhenhan Li, lizhenhan20@gmail.com; Haoquan Zho, zhouhq@ustc.edu.cn.")
    doc.add_paragraph()
    add_body(doc, "CRediT authorship contribution statement", "")
    add_body(doc, "Conceptualization, Methodology, Data curation, Formal analysis, Visualization, and Writing - original draft: Zhenhan Li. Clinical interpretation: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, and Haoquan Zho. Writing - review and editing: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, Zhenhan Li, and Haoquan Zho. Supervision: Haoquan Zho. All authors read and approved the final manuscript.")
    doc.add_paragraph()
    add_body(doc, "Funding", "")
    add_body(doc, "This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.")
    add_body(doc, "Declaration of competing interests", "")
    add_body(doc, "The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.")
    add_body(doc, "Ethics approval and consent to participate", "")
    add_body(doc, "Not applicable. This study used publicly available, non-identifiable country-year data and did not involve human participants or animals.")
    add_body(doc, "Consent for publication", "")
    add_body(doc, "Not applicable.")
    doc.save(FILES / "GHRP_Title_Page_v0_NOT_FOR_UPLOAD.docx")


def build_cover_letter() -> None:
    doc = Document()
    style_document(doc)
    add_title(doc, "PROVISIONAL COVER LETTER - NOT FOR UPLOAD", "Global Health Research and Policy | Research Article")
    add_body(doc, "Hard stop: the manuscript is currently pending review at Children. Global Health Research and Policy requires that a submitted article not be under consideration elsewhere. This document is a formatting draft only and must not be uploaded, signed, or submitted until the Children submission has been formally withdrawn or receives a final rejection.")
    doc.add_paragraph()
    add_body(doc, "Dear Editor,")
    add_body(doc, f"Please consider our manuscript, \"{TITLE},\" as an Original Article in Global Health Research and Policy.")
    add_body(doc, "This manuscript is a descriptive screening study of public country-year indicators from 1990 to 2023. It retains 138 countries and identifies 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. It reports co-observed endpoint patterns, is not intended for causal inference, and identifies candidate country cases for further contextual investigation.")
    add_body(doc, "The article is aligned with the journal's interest in population health and global health improvement because it provides an auditable cross-country comparison of child survival and carbon/energy pressure patterns. It does not present country examples as transferable policy models.")
    add_body(doc, "[REPLACE THIS BLOCK ONLY AFTER THE EXCLUSIVE-SUBMISSION CONDITION IS TRUE: All authors have approved the manuscript, author list, affiliations, contributions, funding, conflict-of-interest, ethics, and AI-use statements. The manuscript is original, has not been published previously, and is not under consideration elsewhere.]")
    add_body(doc, "Sincerely,")
    add_body(doc, "[Selected single corresponding author]")
    doc.save(FILES / "GHRP_Cover_Letter_v0_NOT_FOR_UPLOAD.docx")


def build_figure_legends() -> None:
    doc = Document()
    style_document(doc)
    add_title(doc, "Figure Legends", "Global Health Research and Policy | Research Article")
    legends = [
        ("Figure 1.", "Efficiency-frontier screening scatter for under-5 mortality endpoint change and per-capita CO2e endpoint change. Each point represents one eligible country. The plot is descriptive and does not estimate mechanisms or policy effects."),
        ("Figure 2.", "Counts of countries in the manuscript-facing typology. The categories summarize co-observed endpoints from 1990 to 2023 and do not identify transferable development pathways."),
        ("Figure 3.", "Selected descriptive and contrast country trajectories for Romania, the United States, Czechia, Nepal, and Bangladesh. Curves provide visual context, are not a formal trajectory model, and do not establish causal interpretation."),
        ("Figure S1.", "Sensitivity comparison after exclusions and typology consolidation. Transition/special cases are shown for transparency and require separate historical interpretation. This descriptive sensitivity check does not establish causal interpretation."),
    ]
    for label, legend in legends:
        add_body(doc, legend, f"{label} ")
    doc.save(FILES / "GHRP_Figure_Legends_v1.docx")


def copy_assets() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    SUPPLEMENTARY.mkdir(parents=True, exist_ok=True)
    figures = {
        "Figure_1_efficiency_frontier_scatter.png": PROJECT / "reports/phase6_innovation_figures/efficiency_frontier_scatter.png",
        "Figure_2_typology_summary_bar.png": PROJECT / "reports/phase6_innovation_figures/typology_v2_summary_bar.png",
        "Figure_3_representative_country_trajectories.png": SOURCE_PACKAGE / "submission_files/figures/Figure_3_representative_country_trajectories.png",
    }
    from PIL import Image
    for name, source in figures.items():
        with Image.open(source) as image:
            image.save(FIGURES / name, dpi=(300, 300))
    with Image.open(PROJECT / "reports/phase6_innovation_figures/sensitivity_exclusion_comparison_v2.png") as image:
        image.save(SUPPLEMENTARY / "Figure_S1_sensitivity_exclusion_comparison.png", dpi=(300, 300))
    for name in [
        "phase5_exclusion_audit.csv", "transition_economy_sensitivity.csv", "pressure_metric_contrast.csv",
        "phase7_manual_case_audit.csv", "final_case_examples_table.csv",
    ]:
        shutil.copy2(PROJECT / "reports" / name, SUPPLEMENTARY / name)
    (SUPPLEMENTARY / "README.md").write_text(
        """# Supplementary Material Inventory

- Figure S1: sensitivity comparison after exclusions and typology consolidation.
- `phase5_exclusion_audit.csv`: exclusion rules and country exclusions.
- `transition_economy_sensitivity.csv`: transition/special-case sensitivity record.
- `pressure_metric_contrast.csv`: annual total versus per-capita pressure contrast.
- `phase7_manual_case_audit.csv`: manual endpoint review record.
- `final_case_examples_table.csv`: candidate case examples and caveats.

All files support descriptive interpretation only. They do not estimate causal effects or validate transferable policy pathways.
""",
        encoding="utf-8",
    )
    with zipfile.ZipFile(FILES / "GHRP_Supplementary_Materials_v1.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for item in sorted(SUPPLEMENTARY.iterdir()):
            archive.write(item, item.name)
    shutil.copy2(BIB, FILES / "references.bib")


def write_notes() -> None:
    (OUTPUT / "GHRP_Author_Instructions_Audit.md").write_text(
        """# Global Health Research and Policy Submission Requirements Audit

Official guide reviewed: https://www.sciencedirect.com/journal/global-health-research-and-policy/publish/guide-for-authors (accessed 2026-07-15).

## Selected route

- Journal: *Global Health Research and Policy*
- Article type: Research Article / Original Article
- Current official submission URL: https://www.editorialmanager.com/ghrpj/default2.aspx
- Review model: double anonymized

## Requirements reflected in this draft

- A separate title page and anonymized manuscript are required. The blinded manuscript includes no author names, affiliations, acknowledgements, repository URL, or author metadata.
- The Research Article abstract is structured as Background, Methods, Results, and Conclusions and remains below the 350-word maximum.
- The draft uses five keywords, within the journal's maximum of five.
- The draft contains two tables and three main figures, within the six-table and six-figure limits.
- Editable DOCX files are supplied. Figures are separate 300-dpi PNG files.
- References are generated from the verified BibTeX source; the journal asks for numeric references and does not impose a strict submission style beyond consistency.
- The required generative-AI writing declaration is included in the anonymized manuscript immediately before the reference list. The figures are existing matplotlib data graphics, not generative-AI-created or altered artwork.
- The title-page draft includes CRediT contributions, funding, competing interests, ethics, and consent statements. The official Elsevier competing-interests Word declaration still needs to be generated at https://declarations.elsevier.com/ before any actual submission.

## Deliberate stop condition

The journal's submission declaration requires that the manuscript not be under consideration elsewhere. The identical manuscript is currently pending review at *Children*. Therefore this is a local formatting package only; no submission declaration, author approval, or final submission may be completed until that status changes.

## Live portal status checked on 2026-07-15

The current `ghrpj` Editorial Manager link supplied by the KeAi journal page displays: "Site under development. Do not use for live manuscript submission." The historic `ghrp` Editorial Manager portal separately reports that it closed to new submissions on 2025-08-29. Consequently no account registration, file upload, saved draft, PDF build, author approval, or submission was attempted. The editorial office contact listed by KeAi is `ghrp@whu.edu.cn`.
""",
        encoding="utf-8",
    )
    (OUTPUT / "GHRP_Declaration_And_Portal_Gates.md").write_text(
        """# GHRP Declaration and Portal Gates

## Confirmed manuscript facts

- Article category: Research Article / Original Article.
- Funding: no specific grant from public, commercial, or not-for-profit funders.
- Competing interests: none declared by the authors.
- Ethics approval and consent: not applicable; only public, non-identifiable country-year data were used.
- AI writing disclosure: OpenAI Codex assisted code development, workflow support, and language editing; the authors reviewed and edited outputs and accept full responsibility.
- Figures: existing matplotlib data graphics; no generative-AI-created or altered figures are included.

## Must be confirmed at the actual submission stage

1. **Exclusive-submission declaration:** currently false while the identical manuscript is pending at *Children*. Do not tick it, sign it, approve authorship in GHRP, or submit GHRP until the Children submission is formally withdrawn or finally rejected.
2. **One corresponding author:** GHRP's guide asks authors to appoint one corresponding author. The author group must choose either Zhenhan Li or Haoquan Zho for the GHRP portal and title page. This package intentionally does not choose on the authors' behalf.
3. **Full pediatric-affiliation postal address:** confirm the exact postal address to use for the First Affiliated Hospital of USTC before finalizing the title page.
4. **Official competing-interests declaration:** generate and upload the Word document from Elsevier's declarations tool after the journal route is genuinely available.
5. **APC and licence:** reconfirm the journal's current APC and CC BY terms at the final submission stage. The official guide showed USD 1,800 excluding taxes when this package was prepared.
6. **Final files and authorship:** verify all six names, e-mails, affiliations, CRediT roles, and final Word/PDF proof in Editorial Manager.

## Current portal blocker

The KeAi-provided Editorial Manager destination (`ghrpj`) currently states that the site is under development and must not be used for live manuscript submission. The former `ghrp` portal is closed to new submissions. Do not register, upload, create a draft, build a PDF, or submit until KeAi opens a valid live portal or the editorial office gives a written route.
""",
        encoding="utf-8",
    )
    (OUTPUT / "GHRP_Portal_Metadata_Draft.md").write_text(
        """# Global Health Research and Policy Portal Metadata Draft

## Submission status

**LOCAL DRAFT ONLY.** The same manuscript is pending at *Children*. Do not attest that it is not under consideration elsewhere, do not approve authors, and do not submit this journal draft. The current KeAi Editorial Manager destination is under development and explicitly cannot be used for live submission.

## Article

- Article type: Research Article / Original Article
- Title: Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023
- Keywords: child survival; under-5 mortality; per-capita CO2e; energy use; descriptive screening study

## Authors

1. Huifang Zhang — `zhangjiang1024@163.com` — affiliation a
2. Mingwu Chen — `chenmingwu01@163.com` — affiliation a
3. Jiahua Pan — `panjiahua1960@qq.com` — affiliation a
4. Xuzhong Zhang — `zhxzhong1983@163.com` — affiliation a
5. Zhenhan Li — `lizhenhan20@gmail.com` — affiliation b
6. Haoquan Zho — `zhouhq@ustc.edu.cn` — affiliation a

Affiliation a: Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, Hefei, Anhui, China. **Exact full postal address must be confirmed before finalization.**

Affiliation b: Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China.

## Corresponding-author gate

The portal should contain **one** GHRP corresponding author. The author group has not yet selected whether this is Zhenhan Li or Haoquan Zho. Do not infer the selection from the submitting-account e-mail.

## Data statement

All source indicators are public country-year data from the World Bank and Our World in Data. Reproducible computational materials and audit outputs will be made available in a public repository upon acceptance. No individual-level data were used.
""",
        encoding="utf-8",
    )
    (OUTPUT / "README.md").write_text(
        """# Global Health Research and Policy Submission Draft

## Purpose

This is a separate, double-anonymized formatting package for *Global Health Research and Policy*. It does not modify the frozen analysis, the Phase 13 manuscript, or the submitted *Children* materials.

## Non-submission boundary

The manuscript is currently pending at *Children*. It is therefore not eligible for final submission to this journal. In addition, the current KeAi Editorial Manager destination states that it is under development and must not be used for live submission. This package is for local review only. It must stop before account registration, file upload, any exclusive-submission attestation, author approval, PDF approval, or final submit action.

## Files prepared

- `submission_files/GHRP_Blinded_Manuscript_v1.docx`: anonymized main manuscript with references and tables.
- `submission_files/GHRP_Title_Page_v0_NOT_FOR_UPLOAD.docx`: provisional author page; one corresponding author and the first affiliation's full postal address are still required.
- `submission_files/GHRP_Cover_Letter_v0_NOT_FOR_UPLOAD.docx`: a formatting draft that intentionally cannot be used while *Children* is active.
- `submission_files/GHRP_Figure_Legends_v1.docx`: legends for the separate figures.
- `submission_files/figures/`: Figure 1-3, separate 300-dpi PNG files.
- `submission_files/GHRP_Tables_v1.docx`: table review copy; the same tables are included in the blinded manuscript.
- `submission_files/GHRP_Supplementary_Materials_v1.zip`: supplementary figure and audit files.

## Required before real portal completion

Read `GHRP_Declaration_And_Portal_Gates.md` and `GHRP_Author_Instructions_Audit.md`. The immediate factual gate is the active *Children* submission; the remaining formatting gates are one corresponding author and the exact full address for the USTC affiliation.
""",
        encoding="utf-8",
    )
    (OUTPUT / "GHRP_Live_Portal_Status_2026-07-15.md").write_text(
        """# Global Health Research and Policy Live Portal Status

Checked: 2026-07-15.

## Official routes checked

1. KeAi journal page: https://www.keaipublishing.com/en/journals/global-health-research-and-policy/
   - The `Submit your paper` link resolves to `https://www.editorialmanager.com/ghrpj/default2.aspx`.
   - That page displays: **"Site under development. Do not use for live manuscript submission."**
2. Historic BMC-era Editorial Manager page: `https://www.editorialmanager.com/ghrp/default2.aspx`.
   - It reports that the journal ceased to publish with BMC on 31 December 2025 and that the current submission site closed to new submissions on 29 August 2025.
3. KeAi open-access page: https://www.keaipublishing.com/en/journals/global-health-research-and-policy/open-access/
   - Editorial-office contact: `ghrp@whu.edu.cn`.

## Decision

No live portal action was performed: no registration, no login, no upload, no saved draft, no PDF build, no author approval, and no final submission. The reason is the journal's own live-portal notice, independent of the separate exclusive-submission restriction created by the active *Children* submission.

## Next valid action

Wait for KeAi to activate the new submission system or obtain written instructions from the editorial office. Before any GHRP submission then reassess the status of the *Children* manuscript, choose one GHRP corresponding author, confirm the full USTC affiliation address, and generate the official Elsevier competing-interests declaration document.
""",
        encoding="utf-8",
    )


def audit() -> None:
    text = (OUTPUT / "GHRP_Blinded_Manuscript_v1.md").read_text(encoding="utf-8")
    forbidden = ["Huifang Zhang", "Mingwu Chen", "Jiahua Pan", "Xuzhong Zhang", "Zhenhan Li", "Haoquan Zho", "@gmail.com", "@ustc.edu.cn", "Carl6231", "github.com"]
    hits = [item for item in forbidden if item.lower() in text.lower()]
    docx_text = subprocess.run(["pandoc", str(FILES / "GHRP_Blinded_Manuscript_v1.docx"), "--to", "plain"], check=True, capture_output=True, text=True).stdout
    docx_hits = [item for item in forbidden if item.lower() in docx_text.lower()]
    with (OUTPUT / "file_quality_audit.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "role", "exists", "status", "issue"])
        writer.writeheader()
        writer.writerows([
            {"file": "GHRP_Blinded_Manuscript_v1.docx", "role": "anonymized manuscript", "exists": (FILES / "GHRP_Blinded_Manuscript_v1.docx").exists(), "status": "PASS" if not docx_hits else "FAIL", "issue": "; ".join(docx_hits) if docx_hits else "No author identifiers or repository URL detected in document text."},
            {"file": "GHRP_Title_Page_v0_NOT_FOR_UPLOAD.docx", "role": "title page", "exists": (FILES / "GHRP_Title_Page_v0_NOT_FOR_UPLOAD.docx").exists(), "status": "HOLD", "issue": "Select one corresponding author and confirm the complete first-affiliation postal address before upload."},
            {"file": "GHRP_Cover_Letter_v0_NOT_FOR_UPLOAD.docx", "role": "cover letter", "exists": (FILES / "GHRP_Cover_Letter_v0_NOT_FOR_UPLOAD.docx").exists(), "status": "HOLD", "issue": "Do not use while identical manuscript is pending at Children."},
            {"file": "figures/Figure_1_efficiency_frontier_scatter.png", "role": "main figure", "exists": (FIGURES / "Figure_1_efficiency_frontier_scatter.png").exists(), "status": "PASS", "issue": "Separate 300-dpi PNG."},
            {"file": "figures/Figure_2_typology_summary_bar.png", "role": "main figure", "exists": (FIGURES / "Figure_2_typology_summary_bar.png").exists(), "status": "PASS", "issue": "Separate 300-dpi PNG."},
            {"file": "figures/Figure_3_representative_country_trajectories.png", "role": "main figure", "exists": (FIGURES / "Figure_3_representative_country_trajectories.png").exists(), "status": "PASS", "issue": "Separate 300-dpi PNG."},
            {"file": "GHRP_Supplementary_Materials_v1.zip", "role": "supplement", "exists": (FILES / "GHRP_Supplementary_Materials_v1.zip").exists(), "status": "PASS", "issue": "Supplement captions and inventory are included in the archive."},
        ])
    if hits or docx_hits:
        raise RuntimeError(f"Blinding audit failed: markdown={hits}; docx={docx_hits}")
    forbidden_claims = [
        "caused", "proved", "demonstrated causality", "confirmed decoupling",
        "successful model", "policy success", "first evidence", "novel proof",
        "ai discovered", "causal effect", "impact of carbon on mortality",
        "proves decoupling", "low-carbon success story", "definitive pathway",
        "validated policy model",
    ]
    claim_files = [
        OUTPUT / "GHRP_Blinded_Manuscript_v1.md",
        OUTPUT / "GHRP_Author_Instructions_Audit.md",
        OUTPUT / "GHRP_Declaration_And_Portal_Gates.md",
        OUTPUT / "GHRP_Portal_Metadata_Draft.md",
        OUTPUT / "README.md",
    ]
    rows = []
    for claim_file in claim_files:
        lines = claim_file.read_text(encoding="utf-8").splitlines()
        for phrase in forbidden_claims:
            pattern = re.compile(r"(?<![A-Za-z])" + re.escape(phrase) + r"(?![A-Za-z])", flags=re.IGNORECASE)
            matched = [(index + 1, line) for index, line in enumerate(lines) if pattern.search(line)]
            if matched:
                for index, line in matched:
                    rows.append({"file": claim_file.name, "phrase": phrase, "line_or_context": f"{index}: {line}", "status": "FLAG", "suggested_revision": "Replace with conservative descriptive wording."})
            else:
                rows.append({"file": claim_file.name, "phrase": phrase, "line_or_context": "not found", "status": "PASS", "suggested_revision": ""})
    with (OUTPUT / "GHRP_Claim_Boundary_Audit.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "phrase", "line_or_context", "status", "suggested_revision"])
        writer.writeheader()
        writer.writerows(rows)
    flags = [row for row in rows if row["status"] == "FLAG"]
    if flags:
        raise RuntimeError(f"Claim-boundary audit failed: {flags}")


def main() -> None:
    FILES.mkdir(parents=True, exist_ok=True)
    build_blinded_manuscript()
    build_tables()
    build_title_page()
    build_cover_letter()
    build_figure_legends()
    copy_assets()
    write_notes()
    audit()


if __name__ == "__main__":
    main()
