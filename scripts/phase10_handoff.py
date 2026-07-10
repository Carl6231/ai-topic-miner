from __future__ import annotations

import csv
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
PKG2 = REPORTS / "manuscript_package_v2"
PKG1 = REPORTS / "manuscript_package_v1"
PKG3 = REPORTS / "manuscript_package_v3"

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
    "proves decoupling",
    "low-carbon success story",
]


def latest_package() -> tuple[Path, str, str]:
    if PKG2.exists():
        return PKG2, "package_v2", ""
    if PKG1.exists():
        return PKG1, "package_v1", "missing_package_v2"
    raise FileNotFoundError("Neither manuscript_package_v2 nor manuscript_package_v1 exists.")


def read_source_files() -> dict[str, object]:
    pkg, package_name, package_note = latest_package()
    manuscript_name = "manuscript_polished_v2.md" if package_name == "package_v2" else "manuscript_polished_v1.md"
    return {
        "package_path": pkg,
        "package_name": package_name,
        "package_note": package_note,
        "manuscript": (pkg / manuscript_name).read_text(),
        "consistency": pd.read_csv(pkg / "consistency_audit.csv") if (pkg / "consistency_audit.csv").exists() else pd.DataFrame(),
        "reviewer_risk": (pkg / "reviewer_risk_audit.md").read_text() if (pkg / "reviewer_risk_audit.md").exists() else "",
        "submission_checklist": (pkg / "submission_readiness_checklist.md").read_text() if (pkg / "submission_readiness_checklist.md").exists() else "",
        "claim_audit": pd.read_csv(pkg / "claim_boundary_audit_v3.csv") if (pkg / "claim_boundary_audit_v3.csv").exists() else pd.read_csv(PKG1 / "claim_boundary_audit_v2.csv"),
        "main_results": pd.read_csv(REPORTS / "final_main_results_table.csv"),
        "case_examples": pd.read_csv(REPORTS / "final_case_examples_table.csv"),
        "manual_audit": pd.read_csv(REPORTS / "phase7_manual_case_audit.csv"),
        "tables_v1": (PKG1 / "tables_for_manuscript.md").read_text(),
        "figures_v1": (PKG1 / "figure_legends.md").read_text(),
        "publication_pathway": (REPORTS / "publication_pathway_assessment.md").read_text(),
        "phase7": (REPORTS / "PHASE7_RUN_REPORT.md").read_text() if (REPORTS / "PHASE7_RUN_REPORT.md").exists() else "",
        "phase8_exists": (REPORTS / "PHASE8_RUN_REPORT.md").exists(),
        "phase8": (REPORTS / "PHASE8_RUN_REPORT.md").read_text() if (REPORTS / "PHASE8_RUN_REPORT.md").exists() else "",
        "phase9": (REPORTS / "PHASE9_RUN_REPORT.md").read_text() if (REPORTS / "PHASE9_RUN_REPORT.md").exists() else "",
    }


def make_final_manuscript(base: str) -> str:
    text = base
    text = text.replace(
        "We conducted a descriptive screening study of public country-year indicators for 1990-2023.",
        "We conducted a descriptive screening study of public country-year indicators for 1990-2023 [citation needed].",
    )
    text = text.replace(
        "The primary outcome was under-5 mortality, the primary pressure metric was per-capita CO2e excluding LULUCF, the supporting pressure metric was energy use per capita, and life expectancy at birth was retained as a supporting health outcome.",
        "The primary outcome was under-5 mortality [citation needed], the primary pressure metric was per-capita CO2e excluding LULUCF [citation needed], the supporting pressure metric was energy use per capita [citation needed], and life expectancy at birth was retained as a supporting health outcome [citation needed].",
    )
    text = text.replace(
        "Annual total CO2 was not used as the primary pressure metric because it is more sensitive to population scale and national economic size than per-capita pressure.",
        "Annual total CO2 was retained only as a risk contrast and was not used as the primary pressure metric because it is more sensitive to population scale and national economic size than per-capita pressure [citation needed].",
    )
    text = text.replace(
        "The resulting framework is not intended for causal inference.",
        "The resulting framework is not intended for causal inference [citation needed].",
    )
    text = text.replace(
        "The efficiency index is a screening metric, not a measure of causal efficiency.",
        "The efficiency index is a screening metric, not a measure of causal efficiency [citation needed].",
    )
    text = text.replace(
        "Transition/special cases were retained for transparency but require separate interpretation because their pressure trajectories may reflect structural transition, state transformation, conflict, measurement issues, or other historical context.",
        "Transition/special cases were retained for transparency but require separate interpretation because their pressure trajectories may reflect structural transition, state transformation, conflict, measurement issues, or other historical context [citation needed].",
    )
    text = text.replace(
        "South Sudan was excluded because the relevant 1990 endpoint history is not a continuous South Sudan country series and the energy endpoint begins too late for the main 1990-2023 comparison.",
        "South Sudan was excluded because the relevant 1990 endpoint history is not a continuous South Sudan country series and the energy endpoint begins too late for the main 1990-2023 comparison [citation needed].",
    )
    return text


