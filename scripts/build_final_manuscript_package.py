#!/usr/bin/env python3
"""Build the canonical Markdown manuscript from locked aggregate artefacts."""

from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = ROOT / "reports/ars_pipeline/stage2_writing/phase5_citations/manuscript_citation_compliant.md"
ABSTRACT = ROOT / "reports/ars_pipeline/stage2_writing/phase5_abstract/bilingual_abstract.md"
TABLE_DIR = ROOT / "reports/dhs_cross_scale/publication/tables"
CAPTIONS = ROOT / "reports/dhs_cross_scale/publication/figure_captions.md"
OUTPUT = ROOT / "reports/ars_pipeline/stage5_finalize/manuscript_final_canonical.md"


def read_csv(name: str) -> list[dict[str, str]]:
    with (TABLE_DIR / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def pct(value: str) -> str:
    return "—" if value == "" else f"{100 * float(value):.1f}"


def num(value: str, digits: int = 3) -> str:
    return "—" if value == "" else f"{float(value):.{digits}f}"


def integer(value: str) -> str:
    return "—" if value == "" else f"{int(round(float(value))):,}"


def extract_english_abstract() -> str:
    text = ABSTRACT.read_text(encoding="utf-8")
    block = text.split("## English structured abstract", 1)[1].split("## 简体中文摘要", 1)[0].strip()
    return "## Abstract\n\n" + block


def table_1() -> str:
    rows = []
    for r in read_csv("table_1_survey_characteristics.csv"):
        rows.append(
            [
                r["survey_id"],
                f'{r["country_name"]}, {r["survey_year"]}',
                f'{int(r["eligible_count"]):,}',
                pct(r["strict_exposure_known_proportion"]),
                pct(r["weighted_double_gap_prevalence"]),
                pct(r["weighted_diarrhoea_prevalence"]),
                pct(r["weighted_strict_ari_prevalence"]),
            ]
        )
    return (
        "### Table 1. Survey characteristics and weighted descriptive outcomes\n\n"
        + md_table(
            [
                "Survey",
                "Country, year",
                "Eligible n",
                "Strict exposure known (%)",
                "Double gap (%)",
                "Reported diarrhoea (%)",
                "Strict ARI proxy (%)",
            ],
            rows,
        )
        + "\n\n"
        + "**Note:** Percentages are survey weighted. The descriptive inventory contains 124,329 children. "
        "Strict exposure classification and a valid diarrhoea outcome were available for 113,291. "
        "ARI values are shown only when compatible symptom variables were available. WASH denotes measured "
        "water-and-sanitation service proxies; handwashing and hygiene behaviour were not measured."
    )


def table_2() -> str:
    rows = []
    for r in read_csv("table_2_primary_survey_estimates.csv"):
        rows.append(
            [
                r["survey_id"],
                integer(r["n"]),
                integer(r["event_count"]),
                integer(r["exposure_0_count"]),
                integer(r["exposure_1_count"]),
                f'{num(r["pr"])} ({num(r["ci_low"])}–{num(r["ci_high"])})',
                pct(r["weighted_prev_0"]),
                pct(r["weighted_prev_1"]),
            ]
        )
    return (
        "### Table 2. Survey-round primary diarrhoea estimates\n\n"
        + md_table(
            [
                "Survey",
                "Analysed n",
                "Events",
                "Non-double n",
                "Double-gap n",
                "Adjusted PR (95% CI)",
                "Non-double prevalence (%)",
                "Double-gap prevalence (%)",
            ],
            rows,
        )
        + "\n\n"
        + "**Note:** Fifteen survey rounds and 109,456 complete-case children met the primary feasibility gates. "
        "Each prevalence ratio was estimated within one complex-survey design. Kenya 2003 was excluded from "
        "primary modelling because the non-double-gap group contained 58 children."
    )


MODEL_LABELS = {
    "primary_strict_v022": "Primary: strict exposure, v022 strata",
    "primary_strict_v022_pm": "Primary with Paule–Mandel tau²",
    "broad_water_v022": "Broad water coding",
    "wealth_replacement_v022": "DHS wealth replacement",
    "no_ses_v022": "No socioeconomic score",
    "primary_strict_v023": "v023 strata",
    "strict_ari_v022": "Strict ARI symptom proxy",
    "negative_control_child_sex_v022": "Negative control: child sex",
    "residence_urban_v022": "Urban subgroup",
    "residence_rural_v022": "Rural subgroup",
    "four_state_wash_only_gap_vs_adequate": "WASH-only vs adequate",
    "four_state_energy_only_gap_vs_adequate": "Energy-only vs adequate",
    "four_state_double_gap_vs_adequate": "Double gap vs adequate",
    "residence_interaction_v022": "Residence interaction ratio",
}


def table_3() -> str:
    rows = []
    for r in read_csv("table_3_meta_and_sensitivity.csv"):
        rows.append(
            [
                MODEL_LABELS.get(r["model_id"], r["model_id"]),
                r["method"],
                r["k"],
                f'{num(r["pooled_pr"])} ({num(r["ci_low"])}–{num(r["ci_high"])})',
                f'{num(r["prediction_low"])}–{num(r["prediction_high"])}',
                num(r["tau2"], 4),
                num(r["i2"], 1),
                num(r["p_value"], 4),
            ]
        )
    return (
        "### Table 3. Meta-analysis, sensitivity, secondary-outcome, and subgroup estimates\n\n"
        + md_table(
            ["Analysis", "Method", "k", "Pooled PR (95% CI)", "95% PI", "tau²", "I² (%)", "p"],
            rows,
        )
        + "\n\n"
        + "**Note:** PR = prevalence ratio; PI = prediction interval; ARI = acute respiratory infection. "
        "The primary model used restricted maximum likelihood and Hartung–Knapp inference. Subgroup point "
        "estimates do not establish effect modification; formal interaction tests are reported separately. "
        "The extreme unknown-assignment analyses are unadjusted classification scenarios and are not confidence "
        "or identification bounds."
    )


def table_4() -> str:
    rows = []
    for r in read_csv("table_4_interval_concordance.csv"):
        rows.append(
            [
                f'{r["country_iso3"]} {r["start_year"]}–{r["end_year"]}',
                f'{100 * float(r["household_double_gap_change"]):.1f}',
                num(r["national_dual_service_gap_change"], 1),
                r["infrastructure_direction"],
                f'{100 * float(r["household_diarrhoea_prevalence_change"]):.1f}',
                num(r["national_diarrhoeal_death_rate_change"], 1),
                r["outcome_direction"],
            ]
        )
    return (
        "### Table 4. Direction concordance between consecutive survey rounds\n\n"
        + md_table(
            [
                "Country interval",
                "Household double-gap change (pp)",
                "National dual-gap change (pp)",
                "Infrastructure direction",
                "Reported diarrhoea change (pp)",
                "National diarrhoeal death-rate change",
                "Outcome direction",
            ],
            rows,
        )
        + "\n\n"
        + "**Note:** pp = percentage points. National death-rate changes use the units of the recomputed WHO "
        "under-five diarrhoeal-disease rate. Repeated intervals within countries are non-independent. Direction "
        "labels are descriptive case-selection signals, not country or programme scores."
    )


TEST_LABELS = {
    "four_state_wash_only_gap_vs_adequate": "WASH-only vs adequate",
    "four_state_energy_only_gap_vs_adequate": "Energy-only vs adequate",
    "four_state_double_gap_vs_adequate": "Double gap vs adequate",
    "residence_interaction_v022": "Residence interaction",
    "child_age_global_interaction_fisher": "Child-age global interaction",
}


def table_5() -> str:
    rows = []
    for r in read_csv("table_5_secondary_fdr.csv"):
        estimate = "—"
        if r["pooled_pr"]:
            estimate = f'{num(r["pooled_pr"])} ({num(r["ci_low"])}–{num(r["ci_high"])})'
        rows.append(
            [
                TEST_LABELS.get(r["test_id"], r["test_id"]),
                r["family"],
                r["k"] or "—",
                estimate,
                num(r["p_value"], 4),
                num(r["p_fdr"], 4),
            ]
        )
    return (
        "### Table 5. False-discovery-rate-controlled secondary contrasts and interactions\n\n"
        + md_table(["Test", "Family", "k", "Estimate (95% CI)", "Raw p", "FDR p"], rows)
        + "\n\n"
        + "**Note:** The four-state reference is adequate in both domains. The residence estimate is a ratio of "
        "prevalence ratios. The child-age row is a global Fisher-combined interaction test and therefore has no "
        "single pooled prevalence-ratio estimate. The pattern is not a test of biological synergy or an ordered "
        "dose response."
    )


def main() -> None:
    manuscript = MANUSCRIPT.read_text(encoding="utf-8").lstrip()
    marker = (
        "**Co-corresponding author:** † Haoquan Zhou, Department of Pediatrics, "
        "The First Affiliated Hospital of USTC, Hefei 230001, Anhui, China. "
        "Email: zhouhq@ustc.edu.cn."
    )
    if marker not in manuscript:
        raise SystemExit("front-matter marker not found")
    manuscript = manuscript.replace(marker, marker + "\n\n" + extract_english_abstract(), 1)

    tables = "\n\n".join([table_1(), table_2(), table_3(), table_4(), table_5()])
    captions = CAPTIONS.read_text(encoding="utf-8").replace("# Figure captions", "## Figure legends", 1)
    final = (
        manuscript.rstrip()
        + "\n\n"
        + "## Tables\n\n"
        + tables
        + "\n\n"
        + captions
        + "\n"
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(final, encoding="utf-8")
    print(f"PASS_FINAL_CANONICAL_MANUSCRIPT {OUTPUT}")


if __name__ == "__main__":
    main()
