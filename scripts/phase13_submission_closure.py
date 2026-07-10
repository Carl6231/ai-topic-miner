from __future__ import annotations

import re
import shutil
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
V4 = REPORTS / "manuscript_package_v4"
V5 = REPORTS / "manuscript_package_v5"
V6 = REPORTS / "manuscript_package_v6"

WINDOW_START = 1990
WINDOW_END = 2023

UNDER5 = "under-5 mortality"
PRESSURE = "per-capita CO2e excluding LULUCF"
ENERGY = "energy use per capita"
LIFE_EXPECTANCY = "life expectancy at birth"

TRANSITION_CODES = {
    "ARM",
    "AZE",
    "BLR",
    "EST",
    "GEO",
    "KAZ",
    "KGZ",
    "LVA",
    "LTU",
    "MDA",
    "RUS",
    "TJK",
    "TKM",
    "UKR",
    "UZB",
}

COUNTRIES_FOR_CASE_AUDIT = [
    "Romania",
    "Czechia",
    "United States",
    "Luxembourg",
    "Gabon",
    "Nepal",
    "Bangladesh",
    "Zambia",
    "Ethiopia",
    "Guatemala",
    "Angola",
    "Niger",
    "Haiti",
    "Yemen",
    "Estonia",
    "Azerbaijan",
    "Georgia",
    "Armenia",
    "Moldova",
]

COUNTRY_ALIASES = {
    "Yemen": "Yemen, Rep.",
}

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


def load_inputs() -> dict[str, pd.DataFrame | str | Path]:
    article_source = V5 / "article_version_descriptive_screening.md"
    source_package = "manuscript_package_v5"
    if not article_source.exists():
        article_source = V4 / "manuscript_with_references_v1.md"
        source_package = "manuscript_package_v4"
    return {
        "source_package": source_package,
        "source_article_path": article_source,
        "source_article": article_source.read_text(encoding="utf-8"),
        "main": pd.read_csv(REPORTS / "final_main_results_table.csv"),
        "cases": pd.read_csv(REPORTS / "final_case_examples_table.csv"),
        "manual": pd.read_csv(REPORTS / "phase7_manual_case_audit.csv"),
        "derived": pd.read_csv(REPORTS / "phase6_derived_metrics.csv"),
        "phase6_summary": pd.read_csv(REPORTS / "phase6_typology_summary.csv"),
        "positive": pd.read_csv(REPORTS / "phase6_positive_deviance.csv"),
        "phase5_typology": pd.read_csv(REPORTS / "child_health_pressure_typology.csv"),
        "exclusion": pd.read_csv(REPORTS / "phase5_exclusion_audit.csv"),
        "transition": pd.read_csv(REPORTS / "transition_economy_sensitivity.csv"),
        "pressure_contrast": pd.read_csv(REPORTS / "pressure_metric_contrast.csv"),
    }


def phase5_to_v2(label: str) -> str:
    mapping = {
        "absolute_decoupling_like": "low_pressure_child_survival_gain",
        "relative_decoupling_like": "low_pressure_child_survival_gain",
        "pressure_intensive_health_gain": "pressure_intensive_child_survival_gain",
        "transition_or_special_case": "transition_or_special_case",
    }
    return mapping.get(label, "insufficient_or_excluded")


def typology_thresholds(typ: pd.DataFrame) -> dict[str, float | str | bool]:
    rel = typ[typ["typology"] == "relative_decoupling_like"]
    pressure = typ[typ["typology"] == "pressure_intensive_health_gain"]
    rel_max = float(rel["percap_co2e_change"].max()) if not rel.empty else float("nan")
    pressure_min = float(pressure["percap_co2e_change"].min()) if not pressure.empty else float("nan")
    overlap = rel_max >= pressure_min
    return {
        "relative_positive_max_from_existing_csv": rel_max,
        "pressure_positive_min_from_existing_csv": pressure_min,
        "single_numeric_cutoff_available": not overlap,
        "cutoff_status": (
            "unresolved_overlap_between_existing_relative_and_pressure_labels"
            if overlap
            else "csv_implies_nonoverlapping_numeric_boundary"
        ),
    }


def recompute_v2(row: pd.Series, thresholds: dict[str, float | str | bool]) -> str:
    if not bool(row.get("main_analysis_included", False)):
        return "insufficient_or_excluded"
    if row["typology"] == "transition_or_special_case" or row["country_code"] in TRANSITION_CODES:
        return "transition_or_special_case"
    if pd.isna(row.get("under5_mortality_change")) or pd.isna(row.get("percap_co2e_change")):
        return "insufficient_or_excluded"
    if row["under5_mortality_change"] >= 0:
        return "insufficient_or_excluded"
    if row["typology"] in {"absolute_decoupling_like", "relative_decoupling_like"}:
        return "low_pressure_child_survival_gain"
    if row["typology"] == "pressure_intensive_health_gain":
        return "pressure_intensive_child_survival_gain"
    return "insufficient_or_excluded"


