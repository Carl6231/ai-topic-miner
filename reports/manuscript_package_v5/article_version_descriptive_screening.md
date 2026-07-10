# Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023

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
