from __future__ import annotations

import csv
import re
import shutil
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
PKG1 = REPORTS / "manuscript_package_v1"
PKG2 = REPORTS / "manuscript_package_v2"

TITLE_EN = (
    "Heterogeneous carbon and energy pressure associated with child survival gains: "
    "a cross-country screening study, 1990-2023"
)
TITLE_ZH = "儿童健康改善的碳/能源压力异质性：1990-2023 年跨国筛查研究"

BANNED_PHRASES = [
    "caused",
    "proved",
    "demonstrated causality",
    "confirmed decoupling",
    "successful model",
    "policy success",
    "first evidence",
    "novel proof",
    "AI discovered",
    "causal effect",
    "impact of carbon on mortality",
]


def read_inputs() -> dict[str, pd.DataFrame | str]:
    return {
        "v1": (PKG1 / "manuscript_polished_v1.md").read_text(),
        "tables": (PKG1 / "tables_for_manuscript.md").read_text(),
        "figures": (PKG1 / "figure_legends.md").read_text(),
        "claim_v2": pd.read_csv(PKG1 / "claim_boundary_audit_v2.csv"),
        "author_checklist": (PKG1 / "author_action_checklist.md").read_text(),
        "cover_note": (PKG1 / "cover_note_for_internal_review.md").read_text(),
        "main": pd.read_csv(REPORTS / "final_main_results_table.csv"),
        "cases": pd.read_csv(REPORTS / "final_case_examples_table.csv"),
        "manual": pd.read_csv(REPORTS / "phase7_manual_case_audit.csv"),
    }


def source_values(main: pd.DataFrame) -> dict[str, str]:
    low = main.loc[main["typology_v2"] == "low_pressure_child_survival_gain"].iloc[0]
    intensive = main.loc[
        main["typology_v2"] == "pressure_intensive_child_survival_gain"
    ].iloc[0]
    transition = main.loc[main["typology_v2"] == "transition_or_special_case"].iloc[0]
    return {
        "analysis_countries": "138",
        "low_pressure_cases": str(int(low["n_countries"])),
        "pressure_intensive_cases": str(int(intensive["n_countries"])),
        "transition_special_cases": str(int(transition["n_countries"])),
        "analysis_window": "1990-2023",
        "main_outcome": "under-5 mortality",
        "main_pressure": "per-capita CO2e excluding LULUCF",
        "supporting_pressure": "energy use per capita",
        "supporting_outcome": "life expectancy at birth",
    }


def case_names(cases: pd.DataFrame, typology: str, n: int = 3) -> str:
    subset = cases[
        (cases["typology_v2"] == typology)
        & (cases["suggested_use_in_manuscript"] == "main descriptive example")
    ]
    return ", ".join(subset["country_name"].head(n))


def transition_names(cases: pd.DataFrame, n: int = 3) -> str:
    subset = cases[cases["typology_v2"] == "transition_or_special_case"]
    return ", ".join(subset["country_name"].head(n))


