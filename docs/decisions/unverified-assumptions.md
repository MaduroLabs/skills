# Unverified Technical Assumptions — P0.1

These items remain hypotheses or limitations. They are not architectural approvals.

## UA-001 — Cross-host discovery behavior

Codex CLI `0.172.0` discovered copied project skills from `.agents/skills/` in fresh isolated contexts. Claude Code discovery, installation paths, and any use of `registry/*.json` remain unverified.

## UA-002 — Registry interoperability

The JSON shape is a local P0.1 prototype. No host adapter, external validator, schema consumer, or upstream integration has accepted it.

## UA-003 — Description-based discrimination

The six descriptions are written to be selective, but no independent host-selection trial has measured false positives, false negatives, or token overhead.

## UA-004 — Runtime verification availability

The current environment exposes Python, Node, npm, Git, and Codex binaries, but no `playwright` executable and no configured browser fixture. Real observe/operate/inspect evidence is therefore not established by P0.1.

## UA-005 — Cross-host portability

The portable markdown entrypoints have not been invoked by a second host. Host-specific installation paths, completion hooks, permissions, and lifecycle behavior remain unresolved.

## UA-006 — Scope and dependency completeness

The prototype can identify registry references and fixture-declared missing capabilities. It does not prove semantic code impact boundaries, authorization enforcement, stale evidence invalidation, session recovery, or dependency completeness for the full 22-skill system.

## UA-007 — Version and upstream policy

Node/TypeScript, browser tooling, package versions, and upstream pinning remain open decisions. The repository license is now approved as MIT for original MaduroLabs-owned project code and documentation where MaduroLabs is the appropriate copyright holder. P0.1/P0.2 intentionally added no third-party material.

## UA-008 — Production taxonomy completeness

The `CAP-22`, `CAP-08`, `CAP-13`, `CAP-16`, `CAP-17`, and `CAP-18` domains and six atomic capabilities are a corrected P0.1/P0.2 grouping for this slice. They are not evidence that the complete capability catalog or all 22-skill mappings have been finalized.

## UA-009 — Cross-skill execution semantics

Codex empirically read and applied multiple `SKILL.md` files in one fresh context. This is prompt-level skill composition, not independent agents, subagent isolation, or a custom runtime.
