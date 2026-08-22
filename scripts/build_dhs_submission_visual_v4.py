#!/usr/bin/env python3
"""Build the submission-focused, text-compressed DHS manuscript.

The transformation is editorial only. It preserves the author block,
declarations, references, tables, locked results, and noncausal boundaries
while shortening the Abstract-to-Conclusion main text by 15%-20%.
"""

from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "reports/ars_pipeline/stage5_finalize"
SOURCE = STAGE / "manuscript_final_polished_visual_v3.md"
OUTPUT = STAGE / "manuscript_final_submission_visual_v4.md"


ABSTRACT = """## Abstract

**Background:** Water, sanitation, cooking-fuel, and electricity deficits often coexist, but their joint association with caregiver-reported childhood morbidity is difficult to compare across heterogeneous surveys.

**Methods:** We analysed 16 Demographic and Health Survey rounds from five countries during 2001–2019. The primary analysis included 109,456 children aged 0–59 months from 15 eligible rounds.

Separate complex-survey modified Poisson models estimated adjusted prevalence ratios (PRs) for two-week diarrhoea. The primary contrast compared households with both measured WASH-service and energy gaps with all other classified households.

Log PRs were pooled by random-effects meta-analysis with Hartung–Knapp inference. Prespecified analyses varied exposure coding, socioeconomic adjustment, survey design, exposure state, subgroup, outcome, and unknown-state assignment.

**Results:** The pooled diarrhoea PR was 1.135 (95% CI 1.054–1.222); the 95% prediction interval was 0.975–1.321. Results were similar across coding, adjustment, design, and influence analyses.

Only the double-gap four-state contrast remained below the false-discovery threshold (PR 1.327, 95% CI 1.179–1.494). Strict ARI (PR 0.979, 95% CI 0.808–1.188) and the child-sex negative control (PR 0.991, 95% CI 0.973–1.010) were null.

Household and national infrastructure gaps were concordant (Spearman rho 0.844; n=16), whereas morbidity–mortality trajectories showed incomplete agreement.

**Interpretation:** The double gap marked a modest average association with reported diarrhoea, not a universal or causal effect. The framework can select country-periods for verification and stronger evaluation, but not for ranking or resource allocation.

**Keywords:** complex surveys; prevalence ratio; environmental health; socioeconomic measurement; random-effects meta-analysis; negative control; cross-scale screening

"""


INTRODUCTION = """## Introduction

Diarrhoeal disease remains an important illness among children younger than five years. Household water, sanitation, cooking fuel, and electricity represent distinct service systems and pathways, yet their deficits often coexist.

Water and sanitation shape faecal–oral transmission, while cooking practices alter combustion exposure and the domestic environment. Electricity access does not establish clean cooking. Joint analysis must therefore retain domain distinctions.

DHS studies have associated water and sanitation with childhood diarrhoea, but estimates vary across surveys and often attenuate after socioeconomic adjustment [1,2,3,4]. Shared sanitation also differs from private improved facilities [3].

Fink and colleagues analysed two decades of DHS data [1], while Fuller and colleagues modelled joint water–sanitation states across 217 surveys [2]. The latter found marked between-survey variation, reinforcing the need to retain local survey designs.

More recently, a 33-country sub-Saharan African analysis found no significant adjusted association for a fully unimproved water–sanitation combination [4]. This cautions against assuming a uniform or monotonic gradient.

Evidence on household energy is extensive but inconsistent because fuel classifications, confounding, and outcome ascertainment vary [5,6,7,8]. Integrated household-environment and multidimensional deprivation constructs already exist [9,10,11,12].

The systematic review of DHS fuel studies identified heterogeneous classifications and substantial risks of exposure misclassification and residual confounding [5]. Respiratory associations reported in Nepal and India [6,7] did not translate into a consistent fuel–diarrhoea pattern [8].

The unresolved issue is design: co-occurring WASH and energy gaps require transparent decomposition, survey-specific estimation, and adjustment measures that do not mechanically contain the exposure. Household morbidity and national mortality must also remain distinct.

A reproducible PubMed-centred search through 25 July 2026 identified no retained study combining an explicit four-state WASH–energy exposure, repeated DHS-round PR synthesis, an adjustment-contamination audit, and descriptive WHO/WDI linkage.

This is a bounded combination of methods, not a claim that integrated infrastructure research is unprecedented.

We pursued three objectives. First, we estimated survey-specific and pooled associations between the household double gap and caregiver-reported diarrhoea among children aged 0–59 months.

Second, we evaluated prespecified exposure, design, adjustment, subgroup, outcome, negative-control, and four-state analyses. Third, we screened concordance between household patterns and same-year national service and cause-specific mortality indicators.

All objectives were associational or descriptive, with survey round as the synthesis unit. We did not estimate intervention effects, clinical diagnoses, attributable fractions, prevented deaths, or policy performance.

"""