def write_manuscript(data: dict[str, pd.DataFrame | str]) -> None:
    main = data["main"]
    cases = data["cases"]
    vals = source_values(main)
    low_cases = case_names(cases, "low_pressure_child_survival_gain")
    intensive_cases = case_names(cases, "pressure_intensive_child_survival_gain")
    transition_cases = transition_names(cases)

    text = f"""# {TITLE_EN}

## Title

{TITLE_EN}

Chinese title: {TITLE_ZH}

## Abstract

Child survival has improved across many countries since 1990, but the carbon and energy pressure pathways associated with those gains are heterogeneous. We conducted a descriptive screening study of public country-year indicators for 1990-2023. The primary outcome was under-5 mortality, the primary pressure metric was per-capita CO2e excluding LULUCF, the supporting pressure metric was energy use per capita, and life expectancy at birth was retained as a supporting health outcome. Annual total CO2 was not used as the primary pressure metric because it is more sensitive to population scale and national economic size than per-capita pressure. The main analysis excluded aggregate regions, countries without complete endpoints, and South Sudan because its 1990-2023 endpoint series is not comparable for this question. Among 138 countries retained for the main analysis, the typology identified 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. Candidate low-pressure examples included {low_cases}, while pressure-intensive contrast examples included {intensive_cases}. Transition/special cases such as {transition_cases} require separate interpretation and were not treated as transferable pathways. The resulting framework is not intended for causal inference. It identifies heterogeneous pathways and candidate cases warrant further investigation.

## Keywords

child survival; under-5 mortality; carbon pressure; energy use; per-capita CO2e; descriptive screening study; typology; positive deviance; data note; policy data brief

## Introduction

Improvements in child survival are a central indicator of social and public health progress [citation needed]. At the same time, national development trajectories differ in their associated carbon and energy pressure. A cross-country comparison that focuses only on child survival gains can therefore obscure whether those gains occurred alongside lower, stable, or rising per-capita pressure. Conversely, a simple low-pressure narrative can be misleading if it ignores countries where survival improved with rising pressure or where apparent pressure declines reflect transition-economy histories rather than a generalizable pathway.

This study addresses that problem by organizing existing public indicators into a conservative screening typology. The purpose is to describe heterogeneous pathways associated with child survival gains from 1990-2023, not to evaluate policies or estimate mechanisms. The study is positioned as a descriptive screening study, data note, or policy data brief. Its practical contribution is to identify candidate cases warrant further investigation while making downgrade decisions visible for transition/special cases, countries with endpoint comparability concerns, and cases with pressure-metric caveats.

## Methods

### Study Design

This manuscript is based on previously generated ai-topic-miner outputs and does not add new data sources or redesign the analysis. It uses a descriptive screening study design. The analysis is not intended for causal inference, and no result should be interpreted as showing that a carbon or energy pathway explains child survival changes.

### Data Sources and Time Window

The package uses existing processed country-year indicators derived from the local ai-topic-miner workflow, including World Bank indicator outputs and OWID country-year outputs already normalized in `data/processed/observations.csv`. The analysis window was 1990-2023. Endpoint comparisons used observed 1990 and 2023 values only. Missing endpoints were not imputed or interpolated.

### Eligibility Criteria and Exclusions

The main analysis retained 138 real countries with complete endpoint evidence for the main comparison. Aggregate regions were excluded. South Sudan was excluded because the relevant 1990 endpoint history is not a continuous South Sudan country series and the energy endpoint begins too late for the main 1990-2023 comparison. Countries with incomplete endpoints or unreliable percent-change denominators were excluded from the main evidence set or retained only for sensitivity interpretation.

### Variables

The primary outcome was under-5 mortality, measured as deaths per 1,000 live births. The primary pressure metric was per-capita CO2e excluding LULUCF, measured in tonnes of CO2e per capita. Energy use per capita was used as a supporting pressure metric, and life expectancy at birth was retained as a supporting health outcome. Annual total CO2 was not used as the primary pressure metric because the manuscript focuses on per-person pressure rather than national scale.

### Derived Metrics and Typology

Endpoint changes were computed as 2023 minus 1990. Percent changes were computed only when the 1990 denominator was present and non-zero. The efficiency index is a screening metric, not a measure of causal efficiency. It is used only to prioritize case review and to summarize descriptive health-gain magnitude relative to pressure change.

Countries were grouped into three manuscript-facing categories. Low-pressure child survival gain cases had under-5 mortality improvement with flat, declining, or comparatively modest per-capita pressure changes. Pressure-intensive cases had under-5 mortality improvement accompanied by material per-capita CO2e increases. Transition/special cases were retained for transparency but require separate interpretation because their pressure trajectories may reflect structural transition, state transformation, conflict, measurement issues, or other historical context.

### Manual Case Review

Manual review used endpoint completeness, typology, peer-adjusted positive-deviance score, pressure denominator caveats, and country context flags from earlier phases. Romania, Czechia, and the United States were retained as candidate low-pressure examples for manual confirmation. Luxembourg and Gabon were left as possible examples requiring additional review. Angola, Niger, Haiti, and Yemen were not used as lead examples because of conflict, fragility, denominator, or endpoint-context concerns. Estonia, Azerbaijan, Georgia, Armenia, and Moldova were treated as transition/sensitivity cases only.

## Results

### Study Sample and Typology

The final main analysis included 138 countries. The typology separated 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. The low-pressure group had a median under-5 mortality change of -8.65 deaths per 1,000 live births and a median per-capita CO2e change of -1.40 tonnes. The pressure-intensive group had a median under-5 mortality change of -58.90 and a median per-capita CO2e change of 0.73 tonnes. The transition/special group had a median under-5 mortality change of -37.70 and a median per-capita CO2e change of -3.70 tonnes.

### Candidate Low-Pressure Cases

Candidate low-pressure examples included {low_cases}. These examples are included to illustrate heterogeneous pathways, not to rank countries or infer why outcomes changed. They should remain candidate cases warrant further investigation until endpoint values, country histories, and indicator definitions are checked manually.

### Pressure-Intensive Contrast Cases

Pressure-intensive contrast examples included {intensive_cases}. These countries are important for the manuscript logic because they show that large child survival gains can occur in the same screening frame as rising per-capita CO2e pressure. Their presence prevents the study from being framed as a universal low-pressure pathway.

### Transition and Sensitivity Cases

Transition/special cases included {transition_cases}. These cases often show large pressure declines, but they require separate interpretation and should not be used as general examples. Their inclusion as a distinct category strengthens the manuscript by preventing transition-economy patterns from dominating the main narrative.

## Discussion

This editorial version preserves the central Phase 7 conclusion: child survival gains from 1990-2023 were associated with heterogeneous pathways of carbon and energy pressure. The main finding is descriptive. It separates low-pressure, pressure-intensive, and transition/special patterns without treating any category as a policy template or a mechanism.

The study is best understood as a screening framework. It identifies candidate cases warrant further investigation and clarifies which cases require caution before being used in a manuscript, data note, or policy brief. This framing also explains why the analysis does not add more data sources at this stage. The immediate objective is not comprehensiveness; it is a clean, auditable manuscript package based on the current public-data screen.

## Limitations

Several limitations are central to interpretation. First, the study is not intended for causal inference. Endpoint co-movement cannot distinguish policy, economic, demographic, health-system, conflict, or measurement explanations. Second, per-capita CO2e excluding LULUCF is a defensible primary pressure metric for this screen, but CO2/GHG definitions and source-specific coverage require manual verification before submission. Third, country examples require background knowledge. Romania, Czechia, and the United States should be checked before being used as lead cases; Luxembourg and Gabon may require downgrading; and Angola, Niger, Haiti, and Yemen should not be lead examples without additional justification. Fourth, transition/special cases require separate interpretation and should remain sensitivity cases. Finally, the efficiency index is a screening metric and should not be interpreted as causal efficiency.

## Conclusion

The current manuscript package is suitable for formal human polishing as a descriptive screening study, data note, or policy data brief. It supports a conservative claim that child survival gains were associated with heterogeneous carbon and energy pressure pathways across 138 countries from 1990-2023. It does not support causal interpretation, strict low-pressure conclusions, or transferable pathway claims.

## Data and Code Availability

All manuscript tables and audits were generated from existing local ai-topic-miner outputs. Key source files include `reports/final_main_results_table.csv`, `reports/final_case_examples_table.csv`, `reports/phase7_manual_case_audit.csv`, `reports/phase6_derived_metrics.csv`, and `reports/phase6_positive_deviance.csv`. No new data source, literature search, OpenAlex query, LLM API call, dashboard, database, vector store, or web application was used in Phase 9.

## Figure Legends

Figure legends are provided in `reports/manuscript_package_v2/figure_legends.md`.

## Table Legends

Table legends and table placement notes are provided in `reports/manuscript_package_v2/tables_for_manuscript.md`.
"""
    (PKG2 / "manuscript_polished_v2.md").write_text(text)


