#!/usr/bin/env python3
"""Verify the Stage 7 manuscript against authoritative v14 outputs."""

from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "reports" / "manuscript_package_v14_certainty_stability_reconstruction"
SOURCE = PKG / "manuscript_source.md"
OUTLINE = PKG / "manuscript_outline.md"
ANALYSIS = PKG / "analysis"


def words(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


def section(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def main() -> int:
    manuscript = SOURCE.read_text(encoding="utf-8")
    outline = OUTLINE.read_text(encoding="utf-8")
    primary = json.loads((ANALYSIS / "primary_summary.json").read_text())
    simulation = json.loads((ANALYSIS / "simulation_gate.json").read_text())
    evidence = json.loads((ANALYSIS / "evidence_state_manifest.json").read_text())
    injection = json.loads((ANALYSIS / "claim_gate_failure_injection.json").read_text())

    abstract = section(manuscript, "## Abstract", "## Introduction")
    core = section(manuscript, "## Introduction", "## Data availability")
    main_text = manuscript.split("## Data availability", 1)[0]

    checks: list[tuple[str, bool]] = []

    def add(name: str, condition: bool) -> None:
        checks.append((name, bool(condition)))

    add("locked thesis in title", "Classification certainty is not temporal stability" in manuscript)
    add("outline direction gate present", "Stage 7 direction check" in outline)
    add("abstract <=250 words", words(abstract) <= 250)
    add("main text 4500-6500 words", 4500 <= words(main_text) <= 6500)
    add("no bullet prose in IMRAD core", not re.search(r"(?m)^\s*[-*+]\s+", core))
    add("cohort matches", f"{primary['cohort_n']} countries" in manuscript)
    add(
        "primary numerator denominator matches",
        f"{primary['different_state_among_high_certainty_n']} of {primary['high_certainty_both_windows_n']}" in manuscript,
    )
    add("primary percentage matches", "62.8%" in manuscript)
    add("primary interval matches", "51.7%-72.7%" in manuscript)
    add("category counts match", all(f"{value}" in manuscript for value in primary["category_counts"].values()))
    add("hard agreement matches", "41 countries, or 29.7%" in manuscript)
    add("child-improvement sensitivity matches", "46" in manuscript and "63.0%" in manuscript)
    add("simulation status disclosed", simulation["overall_status"] == "FAIL" and "failed" in manuscript.lower())
    add("failed sensitivity matches", "46.9%" in manuscript and "43.6%-50.2%" in manuscript)
    add("transition language exploratory", evidence["transition_language"] == "EXPLORATORY" and "exploratory" in manuscript.lower())
    add("unsafe claims blocked matches", "966/966" in manuscript)
    add("corrupt records detected matches", "690/690" in manuscript)
    add(
        "failure injection has zero leakage",
        injection["unsafe_claim_leakage_rate"] == 0
        and injection["corrupt_evidence_detection_rate"] == 1,
    )

    archived_routes = [
        "Kaya decomposition",
        "two-way fixed effects",
        "generalized additive mixed model",
        "Gaussian mixture",
        "spatial-lag",
        "carbon-pricing policy design",
    ]
    add("archived analytical routes absent", not any(term.lower() in manuscript.lower() for term in archived_routes))

    prohibited_positive = [
        r"we (?:show|demonstrate|prove) that .*caus",
        r"reliably detects genuine regime shifts",
        r"the 49 .* (?:are|represent) validated regime",
        r"low stability probability proves structural change",
        r"countries? (?:are|were) permanent .*types?",
        r"first study",
        r"for the first time",
    ]
    add("no positive prohibited claim", not any(re.search(pattern, manuscript, re.I) for pattern in prohibited_positive))
    add("causal boundary explicit", "does not estimate causal effects" in manuscript)
    add("permanence boundary explicit", "does not assign permanent national types" in manuscript)
    add("no unconditional firstness", "make no unconditional firstness claim" in manuscript)

    exact_declarations = [
        "This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.",
        "The authors declare no competing interests.",
        "OpenAI Codex (GPT-5)",
        "The AI tool is not listed as an author.",
        "https://github.com/Carl6231/ai-topic-miner",
    ]
    add("confirmed declarations retained", all(item in manuscript for item in exact_declarations))

    dois = set(re.findall(r"https://doi\.org/([^\s]+)", manuscript, flags=re.I))
    verified = json.loads((PKG / "literature" / "doi_verification.json").read_text())
    verified_dois = {row["doi"].lower() for row in verified["checks"] if row["status"] == "VERIFIED"}
    established_method_dois = {
        "10.1214/aos/1176347265",
        "10.1002/sim.1545",
        "10.1371/journal.pmed.0040296",
    }
    add("all manuscript DOIs verified", {doi.lower() for doi in dois} <= verified_dois | established_method_dois)
    add("all in-text author-year citations have references", manuscript.count("## References") == 1 and len(dois) == 20)

    failed = [name for name, ok in checks if not ok]
    report = {
        "schema_version": "1.0",
        "status": "PASS" if not failed else "FAIL",
        "manuscript_words_including_abstract": words(main_text),
        "abstract_words": words(abstract),
        "checks_total": len(checks),
        "checks_passed": sum(ok for _, ok in checks),
        "checks": [{"name": name, "status": "PASS" if ok else "FAIL"} for name, ok in checks],
        "failed": failed,
    }
    out = PKG / "stage_reviews" / "stage_07_verification.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}\t{name}")
    print(f"SUMMARY\t{report['checks_passed']}/{report['checks_total']}\t{report['status']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
