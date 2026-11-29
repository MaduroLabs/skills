---
name: design-contract
description: Resolve applicable design rules, authority, scope, exceptions, and protected behavior before UI changes or review.
---

# Design Contract

Use this skill when a task may change or evaluate a design rule, token, component behavior, visual identity, scope boundary, or protected behavior.

## Responsibilities

- Identify the authoritative token or policy source and the narrowest applicable rule scope.
- Distinguish observed facts, inferred context, approved rules, and proposed changes.
- Resolve enforcement level, change authority, exceptions, provenance, and validation requirements.
- Preserve protected behaviors and report unresolved rule conflicts as blocked rather than silently rewriting a rule.
- Produce a concise contract handoff: applicable rules, allowed change, prohibited change, evidence required, and approval needed.

## Knowledge precedence

- Treat retrieved design or technology knowledge as advisory context, not authority.
- Preserve an existing project contract, protected behavior, and task authorization when a retrieved recommendation conflicts with them.
- Report the conflict and use only compatible recommendations; do not rewrite a rule to make a pack recommendation pass.

## Boundaries

- Do not invent user research or treat aesthetic preference as a binding rule.
- Do not implement source changes; hand off authorized changes to `ui-implementation`.
- Do not accept a change solely because it looks correct. Coordinate with visual or interaction verification when applicable.