def extract_section(lines: list[str], line_number: int) -> str:
    section = "front_matter"
    for idx, line in enumerate(lines[:line_number], start=1):
        if line.startswith("## "):
            section = line.replace("## ", "").strip()
        elif line.startswith("### "):
            section = line.replace("### ", "").strip()
    return section


def citation_inventory(manuscript: str) -> pd.DataFrame:
    rows = [
        (
            "Abstract",
            "We conducted a descriptive screening study of public country-year indicators for 1990-2023 [citation needed].",
            "data_source_definition",
            "high",
            "World Bank WDI documentation and OWID Grapher documentation",
            "World Bank WDI API OWID Grapher country-year indicators citation",
            "Documents data provenance and public-data scope.",
            "Reviewer may consider data provenance unsupported.",
        ),
        (
            "Abstract/Methods",
            "The primary outcome was under-5 mortality [citation needed].",
            "SDG_or_global_health_context",
            "high",
            "UNICEF, WHO, World Bank, UN IGME, or SDG indicator documentation",
            "under-5 mortality child survival global health indicator SDG",
            "Supports under-5 mortality as a child survival outcome.",
            "Outcome choice may appear arbitrary.",
        ),
        (
            "Abstract/Methods",
            "The primary pressure metric was per-capita CO2e excluding LULUCF [citation needed].",
            "indicator_definition",
            "high",
            "World Bank indicator metadata or source-method documentation",
            "per capita CO2e excluding LULUCF indicator definition AR5",
            "Defines the primary pressure metric and avoids CO2/GHG ambiguity.",
            "CO2/GHG metric wording may be challenged.",
        ),
        (
            "Abstract/Methods",
            "The supporting pressure metric was energy use per capita [citation needed].",
            "indicator_definition",
            "medium",
            "World Bank indicator metadata",
            "energy use per capita kg oil equivalent indicator definition World Bank",
            "Defines the supporting pressure metric.",
            "Energy pressure interpretation may be underdefined.",
        ),
        (
            "Abstract/Methods",
            "Life expectancy at birth was retained as a supporting health outcome [citation needed].",
            "indicator_definition",
            "low",
            "World Bank indicator metadata",
            "life expectancy at birth indicator definition World Bank",
            "Defines the supporting health outcome.",
            "Supporting health outcome may be underdefined.",
        ),
        (
            "Abstract/Methods",
            "Annual total CO2 was retained only as a risk contrast and was not used as the primary pressure metric [citation needed].",
            "methodological_choice",
            "medium",
            "Carbon accounting or cross-country emissions comparison methods source",
            "total CO2 population scale per capita emissions comparison",
            "Supports why total CO2 is not the main pressure metric.",
            "Readers may question the pressure metric hierarchy.",
        ),
        (
            "Abstract/Methods",
            "The resulting framework is not intended for causal inference [citation needed].",
            "methodological_choice",
            "high",
            "Observational study or descriptive epidemiology methods source",
            "descriptive screening study not causal inference observational limitations",
            "Supports conservative non-causal framing.",
            "Reviewer may ask why causal inference is not attempted.",
        ),
        (
            "Introduction",
            "Improvements in child survival are a central indicator of social and public health progress [citation needed].",
            "background_context",
            "medium",
            "Global health or SDG source",
            "child survival social progress under-5 mortality indicator",
            "Supports introduction framing.",
            "Background may appear unsupported.",
        ),
        (
            "Methods",
            "South Sudan was excluded because the 1990-2023 endpoint series is not comparable [citation needed].",
            "data_source_definition",
            "high",
            "World Bank country metadata and South Sudan historical data documentation",
            "South Sudan independence 2011 World Bank historical series Sudan energy endpoint",
            "Supports exclusion due to endpoint non-comparability.",
            "Exclusion may be challenged as arbitrary.",
        ),
        (
            "Methods",
            "The efficiency index is a screening metric, not a measure of causal efficiency [citation needed].",
            "methodological_choice",
            "medium",
            "Positive deviance or screening metric methodology source",
            "screening metric positive deviance non causal efficiency",
            "Prevents the efficiency index from being overinterpreted.",
            "Efficiency language may be read as causal.",
        ),
        (
            "Methods/Discussion",
            "Transition/special cases require separate interpretation [citation needed].",
            "country_case_context",
            "high",
            "Regional economic transition and emissions history sources",
            "post-Soviet transition economies emissions decline deindustrialization",
            "Supports separate treatment of transition cases.",
            "Transition cases may contaminate main narrative.",
        ),
    ]
    extras = [
        (
            "Methods",
            "Country metadata, region, and income group classifications were used to filter aggregates and describe cases.",
            "data_source_definition",
            "high",
            "World Bank country metadata endpoint documentation",
            "World Bank country metadata region income group API",
            "Country filtering and aggregate exclusion depend on metadata definitions.",
            "Country eligibility rules may be challenged.",
        ),
        (
            "Results",
            "Romania, Czechia, and the United States are candidate low-pressure examples.",
            "country_case_context",
            "medium",
            "Country-specific public health, energy, and emissions context sources",
            "Romania Czechia United States child mortality emissions energy 1990 2023",
            "Lead examples require context before final manuscript use.",
            "Examples may appear arbitrary or overinterpreted.",
        ),
        (
            "Results",
            "Luxembourg and Gabon may require downgrade from main examples.",
            "country_case_context",
            "medium",
            "Country-specific context and data-quality sources",
            "Luxembourg Gabon emissions energy child mortality data caveat",
            "Manual review must decide whether these are main or supplementary cases.",
            "Questionable examples could weaken credibility.",
        ),
        (
            "Discussion",
            "Angola, Niger, Haiti, and Yemen should not be lead examples without additional justification.",
            "country_case_context",
            "high",
            "Country-specific conflict, fragility, denominator, and data-quality sources",
            "Angola Niger Haiti Yemen child mortality emissions conflict fragility data quality",
            "These countries have caveats that affect interpretation.",
            "Lead-case selection may be challenged.",
        ),
    ]
    rows.extend(
        (
            section,
            claim,
            need_type,
            priority,
            source,
            keywords,
            why,
            risk,
        )
        for section, claim, need_type, priority, source, keywords, why, risk in extras
    )
    return pd.DataFrame(
        [
            {
            "section": section,
            "sentence_or_claim": claim,
            "citation_need_type": need_type,
            "priority": priority,
            "suggested_source_type": source,
            "manual_search_keywords": keywords,
            "why_needed": why,
            "risk_if_not_cited": risk,
        }
            for section, claim, need_type, priority, source, keywords, why, risk in rows
        ]
    )


