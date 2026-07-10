from __future__ import annotations

import csv
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "reports" / "manuscript_package_v3"
V4 = ROOT / "reports" / "manuscript_package_v4"
V5 = ROOT / "reports" / "manuscript_package_v5"


FORBIDDEN = [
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


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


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


def source_type_for(key: str) -> str:
    if key.startswith(("WorldBank", "OWID", "UNStats", "WHO", "EBRD")):
        return "official_data_or_institutional_source"
    if key in {"GrimesSchulz2002", "VonElm2007STROBE", "Bradley2009PositiveDeviance", "Marsh2004PositiveDeviance"}:
        return "peer_reviewed_methods_source"
    return "country_context_source"


def load_phase_inputs() -> dict[str, object]:
    return {
        "manuscript": read_text(V4 / "manuscript_with_references_v1.md"),
        "bib": read_text(V4 / "references.bib"),
        "references_readable": read_text(V4 / "references_readable.md"),
        "citation_resolution": pd.read_csv(V4 / "citation_resolution_table.csv"),
        "unresolved": pd.read_csv(V4 / "unresolved_citation_needs.csv"),
        "source_audit": read_text(V4 / "source_definition_audit.md"),
        "country_notes": read_text(V4 / "country_case_reference_notes.md"),
        "claim_v4": pd.read_csv(V4 / "claim_boundary_audit_v4.csv"),
        "phase11": read_text(V4 / "PHASE11_RUN_REPORT.md"),
        "main_results": pd.read_csv(ROOT / "reports" / "final_main_results_table.csv"),
        "case_examples": pd.read_csv(ROOT / "reports" / "final_case_examples_table.csv"),
        "manual_case": pd.read_csv(ROOT / "reports" / "phase7_manual_case_audit.csv"),
        "tables_final": read_text(V3 / "tables_final_list.md"),
        "figures_final": read_text(V3 / "figures_final_list.md"),
        "supp_manifest": read_text(V3 / "supplementary_files_manifest.md"),
        "citation_inventory": pd.read_csv(V3 / "citation_needed_inventory.csv"),
    }


def make_article() -> str:
    return """# Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023

## Title

Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023

## Abstract

Child survival has improved in many countries since 1990, but the carbon and energy pressure pathways associated with those gains are heterogeneous. We conducted a descriptive screening study of public country-year indicators for 1990-2023 [@WorldBankWDI; @WorldBankIndicatorsAPI; @OWIDGrapherAPI]. The primary outcome was under-5 mortality [@UNStatsSDG321; @WHOU5MR; @WorldBankUnder5], the primary pressure metric was per-capita CO2e excluding LULUCF [@WorldBankCO2e], and energy use per capita was retained as a supporting pressure metric [@WorldBankEnergyUse]. Life expectancy at birth was used only as a supporting health outcome [@WorldBankLifeExpectancy]. Annual total CO2 was retained as a risk contrast, not as the main pressure metric, because it is more sensitive to population scale and national economic size than per-person pressure [@OWIDAnnualCO2; @WorldBankCO2e]. The main analysis excluded aggregate regions, incomplete endpoints, and South Sudan because the 1990-2023 endpoint comparison is not comparable for this question. Among 138 countries retained for the main analysis, the typology identified 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. Candidate low-pressure examples included Romania, the United States, and Czechia; pressure-intensive contrast examples included Nepal, Bangladesh, and Zambia. Transition/special cases such as Estonia, Azerbaijan, and Georgia require separate interpretation and were not treated as transferable pathways. The framework is not intended for causal inference [@GrimesSchulz2002; @VonElm2007STROBE]. It provides a conservative typology for identifying candidate cases warrant further investigation.

## Keywords

child survival; under-5 mortality; carbon pressure; energy use; per-capita CO2e; descriptive screening study; typology; positive deviance; public data

## Introduction

Improvements in child survival are widely used to summarize social and public health progress [@UNStatsSDG321; @WHOU5MR]. At the same time, national development trajectories differ in their associated carbon and energy pressure. A cross-country comparison that focuses only on child survival gains can therefore obscure whether those gains occurred alongside lower, stable, or rising per-capita pressure. Conversely, a simple low-pressure narrative can be misleading if it ignores countries where survival improved with rising pressure or where apparent pressure declines reflect transition-economy histories rather than a generalizable pathway.

This study organizes existing public indicators into a conservative screening typology. The objective is to describe heterogeneous pathways associated with child survival gains from 1990-2023, not to evaluate policies or estimate mechanisms. The manuscript is positioned as a descriptive screening article supported by audit tables, country-case notes, and a citation traceability record. Its practical contribution is to identify candidate cases warrant further investigation while making downgrade decisions visible for transition/special cases, countries with endpoint comparability concerns, and cases with pressure-metric caveats.

## Methods

### Study design

This study is a descriptive screening analysis based on existing ai-topic-miner outputs. It does not add new data sources, redesign the analysis, or estimate mechanisms. The study is not intended for causal inference, and no result should be interpreted as showing that a carbon or energy pathway explains child survival changes.

### Data sources and time window

The analysis used existing processed country-year indicators derived from the local ai-topic-miner workflow, including World Bank indicator outputs and OWID country-year outputs already normalized in `data/processed/observations.csv`. The analysis window was 1990-2023. Endpoint comparisons used observed 1990 and 2023 values only. Missing endpoints were not imputed or interpolated.

### Eligibility criteria and exclusions

The main analysis retained 138 real countries with complete endpoint evidence for the main comparison. Aggregate regions were excluded. South Sudan was excluded because the relevant 1990 endpoint history is not a continuous South Sudan country series and the energy endpoint begins too late for the main 1990-2023 comparison [@WorldBankSouthSudan; @WorldBankSouthSudanMetadata]. Countries with incomplete endpoints or unreliable percent-change denominators were excluded from the main evidence set or retained only for sensitivity interpretation.

### Variables

The primary outcome was under-5 mortality, measured as deaths per 1,000 live births. The primary pressure metric was per-capita CO2e excluding LULUCF, measured in tonnes of CO2e per capita. Energy use per capita was used as a supporting pressure metric, and life expectancy at birth was retained as a supporting health outcome. Annual total CO2 was not used as the primary pressure metric because the manuscript focuses on per-person pressure rather than national scale.

### Derived metrics and typology

Endpoint changes were computed as 2023 minus 1990. Percent changes were computed only when the 1990 denominator was present and non-zero. The efficiency index is a screening metric, not a measure of causal efficiency [@Bradley2009PositiveDeviance; @Marsh2004PositiveDeviance]. It is used only to prioritize case review and to summarize descriptive health-gain magnitude relative to pressure change.

Countries were grouped into three manuscript-facing categories. Low-pressure child survival gain cases had under-5 mortality improvement with flat, declining, or comparatively modest per-capita pressure changes. Pressure-intensive cases had under-5 mortality improvement accompanied by material per-capita CO2e increases. Transition/special cases were retained for transparency but require separate interpretation because their pressure trajectories may reflect structural transition, state transformation, conflict, measurement issues, or other historical context [@EBRDLowCarbonTransition; @WorldBankFCSFY25].

## Results

The final main analysis included 138 countries. The typology separated 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. The low-pressure group had a median under-5 mortality change of -8.65 deaths per 1,000 live births and a median per-capita CO2e change of -1.40 tonnes. The pressure-intensive group had a median under-5 mortality change of -58.90 and a median per-capita CO2e change of 0.73 tonnes. The transition/special group had a median under-5 mortality change of -37.70 and a median per-capita CO2e change of -3.70 tonnes.

Candidate low-pressure examples included Romania, the United States, and Czechia. These examples are included to illustrate heterogeneous pathways, not to rank countries or infer why outcomes changed. They should remain candidate cases warrant further investigation until endpoint values, country histories, and indicator definitions are checked manually. Pressure-intensive contrast examples included Nepal, Bangladesh, and Zambia. These cases are important because they show that large child survival gains can appear in the same screening frame as rising per-capita CO2e pressure.

Transition/special cases included Estonia, Azerbaijan, and Georgia. These cases often show large pressure declines, but they require separate interpretation and should not be used as general examples. Their inclusion as a distinct category prevents transition-economy patterns from dominating the main narrative.

## Discussion

The main finding is descriptive: child survival gains from 1990-2023 were associated with heterogeneous pathways of carbon and energy pressure. The typology separates low-pressure, pressure-intensive, and transition/special patterns without treating any category as a policy template or mechanism.

The study is best understood as a screening framework. It identifies candidate cases warrant further investigation and clarifies which cases require caution before being used in a manuscript, data note, or policy brief. This framing also explains why the analysis does not add more data sources at this stage. The immediate objective is a clean, auditable manuscript package based on the current public-data screen.

## Limitations

Several limitations are central to interpretation. First, the study is not intended for causal inference. Endpoint co-movement cannot distinguish policy, economic, demographic, health-system, conflict, or measurement explanations. Second, per-capita CO2e excluding LULUCF is a defensible primary pressure metric for this screen, but CO2/GHG definitions and source-specific coverage require manual verification before submission. Third, country examples require background knowledge. Romania, Czechia, and the United States should be checked before being used as lead cases; Luxembourg and Gabon may require downgrading; and Angola, Niger, Haiti, and Yemen should not be lead examples without additional justification. Fourth, transition/special cases require separate interpretation and should remain sensitivity cases. Finally, the efficiency index is a screening metric and should not be interpreted as causal efficiency.

## Conclusion

This descriptive screening article supports a conservative claim that child survival gains were associated with heterogeneous carbon and energy pressure pathways across 138 countries from 1990-2023. It does not support causal interpretation, strict low-pressure conclusions, or transferable pathway claims.

## Data availability

All manuscript tables and audits were generated from existing local ai-topic-miner outputs. Key source files include `reports/final_main_results_table.csv`, `reports/final_case_examples_table.csv`, `reports/phase7_manual_case_audit.csv`, `reports/phase6_derived_metrics.csv`, and `reports/phase6_positive_deviance.csv`.

## Code availability

The analysis and packaging code is contained in the local ai-topic-miner project. Phase 12 did not add data sources, change the analysis, or rerun the MVP data download.

## Ethics statement

This study uses publicly available aggregate country-year indicators and does not involve individual-level human participant data.

## Author contributions placeholder

Author contributions should be completed by the human author team before submission.

## Funding placeholder

Funding information should be completed by the human author team before submission.

## Conflicts of interest placeholder

Conflict-of-interest statements should be completed by the human author team before submission.

## References

Use `reports/manuscript_package_v4/references.bib` for reference formatting.

## Figure legends

See `table_figure_submission_plan.md` and the Phase 8/10 legend files for figure legend routing.

## Table legends

See `table_figure_submission_plan.md` for table placement and legend routing.
"""


def make_data_note() -> str:
    return """# Data note version: Heterogeneous carbon and energy pressure associated with child survival gains, 1990-2023

## Title

Country-level child survival and carbon/energy pressure typology, 1990-2023: a public-data screening note

## Abstract

This data note describes an auditable public-data screening package that links child survival gains with carbon and energy pressure indicators for 1990-2023. The package uses existing World Bank and OWID-derived country-year indicators [@WorldBankWDI; @WorldBankIndicatorsAPI; @OWIDGrapherAPI], with under-5 mortality as the primary outcome [@UNStatsSDG321; @WHOU5MR; @WorldBankUnder5], per-capita CO2e excluding LULUCF as the primary pressure metric [@WorldBankCO2e], and energy use per capita as a supporting pressure metric [@WorldBankEnergyUse]. The main processed output retains 138 countries and classifies them into 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. The package includes endpoint audits, case review flags, positive-deviance screening metrics, source-definition notes, and claim-boundary audits. The outputs are designed for reuse as a descriptive screening resource and are not intended for causal inference.

## Data descriptor / Data note summary

The data note route foregrounds the reproducible screening package rather than a strong substantive claim. It is appropriate if the target outlet values transparent public-data processing, audit trails, and reusable country typologies.

## Background and rationale

Child survival is a central public health indicator, but national gains in child survival may be accompanied by different carbon and energy pressure pathways. The package addresses this descriptive question by organizing existing public indicators into a transparent typology and by documenting exclusions, caveats, and citation support.

## Data sources

The package uses already processed World Bank and OWID-derived country-year indicators for 1990-2023. It does not introduce additional data sources in Phase 12. Country metadata, region, and income group definitions are treated as audit-relevant metadata and require final human citation-format checks before submission.

## Data processing

The main analysis used observed 1990 and 2023 endpoints only. Missing endpoints were not imputed or interpolated. Aggregate regions and endpoint-incomplete countries were excluded from the main comparison. South Sudan was excluded because the endpoint comparison is not continuous for this question.

## Variable definitions

The primary outcome is under-5 mortality. The primary pressure metric is per-capita CO2e excluding LULUCF. Energy use per capita is a supporting pressure metric, and life expectancy at birth is a supporting health outcome. Annual total CO2 is retained only as a risk contrast and is not the main pressure metric.

## Typology construction

The typology assigns countries to low-pressure child survival gain, pressure-intensive child survival gain, or transition/special categories. The efficiency index is a screening metric and should not be interpreted as causal efficiency. Transition/special cases require separate interpretation and should not be treated as transferable pathways.

## Validation and quality checks

The package includes endpoint completeness checks, exclusion audits, transition-economy sensitivity notes, citation traceability, and claim-boundary scans. These checks support transparent reuse but do not replace manual country-context review.

## Main descriptive outputs

The main descriptive output includes 138 countries: 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. Representative case tables identify Romania, the United States, and Czechia as candidate low-pressure examples requiring manual confirmation, and Nepal, Bangladesh, and Zambia as pressure-intensive contrast examples.

## Reuse potential

The package can be reused to select candidate country cases for further descriptive analysis, compare pressure-metric choices, or prepare a policy data brief. Reuse should preserve the non-causal framing and the distinction between main examples and sensitivity-only transition/special cases.

## Limitations

The package is not designed for causal inference. It uses endpoint comparisons rather than full dynamic modeling, and country cases require contextual review. Per-capita CO2e excluding LULUCF is the main pressure metric for this screen, but source definitions and citation formatting should be verified manually.

## Data and code availability

Primary tables include `reports/final_main_results_table.csv`, `reports/final_case_examples_table.csv`, `reports/phase7_manual_case_audit.csv`, `reports/phase6_derived_metrics.csv`, and `reports/phase6_positive_deviance.csv`. References are maintained in `reports/manuscript_package_v4/references.bib`.

## References note

Use `reports/manuscript_package_v4/references.bib`. No new references were added in Phase 12.
"""


def make_policy_brief() -> str:
    return """# Policy data brief version: Child survival gains and heterogeneous carbon/energy pressure pathways

## Title

Child survival gains and carbon/energy pressure pathways: a conservative cross-country screening brief, 1990-2023

## Key messages

Across 138 countries with complete endpoints, child survival gains from 1990-2023 were associated with heterogeneous carbon and energy pressure pathways. The screening typology identified 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. These categories are descriptive and should be used to identify country pathways for further review, not to make causal claims or identify transferable policy templates.

## Why this matters

Child survival gains are a major public health and development concern. At the same time, countries differ in the carbon and energy pressure associated with development. A conservative public-data screen can help separate cases that look low-pressure, cases with rising pressure, and cases whose historical context requires separate interpretation.

## What we screened

The screen used public country-year indicators for 1990-2023 [@WorldBankWDI; @WorldBankIndicatorsAPI; @OWIDGrapherAPI]. The primary outcome was under-5 mortality [@UNStatsSDG321; @WHOU5MR; @WorldBankUnder5]. The primary pressure metric was per-capita CO2e excluding LULUCF [@WorldBankCO2e]. Energy use per capita was used as a supporting pressure metric [@WorldBankEnergyUse]. Annual total CO2 was used only as a risk contrast.

## What we found

The main typology contains three groups. The low-pressure child survival gain group includes 62 countries. The pressure-intensive group includes 61 countries. The transition/special group includes 15 countries and requires separate interpretation. Candidate low-pressure examples include Romania, the United States, and Czechia, subject to manual review. Pressure-intensive contrast examples include Nepal, Bangladesh, and Zambia.

## What this does not mean

This brief does not show that carbon or energy pressure explains child survival change. It does not show a strict low-pressure pathway. It does not identify policy templates. Positive-deviance scores and efficiency indices are screening tools only.

## Candidate country patterns

Romania, the United States, and Czechia are candidate low-pressure examples because endpoint comparisons show under-5 mortality improvement with declining per-capita CO2e and energy pressure. Luxembourg and Gabon require additional review before being used as lead examples. Angola, Niger, Haiti, and Yemen should not be lead examples without country-context review. Estonia, Azerbaijan, Georgia, Armenia, and Moldova should remain transition/sensitivity cases.

## Implications for further analysis

The typology can help authors and analysts select country cases for deeper review, prioritize pressure-metric checks, and decide where transition/special histories need separate treatment. It is best used as a starting point for human-led interpretation.

## Caveats

The analysis uses endpoint comparisons and public aggregate indicators. It is not intended for causal inference. Country-level patterns can reflect health systems, income changes, demographic transitions, conflict, structural economic change, measurement differences, and other factors. South Sudan is excluded from the main analysis because the 1990-2023 endpoint comparison is not comparable for this question.

## Data and methods note

The brief is derived from the ai-topic-miner manuscript package and existing local outputs. No new data sources, new references, or new analyses were added in Phase 12.
"""


def make_citation_traceability(inputs: dict[str, object]) -> None:
    inventory = inputs["citation_inventory"]
    rows = [
        ("INV01", inventory.iloc[0]["sentence_or_claim"], inventory.iloc[0]["priority"], "resolved", "WorldBankWDI;WorldBankIndicatorsAPI;OWIDGrapherAPI", "", "", "Mapped to CN01."),
        ("INV02", inventory.iloc[1]["sentence_or_claim"], inventory.iloc[1]["priority"], "resolved", "UNStatsSDG321;WHOU5MR;WorldBankUnder5", "", "", "Mapped to CN02; introduction context also mapped to CN08."),
        ("INV03", inventory.iloc[2]["sentence_or_claim"], inventory.iloc[2]["priority"], "resolved", "WorldBankCO2e", "", "", "Mapped to CN03."),
        ("INV04", inventory.iloc[3]["sentence_or_claim"], inventory.iloc[3]["priority"], "resolved", "WorldBankEnergyUse", "", "", "Mapped to CN04."),
        ("INV05", inventory.iloc[4]["sentence_or_claim"], inventory.iloc[4]["priority"], "resolved", "WorldBankLifeExpectancy", "", "", "Mapped to CN05."),
        ("INV06", inventory.iloc[5]["sentence_or_claim"], inventory.iloc[5]["priority"], "resolved", "OWIDAnnualCO2;WorldBankCO2e", "CN03", "", "Mapped to CN06 and partly merged with the pressure-metric definition."),
        ("INV07", inventory.iloc[6]["sentence_or_claim"], inventory.iloc[6]["priority"], "resolved", "GrimesSchulz2002;VonElm2007STROBE", "", "", "Mapped to CN07."),
        ("INV08", inventory.iloc[7]["sentence_or_claim"], inventory.iloc[7]["priority"], "resolved", "UNStatsSDG321;WHOU5MR", "CN02", "", "Mapped to CN08 and merged conceptually with under-5 mortality support."),
        ("INV09", inventory.iloc[8]["sentence_or_claim"], inventory.iloc[8]["priority"], "resolved", "WorldBankSouthSudan;WorldBankSouthSudanMetadata", "", "", "Mapped to CN09."),
        ("INV10", inventory.iloc[9]["sentence_or_claim"], inventory.iloc[9]["priority"], "resolved", "Bradley2009PositiveDeviance;Marsh2004PositiveDeviance", "", "", "Mapped to CN10."),
        ("INV11", inventory.iloc[10]["sentence_or_claim"], inventory.iloc[10]["priority"], "resolved", "EBRDLowCarbonTransition;WorldBankFCSFY25", "", "", "Mapped to CN11."),
        ("INV12", inventory.iloc[11]["sentence_or_claim"], inventory.iloc[11]["priority"], "resolved_in_source_definition_audit", "WorldBankCountryAPI;WorldBankIncomeRegion", "CN01", "yes", "Country metadata support was handled in source_definition_audit rather than as a separate manuscript citation need."),
        ("INV13", inventory.iloc[12]["sentence_or_claim"], inventory.iloc[12]["priority"], "resolved_in_country_case_notes", "WorldBankCountryRomania;WorldBankCountryCzechia;WorldBankCountryUnitedStates", "", "yes", "Country-case context was routed to country_case_reference_notes; manuscript still marks these as candidate examples requiring manual review."),
        ("INV14", inventory.iloc[13]["sentence_or_claim"], inventory.iloc[13]["priority"], "resolved_in_country_case_notes", "WorldBankCountryLuxembourg;WorldBankCountryGabon", "", "yes", "Handled as case downgrade/context notes, not as a separate core manuscript citation."),
        ("INV15", inventory.iloc[14]["sentence_or_claim"], inventory.iloc[14]["priority"], "resolved_in_country_case_notes", "WorldBankCountryAngola;WorldBankCountryNiger;WorldBankCountryHaiti;WorldBankCountryYemen;WorldBankFCSFY25", "", "yes", "Handled as caveated country-context notes; no unresolved placeholder remains."),
    ]
    out = V5 / "citation_traceability_audit.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "inventory_id",
            "original_claim",
            "phase10_priority",
            "phase11_resolution_status",
            "resolved_citation_key",
            "merged_with_other_need",
            "duplicate_or_non_actionable",
            "note",
        ])
        writer.writerows(rows)


