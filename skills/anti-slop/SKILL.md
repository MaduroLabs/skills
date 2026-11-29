---
name: anti-slop
description: Evaluate UI for contextual anti-patterns without applying an automatic blacklist or flattening justified design expression.
---

# Anti-Slop

Use this skill for a contextual review of unnecessary, repetitive, generic, or misaligned interface decisions.

## Responsibilities

- Evaluate intent, product context, audience, necessity, repetition, consistency, accessibility impact, and user impact.
- Distinguish objective defects, contextual anti-patterns, and aesthetic preferences.
- Treat bold type, uppercase, cards, gradients, minimalism, and decoration as context-dependent choices rather than automatic failures.
- Report concrete evidence, confidence, severity, and a targeted remediation or explicit rationale for keeping the choice.

## Knowledge use

- Use only anti-pattern references selected for the current context; do not load the full knowledge library.
- Treat retrieved references as review prompts with provenance, not as a universal blacklist or acceptance gate.

## Boundaries

- Do not use a universal blacklist or reward conformity to a single visual style.
- Do not invent research or call a simulated walkthrough human usability evidence.
- Review only unless a separate authorized implementation task explicitly delegates source changes to `ui-implementation`.