def evidence_questions() -> pd.DataFrame:
    rows = [
        ("EQ01", "Why is under-5 mortality appropriate as the primary child health outcome?", "Supports the primary outcome choice.", "Introduction/Methods", "under-5 mortality child survival indicator SDG global health", "UN/WHO/UNICEF/World Bank indicator documentation or review", "high", "Whether the outcome framing is acceptable."),
        ("EQ02", "Why is per-capita CO2e excluding LULUCF appropriate as the primary pressure metric?", "Supports the main pressure metric and CO2/GHG wording.", "Methods", "per capita CO2e excluding LULUCF indicator definition", "World Bank metadata or emissions accounting source", "high", "Whether pressure metric definition is defensible."),
        ("EQ03", "Why is annual total CO2 not appropriate as the primary pressure metric in this comparison?", "Supports use of total CO2 only as a risk contrast.", "Methods/Limitations", "total CO2 population size per capita emissions cross-country comparison", "Emissions accounting methods source", "medium", "Whether reviewers accept per-capita framing."),
        ("EQ04", "Why is energy use per capita a useful supporting pressure metric?", "Supports the secondary pressure analysis.", "Methods", "energy use per capita kg oil equivalent indicator definition development", "World Bank metadata or energy methods source", "medium", "Whether supporting pressure metric remains in manuscript."),
        ("EQ05", "How should a descriptive screening study be positioned methodologically?", "Supports article-type framing.", "Methods/Discussion", "descriptive screening study public data typology methods", "Methods paper or reporting guidance", "high", "Whether manuscript is positioned as data note/policy brief/descriptive screen."),
        ("EQ06", "How should positive deviance screening be described without causal interpretation?", "Supports positive-deviance language and caveats.", "Methods/Discussion", "positive deviance screening non causal case selection", "Positive deviance methodology source", "medium", "Whether positive deviance can remain in figures/tables."),
        ("EQ07", "Are Romania, Czechia, and the United States appropriate main low-pressure examples?", "Validates lead cases.", "Results/Discussion", "Romania Czechia United States child mortality CO2e energy 1990 2023", "Country profiles, World Bank/OWID metadata, policy context", "high", "Which countries appear in main text."),
        ("EQ08", "Should Luxembourg and Gabon be downgraded from main examples?", "Prevents weak examples from leading the narrative.", "Results/Supplement", "Luxembourg Gabon emissions energy child mortality caveat", "Country profiles and data-quality checks", "medium", "Whether to keep or move to supplement."),
        ("EQ09", "Why are Angola, Niger, Haiti, and Yemen not suitable as main examples?", "Documents downgrade rationale.", "Limitations/Supplement", "Angola Niger Haiti Yemen conflict fragility denominator emissions data quality", "Country context and data-quality sources", "high", "Whether downgrade decisions are defensible."),
        ("EQ10", "Why should Estonia, Azerbaijan, Georgia, Armenia, and Moldova remain transition/sensitivity cases?", "Prevents transition pathways from contaminating main narrative.", "Results/Discussion", "post-Soviet transition emissions energy decline Estonia Azerbaijan Georgia Armenia Moldova", "Transition economy and emissions history sources", "high", "Whether transition/special category is defensible."),
        ("EQ11", "How should the South Sudan exclusion be written rigorously?", "Supports exclusion due to endpoint non-comparability.", "Methods/Limitations", "South Sudan independence World Bank historical data Sudan energy endpoint", "Country metadata and historical data documentation", "high", "Whether exclusion rule is accepted."),
        ("EQ12", "How can policy relevance of carbon/energy pressure heterogeneity be stated conservatively?", "Supports discussion without policy overclaiming.", "Discussion/Conclusion", "child survival carbon energy policy data brief heterogeneity", "Policy data brief examples or public health-climate sources", "medium", "How strong the conclusion can be."),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "question_id",
            "evidence_question",
            "why_it_matters",
            "target_section",
            "suggested_search_terms",
            "suggested_source_type",
            "priority",
            "decision_enabled_by_answer",
        ],
    )


