"""Run the reproducible v14 novelty search across public scholarly APIs."""

from __future__ import annotations

import csv
import html
import json
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any


PROJECT = Path(__file__).resolve().parents[1]
OUTPUT = (
    PROJECT
    / "reports/manuscript_package_v14_certainty_stability_reconstruction/literature"
)
USER_AGENT = "ai-topic-miner-novelty-search/1.0 (mailto:lizhenhan20@gmail.com)"
SEARCH_DATE = "2026-07-18"
QUERIES = {
    "Q1_DIRECT_TOPIC": (
        '("under-five mortality" OR "child mortality" OR "child survival" OR '
        '"child flourishing") AND ("carbon emissions" OR "greenhouse gas emissions" '
        'OR "energy use" OR "energy consumption") AND '
        '(country OR countries OR global OR panel)'
    ),
    "Q2_TEMPORAL_TOPIC": (
        '("under-five mortality" OR "child survival") AND '
        '(carbon OR emissions OR energy) AND '
        '(trajectory OR breakpoint OR "change point" OR "state transition" OR '
        '"time window" OR "temporal stability" OR "classification uncertainty")'
    ),
    "Q3_SUSTAINABILITY_METHOD": (
        '(carbon OR emissions OR energy OR decoupling) AND '
        '(country OR countries) AND '
        '("temporal stability" OR consistency OR persistence OR '
        '"classification uncertainty" OR "state transition" OR '
        '"time-window sensitivity")'
    ),
    "Q4_INFORMATICS": (
        '("public health" OR health OR mortality) AND '
        '(indicator OR classification OR dataset) AND '
        '(uncertainty OR provenance OR "machine readable" OR "claim gate" OR '
        '"claim ceiling" OR audit)'
    ),
}
RELEVANCE_TERMS = {
    "child": ["under-five", "under five", "child mortality", "child survival", "child flourishing"],
    "carbon_energy": ["carbon", "co2", "emission", "energy", "electricity"],
    "trajectory": ["trajectory", "breakpoint", "change point", "regime", "state transition", "longitudinal"],
    "uncertainty": ["uncertainty", "probability", "entropy", "bootstrap", "stability", "consistency", "persistence", "time window"],
    "informatics": ["machine-readable", "machine readable", "provenance", "claim gate", "claim ceiling", "audit", "schema"],
}


def get_json(url: str, timeout: int = 45) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def strip_markup(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"<[^>]+>", " ", html.unescape(value))
    return re.sub(r"\s+", " ", value).strip()


def normalize_doi(value: str | None) -> str:
    if not value:
        return ""
    value = value.strip().lower()
    value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", value)
    return value.rstrip(". ,;)")


def normalize_title(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def openalex_abstract(index: dict[str, list[int]] | None) -> str:
    if not index:
        return ""
    positions: list[tuple[int, str]] = []
    for word, indices in index.items():
        positions.extend((int(position), word) for position in indices)
    return " ".join(word for _, word in sorted(positions))


def relevance_flags(title: str, abstract: str) -> dict[str, int]:
    text = f"{title} {abstract}".lower()
    return {
        category: int(any(term in text for term in terms))
        for category, terms in RELEVANCE_TERMS.items()
    }


def record(
    source: str,
    query_id: str,
    title: str,
    year: str | int | None,
    doi: str | None,
    url: str | None,
    abstract: str | None,
    publication_type: str | None = None,
) -> dict[str, Any]:
    title = strip_markup(title)
    abstract = strip_markup(abstract)
    flags = relevance_flags(title, abstract)
    return {
        "source": source,
        "query_id": query_id,
        "title": title,
        "year": year or "",
        "doi": normalize_doi(doi),
        "url": url or "",
        "publication_type": publication_type or "",
        "abstract": abstract,
        **flags,
        "keyword_relevance_score": sum(flags.values()),
    }


def search_pubmed(query_id: str, query: str) -> tuple[int, list[dict[str, Any]]]:
    term = f"({query}) AND (1900:3000[dp])"
    params = urllib.parse.urlencode(
        {"db": "pubmed", "term": term, "retmode": "json", "retmax": 100, "sort": "relevance"}
    )
    result = get_json(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + params
    )["esearchresult"]
    ids = result.get("idlist", [])
    if not ids:
        return int(result.get("count", 0)), []
    summary_params = urllib.parse.urlencode(
        {"db": "pubmed", "id": ",".join(ids), "retmode": "json"}
    )
    summary = get_json(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?"
        + summary_params
    )["result"]
    rows = []
    for pmid in summary.get("uids", []):
        item = summary[pmid]
        rows.append(
            record(
                "PubMed",
                query_id,
                item.get("title", ""),
                str(item.get("pubdate", ""))[:4],
                item.get("elocationid", "").replace("doi: ", ""),
                f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                "",
                item.get("pubtype", [""])[0] if item.get("pubtype") else "",
            )
        )
    return int(result.get("count", 0)), rows


def search_europe_pmc(query_id: str, query: str) -> tuple[int, list[dict[str, Any]]]:
    params = urllib.parse.urlencode(
        {
            "query": query,
            "format": "json",
            "pageSize": 100,
            "resultType": "core",
            "sort": "CITED desc",
        }
    )
    data = get_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + params)
    rows = []
    for item in data.get("resultList", {}).get("result", []):
        rows.append(
            record(
                "Europe PMC",
                query_id,
                item.get("title", ""),
                item.get("pubYear", ""),
                item.get("doi", ""),
                item.get("fullTextUrlList", {}).get("fullTextUrl", [{}])[0].get("url", "")
                or (f"https://europepmc.org/article/{item.get('source','')}/{item.get('id','')}"),
                item.get("abstractText", ""),
                item.get("pubType", ""),
            )
        )
    return int(data.get("hitCount", 0)), rows