METHODS = """## Methods

### Study design and reporting frame

We conducted a secondary repeated cross-sectional analysis of 16 DHS rounds from Kenya, Liberia, Nepal, Niger, and Zambia during 2001–2019. This authorised, harmonisable set was not representative of all low- and middle-income countries.

We estimated the household-level contrast separately within each round and synthesised comparable estimates by random-effects meta-analysis. Disclosure-safe summaries were matched to national indicators for the same country and year (Figure 1a,b,f).

Cross-scale analyses were descriptive because observations repeated within countries and household and national constructs partly overlapped. They were not treated as an independent causal panel.

Design, estimands, and feasibility gates were frozen before exposure–outcome coefficients were inspected. Estimates entered the primary synthesis only after data, classification, sample, event, model, and disclosure gates.

Reporting follows STROBE principles with additional disclosures for complex surveys, restricted data, and cross-scale grains.

### Data sources

The primary source was each authorised DHS children’s recode (KR). We audited survey-specific questionnaires, variable availability, value labels, and harmonised categories against DHS guidance [13].

Restricted records remained in a local access-controlled directory. No microdata, cluster coordinates, direct identifiers, or small-area outputs were exported.

Annual under-five diarrhoeal and lower-respiratory-infection mortality came from WHO Global Health Estimates [14]. We summed deaths and populations for ages 0–1 and 1–4 years and recomputed rates rather than averaging age-specific rates.

Drinking-water, sanitation, clean-cooking, and electricity indicators came from WDI and WHO/UNICEF Joint Monitoring Programme series available through that system [15]. Survey rounds matched the exact country and year.

### Participants and analysis gates

Eligible records represented living children aged 0–59 months with a valid recent-diarrhoea response. Age used DHS interview and birth century-month codes. “Yes” responses were positive and “no” responses negative; unknown and structural values were excluded.

Responses labelled “yes, last two weeks” were also positive. Missingness was handled by the prespecified complete-case rules rather than outcome imputation.

The descriptive inventory contained 124,329 children across 16 surveys. Strict exposure classification and a valid diarrhoea outcome were available for 113,291 children.

Primary complete cases also required all prespecified covariates and survey feasibility. Before complete-case restriction, each round required at least 100 children and 10 diarrhoea-positive records in each exposure group, plus a feasible asset score.

Fifteen surveys and 109,456 children passed. Kenya 2003 remained descriptive and cross-scale but was excluded from meta-analysis because the non-double-gap group contained 58 children.

### WASH and household-energy exposure

We harmonised drinking-water, sanitation, cooking-fuel, and electricity categories using audited labels. Piped sources, boreholes or tubewells, protected wells or springs, and rainwater were improved-source proxies.

Unprotected and surface sources were unimproved. Generic wells or springs and packaged or delivered sources remained unknown when labels were insufficient. Basic-service status additionally required on-premises water or a round trip of 30 minutes or less.

Packaged or delivered sources were moved to the improved proxy only in the prespecified broad-water sensitivity analysis. Historical ambiguity was therefore represented explicitly instead of being forced into a favourable category.

This proxy was not described as safely managed drinking water. Sanitation was adequate only when a clearly improved facility was not shared; unimproved or shared facilities defined a gap [3].

Ambiguous sanitation labels remained unknown. WASH was adequate only when both water and sanitation proxies were adequate. Handwashing facilities and hygiene behaviours were not included.

This rule avoided combining shared improved facilities with private improved sanitation and retained water and sanitation as separately auditable components before domain aggregation.

Clean cooking proxies were electricity, liquefied petroleum gas, natural gas, biogas, or solar. Kerosene, coal or lignite, charcoal, wood, crop residue, straw or grass, and dung were polluting proxies.

Fuel type did not measure particulate concentration, ventilation, stove condition, or time activity. Household energy was adequate only when both clean cooking and electricity were present.

The domains defined adequate-both, WASH-only gap, energy-only gap, double gap, and unknown states. The primary contrast compared double-gap households with the three other classified states combined.

This reference preserved feasibility in early surveys with few fully adequate households. Four-state models required at least 50 children in the adequate-both reference.

### Outcomes and covariates

The primary outcome was caregiver-reported diarrhoea during the previous two weeks, not a clinical diagnosis. DHS morbidity reports may show differential reporting and counterintuitive socioeconomic gradients [16].

The strict ARI proxy required recent cough, short or rapid breathing, and a chest-related response when compatible variables were available. It was not equated with diagnosed pneumonia or WHO lower-respiratory-infection mortality.

Adjustment included child age group, sex, maternal age group, maternal education, residence, birth order, and a standardised within-survey non-infrastructure asset score.

Child age groups were 0–5, 6–11, 12–23, 24–35, 36–47, and 48–59 months; birth order was grouped as 1, 2–3, or 4+. Maternal age and education retained harmonised categorical definitions.

The score used radio, television, refrigerator, bicycle, motorcycle or scooter, and car or truck ownership. Children required at least three observed items; surveys required at least 90% coverage and non-zero variation.

The DHS wealth index was reserved for sensitivity analysis because it may contain water, sanitation, fuel, electricity, and dwelling components. The alternative score reduced, but could not eliminate, socioeconomic confounding.

Keeping infrastructure out of the primary asset score reduced adjustment for the exposure by construction. Wealth-replacement and no-SES analyses were used to show how this choice affected the pooled mean.

### Complex-survey estimation

Weights were v005/1,000,000. Each round used a separate nested design with v021 as primary sampling unit and v022 as the primary stratum; a manifest rule handled lonely primary sampling units.

We repeated the primary analysis with v023 strata. Within each eligible round, a log-link modified Poisson model estimated the adjusted double-gap versus non-double-gap PR with design-based standard errors and 95% confidence intervals.

Outputs included complete-case and event counts, exposure-group sizes, weighted prevalences, and PRs. We did not pool child-level records across countries in one model.

The two-stage design allowed each survey to retain its own prevalence structure and covariate coefficients. Survey precision, rather than raw child count alone, determined its contribution to the meta-analysis.

### Random-effects synthesis

Survey-specific log PRs were synthesised by random effects. Restricted maximum likelihood estimated between-survey variance and Hartung–Knapp inference produced the pooled interval.

We reported the pooled PR, 95% confidence and prediction intervals, tau squared, I squared, Cochran Q, and its p value. The prediction interval described a comparable survey-level association, not individual risk.

Tau squared represented estimated between-survey log-PR variance, while I squared described the proportion of observed variation attributed to heterogeneity under the fitted synthesis.

Paule–Mandel estimation and leave-one-survey-out and leave-one-country-out analyses assessed sensitivity to heterogeneity estimation and influence.

### Secondary and sensitivity analyses

Prespecified alternatives broadened water coding, replaced the asset score with DHS wealth, omitted socioeconomic adjustment, or used v023 strata. Urban and rural estimates were paired with a residence interaction test; child age used a global interaction test.

We did not infer effect modification from different point estimates without formal interaction support.

The broad-water analysis addressed ambiguous packaged or delivered sources. The wealth and no-SES specifications bracketed alternative approaches to socioeconomic adjustment without redefining the primary exposure.

Four-state models compared WASH-only, energy-only, and double-gap households with adequate-both households. Benjamini–Hochberg correction covered secondary exposure contrasts and interactions; the single primary contrast was unadjusted.

Strict ARI assessed outcome specificity. Child sex was a negative-control outcome because measured household infrastructure could not plausibly determine sex at interview. A null control was diagnostic, not proof of no confounding.

The strict analysis excluded unknown exposure states. Two deliberately extreme unadjusted scenarios assigned all unknown observations to either exposure group within each survey; these were sensitivity scenarios, not adjusted identification bounds.

### Cross-scale screening

We compared weighted household double-gap prevalence with a same-year national dual-service gap. Household diarrhoea was compared with under-five diarrhoeal mortality, and strict ARI with lower-respiratory-infection mortality.

Spearman correlations summarised descriptive concordance. No inferential p values were assigned because observations repeated within countries and some constructs overlapped.

For consecutive surveys, we classified household and national infrastructure changes as aligned or mismatched and repeated this for household diarrhoea and national diarrhoeal mortality.

These classifications selected country-periods for follow-up; they were not policy scores and did not attribute mortality changes to household infrastructure.

Prevalence correlations asked whether matched survey-year values ranked similarly. Interval classifications instead asked whether change directions agreed; the two summaries therefore answered different descriptive questions.

### Software, reproducibility, and ethics

Python supported extraction, label audit, harmonisation, manifests, and disclosure-safe summaries. R 4.5.1 with survey 4.5 and metafor 5.0.1 supported complex-survey models and meta-analysis.

The locked analytic file SHA-256 was `8bc2249cc82c0dae0f6704648deb2bbdd3974e425699155cc0c49ee1a146df48`. Manifests recorded configurations, gates, diagnostics, outputs, matches, tables, and figure hashes.

DHS records were deidentified and used under approved access conditions, without participant contact or re-identification. An institutional ethics or IRB determination remains pending and must be archived before submission.

"""


