# Infectious-mortality innovation protocol

Status: **locked before the first full innovation-layer run**. The validated
advanced analysis remains frozen. This protocol adds new descriptive estimands
without changing its stable-core labels, policy-event rules, or claim boundary.

## Primary innovation hierarchy

1. **Transition identifiability** is primary. Empirical support is averaged
   over two WASH definitions, three composite operators, three sustained-gain
   thresholds, and three rolling windows. These proportions are model-support
   frequencies, not posterior probabilities. A named WASH-first, energy-first,
   synchronous, or partial path requires at least 0.80 support and at least
   75% of the prespecified model-definition grid to be estimable. Lower grid
   coverage is classified as measurement-sensitive rather than as a named
   sequence, ceiling, or true absence of transition.
2. **Multistate paths** are co-primary. Each country-year has fuzzy membership
   in double gap, WASH-leading, energy-leading, and dual protection states.
   State robustness is evaluated across two WASH definitions, three composite
   operators, three access thresholds, and two uncertainty scales.
3. **Complementarity versus bottleneck** is secondary. Additive, interaction,
   minimum-service, and two-dimensional smooth formulations are compared using
   country-grouped out-of-fold prediction. Support requires at least 2% lower
   RMSE than the additive model and at least 0.90 country-cluster bootstrap
   probability of improvement. A supported model remains descriptive and does
   not establish biological or causal synergy.
4. **Service-quality and inequality validation** is secondary. The official
   WHO/UNICEF JMP 2025 world household workbook is used to reconcile WDI safely
   managed measures and expose water availability, water contamination,
   sanitation management, and basic hygiene. Stable-core country inequality
   workbooks quantify wealth gaps. They do not contain linked child infection
   outcomes.

## Identifiability states

- `IDENTIFIABLE_WASH_FIRST`
- `IDENTIFIABLE_ENERGY_FIRST`
- `IDENTIFIABLE_SYNCHRONOUS`
- `PARTIAL_WASH_ONLY`
- `PARTIAL_ENERGY_ONLY`
- `GRADUAL_NONDISCRETE_TRANSITION`
- `ALREADY_HIGH_CEILING`
- `TRUE_NO_TRANSITION`
- `COVERAGE_BLOCKED`
- `MEASUREMENT_SENSITIVE`

Country-year coverage and model-definition-grid coverage are evaluated before
ceiling and path support. “True no transition” requires high no-take-off
support and less than five percentage points of change in both systems;
otherwise high no-take-off support is interpreted as a gradual non-discrete
transition.

## Evidence and research-priority states

Measurement stability, temporal replication, peer residuals, inclusion/IPW,
sequence identifiability, JMP reconciliation, stable-core inequality evidence,
and registered policy diagnostics are kept as separate evidence domains before
being summarized. Every row retains a machine-readable eight-domain summary
and a list of limiting domains; the named overall state responds to selection
overlap, service-source divergence, peer context, and registered policy gates
rather than silently ignoring them. The value-of-information score rewards replicated burden,
unresolved sequence uncertainty, contextual anomaly, and feasible validation.
It is explicitly a next-study priority screen, not a ranking of country
performance, intervention need, or preventable deaths.

## Prespecified blockers and paper boundaries

The current layer must not fabricate unavailable evidence. Climate-shock
resilience, energy reliability and fuel stacking, infection-linked household
validation, an India district target trial, and a randomized-sequence cluster
trial each receive a data contract, estimand, falsification plan, and stop rule
in configuration. They remain `BLOCKED_*` until the required external data or
prospective study exists and are not presented as results of the global paper.

## Completion gates

Completion requires current-input hashes, complete sequence and state support,
transition probabilities that sum to one, country-grouped prediction with
recomputable metrics, hashed JMP acquisition, explicit microdata and causal
design blockers, an evidence-state and value-of-information row for every
country-cause row, rendered and visually inspected figures, unit/full tests,
and an independent verifier.