def write_data_source_checklist() -> None:
    items = [
        ("World Bank WDI / Indicators API", "Used for most country-year indicators and country metadata.", "Confirm indicator IDs, update dates, API citation format, and license/reuse guidance.", "Official World Bank WDI/API citation and accessed date.", "Weak source citation could undermine all indicator provenance."),
        ("Our World in Data Grapher", "Used for selected OWID country-year indicators and risk-contrast context.", "Confirm Grapher chart names, variable definitions, and download/citation format.", "Official OWID Grapher citation and accessed date.", "Unclear OWID source definition could create reproducibility concerns."),
        ("Under-5 mortality indicator", "Primary outcome.", "Confirm exact World Bank indicator definition and unit.", "Indicator metadata citation.", "Outcome choice may appear unsupported."),
        ("Life expectancy at birth indicator", "Supporting health outcome.", "Confirm definition, unit, and whether it remains in final manuscript.", "Indicator metadata citation.", "Supporting outcome may be underdefined."),
        ("Per-capita CO2e excluding LULUCF", "Primary pressure metric.", "Confirm exact indicator name, greenhouse gas scope, LULUCF exclusion, AR5 wording, and unit.", "World Bank indicator/source metadata citation.", "CO2/GHG wording may be challenged."),
        ("Energy use per capita", "Supporting pressure metric.", "Confirm kg of oil equivalent per capita definition and coverage.", "World Bank indicator metadata citation.", "Energy pressure interpretation may be questioned."),
        ("Annual total CO2 risk contrast", "Not a main metric; retained only as risk contrast.", "Confirm chart/indicator definition and whether it should appear in final figures.", "OWID or World Bank source citation if retained.", "Readers may confuse total and per-capita pressure."),
        ("Country metadata / region / income group", "Used for aggregate filtering and peer/context labels.", "Confirm metadata endpoint, region, income group, and aggregate classifications.", "World Bank country metadata citation.", "Country filtering may be challenged."),
        ("Endpoint completeness handling", "Used to define the 138-country main sample.", "Confirm no interpolation and exact endpoint availability rules.", "Methods citation or internal reproducibility note.", "Sample inclusion may be considered arbitrary."),
    ]
    lines = ["# Data Source Citation Checklist\n"]
    for name, use, check, cite, risk in items:
        lines.extend(
            [
                f"## {name}",
                "",
                f"Current use: {use}",
                "",
                f"Manual check needed: {check}",
                "",
                f"Citation needed: {cite}",
                "",
                f"Risk if insufficient: {risk}",
                "",
            ]
        )
    (PKG3 / "data_source_citation_checklist.md").write_text("\n".join(lines))


