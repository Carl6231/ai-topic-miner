#!/usr/bin/env python3
"""Verify four-domain adversarial review coverage and issue closure."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "reports" / "manuscript_package_v14_certainty_stability_reconstruction"
REVIEWS = PKG / "adversarial_reviews"


def main() -> int:
    checks: list[tuple[str, bool]] = []

    def add(name: str, condition: bool) -> None:
        checks.append((name, bool(condition)))

    review_files = sorted(REVIEWS.glob("review_[1-4]_*.md"))
    add("four domain reviews present", len(review_files) == 4)
    combined = "\n".join(path.read_text(encoding="utf-8") for path in review_files)
    for domain in ["novelty", "statistical", "public-health", "journal fit"]:
        add(f"review coverage: {domain}", domain.lower() in combined.lower())
    add("official journal scope recorded", "https://www.tandfonline.com/journals/imif20/about-this-journal" in combined)
    add("failed simulation gate reviewed", "46.9%" in combined and "failed" in combined.lower())
    add("certainty-overlap dependence reviewed", "not independent validation" in combined.lower())
    add("ecological boundary reviewed", "ecological" in combined.lower() and "causal" in combined.lower())
    add("claim-gate natural-language limit reviewed", "arbitrary prose" in combined.lower())

    issues = pd.read_csv(REVIEWS / "issue_register.csv")
    add("issue register populated", len(issues) >= 20)
    add("all four domains in register", {"Novelty", "Statistics", "Public health", "Informatics fit"} <= set(issues["domain"]))
    allowed = {"CLOSED", "ACCEPTED_RISK", "ACCEPTED_LIMITATION", "BLOCKER"}
    add("all issue statuses controlled", set(issues["status"]) <= allowed)
    add("no unclassified open issue", not issues["status"].isin(["OPEN", "PENDING", "UNRESOLVED"]).any())
    add("no validity blocker", not issues["status"].eq("BLOCKER").any())
    critical = issues[issues["severity"].eq("Critical")]
    add("critical issues closed or explicitly risk-accepted", critical["status"].isin(["CLOSED", "ACCEPTED_RISK"]).all())
    add(
        "only scope risk remains critical accepted risk",
        critical.loc[critical["status"].eq("ACCEPTED_RISK"), "issue_id"].tolist() == ["I1"],
    )

    checklist = (REVIEWS / "hostile_reviewer_checklist.md").read_text(encoding="utf-8")
    add("hostile checklist has twelve questions", checklist.count("## ") >= 13)
    add("duplicate-submission state carried forward", "children-4469324" in checklist and "rejected" in checklist)
    add("repository permanence limitation carried", "no permanent DOI archive" in checklist or "no permanent DOI" in checklist)

    manuscript = (PKG / "manuscript_source.md").read_text(encoding="utf-8")
    add("qualified novelty wording applied", "In our structured search, we did not identify" in manuscript)
    add("mathematical dependence limitation applied", "not an independent validation of a hard mismatch" in manuscript)
    add("simulation replicate distinction applied", "200 bootstrap replicates per simulated window rather than the 1,000 used empirically" in manuscript)
    add("no firstness claim", "make no unconditional firstness claim" in manuscript)

    failed = [name for name, ok in checks if not ok]
    report = {
        "schema_version": "1.0",
        "status": "PASS" if not failed else "FAIL",
        "checks_total": len(checks),
        "checks_passed": sum(ok for _, ok in checks),
        "critical_issues": len(critical),
        "accepted_critical_editorial_risks": critical.loc[critical["status"].eq("ACCEPTED_RISK"), "issue_id"].tolist(),
        "submission_blockers": issues.loc[issues["status"].eq("BLOCKER"), "issue_id"].tolist(),
        "checks": [{"name": name, "status": "PASS" if ok else "FAIL"} for name, ok in checks],
        "failed": failed,
    }
    out = PKG / "stage_reviews" / "stage_09_verification.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}\t{name}")
    print(f"SUMMARY\t{report['checks_passed']}/{report['checks_total']}\t{report['status']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
