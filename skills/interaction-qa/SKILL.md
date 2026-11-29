---
name: interaction-qa
description: Operate real UI controls and verify states, keyboard behavior, accessibility-relevant interaction, and regressions.
---

# Interaction QA

Use this skill when a task changes or depends on actual UI behavior, state transitions, keyboard operation, feedback, or accessibility-relevant interaction.

## Responsibilities

- Observe and operate the real control through the relevant user scenario, including success, failure, loading, empty, and recovery states when applicable.
- Verify keyboard reachability, focus behavior, labels, actionability, and protected behaviors.
- Record expected versus actual outcome, method/provider, environment, scenario, evidence, severity, confidence, and limitations.
- Avoid stale evidence by tying findings to the tested revision and fixture.

## Boundaries

- Do not invoke handlers directly, bypass actionability with force-clicks, or treat a DOM dump as proof of operation.
- If the UI cannot be operated, report the applicable gate as blocked or unverified.
- Do not edit source or claim that a passing interaction scenario proves visual quality.