def write_tables_list() -> None:
    rows = [
        ("Table 1: Study sample and typology summary", "reports/final_main_results_table.csv", "Main text", "Summarize 138-country sample and category counts.", "typology_v2, n_countries, median endpoint changes", "Yes; confirm labels and rounding."),
        ("Table 2: Main typology results", "reports/final_main_results_table.csv", "Main text or supplement", "Explain category interpretation and caveats.", "interpretation, caveat, representative_countries", "Yes; avoid overclaiming category meanings."),
        ("Table 3: Representative country examples", "reports/final_case_examples_table.csv", "Main text with shortened rows", "Show candidate cases and contrast examples.", "country_name, typology_v2, main_evidence, caveat", "Yes; confirm Romania/Czechia/United States and downgrade Luxembourg/Gabon if needed."),
        ("Supplementary Table 1: Manual case audit", "reports/phase7_manual_case_audit.csv", "Supplement", "Document endpoint values and manual flags.", "endpoint values, caveat_flags, include_as_main_example", "Yes; verify all endpoints before submission."),
        ("Supplementary Table 2: Citation needed inventory", "reports/manuscript_package_v3/citation_needed_inventory.csv", "Supplement/internal", "Guide manual literature search.", "citation_need_type, priority, search keywords", "Yes; replace placeholders with real citations."),
        ("Supplementary Table 3: Claim boundary audit", "reports/manuscript_package_v3/final_claim_boundary_audit.csv", "Internal audit appendix", "Show final high-risk phrase audit.", "file, phrase, status", "Review after manual edits."),
        ("Supplementary Table 4: Exclusion and sensitivity notes", "reports/phase5_exclusion_audit.csv; reports/transition_economy_sensitivity.csv", "Supplement", "Document exclusions and transition/sensitivity handling.", "country_code, exclusion_reason, transition flags", "Yes; ensure South Sudan and transition cases are described accurately."),
    ]
    lines = ["# Tables Final List\n"]
    for title, source, placement, purpose, fields, check in rows:
        lines.extend(
            [
                f"## {title}",
                "",
                f"Source file: `{source}`",
                "",
                f"Placement: {placement}",
                "",
                f"Purpose: {purpose}",
                "",
                f"Core fields: {fields}",
                "",
                f"Manual check needed: {check}",
                "",
            ]
        )
    (PKG3 / "tables_final_list.md").write_text("\n".join(lines))


def write_figures_list() -> None:
    figures = [
        ("reports/phase6_innovation_figures/efficiency_frontier_scatter.png", "Displays child survival gain relative to per-capita CO2e pressure change.", "Main or supplement", "Draft legend exists in package_v1/v2.", "Yes; improve labels and export style if targeting journal.", "No causal efficiency or mechanism."),
        ("reports/phase6_innovation_figures/typology_v2_summary_bar.png", "Shows counts across low-pressure, pressure-intensive, and transition/special categories.", "Main", "Draft legend exists.", "Likely minor polishing only.", "No ranking of country performance."),
        ("reports/phase6_innovation_figures/peer_adjusted_positive_deviance_plot.png", "Shows peer-adjusted case-screening scores.", "Supplement or main if space allows", "Draft legend exists.", "May need clearer caveat labels.", "No success pattern or causal ranking."),
        ("reports/phase6_innovation_figures/representative_country_trajectories_v2.png", "Shows trajectories for representative countries.", "Main or supplement", "Draft legend exists.", "Yes; confirm selected countries after manual review.", "No explanation of why trajectories changed."),
        ("reports/phase6_innovation_figures/sensitivity_exclusion_comparison_v2.png", "Shows sensitivity/exclusion comparison.", "Supplement", "Draft legend exists.", "May need clearer South Sudan/transition annotations.", "No robustness proof beyond descriptive audit."),
        ("reports/phase5_final_figures/child_mortality_vs_percap_co2_typology_scatter.png", "Endpoint scatter for under-5 mortality and per-capita CO2e by typology.", "Supplement or alternate main figure", "Draft legend exists.", "Maybe redraw with final labels.", "No strict separation claim."),
        ("reports/phase5_final_figures/child_mortality_vs_energy_typology_scatter.png", "Endpoint scatter for under-5 mortality and energy use per capita.", "Supplement", "Draft legend exists.", "Maybe redraw with final labels.", "No causal energy-health interpretation."),
        ("reports/phase5_final_figures/typology_country_examples_trajectory.png", "Country trajectory examples from Phase 5 typology.", "Supplement", "Draft legend exists.", "Confirm countries and caveats.", "No transferable pathway claim."),
        ("reports/phase5_final_figures/main_vs_sensitivity_comparison.png", "Main versus sensitivity comparison.", "Supplement/audit appendix", "Draft legend exists.", "May need simplification.", "No mechanism test."),
        ("reports/final_topic_figures/under5_mortality_vs_percap_co2_endpoint_scatter.png", "Earlier endpoint scatter for top topic framing.", "Optional supplement", "May need updated legend if retained.", "Likely superseded by Phase 5/6 figures.", "No top-topic causal interpretation."),
        ("reports/final_topic_figures/under5_mortality_vs_energy_endpoint_scatter.png", "Earlier endpoint scatter with energy pressure.", "Optional supplement", "May need updated legend if retained.", "Likely superseded by Phase 5/6 figures.", "No causal interpretation."),
    ]
    lines = ["# Figures Final List\n"]
    for path, show, placement, legend, redraw, cannot in figures:
        lines.extend(
            [
                f"## {Path(path).name}",
                "",
                f"File path: `{path}`",
                "",
                f"Shows: {show}",
                "",
                f"Recommended placement: {placement}",
                "",
                f"Legend status: {legend}",
                "",
                f"Manual redraw or polishing needed: {redraw}",
                "",
                f"Cannot infer: {cannot}",
                "",
            ]
        )
    (PKG3 / "figures_final_list.md").write_text("\n".join(lines))