def search_crossref(query_id: str, query: str) -> tuple[int, list[dict[str, Any]]]:
    params = urllib.parse.urlencode(
        {
            "query.bibliographic": query,
            "rows": 100,
            "select": "DOI,title,abstract,URL,published,type",
            "mailto": "lizhenhan20@gmail.com",
        }
    )
    message = get_json("https://api.crossref.org/works?" + params)["message"]
    rows = []
    for item in message.get("items", []):
        published = item.get("published", {}).get("date-parts", [[""]])
        year = published[0][0] if published and published[0] else ""
        rows.append(
            record(
                "Crossref",
                query_id,
                (item.get("title") or [""])[0],
                year,
                item.get("DOI", ""),
                item.get("URL", ""),
                item.get("abstract", ""),
                item.get("type", ""),
            )
        )
    return int(message.get("total-results", 0)), rows


def search_openalex(query_id: str, query: str) -> tuple[int, list[dict[str, Any]]]:
    params = urllib.parse.urlencode(
        {
            "search": query,
            "per-page": 100,
            "sort": "relevance_score:desc",
            "mailto": "lizhenhan20@gmail.com",
        }
    )
    data = get_json("https://api.openalex.org/works?" + params)
    rows = []
    for item in data.get("results", []):
        location = item.get("primary_location") or {}
        rows.append(
            record(
                "OpenAlex",
                query_id,
                item.get("title", ""),
                item.get("publication_year", ""),
                item.get("doi", ""),
                location.get("landing_page_url", "") or item.get("id", ""),
                openalex_abstract(item.get("abstract_inverted_index")),
                item.get("type", ""),
            )
        )
    return int(data.get("meta", {}).get("count", 0)), rows


def search_semantic_scholar(
    query_id: str, query: str
) -> tuple[int, list[dict[str, Any]]]:
    params = urllib.parse.urlencode(
        {
            "query": query,
            "limit": 100,
            "fields": "title,year,abstract,url,externalIds,publicationTypes",
        }
    )
    data = get_json("https://api.semanticscholar.org/graph/v1/paper/search?" + params)
    rows = []
    for item in data.get("data", []):
        ids = item.get("externalIds") or {}
        rows.append(
            record(
                "Semantic Scholar",
                query_id,
                item.get("title", ""),
                item.get("year", ""),
                ids.get("DOI", ""),
                item.get("url", ""),
                item.get("abstract", ""),
                "; ".join(item.get("publicationTypes") or []),
            )
        )
    return int(data.get("total", 0)), rows


def deduplicate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = f"doi:{row['doi']}" if row["doi"] else f"title:{normalize_title(row['title'])}"
        groups[key].append(row)
    combined = []
    for key, items in groups.items():
        items = sorted(
            items,
            key=lambda item: (item["keyword_relevance_score"], len(item["abstract"])),
            reverse=True,
        )
        base = dict(items[0])
        base["sources"] = "; ".join(sorted({item["source"] for item in items}))
        base["query_ids"] = "; ".join(sorted({item["query_id"] for item in items}))
        base["retrieval_instances"] = len(items)
        base["deduplication_key"] = key
        combined.append(base)
    return sorted(
        combined,
        key=lambda item: (
            item["keyword_relevance_score"],
            item["retrieval_instances"],
            str(item["year"]),
        ),
        reverse=True,
    )


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    searches = [
        ("PubMed", search_pubmed),
        ("Europe PMC", search_europe_pmc),
        ("Crossref", search_crossref),
        ("OpenAlex", search_openalex),
        ("Semantic Scholar", search_semantic_scholar),
    ]
    runs = []
    all_rows: list[dict[str, Any]] = []
    for source, function in searches:
        for query_id, query in QUERIES.items():
            run = {
                "source": source,
                "query_id": query_id,
                "query": query,
                "search_date": SEARCH_DATE,
            }
            try:
                total, rows = function(query_id, query)
                run.update({"status": "PASS", "reported_total": total, "retrieved": len(rows)})
                all_rows.extend(rows)
            except Exception as error:  # recorded as evidence rather than hidden
                run.update(
                    {
                        "status": "ERROR",
                        "reported_total": None,
                        "retrieved": 0,
                        "error": f"{type(error).__name__}: {error}",
                    }
                )
            runs.append(run)
            time.sleep(0.35)
    unique = deduplicate(all_rows)
    (OUTPUT / "search_runs.json").write_text(
        json.dumps(
            {
                "schema_version": "v14-novelty-search-v1",
                "search_date": SEARCH_DATE,
                "query_families": QUERIES,
                "retrieval_instances": len(all_rows),
                "deduplicated_records": len(unique),
                "runs": runs,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    write_csv(OUTPUT / "deduplicated_candidates.csv", unique)
    print(
        json.dumps(
            {
                "runs": len(runs),
                "successful_runs": sum(run["status"] == "PASS" for run in runs),
                "retrieval_instances": len(all_rows),
                "deduplicated_records": len(unique),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
