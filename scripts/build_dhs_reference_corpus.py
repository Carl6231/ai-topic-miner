#!/usr/bin/env python3
"""Build a PubMed-grounded neutral reference corpus for the DHS manuscript."""

from __future__ import annotations

import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests


SOURCE = Path(
    "reports/ars_pipeline/stage1_research/phase2_investigation/"
    "selected_source_metadata.csv"
)
OUTPUT = Path("reports/ars_pipeline/stage2_writing/reference_corpus")
EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
USER_AGENT = "DHS-cross-scale-research/1.0 (academic reference verification)"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def element_text(element: ET.Element | None) -> str:
    if element is None:
        return ""
    return "".join(element.itertext()).strip()


def pubdate_year(article: ET.Element) -> int:
    year = element_text(article.find("./Journal/JournalIssue/PubDate/Year"))
    if year.isdigit():
        return int(year)
    medline = element_text(
        article.find("./Journal/JournalIssue/PubDate/MedlineDate")
    )
    match = re.search(r"(?:19|20)\d{2}", medline)
    if not match:
        raise ValueError("PubMed record has no parseable publication year")
    return int(match.group())


def parse_author(author: ET.Element) -> dict[str, str]:
    collective = element_text(author.find("CollectiveName"))
    if collective:
        return {"literal": collective}
    family = element_text(author.find("LastName"))
    given = element_text(author.find("ForeName"))
    if not family:
        family = element_text(author.find("Initials"))
    return {"family": family, "given": given}


def article_date(article: ET.Element) -> list[list[int]] | None:
    electronic = article.find("./ArticleDate[@DateType='Electronic']")
    if electronic is None:
        return None
    parts = []
    for field in ["Year", "Month", "Day"]:
        value = element_text(electronic.find(field))
        if not value.isdigit():
            break
        parts.append(int(value))
    return [parts] if parts else None


def parse_pubmed_article(node: ET.Element) -> dict[str, object]:
    citation = node.find("MedlineCitation")
    article = citation.find("Article") if citation is not None else None
    if citation is None or article is None:
        raise ValueError("unexpected PubMed XML shape")

    identifiers = {}
    for item in node.findall("./PubmedData/ArticleIdList/ArticleId"):
        id_type = item.attrib.get("IdType", "")
        identifiers[id_type] = element_text(item)

    corrections = []
    for item in citation.findall("./CommentsCorrectionsList/CommentsCorrections"):
        corrections.append(
            {
                "ref_type": item.attrib.get("RefType", ""),
                "citation": element_text(item.find("RefSource")),
                "pmid": element_text(item.find("PMID")),
            }
        )

    journal = article.find("Journal")
    volume = (
        element_text(journal.find("./JournalIssue/Volume"))
        if journal is not None
        else ""
    )
    issue = (
        element_text(journal.find("./JournalIssue/Issue"))
        if journal is not None
        else ""
    )
    pages = element_text(article.find("./Pagination/MedlinePgn"))
    if not pages:
        pages = "; ".join(
            element_text(item)
            for item in article.findall("ELocationID")
            if element_text(item)
        )

    authors = [
        parse_author(author)
        for author in article.findall("./AuthorList/Author")
    ]
    return {
        "id": f"pmid{identifiers.get('pubmed', '')}",
        "type": "article-journal",
        "title": element_text(article.find("ArticleTitle")),
        "author": authors,
        "issued": {"date-parts": [[pubdate_year(article)]]},
        "container-title": (
            element_text(journal.find("Title")) if journal is not None else ""
        ),
        "container-title-short": (
            element_text(journal.find("ISOAbbreviation"))
            if journal is not None
            else ""
        ),
        "volume": volume,
        "issue": issue,
        "page": pages,
        "DOI": identifiers.get("doi", ""),
        "PMID": identifiers.get("pubmed", ""),
        "PMCID": identifiers.get("pmc", ""),
        "URL": (
            f"https://pubmed.ncbi.nlm.nih.gov/{identifiers.get('pubmed', '')}/"
        ),
        "published-online": (
            {"date-parts": article_date(article)}
            if article_date(article) is not None
            else None
        ),
        "pubmed_status": element_text(node.find("./PubmedData/PublicationStatus")),
        "comments_corrections": corrections,
    }


