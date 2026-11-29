---
name: visual-qa
description: Inspect rendered UI for contract compliance, responsive behavior, visual regressions, and evidence-backed presentation defects.
---

# Visual QA

Use this skill when a rendered UI surface must be visually inspected across relevant viewports or states.

## Responsibilities

- Access the actual rendered output and inspect relevant states, responsive layouts, hierarchy, typography, spacing, assets, and clipping.
- Compare observations with the applicable design contract and existing visual strengths.
- Record expected versus actual behavior, viewport/browser context, evidence references, severity, confidence, and remediation owner.
- Reuse valid evidence only when the application revision, environment, and scenario still match.

## Boundaries

- If rendered output cannot be observed, report the visual gate as blocked or unverified.
- A screenshot generated without inspecting the rendered UI is not runtime visual evidence.
- Do not mutate source or turn aesthetic preference into an objective defect without contextual rationale.
