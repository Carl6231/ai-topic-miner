# Phase 13 Run Report

## Executed commands

- `source .venv/bin/activate && python -m pytest`
- `source .venv/bin/activate && python scripts/phase13_submission_closure.py`

## Pytest

This generator does not execute pytest. See the current repository validation
record for the test command and result.

## Source package

Source manuscript package: `manuscript_package_v5`.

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

62/61/15 reproduced from locked CSV mapping: True.

## Zambia

Zambia is downgraded from main-text example status because it lacks Phase 7 manual audit. It can appear only as a supplementary pressure-intensive candidate unless manual audit is completed.

## Final main examples

Romania, United States, Czechia, Nepal, Bangladesh

## Final sensitivity-only examples

Estonia, Azerbaijan, Georgia, Armenia, Moldova

## Blocker status

no package-level blocker remains for target-formatting; final human submission checks remain

## Claim boundary

0 FLAG in final scan: True.

## Phase 14 recommendation

Proceed to target-journal formatting as a conditional package. Do not submit before final human country-context checks, figure cleanup, and target-specific formatting are complete.

## Still not recommended

Do not add new sources, redesign the analysis, make mechanism claims, present transition/special cases as transferable examples, or use country examples as policy templates.