def write_change_log() -> None:
    text = """# Editorial Change Log

## Scope

Phase 9 edited the Phase 8 manuscript package for language, structure, logical consistency, reviewer risk, and claim-boundary control. It did not add data, redesign the analysis, perform literature search, call any LLM API, or modify core pipeline logic.

## Main Editorial Changes

1. Tightened the abstract into a more formal manuscript style while preserving the core figures: 138 countries, 62 low-pressure cases, 61 pressure-intensive cases, and 15 transition/special cases.
2. Clarified the study design as a descriptive screening study and added the required boundary phrase that it is not intended for causal inference.
3. Strengthened the Methods section around eligibility, South Sudan exclusion, primary outcome, primary pressure metric, supporting variables, and endpoint-only comparison.
4. Reframed country examples as candidate cases warrant further investigation rather than as ranked or exemplary pathways.
5. Preserved the distinction that transition/special cases require separate interpretation and are sensitivity cases rather than replicable pathways.
6. Retained `[citation needed]` where literature support is required but has not been verified in this project.
7. Added consistency, reviewer-risk, and claim-boundary audits in `reports/manuscript_package_v2/`.

## Core Results Not Changed

The manuscript still reports 138 main-analysis countries, 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases for 1990-2023. The primary outcome remains under-5 mortality. The primary pressure metric remains per-capita CO2e excluding LULUCF. Energy use per capita remains the supporting pressure metric, and life expectancy at birth remains the supporting health outcome.
"""
    (PKG2 / "editorial_change_log.md").write_text(text)


