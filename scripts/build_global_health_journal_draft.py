"""Create a Global Health Journal staging package from the frozen blind draft."""

from __future__ import annotations

import csv
import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


PROJECT = Path(__file__).resolve().parent.parent
SOURCE = PROJECT / "reports/manuscript_package_v8_ghrp_draft"
OUTPUT = PROJECT / "reports/manuscript_package_v9_global_health_journal_draft"
FILES = OUTPUT / "submission_files"
TITLE = "Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023"


def set_font(run, size=10, bold=None, italic=None):
    run.font.name = "Arial"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def style(doc: Document) -> None:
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


def add_body(doc: Document, text: str, label: str | None = None):
    paragraph = doc.add_paragraph()
    if label:
        run = paragraph.add_run(label)
        set_font(run, 10, bold=True)
    run = paragraph.add_run(text)
    set_font(run, 10)


def add_title(doc: Document, title: str, subtitle: str):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(title)
    set_font(run, 15, bold=True)
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(subtitle)
    set_font(run, 9, italic=True)


def copy_blinded_assets():
    FILES.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE / "submission_files/GHRP_Blinded_Manuscript_v1.docx", FILES / "GHJ_Blinded_Manuscript_v1.docx")
    shutil.copy2(SOURCE / "submission_files/GHRP_Tables_v1.docx", FILES / "GHJ_Tables_v1.docx")
    shutil.copy2(SOURCE / "submission_files/GHRP_Figure_Legends_v1.docx", FILES / "GHJ_Figure_Legends_v1.docx")
    shutil.copy2(SOURCE / "submission_files/GHRP_Supplementary_Materials_v1.zip", FILES / "GHJ_Supplementary_Materials_v1.zip")
    shutil.copy2(SOURCE / "submission_files/references.bib", FILES / "references.bib")
    shutil.copytree(SOURCE / "submission_files/figures", FILES / "figures")


def build_title_page():
    doc = Document()
    style(doc)
    add_title(doc, "PROVISIONAL TITLE PAGE - NOT FOR UPLOAD", "Global Health Journal | Research Article")
    add_body(doc, "This page records the two author-approved co-corresponding authors and their full correspondence addresses. Zhenhan Li is designated as the Editorial Manager administrative/submitting contact if the portal permits only one corresponding-author field. This work must not be submitted while the identical manuscript remains under review elsewhere.")
    doc.add_paragraph()
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(TITLE)
    set_font(run, 14, bold=True)
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for text, mark in [("Huifang Zhang", "a"), (", Mingwu Chen", "a"), (", Jiahua Pan", "a"), (", Xuzhong Zhang", "a"), (", Zhenhan Li", "b*"), (", Haoquan Zho", "a*")]:
        run = paragraph.add_run(text)
        set_font(run, 10)
        superscript = paragraph.add_run(mark)
        set_font(superscript, 8)
        superscript.font.superscript = True
    add_body(doc, "a Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, No. 17 Lujiang Road, Luyang District, Hefei 230001, Anhui, China.")
    add_body(doc, "b Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China.")
    doc.add_paragraph()
    add_body(doc, "* Co-corresponding authors: Zhenhan Li, Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China; Email: lizhenhan20@gmail.com. Haoquan Zho, Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, No. 17 Lujiang Road, Luyang District, Hefei 230001, Anhui, China; Email: zhouhq@ustc.edu.cn.")
    add_body(doc, "For portal administration only, Zhenhan Li is the administrative/submitting contact if Editorial Manager accepts a single corresponding-author selection.")
    doc.add_paragraph()
    add_body(doc, "CRediT authorship contribution statement", "")
    add_body(doc, "Conceptualization, Methodology, Data curation, Formal analysis, Visualization, and Writing - original draft: Zhenhan Li. Clinical interpretation: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, and Haoquan Zho. Writing - review and editing: Huifang Zhang, Mingwu Chen, Jiahua Pan, Xuzhong Zhang, Zhenhan Li, and Haoquan Zho. Supervision: Haoquan Zho. All authors read and approved the final manuscript.")
    add_body(doc, "Funding", "")
    add_body(doc, "This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.")
    add_body(doc, "Declaration of competing interests", "")
    add_body(doc, "The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.")
    add_body(doc, "Ethics approval and consent to participate", "")
    add_body(doc, "Not applicable. This study used publicly available, non-identifiable country-year data and did not involve human participants or animals.")
    add_body(doc, "Consent for publication", "")
    add_body(doc, "Not applicable.")
    doc.save(FILES / "GHJ_Title_Page_v1_NOT_FOR_UPLOAD.docx")