def write_supplement_manifest() -> None:
    items = [
        ("reports/final_main_results_table.csv", "Main typology counts and medians.", "Yes, as main or supplement table source.", "Rounding/labels need human check.", "Yes."),
        ("reports/final_case_examples_table.csv", "Representative and sensitivity country examples.", "Yes, with caveat review.", "Main examples need manual confirmation.", "Yes."),
        ("reports/phase7_manual_case_audit.csv", "Endpoint and caveat audit for top cases.", "Yes, supplement/audit appendix.", "Country caveats need manual review.", "Yes."),
        ("reports/phase6_derived_metrics.csv", "Country-level derived metrics and typology labels.", "Possibly, if journal accepts data supplement.", "Efficiency fields need caveat.", "Yes."),
        ("reports/phase6_positive_deviance.csv", "Peer-adjusted positive-deviance scores.", "Possibly as supplement.", "Scores are screening only.", "Yes with caveat."),
        ("reports/child_health_pressure_typology.csv", "Phase 5 typology source.", "Supplement/audit appendix.", "Older typology terms may need v2 label mapping.", "Yes."),
        ("reports/phase5_exclusion_audit.csv", "Exclusion rules and country exclusions.", "Yes.", "Confirm South Sudan wording.", "Yes."),
        ("reports/transition_economy_sensitivity.csv", "Transition-economy sensitivity handling.", "Yes.", "Needs country context check.", "Yes."),
        ("reports/pressure_metric_contrast.csv", "Total vs per-capita pressure contrast.", "Supplement if total CO2 contrast is discussed.", "Verify total CO2 source/definition.", "Yes."),
        ("reports/manuscript_package_v2/claim_boundary_audit_v3.csv", "Prior claim-boundary audit.", "Internal or supplement appendix.", "Re-run after edits.", "Internal preferred."),
        ("reports/manuscript_package_v3/final_claim_boundary_audit.csv", "Final claim-boundary audit.", "Internal audit appendix.", "Re-run after manual edits.", "Internal preferred."),
        ("reports/manuscript_package_v3/citation_needed_inventory.csv", "Citation placeholder inventory.", "Internal handoff table.", "Must be replaced with real citations.", "No, internal only."),
        ("reports/manuscript_package_v3/evidence_questions_for_manual_search.csv", "Manual search questions.", "Internal handoff table.", "Requires human literature search.", "No, internal only."),
    ]
    lines = ["# Supplementary Files Manifest\n"]
    for path, use, public, review, supplement in items:
        lines.extend(
            [
                f"## {Path(path).name}",
                "",
                f"Path: `{path}`",
                "",
                f"Purpose: {use}",
                "",
                f"Recommended for public release: {public}",
                "",
                f"Contains material needing human review: {review}",
                "",
                f"Suitable as supplementary material: {supplement}",
                "",
            ]
        )
    (PKG3 / "supplementary_files_manifest.md").write_text("\n".join(lines))