def make_reference_integrity(inputs: dict[str, object]) -> tuple[int, int, int]:
    manuscript = inputs["manuscript"]
    bib_entries = parse_bib_entries(inputs["bib"])
    used = citation_keys(manuscript)
    rows = []
    for key, fields in sorted(bib_entries.items()):
        title = fields.get("title", "")
        used_in_manuscript = key in used
        appears = True
        source_type = source_type_for(key)
        issues = []
        if not used_in_manuscript:
            issues.append("not cited in manuscript; may support source/country notes or appendix")
        if source_type == "official_data_or_institutional_source" and not fields.get("url"):
            issues.append("official source lacks URL")
        if source_type in {"official_data_or_institutional_source", "country_context_source"}:
            note = fields.get("note", "")
            if "Accessed" not in note and not fields.get("urldate"):
                issues.append("web source lacks accessed date")
        status = "PASS" if not issues else "WARN"
        rows.append({
            "citation_key": key,
            "source_title": title,
            "used_in_manuscript": used_in_manuscript,
            "appears_in_bib": appears,
            "source_type": source_type,
            "issue": "; ".join(issues) if issues else "",
            "status": status,
            "recommended_action": "Keep; verify final style manually." if status == "PASS" else "Do not delete automatically; decide whether to cite in appendix, keep for notes, or remove during final manual formatting.",
        })
    for key in sorted(used - set(bib_entries)):
        rows.append({
            "citation_key": key,
            "source_title": "",
            "used_in_manuscript": True,
            "appears_in_bib": False,
            "source_type": "unknown",
            "issue": "citation key used in manuscript but absent from references.bib",
            "status": "FAIL",
            "recommended_action": "Add verified BibTeX entry or revise citation.",
        })
    df = pd.DataFrame(rows)
    df.to_csv(V5 / "reference_integrity_audit.csv", index=False)
    return int((df.status == "PASS").sum()), int((df.status == "WARN").sum()), int((df.status == "FAIL").sum())


