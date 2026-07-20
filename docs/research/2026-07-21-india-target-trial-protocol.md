# India SBM district target-trial emulation protocol

Status: **`BLOCKED_SUBNATIONAL_IMPLEMENTATION_AND_CLINICAL_OUTCOME_DATA`**.
This is a protocol for a separate causal paper, not an analysis or result in the
global ecological manuscript. Reporting should follow the
[TARGET 2025 statement](https://www.bmj.com/content/390/bmj-2025-087179).

## Causal question and estimand

- Population: Indian districts with complete pre-intervention surveillance,
  no already-saturated sanitation coverage at time zero, and a harmonized
  district boundary crosswalk.
- Time zero: a single prespecified month or quarter immediately before eligible
  districts can first enter the implementation strategy.
- Strategies: high versus low prespecified SBM implementation intensity during
  a fixed grace period, defined using verified construction **and adoption/use**
  rather than toilet counts alone.
- Primary estimand: district-level intention-to-treat risk ratio or rate ratio
  for severe childhood diarrhoeal events over a fixed follow-up.
- Secondary estimands: per-protocol effect under sustained adoption, severe
  diarrhoea hospitalization, and all-cause infection hospitalization. LRI is a
  negative or secondary mechanistic outcome, not automatically co-primary.
- Unit: district-month or district-quarter, with births or under-five
  person-time as the denominator.

## Required data gate

No estimation begins until all of the following are present and hash-bound:

1. district implementation timing and intensity;
2. independent validation of sanitation adoption/use from household surveys;
3. severe clinical outcome counts with reporting-completeness flags;
4. births or under-five person-time;
5. district boundary and migration crosswalks;
6. rainfall/flooding, temperature, nutrition, vaccination, health-system
   access, socioeconomic conditions, and competing policy timelines;
7. at least five years of comparable pre-intervention outcome data.

## Identification strategy

The preferred design uses a documented exogenous rollout rule, funding rule,
or eligibility threshold. If none exists, a target-trial emulation based only
on measured exchangeability remains lower-certainty and must say so. Ordinary
propensity matching of fast versus slow districts is insufficient. Treatment,
eligibility, time zero, grace period, censoring, migration, follow-up, outcome,
and estimand are frozen before outcome modeling.

Time-varying confounding affected by prior treatment requires a marginal
structural model or an explicitly justified alternative. Positivity is checked
within state, rurality, baseline sanitation, and surveillance strata. Extreme
weights trigger truncation sensitivity and can block the per-protocol analysis.

## Mandatory falsification and robustness

- event-time leads and pretrend equivalence;
- placebo implementation dates;
- negative-control outcomes not plausibly affected by sanitation;
- alternative verified adoption/use definitions;
- spillover buffers around district borders;
- donor or comparison restrictions excluding overlapping programmes;
- reporting-completeness restrictions;
- COVID-period exclusion and separate pandemic analysis;
- E-values or another prespecified unmeasured-confounding sensitivity;
- boundary-crosswalk and migration sensitivity;
- survey-weighted validation of the implementation first stage.

## Claim gates

- `BLOCKED_NO_EXOGENOUS_OR_EXCHANGEABILITY_STRATEGY`: do not use causal
  language.
- `BLOCKED_FIRST_STAGE`: implementation does not measurably change use.
- `BLOCKED_PRETREND_OR_NEGATIVE_CONTROL`: identifying assumptions fail.
- `SUPPORTED_TARGET_TRIAL_ASSOCIATION`: measured-exchangeability analysis only.
- `SUPPORTED_QUASI_EXPERIMENTAL_EFFECT`: reserved for a credible, audited
  exogenous assignment rule with all diagnostics passed.

The global screen can choose candidate settings; it cannot supply any of these
causal identification conditions.