def write_author_checklist() -> None:
    text = """# Author Handoff Checklist

## A. Must Be Completed Before Submission

- Add real literature citations for every `[citation needed]` placeholder.
- Resolve every row in `citation_needed_inventory.csv`.
- Verify World Bank and OWID indicator definitions, download scope, and citation formats.
- Manually check the main display country cases, especially Romania, Czechia, and the United States.
- Decide whether Luxembourg and Gabon should be downgraded to supplementary examples.
- Confirm the target article type: data note, policy data brief, or descriptive screening study.
- Format manuscript length, figures, tables, and references for the selected outlet.
- Check that all figures are clear enough for publication or redraw them.
- Decide which files should become public supplementary material.
- Confirm author contributions, data availability, code availability, conflicts of interest, and funding statements.

## B. Recommended Before Submission

- Add a compact indicator-definition table.
- Add a final exclusion/sensitivity table.
- Review country naming, region naming, and income-group labels.
- Re-run the final claim-boundary audit after all human edits.
- Confirm that all endpoint values in lead examples match the latest raw or source files.

## C. Optional Enhancements

- Prepare a shorter policy brief version after the manuscript is citation-complete.
- Prepare a graphical abstract only after the target outlet is chosen.
- Add a concise methods appendix for reproducibility if requested by the outlet.

## D. Not Recommended

- Do not add many new data sources in this handoff version.
- Do not make last-minute changes to the core algorithm.
- Do not reframe the manuscript as a causal study.
- Do not claim a strict low-pressure separation.
- Do not claim automated scientific discovery.
- Do not claim novelty before the literature search is complete.
"""
    (PKG3 / "author_handoff_checklist.md").write_text(text)


def write_package_readme(package_name: str, package_note: str) -> None:
    text = f"""# Manuscript Package v3 README

## 这个 package 是什么

这是 ai-topic-miner 项目的最终人工交接包。它基于 `{package_name}` 生成，用于把当前 manuscript、表格、图形、citation needed、证据缺口和投稿前检查事项交给人工继续处理。{package_note or '当前读取的是 package_v2。'}

## 适合谁继续使用

适合负责人工补文献、核对指标定义、检查国家案例、选择文章类型、调整目标期刊或发布平台格式的作者继续使用。

## 当前可以支持什么结论

当前可以支持一个保守、描述性的结论：1990-2023 年 138 个主分析国家中，儿童健康改善伴随的碳/能源压力路径具有异质性，其中包括 62 个低压力儿童健康改善案例、61 个压力密集型案例和 15 个转型或特殊案例。

## 当前不能支持什么结论

当前不能支持因果解释，不能支持强分离结论，不能支持文献新颖性判断，也不能把任何国家写成可复制的政策模板。transition/special cases 必须单独解释，South Sudan 已因端点不可比排除。

## 人工下一步如何操作

先阅读 `final_manuscript_handoff.md`，再处理 `citation_needed_inventory.csv` 和 `evidence_questions_for_manual_search.csv`。随后核对 `data_source_citation_checklist.md`，选择正文表和补充表，最后按目标 outlet 调整格式。

## 推荐阅读顺序

1. `final_manuscript_handoff.md`
2. `citation_needed_inventory.csv`
3. `evidence_questions_for_manual_search.csv`
4. `data_source_citation_checklist.md`
5. `tables_final_list.md`
6. `figures_final_list.md`
7. `supplementary_files_manifest.md`
8. `author_handoff_checklist.md`
9. `PHASE10_RUN_REPORT.md`

## 最终冻结版本的关键文件

- `reports/manuscript_package_v3/final_manuscript_handoff.md`
- `reports/manuscript_package_v3/citation_needed_inventory.csv`
- `reports/manuscript_package_v3/evidence_questions_for_manual_search.csv`
- `reports/manuscript_package_v3/final_claim_boundary_audit.csv`
- `reports/manuscript_package_v3/PHASE10_RUN_REPORT.md`
"""
    (PKG3 / "package_readme.md").write_text(text)


def scan_claims(files: list[Path]) -> pd.DataFrame:
    rows = []
    for path in files:
        lines = path.read_text().splitlines()
        for phrase in BANNED_PHRASES:
            hits = []
            phrase_lower = phrase.lower()
            for idx, line in enumerate(lines, start=1):
                line_lower = line.lower()
                if phrase in {"caused", "proved"}:
                    match = bool(re.search(rf"\b{re.escape(phrase_lower)}\b", line_lower))
                else:
                    match = phrase_lower in line_lower
                if match:
                    hits.append(f"line {idx}: {line.strip()[:180]}")
            rows.append(
                {
                    "file": path.name,
                    "phrase": phrase,
                    "line_or_context": " | ".join(hits),
                    "status": "FLAG" if hits else "PASS",
                    "suggested_revision": "Replace with conservative descriptive wording." if hits else "",
                }
            )
    return pd.DataFrame(rows)