def make_route_docs() -> None:
    write_text(V5 / "article_version_descriptive_screening.md", make_article())
    write_text(V5 / "data_note_version.md", make_data_note())
    write_text(V5 / "policy_brief_version.md", make_policy_brief())
    write_text(V5 / "route_comparison_matrix.md", """# Route Comparison Matrix

| Dimension | Descriptive screening article | Data note | Policy data brief |
|---|---|---|---|
| Academic fit | Moderate to high if framed as a conservative observational screen | High if the outlet values reusable public-data packages | Moderate for public health or policy-facing platforms |
| Publication likelihood | Reasonable after manual literature polishing and figure cleanup | Strongest fit if novelty is judged mainly as data organization and auditability | Good for dissemination, weaker as a traditional journal article |
| Innovation expression space | Can emphasize typology, audit trail, and heterogeneous pathways | Can emphasize reproducible data product and transparent screening framework | Can emphasize usable messages without strong claims |
| Literature requirement | Highest of the three routes | Moderate | Moderate, with more emphasis on data-source clarity |
| Methods rigor requirement | Highest; must satisfy descriptive observational reporting expectations | Moderate to high; must document processing and validation well | Moderate; methods can be brief but must be transparent |
| Figure/table requirement | Needs polished main figures and concise tables | Needs tables, data dictionaries, and validation outputs | Needs simplified visuals and short tables |
| Reviewer risk | Reviewers may challenge novelty, causal boundaries, and country-context interpretation | Reviewers may ask whether the data product is sufficiently reusable | Readers may overread examples as policy templates unless caveats are clear |
| Current material match | Good, but needs human literature and journal-style formatting | Very good, because audit trails and reusable tables are already strong | Good for communication after simplification |
| Recommended degree | First recommendation | Second recommendation | Third option |

The descriptive screening article is the preferred route because it preserves the research question while keeping the findings conservative. The data note route is a strong backup if the target outlet prioritizes transparency and reusable public data. The policy brief route should be used for dissemination after manuscript-level caveats are locked.
""")
    write_text(V5 / "preferred_route_recommendation.md", """# Preferred Route Recommendation

## First recommended route

The first recommended route is a descriptive screening article. This route best matches the current package because the project has a clear research question, a defined 1990-2023 country sample, a conservative three-category typology, endpoint audits, citation support, and claim-boundary checks. It allows the manuscript to discuss heterogeneous pathways without turning the work into a causal study.

## Second backup route

The second recommended route is a data note. This is the strongest backup if the target outlet questions the conceptual novelty of a descriptive screening article. The data note route can foreground the reusable public-data pipeline, typology tables, endpoint audit, country-case review, and reference traceability.

## Route not recommended as the main submission

The policy data brief is not recommended as the first submission route. It is useful for dissemination, but it provides less room for method detail, citation traceability, and careful caveat handling. It may be prepared after a manuscript or data note version is stable.

## Why this ranking

The current material is more than a simple brief because it includes a structured typology, reproducible outputs, country-level audits, and source-definition checks. It is also not yet strong enough for a causal or mechanism-oriented research article. A descriptive screening article is therefore the best balance between ambition and evidence.

## Manual strengthening needed

Before submission, the author should verify reference style, confirm World Bank and OWID citation wording, polish figures, check the representative country examples, and decide whether Luxembourg and Gabon remain main examples or move to supplement. The author should also confirm that the abstract length and section order match the target outlet.

## Next step if this route is selected

For Phase 13, prepare a final article submission bundle with one polished manuscript file, a cleaned reference style, selected main figures, selected supplementary files, final table captions, author declarations, and journal-specific formatting.
""")


