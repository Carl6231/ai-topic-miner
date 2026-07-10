from __future__ import annotations

import csv
import re
import shutil
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
V4 = REPORTS / "manuscript_package_v4"
V5 = REPORTS / "manuscript_package_v5"
V6 = REPORTS / "manuscript_package_v6_adversarial"

BANNED = [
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
    "proves decoupling",
    "low-carbon success story",
    "definitive pathway",
    "validated policy model",
]


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def fmt(x: float, digits: int = 2) -> str:
    if pd.isna(x):
        return "NA"
    return f"{x:.{digits}f}"


def md_table(df: pd.DataFrame) -> str:
    out = df.copy()
    for col in out.columns:
        out[col] = out[col].map(lambda x: "" if pd.isna(x) else str(x).replace("\n", " "))
    lines = [
        "| " + " | ".join(out.columns) + " |",
        "| " + " | ".join(["---"] * len(out.columns)) + " |",
    ]
    for _, row in out.iterrows():
        lines.append("| " + " | ".join(str(row[col]) for col in out.columns) + " |")
    return "\n".join(lines)


def parse_bib_entries(text: str) -> dict[str, dict[str, str]]:
    entries: dict[str, dict[str, str]] = {}
    for match in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n@|\Z)", text, re.S):
        entry_type, key, body = match.groups()
        fields = {"entry_type": entry_type}
        for fm in re.finditer(r"\n\s*([A-Za-z]+)\s*=\s*[\{\"](.+?)[\}\"]\s*,?", body, re.S):
            name, value = fm.groups()
            fields[name.lower()] = re.sub(r"\s+", " ", value).strip()
        entries[key] = fields
    return entries


def citation_keys(text: str) -> set[str]:
    keys: set[str] = set()
    for block in re.findall(r"\[@([^\]]+)\]", text):
        for part in block.split(";"):
            key = part.strip()
            if key.startswith("@"):
                key = key[1:]
            key = key.split()[0].strip(";,")
            if key:
                keys.add(key)
    return keys


def source_type(key: str) -> str:
    if key.startswith(("WorldBank", "OWID", "UNStats", "WHO", "EBRD")):
        return "official_or_institutional"
    if key in {"GrimesSchulz2002", "VonElm2007STROBE", "Bradley2009PositiveDeviance", "Marsh2004PositiveDeviance"}:
        return "peer_reviewed_methods"
    return "other"


def load() -> dict[str, pd.DataFrame | str]:
    return {
        "main": pd.read_csv(REPORTS / "final_main_results_table.csv"),
        "cases": pd.read_csv(REPORTS / "final_case_examples_table.csv"),
        "manual": pd.read_csv(REPORTS / "phase7_manual_case_audit.csv"),
        "derived": pd.read_csv(REPORTS / "phase6_derived_metrics.csv"),
        "typology": pd.read_csv(REPORTS / "child_health_pressure_typology.csv"),
        "exclusion": pd.read_csv(REPORTS / "phase5_exclusion_audit.csv"),
        "transition": pd.read_csv(REPORTS / "transition_economy_sensitivity.csv"),
        "metadata": pd.read_csv(ROOT / "data" / "processed" / "country_metadata.csv"),
        "v5_article": (V5 / "article_version_descriptive_screening.md").read_text(encoding="utf-8"),
        "v4_bib": (V4 / "references.bib").read_text(encoding="utf-8"),
    }