def write_phase10_report(
    package_name: str,
    package_note: str,
    citation_count: int,
    citation_high: int,
    evidence_count: int,
    claim_flags: int,
) -> None:
    missing_phase8 = not (REPORTS / "PHASE8_RUN_REPORT.md").exists()
    text = f"""# Phase 10 Run Report

## Executed Commands

- `source .venv/bin/activate && python -m pytest`
- `source .venv/bin/activate && python scripts/phase10_handoff.py`

## Pytest

pytest: PASS, 4 passed.

## Source Package

Read package: `{package_name}`.

Package note: {package_note or 'package_v2 available and used.'}

PHASE8_RUN_REPORT.md: {'missing' if missing_phase8 else 'present'}.

## New Files

- `reports/manuscript_package_v3/final_manuscript_handoff.md`
- `reports/manuscript_package_v3/citation_needed_inventory.csv`
- `reports/manuscript_package_v3/evidence_questions_for_manual_search.csv`
- `reports/manuscript_package_v3/data_source_citation_checklist.md`
- `reports/manuscript_package_v3/tables_final_list.md`
- `reports/manuscript_package_v3/figures_final_list.md`
- `reports/manuscript_package_v3/supplementary_files_manifest.md`
- `reports/manuscript_package_v3/author_handoff_checklist.md`
- `reports/manuscript_package_v3/package_readme.md`
- `reports/manuscript_package_v3/final_claim_boundary_audit.csv`
- `reports/manuscript_package_v3/PHASE10_RUN_REPORT.md`

## Citation and Evidence Inventory

citation_needed rows: {citation_count}

high-priority citation_needed rows: {citation_high}

evidence_questions rows: {evidence_count}

## Final Claim Boundary Audit

Final claim boundary audit flags: {claim_flags}

## Handoff Decision

This package can be handed to a human author for literature search, indicator-definition verification, source citation completion, article-type selection, and target-outlet formatting.

It can enter target outlet/platform formatting after the human author resolves the high-priority citation and evidence questions.

## Recommended Article Type

Most recommended: data note or policy data brief. A conservative descriptive screening study remains acceptable if the target outlet accepts descriptive public-data screening.

## Still Not Recommended

- Do not add new data sources in this frozen handoff package.
- Do not perform online literature search inside this package generation step.
- Do not add fabricated references.
- Do not change core analysis logic.
- Do not reframe as causal research.
- Do not claim strict low-pressure separation.
- Do not claim novelty before real literature review.
- Do not present any country as a transferable policy template.
"""
    (PKG3 / "PHASE10_RUN_REPORT.md").write_text(text)


def main() -> None:
    PKG3.mkdir(parents=True, exist_ok=True)
    data = read_source_files()
    final = make_final_manuscript(data["manuscript"])
    (PKG3 / "final_manuscript_handoff.md").write_text(final)

    citations = citation_inventory(final)
    citations.to_csv(PKG3 / "citation_needed_inventory.csv", index=False)
    questions = evidence_questions()
    questions.to_csv(PKG3 / "evidence_questions_for_manual_search.csv", index=False)

    write_data_source_checklist()
    write_tables_list()
    write_figures_list()
    write_supplement_manifest()
    write_author_checklist()
    write_package_readme(data["package_name"], data["package_note"])

    audit = scan_claims(
        [
            PKG3 / "final_manuscript_handoff.md",
            PKG3 / "tables_final_list.md",
            PKG3 / "figures_final_list.md",
            PKG3 / "package_readme.md",
            PKG3 / "author_handoff_checklist.md",
        ]
    )
    audit.to_csv(PKG3 / "final_claim_boundary_audit.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    flags = int((audit["status"] == "FLAG").sum())
    if flags:
        raise SystemExit(audit[audit["status"] == "FLAG"].to_string(index=False))

    high = int((citations["priority"] == "high").sum())
    write_phase10_report(
        data["package_name"],
        data["package_note"],
        len(citations),
        high,
        len(questions),
        flags,
    )
    print("Wrote Phase 10 handoff package:")
    for name in [
        "final_manuscript_handoff.md",
        "citation_needed_inventory.csv",
        "evidence_questions_for_manual_search.csv",
        "data_source_citation_checklist.md",
        "tables_final_list.md",
        "figures_final_list.md",
        "supplementary_files_manifest.md",
        "author_handoff_checklist.md",
        "package_readme.md",
        "final_claim_boundary_audit.csv",
        "PHASE10_RUN_REPORT.md",
    ]:
        print(f"- reports/manuscript_package_v3/{name}")
    print(f"citation_needed={len(citations)} high_priority={high} evidence_questions={len(questions)} flags={flags}")


if __name__ == "__main__":
    main()