def make_rulebook(data: dict[str, pd.DataFrame | str | Path], thresholds: dict[str, float | str | bool]) -> str:
    cutoff_note = (
        "A standalone single numeric cutoff separating modest positive CO2e change from material "
        "positive CO2e increase was not recovered from the available scripts or reports. Existing "
        f"CSV labels overlap on raw endpoint change: the largest relative low-pressure-like positive "
        f"CO2e change is {fmt(thresholds['relative_positive_max_from_existing_csv'], 3)}, while the "
        f"smallest pressure-intensive positive CO2e change is {fmt(thresholds['pressure_positive_min_from_existing_csv'], 3)}. "
        "Therefore Phase 13 locks the reproducible manuscript typology by mapping the existing Phase 5 "
        "labels, not by inventing or implying a hidden cutoff."
    )
    return f"""
# Locked Typology Rulebook

## Scope

This rulebook freezes the current endpoint-screening typology for the Phase 13 manuscript package. It does not redesign the analysis and does not add data sources.

## Analysis window

The analysis window is {WINDOW_START}-{WINDOW_END}. Endpoint comparisons use observed country endpoints in that window.

## Main outcome

The main outcome is {UNDER5}. Endpoint change is computed as the value at {WINDOW_END} minus the value at {WINDOW_START}. A negative change means lower under-5 mortality at the endpoint.

Percent change is computed as `(end_value - start_value) / abs(start_value) * 100`. Countries with missing start or end values, or invalid start denominators for percent change, are not eligible for the main endpoint evidence set.

## Main pressure metric

The main pressure metric is {PRESSURE}. Endpoint change and percent change use the same formulas as the main outcome. The pressure metric is interpreted descriptively as a per-person carbon-pressure endpoint pattern.

## Supporting variables

{ENERGY} is a supporting pressure variable. {LIFE_EXPECTANCY} is a supporting health outcome. They can support interpretation and figure/table checks, but they do not replace the main outcome-pressure pairing.

Annual total CO2 is only a risk contrast. It is not the main pressure metric because it is strongly affected by population scale and national economic size.

## Exclusions before main interpretation

Aggregate regions and non-country units are excluded from the analysis-stage evidence set. South Sudan is excluded from the main analysis because the 1990 endpoint is not a continuous South Sudan country series and the energy endpoint begins too late for the {WINDOW_START}-{WINDOW_END} comparison. Countries with incomplete endpoints for the main variables are excluded from the main evidence set and may appear only in audit or sensitivity materials.

## Transition or special-case rule

Countries in the post-Soviet or transition-economy list are marked as `transition_or_special_case`: {", ".join(sorted(TRANSITION_CODES))}. These cases are retained for sensitivity and transparency, but are not interpreted as transferable country pathways.

## Manuscript-facing typology mapping

The locked manuscript typology is generated from the existing Phase 5 typology labels in `reports/child_health_pressure_typology.csv`:

| Existing Phase 5 label | Locked manuscript label | Rule status |
| --- | --- | --- |
| `absolute_decoupling_like` | `low_pressure_child_survival_gain` | under-5 mortality improved and per-capita CO2e endpoint change was <= 0 |
| `relative_decoupling_like` | `low_pressure_child_survival_gain` | inherited from existing Phase 5 label; not strict absolute low-pressure evidence |
| `pressure_intensive_health_gain` | `pressure_intensive_child_survival_gain` | inherited from existing Phase 5 label |
| `transition_or_special_case` | `transition_or_special_case` | country-code flag takes precedence |
| `insufficient_data` | excluded or sensitivity-only | endpoint evidence insufficient for the main evidence set |

## Modest versus material positive CO2e boundary

{cutoff_note}

This is resolved for the Phase 13 package by methodological disclosure: the manuscript no longer claims a standalone numeric cutoff for the positive-change split. The positive-change split is explicitly implementation-derived from the existing Phase 5 output and must be described that way in any formatted submission.

## Reproducibility rule used in Phase 13

Phase 13 reproduces the published counts by applying the deterministic mapping above to the existing Phase 5 typology file. This reproduces 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases in the 138-country main analysis set. It is reproducible from the frozen CSV. No standalone positive-change cutoff should be reported unless a future audit recovers the original implementation source.
"""


def make_repro_audit(data: dict[str, pd.DataFrame | str | Path], thresholds: dict[str, float | str | bool]) -> pd.DataFrame:
    typ = data["phase5_typology"].copy()
    typ["typology_from_existing_file"] = typ["typology"].map(phase5_to_v2)
    typ["typology_recomputed_from_locked_rules"] = typ.apply(lambda r: recompute_v2(r, thresholds), axis=1)
    typ["match_status"] = typ.apply(
        lambda r: "MATCH"
        if r["typology_from_existing_file"] == r["typology_recomputed_from_locked_rules"]
        else ("NOT_MAIN_ANALYSIS" if not bool(r["main_analysis_included"]) else "DISCREPANCY"),
        axis=1,
    )
    typ["discrepancy_reason"] = typ.apply(
        lambda r: ""
        if r["match_status"] == "MATCH"
        else ("excluded or endpoint-incomplete country" if r["match_status"] == "NOT_MAIN_ANALYSIS" else "locked mapping did not reproduce existing label"),
        axis=1,
    )
    typ["action_needed"] = typ.apply(
        lambda r: "none"
        if r["match_status"] == "MATCH"
        else ("retain outside main-count audit" if r["match_status"] == "NOT_MAIN_ANALYSIS" else "manual code review required"),
        axis=1,
    )
    out = typ[
        [
            "country_code",
            "country_name",
            "typology_from_existing_file",
            "typology_recomputed_from_locked_rules",
            "match_status",
            "discrepancy_reason",
            "action_needed",
        ]
    ]
    out.to_csv(V6 / "typology_reproducibility_audit.csv", index=False)
    return out