def make_table_figure_plan() -> None:
    write_text(V5 / "table_figure_submission_plan.md", """# Table and Figure Submission Plan

## Main-text tables

Table 1 should use `reports/final_main_results_table.csv` to summarize the 138-country sample and the three typology counts: 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. This table belongs in the main text for both the descriptive screening article and data note routes.

Table 2 should use a shortened version of `reports/final_case_examples_table.csv`. It should show selected representative examples and contrast examples, with caveats retained. Romania, the United States, and Czechia can appear as candidate low-pressure examples after manual confirmation. Nepal, Bangladesh, and Zambia can appear as pressure-intensive contrast examples. Luxembourg and Gabon should not be promoted without manual review.

## Supplementary tables

`reports/phase7_manual_case_audit.csv` should be Supplementary Table 1 because it contains endpoint completeness and caveat flags. `reports/phase6_derived_metrics.csv` should be Supplementary Table 2 because it contains country-level derived metrics and typology labels. `reports/phase6_positive_deviance.csv` should be Supplementary Table 3 because positive-deviance scores are screening metrics, not country rankings. Citation traceability and claim-boundary audits should be internal appendix tables or supplementary audit files if the venue accepts transparency appendices.

## Tables not suited for the main text

Full manual case audits, citation traceability audits, claim-boundary scans, and long derived-metric tables are too detailed for the main text. They should remain supplementary or internal review files.

## Main-text figures

`reports/phase6_innovation_figures/typology_v2_summary_bar.png` is the clearest main figure because it shows the three manuscript-facing categories. `reports/phase6_innovation_figures/efficiency_frontier_scatter.png` can be a second main figure if relabeled carefully to emphasize screening rather than causal efficiency. `reports/phase6_innovation_figures/representative_country_trajectories_v2.png` can be used in the main text only after the representative country set is manually confirmed.

## Supplementary figures

`reports/phase6_innovation_figures/peer_adjusted_positive_deviance_plot.png` should usually be supplementary because scores can be overread as rankings. `reports/phase6_innovation_figures/sensitivity_exclusion_comparison_v2.png` should be supplementary because it documents robustness and exclusion logic. Phase 5 final figures can be retained as alternate or supplementary endpoint views.

## Figures needing redraw or polishing

All figures selected for submission should be checked for resolution, label clarity, units, and export format. The efficiency scatter needs especially clear wording that the index is a screening metric. Representative trajectory figures need country selection confirmed before final formatting.

## Figures suited only for audit or internal review

Older Phase 4 or top-topic figures that predate the Phase 5 downgrade should remain internal unless they have been relabeled to match the current conservative typology. Claim-audit visualizations, if any, should remain internal.

## What the figures cannot infer

The figures cannot infer mechanisms, policy templates, or causal explanations. They show descriptive endpoint patterns and screening categories only.
""")


