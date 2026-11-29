# MaduroLabs Skills — Project Handoff

Version: 0.1 · 2026-11-28

Status: A1 architecture proposal accepted as a working baseline in the conversation; empirical validation pending. This is a consolidated implementation handoff, not a verbatim archive of the discovery or research reports. Do not infer unrecorded approvals or treat candidate technologies as proven integrations.

## 1. Product objective

Build an open-source design engineering skillset for coding agents (initially Codex and Claude Code). It should produce intentional, context-appropriate, contemporary interfaces, preserve existing design strengths, prioritize the experience of each relevant user perspective, and verify real UI behavior. It must handle greenfield and brownfield projects, including complex application workspaces, not just landing pages. Avoid aesthetic homogenization and AI slop. Demonstrate effectiveness relative to vanilla agents and existing skillsets, with acceptable overhead.

Non-goals for MVP: custom agent runtime, dedicated orchestration server, vector database, frontend framework, custom browser engine, custom accessibility scanner, 22 custom agents, full native-platform automation, autonomous knowledge updates.

## 2. Capability baseline

Stable IDs are not to be recycled. DA-03, DA-04 and FE-03 were retired; FE-03 verification was deliberately consolidated into existing QA skills.

| ID | Skill | Primary responsibility |
|---|---|---|
| DI-01 | design-discovery | Product context, audience and brief |
| DI-02 | design-research | Research, knowledge retrieval and source analysis |
| DI-03 | design-direction | Design language selection and contextual composition |
| DI-04 | art-direction | Visual identity, expression and asset strategy (conditional) |
| DI-05 | design-assessment | Brownfield baseline and improvement strategy; reuse QA findings |
| DA-01 | design-system | Foundations, tokens, component anatomy and variants |
| DA-02 | page-design | Page, screen, workspace composition and adaptive layout |
| DA-05 | design-contract | Rules, authority, scope, inheritance and valid exceptions |
| EE-01 | ux-design | User perspectives, mental models, journeys, behavior preservation |
| EE-02 | interaction-design | Behavior, states, feedback and motion |
| EE-03 | accessibility | Inclusive design requirements |
| EE-04 | ux-writing | Interface copy, terminology and localization |
| FE-01 | ui-implementation | All UI source modifications within authorized scope |
| FE-02 | ui-performance | Profiling, optimization strategy and before/after measurements |
| QA-01 | design-audit | Design correctness and contract compliance |
| QA-02 | anti-slop | Contextual anti-pattern evaluation |
| QA-03 | visual-qa | Rendered UI inspection, responsive and visual regression |
| QA-04 | interaction-qa | Actual UI behavior, state, keyboard, accessibility and regression checks |
| QA-05 | ux-evaluation | Perspective-driven walkthroughs and prototype/usability evaluation |
| DG-01 | design-governance | Product design evolution, debt and approved baselines |
| DG-02 | design-knowledge-evolution | Knowledge, skillset evolution and evaluation lifecycle; maintainer only by default |
| OR-01 | ui-orchestrator | Routing, context, task state, authorization coordination, verification, remediation |

Standard distribution: 21 skills (exclude DG-02). Maintainer distribution: all 22. DG-02 rename to skillset-evolution was discussed but not finalized. Use the stable current name unless approved otherwise.

## 3. Non-negotiable principles