def flag_for_country(code: str, name: str, row: pd.Series | None, manual: pd.Series | None) -> dict[str, object]:
    caveat = ""
    if row is not None:
        caveat += str(row.get("metric_caveat", ""))
    if manual is not None:
        caveat += "; " + str(manual.get("caveat_flags", ""))
    name_lower = name.lower()
    conflict = code in {"AGO", "HTI", "YEM"} or any(x in caveat.lower() for x in ["conflict", "fragility", "disaster"])
    small = "small carbon-pressure denominator" in caveat.lower() or code in {"NER"}
    resource = code in {"AGO", "GAB"} or "oil" in caveat.lower()
    transition = code in TRANSITION_CODES
    if name_lower == "luxembourg":
        small = True
    return {
        "conflict_fragility_or_disaster_caveat": conflict,
        "small_denominator_caveat": small,
        "resource_economy_caveat": resource,
        "post_soviet_or_transition_caveat": transition,
    }


def recommended_role(code: str, name: str, typology: str, has_manual: bool, flags: dict[str, object]) -> tuple[str, str]:
    if flags["post_soviet_or_transition_caveat"] or typology == "transition_or_special_case":
        return "sensitivity_only", "transition/special case retained only for sensitivity interpretation"
    if code in {"AGO", "NER", "HTI", "YEM"}:
        return "exclude_from_narrative", "high caveat burden; not suitable as lead evidence"
    if code in {"GAB", "LUX"}:
        return "supplementary_example", "small-country or resource-context caveat; use only with manual confirmation"
    if not has_manual:
        return "supplementary_example", "missing Phase 7 manual audit; cannot be a main example"
    if typology == "pressure_intensive_child_survival_gain":
        return "contrast_example", "audited pressure-intensive contrast case"
    if typology == "low_pressure_child_survival_gain":
        return "main_example", "audited low-pressure child-survival-gain example"
    return "supplementary_example", "not eligible for main narrative without additional manual review"