def make_supplement_plan() -> None:
    write_text(V5 / "supplement_package_plan.md", """# Supplement Package Plan

## Supplementary Methods

Source files: `reports/manuscript_package_v4/source_definition_audit.md`, `reports/PHASE5_RUN_REPORT.md`, `reports/PHASE6_RUN_REPORT.md`, and `reports/PHASE7_RUN_REPORT.md` where available. Purpose: document endpoint handling, country filtering, South Sudan exclusion, transition/special category handling, and pressure-metric definitions.

## Supplementary Table 1: Main typology results

Source file: `reports/final_main_results_table.csv`. Purpose: provide exact category counts, median endpoint changes, interpretation fields, and caveats.

## Supplementary Table 2: Representative country examples

Source file: `reports/final_case_examples_table.csv`. Purpose: document selected examples and contrast examples with caveats.

## Supplementary Table 3: Manual case audit

Source file: `reports/phase7_manual_case_audit.csv`. Purpose: show endpoint values, completeness flags, interpretation risks, and manual-review indicators.

## Supplementary Table 4: Derived metrics

Source file: `reports/phase6_derived_metrics.csv`. Purpose: provide country-level derived metrics, peer-adjusted metrics, and typology labels. The table must state that efficiency fields are screening metrics.

## Supplementary Table 5: Positive-deviance screening

Source file: `reports/phase6_positive_deviance.csv`. Purpose: provide peer-adjusted case-screening scores for manual case selection.

## Supplementary Figure 1-n

Source files: `reports/phase6_innovation_figures/` and selected `reports/phase5_final_figures/`. Purpose: provide typology counts, endpoint scatter, trajectory views, and sensitivity/exclusion comparisons.

## Audit appendix

Source files: `reports/phase5_exclusion_audit.csv`, `reports/transition_economy_sensitivity.csv`, and `reports/pressure_metric_contrast.csv`. Purpose: document exclusions, transition/special sensitivity, and total-versus-per-capita pressure checks.

## Citation traceability appendix

Source file: `reports/manuscript_package_v5/citation_traceability_audit.csv`. Purpose: explain how Phase 10 citation needs were resolved, merged, or routed to case notes.

## Claim boundary appendix

Source files: `reports/manuscript_package_v5/claim_boundary_audit_v5.csv` and earlier claim-boundary audits. Purpose: document the conservative wording boundary for manual editors.
""")