RESULTS = """## Results

### Study flow and survey characteristics

The descriptive inventory comprised 124,329 children across 16 surveys in five countries. Strict exposure classification and a valid diarrhoea outcome were available for 113,291 children (91.1%).

After covariate and survey gates, 109,456 children from 15 surveys entered the primary analysis. Kenya 2003 was excluded because the non-double-gap group contained 58 children, but remained in Table 1 and cross-scale summaries (Figure 1b,c; Figure 2a).

Service composition and morbidity varied across rounds (Table 1; Figure 2a,b). Weighted double-gap prevalence declined within every country, while diarrhoea did not decline in every interval (Figure 2c,d).

Strict ARI covered fewer rounds because compatible cough, breathing, and chest-related variables were inconsistently available (Figure 2a).

Strict exposure coverage exceeded 90% in most rounds but was lower in several early surveys. The figure separates this measurement support from the weighted prevalence estimates that follow from classified records.

### Primary association and heterogeneity

Figure 3 summarises the primary evidence. Fifteen adjusted survey-specific PRs entered the synthesis (Table 2; Figure 3a).

The pooled double-gap versus non-double-gap PR was 1.135 (95% CI 1.054–1.222; p = 0.00243). Tau squared was 0.00384, I squared 19.2%, and Cochran Q 15.53 (p = 0.343).

The 95% prediction interval was 0.975–1.321 and included the null (Figure 3a). The positive mean association was therefore not supported as invariant across comparable surveys.

Survey estimates differed in precision and direction. Kenya 2014 had PR 1.298 (95% CI 1.116–1.511), while Liberia 2019 had PR 0.958 (95% CI 0.710–1.294).

Exposure-group outcome prevalences also differed across surveys (Figure 3d). Separate round models preserved each design and baseline; more precise estimates, rather than larger child counts alone, contributed more information to the synthesis.

Accordingly, the pooled mean should be read beside the survey estimates and prediction interval. Statistical significance of the mean does not imply that every setting has a positive association.

### Robustness and influence analyses

The primary pooled estimate changed little across prespecified alternatives (Table 3; Figure 4a). Paule–Mandel gave PR 1.136 (95% CI 1.056–1.222) and broad water coding 1.137 (95% CI 1.055–1.224).

Standard DHS wealth gave PR 1.121 (95% CI 1.031–1.219) across 13 rounds. No socioeconomic adjustment gave 1.157 (95% CI 1.072–1.249), and v023 strata gave 1.133 (95% CI 1.052–1.219).

Every leave-one-survey-out and leave-one-country-out estimate remained above one (Figure 3b,c). No unit determined the pooled direction, although shared residual confounding, measurement error, or selection could remain.

Broad water coding increased strict exposure readiness from 113,291 to 113,605 children. Extreme unknown assignments produced survey-specific unadjusted risk ratios of approximately 0.79–1.80 (Figure 4b), but were not adjusted bounds.

The minimal readiness gain under broad coding helps explain why the corresponding pooled estimate changed little. The wider extreme-scenario range instead shows that ambiguous categories can matter within particular surveys.

### Secondary outcomes, subgroups, and four-state decomposition

The strict ARI analysis included 12 rounds and was null (PR 0.979, 95% CI 0.808–1.188; prediction interval 0.619–1.550; Figure 4c).

The child-sex negative control was also null (PR 0.991, 95% CI 0.973–1.010; Figure 4c). These findings limit non-specific interpretations but cannot exclude outcome-specific bias.

In particular, a null child-sex association cannot address differential diarrhoea reporting, outcome-related selection, or environmental pathways not shared with the control.

Urban and rural PRs were 1.210 (95% CI 1.101–1.329) and 1.019 (95% CI 0.900–1.153). The residence interaction was unsupported (ratio of PRs 0.878, 95% CI 0.739–1.044; p = 0.126).

The child-age interaction was also null (p = 0.493; Figure 4e,f); subgroup point estimates were not interpreted as established modification.

In four-state models, WASH-only, energy-only, and double-gap PRs versus adequate-both households were 1.255 (95% CI 0.953–1.653), 1.189 (95% CI 1.014–1.394), and 1.327 (95% CI 1.179–1.494).

Benjamini–Hochberg-adjusted values were 0.1496, 0.0904, and 0.002782 (Table 5; Figure 4d,f). Only the double-gap contrast crossed the prespecified threshold; the pattern did not test biological interaction or dose response.

### Cross-scale screening

All 16 surveys matched exact same-country, same-year national indicators. Household and national infrastructure gaps were concordant (rho 0.844; n = 16; Figure 5a,c), partly because they represented overlapping service domains.

Household diarrhoea and national diarrhoeal mortality had rho 0.691 (n = 16; Figure 5b,c). ARI–lower-respiratory-infection concordance was weak (rho -0.148; n = 13), as was PR–mortality concordance (rho -0.068; n = 15; Figure 5c).

Infrastructure directions aligned in 11 of 11 intervals; diarrhoea and mortality aligned in seven and mismatched in four (Table 4; Figure 5d). Detailed country trajectories appear in Extended Data Figure 1.

These descriptive screens compare ranks or interval directions, not mortality after household exposure transitions. They identify follow-up periods but do not show that infrastructure change caused health improvement or failure.

The infrastructure correlation was partly expected because household and national indicators covered similar services. Health concordance was less direct because symptom prevalence and mortality differ in time window, denominator, severity, and treatment dependence.

"""