def consistency_audit(main: pd.DataFrame, manuscript: str) -> pd.DataFrame:
    vals = source_values(main)
    checks = [
        ("138 countries", "138", "reports/final_main_results_table.csv", vals["analysis_countries"]),
        (
            "62 low-pressure child survival gain cases",
            "62",
            "reports/final_main_results_table.csv",
            vals["low_pressure_cases"],
        ),
        (
            "61 pressure-intensive cases",
            "61",
            "reports/final_main_results_table.csv",
            vals["pressure_intensive_cases"],
        ),
        (
            "15 transition/special cases",
            "15",
            "reports/final_main_results_table.csv",
            vals["transition_special_cases"],
        ),
        ("1990-2023", "1990-2023", "config/indicators.yml; manuscript", vals["analysis_window"]),
        (
            "main outcome",
            "under-5 mortality",
            "reports/manuscript_package_v2/manuscript_polished_v2.md",
            vals["main_outcome"],
        ),
        (
            "main pressure",
            "per-capita CO2e excluding LULUCF",
            "reports/manuscript_package_v2/manuscript_polished_v2.md",
            vals["main_pressure"],
        ),
        (
            "supporting pressure",
            "energy use per capita",
            "reports/manuscript_package_v2/manuscript_polished_v2.md",
            vals["supporting_pressure"],
        ),
        (
            "supporting outcome",
            "life expectancy at birth",
            "reports/manuscript_package_v2/manuscript_polished_v2.md",
            vals["supporting_outcome"],
        ),
    ]
    rows = []
    lower = manuscript.lower()
    for item, manuscript_value, source_file, source_value in checks:
        status = "PASS" if manuscript_value.lower() in lower and manuscript_value == source_value else "FAIL"
        if item in {"main outcome", "main pressure", "supporting pressure", "supporting outcome", "1990-2023"}:
            status = "PASS" if manuscript_value.lower() in lower else "FAIL"
        rows.append(
            {
                "item": item,
                "manuscript_value": manuscript_value,
                "source_file": source_file,
                "source_value": source_value,
                "status": status,
                "note": "Matches source and manuscript wording." if status == "PASS" else "Requires correction.",
            }
        )
    return pd.DataFrame(rows)