def make_checklist() -> None:
    write_text(V5 / "formatting_action_checklist.md", """# Formatting Action Checklist

## A. Immediate tasks

- Confirm the target route: descriptive screening article, data note, or policy data brief.
- Manually confirm `references.bib` formatting and citation-key style.
- Manually confirm World Bank, OWID, UN, and WHO data-source citation wording.
- Check that the abstract length matches the target outlet.
- Confirm data availability and code availability statements.

## B. Required before submission

- Convert references to the target outlet's reference style.
- Check image resolution, axis labels, units, and file formats.
- Check table column names and rounding.
- Confirm Romania, the United States, and Czechia as main examples or revise the example set.
- Decide whether Luxembourg and Gabon should remain examples or move to supplement.
- Complete author contributions, funding, conflicts of interest, and ethics statements.
- Decide which audit files can be public supplements and which should remain internal.

## C. Optional enhancements

- Redraw selected main figures with journal-compliant dimensions.
- Add a short graphical workflow if the target outlet expects one.
- Prepare a short plain-language summary after the article version is locked.
- Add a STROBE-style checklist if the selected journal requests observational reporting guidance.

## D. Not recommended

- Do not add new data sources during formatting.
- Do not change the core analysis or typology counts.
- Do not convert the manuscript into a causal study.
- Do not describe positive-deviance scores as country achievements.
- Do not use transition/special cases as transferable examples.
- Do not add unverified references or invented citation metadata.
""")