DISCUSSION = """## Discussion

### Principal findings

Across 15 eligible DHS rounds, double-gap households had a modestly higher average prevalence of caregiver-reported childhood diarrhoea. Coding, design, adjustment, and influence analyses gave similar pooled estimates.

The prediction interval included one, so the association was not invariant across settings. Strict ARI was null, precluding interpretation of the double gap as a general marker of measured childhood infection.

The four-state double-gap contrast was largest and remained below the multiplicity threshold, consistent with compounded disadvantage but not synergy. Infrastructure measures tracked across scales more closely than health measures.

### Relation to prior evidence

The pooled diarrhoea result accords broadly with DHS studies linking poorer water and sanitation conditions with child morbidity, but prior estimates are heterogeneous [1,2,3,4].

Fuller and colleagues reported substantial between-survey variation and attenuation after socioeconomic adjustment [2]. Amadu and colleagues found no significant adjusted fully unimproved contrast across 33 countries [4].

Our contribution is not a universal mean effect. It adds a separate energy domain, preserves survey-round designs, audits adjustment overlap, and reports a prediction interval.

This framing also differs from a pooled child-level model: coefficients are estimated locally before synthesis, so a large survey cannot impose a common baseline or covariate structure on smaller surveys.

Ahmed and colleagues analysed cooking fuel, toilets, and other modifiable factors across 25 countries and reported population-attributable fractions [12]. We avoided attributable estimates because cross-sectional proxies and residual confounding cannot identify elimination effects.

Integrated household-environment constructs also have precedents in India, Uganda, and South Asia [9,10,11]. Our narrower contribution is the four-state decomposition, survey-specific synthesis, adjustment audit, and descriptive cross-scale mismatch screen.

### Interpretation of the four-state pattern

The four states do not form an ordered deprivation scale. WASH-only included one, energy-only did not remain below the adjusted threshold, and only the double-gap contrast did.

Correlated disadvantage, care access, behaviour, or unmeasured environmental exposures may explain the pattern. The data cannot distinguish these mechanisms.

Household energy has no uniform enteric interpretation. Recent biogas use was associated with childhood diarrhoea in semirural Nepal, possibly through faecal handling [17], while repeated Indian surveys found no consistent polluting-fuel association [8].

Fuel category does not measure ventilation, emissions, or hygiene. A nominally cleaner fuel may reduce smoke without reducing enteric exposure.

Electricity also indicates service access rather than actual appliance use, reliability, affordability, or displacement of polluting fuels. The joint energy domain is therefore a screening construct rather than a measured exposure pathway.

The non-infrastructure asset score reduced mechanical overlap between the exposure and DHS wealth. Similar standard-wealth and no-SES results improved transparency but did not remove confounding by income, housing, knowledge, food security, care access, or environment.

### Why the ARI and negative-control results matter

Previous DHS studies linked solid-fuel or indoor-pollution proxies with respiratory symptoms [5,6,7]. Our null ARI result should not be reinterpreted post hoc.

The double-gap state may be too coarse for respiratory exposure; only 12 rounds had compatible ARI variables, and caregiver reports did not measure diagnosed lower respiratory infection.

The null child-sex control reduces concern that the pipeline generated positive ratios for any outcome. It cannot test differential reporting, household behaviour, or complete-case selection specific to diarrhoea.

Likewise, the ARI analysis tests whether the same coarse household construct generalises to a second reported morbidity outcome; it is not a direct test of combustion-related particulate exposure.

### Cross-scale interpretation

Household and national infrastructure measures represented similar service domains, so their correlation indicates construct concordance, not independent validation.

Diarrhoea symptoms and national mortality differ more fundamentally. Mortality depends on incidence, severity, nutrition, treatment, and case fatality, whereas DHS measures a caregiver-reported two-week episode.

Weak ARI–mortality and PR–mortality correlations reinforce this distinction. Four of 11 health intervals mismatched despite complete infrastructure alignment.

Mismatches can select country-period case studies but are not programme grades. Repeated observations were non-independent, national indicators were modelled, and their uncertainty was not propagated.

### Strengths and limitations

Strengths include prespecified exposures, covariates, gates, estimands, and sensitivities; audited original labels; strict unknown handling; and preserved survey weights, clusters, and strata.

The primary estimate was accompanied by prediction, alternative heterogeneity, influence, interaction, FDR, negative-control, and secondary-outcome analyses. Hashes and disclosure-safe outputs link the locked file to every result.

Limitations begin with the cross-sectional design: a two-week symptom window cannot establish that service state caused an episode, and residual confounding remains likely.

Diarrhoea and ARI were caregiver reports rather than diagnoses [16]. Proxies omitted microbial water quality, continuity, sanitation maintenance, handwashing, ventilation, emissions, and personal exposure.

Strict classification excluded ambiguous historical labels, and extreme assignments changed some survey estimates. The five-country set was authorisation-driven, not a global probability sample, and surveys differed in questionnaires and context.

Cross-scale observations were repeated and partly overlapping; household morbidity and national mortality had different denominators and determinants. Indicator uncertainty was not propagated, and the prediction interval included one.

Several early surveys also contained few adequate-both households, which motivated the combined non-double reference for the primary contrast. The four-state estimates consequently apply to a more restricted set of feasible rounds.

Changing labels, implementation context, and social conditions across time may remain after harmonisation. Exact-year matching does not make a short recall-period survey outcome equivalent to an annual modelled mortality rate.

The institutional ethics or IRB determination also remains pending; submission must wait for documentation.

### Implications and next steps

The framework supports scientific case selection, not ranking or allocation. Persistent gaps, unusual morbidity, or cross-scale mismatch should trigger local verification of definitions, uncertainty, and policy timing.

Local researchers, implementers, and communities can then determine whether higher-resolution exposure measurement, implementation research, or causal evaluation is warranted. These results do not support prevented-death or component-specific benefit estimates.

Priority follow-up should verify local questionnaires, indicator uncertainty, infrastructure implementation dates, and possible changes in care access before selecting a causal design.

Additional cross-sectional modelling alone would not resolve temporality, exposure measurement, or residual confounding; those limitations require a different data-generating design.

**Box 1. Appropriate and inappropriate uses of the screening framework**

| Appropriate uses | Inappropriate uses |
|---|---|
| Select country-periods for local verification and deeper measurement | Rank countries, programmes, or communities |
| Audit whether household and national service indicators move concordantly | Allocate resources from these results alone |
| Generate hypotheses for implementation or quasi-experimental studies | Estimate attributable burden or prevented deaths |
| Identify where pathway-specific exposure data are needed | Treat reported symptoms as clinical diagnoses |

Stronger evidence requires a prespecified intervention or policy contrast, credible timing, and a defined estimand. Natural experiments, stepped implementation, longitudinal cohorts, or trials should measure water quality, air pollution, and clinical outcomes.

Such studies must distinguish WASH, clean cooking, and electricity changes separately and jointly. This framework identifies settings where they may be most informative.

"""