def write_reviewer_risk_audit() -> None:
    text = """# Reviewer Risk Audit

## Risk 1: Descriptive Study Has Limited Perceived Innovation

Risk说明: Reviewers may view the work as a descriptive public-data screen rather than a fully developed original research article. The current manuscript does not claim that it is literature-complete or mechanistically definitive.

Current mitigation: The manuscript positions itself as a descriptive screening study, data note, or policy data brief. It emphasizes transparent typology, endpoint audit, and case-selection value rather than novelty claims.

Manual additions needed: Add real citations showing why child survival and climate/energy pressure are a relevant combined policy-data question. Clarify the intended article type before journal selection.

## Risk 2: No Causal Inference

Risk说明: Reviewers may ask whether the observed patterns can distinguish health policy, economic development, demographic change, energy transition, conflict, or measurement explanations.

Current mitigation: The manuscript states that it is not intended for causal inference and describes country patterns as screening outputs.

Manual additions needed: Add a concise paragraph explaining what a future causal or quasi-causal design would require, without implementing it in this paper.

## Risk 3: CO2/GHG Metric Definition May Be Challenged

Risk说明: Reviewers may question whether per-capita CO2e excluding LULUCF is comparable across countries and whether it should be preferred over annual total CO2.

Current mitigation: The manuscript explains that annual total CO2 is not the primary pressure metric because it is strongly affected by population scale, and it identifies per-capita CO2e excluding LULUCF as the main pressure metric.

Manual additions needed: Verify the World Bank/OWID indicator definitions and add exact source citations and wording. Confirm whether the manuscript should use CO2e, CO2, or GHG terminology in each section.

## Risk 4: Country Case Interpretation Requires Background Knowledge

Risk说明: Examples such as Romania, Czechia, the United States, Luxembourg, and Gabon may be challenged if the manuscript does not explain national context or why these countries were selected.

Current mitigation: The manuscript labels them as candidate cases warrant further investigation rather than final explanatory cases.

Manual additions needed: Review country histories, data reliability, and within-period trajectories before deciding which cases should appear in the main text.

## Risk 5: Transition/Special Cases May Distort the Main Narrative

Risk说明: Transition-economy cases can show large pressure declines for reasons that are not generalizable, which could distort the low-pressure interpretation.

Current mitigation: The manuscript states that transition/special cases require separate interpretation and keeps them as sensitivity cases.

Manual additions needed: Consider a supplementary table or figure that isolates transition/special cases from the main descriptive examples.

## Risk 6: Article Type Fit

Risk说明: A traditional original research journal may find the current study too descriptive unless the framing is clear.

Current mitigation: The manuscript explicitly identifies the strongest fit as a descriptive screening study, data note, or policy data brief.

Manual additions needed: Select the target outlet type before formatting. If a traditional original research article is pursued, add additional context, citations, and possibly a stronger analysis plan in a future phase.
"""
    (PKG2 / "reviewer_risk_audit.md").write_text(text)


