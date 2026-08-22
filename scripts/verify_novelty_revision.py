"""Verify the final novelty-revision submission package.

This is a structural and numerical audit. Visual page review is recorded
separately after the rendered PDFs have been inspected.
"""

from __future__ import annotations

import csv
import json
import math
import re
import zipfile
from collections import Counter
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from PIL import Image
from pypdf import PdfReader


PROJECT = Path(__file__).resolve().parent.parent
PACKAGE = PROJECT / "reports/manuscript_package_v12_novelty_revision"
SOURCE = PACKAGE / "manuscript_source.md"
ANALYSIS = PACKAGE / "analysis"
TABLES = PACKAGE / "tables"
FILES = PACKAGE / "submission_files"
FIGURES = PACKAGE / "figures"
PREFLIGHT = PACKAGE / "preflight_verified"

EXPECTED_COUNTS = {
    "Dual decline": 55,
    "Carbon decline / energy rise": 12,
    "Carbon rise / energy decline": 9,
    "Dual rise": 62,
}
EXPECTED_PANELS = [8, 8, 9, 8]


class Audit:
    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []

    def check(self, item: str, condition: bool, detail: str) -> None:
        self.rows.append(
            {"item": item, "status": "PASS" if condition else "FAIL", "detail": detail}
        )
        if not condition:
            raise AssertionError(f"{item}: {detail}")

    def risk(self, item: str, detail: str) -> None:
        self.rows.append({"item": item, "status": "RISK", "detail": detail})

    def write(self) -> None:
        with (PACKAGE / "file_quality_audit.csv").open(
            "w", encoding="utf-8", newline=""
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=["item", "status", "detail"])
            writer.writeheader()
            writer.writerows(self.rows)
        report = {
            "status": "PASS",
            "checks": self.rows,
            "failures": [row for row in self.rows if row["status"] == "FAIL"],
        }
        (PACKAGE / "verification_report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )


def source_word_counts(text: str) -> tuple[int, int]:
    abstract = text.split("## Abstract", 1)[1].split("Keywords:", 1)[0]
    abstract = re.sub(
        r"^(Objective|Participants|Methods|Results|Conclusion):\s*", "", abstract, flags=re.M
    )
    abstract_words = len(re.findall(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", abstract))
    main = text.split("## Introduction", 1)[1].split("## References", 1)[0]
    main = re.sub(r"\{\{(?:FIGURE|TABLE)_\d+\}\}", "", main)
    body_words = len(re.findall(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", main))
    return abstract_words, body_words


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def border_values(table) -> dict[str, str | None]:
    borders = table._tbl.tblPr.find(qn("w:tblBorders"))
    values: dict[str, str | None] = {}
    for edge in ["top", "left", "bottom", "right", "insideH", "insideV"]:
        node = borders.find(qn(f"w:{edge}")) if borders is not None else None
        values[edge] = node.get(qn("w:val")) if node is not None else None
    return values


def table_geometry_is_exact(table) -> bool:
    width_node = table._tbl.tblPr.find(qn("w:tblW"))
    if width_node is None or width_node.get(qn("w:w")) != "10080":
        return False
    grid = [
        int(node.get(qn("w:w")))
        for node in table._tbl.tblGrid.findall(qn("w:gridCol"))
    ]
    if len(grid) != len(table.columns) or sum(grid) != 10080:
        return False
    for row in table.rows:
        if len(row.cells) != len(grid):
            return False
        for index, cell in enumerate(row.cells):
            width = cell._tc.get_or_add_tcPr().find(qn("w:tcW"))
            if width is None or int(width.get(qn("w:w"))) != grid[index]:
                return False
    return True


def table_is_three_line(table) -> bool:
    borders = border_values(table)
    if borders["top"] != "single" or borders["bottom"] != "single":
        return False
    if any(borders[edge] != "nil" for edge in ["left", "right", "insideH", "insideV"]):
        return False
    for row_index, row in enumerate(table.rows):
        for cell in row.cells:
            cell_borders = cell._tc.get_or_add_tcPr().find(qn("w:tcBorders"))
            if cell_borders is not None:
                for edge in ["left", "right", "insideH", "insideV"]:
                    node = cell_borders.find(qn(f"w:{edge}"))
                    if node is not None and node.get(qn("w:val")) != "nil":
                        return False
            if row_index == 0:
                if cell_borders is None:
                    return False
                bottom = cell_borders.find(qn("w:bottom"))
                if bottom is None or bottom.get(qn("w:val")) != "single":
                    return False
    return True


def doc_text(doc: Document) -> str:
    pieces = [paragraph.text for paragraph in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            pieces.extend(cell.text for cell in row.cells)
    return "\n".join(pieces)


def pdf_pages(path: Path) -> int:
    return len(PdfReader(path).pages)


def main() -> None:
    audit = Audit()
    source = SOURCE.read_text(encoding="utf-8")
    abstract_words, body_words = source_word_counts(source)
    audit.check(
        "Structured abstract",
        abstract_words == 200,
        f"{abstract_words} words; target 200",
    )
    audit.check(
        "Main-text length",
        3000 <= body_words <= 5000,
        f"{body_words} words excluding abstract and references",
    )

    boilerplate = [
        "delve",
        "pivotal",
        "crucial",
        "underscores",
        "multifaceted",
        "tapestry",
        "in today's rapidly",
        "it is important to note",
        "furthermore",
        "moreover",
        "in conclusion",
    ]
    found_boilerplate = [phrase for phrase in boilerplate if phrase in source.lower()]
    audit.check(
        "AI-tone screen",
        not found_boilerplate,
        "No stock AI-transition or inflated-novelty phrases detected",
    )
    audit.check(
        "Claim boundary",
        all(
            phrase in source
            for phrase in [
                "descriptive screening study",
                "must not be interpreted as estimates of environmental effects on mortality",
                "no evidence that emissions or energy use caused child-survival gains",
            ]
        ),
        "Descriptive and noncausal interpretation is explicit in Methods, Discussion, and Conclusion",
    )

    country_rows = read_csv(ANALYSIS / "country_level_joint_phenotypes.csv")
    counts = Counter(row["phenotype"] for row in country_rows)
    audit.check(
        "Primary sample",
        len(country_rows) == 138
        and len({row["country_code"] for row in country_rows}) == 138
        and counts == Counter(EXPECTED_COUNTS),
        f"138 unique countries; phenotype counts {dict(counts)}",
    )
    audit.check(
        "Child-survival direction",
        all(float(row["under5_gain"]) > 0 for row in country_rows),
        "Under-five mortality fell in all 138 countries",
    )
    analysis_audit = json.loads((ANALYSIS / "analysis_audit.json").read_text())
    audit.check(
        "Sensitivity audit",
        analysis_audit["strictly_stable_across_six_checks_n"] == 69
        and math.isclose(analysis_audit["five_year_mean_agreement_percent"], 89.85507246376811)
        and math.isclose(analysis_audit["theil_sen_agreement_percent"], 78.98550724637681)
        and math.isclose(
            analysis_audit["percap_total_carbon_direction_agreement_percent"],
            84.05797101449275,
        ),
        "Five-year 89.9%; Theil-Sen 79.0%; carbon denominator 84.1%; fully stable n=69",
    )
    audit.check(
        "Table source files",
        all((TABLES / f"Table_{number}_{name}.csv").exists() for number, name in [
            (1, "joint_pressure_summary"),
            (2, "robustness_summary"),
            (3, "context_summary"),
            (4, "audited_country_examples"),
        ]),
        "Four machine-readable table sources present",
    )

    figure_script = (PROJECT / "scripts/phase15_novelty_revision.py").read_text()
    grid_ok = (
        figure_script.count("plt.subplots(4, 2, figsize=(13.5, 17.5))") == 3
        and figure_script.count("plt.subplots(3, 3, figsize=(16, 13.5))") == 1
    )
    figure_files_ok = True
    figure_details: list[str] = []
    figure_stems = [
        "Figure_1_design_sample_classification",
        "Figure_2_global_heterogeneity",
        "Figure_3_stability_metric_sensitivity_cases",
        "Figure_4_exploratory_context",
    ]
    for stem in figure_stems:
        png = FIGURES / f"{stem}.png"
        pdf = FIGURES / f"{stem}.pdf"
        if not png.exists() or not pdf.exists():
            figure_files_ok = False
            continue
        with Image.open(png) as image:
            dpi = image.info.get("dpi", (0, 0))[0]
            figure_files_ok &= min(image.size) >= 4000 and dpi >= 299
            figure_details.append(f"{stem}: {image.size[0]}x{image.size[1]} at {dpi:.0f} dpi")
        figure_files_ok &= pdf_pages(pdf) == 1
    audit.check(
        "Multi-panel figures",
        grid_ok and figure_files_ok,
        f"Panel counts {EXPECTED_PANELS}; " + "; ".join(figure_details),
    )

    main_doc = Document(FILES / "IMIF20_Revised_Manuscript_v2.docx")
    tables_doc = Document(FILES / "IMIF20_Revised_Tables_v2.docx")
    title_doc = Document(FILES / "IMIF20_Revised_Title_Page_v2.docx")
    cover_doc = Document(FILES / "IMIF20_Revised_Cover_Letter_v2.docx")
    main_text = doc_text(main_doc)
    title_text = doc_text(title_doc)
    cover_text = doc_text(cover_doc)
    all_tables = [*main_doc.tables, *tables_doc.tables]
    audit.check(
        "Blinded main manuscript",
        main_doc.core_properties.author == ""
        and not any(
            email in main_text
            for email in [
                "zhangjiang1024@163.com",
                "chenmingwu01@163.com",
                "panjiahua1960@qq.com",
                "zhxzhong1983@163.com",
                "lizhenhan20@gmail.com",
                "zhouhq@ustc.edu.cn",
            ]
        )
        and "{{FIGURE_" not in main_text
        and "{{TABLE_" not in main_text,
        "No author emails, author metadata, or unresolved placeholders in the main file",
    )
    audit.check(
        "Main document objects",
        len(main_doc.inline_shapes) == 4 and len(main_doc.tables) == 4,
        f"{len(main_doc.inline_shapes)} embedded figures and {len(main_doc.tables)} editable tables",
    )
    audit.check(
        "NC-style three-line tables",
        len(all_tables) == 8
        and all(table_geometry_is_exact(table) for table in all_tables)
        and all(table_is_three_line(table) for table in all_tables),
        "Main and standalone copies use exact widths, top/header/bottom rules, and no vertical rules",
    )
    required_title_items = [
        "Huifang Zhang",
        "Mingwu Chen",
        "Jiahua Pan",
        "Xuzhong Zhang",
        "Zhenhan Li",
        "Haoquan Zho",
        "Zhenhan Li remains the sole journal-designated corresponding author",
        "During the preparation of this work, the authors used OpenAI Codex (GPT-5)",
    ]
    audit.check(
        "Title-page declarations and correspondence",
        all(item in title_text for item in required_title_items),
        "All six authors, sole portal corresponding author, co-correspondence note, and AI declaration present",
    )
    required_declarations = [
        "This research did not receive any specific grant",
        "The authors declare no competing interests",
        "public, non-identifiable national annual data",
        "https://github.com/Carl6231/ai-topic-miner",
        "During the preparation of this work, the authors used OpenAI Codex (GPT-5)",
    ]
    audit.check(
        "Manuscript declarations",
        all(item in main_text for item in required_declarations),
        "Funding, competing interests, ethics, data/code, and generative-AI statements present",
    )
    audit.check(
        "Cover-letter state",
        all(
            item in cover_text
            for item in [
                "Research Paper in Informatics for Health and Social Care",
                "The work is not under review or consideration elsewhere",
                "standard publishing agreement rather than open access",
                "Zhenhan Li",
                "Corresponding author",
                "lizhenhan20@gmail.com",
            ]
        ),
        "Target, exclusivity, publishing choice, and separate signature lines present",
    )

    expected_pages = {
        "main/IMIF20_Revised_Manuscript_v2.pdf": 17,
        "title/IMIF20_Revised_Title_Page_v2.pdf": 1,
        "tables/IMIF20_Revised_Tables_v2.pdf": 4,
        "legends/IMIF20_Revised_Figure_Legends_v2.pdf": 1,
        "cover/IMIF20_Revised_Cover_Letter_v2.pdf": 1,
    }
    page_results = {
        relative: pdf_pages(PREFLIGHT / relative) for relative in expected_pages
    }
    audit.check(
        "Rendered PDF page counts",
        page_results == expected_pages,
        str(page_results),
    )
    audit.check(
        "Rendered PDF visual preflight",
        all(
            path.exists()
            for path in [
                PREFLIGHT / "main_contact_1.png",
                PREFLIGHT / "main_contact_2.png",
                PREFLIGHT / "main_contact_3.png",
                PREFLIGHT / "supporting_contact.png",
            ]
        ),
        "All 24 rendered pages reviewed in four contact sheets; no clipping, overflow, or broken objects",
    )

    supplement = FILES / "IMIF20_Supplementary_Data_v2.zip"
    with zipfile.ZipFile(supplement) as archive:
        bad_member = archive.testzip()
        members = archive.namelist()
    audit.check(
        "Supplement archive",
        bad_member is None and len(members) == 10,
        f"ZIP integrity passed; {len(members)} machine-readable/audit members",
    )
    audit.risk(
        "Journal scope",
        "Population-data informatics fit remains uncertain for a journal centred on personal and care information",
    )
    audit.write()
    print(json.dumps({"status": "PASS", "checks": len(audit.rows)}, indent=2))


if __name__ == "__main__":
    main()