CONCLUSION = """## Conclusion

Across 15 DHS rounds in five selected countries, household WASH–energy double gaps were associated with modestly higher average caregiver-reported childhood diarrhoea.

Sensitivity analyses were similar, and the four-state double-gap contrast was strongest. The prediction interval included one, strict ARI was null, and morbidity–mortality concordance was incomplete.

The study establishes an auditable screening framework, not a universal or causal effect. Its value is to select country-periods for targeted measurement and stronger evaluation.

Intervention benefit, attributable burden, or prevented deaths require measured exposures, credible temporality, and a prespecified causal contrast.

"""


FIGURE_LEGENDS = """## Figure legends

**Figure 1. Study architecture, survey coverage, exposure definition, and evidence boundary.** (a) DHS children’s records and annual WHO GHE and WDI/JMP indicators were linked only through disclosure-safe same-country, same-year summaries; no microdata or GPS coordinates were exported. (b) Sixteen surveys covered five countries during 2001–2019. (c) Prespecified gates reduced 124,329 descriptive records to 113,291 children with strict exposure and diarrhoea classification and 109,456 complete cases in 15 primary surveys. (d) Water, sanitation, cooking fuel, and electricity remained separate service proxies. (e) The domains defined adequate-both, WASH-only, energy-only, and double-gap states. (f) Modelling, synthesis, diagnostics, and cross-scale screening remained distinct behind a noncausal interpretation boundary.

**Figure 2. Survey landscape and within-country trajectories.** (a) Survey heatmap of strict exposure coverage, survey-weighted double-gap prevalence, caregiver-reported diarrhoea, and strict ARI where available. (b) Unweighted four-state composition among strict analysis-ready records; these shares are not population prevalence. (c) Multi-country trajectories in survey-weighted double-gap prevalence. (d) Multi-country trajectories in caregiver-reported diarrhoea. Colour, marker, and line type identify countries; survey round remains the comparison unit.

**Figure 3. Primary association, transportability, and influence.** (a) Core forest plot of adjusted survey-specific PRs and 95% CIs from separate complex-survey models. The pooled diamond is the REML mean with Hartung–Knapp inference; the pale bar is the 95% prediction interval. (b) Leave-one-survey-out and (c) leave-one-country-out estimates. (d) Survey-weighted diarrhoea prevalence in double-gap and non-double-gap groups by country. The prediction interval describes survey-level transportability, not individual risk, and all estimates are associational.

**Figure 4. Robustness, classification extremes, diagnostic outcomes, and secondary contrasts.** (a) Primary and prespecified alternative pooled estimates. (b) Survey-specific unadjusted risk ratios under two extreme assignments of unknown exposure components; these are diagnostics, not adjusted bounds. (c) Strict ARI and child-sex negative-control estimates. (d) Four-state contrasts against adequate-both households with Benjamini–Hochberg-adjusted values. (e) Residence subgroup and interaction estimates plus the child-age interaction. (f) Raw and adjusted p values for five prespecified secondary tests; only the double-gap contrast remained below 0.05. Robustness and null controls do not establish exchangeability, causality, or biological interaction.

**Figure 5. Descriptive cross-scale concordance and mismatch.** (a) Survey-weighted household double-gap prevalence against the same-year national dual-service gap. (b) Caregiver-reported diarrhoea against same-year under-five diarrhoeal mortality. (c) Four descriptive Spearman correlations with matched counts. (d) Direction concordance across consecutive surveys; A is aligned and M mismatched. Repeated country observations are non-independent. Infrastructure comparison indicates construct concordance, not independent validation, causal effects, or country performance.

**Extended Data Figure 1. Country-specific infrastructure and morbidity–mortality profiles.** (a–e) Survey-weighted household double-gap prevalence and the matched national dual-service gap for Kenya, Liberia, Niger, Nepal, and Zambia. (f–j) Caregiver-reported diarrhoea and same-year diarrhoeal mortality for the same countries. Countries are alphabetical and axes are shared. Profiles support transparent case selection, not programme scores, rankings, external validation, or causal estimates.

"""


