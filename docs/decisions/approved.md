# Approved Architectural Decisions — P0.1

These decisions are the working baseline authorized by the project handoff and the P0.1 task. They are separate from unverified assumptions in `unverified-assumptions.md`.

## AD-001 — Portable Agent Skills format

Each prototype capability is a standalone `skills/<name>/SKILL.md` with lowercase hyphenated `name` and discriminating `description` frontmatter. Host-specific integration files are out of scope for P0.1.

## AD-002 — Separate ID namespaces and canonical atomic ownership

Stable skill IDs (`OR-01`, `DA-05`, `FE-01`, `QA-03`, etc.) identify skills. Capability-domain IDs (`CAP-22`, `CAP-08`, `CAP-13`, `CAP-17`) group atomic capabilities. Atomic capability IDs (`CAP-17.01`, etc.) are the routable capability units. `registry/capabilities.json` is the canonical ownership source for atomic capabilities; each atomic capability has one primary skill owner. `registry/skills.json` is a discoverability/path index and must not conflate these namespaces.

## AD-003 — No custom agent runtime

P0.1 uses static validation and a deterministic routing probe only. It does not introduce a daemon, orchestration server, vector database, framework, browser engine, or custom agent loop.

## AD-004 — Disposable local fixture

P0.1 exercises local routing cases and does not modify a real consumer repository. A future brownfield proof of concept requires an isolated copy and explicit authorization.

## AD-005 — Selective cross-skill routing

The orchestrator selects the smallest set of capability owners applicable to task context, scope, protected behavior, and required verification. QA and anti-slop remain separate owners; they are not folded into implementation.

## AD-006 — Honest verification boundary

Static registry checks are useful evidence of metadata consistency only. They must not be represented as proof of host discovery, agent-driven routing, rendered UI inspection, or real control operation.

## AD-007 — Dependency-free prototype tooling

The P0.1 checks use the Python standard library already available in the environment. No third-party source or package is imported before provenance and licensing review.

## AD-008 — Codex-first isolated host verification

The first empirical host is Codex CLI. Project-level verification uses a disposable `.agents/skills/` fixture with fresh `--ephemeral`, user-config-independent, read-only executions. Global user skills and configuration are not overwritten.