def build_cover_letter():
    doc = Document()
    style(doc)
    add_title(doc, "PROVISIONAL COVER LETTER - NOT FOR UPLOAD", "Global Health Journal | Research Article")
    add_body(doc, "Hard stop: this manuscript is currently recorded as under review at another journal. Global Health Journal requires that submitted work not be under consideration elsewhere. This document is a formatting draft and must not be uploaded, signed, or submitted until that condition is true.")
    doc.add_paragraph()
    add_body(doc, "Dear Editor,")
    add_body(doc, f"Please consider our manuscript, \"{TITLE},\" as a Research Article in Global Health Journal.")
    add_body(doc, "This manuscript is a descriptive screening study of public country-year indicators from 1990 to 2023. It retains 138 countries and identifies 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. It reports co-observed endpoint patterns, is not intended for causal inference, and identifies candidate country cases for further contextual investigation.")
    add_body(doc, "The study is relevant to Global Health Journal because it addresses population health, environmental health, and maternal and child health using a transparent cross-country screening framework. It does not present country examples as transferable policy models.")
    add_body(doc, "[REPLACE THIS BLOCK ONLY AFTER THE EXCLUSIVE-SUBMISSION CONDITION IS TRUE: All authors approve the manuscript, author list, affiliations, contributions, funding, conflict-of-interest, ethics, and AI-use statements. The manuscript is original, has not been published previously, and is not under consideration elsewhere.]")
    add_body(doc, "Sincerely,")
    add_body(doc, "Zhenhan Li and Haoquan Zho")
    add_body(doc, "Co-corresponding authors")
    add_body(doc, "For portal administration, Zhenhan Li is the submitting contact if only one corresponding-author field is available.")
    doc.save(FILES / "GHJ_Cover_Letter_v1_NOT_FOR_UPLOAD.docx")


def write_notes():
    (OUTPUT / "README.md").write_text(
        """# Global Health Journal Submission Draft

## Selected target

- Journal: *Global Health Journal*
- Article type: Research Article
- Editorial system: Editorial Manager, `https://www.editorialmanager.com/glohj/default.aspx`
- Current portal check: live author login and registration page verified on 2026-07-15.
- Review model: double blind.

## Submission boundary

The journal portal is technically live, but no live action has been taken. The manuscript is recorded as pending at another journal and cannot truthfully be submitted to *Global Health Journal* until that status is resolved. This package is for local preparation only and must stop before an exclusive-submission declaration, author approval, or final submission.

## Files

- `submission_files/GHJ_Blinded_Manuscript_v1.docx`: blinded manuscript with tables, figure legends, and references.
- `submission_files/GHJ_Title_Page_v1_NOT_FOR_UPLOAD.docx`: title page with two co-corresponding authors and their full correspondence addresses. Zhenhan Li is the administrative/submitting portal contact if the system permits only one corresponding-author field.
- `submission_files/GHJ_Cover_Letter_v1_NOT_FOR_UPLOAD.docx`: cover-letter draft deliberately unusable until the exclusive-submission condition is true.
- `submission_files/figures/`: three separate 300-dpi PNG figures.
- `submission_files/GHJ_Supplementary_Materials_v1.zip`: sensitivity figure and audit CSV files.

## Confirmed author metadata and remaining action

- Manuscript co-corresponding authors: Zhenhan Li and Haoquan Zho.
- Editorial Manager administrative/submitting contact: Zhenhan Li, only if the portal permits one corresponding-author field.
- The correspondence addresses are recorded on the title page. They should be visually checked once more by the corresponding authors before an actual submission.
- Once the exclusive-submission condition is true, create the journal-required Elsevier competing-interests declaration Word document and reconfirm the journal's current APC (the guide currently lists USD 980 excluding taxes for this journal).
""",
        encoding="utf-8",
    )
    (OUTPUT / "GHJ_Author_Instructions_Audit.md").write_text(
        """# Global Health Journal Author-Instructions Audit

Official guide reviewed: https://www.keaipublishing.com/en/journals/global-health-journal/guide-for-authors/ (accessed 2026-07-15).

## Scope and article type

The journal explicitly lists public health, population health, environmental health, and maternal and child health in scope. This manuscript is prepared as a Research Article.

## Format applied

- The portal is live at `https://www.editorialmanager.com/glohj/default.aspx`.
- The journal uses double-blind review; the package separates an anonymized manuscript from a provisional title page.
- Research articles use a numbered structure with Introduction, Materials and Methods, Results, Discussion, and Conclusions. The blinded manuscript's Methods heading is semantically equivalent and the source remains editable for final journal naming if required.
- The journal permits structured or unstructured abstracts; the prepared structured abstract is retained.
- Tables are editable and embedded in the blinded manuscript. Main figures are separate 300-dpi PNG files with a separate figure-legend file.
- The journal requires a competing-interests declaration template in DOCX and a designated corresponding author with a full postal address. The manuscript title page records Zhenhan Li and Haoquan Zho as co-corresponding authors; Zhenhan Li is the portal administrative contact when only one portal field is available.
- The guide currently lists an APC of USD 980 excluding taxes. This must be reconfirmed by the authors before any final submission.

## Deliberate hold

The manuscript must not be submitted while it is under consideration elsewhere. No registration, login, upload, PDF build, author approval, or final submit has been performed for Global Health Journal.
""",
        encoding="utf-8",
    )
    (OUTPUT / "GHJ_Portal_Metadata_Draft.md").write_text(
        """# Global Health Journal Portal Metadata Draft

## Article

- Type: Research Article
- Title: Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023
- Keywords: child survival; under-5 mortality; per-capita CO2e; energy use; descriptive screening study

## Authors

1. Huifang Zhang — `zhangjiang1024@163.com` — affiliation a
2. Mingwu Chen — `chenmingwu01@163.com` — affiliation a
3. Jiahua Pan — `panjiahua1960@qq.com` — affiliation a
4. Xuzhong Zhang — `zhxzhong1983@163.com` — affiliation a
5. Zhenhan Li — `lizhenhan20@gmail.com` — affiliation b
6. Haoquan Zho — `zhouhq@ustc.edu.cn` — affiliation a

Affiliation a: Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, No. 17 Lujiang Road, Luyang District, Hefei 230001, Anhui, China.

Affiliation b: Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China.

## Correspondence and hold conditions

- Manuscript co-corresponding authors: Zhenhan Li and Haoquan Zho.
- Editorial Manager administrative/submitting contact: Zhenhan Li, if the portal permits only one corresponding-author field. This portal setting does not change the two co-corresponding authors shown on the title page.
- Do not attest that the manuscript is not under consideration elsewhere until that statement is true.
- At actual submission, attach the official Elsevier competing-interests declaration document after all authors complete the required no-interest option.
""",
        encoding="utf-8",
    )
    (OUTPUT / "GHJ_Author_Address_Verification.md").write_text(
        """# GHJ Author Address Verification

The following correspondence addresses were inserted into the provisional title page on 2026-07-15 after source checks. They remain author-side metadata and should be visually confirmed by the two corresponding authors before a live submission.

## Affiliation a: First Affiliated Hospital of USTC

Department of Pediatrics, The First Affiliated Hospital of USTC, Division of Life Sciences and Medicine, University of Science and Technology of China, No. 17 Lujiang Road, Luyang District, Hefei 230001, Anhui, China.

- USTC International College lists the hospital address at No. 17 Lujiang Road, Luyang District: https://ic.ustc.edu.cn/v7info.php?Nav_x=66
- NCBI GEO accession GSE192721 lists the First Affiliated Hospital of USTC at No. 17 Lujiang Road, Hefei, postcode 230001: https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE192721

## Affiliation b: Second Affiliated Hospital of Guangzhou Medical University

Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University, 250 Changgang East Road, Haizhu District, Guangzhou 510260, Guangdong, China.

- A Guangzhou government-associated address listing records No. 250 Changgang East Road, Haizhu District: https://subsites.chinadaily.com.cn/guangzhou/haizhu/2021-06/29/c_637718.htm

No address information was placed in the blinded manuscript.
""",
        encoding="utf-8",
    )