def replace_block(text: str, start: str, end: str, replacement: str) -> str:
    before, remainder = text.split(start, 1)
    _, after = remainder.split(end, 1)
    return before + replacement + end + after


def words(text: str) -> int:
    return len(re.findall(r"\b[\w]+(?:[–-][\w]+)*\b", text))


def section(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def main() -> None:
    baseline = SOURCE.read_text(encoding="utf-8")
    revised = baseline
    revised = replace_block(revised, "## Abstract", "## Introduction", ABSTRACT)
    revised = replace_block(revised, "## Introduction", "## Methods", INTRODUCTION)
    revised = replace_block(revised, "## Methods", "## Results", METHODS)
    revised = replace_block(revised, "## Results", "## Discussion", RESULTS)
    revised = replace_block(revised, "## Discussion", "## Conclusion", DISCUSSION)
    revised = replace_block(revised, "## Conclusion", "## Declarations", CONCLUSION)
    revised = revised.split("## Figure legends", 1)[0] + FIGURE_LEGENDS

    baseline_main = section(baseline, "## Abstract", "## Declarations")
    revised_main = section(revised, "## Abstract", "## Declarations")
    reduction = 1 - words(revised_main) / words(baseline_main)
    if not 0.15 <= reduction <= 0.20:
        raise RuntimeError(
            f"Main-text reduction {reduction:.1%} is outside the 15%-20% target"
        )

    if baseline.split("## Abstract", 1)[0] != revised.split("## Abstract", 1)[0]:
        raise RuntimeError("Author block changed")
    if section(baseline, "## Declarations", "### References") != section(
        revised, "## Declarations", "### References"
    ):
        raise RuntimeError("Declarations changed")
    if section(baseline, "### References", "## Tables") != section(
        revised, "### References", "## Tables"
    ):
        raise RuntimeError("References changed")
    if section(baseline, "## Tables", "## Figure legends") != section(
        revised, "## Tables", "## Figure legends"
    ):
        raise RuntimeError("Tables changed")

    cited: set[int] = set()
    for group in re.findall(r"\[([0-9,]+)\]", revised_main):
        cited.update(int(value) for value in group.split(","))
    if cited != set(range(1, 18)):
        raise RuntimeError(f"Citation set changed: {sorted(cited)}")

    locked_tokens = [
        "109,456",
        "1.135",
        "1.054–1.222",
        "0.975–1.321",
        "1.327",
        "1.179–1.494",
        "0.979",
        "0.808–1.188",
        "0.991",
        "0.973–1.010",
        "rho 0.844",
        "rho 0.691",
        "rho -0.148",
        "rho -0.068",
        "11 of 11",
        "mismatched in four",
        "not a universal or causal effect",
        "PENDING; REQUIRED BEFORE SUBMISSION",
    ]
    missing = [token for token in locked_tokens if token not in revised]
    if missing:
        raise RuntimeError(f"Locked manuscript tokens missing: {missing}")

    stale_figure_references = [
        r"Figure 2[ef]",
        r"Figure 3[ef]",
        r"Figure 5[efg]",
    ]
    stale = [
        pattern
        for pattern in stale_figure_references
        if re.search(pattern, revised_main)
    ]
    if stale:
        raise RuntimeError(f"Stale panel references remain: {stale}")

    if re.search(r"\b(?:PASS|NS)\b", FIGURE_LEGENDS):
        raise RuntimeError("Internal QA language remains in Figure 4 legend")

    OUTPUT.write_text(revised, encoding="utf-8")
    print(
        "PASS_SUBMISSION_VISUAL_V4_TEXT "
        f"baseline={words(baseline_main)} revised={words(revised_main)} "
        f"reduction={reduction:.1%} output={OUTPUT}"
    )


if __name__ == "__main__":
    main()
