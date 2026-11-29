# MaduroLabs Skills

An open-source design-engineering skillset for coding agents: intentional design, user-centered UX, adaptive design contracts, anti-slop, and evidence-based UI verification.

## License

Original MaduroLabs-owned project code and documentation are licensed under the [MIT License](LICENSE). Copyright (c) 2026 MaduroLabs, where MaduroLabs is the appropriate copyright holder. Any third-party material added in the future remains subject to its own license, attribution, and notice requirements.

## Current milestone

This repository currently contains the accepted P0.1/P0.2 Codex-first prototypes and the disposable P0.3 Adaptive Design Contract prototype. It remains intentionally limited to six portable skills, five original K1 knowledge resources, a structured contract fixture, local validation/retrieval tooling, and representative fixtures. It is not the complete 22-skill system and does not contain a custom agent runtime.

## Repository layout

- `skills/<skill>/SKILL.md` — portable skill entrypoints.
- `registry/capabilities.json` — canonical capability domains, atomic capabilities, dependencies, and atomic ownership.
- `registry/skills.json` — stable skill IDs, names, paths, and owned atomic capability references.
- `registry/knowledge.json` — structured index for canonical knowledge resources and retrieval metadata.
- `knowledge/` — canonical shared knowledge packs; generated skill-local copies are disposable outputs only.
- `contracts/` — disposable P0.3 contract and task-authorization fixtures.
- `registry/routing-cases.json` — local P0.1 routing fixtures.
- `tools/validation/` — static registry and skill-discovery checks.
- `tools/routing/` — deterministic routing probe; not a production orchestrator.
- `tools/retrieval/` — metadata-filtered lexical knowledge retrieval.
- `tools/packaging/` — generated skill-local reference materialization from canonical resources.
- `tools/contracts/` — standard-library contract validation and deterministic resolution; not a policy engine.
- `docs/` — architecture, decisions, and milestone evidence.
- `evaluations/reports/` — recorded P0.1 verification results.

## Conventions

- One capability has one primary owner. Skills may be selected together, but they do not become agents.
- Stable skill IDs (`OR-01`, `DA-05`, `FE-01`, `QA-03`, etc.), capability-domain IDs (`CAP-22`, `CAP-08`, `CAP-13`, `CAP-16`, `CAP-17`, `CAP-18`), and atomic capability IDs (`CAP-17.01`, etc.) are separate namespaces.
- The six prototype ownership mappings are `OR-01→CAP-22.01`, `DA-05→CAP-08.01`, `FE-01→CAP-13.01`, `QA-02→CAP-16.01`, `QA-03→CAP-17.01`, and `QA-04→CAP-18.01`.
- `registry/capabilities.json` is the source of truth for atomic ownership and dependencies; `registry/skills.json` indexes stable skill IDs and must not conflate them with capability IDs.
- Every skill has a stable ID, a lowercase hyphenated `name`, and `description` frontmatter in `SKILL.md`.
- Source mutation, contract resolution, runtime verification, and contextual anti-slop review remain separate responsibilities.
- Research may be broad, but implementation stays inside the authorized impact boundary and preserves protected behavior.
- Static checks can prove metadata and fixture consistency only. They cannot prove host discovery, agent-driven routing, or real UI verification.
- Do not add third-party source, dependencies, host configuration, or production side effects without explicit approval and provenance checks.

## Local checks

Run from the repository root:

```sh
python3 tools/validation/validate_registry.py
python3 tools/routing/route_probe.py
python3 tools/retrieval/retrieve_knowledge.py --query "Swiss grid typography" --kind design-pack --max-results 1 --load-content
python3 -m unittest discover -s tests
```

The P0.1 report records the exact environment, Codex host invocation, results, limitations, and review checkpoint status. Codex project-level discovery was verified in a disposable fixture using `.agents/skills/`; that fixture is not a global installation.
