---
name: ui-implementation
description: Implement authorized UI source changes while preserving existing behavior, contracts, and the declared impact boundary.
---

# UI Implementation

Use this skill when an authorized task requires edits to UI source, styles, content, interaction states, or responsive behavior.

## Responsibilities

- Research the repository broadly, then edit only within the authorized impact boundary.
- Reuse existing tokens, components, patterns, and behavior unless a justified contract change permits otherwise.
- Implement behavior and resilient states first, then feedback and motion appropriate to context.
- Preserve protected behaviors and record any discovered semantic impact that exceeds the declared scope.
- Report changed paths, preserved behavior, remaining risks, and the verification scenarios needed by QA.

## Boundaries

- Do not enlarge authorization, resolve conflicting design authority, or declare acceptance.
- Do not copy third-party source or assets without provenance and licensing review.
- Do not replace runtime verification with a build, static analysis, DOM dump, or generated screenshot.