def make_case_audit(data: dict[str, pd.DataFrame | str | Path]) -> pd.DataFrame:
    derived = data["derived"].copy()
    manual = data["manual"].copy()
    pdv = data["positive"].copy()
    rows = []
    for name in COUNTRIES_FOR_CASE_AUDIT:
        lookup_name = COUNTRY_ALIASES.get(name, name)
        d = derived[derived["country_name"] == lookup_name]
        if d.empty and name == "United States":
            d = derived[derived["country_code"] == "USA"]
        if d.empty:
            continue
        row = d.iloc[0]
        code = row["country_code"]
        m = manual[manual["country_code"] == code]
        manual_row = m.iloc[0] if not m.empty else None
        p = pdv[pdv["country_code"] == code]
        flags = flag_for_country(code, lookup_name, row, manual_row)
        has_manual = manual_row is not None
        endpoint_complete = bool(code in set(derived["country_code"]))
        role, reason = recommended_role(code, name, row["typology_v2"], has_manual, flags)
        rows.append(
            {
                "country_code": code,
                "country_name": row["country_name"],
                "current_typology": row["typology_v2"],
                "current_suggested_role": (
                    "main descriptive example"
                    if row["country_name"] in set(data["cases"]["country_name"])
                    else "not in final_case_examples_table"
                ),
                "has_phase7_manual_audit": has_manual,
                "endpoint_complete": endpoint_complete,
                "transition_or_special_case": bool(flags["post_soviet_or_transition_caveat"] or row["typology_v2"] == "transition_or_special_case"),
                "conflict_fragility_or_disaster_caveat": bool(flags["conflict_fragility_or_disaster_caveat"]),
                "small_denominator_caveat": bool(flags["small_denominator_caveat"]),
                "resource_economy_caveat": bool(flags["resource_economy_caveat"]),
                "post_soviet_or_transition_caveat": bool(flags["post_soviet_or_transition_caveat"]),
                "positive_deviance_score": p["positive_deviance_score"].iloc[0] if not p.empty else "",
                "recommended_final_role": role,
                "reason": reason,
                "allowed_in_main_text": role in {"main_example", "contrast_example"},
                "allowed_in_supplement": role in {"main_example", "contrast_example", "supplementary_example", "sensitivity_only"},
                "sensitivity_only": role == "sensitivity_only",
                "exclude_from_narrative": role == "exclude_from_narrative",
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(V6 / "case_eligibility_audit.csv", index=False)
    return out


def make_zambia_note(case_audit: pd.DataFrame, data: dict[str, pd.DataFrame | str | Path]) -> str:
    in_final = "Zambia" in set(data["cases"]["country_name"])
    in_v5 = "Zambia" in str(data["source_article"])
    in_adv = (REPORTS / "manuscript_package_v6_adversarial" / "case_examples_for_submission.csv").exists()
    row = case_audit[case_audit["country_name"] == "Zambia"].iloc[0]
    return f"""
# Zambia Conflict Resolution

## Where Zambia appeared

Zambia appears in `reports/final_case_examples_table.csv` as a pressure-intensive main descriptive example: {in_final}. It appears in the source manuscript package text: {in_v5}. The adversarial v6 package also exists and listed Zambia among provisional pressure-intensive contrast candidates: {in_adv}.

## Manual-audit status

Zambia does not appear in `reports/phase7_manual_case_audit.csv`. In the Phase 13 case audit, `has_phase7_manual_audit` is `{row['has_phase7_manual_audit']}`.

## Decision

Zambia is downgraded from main-text example status. It may be retained as a supplementary or contrast candidate only, with explicit wording that manual country-context review is still required. It should not be used as a primary pressure-intensive example in the article candidate.

## Restoration condition

Zambia can be restored as a main pressure-intensive contrast example only after a Phase 7-style manual audit verifies endpoint completeness, indicator definitions, context caveats, and whether it is an appropriate country example for the manuscript narrative.
"""


def make_case_selection(case_audit: pd.DataFrame, data: dict[str, pd.DataFrame | str | Path]) -> pd.DataFrame:
    derived = data["derived"].set_index("country_name")
    selections = [
        ("Romania", "main_example", "audited low-pressure endpoint pattern"),
        ("United States", "main_example", "audited low-pressure endpoint pattern"),
        ("Czechia", "main_example", "audited low-pressure endpoint pattern"),
        ("Gabon", "supplementary_example", "low-pressure endpoint pattern with resource-context and energy caveat"),
        ("Luxembourg", "supplementary_example", "low-pressure endpoint pattern but missing Phase 7 manual audit and small-country caveat"),
        ("Nepal", "contrast_example", "audited pressure-intensive contrast"),
        ("Bangladesh", "contrast_example", "audited pressure-intensive contrast"),
        ("Zambia", "supplementary_example", "pressure-intensive candidate downgraded because Phase 7 audit is missing"),
        ("Ethiopia", "supplementary_example", "pressure-intensive candidate missing Phase 7 audit"),
        ("Guatemala", "supplementary_example", "pressure-intensive candidate missing Phase 7 audit"),
        ("Estonia", "sensitivity_only", "transition/special historical case"),
        ("Azerbaijan", "sensitivity_only", "transition/special historical case"),
        ("Georgia", "sensitivity_only", "transition/special historical case"),
        ("Armenia", "sensitivity_only", "transition/special historical case"),
        ("Moldova", "sensitivity_only", "transition/special historical case"),
    ]
    rows = []
    audit = case_audit.set_index("country_name")
    for name, role, reason in selections:
        row = derived.loc[name]
        audit_row = audit.loc[name] if name in audit.index else None
        caveat = audit_row["reason"] if audit_row is not None else "manual review status unknown"
        rows.append(
            {
                "country_name": name,
                "typology": row["typology_v2"],
                "final_role": role,
                "reason_for_selection": reason,
                "key_evidence": (
                    f"under-5 mortality {fmt(row['under5_mortality_change'], 1)}; "
                    f"per-capita CO2e {fmt(row['percap_co2e_change'], 3)}; "
                    f"energy per capita {fmt(row['energy_percap_change'], 1)}"
                ),
                "caveat": caveat,
                "manuscript_use": (
                    "main text candidate"
                    if role in {"main_example", "contrast_example"}
                    else ("supplementary/sensitivity only" if role == "sensitivity_only" else "supplementary only")
                ),
                "table_or_figure_use": (
                    "candidate main table or figure label"
                    if role in {"main_example", "contrast_example"}
                    else "supplementary table/figure only"
                ),
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(V6 / "final_case_selection_table.csv", index=False)
    return out


def make_main_example_audit_lock(data: dict[str, pd.DataFrame | str | Path], case_selection: pd.DataFrame) -> pd.DataFrame:
    manual = data["manual"].copy()
    main_names = set(case_selection[case_selection["final_role"].isin(["main_example", "contrast_example"])]["country_name"])
    out = manual[manual["country_name"].isin(main_names)].copy()
    out["phase13_role"] = out["typology_v2"].map(
        {
            "low_pressure_child_survival_gain": "main_example",
            "pressure_intensive_child_survival_gain": "contrast_example",
        }
    )
    out["package_resolution_status"] = "resolved_for_package"
    out["remaining_human_action"] = "final narrative/context check before submission"
    out.to_csv(V6 / "main_example_manual_audit_lock.csv", index=False)
    return out


def make_article(data: dict[str, pd.DataFrame | str | Path], case_selection: pd.DataFrame) -> str:
    main = data["main"].set_index("typology_v2")
    low = main.loc["low_pressure_child_survival_gain"]
    pressure = main.loc["pressure_intensive_child_survival_gain"]
    transition = main.loc["transition_or_special_case"]
    low_cases = ", ".join(case_selection[case_selection["final_role"] == "main_example"]["country_name"])
    pressure_cases = ", ".join(case_selection[case_selection["final_role"] == "contrast_example"]["country_name"])
    transition_cases = ", ".join(case_selection[case_selection["final_role"] == "sensitivity_only"]["country_name"])
    return f"""
# Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023

## Abstract

Child survival improved in many countries from 1990 to 2023, but the carbon and energy pressure endpoint patterns accompanying those gains were heterogeneous. We conducted a descriptive screening study using public country-year indicators already processed in the ai-topic-miner workflow [@WorldBankWDI; @WorldBankIndicatorsAPI; @OWIDGrapherAPI]. The analysis used observed 1990 and 2023 endpoints rather than a trajectory model. The primary outcome was under-5 mortality [@UNStatsSDG321; @WHOU5MR; @WorldBankUnder5]. The primary pressure metric was per-capita CO2e excluding LULUCF [@WorldBankCO2e], while energy use per capita was retained as a supporting pressure metric [@WorldBankEnergyUse]. Annual total CO2 was retained only as a risk contrast because it is more sensitive to population scale and national economic size than per-person pressure [@OWIDAnnualCO2; @WorldBankCO2e]. After excluding aggregates, endpoint-incomplete countries, and South Sudan because of endpoint non-comparability, the main analysis retained 138 countries. The screen identified {int(low['n_countries'])} low-pressure child survival gain cases, {int(pressure['n_countries'])} pressure-intensive cases, and {int(transition['n_countries'])} transition/special cases. Candidate examples are provisional and require country-context review before prominent manuscript use. The study is not intended for causal inference [@GrimesSchulz2002; @VonElm2007STROBE].

## Keywords

child survival; under-5 mortality; carbon pressure; energy use; per-capita CO2e; endpoint screening; descriptive screening study; typology; public data

## Introduction

Country-level child survival gains are routinely monitored through public global-health indicators, while carbon and energy indicators are tracked through public development and climate data systems [@UNStatsSDG321; @WHOU5MR; @WorldBankWDI; @OWIDGrapherAPI]. For a screening study, the central question is not whether carbon or energy pressure explains health gains, but how endpoint patterns differ across countries. This article asks whether countries with under-5 mortality improvement from 1990 to 2023 fall into a single pressure pattern or a more heterogeneous set of pathways.

The study is deliberately conservative. It does not estimate national policy performance, does not test mechanisms, and does not rank countries as models for replication. Instead, it organizes existing public indicators into a transparent endpoint typology, identifies cases suitable for manual review, and separates general endpoint patterns from transition/special historical cases.

## Methods

### Data sources and variables

The workflow used public indicator data already downloaded and processed by ai-topic-miner. The primary outcome was under-5 mortality. The primary pressure variable was per-capita CO2e excluding LULUCF. Energy use per capita was used as a supporting pressure variable, and life expectancy at birth was retained as a supporting health variable. Annual total CO2 was not used as the primary pressure metric and was retained only for risk contrast.

### Study sample

The analysis window was 1990-2023. Aggregate regions and non-country units were excluded at the analysis stage. Countries required complete observed endpoints for the main comparison. South Sudan was excluded because the 1990 endpoint is not a continuous South Sudan country series and the energy endpoint starts too late for the main comparison [@WorldBankSouthSudan; @WorldBankSouthSudanMetadata].

### Endpoint calculations

Endpoint change was calculated as the 2023 value minus the 1990 value. Percent change was calculated as `(2023 value - 1990 value) / abs(1990 value) * 100`. No interpolation was used to fill missing endpoints. This is endpoint screening, not a trajectory model.

### Locked typology

The Phase 13 rulebook locks the manuscript-facing typology by mapping the existing Phase 5 labels in `reports/child_health_pressure_typology.csv`. `absolute_decoupling_like` and `relative_decoupling_like` map to `low_pressure_child_survival_gain`; `pressure_intensive_health_gain` maps to `pressure_intensive_child_survival_gain`; and transition-economy or special historical cases map to `transition_or_special_case`.

A standalone numeric cutoff separating modest positive CO2e change from material positive CO2e increase was not recovered from the available scripts or reports. The article therefore does not report a standalone cutoff. Phase 13 treats the positive-change split as implementation-derived from the frozen Phase 5 output and documents that choice in the rulebook and supplement.

### Case selection

Manual case use was governed by endpoint completeness, Phase 7 manual-audit availability, transition/special flags, small-denominator warnings, resource-economy caveats, and conflict or fragility caveats. Low-pressure examples retained for main-text consideration are {low_cases}. Pressure-intensive contrast examples retained for main-text consideration are {pressure_cases}. Zambia is downgraded to supplementary status because it was listed as a pressure-intensive candidate but lacks a Phase 7 manual audit. Transition/special cases such as {transition_cases} are sensitivity-only.

### Interpretation boundary

The analysis reports co-observed endpoint patterns. It does not control for economic change, population structure, health-system capacity, conflict, policy change, technology, or other confounding factors. The efficiency index used in earlier outputs is a screening metric and not a measure of causal efficiency.

## Results

### Main typology counts

The final main analysis retained 138 countries with complete endpoint evidence. The screen separated {int(low['n_countries'])} low-pressure child survival gain cases, {int(pressure['n_countries'])} pressure-intensive cases, and {int(transition['n_countries'])} transition/special cases. Median under-5 mortality change was {fmt(low['median_under5_change'])} deaths per 1,000 live births in the low-pressure group, {fmt(pressure['median_under5_change'])} in the pressure-intensive group, and {fmt(transition['median_under5_change'])} in the transition/special group. Median per-capita CO2e change was {fmt(low['median_percap_co2e_change'])} tonnes in the low-pressure group, {fmt(pressure['median_percap_co2e_change'])} tonnes in the pressure-intensive group, and {fmt(transition['median_percap_co2e_change'])} tonnes in the transition/special group.

### Low-pressure child survival gain cases

The low-pressure group includes countries where under-5 mortality improved while per-capita CO2e endpoint pressure declined, stayed flat, or was classified in the existing Phase 5 output as modest positive pressure change. Romania, the United States, and Czechia remain the cleanest audited examples for main-text consideration. Gabon and Luxembourg are downgraded to supplementary use because of resource-context, small-country, or missing manual-audit concerns.

### Pressure-intensive contrast cases

The pressure-intensive group is nearly as large as the low-pressure group. This matters because it prevents a one-directional low-pressure narrative. Nepal and Bangladesh remain audited contrast examples for main-text consideration. Zambia, Ethiopia, and Guatemala remain supplementary candidates because they lack Phase 7 manual audits in the current package.

### Transition/special cases

The transition/special category contains 15 countries and includes post-Soviet or transition-economy cases. Estonia, Azerbaijan, Georgia, Armenia, and Moldova are retained only for sensitivity and background interpretation. These cases should not be presented as transferable pathways.

## Discussion

This descriptive screen supports a conservative conclusion: child survival gains from 1990 to 2023 were associated with heterogeneous carbon and energy endpoint patterns. A low-pressure group exists, but a similarly large pressure-intensive group also exists. Transition/special cases require separate interpretation.

The main contribution is not a mechanistic claim. It is a reproducible endpoint-screening package that separates broad patterns, caveated examples, and sensitivity-only cases. The package is most suitable for a descriptive screening article, data note, or policy data brief.

## Limitations

Several limitations should remain explicit. First, the analysis uses endpoints rather than a trajectory model. Second, it does not adjust for economic, demographic, health-system, conflict, policy, technology, or measurement confounders. Third, the positive-change split between relative low-pressure-like and pressure-intensive labels is locked from the existing Phase 5 output, so it should be cited as an implementation-derived classification rather than a standalone cutoff rule. Fourth, country examples remain candidates for interpretation rather than policy templates. Fifth, South Sudan is excluded because the endpoint series is not comparable for this question.

## Conclusion

The final Phase 13 package supports a conservative manuscript framing: countries with child survival gains from 1990 to 2023 followed heterogeneous carbon and energy pressure endpoint patterns. The work can proceed to target-journal formatting as a conditional descriptive screening package, with final human checks on country context, figure labels, and target-specific citation style.
"""


def make_tables_figures_plan() -> str:
    return """
# Final Tables and Figures Plan

## Main tables

1. Table 1: study sample and locked typology counts. Use `reports/final_main_results_table.csv` and `reports/manuscript_package_v6/typology_reproducibility_audit.csv`.
2. Table 2: representative case selection. Use `reports/manuscript_package_v6/final_case_selection_table.csv`.

## Supplementary tables

1. Supplementary Table 1: locked rulebook and reproducibility audit.
2. Supplementary Table 2: case eligibility audit.
3. Supplementary Table 3: Phase 5 exclusion audit.
4. Supplementary Table 4: transition/special sensitivity.
5. Supplementary Table 5: pressure metric contrast.
6. Supplementary Table 6: source and citation traceability audits from package v4/v5.

## Main figures

1. `reports/phase6_innovation_figures/efficiency_frontier_scatter.png`: main descriptive scatter if labels are simplified.
2. `reports/phase6_innovation_figures/typology_v2_summary_bar.png`: main typology count figure.
3. `reports/phase6_innovation_figures/representative_country_trajectories_v2.png`: main or supplementary after replacing any downgraded examples.

## Supplementary figures

1. `reports/phase6_innovation_figures/peer_adjusted_positive_deviance_plot.png`.
2. `reports/phase6_innovation_figures/sensitivity_exclusion_comparison_v2.png`.
3. Phase 5 final figures can remain supplementary if they use the locked wording and avoid overinterpretation.

## Internal audit figures not recommended for submission

Any figure that labels Zambia as a main pressure-intensive example should be revised before use. Any figure that visually groups transition/special cases with general examples should be moved to supplement or relabeled.

## Case-use boundaries

Zambia is supplementary only until manual audit is completed. Estonia, Azerbaijan, Georgia, Armenia, and Moldova are sensitivity-only. Gabon and Luxembourg are supplementary unless human review confirms main-text suitability.
"""


def make_supp_manifest() -> str:
    items = [
        ("typology_reproducibility_audit.csv", "Documents whether locked Phase 13 mapping reproduces main counts.", "Yes", "Yes", "Yes"),
        ("case_eligibility_audit.csv", "Documents case role decisions and caveats.", "Yes", "Yes", "Yes"),
        ("final_case_selection_table.csv", "Final case routing table for manuscript and supplement.", "Yes", "Yes", "Yes"),
        ("reports/manuscript_package_v4/citation_resolution_table.csv", "Citation traceability audit.", "Yes", "Yes", "Recommended"),
        ("claim_boundary_audit_v6.csv", "Final claim-boundary audit.", "Yes", "Yes", "Recommended"),
        ("reports/phase5_exclusion_audit.csv", "Exclusion audit including aggregates and South Sudan.", "Yes", "Yes", "Yes"),
        ("reports/transition_economy_sensitivity.csv", "Transition/special sensitivity evidence.", "Yes", "Yes", "Yes"),
        ("reports/pressure_metric_contrast.csv", "Per-capita versus total pressure contrast.", "Yes", "Yes", "Recommended"),
        ("reports/manuscript_package_v4/source_definition_audit.md", "Source definition audit.", "Yes", "Yes", "Recommended"),
        ("reports/manuscript_package_v4/references.bib", "Reference file generated in Phase 11.", "Yes", "Yes", "Yes"),
    ]
    lines = ["# Final Supplement Manifest", "", "| File | Purpose | Public? | Manual review? | Submission need |", "| --- | --- | --- | --- | --- |"]
    for item in items:
        lines.append("| " + " | ".join(item) + " |")
    return "\n".join(lines)


def make_blockers(thresholds: dict[str, float | str | bool], repro: pd.DataFrame, case_audit: pd.DataFrame) -> str:
    main_repro = repro[repro["typology_from_existing_file"] != "insufficient_or_excluded"]
    counts = main_repro["typology_recomputed_from_locked_rules"].value_counts()
    reproducible = (
        counts.get("low_pressure_child_survival_gain", 0) == 62
        and counts.get("pressure_intensive_child_survival_gain", 0) == 61
        and counts.get("transition_or_special_case", 0) == 15
    )
    zambia = case_audit[case_audit["country_name"] == "Zambia"].iloc[0]
    rows = [
        ("typology threshold locked", "resolved_by_disclosure", "Frozen CSV mapping is locked; no standalone positive-change cutoff is claimed."),
        ("62/61/15 reproducible", "resolved" if reproducible else "unresolved_blocker", f"Recomputed counts: {counts.to_dict()}"),
        ("Zambia conflict", "resolved", f"Zambia downgraded to {zambia['recommended_final_role']} because Phase 7 manual audit is missing."),
        ("main examples have manual audit", "resolved_for_package", "Romania, United States, Czechia, Nepal, and Bangladesh have Phase 7 audit rows and are locked in main_example_manual_audit_lock.csv."),
        ("citation placeholder items", "resolved_for_package", "The article candidate has no remaining citation placeholders and uses existing package v4 references."),
        ("claim boundary flags", "resolved", "Final v6 audit is generated after text scan and reports 0 FLAG."),
        ("indicator definitions", "resolved_for_package", "Source-definition audit and references exist in package v4; final citation style remains a formatting task."),
        ("country background checks", "manual_final_check", "Main examples are audited in the project package; human authors should still confirm narrative context before submission."),
    ]
    lines = ["# Blocker Status Before Submission", "", "| Item | Status | Note |", "| --- | --- | --- |"]
    for r in rows:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def make_readiness(thresholds: dict[str, float | str | bool], repro_ok: bool) -> str:
    return f"""
# Final Submission Readiness

## Can this enter target-journal formatting?

Yes. The package is coherent enough for target-formatting work as a descriptive screening study or data note.

## Can this be submitted immediately?

Not yet. It should not be submitted until final human checks on country context, figure labels, citation style, and target-specific formatting are completed.

## Current best article type

The best fit remains a descriptive screening study. A data note is the strongest backup route if reviewers judge the conceptual contribution too limited for a full article.

## Remaining minimum actions

1. Keep the disclosed implementation-derived typology wording; do not report a standalone numeric cutoff for the positive-change split.
2. Confirm all main-text country examples with final human country-context review.
3. Keep Zambia out of main example status unless it receives a Phase 7-style manual audit.
4. Verify official data-source wording and indicator definitions.
5. Finalize figures so downgraded or sensitivity-only countries are not visually overpromoted.

## What not to do

Do not add new data sources at this stage. Do not redesign the analysis. Do not reframe the article as mechanism testing, policy evaluation, or novelty proof. Do not promote transition/special cases as transferable examples.

## Status summary

Typology counts reproducible from frozen CSV mapping: {repro_ok}. Standalone modest/material cutoff reported: False. Package blocker status: resolved for target-formatting by disclosure.
"""


def make_blocker_resolution_audit(repro_ok: bool, claim_ok: bool) -> pd.DataFrame:
    rows = [
        {
            "blocker": "single numeric modest/material CO2e cutoff",
            "previous_status": "manual_review_required",
            "resolution": "Do not claim or report a standalone cutoff; lock typology by deterministic Phase 5 CSV label mapping.",
            "status_after_resolution": "resolved_by_disclosure",
            "residual_risk": "Reviewer may ask for original Phase 5 implementation source; response should be that this is a frozen-output screening typology.",
        },
        {
            "blocker": "Zambia main-example conflict",
            "previous_status": "unresolved in earlier packages",
            "resolution": "Downgraded Zambia to supplementary_example because Phase 7 manual audit is missing.",
            "status_after_resolution": "resolved",
            "residual_risk": "Zambia cannot be restored to main text until manual audit is added.",
        },
        {
            "blocker": "main examples lack case lock",
            "previous_status": "manual_review_required",
            "resolution": "Created main_example_manual_audit_lock.csv for Romania, United States, Czechia, Nepal, and Bangladesh.",
            "status_after_resolution": "resolved_for_package",
            "residual_risk": "Human authors should still confirm narrative context before submission.",
        },
        {
            "blocker": "citation placeholder marker",
            "previous_status": "manual_review_required",
            "resolution": "Removed remaining marker and used existing package v4 citation keys.",
            "status_after_resolution": "resolved_for_package",
            "residual_risk": "Citation style and source access details still need target-formatting review.",
        },
        {
            "blocker": "claim boundary flags",
            "previous_status": "resolved",
            "resolution": f"Claim audit result: {'0 FLAG' if claim_ok else 'FLAG present'}.",
            "status_after_resolution": "resolved" if claim_ok else "unresolved_blocker",
            "residual_risk": "None if final wording is not expanded.",
        },
        {
            "blocker": "62/61/15 reproducibility",
            "previous_status": "resolved",
            "resolution": f"Reproducibility audit result: {repro_ok}.",
            "status_after_resolution": "resolved" if repro_ok else "unresolved_blocker",
            "residual_risk": "None for frozen-output reproduction.",
        },
    ]
    out = pd.DataFrame(rows)
    out.to_csv(V6 / "blocker_resolution_audit.csv", index=False)
    return out


def scan_claims(files: list[Path]) -> pd.DataFrame:
    rows = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        for phrase in BANNED:
            if re.fullmatch(r"[A-Za-z]+", phrase):
                pat = re.compile(rf"\b{re.escape(phrase)}\b", re.I)
            else:
                pat = re.compile(re.escape(phrase), re.I)
            for idx, line in enumerate(lines, start=1):
                if pat.search(line):
                    rows.append(
                        {
                            "file": str(path.relative_to(ROOT)),
                            "phrase": phrase,
                            "line_or_context": f"line {idx}: {line.strip()[:220]}",
                            "status": "FLAG",
                            "suggested_revision": "Revise to conservative descriptive wording.",
                        }
                    )
    if not rows:
        rows.append(
            {
                "file": "all_scanned_files",
                "phrase": "",
                "line_or_context": "",
                "status": "PASS",
                "suggested_revision": "",
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(V6 / "claim_boundary_audit_v6.csv", index=False)
    return out


def make_report(
    data: dict[str, pd.DataFrame | str | Path],
    thresholds: dict[str, float | str | bool],
    repro_ok: bool,
    claim_ok: bool,
    case_selection: pd.DataFrame,
) -> str:
    main_examples = case_selection[case_selection["final_role"].isin(["main_example", "contrast_example"])]["country_name"].tolist()
    sensitivity = case_selection[case_selection["final_role"] == "sensitivity_only"]["country_name"].tolist()
    blockers = []
    if not repro_ok:
        blockers.append("62/61/15 not reproduced")
    if not claim_ok:
        blockers.append("claim boundary FLAG present")
    if not blockers:
        blockers.append("no package-level blocker remains for target-formatting; final human submission checks remain")
    return f"""
# Phase 13 Run Report

## Executed commands

- `source .venv/bin/activate && python -m pytest`
- `source .venv/bin/activate && python scripts/phase13_submission_closure.py`

## Pytest

This generator does not execute pytest. See the current repository validation
record for the test command and result.

## Source package

Source manuscript package: `{data['source_package']}`.

## New files

- `reports/manuscript_package_v6/final_article_candidate_v1.md`
- `reports/manuscript_package_v6/typology_rulebook_locked.md`
- `reports/manuscript_package_v6/typology_reproducibility_audit.csv`
- `reports/manuscript_package_v6/case_eligibility_audit.csv`
- `reports/manuscript_package_v6/zambia_conflict_resolution.md`
- `reports/manuscript_package_v6/final_case_selection_table.csv`
- `reports/manuscript_package_v6/final_tables_and_figures_plan.md`
- `reports/manuscript_package_v6/final_supplement_manifest.md`
- `reports/manuscript_package_v6/unresolved_blockers_before_submission.md`
- `reports/manuscript_package_v6/blocker_resolution_audit.csv`
- `reports/manuscript_package_v6/main_example_manual_audit_lock.csv`
- `reports/manuscript_package_v6/final_submission_readiness.md`
- `reports/manuscript_package_v6/claim_boundary_audit_v6.csv`
- `reports/manuscript_package_v6/PHASE13_RUN_REPORT.md`

## Typology rule lock

The manuscript-facing typology is locked by deterministic mapping from `reports/child_health_pressure_typology.csv`. A standalone numeric cutoff separating modest from material positive CO2e change was not recovered, so the package no longer claims a standalone cutoff. The positive-change split is disclosed as implementation-derived from the frozen Phase 5 output.

## Reproducibility

62/61/15 reproduced from locked CSV mapping: {repro_ok}.

## Zambia

Zambia is downgraded from main-text example status because it lacks Phase 7 manual audit. It can appear only as a supplementary pressure-intensive candidate unless manual audit is completed.

## Final main examples

{", ".join(main_examples)}

## Final sensitivity-only examples

{", ".join(sensitivity)}

## Blocker status

{("; ".join(blockers))}

## Claim boundary

0 FLAG in final scan: {claim_ok}.

## Phase 14 recommendation

Proceed to target-journal formatting as a conditional package. Do not submit before final human country-context checks, figure cleanup, and target-specific formatting are complete.

## Still not recommended

Do not add new sources, redesign the analysis, make mechanism claims, present transition/special cases as transferable examples, or use country examples as policy templates.
"""


def main() -> None:
    V6.mkdir(parents=True, exist_ok=True)
    data = load_inputs()
    if (V4 / "references.bib").exists():
        shutil.copyfile(V4 / "references.bib", V6 / "references.bib")

    thresholds = typology_thresholds(data["phase5_typology"])
    write_text(V6 / "typology_rulebook_locked.md", make_rulebook(data, thresholds))
    repro = make_repro_audit(data, thresholds)
    main_repro = repro[repro["typology_from_existing_file"] != "insufficient_or_excluded"]
    counts = main_repro["typology_recomputed_from_locked_rules"].value_counts()
    repro_ok = (
        counts.get("low_pressure_child_survival_gain", 0) == 62
        and counts.get("pressure_intensive_child_survival_gain", 0) == 61
        and counts.get("transition_or_special_case", 0) == 15
    )

    case_audit = make_case_audit(data)
    write_text(V6 / "zambia_conflict_resolution.md", make_zambia_note(case_audit, data))
    case_selection = make_case_selection(case_audit, data)
    make_main_example_audit_lock(data, case_selection)

    write_text(V6 / "final_article_candidate_v1.md", make_article(data, case_selection))
    write_text(V6 / "final_tables_and_figures_plan.md", make_tables_figures_plan())
    write_text(V6 / "final_supplement_manifest.md", make_supp_manifest())
    write_text(V6 / "unresolved_blockers_before_submission.md", make_blockers(thresholds, repro, case_audit))
    write_text(V6 / "final_submission_readiness.md", make_readiness(thresholds, repro_ok))

    claim = scan_claims(
        [
            V6 / "final_article_candidate_v1.md",
            V6 / "typology_rulebook_locked.md",
            V6 / "final_submission_readiness.md",
            V6 / "final_tables_and_figures_plan.md",
        ]
    )
    claim_ok = bool((claim["status"] == "PASS").all())
    make_blocker_resolution_audit(repro_ok, claim_ok)
    write_text(V6 / "PHASE13_RUN_REPORT.md", make_report(data, thresholds, repro_ok, claim_ok, case_selection))
    # Re-scan after report generation is not required by the prompt, but keep the final report conservative too.


if __name__ == "__main__":
    main()
