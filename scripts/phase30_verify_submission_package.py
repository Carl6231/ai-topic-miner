#!/usr/bin/env python3
"""Verify the v14 submission package and local DOCX-to-PDF proof boundary."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import zipfile
from pathlib import Path

from docx import Document
from PIL import Image
from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reports" / "manuscript_package_v14_certainty_stability_reconstruction"
FILES = PACKAGE / "submission_files"
PREFLIGHT = PACKAGE / "preflight_final3"
AUDITS = PACKAGE / "document_audits"

TITLE = (
    "Classification certainty is not temporal stability: machine-readable carbon-energy "
    "evidence states accompanying child-survival gains, 1990-2023"
)
FUNDING = (
    "This research did not receive any specific grant from funding agencies in the public, "
    "commercial, or not-for-profit sectors."
)
COI = "The authors declare no competing interests."
AI_START = "During revision, the authors used OpenAI Codex (GPT-5)"

CHECKS: list[dict[str, object]] = []


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check(name: str, condition: bool, detail: str) -> None:
    record = {"name": name, "status": "PASS" if condition else "FAIL", "detail": detail}
    CHECKS.append(record)
    print(f"{record['status']} | {name} | {detail}")


def docx_text(path: Path) -> str:
    doc = Document(path)
    chunks = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            chunks.extend(cell.text for cell in row.cells)
    for section in doc.sections:
        chunks.extend(p.text for p in section.header.paragraphs)
        chunks.extend(p.text for p in section.footer.paragraphs)
    return "\n".join(chunks)


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\u200b", "")).strip()


def verify_required_files() -> None:
    required = [
        FILES / "IMIF20_v14_Blinded_Manuscript.docx",
        FILES / "IMIF20_v14_Title_Page.docx",
        FILES / "IMIF20_v14_Tables.docx",
        FILES / "IMIF20_v14_Figure_Legends.docx",
        FILES / "IMIF20_v14_Cover_Letter.docx",
        FILES / "IMIF20_v14_Supplementary_Data.zip",
        FILES / "figure_alt_text.csv",
        PACKAGE / "IMIF20_v14_Portal_Metadata.md",
        PACKAGE / "IMIF20_v14_Portal_Metadata.json",
        PACKAGE / "submission_build_manifest.json",
        PACKAGE / "submission_file_inventory.csv",
    ]
    for path in required:
        check(f"required:{path.name}", path.is_file() and path.stat().st_size > 0, str(path.relative_to(ROOT)))


def verify_manifest() -> None:
    manifest = json.loads((PACKAGE / "submission_build_manifest.json").read_text(encoding="utf-8"))
    check("manifest:target", manifest["target_journal"] == "Informatics for Health and Social Care", manifest["target_journal"])
    check("manifest:type", manifest["article_type"] == "Research Paper", manifest["article_type"])
    check("manifest:publication_route", manifest["open_access_choice"] == "STANDARD_NON_OPEN_ACCESS_NO_APC", manifest["open_access_choice"])
    check("manifest:stop_boundary", "Submit" in manifest["stop_boundary"], manifest["stop_boundary"])
    hash_ok = True
    missing: list[str] = []
    for record in manifest["files"]:
        path = PACKAGE / record["path"]
        if not path.is_file() or sha256(path) != record["sha256"] or path.stat().st_size != record["bytes"]:
            hash_ok = False
            missing.append(record["path"])
    check("manifest:file_hashes", hash_ok, "all manifest hashes and sizes match" if hash_ok else ", ".join(missing))
    inventory_rows = list(csv.DictReader((PACKAGE / "submission_file_inventory.csv").open(encoding="utf-8")))
    check("manifest:inventory_count", len(inventory_rows) == len(manifest["files"]), f"{len(inventory_rows)} inventory rows")


def verify_documents() -> None:
    paths = {
        "main": FILES / "IMIF20_v14_Blinded_Manuscript.docx",
        "title": FILES / "IMIF20_v14_Title_Page.docx",
        "tables": FILES / "IMIF20_v14_Tables.docx",
        "legends": FILES / "IMIF20_v14_Figure_Legends.docx",
        "cover": FILES / "IMIF20_v14_Cover_Letter.docx",
    }
    texts = {key: docx_text(path) for key, path in paths.items()}
    for key, path in paths.items():
        doc = Document(path)
        check(f"docx:{key}:title_property", bool(doc.core_properties.title), doc.core_properties.title or "missing")
    for key in ["main", "tables", "legends"]:
        author = Document(paths[key]).core_properties.author or ""
        check(f"docx:{key}:blinded_metadata", not author.strip(), "author metadata blank")
    identifiers = [
        "Huifang Zhang", "Mingwu Chen", "Jiahua Pan", "Xuzhong Zhang", "Zhenhan Li",
        "Haoquan Zho", "lizhenhan20@gmail.com", "Guangzhou Medical University",
        "University of Science and Technology of China",
    ]
    leaked = [value for value in identifiers if value.lower() in texts["main"].lower()]
    check("docx:main:identity_scan", not leaked, "no author identifiers" if not leaked else ", ".join(leaked))
    check("docx:title:locked_title", TITLE in texts["title"], TITLE)
    check("docx:main:locked_title", TITLE in texts["main"], TITLE)
    check("docx:title:authors", all(name in texts["title"] for name in identifiers[:6]), "six author names present")
    check("docx:title:correspondence", "sole journal-designated corresponding author" in texts["title"] and "Co-correspondence note" in texts["title"], "Zhenhan Li designated; Haoquan Zho title-page note")
    check("docx:title:funding", FUNDING in texts["title"], FUNDING)
    check("docx:title:coi", COI in texts["title"], COI)
    check("docx:title:ai", AI_START in texts["title"] and "not listed as an author" in texts["title"], "AI disclosure present")
    check("docx:main:declarations", FUNDING in texts["main"] and COI in texts["main"] and AI_START in texts["main"], "funding, COI and AI-use statements present")
    check("docx:main:ethics", "public, non-identifiable national annual data" in texts["main"] and "did not involve human participants" in texts["main"], "ethics/consent statement present")
    check("docx:cover:children", "children-4469324" in texts["cover"] and "rejected and is no longer under consideration" in texts["cover"], "prior submission closed")
    check("docx:cover:scope", "population-level public indicators rather than personal records" in texts["cover"], "scope limitation transparent")
    tex_tokens = ["**", "\\(", "\\)", "\\Delta", "\\hat", "\\geq", "\\leq", "`"]
    found = [token for token in tex_tokens if token in texts["main"]]
    check("docx:main:no_markup_artifacts", not found, "no Markdown/LaTeX tokens" if not found else ", ".join(found))
    for label in ["Figure 1", "Figure 2", "Figure 3", "Figure 4", "Table 1", "Table 2", "Table 3", "Table 4"]:
        check(f"docx:main:callout:{label}", f"[{label} near here]" in texts["main"], label)
    table_doc = Document(paths["tables"])
    check("docx:tables:count", len(table_doc.tables) == 4, f"{len(table_doc.tables)} editable tables")
    for number, table in enumerate(table_doc.tables, 1):
        csv_path = PACKAGE / "tables" / [
            "table_1_window_state_summary.csv",
            "table_2_primary_certainty_stability_results.csv",
            "table_3_simulation_validation_gates.csv",
            "table_4_evidence_gate_validation.csv",
        ][number - 1]
        expected = list(csv.reader(csv_path.open(encoding="utf-8")))
        actual = [[normalize(cell.text) for cell in row.cells] for row in table.rows]
        expected_normalized = [[normalize(cell) for cell in row] for row in expected]
        check(f"docx:table:{number}:content", actual == expected_normalized, f"{len(actual) - 1} data rows match authoritative CSV")
        trpr = table.rows[0]._tr.get_or_add_trPr()
        check(f"docx:table:{number}:header", trpr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tblHeader") is not None, "first row repeats as header")


def verify_a11y() -> None:
    reports = sorted(AUDITS.glob("IMIF20_v14_*_a11y.json"))
    check("a11y:report_count", len(reports) == 5, f"{len(reports)} DOCX audit reports")
    for path in reports:
        payload = json.loads(path.read_text(encoding="utf-8"))
        findings = payload.get("findings", [])
        check(f"a11y:{path.stem}", not findings, f"{len(findings)} findings")


def verify_figures() -> None:
    alt_rows = list(csv.DictReader((FILES / "figure_alt_text.csv").open(encoding="utf-8")))
    check("figures:alt_text_count", len(alt_rows) == 8 and all(row["alt_text"].strip() for row in alt_rows), f"{len(alt_rows)} alt-text records")
    for prefix, keys in [("figures", ["1", "2", "3", "4"]), ("supplementary_figures", ["S1", "S2", "S3", "S4"])]:
        for key in keys:
            stem = f"Figure_{key}" if prefix == "figures" else f"Supplementary_Figure_{key}"
            for suffix in [".png", ".pdf", ".svg"]:
                path = FILES / prefix / f"{stem}{suffix}"
                check(f"figure:{stem}:{suffix[1:]}", path.is_file() and path.stat().st_size > 0, str(path.relative_to(PACKAGE)))
            image = Image.open(FILES / prefix / f"{stem}.png")
            dpi = image.info.get("dpi", (0, 0))
            check(f"figure:{stem}:dpi", min(dpi) >= 299, f"dpi={dpi}; pixels={image.size}")
            pdf = PdfReader(FILES / prefix / f"{stem}.pdf")
            check(f"figure:{stem}:pdf_pages", len(pdf.pages) == 1, "1 vector-PDF page")


def verify_supplement() -> None:
    path = FILES / "IMIF20_v14_Supplementary_Data.zip"
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        names = archive.namelist()
    check("supplement:zip_integrity", bad is None, "ZIP CRC clean")
    for token in [
        "table_s1_transition_matrices.csv", "table_s2_sensitivity_summary.csv",
        "table_s3_estimator_sensitivity.csv", "table_s4_simulation_cells.csv",
        "table_s5_country_evidence_index.csv", "table_s6_worked_evidence_record.json",
        "evidence_state_records.jsonl", "v14_evidence_state.schema.json",
        "statistical_analysis_protocol.lock.json", "supplementary_package_readme.txt",
    ]:
        check(f"supplement:member:{token}", any(name.endswith(token) for name in names), token)


def verify_portal_metadata() -> None:
    md = (PACKAGE / "IMIF20_v14_Portal_Metadata.md").read_text(encoding="utf-8")
    payload = json.loads((PACKAGE / "IMIF20_v14_Portal_Metadata.json").read_text(encoding="utf-8"))
    check("portal:title", payload["title"] == TITLE and TITLE in md, TITLE)
    check("portal:article_type", payload["article_type"] == "Research Paper", payload["article_type"])
    check("portal:author_order", [a["name"] for a in payload["authors"]] == ["Huifang Zhang", "Mingwu Chen", "Jiahua Pan", "Xuzhong Zhang", "Zhenhan Li", "Haoquan Zho"], "six-author order locked")
    check("portal:corresponding_author", payload["corresponding_author"] == "Zhenhan Li", payload["corresponding_author"])
    check("portal:declarations", payload["funding"] == FUNDING and payload["competing_interests"] == COI and AI_START in payload["ai_declaration"], "confirmed declarations match")
    check(
        "portal:publication_route",
        payload["open_access_choice"] == "STANDARD_NON_OPEN_ACCESS_NO_APC"
        and "STANDARD NON-OPEN-ACCESS PUBLICATION" in md
        and "does not carry an APC" in md,
        payload["open_access_choice"],
    )
    check("portal:reviewers_truthful", "never invented identities" in md, "reviewer identities must be real and conflict-screened")
    check("portal:stop_boundary", payload["stop_boundary"] == "BEFORE_UPLOAD_APPROVAL_AND_FINAL_SUBMIT" and "No upload" in md, payload["stop_boundary"])


def verify_pdfs() -> None:
    expected = {
        "IMIF20_v14_Blinded_Manuscript": 23,
        "IMIF20_v14_Title_Page": 2,
        "IMIF20_v14_Tables": 4,
        "IMIF20_v14_Figure_Legends": 2,
        "IMIF20_v14_Cover_Letter": 1,
    }
    manifest = []
    for stem, expected_pages in expected.items():
        pdf_path = PREFLIGHT / stem / f"{stem}.pdf"
        reader = PdfReader(pdf_path)
        pages = len(reader.pages)
        check(f"pdf:{stem}:pages", pages == expected_pages, f"{pages} pages")
        pngs = sorted((PREFLIGHT / stem).glob("page-*.png"))
        check(f"pdf:{stem}:rendered_pages", len(pngs) == pages, f"{len(pngs)} rendered pages")
        page_text = [normalize(page.extract_text() or "") for page in reader.pages]
        check(f"pdf:{stem}:nonblank", all(len(text) >= 20 for text in page_text), "all pages contain extractable text")
        manifest.append({"file": str(pdf_path.relative_to(PACKAGE)), "pages": pages, "bytes": pdf_path.stat().st_size, "sha256": sha256(pdf_path)})
    (PACKAGE / "pdf_preflight_manifest.json").write_text(json.dumps({"pdfs": manifest}, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    verify_required_files()
    verify_manifest()
    verify_documents()
    verify_a11y()
    verify_figures()
    verify_supplement()
    verify_portal_metadata()
    verify_pdfs()
    passed = sum(record["status"] == "PASS" for record in CHECKS)
    payload = {"status": "PASS" if passed == len(CHECKS) else "FAIL", "passed": passed, "total": len(CHECKS), "checks": CHECKS}
    (PACKAGE / "stage_reviews" / "stage_10_verification.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY | {payload['status']} | {passed}/{len(CHECKS)}")
    if payload["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
