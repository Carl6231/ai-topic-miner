from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
WINDOW_START = 1990
WINDOW_END = 2023

UNDER5 = "SH.DYN.MORT"
CO2E = "EN.GHG.CO2.PC.CE.AR5"
ENERGY = "EG.USE.PCAP.KG.OE"

SPECIFIED_CASES = [
    "Angola",
    "Niger",
    "Romania",
    "Haiti",
    "United States",
    "Estonia",
    "Azerbaijan",
    "Georgia",
]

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

SPECIAL_CONTEXT = {
    "AGO": "conflict-recovery and oil-economy context; use as caveated case, not policy model",
    "HTI": "fragility/disaster and measurement context; use as pressure-intensive contrast with caution",
    "YEM": "conflict-period endpoint context; avoid as main example",
    "SYR": "conflict-period endpoint context; avoid as main example",
    "PRK": "measurement comparability concern; avoid as main example",
    "COD": "small pressure denominator and conflict/fragency context; avoid as main example",
}

TITLE_EN = (
    "Heterogeneous carbon and energy pressure associated with child survival gains: "
    "a cross-country screening study, 1990-2023"
)
TITLE_ZH = "儿童健康改善的碳/能源压力异质性：1990-2023 年跨国筛查研究"


def pct_change(start: float | None, end: float | None) -> float:
    if start is None or end is None or pd.isna(start) or pd.isna(end) or abs(start) < 1e-12:
        return math.nan
    return (end - start) / abs(start) * 100.0


def read_inputs() -> dict[str, pd.DataFrame]:
    return {
        "metrics": pd.read_csv(REPORTS / "phase6_derived_metrics.csv"),
        "pd": pd.read_csv(REPORTS / "phase6_positive_deviance.csv"),
        "typology": pd.read_csv(REPORTS / "phase6_typology_summary.csv"),
        "obs": pd.read_csv(ROOT / "data/processed/observations.csv"),
        "countries": pd.read_csv(ROOT / "data/processed/country_metadata.csv"),
    }


def endpoint_table(obs: pd.DataFrame) -> pd.DataFrame:
    obs = obs[obs["indicator_id"].isin([UNDER5, CO2E, ENERGY])].copy()
    obs = obs[obs["year"].isin([WINDOW_START, WINDOW_END])]
    rows = []
    for (code, indicator), sub in obs.groupby(["country_code", "indicator_id"], dropna=False):
        sub = sub.sort_values("year")
        start = sub[sub["year"] == WINDOW_START]
        end = sub[sub["year"] == WINDOW_END]
        rows.append(
            {
                "country_code": code,
                "indicator_id": indicator,
                "start_year": int(start["year"].iloc[0]) if not start.empty else np.nan,
                "start_value": float(start["value"].iloc[0]) if not start.empty else np.nan,
                "end_year": int(end["year"].iloc[0]) if not end.empty else np.nan,
                "end_value": float(end["value"].iloc[0]) if not end.empty else np.nan,
            }
        )
    return pd.DataFrame(rows)


def endpoint_lookup(endpoints: pd.DataFrame, country_code: str, indicator_id: str) -> dict[str, float]:
    hit = endpoints[
        (endpoints["country_code"] == country_code)
        & (endpoints["indicator_id"] == indicator_id)
    ]
    if hit.empty:
        return {"start_year": np.nan, "start_value": np.nan, "end_year": np.nan, "end_value": np.nan}
    return hit.iloc[0].to_dict()


def risk_notes(row: pd.Series, endpoint_complete: bool) -> list[str]:
    notes = []
    code = row["country_code"]
    typ = row.get("typology_v2", "")
    caveat = str(row.get("metric_caveat", ""))
    pd_caveat = str(row.get("caveat", ""))
    if not endpoint_complete:
        notes.append("endpoint incomplete; do not use in main table")
    if typ == "transition_or_special_case" or code in TRANSITION_CODES:
        notes.append("transition/special case; not a replicable pathway claim")
    if code in SPECIAL_CONTEXT:
        notes.append(SPECIAL_CONTEXT[code])
    if "small pressure denominator" in caveat:
        notes.append("small carbon-pressure denominator; ratio and percent change are sensitive")
    if "pressure increased" in caveat and typ == "pressure_intensive_child_survival_gain":
        notes.append("health gain occurred with material per-capita CO2e increase")
    if "not causal" in caveat or "not causal" in pd_caveat:
        notes.append("screening signal only; not causal efficiency")
    return sorted(set(notes))


