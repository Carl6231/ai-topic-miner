"""Verify DOI metadata for the manually coded v14 near-neighbour matrix."""

from __future__ import annotations

import csv
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


PROJECT = Path(__file__).resolve().parents[1]
LITERATURE = (
    PROJECT
    / "reports/manuscript_package_v14_certainty_stability_reconstruction/literature"
)
MATRIX = LITERATURE / "near_neighbour_matrix.csv"
OUTPUT = LITERATURE / "doi_verification.json"
USER_AGENT = "ai-topic-miner-doi-verifier/1.0 (mailto:lizhenhan20@gmail.com)"


def clean(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", html.unescape(value or ""))
    return re.sub(r"\s+", " ", value).strip()


def crossref(doi: str) -> dict[str, Any]:
    encoded = urllib.parse.quote(doi, safe="")
    request = urllib.request.Request(
        f"https://api.crossref.org/works/{encoded}",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.load(response)["message"]


def main() -> None:
    rows = list(csv.DictReader(MATRIX.open(encoding="utf-8", newline="")))
    checks = []
    for row in rows:
        doi = row["doi"].strip().lower()
        check: dict[str, Any] = {
            "id": row["id"],
            "doi": doi,
            "matrix_title": row["title"],
        }
        try:
            metadata = crossref(doi)
            published = (
                metadata.get("published-print")
                or metadata.get("published-online")
                or metadata.get("published")
                or {}
            )
            parts = published.get("date-parts", [[None]])
            check.update(
                {
                    "status": "VERIFIED",
                    "crossref_title": clean((metadata.get("title") or [""])[0]),
                    "crossref_year": parts[0][0] if parts and parts[0] else None,
                    "container_title": clean(
                        (metadata.get("container-title") or [""])[0]
                    ),
                    "publisher_url": metadata.get("URL", ""),
                }
            )
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as error:
            check.update(
                {"status": "ERROR", "error": f"{type(error).__name__}: {error}"}
            )
        checks.append(check)

    verified = sum(check["status"] == "VERIFIED" for check in checks)
    payload = {
        "schema_version": "1.0",
        "verification_service": "Crossref REST API",
        "matrix_records": len(checks),
        "verified_records": verified,
        "all_verified": verified == len(checks),
        "checks": checks,
    }
    OUTPUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({key: payload[key] for key in payload if key != "checks"}, indent=2))


if __name__ == "__main__":
    main()
