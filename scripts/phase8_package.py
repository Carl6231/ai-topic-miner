from __future__ import annotations

import csv
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
PKG = REPORTS / "manuscript_package_v1"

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
        "draft": (REPORTS / "manuscript_draft_v1.md").read_text(),
        "main": pd.read_csv(REPORTS / "final_main_results_table.csv"),
        "cases": pd.read_csv(REPORTS / "final_case_examples_table.csv"),
        "audit": pd.read_csv(REPORTS / "phase7_manual_case_audit.csv"),
        "pathway": (REPORTS / "publication_pathway_assessment.md").read_text(),
        "run_report": (REPORTS / "PHASE7_RUN_REPORT.md").read_text(),
        "claim_check": pd.read_csv(REPORTS / "phase7_claim_boundary_check.csv"),
    }


def fmt(value: float, digits: int = 1) -> str:
    if pd.isna(value):
        return "NA"
    return f"{value:.{digits}f}"


def df_to_markdown(df: pd.DataFrame) -> str:
    rendered = df.copy()
    for col in rendered.columns:
        rendered[col] = rendered[col].map(
            lambda x: ""
            if pd.isna(x)
            else (f"{x:.2f}" if isinstance(x, float) else str(x))
        )
    headers = list(rendered.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in rendered.iterrows():
        values = [str(row[col]).replace("\n", " ") for col in headers]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def compact_main_results(main: pd.DataFrame) -> str:
    cols = [
        "typology_v2",
        "n_countries",
        "median_under5_change",
        "median_under5_percent_change",
        "median_percap_co2e_change",
        "median_percap_co2e_percent_change",
        "median_energy_change",
        "median_energy_percent_change",
    ]
    return df_to_markdown(main[cols])


def compact_case_table(cases: pd.DataFrame) -> str:
    cols = [
        "country_name",
        "typology_v2",
        "main_evidence",
        "suggested_use_in_manuscript",
    ]
    return df_to_markdown(cases[cols])


def write_manuscript(data: dict[str, pd.DataFrame | str]) -> None:
    main = data["main"]
    cases = data["cases"]
    audit = data["audit"]

    low = main[main["typology_v2"] == "low_pressure_child_survival_gain"].iloc[0]
    pressure = main[main["typology_v2"] == "pressure_intensive_child_survival_gain"].iloc[0]
    transition = main[main["typology_v2"] == "transition_or_special_case"].iloc[0]

    low_cases = ", ".join(
        cases[
            (cases["typology_v2"] == "low_pressure_child_survival_gain")
            & (cases["suggested_use_in_manuscript"] == "main descriptive example")
        ]["country_name"].head(3)
    )
    pressure_cases = ", ".join(
        cases[
            (cases["typology_v2"] == "pressure_intensive_child_survival_gain")
            & (cases["suggested_use_in_manuscript"] == "main descriptive example")
        ]["country_name"].head(3)
    )
    transition_cases = ", ".join(
        cases[cases["typology_v2"] == "transition_or_special_case"][
            "country_name"
        ].head(3)
    )
    downgraded = ", ".join(
        audit[
            (audit["manual_review_needed"] == True)
            & (audit["include_as_main_example"] == False)
        ]["country_name"].head(8)
    )

    manuscript = f"""# {TITLE_EN}

## Title

{TITLE_EN}

Chinese title: {TITLE_ZH}

## Abstract

Child survival improved in many countries after 1990, but the carbon and energy pressure paths associated with these gains are heterogeneous. We prepared a conservative descriptive screening study using existing public country-year indicators already processed by the ai-topic-miner workflow. The primary outcome was under-5 mortality, and the primary pressure metric was per-capita CO2e excluding LULUCF. Energy use per capita was treated as a supporting pressure metric, and life expectancy at birth was retained as a supporting health outcome for interpretation. Annual total CO2 was not used as the main pressure metric because it is strongly affected by population scale and is less appropriate for cross-country pressure comparison. The main analysis excluded aggregate regions, countries with incomplete 1990 and 2023 endpoints, and South Sudan because the available endpoints are not comparable for this screening question. Among 138 retained countries, the typology separated {int(low['n_countries'])} low-pressure child survival gain cases, {int(pressure['n_countries'])} pressure-intensive cases, and {int(transition['n_countries'])} transition or special cases. Representative low-pressure cases included {low_cases}, while pressure-intensive contrast cases included {pressure_cases}. Transition cases such as {transition_cases} were retained as sensitivity cases and were not interpreted as replicable pathways. These results support a data note, policy data brief, or descriptive screening manuscript. They do not support causal interpretation, strict low-pressure conclusions, or claims about transferable national pathways.

## Keywords

child survival; under-5 mortality; carbon pressure; energy use; per-capita CO2e; public data; country typology; positive deviance; descriptive screening study; data note

## Introduction

Substantial reductions in under-5 mortality have been recorded across many countries since 1990 [citation needed]. At the same time, national development pathways differ in their associated carbon and energy pressure. A simple low-pressure narrative is therefore inadequate: some countries improved child survival while per-capita CO2e or energy use declined, some improved while pressure increased, and some apparent low-pressure pathways reflect transition-economy or special historical circumstances. A conservative screening framework can help distinguish these patterns before any deeper policy or historical interpretation is attempted.

This study asks how heterogeneous carbon and energy pressure paths are among countries with child survival gains from 1990 to 2023. The objective is not to estimate causal relationships, evaluate national policies, or claim novelty in the literature. Instead, the objective is to organize existing public indicators into a transparent typology, identify candidate cases for manual review, and clarify which cases require caution before being used in a manuscript or policy discussion.

## Methods

### Study Design

This work is a descriptive screening study using previously generated ai-topic-miner outputs. It is suitable as a data note, policy data brief, or conservative descriptive manuscript. No new data source, literature search, OpenAlex query, LLM API call, database, dashboard, vector store, or web application was added in Phase 8.

### Data Sources and Analysis Window

The package uses existing processed public indicator files from the local project, including World Bank indicator outputs and OWID country-year outputs already normalized in `data/processed/observations.csv`. The analysis window was 1990 to 2023. Endpoint comparisons used observed 1990 and 2023 values only; missing endpoints were not imputed or interpolated.

### Eligibility and Exclusions

The main analysis retained 138 real countries with complete endpoint coverage for the main variables. Aggregate regions were excluded from analysis. South Sudan was excluded because the relevant endpoint history is not comparable across the full 1990 to 2023 window: early endpoints do not represent a continuous South Sudan country series, and the energy endpoint begins too late for the main comparison. Countries with incomplete endpoints or unreliable percent-change denominators were excluded from the main evidence set or retained only for sensitivity interpretation.

### Variables

The primary outcome was under-5 mortality (`SH.DYN.MORT`), measured as deaths per 1,000 live births, with lower values interpreted as better child survival. The primary pressure metric was per-capita CO2e excluding LULUCF (`EN.GHG.CO2.PC.CE.AR5`), measured in tonnes of CO2e per capita. Energy use per capita (`EG.USE.PCAP.KG.OE`) was used as a supporting pressure metric. Life expectancy at birth (`SP.DYN.LE00.IN`) was retained as a supporting health outcome, but it was not the primary result variable in this package. Annual total CO2 was not used as the main pressure metric, because total emissions can primarily reflect population size and economic scale rather than per-person pressure.

### Derived Metrics and Typology

Endpoint changes were computed as 2023 values minus 1990 values. Percent changes were computed only when the 1990 denominator was present and non-zero. The Phase 6 efficiency indices were retained only as screening metrics that summarize health-gain magnitude relative to pressure change. They are not measures of causal efficiency and should not be interpreted as showing that a carbon or energy pathway produced a health outcome.

Countries were classified into three manuscript-facing categories. Low-pressure child survival gain cases had under-5 mortality improvement with flat, declining, or comparatively modest per-capita pressure changes. Pressure-intensive child survival gain cases had under-5 mortality improvement accompanied by material per-capita CO2e pressure increases. Transition or special cases had patterns that may reflect deindustrialization, state transition, conflict, measurement issues, or other special historical context. The third category is retained to make sensitivity visible, but it is not treated as a set of transferable pathways.

### Manual Case Review

Manual review flags were built from endpoint completeness, typology, peer-adjusted positive-deviance score, pressure denominator caveats, and country-specific context noted in earlier phases. Romania, Czechia, and the United States were retained as candidate low-pressure examples for manual review. Luxembourg and Gabon were listed as possible examples but require additional checking before being used prominently. Angola, Niger, Haiti, and Yemen were downgraded from main-example use because of conflict, fragility, denominator, or endpoint-context concerns. Estonia, Azerbaijan, Georgia, Armenia, and Moldova were retained only as transition or sensitivity cases.

## Results

### Study Sample and Main Typology

The final main analysis included 138 countries with complete endpoint evidence. The screen identified {int(low['n_countries'])} low-pressure child survival gain cases, {int(pressure['n_countries'])} pressure-intensive child survival gain cases, and {int(transition['n_countries'])} transition or special cases. Median under-5 mortality change was {fmt(low['median_under5_change'])} deaths per 1,000 live births in the low-pressure group, {fmt(pressure['median_under5_change'])} in the pressure-intensive group, and {fmt(transition['median_under5_change'])} in the transition or special-case group. Median per-capita CO2e change was {fmt(low['median_percap_co2e_change'], 2)} tonnes in the low-pressure group, {fmt(pressure['median_percap_co2e_change'], 2)} tonnes in the pressure-intensive group, and {fmt(transition['median_percap_co2e_change'], 2)} tonnes in the transition or special-case group.

### Low-Pressure Candidate Cases

Candidate low-pressure examples included {low_cases}. These countries showed child survival gains alongside declining or lower per-capita pressure trajectories in the endpoint screen. They are useful as descriptive examples of heterogeneity, but they require manual checking of country context, indicator definitions, and within-period trajectories before being used as lead manuscript examples.

### Pressure-Intensive Contrast Cases

Pressure-intensive contrast cases included {pressure_cases}. These cases are important because they show that large child survival gains can appear alongside rising per-capita CO2e pressure. They prevent the manuscript from overstating the low-pressure pathway and help keep the interpretation descriptive.

### Transition and Sensitivity Cases

Transition and special cases included {transition_cases}. These cases often show large declines in per-capita CO2e or energy use, but the pattern may reflect post-Soviet transition, deindustrialization, state transformation, or other special historical context. They should be presented as sensitivity cases and not as generalizable pathways.

### Manual Downgrades

The manual case audit downgraded or reserved several high-scoring countries for sensitivity-only use, including {downgraded}. These downgrades are central to the manuscript boundary: a high screening score is not sufficient to make a country a main example.

## Discussion

The main contribution of this package is a conservative typology of carbon and energy pressure heterogeneity associated with child survival gains. The results support the conclusion that child survival improvements from 1990 to 2023 occurred across multiple pressure pathways. A low-pressure group exists, but it is not the whole story. A similarly large pressure-intensive group exists, and transition or special cases require separate interpretation.

This framing is useful because it avoids two overstatements. First, it avoids treating correlation or endpoint co-movement as mechanism. Second, it avoids treating all apparent low-pressure cases as policy-relevant examples. The typology should be read as a screening tool that identifies candidate cases warranting further investigation. It does not replace historical review, policy analysis, or statistical designs with explicit covariate adjustment.

## Limitations

This package is descriptive and endpoint-based. It does not estimate causal relationships and does not evaluate whether carbon or energy pressure changes explain mortality changes. It does not claim strict separation between health gains and pressure, and it does not claim that any country represents a transferable pathway. The analysis relies on public indicator definitions and may inherit cross-country comparability limits. Endpoint comparisons can miss within-period reversals or shocks. Energy and CO2e metrics may have different reporting coverage and definitions. Efficiency indices are screening metrics only and are not causal efficiency measures. Transition and special cases require a separate interpretive framework before they can be discussed in detail.

## Conclusion

The evidence supports a conservative manuscript package on heterogeneous carbon and energy pressure patterns associated with child survival gains. The most appropriate outputs are a descriptive screening study, data note, or policy data brief. Formal manuscript development should proceed only with manual checks of endpoint values, country context, figure choices, and real citations.

## Data and Code Availability

All tables and manuscript files in this package were generated from existing local ai-topic-miner outputs. Key source files include `reports/final_main_results_table.csv`, `reports/final_case_examples_table.csv`, `reports/phase7_manual_case_audit.csv`, `reports/phase6_derived_metrics.csv`, and `reports/phase6_positive_deviance.csv`. No new data source was added in Phase 8. The local generation script is `scripts/phase8_package.py`.

## Figure Legends

Figure legends are provided separately in `reports/manuscript_package_v1/figure_legends.md`.

## Table Legends

Table legends and table placement notes are provided separately in `reports/manuscript_package_v1/tables_for_manuscript.md`.
"""
    (PKG / "manuscript_polished_v1.md").write_text(manuscript)


def write_tables(data: dict[str, pd.DataFrame | str]) -> None:
    main = data["main"]
    cases = data["cases"]
    audit = data["audit"]
    claim_check = data["claim_check"]

    content = f"""# Tables for Manuscript

## Table 1: Study Sample and Typology Summary

Source file: `reports/final_main_results_table.csv`.

Placement: Main text.

Purpose: This table summarizes the final 138-country analysis sample by manuscript-facing typology. It should be the first results table because it gives the reader the sample size, the three country-pathway categories, and the median endpoint changes behind the manuscript's central descriptive claim.

Core fields: `typology_v2`, `n_countries`, `median_under5_change`, `median_under5_percent_change`, `median_percap_co2e_change`, `median_percap_co2e_percent_change`, `median_energy_change`, and `median_energy_percent_change`.

Preview:

{compact_main_results(main)}

## Table 2: Main Typology Results

Source file: `reports/final_main_results_table.csv`.

Placement: Main text or extended main table, depending on journal length.

Purpose: This table explains what each typology means and gives the caveat that should accompany each category. It is important because the transition/special category must not be interpreted as a transferable pathway.

Core fields: `typology_v2`, `representative_countries`, `interpretation`, and `caveat`.

Suggested use: Use a shortened version in the main manuscript and retain the full wording in supplementary material if the main text table becomes too wide.

## Table 3: Representative Country Examples

Source file: `reports/final_case_examples_table.csv`.

Placement: Main text, with only 6 to 8 rows if word or page limits are strict.

Purpose: This table gives country examples for the low-pressure and pressure-intensive pathways, plus sensitivity-only transition cases. It should not be used to rank countries as policy leaders. The table is a case-selection aid for manual review.

Core fields: `country_name`, `typology_v2`, `main_evidence`, `caveat`, and `suggested_use_in_manuscript`.

Preview:

{compact_case_table(cases)}

## Supplementary Table 1: Manual Case Audit

Source file: `reports/phase7_manual_case_audit.csv`.

Placement: Supplementary material.

Purpose: This table documents endpoint values and manual downgrade decisions for selected top cases. It is the transparency table that shows why Angola, Niger, Haiti, Yemen, and transition-economy cases should not be used as lead evidence without further human review.

Core fields: `country_code`, `country_name`, `typology_v2`, `positive_deviance_score`, `under5_start_value`, `under5_end_value`, `co2e_start_value`, `co2e_end_value`, `energy_start_value`, `energy_end_value`, `endpoint_completeness`, `caveat_flags`, `include_as_main_example`, and `include_as_sensitivity_only`.

Rows in source file: {len(audit)}.

## Supplementary Table 2: Claim Boundary Check

Source files: `reports/phase7_claim_boundary_check.csv` and `reports/manuscript_package_v1/claim_boundary_audit_v2.csv`.

Placement: Supplementary material or internal audit appendix.

Purpose: This table documents automated checks for high-risk wording in the manuscript package. It is not a statistical result table; it is a writing-quality and claim-boundary audit.

Core fields: `file`, `phrase`, `line_or_context`, `status`, and `suggested_revision`.

Phase 7 check status: {', '.join(sorted(claim_check['pass_fail'].unique()))}.
"""
    (PKG / "tables_for_manuscript.md").write_text(content)


def write_figures() -> None:
    content = """# Figure Legends

## Figure 1. Efficiency frontier scatter

File: `reports/phase6_innovation_figures/efficiency_frontier_scatter.png`.

This figure displays the descriptive relationship between under-5 mortality improvement and per-capita CO2e pressure change across the final analysis countries. The x-axis represents the pressure metric used for screening, and the y-axis represents child survival gain or its derived endpoint change. Countries should be interpreted as candidate cases within a descriptive typology, not as evidence of causal relationships. The efficiency index shown in this figure is a screening metric only and does not measure causal efficiency.

## Figure 2. Typology v2 summary bar

File: `reports/phase6_innovation_figures/typology_v2_summary_bar.png`.

This bar plot summarizes the number of countries in each manuscript-facing typology: low-pressure child survival gain, pressure-intensive child survival gain, and transition or special case. The figure supports the main descriptive result that the 138-country sample does not follow a single pressure pathway. The categories are screening labels and should not be read as evidence that a specific policy pathway produced health gains.

## Figure 3. Peer-adjusted positive-deviance plot

File: `reports/phase6_innovation_figures/peer_adjusted_positive_deviance_plot.png`.

This figure shows countries ranked or positioned by peer-adjusted positive-deviance scores relative to region and income-group comparisons. The score is designed to prioritize manual case review, not to identify national pathways as transferable examples. Transition and special cases should be visually marked or discussed separately because their pressure trajectories may reflect historical or structural context.

## Figure 4. Representative country trajectories

File: `reports/phase6_innovation_figures/representative_country_trajectories_v2.png`.

This figure shows time trajectories for selected representative countries across child survival and pressure metrics. It helps readers see that endpoint changes may hide within-period variation. The trajectories remain descriptive; they do not establish why mortality or pressure changed.

## Figure 5. Sensitivity and exclusion comparison

File: `reports/phase6_innovation_figures/sensitivity_exclusion_comparison_v2.png`.

This figure compares the main typology or candidate pattern before and after key exclusions or sensitivity decisions. It is intended to make the South Sudan exclusion, aggregate exclusion, endpoint-completeness rules, and transition/special-case handling transparent. The figure supports robustness communication but does not support causal interpretation.

## Figure 6. Child mortality versus per-capita CO2 typology scatter

File: `reports/phase5_final_figures/child_mortality_vs_percap_co2_typology_scatter.png`.

This Phase 5 figure remains suitable as a supporting visual because it displays endpoint changes in under-5 mortality against per-capita CO2e pressure changes by typology. It should be used as a descriptive scatter plot and should not be described as showing policy mechanisms. Countries with transition or special-case labels should remain visually or textually separated.

## Figure 7. Child mortality versus energy typology scatter

File: `reports/phase5_final_figures/child_mortality_vs_energy_typology_scatter.png`.

This Phase 5 figure displays endpoint changes in under-5 mortality against energy use per capita. It is useful for showing whether the supporting pressure metric tells a similar or different story from the primary per-capita CO2e metric. It is descriptive and should not be used to infer causal relationships.

## Figure 8. Typology country examples trajectory

File: `reports/phase5_final_figures/typology_country_examples_trajectory.png`.

This figure shows example country trajectories selected from the Phase 5 typology. It is appropriate for supplementary material or a policy brief because it helps readers inspect whether endpoint categories are consistent with the full time path. The figure should be paired with manual case caveats for Angola, Niger, Haiti, Yemen, and transition/special cases.

## Figure 9. Main versus sensitivity comparison

File: `reports/phase5_final_figures/main_vs_sensitivity_comparison.png`.

This figure compares the main analysis with sensitivity handling. It is useful for documenting how exclusions and transition-case treatment affect the final pattern. The figure is not a test of mechanism; it is an audit visual for transparency.
"""
    (PKG / "figure_legends.md").write_text(content)


def scan_claims(files: list[Path]) -> pd.DataFrame:
    rows = []
    for path in files:
        lines = path.read_text().splitlines()
        for phrase in BANNED_PHRASES:
            phrase_lower = phrase.lower()
            matches = []
            for idx, line in enumerate(lines, start=1):
                line_lower = line.lower()
                if phrase in ["caused", "proved"]:
                    hit = bool(re.search(rf"\b{re.escape(phrase_lower)}\b", line_lower))
                else:
                    hit = phrase_lower in line_lower
                if hit:
                    matches.append(f"line {idx}: {line.strip()[:180]}")
            if matches:
                rows.append(
                    {
                        "file": path.name,
                        "phrase": phrase,
                        "line_or_context": " | ".join(matches),
                        "status": "FLAG",
                        "suggested_revision": "Replace with descriptive association or screening language.",
                    }
                )
            else:
                rows.append(
                    {
                        "file": path.name,
                        "phrase": phrase,
                        "line_or_context": "",
                        "status": "PASS",
                        "suggested_revision": "",
                    }
                )
    return pd.DataFrame(rows)


def write_checklist() -> None:
    content = """# Author Action Checklist

Before formal polishing or submission targeting, complete these manual checks.

1. Verify the primary pressure metric definition: per-capita CO2e excluding LULUCF (`EN.GHG.CO2.PC.CE.AR5`).
2. Verify World Bank and OWID endpoint values for all main examples against the current public source pages or downloaded raw files.
3. Check whether Romania, Czechia, and the United States are appropriate lead examples after reviewing country context and within-period trajectories.
4. Decide whether Luxembourg and Gabon should remain in the manuscript examples or be downgraded to supplementary examples.
5. Confirm that Angola, Niger, Haiti, and Yemen are not used as lead examples because of conflict, fragility, denominator, or endpoint-context concerns.
6. Confirm that Estonia, Azerbaijan, Georgia, Armenia, and Moldova are used only as transition or sensitivity cases.
7. Add real citations for child survival trends, carbon and energy pressure metrics, public-data limitations, and typology or positive-deviance framing.
8. Decide the intended article type before journal or outlet selection: data note, policy data brief, or descriptive screening study.
9. Re-check all figure labels after selecting the final figure set.
10. Re-run `claim_boundary_audit_v2.csv` after any manual edits to the manuscript or figure legends.
"""
    (PKG / "author_action_checklist.md").write_text(content)


def write_cover_note() -> None:
    content = f"""# Internal Review Cover Note

## 课题研究什么

本课题研究 1990-2023 年间儿童健康改善与碳/能源压力变化之间的路径异质性。核心问题不是证明某种路径优越，而是用公开国家年度指标筛查：哪些国家在 5 岁以下儿童死亡率下降的同时，人均 CO2e 或能源压力下降、持平或上升。

## 已经完成哪些数据和审计

项目已经完成 MVP 下载、国家/地区过滤、统一分析时间窗、候选题质量审计、endpoint 核验、South Sudan 硬排除、转型经济敏感性、Phase 6 派生指标、正偏离筛查，以及 Phase 7 人工案例核查表。当前主分析保留 138 个 endpoint 完整国家，分为 62 个低压力儿童健康改善案例、61 个压力密集型案例、15 个转型或特殊案例。

## 当前能支持什么结论

当前结果可以支持一个保守结论：儿童健康改善伴随的碳/能源压力路径高度异质。可以写成 descriptive screening study、data note 或 policy data brief。可以把 Romania、Czechia、United States 等作为候选主例进行人工核查，也可以把 Nepal、Bangladesh、Zambia、Ethiopia 等作为压力密集型对照案例。

## 不能支持什么结论

当前结果不能支持因果解释，不能说碳或能源路径解释了儿童死亡率变化，也不能说某个国家代表可复制的政策路径。不能把 transition/special cases 当成一般发展路径。不能把 South Sudan 纳入主分析，因为端点不可比。不能把 annual total CO2 当作主压力指标。

## 适合投/发布成什么类型

最适合的形式是 data note、policy data brief 或保守的 descriptive screening study。若要升格为更强的传统原创研究，需要补充真实文献引用、国家背景核查、更多协变量、方法设计和人工解释框架。

## 下一步人工需要补什么

下一步应人工核对主 pressure metric 定义、World Bank/OWID endpoint 值、主例国家合理性、Luxembourg 和 Gabon 是否降级、Angola/Niger/Haiti/Yemen 的敏感性处理、后苏联/转型经济案例的边界，并补充真实文献引用。完成这些后，再决定目标文章类型和投稿/发布路径。
"""
    (PKG / "cover_note_for_internal_review.md").write_text(content)


def main() -> None:
    PKG.mkdir(parents=True, exist_ok=True)
    data = read_inputs()
    write_manuscript(data)
    write_tables(data)
    write_figures()
    write_checklist()
    write_cover_note()

    audit = scan_claims(
        [
            PKG / "manuscript_polished_v1.md",
            PKG / "tables_for_manuscript.md",
            PKG / "figure_legends.md",
        ]
    )
    audit.to_csv(PKG / "claim_boundary_audit_v2.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    flags = audit[audit["status"] != "PASS"]
    if not flags.empty:
        raise SystemExit(flags.to_string(index=False))

    print("Wrote manuscript package:")
    for path in [
        "manuscript_polished_v1.md",
        "tables_for_manuscript.md",
        "figure_legends.md",
        "claim_boundary_audit_v2.csv",
        "author_action_checklist.md",
        "cover_note_for_internal_review.md",
    ]:
        print(f"- reports/manuscript_package_v1/{path}")


if __name__ == "__main__":
    main()
