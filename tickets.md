# Tickets: Phase 14 Reliability Hardening

Make the existing descriptive screening pipeline and frozen Phase 13 package
more transparent and regression-resistant before journal-formatting work.
Work the frontier: any ticket whose blockers are complete.

## Establish an isolated engineering baseline

**What to build:** A project-local task and review boundary so that future
implementation and strict diff review are not affected by unrelated changes in
the parent workspace.

**Blocked by:** None - can start immediately.

- [x] Record the approved local tracker and single-context domain convention.
- [x] Document the path-scoped review convention and its current limitation.
- [ ] Establish a project-native fixed point before a strict diff review.
- [x] Confirm that the plan does not alter Phase 13 research results.

## Make data-source health visible

**What to build:** Every configured source reports a durable acquisition status
in the normal run artifacts, including a non-strict failure or empty result, so
that a partial run cannot look complete.

**Blocked by:** Establish an isolated engineering baseline.

- [x] A healthy source records its successful status and observation count.
- [x] A failed or empty optional source remains visible as a degraded state.
- [x] Aggregate filtering semantics are consistent between configuration,
  fetch behavior, and analysis reporting.
- [x] Focused tests cover success, empty, and non-strict failure behavior.

## Make endpoint evidence truthful

**What to build:** Decoupling candidates expose the actual observed years and
coverage used for their country-endpoint evidence, enabling a reviewer to
distinguish the configured analysis window from incomplete endpoints.

**Blocked by:** Establish an isolated engineering baseline.

- [x] Candidate metadata records actual first and last observed endpoint years.
- [x] Endpoint gaps produce a visible coverage warning without interpolation.
- [x] Existing candidate traceability fields remain populated and compatible.
- [x] Focused tests cover complete and incomplete endpoint evidence.

## Report unavailable discovery methods explicitly

**What to build:** An unavailable optional dependency or method failure is
reported as a skipped method with a reason instead of silently becoming an
empty candidate table.

**Blocked by:** Establish an isolated engineering baseline.

- [x] Dependency absence is explicit; non-import errors remain visible rather
  than being converted to an empty result.
- [x] A successful method preserves the existing candidate schema.
- [x] Focused tests cover the unavailable-method path.

## Lock optional LLM configuration behavior

**What to build:** The pipeline remains fully usable without an API key, while
an enabled synthesis run resolves its model through an explicit, documented
configuration contract.

**Blocked by:** Establish an isolated engineering baseline.

- [x] No-key synthesis remains a successful, explicit skip.
- [x] Enabled synthesis does not rely on an undocumented or unverified model
  identifier.
- [x] Focused tests cover configuration resolution without calling an API.

## Add a frozen-package integrity gate

**What to build:** A reproducible audit verifies the authoritative Phase 13
package before it is handed to formatting work.

**Blocked by:** Establish an isolated engineering baseline.

- [x] The audit confirms 138 countries and the 62/61/15 typology split.
- [x] Zambia remains supplementary-only without a real manual audit.
- [x] Main-text example roles and claim-boundary results remain locked.
- [x] Placeholder citations and high-risk claim flags fail the gate.

## Verify the hardened release path

**What to build:** A final evidence-backed verification run demonstrates that
source, endpoint, method, optional-LLM, and frozen-package contracts work
together without changing the descriptive study conclusions.

**Blocked by:** Make data-source health visible; Make endpoint evidence
truthful; Report unavailable discovery methods explicitly; Lock optional LLM
configuration behavior; Add a frozen-package integrity gate.

- [x] The test suite passes.
- [x] The MVP command completes with an explicit source and method health
  record.
- [x] Candidate evidence metadata is internally consistent.
- [x] The Phase 13 integrity gate passes.
- [ ] A fixed-point code review finds no unresolved high-severity regressions.