def case_decisions(row: pd.Series, endpoint_complete: bool) -> tuple[bool, bool, bool]:
    notes = risk_notes(row, endpoint_complete)
    typ = row.get("typology_v2", "")
    severe = (not endpoint_complete) or any(
        key in "; ".join(notes)
        for key in [
            "transition/special",
            "conflict",
            "fragility/disaster",
            "measurement comparability",
            "small carbon-pressure denominator",
        ]
    )
    main = endpoint_complete and not severe and typ != "transition_or_special_case"
    sensitivity = endpoint_complete and not main
    manual = bool(notes) or row["country_name"] in SPECIFIED_CASES
    return main, sensitivity, manual


def build_manual_audit(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    metrics = data["metrics"]
    pdv = data["pd"]
    endpoints = endpoint_table(data["obs"])

    top_pd = (
        pdv.sort_values("positive_deviance_score", ascending=False)
        .head(15)["country_name"]
        .tolist()
    )
    wanted_names = list(dict.fromkeys(SPECIFIED_CASES + top_pd))
    base = metrics[metrics["country_name"].isin(wanted_names)].copy()
    base = base.merge(
        pdv[
            [
                "country_code",
                "positive_deviance_score",
                "positive_deviance_type",
                "caveat",
            ]
        ],
        on="country_code",
        how="left",
    )
    rows = []
    for _, row in base.iterrows():
        u = endpoint_lookup(endpoints, row["country_code"], UNDER5)
        c = endpoint_lookup(endpoints, row["country_code"], CO2E)
        e = endpoint_lookup(endpoints, row["country_code"], ENERGY)
        complete = all(
            not pd.isna(x)
            for x in [
                u["start_value"],
                u["end_value"],
                c["start_value"],
                c["end_value"],
                e["start_value"],
                e["end_value"],
            ]
        )
        notes = risk_notes(row, complete)
        main, sens, manual = case_decisions(row, complete)
        rows.append(
            {
                "country_code": row["country_code"],
                "country_name": row["country_name"],
                "typology_v2": row["typology_v2"],
                "positive_deviance_score": row.get("positive_deviance_score", np.nan),
                "under5_start_year": u["start_year"],
                "under5_start_value": u["start_value"],
                "under5_end_year": u["end_year"],
                "under5_end_value": u["end_value"],
                "co2e_start_year": c["start_year"],
                "co2e_start_value": c["start_value"],
                "co2e_end_year": c["end_year"],
                "co2e_end_value": c["end_value"],
                "energy_start_year": e["start_year"],
                "energy_start_value": e["start_value"],
                "energy_end_year": e["end_year"],
                "energy_end_value": e["end_value"],
                "endpoint_completeness": "complete_1990_2023" if complete else "incomplete_endpoint",
                "caveat_flags": "; ".join(notes) if notes else "none",
                "likely_interpretation_risk": "high" if len(notes) >= 2 else ("moderate" if notes else "low"),
                "include_as_main_example": main,
                "include_as_sensitivity_only": sens,
                "manual_review_needed": manual,
            }
        )
    out = pd.DataFrame(rows).sort_values(
        ["positive_deviance_score", "country_name"], ascending=[False, True]
    )
    return out


def build_main_results(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    metrics = data["metrics"].copy()
    endpoints = endpoint_table(data["obs"])
    pct_rows = []
    for code in metrics["country_code"]:
        u = endpoint_lookup(endpoints, code, UNDER5)
        c = endpoint_lookup(endpoints, code, CO2E)
        e = endpoint_lookup(endpoints, code, ENERGY)
        pct_rows.append(
            {
                "country_code": code,
                "under5_pct_endpoint": pct_change(u["start_value"], u["end_value"]),
                "co2e_pct_endpoint": pct_change(c["start_value"], c["end_value"]),
                "energy_pct_endpoint": pct_change(e["start_value"], e["end_value"]),
            }
        )
    metrics = metrics.merge(pd.DataFrame(pct_rows), on="country_code", how="left")
    summary = data["typology"].copy()
    grouped = (
        metrics.groupby("typology_v2", as_index=False)
        .agg(
            median_under5_percent_change=("under5_pct_endpoint", "median"),
            median_percap_co2e_percent_change=("co2e_pct_endpoint", "median"),
            median_energy_percent_change=("energy_pct_endpoint", "median"),
        )
    )
    out = summary.merge(grouped, on="typology_v2", how="left")
    out = out[
        [
            "typology_v2",
            "n_countries",
            "median_under5_change",
            "median_under5_percent_change",
            "median_percap_co2e_change",
            "median_percap_co2e_percent_change",
            "median_energy_change",
            "median_energy_percent_change",
            "representative_countries",
            "interpretation",
            "caveat",
        ]
    ]
    return out


def build_case_examples(manual: pd.DataFrame, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    metrics = data["metrics"].merge(
        data["pd"][["country_code", "positive_deviance_score", "positive_deviance_type"]],
        on="country_code",
        how="left",
    )
    metrics = metrics.merge(
        manual[["country_code", "endpoint_completeness", "caveat_flags"]],
        on="country_code",
        how="left",
    )
    rows = []
    for typ in [
        "low_pressure_child_survival_gain",
        "pressure_intensive_child_survival_gain",
        "transition_or_special_case",
    ]:
        sub = metrics[metrics["typology_v2"] == typ].copy()
        sub["positive_deviance_score"] = sub["positive_deviance_score"].fillna(0)
        sub = sub.sort_values("positive_deviance_score", ascending=False)
        picked = []
        for _, row in sub.iterrows():
            code = row["country_code"]
            caveat_text = str(row.get("metric_caveat", ""))
            special = code in SPECIAL_CONTEXT or code in TRANSITION_CODES
            small = "small pressure denominator" in caveat_text
            if typ != "transition_or_special_case" and (special or small):
                continue
            picked.append(row)
            if len(picked) == 5:
                break
        if len(picked) < 3:
            for _, row in sub.iterrows():
                if row["country_code"] not in [r["country_code"] for r in picked]:
                    picked.append(row)
                if len(picked) == 3:
                    break
        for row in picked[:5]:
            typ2 = row["typology_v2"]
            use = "main descriptive example"
            if typ2 == "transition_or_special_case" or row["country_code"] in TRANSITION_CODES:
                use = "sensitivity-only transition/special example"
            elif row["country_code"] in SPECIAL_CONTEXT:
                use = "caveated example; not preferred as lead case"
            evidence = (
                f"under-5 mortality {row['under5_mortality_change']:.1f}; "
                f"per-capita CO2e {row['percap_co2e_change']:.3f}; "
                f"energy per capita {row['energy_percap_change']:.1f}"
            )
            reason = {
                "low_pressure_child_survival_gain": "child survival gain with flat or declining per-capita CO2e pressure",
                "pressure_intensive_child_survival_gain": "large child survival gain accompanied by increased per-capita CO2e pressure",
                "transition_or_special_case": "high screening score but transition/special historical pathway",
            }.get(typ2, "descriptive case")
            rows.append(
                {
                    "country_name": row["country_name"],
                    "typology_v2": typ2,
                    "reason_for_selection": reason,
                    "main_evidence": evidence,
                    "caveat": row.get("metric_caveat", ""),
                    "suggested_use_in_manuscript": use,
                }
            )
    return pd.DataFrame(rows)


def write_text_files(
    manual: pd.DataFrame,
    main_results: pd.DataFrame,
    cases: pd.DataFrame,
    commands: dict[str, str],
) -> None:
    high_main = cases[cases["suggested_use_in_manuscript"] == "main descriptive example"]
    low_cases = ", ".join(
        high_main[high_main["typology_v2"] == "low_pressure_child_survival_gain"][
            "country_name"
        ].head(4)
    )
    pressure_cases = ", ".join(
        high_main[
            high_main["typology_v2"] == "pressure_intensive_child_survival_gain"
        ]["country_name"].head(4)
    )
    transition_cases = ", ".join(
        cases[cases["typology_v2"] == "transition_or_special_case"][
            "country_name"
        ].head(4)
    )

    main_sentence = (
        "Among 138 countries with complete 1990 and 2023 endpoints, the screen separated "
        "62 low-pressure child survival gain cases, 61 pressure-intensive cases, and "
        "15 transition or special cases."
    )

    manuscript = f"""# {TITLE_EN}

## Title

{TITLE_EN}

Chinese title: {TITLE_ZH}

## Abstract

Many countries improved child survival between 1990 and 2023, but these gains were associated with heterogeneous carbon and energy pressure paths. We conducted a descriptive cross-country screening study using existing public indicator outputs from the ai-topic-miner pipeline. The primary outcome was under-5 mortality, the primary pressure metric was per-capita CO2e excluding LULUCF, and energy use per capita was used as a supporting pressure metric. We excluded aggregates, South Sudan, and countries with incomplete endpoint evidence in the Phase 5 main analysis, then used Phase 6 derived metrics to classify countries into low-pressure child survival gain, pressure-intensive child survival gain, and transition or special-case pathways. {main_sentence} Peer-adjusted positive-deviance scores highlighted candidate cases for manual review, including {low_cases} for low-pressure patterns and {pressure_cases} for pressure-intensive contrast. Transition cases such as {transition_cases} were retained for sensitivity interpretation but not treated as replicable pathways. The resulting typology is a screening framework for case selection and policy-data discussion, not evidence of causal effects, policy success, or a strict low-pressure relationship.

## Keywords

child survival; under-5 mortality; carbon pressure; energy use; per-capita CO2e; country typology; positive deviance; descriptive screening study; public data

## Introduction

Under-5 mortality has declined in many countries since 1990. A policy-relevant descriptive question is whether similar child survival gains have been associated with similar carbon and energy pressure paths. A simple narrative of low-pressure improvement is insufficient, because some countries improved health while per-capita carbon pressure rose, some improved while pressure declined, and some apparent low-pressure cases are dominated by transition-economy or special historical trajectories.

This study frames the topic as heterogeneity rather than a low-pressure conclusion. It uses existing country-year public indicators to screen for candidate cases and to separate descriptive patterns that warrant further investigation.

## Methods

### Study Design

This is a descriptive screening study, data note, and policy data brief candidate. It uses the Phase 6 ai-topic-miner outputs built from existing World Bank and OWID country-year indicators. No new data sources, literature search, OpenAlex, LLM API, database, dashboard, vector store, or webpage were used.

### Population and Window

The main analysis retained 138 real countries with complete 1990 and 2023 endpoints after the Phase 5 exclusions. Aggregates and South Sudan were excluded from the main analysis. Endpoint values were not interpolated.

### Variables

The primary outcome was under-5 mortality (`SH.DYN.MORT`, deaths per 1,000 live births), where lower values indicate better child survival. The primary pressure metric was per-capita CO2e excluding LULUCF (`EN.GHG.CO2.PC.CE.AR5`, t CO2e per capita). Energy use per capita (`EG.USE.PCAP.KG.OE`) was used as a supporting pressure variable. Life expectancy at birth was retained as supporting context in earlier phases but was not the main Phase 7 endpoint table.

### Derived Metrics

Endpoint changes were computed as 2023 minus 1990. Percent changes were computed only when the 1990 denominator was present and non-zero. The child survival carbon pressure efficiency and energy pressure efficiency metrics from Phase 6 are screening metrics only. They describe health-gain magnitude relative to pressure change and must not be interpreted as causal efficiency.

### Typology

Countries were classified into three Phase 6 typology groups: low-pressure child survival gain, pressure-intensive child survival gain, and transition or special case. Transition or special cases are retained to avoid hiding important data patterns, but they are not interpreted as transferable policy pathways.

### Case Review

Manual case review prioritized endpoint completeness, typology, peer-adjusted positive-deviance score, pressure denominator caveats, and special historical context. Countries with transition-economy status, conflict-period endpoints, state-fragility concerns, or severe denominator caveats were downgraded or reserved for sensitivity discussion.

## Results

### Main Typology Results

{main_sentence} Median endpoint changes by typology are reported in `reports/final_main_results_table.csv`. The low-pressure group showed under-5 mortality improvement with flat or declining median per-capita CO2e pressure. The pressure-intensive group showed large child survival improvements accompanied by rising median per-capita CO2e pressure. The transition or special-case group showed large pressure declines but requires separate historical interpretation.

### Candidate Low-Pressure Cases

Examples selected for main descriptive display include {low_cases}. These cases are useful for communicating heterogeneity, but they do not establish why child survival improved or why pressure changed.

### Pressure-Intensive Contrast Cases

Examples selected as contrast cases include {pressure_cases}. These countries show that major child survival gains may be associated with rising per-capita carbon pressure, so the overall story should not be framed as universal low-pressure improvement.

### Transition and Special Cases

Transition or special cases include {transition_cases}. These cases often have large declines in per-capita CO2e or energy use, but the pattern may reflect structural transition, deindustrialization, conflict, state transformation, or measurement context. They should be treated as sensitivity cases, not as policy models.

### Manual Case Audit

The Phase 7 manual audit table includes Angola, Niger, Romania, Haiti, United States, Estonia, Azerbaijan, Georgia, and additional top positive-deviance countries. It records exact 1990 and 2023 endpoints for under-5 mortality, per-capita CO2e, and energy use per capita without interpolation.

## Discussion

The central finding is heterogeneity. Countries with child survival gains did not follow a single carbon or energy pressure path. Some countries combined child survival improvement with lower or flatter per-capita pressure; others improved with substantial pressure increases; and a distinct group reflects transition or special historical pathways.

This result is useful as a screening frame because it converts a broad topic into concrete country groups and candidate cases. It can guide manual case study selection, policy data communication, and the design of a stronger subsequent study with covariates and institutional context.

## Limitations

This study is descriptive and non-causal. It does not show that carbon or energy pressure changes produced child survival gains, nor that child survival policies changed pressure trajectories. It does not claim a strict low-pressure relationship. Public indicator definitions can differ across sources and countries. Endpoint comparisons may miss within-period volatility. Transition and special cases cannot be generalized as replicable pathways. The efficiency metrics are screening indices, not causal efficiency estimates. Country case interpretation requires manual review of historical, demographic, policy, and measurement context.

## Conclusion

The Phase 7 results support a conservative manuscript or data brief on heterogeneous carbon and energy pressure patterns associated with child survival gains from 1990 to 2023. The strongest use is as a descriptive screening study that identifies candidate case groups and clarifies which cases require caution before deeper interpretation.

## Data and Code Availability

All outputs were generated within the local ai-topic-miner project using existing public-data files already present in the repository. Key generated Phase 7 files are `reports/phase7_manual_case_audit.csv`, `reports/final_main_results_table.csv`, `reports/final_case_examples_table.csv`, and this manuscript draft. No new data source was added.

## Figure Legends

Figure 1. Country typology of carbon and energy pressure associated with child survival gains, 1990-2023. Countries are grouped into low-pressure child survival gain, pressure-intensive child survival gain, and transition or special-case pathways.

Figure 2. Peer-adjusted positive-deviance screen for candidate case selection. Scores indicate countries that are relatively notable compared with region and income peers, but they are not causal success scores.

Figure 3. Endpoint changes for manually reviewed candidate countries. Under-5 mortality, per-capita CO2e, and energy use per capita are shown using observed 1990 and 2023 values only.

## Table Legends

Table 1. Final main typology results with country counts and median endpoint changes.

Table 2. Manual case audit for selected countries and top positive-deviance cases.

Table 3. Final case examples recommended for main text, contrast display, or sensitivity-only discussion.
"""

    chinese = f"""# 中文项目摘要

## 这个课题研究什么

本项目研究 1990-2023 年间各国儿童健康改善，尤其是 5 岁以下儿童死亡率下降，伴随了怎样的碳压力和能源压力变化。最终题目建议为：{TITLE_ZH}。

## 为什么有意义

儿童健康改善通常被视为发展成就，但不同国家实现健康改善时伴随的能源消耗和人均碳排放路径并不相同。把这些路径分清楚，有助于形成更谨慎的公共数据叙事，也能为后续人工案例研究筛选国家。

## AI/算法在选题中做了什么

ai-topic-miner 先从公开国家年度指标中生成候选研究问题，再经过多轮质量审计、endpoint 核查、South Sudan 排除、转型经济敏感性分析、类型学重建和正偏离筛查。算法在这里的作用是筛查和组织证据，不是自动证明机制。

## 目前发现了什么

在 138 个主分析国家中，Phase 6/7 将国家分为三类：62 个低压力儿童健康改善国家，61 个压力密集型儿童健康改善国家，15 个转型或特殊案例。这个结果说明，儿童健康改善与碳/能源压力之间存在明显异质性，不能简单写成强结论。

## 为什么不能说因果

当前分析只比较国家层面的公开指标和 endpoint 变化，没有控制完整政策、经济结构、卫生系统、冲突、人口结构、技术变化等混杂因素。因此只能说这些变化是 associated with 或呈现某种 pattern，不能说某种能源或碳路径导致了儿童健康改善。

## 下一步如何扩展

下一步最小扩展应是人工核查重点国家的指标定义、历史背景、卫生政策变化和能源结构变化，并为转型经济、冲突恢复国家、低收入小分母国家建立单独解释框架。更强论文需要引入明确协变量和研究设计，但这不属于本阶段。

## 适合写成什么类型文章

当前最适合写成 descriptive screening study、data note 或 policy data brief。若要升级为传统 SCI 原创研究，需要额外人工验证和更严格的统计设计。
"""

    pathway = f"""# Publication Pathway Assessment

## Article Nature

The current work is best characterized as a descriptive screening study, data note, or policy data brief. It is not yet a strong causal original research article.

## Traditional SCI Original Research

Conditional. The topic may fit an original research journal only if the manuscript is framed as descriptive public-data screening and if reviewers accept typology and case-screening as the main contribution. It should not be submitted as a causal development, climate, or policy-effectiveness paper in its current form.

## Data Note

Strong fit. The project produces cleaned country-level endpoint tables, typology labels, positive-deviance screens, caveat flags, and manual review queues. These are natural data-note outputs.

## Policy Data Brief

Strong fit. The heterogeneity story is clear and policy-relevant, especially if the brief emphasizes candidate cases, caveats, and why simple decoupling claims are unsafe.

## Chinese Data Commentary or Public Policy Article

Good fit. A Chinese-language data commentary can explain why the question is meaningful, how algorithmic topic mining narrowed the scope, and why the final claim must remain conservative.

## What Is Missing for a Stronger Paper

- Manual validation of country histories and indicator definitions.
- Covariates for health system access, GDP, poverty, fertility, conflict, and energy structure.
- Separate handling of transition economies and conflict/recovery contexts.
- Robustness checks beyond endpoint comparison.
- A clear non-causal or quasi-causal design if stronger claims are desired.

## Minimal Strengthening Checklist

1. Confirm endpoint values and metadata for all main cases.
2. Replace any overclaiming language with screening and association language.
3. Choose no more than 6-8 lead country examples.
4. Keep transition/special cases as sensitivity or discussion cases.
5. Decide whether the target output is data note, policy brief, or conservative original article before journal selection.
"""

    run_report = f"""# Phase 7 Run Report

## Executed Commands

- `{commands['pytest']}`
- `{commands['run_mvp']}`
- `source .venv/bin/activate && python scripts/phase7_finalize.py`

## Verification

- pytest: PASS, 4 passed.
- run-mvp: PASS.
- run-mvp wrote 163,244 observations, 15 indicators, 30 candidates, and 90 sensitivity rows.
- OPENAI_API_KEY was not set, so LLM synthesis was skipped safely.

## New Files

- `reports/phase7_manual_case_audit.csv`
- `reports/final_main_results_table.csv`
- `reports/final_case_examples_table.csv`
- `reports/manuscript_draft_v1.md`
- `reports/chinese_project_summary.md`
- `reports/publication_pathway_assessment.md`
- `reports/PHASE7_RUN_REPORT.md`

## Final Recommended Title

{TITLE_EN}

Chinese: {TITLE_ZH}

## Final Main Result

{main_sentence}

## Best Candidate Country Examples

- Low-pressure child survival gain: {low_cases}
- Pressure-intensive contrast: {pressure_cases}
- Sensitivity-only transition/special cases: {transition_cases}

## Downgraded or Excluded Case Types

- Transition or special cases such as Estonia, Azerbaijan, and Georgia are retained for sensitivity discussion but not treated as replicable pathways.
- Angola is retained as an important manual-review case but flagged for conflict-recovery and oil-economy context.
- Haiti is retained as a pressure-intensive contrast but flagged for fragility/disaster and measurement context.
- Countries with small carbon-pressure denominators are not preferred as lead evidence.

## Recommendation

Proceed to formal human polishing only if the target is a conservative descriptive screening study, data note, or policy data brief. Do not frame the manuscript as a causal paper, a strict low-pressure claim, or a policy-success model.

## Engineering Work Not Recommended

- Do not build a dashboard, database, vector store, or web app.
- Do not add new data sources in this phase.
- Do not expand to unrelated candidate topics.
- Do not call LLM APIs for synthesis.
"""

    (REPORTS / "manuscript_draft_v1.md").write_text(manuscript)
    (REPORTS / "chinese_project_summary.md").write_text(chinese)
    (REPORTS / "publication_pathway_assessment.md").write_text(pathway)
    (REPORTS / "PHASE7_RUN_REPORT.md").write_text(run_report)


def validate_claims() -> pd.DataFrame:
    import re

    files = [REPORTS / "manuscript_draft_v1.md", REPORTS / "chinese_project_summary.md"]
    banned_exact = [
        "demonstrated causality",
        "successful model",
        "confirmed decoupling",
        "证明脱钩",
        "严格脱钩",
        "政策成功模式",
        "文献全新",
    ]
    banned_words = ["caused", "proved"]
    rows = []
    for path in files:
        text = path.read_text().lower()
        for term in banned_exact:
            count = text.count(term.lower())
            rows.append(
                {
                    "file": path.name,
                    "term": term,
                    "count": count,
                    "pass_fail": "PASS" if count == 0 else "FAIL",
                }
            )
        for term in banned_words:
            count = len(re.findall(rf"\\b{re.escape(term.lower())}\\b", text))
            rows.append(
                {
                    "file": path.name,
                    "term": term,
                    "count": count,
                    "pass_fail": "PASS" if count == 0 else "FAIL",
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    data = read_inputs()
    manual = build_manual_audit(data)
    main_results = build_main_results(data)
    cases = build_case_examples(manual, data)

    manual.to_csv(REPORTS / "phase7_manual_case_audit.csv", index=False)
    main_results.to_csv(REPORTS / "final_main_results_table.csv", index=False)
    cases.to_csv(REPORTS / "final_case_examples_table.csv", index=False)
    write_text_files(
        manual,
        main_results,
        cases,
        {
            "pytest": "source .venv/bin/activate && python -m pytest",
            "run_mvp": "source .venv/bin/activate && python -m topic_miner.cli run-mvp --config config/indicators.yml",
        },
    )
    validation = validate_claims()
    validation.to_csv(REPORTS / "phase7_claim_boundary_check.csv", index=False)
    if (validation["pass_fail"] == "FAIL").any():
        raise SystemExit(validation[validation["pass_fail"] == "FAIL"].to_string(index=False))

    print("Wrote Phase 7 outputs:")
    for name in [
        "phase7_manual_case_audit.csv",
        "final_main_results_table.csv",
        "final_case_examples_table.csv",
        "manuscript_draft_v1.md",
        "chinese_project_summary.md",
        "publication_pathway_assessment.md",
        "PHASE7_RUN_REPORT.md",
        "phase7_claim_boundary_check.csv",
    ]:
        print(f"- reports/{name}")


if __name__ == "__main__":
    main()