- One capability, one primary owner, multiple execution contexts. Groups are responsibility boundaries, not mandatory phases. Skills are not agents.
- Research broadly across the repository, implement within developer-authorized Impact Boundary. Behavior Scope may expand within that boundary when justified; agent cannot grant itself a larger boundary. Protected behaviors must remain intact.
- Reuse first; change with justification. Preserve existing visual identity and UX unless authorized to change them. Distinguish observed/inferred facts from approved rules.
- Adaptive Contract and Contextual Authority; never rewrite a rule merely to excuse a violation.
- User-centered, multi-perspective UX: relevant roles, goals, mental models, experience, accessibility, failure and recovery. Do not fabricate user research. Simulated walkthrough is not human usability testing.
- Behavior first, feedback second, motion third. Implement real interaction states, resilient data handling, appropriate accessibility and responsive behavior.
- Runtime verification before acceptance: actually observe rendered UI, operate real controls via relevant scenarios and inspect runtime. Static analysis, build, unit tests, DOM dumps or screenshot generation alone do not satisfy this requirement.
- Reuse QA skills in engineering verification and independent review modes; no separate FE verification skill. Reviewers do not own source mutations. If independent execution is unavailable, label a separate self-review honestly.
- No automatic anti-slop blacklist. Bold, uppercase, cards, gradients, minimalism and decoration may be justified. Evaluate intent, context, necessity, repetition, consistency and impact. Distinguish objective defects, contextual anti-patterns and aesthetic preferences.
- No mandatory gate can be offset by aesthetic scores. Missing evidence must be reported as blocked/unverified, not passed. Human authorization where required.
- Progressive disclosure, progressive governance, selective execution, durable context, versioned provenance and controlled knowledge adoption.
- Never perform unauthorized production side effects during tests. Prefer local fixtures and test accounts. Do not expose credentials in evidence.

## 4. Architecture baseline

Single canonical repository; portable Agent Skills format (`SKILL.md` with name/description frontmatter, selective references/assets/scripts); host-specific integrations separate. Candidate tooling: Node.js + TypeScript, JSON Schema, Playwright, axe-core, Git/GitHub Actions. Node is optional for instruction-only Portable mode. No separate runtime. Enforced mode may use validators, hooks and protected CI; host hooks are not a security guarantee. Verify versions, permissions and host availability before claims.

Logical repository structure (create only what is needed in current milestone):

```
skills/<skill>/SKILL.md
registry/{skills,capabilities,knowledge,providers}.json
knowledge/{principles,design-packs,design-systems,product-archetypes,technology-packs,ux-patterns,interaction-patterns,accessibility,ux-writing,anti-patterns,trends}/
contracts/{schemas,policies,templates,examples}/
tools/{validation,retrieval,evidence,verification,packaging}/
integrations/{codex,claude-code,generic}/
evaluations/{corpus,fixtures,rubrics,harness,reports}/
third-party/{manifests,licenses,notices}/
tests/
docs/{architecture,decisions,research,milestones}/
```

Registry: stable IDs, single atomic capability owner, activation conditions, inputs/outputs, execution modes, dependencies, tool requirements, permissions. Canonical capability ownership in capabilities registry; derive redundant metadata rather than edit two sources. Detect unresolved mandatory dependencies and cycles. Retain skill standalone usage with applicable policies. No domain knowledge inside orchestrator.

Orchestration: resolve context/scope -> select required capabilities and owners -> execute -> applicable runtime verification -> review -> quality gates -> remediate or accept/blocked/awaiting approval. E0 direct, E1 focused, E2 structured, E3 comprehensive are proposed execution depths; depth never waives required gates. Reuse valid artifacts. Single agent default; subagents optional for isolation or independent review. Bounded remediation, durable state, session recovery, no stale authority. Skills may be called across groups; use a structured handoff rather than copying full conversation history.

## 5. Adaptive Contract

Separate logical layers: DESIGN.md (identity and design intent, Google DESIGN.md compatible where feasible); persistent adaptive design policy; task authorization. Preserve existing authoritative token source; DTCG compatible when appropriate. No duplicate token systems.

Rule fields: stable ID, target property, scope, requirement, enforcement, changeAuthority, exceptions policy, provenance, validation, status. Enforcement levels: L4 locked, L3 required, L2 preferred, L1 guidance, L0 free. Authority is independent: human-only, delegated, justified, autonomous. A more specific scope does not automatically outrank a protected global rule. A valid override needs applicable authority. Unresolved conflicts block the relevant change.