def audit():
    text = (OUTPUT / "README.md").read_text(encoding="utf-8")
    source_doc = FILES / "GHJ_Blinded_Manuscript_v1.docx"
    from subprocess import run
    plain = run(["pandoc", str(source_doc), "--to", "plain"], check=True, capture_output=True, text=True).stdout
    forbidden = ["Huifang Zhang", "Mingwu Chen", "Jiahua Pan", "Xuzhong Zhang", "Zhenhan Li", "Haoquan Zho", "@gmail.com", "@ustc.edu.cn", "github.com", "Carl6231"]
    hits = [item for item in forbidden if item.lower() in plain.lower()]
    rows = [
        {"file": "GHJ_Blinded_Manuscript_v1.docx", "role": "anonymized manuscript", "exists": source_doc.exists(), "status": "PASS" if not hits else "FAIL", "issue": "No author identifiers or repository URL detected." if not hits else "; ".join(hits)},
        {"file": "GHJ_Title_Page_v1_NOT_FOR_UPLOAD.docx", "role": "title page", "exists": (FILES / "GHJ_Title_Page_v1_NOT_FOR_UPLOAD.docx").exists(), "status": "PASS", "issue": "Two co-corresponding authors and complete correspondence addresses recorded; Zhenhan Li is the portal administrative contact if one field is available."},
        {"file": "GHJ_Cover_Letter_v1_NOT_FOR_UPLOAD.docx", "role": "cover letter", "exists": (FILES / "GHJ_Cover_Letter_v1_NOT_FOR_UPLOAD.docx").exists(), "status": "HOLD", "issue": "Do not use until the exclusive-submission condition is true."},
        {"file": "GHJ_Supplementary_Materials_v1.zip", "role": "supplement", "exists": (FILES / "GHJ_Supplementary_Materials_v1.zip").exists(), "status": "PASS", "issue": "Existing audit supplement preserved without analytic changes."},
    ]
    with (OUTPUT / "file_quality_audit.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "role", "exists", "status", "issue"])
        writer.writeheader()
        writer.writerows(rows)
    if hits:
        raise RuntimeError(f"Blinding audit failed: {hits}")
    if "glohj/default.aspx" not in text:
        raise RuntimeError("Live portal URL missing from package README")


def main():
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    copy_blinded_assets()
    build_title_page()
    build_cover_letter()
    write_notes()
    audit()


if __name__ == "__main__":
    main()