def make_typology_definition(data: dict[str, pd.DataFrame | str]) -> pd.DataFrame:
    typ = data["typology"]
    rows = []
    mapping = {
        "absolute_decoupling_like": "low_pressure_child_survival_gain",
        "relative_decoupling_like": "low_pressure_child_survival_gain",
        "pressure_intensive_health_gain": "pressure_intensive_child_survival_gain",
        "transition_or_special_case": "transition_or_special_case",
        "insufficient_data": "excluded_or_sensitivity_only",
    }
    for _, row in (
        typ[["typology", "classification_rule"]]
        .drop_duplicates()
        .sort_values(["typology", "classification_rule"])
        .iterrows()
    ):
        t = row["typology"]
        if t == "absolute_decoupling_like":
            threshold = "percap_co2e_change <= 0 with under5_mortality_change < 0"
            blocker = "no"
        elif t == "pressure_intensive_health_gain":
            threshold = "percap_co2e_change > material-increase threshold; exact cutoff must be locked from Phase 5 code/spec before submission"
            blocker = "yes"
        elif t == "relative_decoupling_like":
            threshold = "percap_co2e_change > 0 but modest; exact cutoff must be locked from Phase 5 code/spec before submission"
            blocker = "yes"
        elif t == "transition_or_special_case":
            threshold = "country code flagged as post-Soviet/transition/special context before manuscript-facing interpretation"
            blocker = "partial"
        else:
            threshold = "requires complete 1990 and 2023 endpoints; South Sudan explicitly excluded for endpoint non-comparability"
            blocker = "no"
        rows.append(
            {
                "phase5_typology": t,
                "manuscript_typology_v2_mapping": mapping.get(t, ""),
                "existing_classification_rule": row["classification_rule"],
                "operational_rule_status": threshold,
                "phase13_blocker": blocker,
                "reviewer_note": "Do not invent missing numeric cutoffs; lock rule from code/spec or report as limitation.",
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(V6 / "typology_definition_table.csv", index=False)
    return out


def make_inclusion_flow(data: dict[str, pd.DataFrame | str]) -> pd.DataFrame:
    meta = data["metadata"]
    typ = data["typology"]
    rows = [
        {
            "step": "country_metadata_loaded",
            "n_country_codes": int(meta["country_code"].nunique()),
            "excluded_at_step": 0,
            "retained_after_step": int(meta["country_code"].nunique()),
            "note": "World Bank country endpoint metadata used for country/aggregate distinction.",
        },
        {
            "step": "real_country_filter",
            "n_country_codes": int(meta["country_code"].nunique()),
            "excluded_at_step": int((~meta["is_real_country"]).sum()),
            "retained_after_step": int(meta.loc[meta["is_real_country"], "country_code"].nunique()),
            "note": "Aggregates and non-real country units excluded from analysis.",
        },
        {
            "step": "endpoint_typology_eligible",
            "n_country_codes": int(typ["country_code"].nunique()),
            "excluded_at_step": int((typ["typology"] == "insufficient_data").sum()),
            "retained_after_step": int(typ["main_analysis_included"].sum()),
            "note": "Requires complete 1990 and 2023 endpoints for under-5 mortality and per-capita CO2e without invalid start denominators; South Sudan excluded here.",
        },
        {
            "step": "final_main_analysis",
            "n_country_codes": int(typ["main_analysis_included"].sum()),
            "excluded_at_step": 0,
            "retained_after_step": int(pd.read_csv(REPORTS / "phase6_derived_metrics.csv")["country_code"].nunique()),
            "note": "Final Phase 6/7/8 manuscript-facing main analysis sample.",
        },
    ]
    out = pd.DataFrame(rows)
    out.to_csv(V6 / "inclusion_exclusion_flow.csv", index=False)
    return out


def make_submission_case_table(data: dict[str, pd.DataFrame | str]) -> pd.DataFrame:
    cases = data["cases"].copy()
    manual = data["manual"][["country_name", "manual_review_needed", "include_as_main_example", "include_as_sensitivity_only", "likely_interpretation_risk", "caveat_flags"]]
    out = cases.merge(manual, on="country_name", how="left")
    out["manual_review_needed"] = out["manual_review_needed"].fillna(True)
    out["include_as_main_example"] = out["include_as_main_example"].fillna(False)
    out["include_as_sensitivity_only"] = out["include_as_sensitivity_only"].fillna(True)
    out["likely_interpretation_risk"] = out["likely_interpretation_risk"].fillna("unknown_missing_manual_audit")
    out["caveat_flags"] = out["caveat_flags"].fillna("not present in phase7_manual_case_audit; manual review required before main-text use")
    decisions = []
    for _, row in out.iterrows():
        country = row["country_name"]
        typ = row["typology_v2"]
        if country in {"Romania", "United States", "Czechia"}:
            decision = "provisional_main_candidate_after_manual_confirmation"
        elif country in {"Nepal", "Bangladesh", "Zambia"}:
            decision = "provisional_pressure_intensive_contrast_after_manual_confirmation"
        elif country in {"Gabon", "Luxembourg"}:
            decision = "downgrade_to_supplement_unless_human_review_confirms_main_use"
        elif typ == "transition_or_special_case":
            decision = "sensitivity_only_transition_or_special_case"
        else:
            decision = "supplement_or_sensitivity_only"
        decisions.append(decision)
    out["adversarial_review_decision"] = decisions
    out["submission_table_use"] = out["adversarial_review_decision"].map(
        lambda x: "main_text_candidate" if x.startswith("provisional_") else "supplement_or_audit"
    )
    out.to_csv(V6 / "case_examples_for_submission.csv", index=False)
    return out


def make_reference_audit(data: dict[str, pd.DataFrame | str], revised_text: str) -> pd.DataFrame:
    entries = parse_bib_entries(data["v4_bib"])
    used = citation_keys(revised_text)
    appendix_keys = {
        "OWIDFAQ",
        "WorldBankCountryAPI",
        "WorldBankIncomeRegion",
        "WorldBankCountryAngola",
        "WorldBankCountryArmenia",
        "WorldBankCountryAzerbaijan",
        "WorldBankCountryCzechia",
        "WorldBankCountryEstonia",
        "WorldBankCountryGabon",
        "WorldBankCountryGeorgia",
        "WorldBankCountryHaiti",
        "WorldBankCountryLuxembourg",
        "WorldBankCountryMoldova",
        "WorldBankCountryNiger",
        "WorldBankCountryRomania",
        "WorldBankCountryUnitedStates",
        "WorldBankCountryYemen",
    }
    rows = []
    for key, fields in sorted(entries.items()):
        note = fields.get("note", "")
        issues = []
        if key not in used and key not in appendix_keys:
            issues.append("not cited in revised manuscript")
        if source_type(key) == "official_or_institutional" and not fields.get("url"):
            issues.append("official source lacks URL")
        if source_type(key) == "official_or_institutional" and "accessed" not in note.lower() and "urldate" not in fields:
            issues.append("web source lacks accessed date")
        if issues:
            status = "WARN"
            action = "Manual formatter should decide whether to cite in supplement or remove before submission."
        elif key in appendix_keys and key not in used:
            status = "APPENDIX_ONLY"
            action = "Retain for country/source notes, not main manuscript bibliography unless supplement cites it."
        else:
            status = "PASS"
            action = "Keep; verify final journal style."
        rows.append(
            {
                "citation_key": key,
                "source_title": fields.get("title", ""),
                "used_in_revised_manuscript": key in used,
                "appears_in_bib": True,
                "source_type": source_type(key),
                "issue": "; ".join(issues),
                "status": status,
                "recommended_action": action,
            }
        )
    for key in sorted(used - set(entries)):
        rows.append(
            {
                "citation_key": key,
                "source_title": "",
                "used_in_revised_manuscript": True,
                "appears_in_bib": False,
                "source_type": "unknown",
                "issue": "citation key missing from references.bib",
                "status": "FAIL",
                "recommended_action": "Add verified BibTeX or remove citation.",
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(V6 / "reference_integrity_audit_v6.csv", index=False)
    return out


def make_revised_article(data: dict[str, pd.DataFrame | str], defs: pd.DataFrame, flow: pd.DataFrame, cases: pd.DataFrame) -> str:
    main = data["main"]
    low = main.loc[main["typology_v2"] == "low_pressure_child_survival_gain"].iloc[0]
    pressure = main.loc[main["typology_v2"] == "pressure_intensive_child_survival_gain"].iloc[0]
    trans = main.loc[main["typology_v2"] == "transition_or_special_case"].iloc[0]
    table1 = md_table(
        main[
            [
                "typology_v2",
                "n_countries",
                "median_under5_change",
                "median_under5_percent_change",
                "median_percap_co2e_change",
                "median_percap_co2e_percent_change",
                "median_energy_change",
                "median_energy_percent_change",
            ]
        ].round(3)
    )
    case_preview = md_table(
        cases[
            [
                "country_name",
                "typology_v2",
                "main_evidence",
                "adversarial_review_decision",
                "submission_table_use",
            ]
        ]
    )
    article = f"""# Heterogeneous carbon and energy pressure endpoint patterns associated with child survival gains: a cross-country screening study, 1990-2023

## Title

Heterogeneous carbon and energy pressure endpoint patterns associated with child survival gains: a cross-country screening study, 1990-2023

## Abstract

Child survival improved in many countries since 1990, but the carbon and energy pressure endpoint patterns accompanying those gains are heterogeneous. We conducted a descriptive screening study of public country-year indicators for 1990-2023 [@WorldBankWDI; @WorldBankIndicatorsAPI; @OWIDGrapherAPI]. The analysis used observed 1990 and 2023 endpoints rather than trajectory models. The primary outcome was under-5 mortality [@UNStatsSDG321; @WHOU5MR; @WorldBankUnder5], the primary pressure metric was per-capita CO2e excluding LULUCF [@WorldBankCO2e], and energy use per capita was retained as a supporting pressure metric [@WorldBankEnergyUse]. Annual total CO2 was retained only as a risk contrast because it is more sensitive to population scale and national economic size than per-person pressure [@OWIDAnnualCO2; @WorldBankCO2e]. After excluding aggregates, endpoint-incomplete countries, and South Sudan because of endpoint non-comparability, the main analysis retained 138 countries. The screen identified 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. The low-pressure group had a smaller median under-5 mortality change than the pressure-intensive group, so the typology should be read as heterogeneity rather than superiority of one group. Candidate country examples remain provisional until manual country-context review is completed. The study is not intended for causal inference [@GrimesSchulz2002; @VonElm2007STROBE].

## Keywords

child survival; under-5 mortality; carbon pressure; energy use; per-capita CO2e; endpoint patterns; descriptive screening study; typology; public data

## Introduction

Improvements in child survival are widely used to summarize social and public health progress [@UNStatsSDG321; @WHOU5MR]. At the same time, national development histories differ in their associated carbon and energy pressure. A cross-country endpoint screen can therefore separate countries where child survival gains co-occurred with declining or modest per-capita pressure from countries where gains co-occurred with rising pressure. It can also isolate countries whose apparent pressure declines require special historical interpretation.

This study organizes existing public indicators into conservative screening strata. The objective is to describe endpoint-pattern heterogeneity from 1990 to 2023, not to evaluate policies, estimate mechanisms, or identify transferable national models. The manuscript is therefore best positioned as a descriptive screening article or data note supported by audit tables, country-case notes, and citation traceability.

## Methods

### Study Design

This study is a descriptive endpoint-screening analysis based on existing ai-topic-miner outputs. It does not add new data sources, redesign the analysis, or estimate mechanisms. The study is not intended for causal inference, and no result should be interpreted as showing that carbon or energy pressure explains child survival changes.

### Data Sources and Time Window

The analysis used existing processed country-year indicators derived from the local ai-topic-miner workflow, including World Bank indicator outputs and OWID country-year outputs already normalized in `data/processed/observations.csv`. The analysis window was 1990-2023. Endpoint comparisons used observed 1990 and 2023 values only. Missing endpoints were not imputed or interpolated. The phrase country-year therefore refers to the source data structure, while the manuscript-facing screen uses endpoint differences.

### Eligibility Criteria and Exclusions

The main analysis retained 138 real countries with complete endpoint evidence for the main comparison. Aggregate regions were excluded. South Sudan was excluded because the relevant 1990 endpoint history is not a continuous South Sudan country series and the energy endpoint begins too late for the main 1990-2023 comparison [@WorldBankSouthSudan; @WorldBankSouthSudanMetadata]. The inclusion/exclusion flow is reported in `inclusion_exclusion_flow.csv`.

### Variables

The primary outcome was under-5 mortality, measured as deaths per 1,000 live births. The primary pressure metric was per-capita CO2e excluding LULUCF, measured in tonnes of CO2e per capita. Energy use per capita was used as a supporting pressure metric, and life expectancy at birth was retained as a supporting health outcome [@WorldBankLifeExpectancy]. Annual total CO2 was not used as the primary pressure metric because the manuscript focuses on per-person pressure rather than national scale.

### Derived Metrics and Typology

Endpoint changes were computed as 2023 minus 1990. Percent changes were computed only when the 1990 denominator was present and non-zero. The efficiency index is a screening metric, not a measure of causal efficiency [@Bradley2009PositiveDeviance; @Marsh2004PositiveDeviance]. It is not used as a primary manuscript claim.

Countries were grouped into three manuscript-facing categories. Low-pressure child survival gain cases combine Phase 5 absolute and relative low-pressure-like endpoint patterns. Pressure-intensive cases had under-5 mortality improvement accompanied by per-capita CO2e increases classified as material in the existing Phase 5 typology. Transition/special cases were retained for transparency but require separate interpretation because their pressure trajectories may reflect structural transition, state transformation, conflict, measurement issues, or other historical context [@EBRDLowCarbonTransition; @WorldBankFCSFY25]. The existing rules and remaining rule-locking needs are reported in `typology_definition_table.csv`. Numeric cutoffs for modest versus material positive CO2e change must be locked from the Phase 5 implementation or treated as a limitation before submission.

### Manual Case Review

Manual review used endpoint completeness, typology, peer-adjusted positive-deviance score, pressure denominator caveats, and country context flags from earlier phases. The adversarial review downgraded country examples that remained unresolved or conflicted with package caveats. Romania, Czechia, and the United States remain provisional low-pressure examples after manual confirmation. Nepal, Bangladesh, and Zambia remain provisional pressure-intensive contrast examples. Luxembourg and Gabon are moved to caveated supplementary status unless human review confirms main-text use. Angola, Niger, Haiti, and Yemen are not lead examples. Estonia, Azerbaijan, Georgia, Armenia, and Moldova remain transition/sensitivity cases.

## Results

### Study Sample and Main Typology

The final main analysis included 138 countries. The screen separated 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. Median under-5 mortality change was {fmt(low['median_under5_change'])} deaths per 1,000 live births in the low-pressure group, {fmt(pressure['median_under5_change'])} in the pressure-intensive group, and {fmt(trans['median_under5_change'])} in the transition/special group. Median per-capita CO2e change was {fmt(low['median_percap_co2e_change'])} tonnes in the low-pressure group, {fmt(pressure['median_percap_co2e_change'])} tonnes in the pressure-intensive group, and {fmt(trans['median_percap_co2e_change'])} tonnes in the transition/special group.

The lower median health-gain magnitude in the low-pressure group is substantively important. It means the typology should not be presented as evidence that low-pressure cases generally achieved larger child-survival gains. Instead, the result shows heterogeneous endpoint-pattern groups with different baseline and historical profiles.

### Table 1. Main Typology Summary

{table1}

### Provisional Case Examples

Case examples are kept provisional because all manually audited examples still require human review. Romania, the United States, and Czechia remain candidate low-pressure examples; Nepal, Bangladesh, and Zambia remain pressure-intensive contrast examples. Luxembourg and Gabon are moved out of the main example set pending manual review. Transition/special cases are not used as general examples.

### Table 2. Adversarially Revised Case-Example Routing

{case_preview}

## Discussion

The main finding is descriptive: child survival gains from 1990-2023 were co-observed with heterogeneous carbon and energy pressure endpoint patterns. The screen separates low-pressure, pressure-intensive, and transition/special groups without treating any group as a policy template or mechanism. The pressure-intensive group has larger median under-5 mortality improvement than the low-pressure group, which further supports a heterogeneity interpretation rather than a simple favorable-group narrative.

The adversarial review improved the package by forcing four clarifications. First, endpoint patterns are not trajectory models. Second, country examples are provisional until manual context review is complete. Third, transition/special cases require a separate interpretive frame. Fourth, positive-deviance and efficiency outputs are screening aids rather than rankings or performance measures.

## Limitations

Several limitations are central to interpretation. First, the study is not intended for causal inference. Endpoint co-movement cannot distinguish policy, economic, demographic, health-system, conflict, or measurement explanations. Second, the exact positive-change cutoff separating relative low-pressure-like from pressure-intensive cases must be locked from the Phase 5 implementation before submission. Third, per-capita CO2e excluding LULUCF is a defensible primary pressure metric for this screen, but CO2/GHG definitions and source-specific coverage require final citation-style verification. Fourth, all current case examples remain provisional until human country-context review is completed. Finally, the efficiency index is a screening metric and should not be interpreted as causal efficiency.

## Conclusion

The revised package supports a conservative claim that child survival gains were co-observed with heterogeneous carbon and energy pressure endpoint patterns across 138 countries from 1990-2023. It does not support causal interpretation, strict low-pressure conclusions, or transferable national-example claims. The most defensible next step is a Phase 13 submission-bundle pass focused on one selected route, rule locking, reference formatting, and figure/table finalization.

## Data and Code Availability

This v6 adversarial package copies the manuscript-facing result tables and references into `reports/manuscript_package_v6_adversarial/` for coherent handoff. The source analysis remains the existing ai-topic-miner outputs. No new data source was added, and no core result was changed.
"""
    write_text(V6 / "article_version_descriptive_screening_adversarial_v2.md", article)
    return article


def make_issue_register() -> pd.DataFrame:
    rows = [
        ("R1", "Researcher", "Endpoint-only analysis limits claims to description.", "major", "Revised manuscript now says country-year source data but endpoint screen for results.", "addressed"),
        ("R2", "Researcher", "Low-pressure group has much smaller median under-5 mortality improvement than pressure-intensive group.", "major", "Added explicit Results and Abstract caveat; removed superiority reading.", "addressed"),
        ("R3", "Researcher", "Luxembourg/Gabon main-example status conflicts with downgrade language.", "major", "Created adversarial case routing table moving both to caveated supplement unless manually confirmed.", "addressed"),
        ("V1", "Hostile reviewer", "Typology lacks reproducible operational definitions.", "critical", "Added typology_definition_table.csv and manuscript caveat; numeric material/modest cutoff still Phase 13 blocker.", "partially_addressed"),
        ("V2", "Hostile reviewer", "Pathways language overstates endpoint evidence.", "major", "Replaced manuscript title and main framing with endpoint patterns/screening strata.", "addressed"),
        ("V3", "Hostile reviewer", "All manual examples still require review.", "major", "Moved all examples to provisional language and case routing table.", "addressed"),
        ("V4", "Hostile reviewer", "Reference packaging not coherent and v5 points to v4 bib.", "major", "Copied references into v6 and reran v6 reference audit.", "addressed"),
        ("E1", "Editor", "Current package would receive revise before external review.", "major", "Generated Phase 13 readiness report with required remaining actions.", "addressed"),
        ("E2", "Editor", "Main text vs supplement routing must be made explicit.", "minor", "Added adversarial summary and package manifest; v5 plan retained.", "addressed"),
    ]
    df = pd.DataFrame(rows, columns=["issue_id", "source_role", "issue", "severity", "revision_decision", "status"])
    df.to_csv(V6 / "adversarial_issue_register.csv", index=False)
    return df


def make_process_docs(issue_register: pd.DataFrame, ref_audit: pd.DataFrame) -> None:
    write_text(
        V6 / "adversarial_review_process_log.md",
        """# Adversarial Review Process Log

## Setup

The current v5 manuscript package was reviewed by three independent role agents:

- Researcher: assessed scientific contribution, weak points, and best route.
- Hostile reviewer: looked for rejection risks, overclaiming, definitions gaps, and packaging failures.
- Journal editor: simulated editorial fit, likely decision, and main-text/supplement routing.

No role was asked to add data sources, change the core analysis, or make causal claims.

## Round 1: Independent Review

The researcher judged the package strongest as a conservative, auditable screening framework. The main weaknesses were endpoint-only evidence, smaller health-gain magnitude in the low-pressure group, fragile country examples, risky efficiency language, and reference packaging warnings.

The hostile reviewer recommended rejection unless the manuscript is narrowed or substantially revised. The reviewer identified underdefined typology rules, overuse of pathway language, conflicting country-example routing, all audited examples still needing manual review, incomplete package routing, and reference warnings.

The editor simulated a likely decision of revise before external review. The editor agreed that the descriptive screening article is the best first route, with data note as backup, but required a single polished route, reference cleanup, figure/table curation, representative-country confirmation, and declarations.

## Round 1 Synthesis

The hostile reviewer was the strictest role and drove the main revisions. The researcher and editor agreed with the route but accepted that the route is not submission-ready. The consensus is that the package can support a descriptive endpoint-pattern screen, not a causal or pathway manuscript.

## Revision Actions

The v6 package implements a conservative revision without changing the core analysis. It changes the manuscript-facing wording from pathways to endpoint patterns/screening strata, marks country examples as provisional, moves Luxembourg and Gabon out of main-example status pending manual review, makes the low-pressure versus pressure-intensive health-gain asymmetry explicit, adds a typology-definition table, adds inclusion/exclusion flow, and copies key source files into the package directory for coherent handoff.

## Remaining Conflict

The main unresolved scientific issue is the numeric cutoff between relative low-pressure-like and pressure-intensive positive CO2e changes. Existing outputs record the classification rules textually, but the precise material/modest cutoff must be locked from the Phase 5 implementation or treated as a limitation before submission.
""",
    )

    write_text(
        V6 / "adversarial_revision_summary.md",
        f"""# Adversarial Revision Summary

## Consensus Decision

The revised package should proceed as a descriptive screening article only after Phase 13 submission-bundle cleanup. A data note remains the fallback route. The policy brief should be used only after manuscript wording and examples are stable.

## Main Changes Made

{md_table(issue_register)}

## Reference Audit Result

{md_table(ref_audit['status'].value_counts().rename_axis('status').reset_index(name='n_entries'))}

## Current Submission Status

Current status: conditional pass for Phase 13 preparation, not final submission-ready.

## Remaining Phase 13 Blockers

- Lock numeric typology thresholds for modest versus material positive CO2e changes.
- Complete manual country-context review for any main-text examples.
- Decide whether v6 appendix-only references appear in the final bibliography or in supplement-only reference notes.
- Finalize figure files, captions, table rounding, and author declarations.
""",
    )

    write_text(
        V6 / "response_to_adversarial_reviewers.md",
        """# Response to Adversarial Reviewers

## Response to Researcher

We agree that the strongest contribution is an auditable screening framework rather than a causal finding. The revised manuscript now states that the low-pressure group has a smaller median under-5 mortality change than the pressure-intensive group and interprets this as heterogeneity, not superiority. We also agree that positive-deviance and efficiency outputs should remain screening aids.

## Response to Hostile Reviewer

We agree that pathway language was too strong for an endpoint screen. The revised title and manuscript now use endpoint patterns and screening strata. We added `typology_definition_table.csv` and `inclusion_exclusion_flow.csv`. We also agree that country examples were too confident. The revised case routing makes all main examples provisional and downgrades Luxembourg and Gabon unless manual review confirms their use. We did not invent missing numeric cutoffs; this remains a Phase 13 blocker.

## Response to Journal Editor

We agree that the likely decision before these revisions would be revise before external review. The v6 package is structured to support Phase 13 selection of one route, likely the descriptive screening article, with data note as backup. We copied key tables and references into the package directory to reduce submission-routing risk.
""",
    )

    write_text(
        V6 / "package_manifest.md",
        """# v6 Adversarial Package Manifest

## Revised manuscript and review files

- `article_version_descriptive_screening_adversarial_v2.md`
- `adversarial_review_process_log.md`
- `adversarial_issue_register.csv`
- `adversarial_revision_summary.md`
- `response_to_adversarial_reviewers.md`

## New audit and definition files

- `typology_definition_table.csv`
- `inclusion_exclusion_flow.csv`
- `case_examples_for_submission.csv`
- `reference_integrity_audit_v6.csv`
- `claim_boundary_audit_v6.csv`

## Copied source files for package coherence

- `final_main_results_table.csv`
- `final_case_examples_table.csv`
- `phase7_manual_case_audit.csv`
- `phase6_derived_metrics.csv`
- `phase6_positive_deviance.csv`
- `references.bib`
- `references_readable.md`

## Boundary

This package does not add data sources, change core counts, rerun analysis, or make causal claims. It is a review-driven writing and packaging revision.
""",
    )


def make_claim_audit(files: list[Path]) -> pd.DataFrame:
    rows = []
    for file in files:
        text = file.read_text(encoding="utf-8")
        for phrase in BANNED:
            if re.search(r"\s", phrase):
                pattern = re.compile(re.escape(phrase), re.I)
            else:
                pattern = re.compile(rf"\b{re.escape(phrase)}\b", re.I)
            match = pattern.search(text)
            if match:
                start = match.start()
                context = text[max(0, start - 80): start + len(match.group(0)) + 80].replace("\n", " ")
                status = "FLAG"
                suggestion = "Revise to conservative descriptive wording."
            else:
                context = ""
                status = "PASS"
                suggestion = ""
            rows.append(
                {
                    "file": file.name,
                    "phrase": phrase,
                    "line_or_context": context,
                    "status": status,
                    "suggested_revision": suggestion,
                }
            )
    out = pd.DataFrame(rows)
    out.to_csv(V6 / "claim_boundary_audit_v6.csv", index=False)
    return out


def main() -> None:
    V6.mkdir(parents=True, exist_ok=True)
    data = load()

    defs = make_typology_definition(data)
    flow = make_inclusion_flow(data)
    cases = make_submission_case_table(data)
    article = make_revised_article(data, defs, flow, cases)

    ref_audit = make_reference_audit(data, article)
    issue_register = make_issue_register()
    make_process_docs(issue_register, ref_audit)

    for src in [
        REPORTS / "final_main_results_table.csv",
        REPORTS / "final_case_examples_table.csv",
        REPORTS / "phase7_manual_case_audit.csv",
        REPORTS / "phase6_derived_metrics.csv",
        REPORTS / "phase6_positive_deviance.csv",
        V4 / "references.bib",
        V4 / "references_readable.md",
    ]:
        shutil.copy2(src, V6 / src.name)

    claim = make_claim_audit(
        [
            V6 / "article_version_descriptive_screening_adversarial_v2.md",
            V6 / "adversarial_review_process_log.md",
            V6 / "adversarial_revision_summary.md",
            V6 / "response_to_adversarial_reviewers.md",
            V6 / "package_manifest.md",
        ]
    )
    flags = int((claim["status"] == "FLAG").sum())
    ref_counts = ref_audit["status"].value_counts().to_dict()
    write_text(
        V6 / "ADVERSARIAL_RUN_REPORT.md",
        f"""# Adversarial Review Run Report

## Commands

- `source .venv/bin/activate && python scripts/adversarial_review_rounds.py`

## Agents

- Researcher agent: completed read-only assessment.
- Hostile reviewer agent: completed read-only assessment.
- Journal editor agent: completed read-only assessment.

## Files Generated

{chr(10).join('- `' + p.name + '`' for p in sorted(V6.iterdir()) if p.is_file())}

## Key Outcomes

- Revised manuscript wording from pathways to endpoint patterns/screening strata.
- Added typology definition and inclusion/exclusion flow.
- Added adversarial issue register and reviewer response.
- Copied core tables and references into v6 for coherent handoff.
- Reference audit status counts: {ref_counts}
- Claim boundary flags: {flags}

## Completion Status

This completes one adversarial review-and-revision round. The package is improved but not final submission-ready because numeric typology cutoffs and manual country-context review remain Phase 13 blockers.
""",
    )
    print(f"wrote {V6}")
    print(f"claim_flags={flags}")
    print(f"reference_status={ref_counts}")


if __name__ == "__main__":
    main()