Contextual Authority only when no rule governs: CA-0 autonomous, CA-1 justified, CA-2 approval required, CA-3 prohibited in current authority. It cannot override mandatory rules. Task authorization separately records behavior scope, impact boundary and protected behaviors. Semantic code impact cannot be fully validated by schema or file allowlists; use dependency analysis and regression review.

Exceptions: rule ID, narrow scope, rationale, approved authority, lifetime/expiry and status. Temporary exceptions do not silently become permanent. Governance manages lifecycle and debt; design-contract owns current rule resolution. Hard gate violations cannot be hidden as debt.

## 6. Knowledge and reuse strategy

File-based knowledge, metadata filtering + lexical search first. No vector DB until demonstrated need. Three independent pack dimensions: Design Pack (visual language), Product Archetype (product UX), Technology Pack (implementation and verification). Include provenance, source version/license, applicability, counterexamples and maturity K0 catalogued / K1 documented / K2 referenced / K3 validated. K3 requires rendered examples and evaluation evidence. Canonical HTML/CSS examples with JS when required, not templates to clone blindly. Shared knowledge packaging vs generated skill-local references is unresolved pending PoC.

Initial design pack candidates: Swiss, Editorial, Industrial, Minimalism, Neo-brutalism (K3 targets); Bauhaus, Japanese Minimalism, Organic, Retro-futurism, Playful (K2 targets). These are proposed priorities, not evidence of completed packs. Archetypes: marketing website, documentation, portfolio, dashboard, application workspace. Technology: web platform, HTML/CSS/JS, React/TS first; native and other framework-specific claims require tests.

External candidates (do not install blindly; verify versions, licenses and interfaces): UI/UX Pro Max retrieval/knowledge; Impeccable detector and knowledge; The-Gabri/design-skills examples; Taste Skill art direction and browser checks; Vercel Web Interface Guidelines; Emil Kowalski Skills for interaction/motion; Google DESIGN.md; DTCG; WCAG and WAI-ARIA APG. Use executable adapters, curated references or specification compatibility as appropriate. Do not import whole external workflows. Pin versions, inspect scripts, record file/asset provenance and licenses. Repository license not yet selected; MIT was suggested, not approved. Do not copy third-party material until rights are checked.

## 7. Verification and evidence

Web-first, platform-extensible. Observe + Operate + Inspect. Prefer actual browser tools/Playwright for exploratory walkthroughs and Playwright Test for reproducible regression; axe-core plus keyboard/manual/assistive testing as applicable. Agent must actually access the rendered visual output, not just generate a screenshot. Avoid bypassing actionability with force-click or direct handler invocation when testing user interaction. Test relevant real flows and states, not a universal checklist. If tooling cannot observe or operate the UI, mandatory gate is blocked. Human handoff is allowed but must distinguish human evidence from agent verification.

Evidence manifest: task and scenario ID, actual method and provider, execution mode, application revision/tree digest including relevant uncommitted changes, environment and fixture version, viewport/browser where applicable, expected/actual outcome, artifact references, result. Record coverage and limitations. Invalidate affected evidence after code/environment changes. File existence or digest alone is not evidence of truthful testing. Do not auto-update golden baselines to hide regressions.

Unified findings: stable ID, owner, related skills, behavior/surface scope, expected/actual, evidence, severity, confidence (separate dimensions), contract references, remediation owner, status. Reuse evidence across relevant QA skills when valid.

QG-01 scope, QG-02 contract, QG-03 functionality, QG-04 visual, QG-05 accessibility, QG-06 UX, QG-07 anti-slop, QG-08 performance, QG-09 regression, QG-10 evidence, QG-11 authorization. Applicability and mandatory criteria must be explicit; N/A requires justification. Acceptance statuses: accepted, accepted-with-advisories, revision-required, blocked, awaiting-approval, rejected. Agent may report implementation completed but not accepted if mandatory verification missing.

