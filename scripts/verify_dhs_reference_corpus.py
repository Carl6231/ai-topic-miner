#!/usr/bin/env python3
"""Verify the frozen manuscript reference corpus and official-source preflight."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path("reports/ars_pipeline/stage2_writing/reference_corpus")
MANIFEST = ROOT / "reference_corpus_manifest.json"
OFFICIAL = ROOT / "official_source_reachability.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    require(
        manifest["status"] == "PASS_REFERENCE_CORPUS_PREFLIGHT",
        "reference preflight did not pass",
    )
    require(manifest["record_count"] == 24, "reference record count drifted")
    require(manifest["doi_complete_count"] == 24, "DOI completeness drifted")
    require(
        manifest["nlm_abbreviation_complete_count"] == 24,
        "NLM abbreviation completeness drifted",
    )
    require(not manifest["doi_mismatches"], "DOI mismatches remain")
    require(not manifest["year_mismatches"], "unreconciled year mismatches remain")
    require(
        not manifest["retraction_or_expression_of_concern_flags"],
        "current PubMed editorial-status flags require review",
    )

    source = Path(manifest["source"]["path"])
    require(sha256(source) == manifest["source"]["sha256"], "source corpus drifted")
    for output, expected_hash in manifest["outputs"].items():
        path = Path(output)
        require(path.exists(), f"missing reference artifact: {path}")
        require(sha256(path) == expected_hash, f"reference artifact drifted: {path}")

    bib = (ROOT / "references.bib").read_text(encoding="utf-8")
    csl = json.loads((ROOT / "references.csl.json").read_text(encoding="utf-8"))
    require(bib.count("@article{pmid") == 24, "BibTeX entry count drifted")
    require(len(csl) == 24, "CSL record count drifted")
    require(len({record["id"] for record in csl}) == 24, "CSL IDs are not unique")
    require(
        all(record["DOI"] and record["PMID"] for record in csl),
        "CSL DOI or PMID is missing",
    )

    official = json.loads(OFFICIAL.read_text(encoding="utf-8"))
    require(
        official["status"] == "PASS_OFFICIAL_SOURCE_REACHABILITY",
        "official-source reachability did not pass",
    )
    require(
        official["source_count"] == official["reachable_count"] == 10,
        "official-source reachability count drifted",
    )

    result = {
        "status": "PASS_REFERENCE_CORPUS_VERIFICATION",
        "peer_reviewed_reference_count": 24,
        "doi_complete_count": 24,
        "pubmed_editorial_status_flags": 0,
        "reconciled_online_issue_year_families": len(
            manifest["date_reconciliations"]
        ),
        "official_source_count": 10,
        "official_source_reachable_count": 10,
        "final_live_check_required_before_submission": True,
    }
    output = ROOT / "reference_corpus_verification.json"
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