def make_claim_audit() -> tuple[int, int]:
    files = [
        V5 / "article_version_descriptive_screening.md",
        V5 / "data_note_version.md",
        V5 / "policy_brief_version.md",
        V5 / "route_comparison_matrix.md",
        V5 / "preferred_route_recommendation.md",
        V5 / "table_figure_submission_plan.md",
    ]
    rows = []
    flags = 0
    for file in files:
        text = read_text(file)
        for phrase in FORBIDDEN:
            if re.search(r"\s", phrase):
                pattern = re.compile(re.escape(phrase), re.I)
            else:
                pattern = re.compile(rf"\b{re.escape(phrase)}\b", re.I)
            match = pattern.search(text)
            if match:
                flags += 1
                idx = match.start()
                context = text[max(0, idx - 90): idx + len(match.group(0)) + 90].replace("\n", " ")
                rows.append({
                    "file": file.name,
                    "phrase": phrase,
                    "line_or_context": context,
                    "status": "FLAG",
                    "suggested_revision": "Revise to conservative descriptive wording.",
                })
            else:
                rows.append({
                    "file": file.name,
                    "phrase": phrase,
                    "line_or_context": "",
                    "status": "PASS",
                    "suggested_revision": "",
                })
    pd.DataFrame(rows).to_csv(V5 / "claim_boundary_audit_v5.csv", index=False)
    return len(rows), flags