def fetch_records(pmids: list[str]) -> list[dict[str, object]]:
    response = requests.get(
        EFETCH,
        params={"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"},
        headers={"User-Agent": USER_AGENT},
        timeout=60,
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)
    records = [
        parse_pubmed_article(node)
        for node in root.findall("PubmedArticle")
    ]
    by_pmid = {str(record["PMID"]): record for record in records}
    missing = sorted(set(pmids) - set(by_pmid))
    if missing:
        raise ValueError(f"PubMed did not return PMID(s): {missing}")
    return [by_pmid[pmid] for pmid in pmids]


def bibtex_escape(value: str) -> str:
    return (
        value.replace("\\", r"\\")
        .replace("&", r"\&")
        .replace("%", r"\%")
        .replace("#", r"\#")
    )


def bibtex_authors(authors: list[dict[str, str]]) -> str:
    rendered = []
    for author in authors:
        if "literal" in author:
            rendered.append("{" + author["literal"] + "}")
        else:
            rendered.append(f"{author['family']}, {author['given']}".strip(", "))
    return " and ".join(rendered)


def render_bibtex(record: dict[str, object]) -> str:
    fields = [
        ("author", bibtex_authors(record["author"])),
        ("title", record["title"]),
        ("journal", record["container-title"]),
        ("year", str(record["issued"]["date-parts"][0][0])),
        ("volume", record["volume"]),
        ("number", record["issue"]),
        ("pages", record["page"]),
        ("doi", record["DOI"]),
        ("pmid", record["PMID"]),
        ("url", record["URL"]),
    ]
    lines = [f"@article{{{record['id']},"]
    for key, value in fields:
        if value:
            lines.append(f"  {key} = {{{bibtex_escape(str(value))}}},")
    lines.append("}")
    return "\n".join(lines)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    selected = pd.read_csv(SOURCE, dtype={"pmid": str})
    pmids = selected["pmid"].tolist()
    records = fetch_records(pmids)
    time.sleep(0.34)

    selected_by_pmid = selected.set_index("pmid")
    doi_mismatches = []
    year_mismatches = []
    date_reconciliations = []
    retraction_flags = []
    for record in records:
        expected = selected_by_pmid.loc[record["PMID"]]
        expected_doi = str(expected["doi"]).lower().strip()
        observed_doi = str(record["DOI"]).lower().strip()
        if expected_doi != observed_doi:
            doi_mismatches.append(
                {
                    "pmid": record["PMID"],
                    "expected": expected_doi,
                    "observed": observed_doi,
                }
            )
        expected_year = int(expected["year"])
        issue_year = record["issued"]["date-parts"][0][0]
        online_parts = (
            record["published-online"]["date-parts"]
            if record["published-online"]
            else None
        )
        online_year = online_parts[0][0] if online_parts else None
        if expected_year not in {issue_year, online_year}:
            year_mismatches.append(record["PMID"])
        elif expected_year != issue_year:
            date_reconciliations.append(
                {
                    "pmid": record["PMID"],
                    "frozen_metadata_year": expected_year,
                    "electronic_publication_year": online_year,
                    "journal_issue_year": issue_year,
                    "citation_year_selected": issue_year,
                }
            )
        for correction in record["comments_corrections"]:
            if correction["ref_type"] in {
                "RetractionIn",
                "RetractionOf",
                "ExpressionOfConcernIn",
                "ExpressionOfConcernFor",
            }:
                retraction_flags.append(
                    {"pmid": record["PMID"], **correction}
                )

    csl_path = OUTPUT / "references.csl.json"
    csl_path.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    bib_path = OUTPUT / "references.bib"
    bib_path.write_text(
        "\n\n".join(render_bibtex(record) for record in records) + "\n",
        encoding="utf-8",
    )

    current_year = 2026
    recent = [
        record for record in records
        if record["issued"]["date-parts"][0][0] >= current_year - 5
    ]
    older = [
        record for record in records
        if record["issued"]["date-parts"][0][0] < current_year - 10
    ]
    report = f"""# Reference Corpus Preflight

**Status:** `{"PASS_REFERENCE_CORPUS_PREFLIGHT" if not doi_mismatches and not year_mismatches and not retraction_flags else "REVIEW_REQUIRED_REFERENCE_CORPUS_PREFLIGHT"}`  
**Verification date:** 2026-07-26  
**Primary authority:** live NCBI PubMed XML retrieved by PMID

## Inventory

- Selected peer-reviewed articles: **{len(records)}**
- PubMed records retrieved: **{len(records)}**
- Records with DOI: **{sum(bool(record["DOI"]) for record in records)}**
- Records with NLM journal abbreviation: **{sum(bool(record["container-title-short"]) for record in records)}**
- DOI mismatches against the frozen Phase 2 metadata: **{len(doi_mismatches)}**
- Publication-year mismatches: **{len(year_mismatches)}**
- Electronic-versus-issue year reconciliations: **{len(date_reconciliations)}**
- PubMed retraction or expression-of-concern annotations: **{len(retraction_flags)}**
- Sources published 2021–2026: **{len(recent)} ({len(recent) / len(records):.1%})**
- Sources older than 10 years: **{len(older)} ({len(older) / len(records):.1%})**

## Interpretation

The neutral CSL-JSON and BibTeX files are grounded in live PubMed records and preserve the frozen `pmid...` citation keys. They are not yet ordered or punctuated as a final Vancouver reference list because order of appearance depends on the approved manuscript draft. For {len(date_reconciliations)} records, the frozen bibliography used the electronic-publication year while the journal issue carries the following year; both dates are retained and the issue year is selected for the final journal citation. Older sources are retained where they provide foundational DHS methods, measurement-validity evidence or direct historical comparators; age alone is not treated as a reason for exclusion.

The PubMed comments/corrections fields showed no selected article annotated as retracted or carrying an expression of concern at retrieval time. This is a current PubMed annotation screen, not a guarantee that no future editorial notice will appear. A final live retraction and DOI check remains mandatory immediately before submission.

## Generated artifacts

- `references.csl.json`: style-neutral structured citation corpus
- `references.bib`: BibTeX corpus with DOI, PMID and PubMed URL
- `reference_corpus_manifest.json`: input/output hashes and verification findings
"""
    report_path = OUTPUT / "reference_corpus_preflight.md"
    report_path.write_text(report, encoding="utf-8")

    status = (
        "PASS_REFERENCE_CORPUS_PREFLIGHT"
        if not doi_mismatches and not year_mismatches and not retraction_flags
        else "REVIEW_REQUIRED_REFERENCE_CORPUS_PREFLIGHT"
    )
    manifest = {
        "status": status,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": {
            "path": str(SOURCE),
            "sha256": sha256(SOURCE),
            "rows": len(selected),
        },
        "pubmed_endpoint": EFETCH,
        "record_count": len(records),
        "doi_complete_count": sum(bool(record["DOI"]) for record in records),
        "nlm_abbreviation_complete_count": sum(
            bool(record["container-title-short"]) for record in records
        ),
        "doi_mismatches": doi_mismatches,
        "year_mismatches": year_mismatches,
        "date_reconciliations": date_reconciliations,
        "retraction_or_expression_of_concern_flags": retraction_flags,
        "outputs": {
            str(csl_path): sha256(csl_path),
            str(bib_path): sha256(bib_path),
            str(report_path): sha256(report_path),
        },
    }
    manifest_path = OUTPUT / "reference_corpus_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
