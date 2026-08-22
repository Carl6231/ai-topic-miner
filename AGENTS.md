# AI Topic Miner Agent Guidance

## AUDIT_MODE gate

仅在当前用户任务明确包含 `AUDIT_MODE=ON` 时执行 SHA-256、checksum、hash manifest、manifest、audit、provenance、integrity、fingerprint、freeze、identity gate 或 checkpoint 要求。若当前任务不含这个字面标记，则本文件及其链接规则中把这些活动写成默认必须执行的要求均不生效。

This gate does not authorize overwriting or deleting raw observations or existing results, and it does not relax privacy, credential, destructive-action, legal, ethical, approval, or external-submission safeguards.

## Scope

Keep changes minimal and evidence-preserving. This project is a descriptive
country-year screening pipeline, not a causal inference system.

- Do not add data sources, a database, a web app, or a vector store without an
  explicit request.
- Preserve raw observations. Apply country and coverage filtering only in the
  analysis layer.
- Keep the configured analysis window explicit in every candidate and report.
- Treat missing source data and unavailable analysis methods as reportable
  states, never as silent success.
- Do not strengthen the Phase 13 manuscript claims, frozen typology labels, or
  country-example eligibility without new audited evidence.

## Agent skills

### Issue tracker

Planning work uses the repository-local Markdown tracker in `tickets.md`. See
`docs/agents/issue-tracker.md`.

### Triage labels

The project uses the default mattpocock/skills label vocabulary for planning
and review. See `docs/agents/triage-labels.md`.

### Domain docs

This is a single-context repository. Read `CONTEXT.md` before changing
analysis, source, report, or manuscript-package behavior. See
`docs/agents/domain.md`.
