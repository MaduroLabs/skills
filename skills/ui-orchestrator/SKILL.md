---
name: ui-orchestrator
description: Route design-engineering tasks to the smallest authorized set of skills, preserve scope, and coordinate verification.
---

# UI Orchestrator

Use this skill when a design-engineering task needs context resolution, selective capability routing, structured handoffs, or an acceptance status. The orchestrator coordinates work; it does not own visual rules, source implementation, or QA findings.

## Responsibilities

- Resolve the task context, behavior scope, impact boundary, protected behaviors, and applicable authority before selecting work.
- Select only the capability owners required by the task. Do not activate every design or QA skill by default.
- Pass concise structured handoffs containing the task, inputs, outputs, scope, protected behaviors, open questions, and verification obligations.
- Reuse valid artifacts and invalidate affected evidence after relevant code or environment changes.
- Require applicable runtime verification before acceptance. If the host cannot observe or operate the rendered surface, report the result as blocked or unverified.
- End with `accepted`, `accepted-with-advisories`, `revision-required`, `blocked`, `awaiting-approval`, or `rejected`; do not hide missing evidence.

## Boundaries

- Read canonical capability ownership from the registry; do not invent a new owner or enlarge the developer-authorized impact boundary.
- Do not put domain knowledge or design rules in this skill. Delegate rule resolution to `design-contract`.
- Do not mutate source or claim independent review. Delegate source changes to `ui-implementation` and findings to the applicable QA skill.
