# Phase 14 Reliability Hardening Specification

## Problem Statement

The current pipeline and Phase 13 package are substantively conservative, but
several engineering paths can obscure incomplete data, endpoint coverage, or a
skipped analysis method. A future run must make these states visible without
changing the existing descriptive research conclusions.

## Solution

Add small, testable provenance and validation contracts at existing fetch,
candidate, method-status, optional-LLM, and submission-package seams. Preserve
the current sources, CSV architecture, raw observations, frozen typology, and
non-causal manuscript framing.

## User Stories

1. As a researcher, I want each configured source to report whether it
   succeeded, was empty, used cache, or failed, so that partial runs cannot be
   mistaken for complete data acquisition.
2. As a researcher, I want a non-strict source failure recorded in the run
   artifacts, so that I can distinguish a degraded run from a healthy run.
3. As a researcher, I want the country filter configuration to describe the
   actual raw-fetch and analysis-filter behavior, so that aggregate handling is
   auditable.
4. As a researcher, I want endpoint-style candidates to record the observed
   first and last years used, so that their evidence range is not overstated.
5. As a researcher, I want incomplete endpoint coverage to be visible in
   candidate quality fields, so that I can downgrade rather than infer values.
6. As a researcher, I want an unavailable trajectory method to be reported as
   skipped with a reason, so that an empty result is not interpreted as a true
   absence of patterns.
7. As a researcher, I want optional LLM synthesis to skip safely without a
   key and use an explicit supported model when enabled, so that the core MVP
   remains reproducible without hidden runtime assumptions.
8. As a manuscript editor, I want frozen Phase 13 counts, example roles, and
   claim boundaries checked automatically, so that later packaging work cannot
   silently weaken the audit trail.
9. As a maintainer, I want focused behavior tests for each contract, so that
   future refactors cannot reintroduce silent degradation.
10. As a reviewer, I want a final verification run to state source health,
    candidate evidence health, method health, and package health together, so
    that release readiness has a single evidence trail.

## Implementation Decisions

- Extend existing run-summary and report outputs rather than create a new data
  service or persistence layer.
- Preserve raw observations when a source partially succeeds; record the
  degraded-source state alongside the output.
- Use actual observed endpoint years for endpoint metadata. Do not interpolate
  and do not recalculate the frozen Phase 13 typology.
- Treat unavailable optional dependencies as explicit method statuses.
- Keep the LLM outside the required MVP execution path.
- Test the frozen manuscript package through existing generation and audit
  seams; do not add an alternative manuscript workflow.

## Testing Decisions

- Test externally visible source, candidate, method, LLM, and package outputs,
  rather than implementation details.
- Add narrow fixtures for source failure, incomplete endpoints, unavailable
  clustering support, and package invariants.
- Retain the current synthetic analysis tests as prior art, then run the MVP
  command as the integration check.

## Out of Scope

- New data sources, dashboards, databases, vector stores, web applications,
  and new discovery algorithms.
- Reframing the descriptive study as causal inference.
- Replacing the frozen Phase 13 typology or its case-selection decisions.
- Target-journal-specific formatting or new literature searching.

## Further Notes

The local source tree is nested in a broader dirty worktree. All planning,
implementation, and review remain path-scoped to this repository.
