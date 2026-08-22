"""Reproducible literature retrieval and metadata verification for the DHS study."""

from __future__ import annotations

import csv
import json
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


PUBMED_ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
CROSSREF_WORK = "https://api.crossref.org/works/{doi}"
OPENALEX_WORK = "https://api.openalex.org/works"
SEMANTIC_SCHOLAR_WORK = (
    "https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}"
)


def normalize_doi(value: str | None) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", value)
    return value.rstrip(" .,;)")


def normalize_title(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def title_similarity(left: str, right: str) -> float:
    return SequenceMatcher(None, normalize_title(left), normalize_title(right)).ratio()


def _node_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    return re.sub(r"\s+", " ", "".join(node.itertext())).strip()


def _publication_year(article: ET.Element) -> int | None:
    candidates = [
        article.findtext("./MedlineCitation/Article/ArticleDate/Year"),
        article.findtext("./MedlineCitation/Article/Journal/JournalIssue/PubDate/Year"),
        article.findtext("./MedlineCitation/DateCompleted/Year"),
    ]
    medline_date = article.findtext(
        "./MedlineCitation/Article/Journal/JournalIssue/PubDate/MedlineDate"
    )
    if medline_date:
        match = re.search(r"\b(19|20)\d{2}\b", medline_date)
        candidates.append(match.group(0) if match else None)
    for candidate in candidates:
        if candidate and str(candidate).isdigit():
            return int(candidate)
    return None


@dataclass(frozen=True)
class PubMedRecord:
    pmid: str
    pmcid: str
    doi: str
    title: str
    abstract: str
    year: int | None
    journal: str
    authors: str
    publication_types: str
    coi_statement: str
    pubmed_url: str


def parse_pubmed_xml(xml_text: str) -> list[PubMedRecord]:
    """Parse article-level PubMed metadata without leaking reference-list DOIs."""

    root = ET.fromstring(xml_text)
    records: list[PubMedRecord] = []
    for article in root.findall("./PubmedArticle"):
        pmid = article.findtext("./MedlineCitation/PMID") or ""
        article_ids = article.findall("./PubmedData/ArticleIdList/ArticleId")
        doi = ""
        pmcid = ""
        for article_id in article_ids:
            if article_id.attrib.get("IdType") == "doi":
                doi = normalize_doi(article_id.text)
            elif article_id.attrib.get("IdType") == "pmc":
                pmcid = (article_id.text or "").strip()

        article_node = article.find("./MedlineCitation/Article")
        title = _node_text(
            article_node.find("./ArticleTitle") if article_node is not None else None
        )
        abstract_parts = []
        if article_node is not None:
            for item in article_node.findall("./Abstract/AbstractText"):
                label = item.attrib.get("Label", "").strip()
                text = _node_text(item)
                abstract_parts.append(f"{label}: {text}" if label else text)
        journal = (
            article.findtext("./MedlineCitation/Article/Journal/Title")
            or article.findtext("./MedlineCitation/MedlineJournalInfo/MedlineTA")
            or ""
        )
        authors = []
        for author in article.findall("./MedlineCitation/Article/AuthorList/Author"):
            collective = author.findtext("./CollectiveName")
            if collective:
                authors.append(collective)
                continue
            family = author.findtext("./LastName") or ""
            initials = author.findtext("./Initials") or ""
            rendered = " ".join(part for part in [family, initials] if part)
            if rendered:
                authors.append(rendered)
        publication_types = [
            _node_text(node)
            for node in article.findall(
                "./MedlineCitation/Article/PublicationTypeList/PublicationType"
            )
        ]
        records.append(
            PubMedRecord(
                pmid=pmid,
                pmcid=pmcid,
                doi=doi,
                title=title,
                abstract=" ".join(abstract_parts),
                year=_publication_year(article),
                journal=journal,
                authors="; ".join(authors),
                publication_types="; ".join(publication_types),
                coi_statement=article.findtext(
                    "./MedlineCitation/CoiStatement", default=""
                ),
                pubmed_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            )
        )
    for book_article in root.findall("./PubmedBookArticle"):
        document = book_article.find("./BookDocument")
        if document is None:
            continue
        pmid = document.findtext("./PMID") or ""
        doi = ""
        for article_id in document.findall("./ArticleIdList/ArticleId"):
            if article_id.attrib.get("IdType") == "doi":
                doi = normalize_doi(article_id.text)
        authors = []
        for author in document.findall("./AuthorList[@Type='authors']/Author"):
            family = author.findtext("./LastName") or ""
            initials = author.findtext("./Initials") or ""
            rendered = " ".join(part for part in [family, initials] if part)
            if rendered:
                authors.append(rendered)
        abstract_parts = [
            _node_text(item) for item in document.findall("./Abstract/AbstractText")
        ]
        publication_types = [
            _node_text(node) for node in document.findall("./PublicationType")
        ]
        year_text = document.findtext("./Book/PubDate/Year")
        records.append(
            PubMedRecord(
                pmid=pmid,
                pmcid="",
                doi=doi,
                title=_node_text(document.find("./ArticleTitle")),
                abstract=" ".join(abstract_parts),
                year=int(year_text) if year_text and year_text.isdigit() else None,
                journal=_node_text(document.find("./Book/BookTitle")),
                authors="; ".join(authors),
                publication_types="; ".join(publication_types),
                coi_statement="",
                pubmed_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            )
        )
    return records


class LiteratureClient:
    def __init__(self, user_agent: str, timeout: int = 60) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        retry = Retry(
            total=4,
            connect=4,
            read=4,
            status=4,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET"}),
            raise_on_status=False,
        )
        self.session.mount("https://", HTTPAdapter(max_retries=retry))
        self.timeout = timeout

    def search_pubmed(
        self, query_id: str, query: str, retmax: int = 500
    ) -> tuple[dict[str, Any], list[PubMedRecord]]:
        response = self.session.get(
            PUBMED_ESEARCH,
            params={
                "db": "pubmed",
                "term": query,
                "retmode": "json",
                "retmax": retmax,
                "sort": "relevance",
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        result = response.json()["esearchresult"]
        ids = result.get("idlist", [])
        records = self.fetch_pubmed(ids) if ids else []
        reported_total = int(result.get("count", 0))
        expected_retrieval = min(reported_total, retmax)
        run = {
            "database": "PubMed",
            "query_id": query_id,
            "query": query,
            "reported_total": reported_total,
            "retrieved": len(records),
            "retmax": retmax,
            "status": (
                "PASS"
                if len(records) == expected_retrieval
                else "RETRIEVAL_INCOMPLETE"
            ),
        }
        return run, records

    def fetch_pubmed(self, pmids: list[str]) -> list[PubMedRecord]:
        response = self.session.get(
            PUBMED_EFETCH,
            params={
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "xml",
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        return parse_pubmed_xml(response.text)

    def verify_indexes(self, record: PubMedRecord) -> dict[str, Any]:
        verification: dict[str, Any] = {
            "pmid": record.pmid,
            "doi": record.doi,
            "pubmed_title": record.title,
            "pubmed_year": record.year,
            "crossref": {"status": "NOT_RUN"},
            "openalex": {"status": "NOT_RUN"},
            "semantic_scholar": {"status": "NOT_RUN"},
        }
        if not record.doi:
            verification["overall_status"] = "PUBMED_ONLY_NO_DOI"
            return verification

        encoded = quote(record.doi, safe="")
        try:
            response = self.session.get(
                CROSSREF_WORK.format(doi=encoded), timeout=self.timeout
            )
            response.raise_for_status()
            item = response.json()["message"]
            title = (item.get("title") or [""])[0]
            year_parts = (
                item.get("published-print")
                or item.get("published-online")
                or item.get("published")
                or {}
            ).get("date-parts", [[None]])
            year = year_parts[0][0] if year_parts and year_parts[0] else None
            similarity = title_similarity(record.title, title)
            matched = similarity >= 0.70 and (
                record.year is None or year is None or abs(record.year - int(year)) <= 1
            )
            verification["crossref"] = {
                "status": "MATCHED" if matched else "MISMATCH",
                "title": title,
                "year": year,
                "title_similarity": round(similarity, 4),
                "url": item.get("URL", ""),
            }
        except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
            verification["crossref"] = {
                "status": "DEGRADED",
                "error": f"{type(exc).__name__}: {exc}",
            }

        try:
            response = self.session.get(
                OPENALEX_WORK,
                params={"filter": f"doi:https://doi.org/{record.doi}"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            results = response.json().get("results", [])
            if not results:
                raise ValueError("OpenAlex returned no work for DOI")
            item = results[0]
            title = item.get("title", "")
            year = item.get("publication_year")
            similarity = title_similarity(record.title, title)
            matched = similarity >= 0.70 and (
                record.year is None or year is None or abs(record.year - int(year)) <= 1
            )
            verification["openalex"] = {
                "status": "MATCHED" if matched else "MISMATCH",
                "title": title,
                "year": year,
                "title_similarity": round(similarity, 4),
                "id": item.get("id", ""),
            }
        except (requests.RequestException, TypeError, ValueError) as exc:
            verification["openalex"] = {
                "status": "DEGRADED",
                "error": f"{type(exc).__name__}: {exc}",
            }

        try:
            response = self.session.get(
                SEMANTIC_SCHOLAR_WORK.format(doi=encoded),
                params={"fields": "title,year,externalIds,url"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            item = response.json()
            title = item.get("title", "")
            year = item.get("year")
            similarity = title_similarity(record.title, title)
            matched = similarity >= 0.70 and (
                record.year is None or year is None or abs(record.year - int(year)) <= 1
            )
            verification["semantic_scholar"] = {
                "status": "MATCHED" if matched else "MISMATCH",
                "title": title,
                "year": year,
                "title_similarity": round(similarity, 4),
                "id": item.get("paperId", ""),
            }
        except (requests.RequestException, TypeError, ValueError) as exc:
            verification["semantic_scholar"] = {
                "status": "DEGRADED",
                "error": f"{type(exc).__name__}: {exc}",
            }

        statuses = [
            verification[index]["status"]
            for index in ("crossref", "openalex", "semantic_scholar")
        ]
        if "MISMATCH" in statuses:
            verification["overall_status"] = "FAIL_METADATA_MISMATCH"
        elif statuses.count("MATCHED") >= 2:
            verification["overall_status"] = "VERIFIED_MULTI_INDEX"
        elif "MATCHED" in statuses:
            verification["overall_status"] = "VERIFIED_ONE_INDEX_WITH_DEGRADATION"
        else:
            verification["overall_status"] = "UNVERIFIED_INDEX_DEGRADATION"
        return verification


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run_phase2_search(
    *,
    output_dir: Path,
    search_date: str,
    queries: dict[str, str],
    selected_pmids: list[str],
    user_agent: str,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    client = LiteratureClient(user_agent=user_agent)
    runs = []
    retrieved: dict[str, dict[str, Any]] = {}
    for query_id, query in queries.items():
        try:
            run, records = client.search_pubmed(query_id, query)
        except (requests.RequestException, KeyError, ValueError) as exc:
            run = {
                "database": "PubMed",
                "query_id": query_id,
                "query": query,
                "reported_total": None,
                "retrieved": 0,
                "retmax": 500,
                "status": "ERROR",
                "error": f"{type(exc).__name__}: {exc}",
            }
            records = []
        run["search_date"] = search_date
        runs.append(run)
        for record in records:
            row = asdict(record)
            row.setdefault("query_ids", [])
            row["query_ids"].append(query_id)
            if record.pmid in retrieved:
                retrieved[record.pmid]["query_ids"].append(query_id)
            else:
                retrieved[record.pmid] = row
        time.sleep(0.34)

    if any(run["status"] != "PASS" for run in runs):
        attempt = {
            "schema_version": "dhs-phase2-search-attempt-v1",
            "search_date": search_date,
            "query_families": queries,
            "runs": runs,
            "status": "REVIEW_REQUIRED_PHASE2_METADATA_SEARCH",
            "canonical_outputs_preserved": True,
        }
        (output_dir / "search_attempt_failed.json").write_text(
            json.dumps(attempt, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return {
            "status": "REVIEW_REQUIRED_PHASE2_METADATA_SEARCH",
            "search_runs": len(runs),
            "successful_search_runs": sum(
                run["status"] == "PASS" for run in runs
            ),
            "retrieval_instances": sum(run["retrieved"] for run in runs),
            "deduplicated_candidates": len(retrieved),
            "selected_sources": 0,
            "missing_selected_pmids": selected_pmids,
            "verification_status_counts": {},
            "canonical_outputs_preserved": True,
        }

    selected_records = {
        record.pmid: record for record in client.fetch_pubmed(selected_pmids)
    }
    missing_selected = sorted(set(selected_pmids) - set(selected_records))
    verifications = []
    for pmid in selected_pmids:
        record = selected_records.get(pmid)
        if record is None:
            continue
        verifications.append(client.verify_indexes(record))
        time.sleep(0.25)

    candidate_rows = []
    for row in retrieved.values():
        row = dict(row)
        row["citation_key"] = f"pmid{row['pmid']}"
        row["query_ids"] = "; ".join(sorted(set(row["query_ids"])))
        candidate_rows.append(row)
    candidate_rows.sort(
        key=lambda row: (
            -(row["year"] or 0),
            normalize_title(row["title"]),
        )
    )
    selected_rows = []
    for pmid in selected_pmids:
        if pmid not in selected_records:
            continue
        row = asdict(selected_records[pmid])
        row["citation_key"] = f"pmid{pmid}"
        selected_rows.append(row)

    write_csv(output_dir / "pubmed_candidates.csv", candidate_rows)
    write_csv(output_dir / "selected_source_metadata.csv", selected_rows)
    (output_dir / "search_runs.json").write_text(
        json.dumps(
            {
                "schema_version": "dhs-phase2-search-v1",
                "search_date": search_date,
                "query_families": queries,
                "runs": runs,
                "retrieval_instances": sum(run["retrieved"] for run in runs),
                "deduplicated_candidates": len(candidate_rows),
                "selected_peer_reviewed_sources": len(selected_rows),
                "missing_selected_pmids": missing_selected,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    (output_dir / "source_verification.json").write_text(
        json.dumps(
            {
                "schema_version": "dhs-phase2-source-verification-v1",
                "verification_date": search_date,
                "selected_sources": len(selected_rows),
                "verification_services": [
                    "PubMed E-utilities",
                    "Crossref REST API",
                    "OpenAlex Works API",
                    "Semantic Scholar Graph API",
                ],
                "checks": verifications,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "status": (
            "PASS_PHASE2_METADATA_SEARCH"
            if not missing_selected
            and all(run["status"] == "PASS" for run in runs)
            and all(
                item["overall_status"]
                in {
                    "VERIFIED_MULTI_INDEX",
                    "VERIFIED_ONE_INDEX_WITH_DEGRADATION",
                }
                for item in verifications
            )
            else "REVIEW_REQUIRED_PHASE2_METADATA_SEARCH"
        ),
        "search_runs": len(runs),
        "successful_search_runs": sum(run["status"] == "PASS" for run in runs),
        "retrieval_instances": sum(run["retrieved"] for run in runs),
        "deduplicated_candidates": len(candidate_rows),
        "selected_sources": len(selected_rows),
        "missing_selected_pmids": missing_selected,
        "verification_status_counts": {
            status: sum(item["overall_status"] == status for item in verifications)
            for status in sorted({item["overall_status"] for item in verifications})
        },
    }