Persistence: existing conventions first; candidate DESIGN.md + .design/ durable policy/decisions/baselines/debt and .design-cache/ task/evidence/temp. Not every task needs files for all 20 logical artifact types. Keep sensitive data out; retain acceptance evidence appropriately. No database in MVP.

## 8. Verification backlog and risk

All empirical checks are pending as of this handoff. VER-01 loading, 02 routing, 03 knowledge retrieval, 04 contract resolution, 05 behavior scope, 06 browser operation, 07 visual QA, 08 interaction QA, 09 anti-slop, 10 evidence integrity, 11 completion enforcement, 12 session recovery, 13 independent review, 14 upstream integration, 15 provenance/license, 16 multi-perspective UX, 17 execution efficiency, 18 comparative benchmark.

Primary risks: overengineering, false assurance, aesthetic homogenization, stale evidence, permission bypass, false positives, token overhead, unverified host compatibility, licensing and upstream supply chain. Separate documented, proposed, empirically verified and blocked status. No fabricated tests or upstream claims. Prior research is preliminary documentation/source survey, not an executable audit.

## 9. Immediate phase: P0 architectural PoC (before M0 production implementation)

Use a disposable, local fixture and a minimal vertical slice. Do not modify real consumer repositories in P0.1; later brownfield PoC may use an isolated copy of Ruseact Example with explicit authorization. P0 is not the full 22-skill implementation. No mass scaffolding or publication.

- P0.1: Skill discovery and cross-skill routing. Begin with ui-orchestrator and minimal design-contract, ui-implementation, visual-qa, interaction-qa, anti-slop prototypes. Establish lightweight registry, a small local fixture or routing cases; prove actual host invocation when possible. Test one localized UI issue, one anti-slop-only review, one task with missing mandatory capability and one protected behavior case. Record expected vs actual skill selection, unnecessary activations, host/version, and blockers. Do not mark routing verified solely from static registry checks.
- P0.2: Shared knowledge packaging and selective resource loading.
- P0.3: Adaptive Contract authority, conflicts, exception and scope tests.
- P0.4: Real UI observe/operate/inspect, evidence validity and negative cases (e.g. clipped dropdown, non-clickable overlay, stale evidence).
- P0.5: Host completion hooks and evidence gates; test failure/bypass boundaries and honest blocked status.
- P0.6: Comparative smoke benchmark, not a superiority claim. Compare same task/model/start state/tool access and equivalent budgets; record quality, correctness, token/time/cost and intervention. Vanilla, Impeccable, UI/UX Pro Max, MaduroLabs prototype candidates. Keep pilot small; don't hardcode success percentages before pilot data. Include positive contextual exceptions and avoid self-judging as independent evidence.

At each checkpoint: report changes, commands and observed results, evidence paths, scope deviations, blockers, decisions needing approval and next step. Stop after requested checkpoint. If a host cannot test itself or other hosts, report the limitation and specify manual reproduction. Do not commit/push/merge unless asked; do not overwrite existing unrelated work or configuration.

## 10. Later implementation sequence (not authorized by P0.1)

M0 Foundation; M1 Core Contracts; M2 Knowledge Foundation; M3 Design Intelligence & Architecture; M4 Experience Engineering; M5 Engineering & QA; M6 Governance & Orchestration; M7 Host Integration & Distribution; M8 Evaluation & Hardening; M9 Public Release. Orchestrator/verification/evaluation prototypes begin at P0, not only at later milestones. Each milestone has a review and validation gate; architecture changes require a documented proposal and approval where applicable.

## 11. Open decisions

Repository name/visibility, project license, exact runtime/package versions, host installation paths, packaging strategy, artifact schema details, budget/threshold values and upstream pinning remain unresolved or require empirical verification. Node/TS, file-based persistence and web-first are working architecture choices, not proven compatibility claims. Do not treat illustrative schema examples or repo trees as mandatory implementation in P0.1.
