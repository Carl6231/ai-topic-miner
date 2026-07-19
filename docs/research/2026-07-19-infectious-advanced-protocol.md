# Advanced infectious-mortality mismatch protocol

Status: **final version locked before the final acceptance rerun, after a development run and independent two-axis review**. The underlying primary screen and development outputs had already been observed, so this is a specification-locked validation rerun rather than a preregistration. The temporal split is called a temporal holdout, not prospective validation.

## Protocol amendments recorded before the final acceptance rerun

- Placebo inference was strengthened after independent review: every complete donor is reassigned in turn; post-event gaps are divided by pretreatment RMSPE; and placebos whose pretreatment RMSPE exceeds five times the treated-unit RMSPE are excluded from the rank test. The 0.10 support and 0.20 suggestive thresholds were unchanged.
- Temporal rows with inadequate discovery or validation coverage now receive explicit `BLOCKED_*_COVERAGE` states rather than being counted as nonreplication.
- The total run status now requires complete sources, all 36 specifications, all policy-event rows, full country sequence coverage, peer predictions, and rendered figures. Development runs that met only a subset of these conditions are not acceptance evidence.

## Research question and estimands

The study asks which country–cause trajectories show reproducible discordance between under-five diarrhoeal/LRI mortality and WASH/household-energy services; whether infrastructure take-off tends to be WASH-first, energy-first, synchronous, or incomplete; and whether selected national policy dates coincide with outcome deviations relative to a weighted donor pool. The estimands are descriptive trajectory labels, out-of-fold peer residuals, sequence-group contrasts, and post-event treated-minus-synthetic gaps. None is a causal effect.

## Analysis hierarchy

1. **Primary global screen:** WHO GHE 2021 under-five diarrhoeal disease and lower-respiratory-infection death rates, linked to WDI service coverage for 2000–2021.
2. **Measurement robustness:** safely managed WASH versus at-least-basic WASH; arithmetic mean, geometric mean, and bottleneck composites; full versus COVID-free endpoints; robust-z thresholds 0.25, 0.5, and 1.0.
3. **Stable core:** a primary signal must recur in at least 75% of structurally comparable specifications and at least 80% of strict-threshold specifications. If it does not, the result is explicitly threshold- or measurement-sensitive rather than “stable.”
4. **Temporal holdout:** discover labels in 2000–2010 and re-estimate them in 2011–2021, reporting persistent, emergent, resolved, and never-replicated patterns.
5. **Transition order:** detect sustained WASH and energy take-off under 5/10/15 percentage-point gains over 4/5/6-year windows. Report the modal sequence and the fraction of specifications supporting it.
6. **Peer benchmark:** generate out-of-fold expected mortality improvement using baseline burden and non-infrastructure context only (GDP, urbanization, immunization, fertility, health spending, education, region and income group). WASH and energy are excluded from this prediction so residuals remain a descriptive peer benchmark, not a mediator-adjusted causal estimate.
7. **Selection audit:** compare core-eligible and excluded countries by observed burden, income, region, and available covariates. An inverse-probability sensitivity is allowed only if overlap diagnostics pass.
8. **Policy events:** fit national synthetic controls only after checking source provenance, donor count, pretreatment fit, and an exposure first stage. Placebo reassignment is mandatory. Outputs use `SUPPORTED_ASSOCIATIONAL_EVENT_PATTERN`, `SUGGESTIVE_EVENT_PATTERN`, `NO_EVENT_SIGNAL`, or a named `BLOCKED_*` state; “policy effect” is forbidden.

## Bias controls and negative claims

- WHO GHE estimates may be model-derived where vital registration is weak. Results are stratified by data coverage where available and repeated with the outcome endpoint ending in 2019 because COVID-era respiratory coding can alter LRI comparability.
- Country inclusion depends strongly on WASH availability; eligibility is therefore an estimand limitation, not a benign missing-data detail.
- Ecological trajectories cannot establish household mechanisms and may reflect conflict, nutrition, vaccination, health-care access, fertility, income, or other co-transitions.
- Policy-event dates are national programme starts, not proof that exposure changed immediately or uniformly. A failed first-stage check blocks interpretation.
- Multiple policy events, spillovers, donor contamination, anticipatory change, and time-varying shocks remain threats even when diagnostics pass.

## Completion gates

The advanced layer is complete only when every configured specification and policy event has a machine-readable status; all output rows state the requested year window; manifests contain source hashes and row counts; unit and full-suite tests pass; figures are rendered and visually inspected; and an independent verifier reproduces the principal counts and claim gates.