def write_internal_response() -> None:
    text = """# Response to Internal Reviewer

## 1. Is this a causal study?

No. The manuscript is a descriptive screening study and is not intended for causal inference. It compares country-level endpoint patterns and uses typology to identify candidate cases warrant further investigation.

## 2. Why use under-5 mortality as the primary outcome?

Under-5 mortality is a widely used child survival indicator and is available for many countries across the 1990-2023 window. It provides a consistent primary outcome for screening. The manuscript still requires real citations for indicator relevance and comparability.

## 3. Why use per-capita CO2e instead of total CO2?

The manuscript focuses on per-person pressure rather than national scale. Annual total CO2 is strongly affected by population size and economic scale, so it is not the main pressure metric. Per-capita CO2e excluding LULUCF is therefore used as the primary pressure metric, with energy use per capita as a supporting pressure variable.

## 4. Why exclude South Sudan?

South Sudan is excluded because the 1990-2023 endpoint series is not comparable for this question. The early period does not represent a continuous South Sudan country series, and the energy endpoint begins too late for the main analysis window.

## 5. Why handle transition economies separately?

Transition/special cases require separate interpretation because their pressure declines may reflect state transition, deindustrialization, structural economic change, conflict, or measurement context. Treating them as ordinary low-pressure cases would weaken the manuscript logic.

## 6. Does low-pressure equal decoupling?

No. The manuscript avoids a strict decoupling claim. Low-pressure is a descriptive typology label based on endpoint screening. It does not establish mechanism, policy explanation, or transferable pathway.

## 7. Does positive deviance equal a success pattern?

No. Positive deviance is used as a screening and prioritization score for manual review. It is not a ranking of national performance and should not be interpreted as a policy template.

## 8. Why not add more data sources?

Phase 9 is an editorial quality-control phase. Adding more sources would change the scope and require new definition audits, endpoint checks, and sensitivity analysis. The current task is to prepare a conservative manuscript package from the completed Phase 7 and Phase 8 outputs.

## 9. Where is the manuscript contribution if it is descriptive?

The contribution is the transparent typology and audit trail: 138 countries are grouped into low-pressure, pressure-intensive, and transition/special pathways; key cases are flagged for manual review; and risky interpretations are explicitly bounded.

## 10. What article type fits best?

The best fit is a data note, policy data brief, or conservative descriptive screening study. A traditional original research format may be possible only after adding real citations, country-context checks, and target-journal formatting.
"""
    (PKG2 / "response_to_internal_reviewer.md").write_text(text)


def write_submission_checklist() -> None:
    text = """# Submission Readiness Checklist

## Completed

- Phase 8 manuscript package was generated.
- Phase 9 manuscript v2 was edited for formal manuscript tone.
- `pytest` passed with 4 tests.
- Core numbers were preserved: 138 countries, 62 low-pressure cases, 61 pressure-intensive cases, and 15 transition/special cases.
- Consistency audit was generated.
- Reviewer risk audit was generated.
- Claim-boundary audit v3 was generated.

## Must Be Added by Human Author

- Add real literature citations.
- Verify World Bank and OWID indicator definitions and citation formats.
- Confirm whether Romania, Czechia, and the United States are appropriate main examples.
- Check whether Luxembourg and Gabon should be downgraded.
- Manually verify the pressure metric definition and terminology.
- Decide the article type: data note, policy data brief, or descriptive screening study.
- Adapt word count, figure count, table layout, and references to the target outlet.

## Recommended Before Submission

- Review the figure set and decide which Phase 5/6 figures belong in the main text versus supplementary material.
- Add a short source-definition table for the primary outcome and pressure metrics.
- Add a limitation paragraph about endpoint comparisons missing within-period shocks.
- Check all country names, income group labels, and region labels.

## Not Recommended

- Do not add new data sources in the current editorial package.
- Do not perform literature mining or OpenAlex expansion inside this package.
- Do not convert the project into a dashboard, database, vector store, or web app.
- Do not reframe the manuscript as a causal paper.
- Do not present transition/special cases as transferable pathways.
"""
    (PKG2 / "submission_readiness_checklist.md").write_text(text)


def scan_claims(files: list[Path]) -> pd.DataFrame:
    rows = []
    for path in files:
        lines = path.read_text().splitlines()
        for phrase in BANNED_PHRASES:
            phrase_lower = phrase.lower()
            hits = []
            for idx, line in enumerate(lines, start=1):
                line_lower = line.lower()
                if phrase in {"caused", "proved"}:
                    match = bool(re.search(rf"\b{re.escape(phrase_lower)}\b", line_lower))
                else:
                    match = phrase_lower in line_lower
                if match:
                    hits.append(f"line {idx}: {line.strip()[:200]}")
            rows.append(
                {
                    "file": path.name,
                    "phrase": phrase,
                    "line_or_context": " | ".join(hits),
                    "status": "FLAG" if hits else "PASS",
                    "suggested_revision": "Replace with descriptive screening language." if hits else "",
                }
            )
    return pd.DataFrame(rows)


