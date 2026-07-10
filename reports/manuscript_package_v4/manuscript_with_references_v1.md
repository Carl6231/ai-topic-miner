# Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023

## Title

Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023

Chinese title: 儿童健康改善的碳/能源压力异质性：1990-2023 年跨国筛查研究

## Abstract

Child survival has improved across many countries since 1990, but the carbon and energy pressure pathways associated with those gains are heterogeneous. We conducted a descriptive screening study of public country-year indicators for 1990-2023 [@WorldBankWDI; @WorldBankIndicatorsAPI; @OWIDGrapherAPI]. The primary outcome was under-5 mortality [@UNStatsSDG321; @WHOU5MR; @WorldBankUnder5], the primary pressure metric was per-capita CO2e excluding LULUCF [@WorldBankCO2e], the supporting pressure metric was energy use per capita [@WorldBankEnergyUse], and life expectancy at birth was retained as a supporting health outcome [@WorldBankLifeExpectancy]. Annual total CO2 was retained only as a risk contrast and was not used as the primary pressure metric because it is more sensitive to population scale and national economic size than per-capita pressure [@OWIDAnnualCO2; @WorldBankCO2e]. The main analysis excluded aggregate regions, countries without complete endpoints, and South Sudan because its 1990-2023 endpoint series is not comparable for this question. Among 138 countries retained for the main analysis, the typology identified 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. Candidate low-pressure examples included Romania, United States, Czechia, while pressure-intensive contrast examples included Nepal, Bangladesh, Zambia. Transition/special cases such as Estonia, Azerbaijan, Georgia require separate interpretation and were not treated as transferable pathways. The resulting framework is not intended for causal inference [@GrimesSchulz2002; @VonElm2007STROBE]. It identifies heterogeneous pathways and candidate cases warrant further investigation.

## Keywords

child survival; under-5 mortality; carbon pressure; energy use; per-capita CO2e; descriptive screening study; typology; positive deviance; data note; policy data brief

## Introduction

Improvements in child survival are a central indicator of social and public health progress [@UNStatsSDG321; @WHOU5MR]. At the same time, national development trajectories differ in their associated carbon and energy pressure. A cross-country comparison that focuses only on child survival gains can therefore obscure whether those gains occurred alongside lower, stable, or rising per-capita pressure. Conversely, a simple low-pressure narrative can be misleading if it ignores countries where survival improved with rising pressure or where apparent pressure declines reflect transition-economy histories rather than a generalizable pathway.

This study addresses that problem by organizing existing public indicators into a conservative screening typology. The purpose is to describe heterogeneous pathways associated with child survival gains from 1990-2023, not to evaluate policies or estimate mechanisms. The study is positioned as a descriptive screening study, data note, or policy data brief. Its practical contribution is to identify candidate cases warrant further investigation while making downgrade decisions visible for transition/special cases, countries with endpoint comparability concerns, and cases with pressure-metric caveats.

## Methods

### Study Design

This manuscript is based on previously generated ai-topic-miner outputs and does not add new data sources or redesign the analysis. It uses a descriptive screening study design. The analysis is not intended for causal inference, and no result should be interpreted as showing that a carbon or energy pathway explains child survival changes.

### Data Sources and Time Window

The package uses existing processed country-year indicators derived from the local ai-topic-miner workflow, including World Bank indicator outputs and OWID country-year outputs already normalized in `data/processed/observations.csv`. The analysis window was 1990-2023. Endpoint comparisons used observed 1990 and 2023 values only. Missing endpoints were not imputed or interpolated.

### Eligibility Criteria and Exclusions

The main analysis retained 138 real countries with complete endpoint evidence for the main comparison. Aggregate regions were excluded. South Sudan was excluded because the relevant 1990 endpoint history is not a continuous South Sudan country series and the energy endpoint begins too late for the main 1990-2023 comparison [@WorldBankSouthSudan; @WorldBankSouthSudanMetadata]. Countries with incomplete endpoints or unreliable percent-change denominators were excluded from the main evidence set or retained only for sensitivity interpretation.

### Variables

The primary outcome was under-5 mortality, measured as deaths per 1,000 live births. The primary pressure metric was per-capita CO2e excluding LULUCF, measured in tonnes of CO2e per capita. Energy use per capita was used as a supporting pressure metric, and life expectancy at birth was retained as a supporting health outcome. Annual total CO2 was not used as the primary pressure metric because the manuscript focuses on per-person pressure rather than national scale.

### Derived Metrics and Typology

Endpoint changes were computed as 2023 minus 1990. Percent changes were computed only when the 1990 denominator was present and non-zero. The efficiency index is a screening metric, not a measure of causal efficiency [@Bradley2009PositiveDeviance; @Marsh2004PositiveDeviance]. It is used only to prioritize case review and to summarize descriptive health-gain magnitude relative to pressure change.

Countries were grouped into three manuscript-facing categories. Low-pressure child survival gain cases had under-5 mortality improvement with flat, declining, or comparatively modest per-capita pressure changes. Pressure-intensive cases had under-5 mortality improvement accompanied by material per-capita CO2e increases. Transition/special cases were retained for transparency but require separate interpretation because their pressure trajectories may reflect structural transition, state transformation, conflict, measurement issues, or other historical context [@EBRDLowCarbonTransition; @WorldBankFCSFY25].

### Manual Case Review

Manual review used endpoint completeness, typology, peer-adjusted positive-deviance score, pressure denominator caveats, and country context flags from earlier phases. Romania, Czechia, and the United States were retained as candidate low-pressure examples for manual confirmation. Luxembourg and Gabon were left as possible examples requiring additional review. Angola, Niger, Haiti, and Yemen were not used as lead examples because of conflict, fragility, denominator, or endpoint-context concerns. Estonia, Azerbaijan, Georgia, Armenia, and Moldova were treated as transition/sensitivity cases only.

## Results

### Study Sample and Typology

The final main analysis included 138 countries. The typology separated 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. The low-pressure group had a median under-5 mortality change of -8.65 deaths per 1,000 live births and a median per-capita CO2e change of -1.40 tonnes. The pressure-intensive group had a median under-5 mortality change of -58.90 and a median per-capita CO2e change of 0.73 tonnes. The transition/special group had a median under-5 mortality change of -37.70 and a median per-capita CO2e change of -3.70 tonnes.

### Candidate Low-Pressure Cases

Candidate low-pressure examples included Romania, United States, Czechia. These examples are included to illustrate heterogeneous pathways, not to rank countries or infer why outcomes changed. They should remain candidate cases warrant further investigation until endpoint values, country histories, and indicator definitions are checked manually.

### Pressure-Intensive Contrast Cases

Pressure-intensive contrast examples included Nepal, Bangladesh, Zambia. These countries are important for the manuscript logic because they show that large child survival gains can occur in the same screening frame as rising per-capita CO2e pressure. Their presence prevents the study from being framed as a universal low-pressure pathway.

### Transition and Sensitivity Cases

Transition/special cases included Estonia, Azerbaijan, Georgia. These cases often show large pressure declines, but they require separate interpretation and should not be used as general examples. Their inclusion as a distinct category strengthens the manuscript by preventing transition-economy patterns from dominating the main narrative.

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