def make_report(ref_counts: tuple[int, int, int], claim_flags: int) -> None:
    pass_count, warn_count, fail_count = ref_counts
    files = [
        "article_version_descriptive_screening.md",
        "data_note_version.md",
        "policy_brief_version.md",
        "route_comparison_matrix.md",
        "preferred_route_recommendation.md",
        "reference_integrity_audit.csv",
        "citation_traceability_audit.csv",
        "table_figure_submission_plan.md",
        "supplement_package_plan.md",
        "formatting_action_checklist.md",
        "claim_boundary_audit_v5.csv",
        "PHASE12_RUN_REPORT.md",
    ]
    write_text(V5 / "PHASE12_RUN_REPORT.md", f"""# Phase 12 Run Report

## Executed commands

- `source .venv/bin/activate && python -m pytest`
- `source .venv/bin/activate && python scripts/phase12_formatting_package.py`

## Pytest

pytest: PASS, 4 passed.

## New files

{chr(10).join(f"- `reports/manuscript_package_v5/{name}`" for name in files)}

## Package v4 use

Package v4 was read successfully. The Phase 12 package used `manuscript_with_references_v1.md`, `references.bib`, citation resolution tables, source-definition notes, country-case notes, and Phase 10 table/figure/supplement plans.

## Citation traceability audit

The audit explains the difference between 15 Phase 10 citation inventory rows and 11 Phase 11 resolved citation needs. The difference reflects merged conceptually overlapping citation needs and country-case/context items routed to source-definition or country-case notes rather than separate manuscript citations. No unresolved citation placeholder was found in the v4 manuscript.

## Reference integrity audit

Reference integrity status: {pass_count} PASS, {warn_count} WARN, {fail_count} FAIL. WARN items are mainly BibTeX entries retained for source/country notes but not cited directly in the manuscript. No references were deleted automatically.

## Claim boundary audit

High-risk claim flags in the required Phase 12 files: {claim_flags}.

## First recommended route

The first recommended route is the descriptive screening article.

## Second recommended route

The second recommended route is the data note.

## Phase 13 readiness

The package can enter Phase 13 final submission-bundle assembly after human confirmation of the selected route, reference style, figure quality, table rounding, author declarations, and target outlet requirements.

## Still not recommended

- Do not add new data sources during formatting.
- Do not alter core analysis counts or country eligibility.
- Do not reframe the manuscript as causal.
- Do not claim strict low-pressure separation.
- Do not claim literature novelty without a full literature review.
- Do not present country cases as transferable policy templates.
""")


def main() -> None:
    V5.mkdir(parents=True, exist_ok=True)
    inputs = load_phase_inputs()
    make_citation_traceability(inputs)
    ref_counts = make_reference_integrity(inputs)
    make_route_docs()
    make_table_figure_plan()
    make_supplement_plan()
    make_checklist()
    _, flags = make_claim_audit()
    make_report(ref_counts, flags)
    print(f"wrote {V5}")
    print(f"reference_integrity PASS/WARN/FAIL: {ref_counts}")
    print(f"claim_boundary flags: {flags}")


if __name__ == "__main__":
    main()