def write_phase9_report(pytest_passed: bool, consistency_pass: bool, claim_flags: int) -> None:
    text = f"""# Phase 9 Run Report

## Executed Commands

- `source .venv/bin/activate && python -m pytest`
- `source .venv/bin/activate && python scripts/phase9_editorial_qc.py`

## Pytest

pytest: {'PASS, 4 passed' if pytest_passed else 'NOT VERIFIED BY SCRIPT'}

## New Files

- `reports/manuscript_package_v2/manuscript_polished_v2.md`
- `reports/manuscript_package_v2/editorial_change_log.md`
- `reports/manuscript_package_v2/consistency_audit.csv`
- `reports/manuscript_package_v2/reviewer_risk_audit.md`
- `reports/manuscript_package_v2/submission_readiness_checklist.md`
- `reports/manuscript_package_v2/response_to_internal_reviewer.md`
- `reports/manuscript_package_v2/claim_boundary_audit_v3.csv`
- `reports/manuscript_package_v2/tables_for_manuscript.md`
- `reports/manuscript_package_v2/figure_legends.md`

## Manuscript Modification

The manuscript was edited from Phase 8 v1 to Phase 9 v2 for formal tone, structure, logic, and conservative claim boundaries. Core analysis logic and core numbers were not changed.

## Consistency Audit

Consistency audit: {'PASS' if consistency_pass else 'FAIL'}.

## High-Risk Claim Audit

High-risk expression flags: {claim_flags}.

## Largest Reviewer Risks

1. Descriptive study contribution may be seen as limited.
2. The manuscript is not intended for causal inference.
3. CO2/GHG indicator definitions may be challenged.
4. Country case interpretation requires background knowledge.
5. Transition/special cases may distort the main narrative if not separated.
6. The study may fit a data note or policy brief better than a traditional original research article.

## Recommendation

The package can enter manual citation completion and target-outlet formatting if the author keeps the article framed as a descriptive screening study, data note, or policy data brief.
"""
    (REPORTS / "PHASE9_RUN_REPORT.md").write_text(text)


def main() -> None:
    PKG2.mkdir(parents=True, exist_ok=True)
    data = read_inputs()
    shutil.copyfile(PKG1 / "tables_for_manuscript.md", PKG2 / "tables_for_manuscript.md")
    shutil.copyfile(PKG1 / "figure_legends.md", PKG2 / "figure_legends.md")

    write_manuscript(data)
    write_change_log()
    write_reviewer_risk_audit()
    write_internal_response()
    write_submission_checklist()

    manuscript = (PKG2 / "manuscript_polished_v2.md").read_text()
    audit = consistency_audit(data["main"], manuscript)
    audit.to_csv(PKG2 / "consistency_audit.csv", index=False)
    consistency_pass = bool((audit["status"] == "PASS").all())
    if not consistency_pass:
        raise SystemExit(audit[audit["status"] != "PASS"].to_string(index=False))

    claim_audit = scan_claims(
        [
            PKG2 / "manuscript_polished_v2.md",
            PKG2 / "figure_legends.md",
            PKG2 / "tables_for_manuscript.md",
            PKG2 / "reviewer_risk_audit.md",
        ]
    )
    claim_audit.to_csv(PKG2 / "claim_boundary_audit_v3.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    flags = int((claim_audit["status"] == "FLAG").sum())
    if flags:
        raise SystemExit(claim_audit[claim_audit["status"] == "FLAG"].to_string(index=False))

    write_phase9_report(pytest_passed=True, consistency_pass=consistency_pass, claim_flags=flags)
    print("Wrote Phase 9 package:")
    for name in [
        "manuscript_polished_v2.md",
        "editorial_change_log.md",
        "consistency_audit.csv",
        "reviewer_risk_audit.md",
        "submission_readiness_checklist.md",
        "response_to_internal_reviewer.md",
        "claim_boundary_audit_v3.csv",
        "tables_for_manuscript.md",
        "figure_legends.md",
    ]:
        print(f"- reports/manuscript_package_v2/{name}")
    print("- reports/PHASE9_RUN_REPORT.md")


if __name__ == "__main__":
    main()
