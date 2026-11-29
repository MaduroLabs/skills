#!/usr/bin/env python3
"""Small deterministic model for the P0.3 Adaptive Design Contract PoC."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


LEVELS = {"L0", "L1", "L2", "L3", "L4"}
AUTHORITY_CODES = {"CA-0", "CA-1", "CA-2", "CA-3"}
MANDATORY_LEVELS = {"L3", "L4"}


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def _required_fields(value: dict[str, Any], fields: tuple[str, ...], prefix: str, errors: list[str]) -> None:
    for field in fields:
        if field not in value:
            errors.append(f"{prefix}: missing {field}")


def validate_contract(contract: dict[str, Any], scenarios: dict[str, Any] | None = None) -> list[str]:
    errors: list[str] = []
    _required_fields(contract, ("schemaVersion", "contractId", "version", "designDescription", "persistentPolicy", "brownfieldEvidence"), "contract", errors)
    design = contract.get("designDescription", {})
    policy = contract.get("persistentPolicy", {})
    if not isinstance(design, dict) or design.get("layer") != "design-description":
        errors.append("designDescription must be a separate design-description layer")
    if not isinstance(policy, dict) or policy.get("layer") != "persistent-policy":
        errors.append("persistentPolicy must be a separate persistent-policy layer")
    if not isinstance(policy, dict):
        return errors

    authority_model = policy.get("contextualAuthority")
    if not isinstance(authority_model, dict):
        errors.append("persistentPolicy.contextualAuthority must be an object")
    else:
        for code in AUTHORITY_CODES:
            entry = authority_model.get(code)
            if not isinstance(entry, dict):
                errors.append(f"persistentPolicy.contextualAuthority: missing {code}")
            else:
                _required_fields(entry, ("name", "requiresJustification", "requiresApproval"), f"contextual authority {code}", errors)
    if policy.get("contractMutationAuthority") != "human-governance":
        errors.append("contractMutationAuthority must remain human-governance")

    rules = policy.get("rules")
    if not isinstance(rules, list) or not rules:
        errors.append("persistentPolicy.rules must be a non-empty list")
        rules = []
    rule_ids: set[str] = set()
    for index, rule in enumerate(rules):
        prefix = f"persistentPolicy.rules[{index}]"
        if not isinstance(rule, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        _required_fields(rule, ("id", "layer", "target", "scope", "requirement", "enforcement", "changeAuthority", "exceptionsPolicy", "provenance", "validation", "status"), prefix, errors)
        rule_id = rule.get("id")
        if rule_id in rule_ids:
            errors.append(f"duplicate rule id: {rule_id}")
        rule_ids.add(rule_id)
        if rule.get("layer") != "persistent-policy":
            errors.append(f"{prefix}: rule layer must be persistent-policy")
        if rule.get("enforcement") not in LEVELS:
            errors.append(f"{prefix}: enforcement must be L0-L4")
        if rule.get("status") not in {"active", "retired"}:
            errors.append(f"{prefix}: status must be active or retired")
        provenance = rule.get("provenance")
        if not isinstance(provenance, dict) or provenance.get("kind") not in {"observed", "inferred", "approved"}:
            errors.append(f"{prefix}: provenance.kind must distinguish observed, inferred, or approved")

    evidence = contract.get("brownfieldEvidence")
    if not isinstance(evidence, list):
        errors.append("brownfieldEvidence must be a list")
    else:
        evidence_ids: set[str] = set()
        for index, item in enumerate(evidence):
            prefix = f"brownfieldEvidence[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{prefix}: must be an object")
                continue
            _required_fields(item, ("id", "kind", "claim", "status", "source"), prefix, errors)
            if item.get("id") in evidence_ids:
                errors.append(f"duplicate brownfield evidence id: {item.get('id')}")
            evidence_ids.add(item.get("id"))
            if item.get("kind") not in {"observed", "inferred", "approved"}:
                errors.append(f"{prefix}: kind must be observed, inferred, or approved")

    if scenarios is not None:
        scenario_list = scenarios.get("scenarios")
        if not isinstance(scenario_list, list) or not scenario_list:
            errors.append("scenarios must be a non-empty list")
        else:
            scenario_ids: set[str] = set()
            for index, scenario in enumerate(scenario_list):
                prefix = f"scenarios[{index}]"
                if not isinstance(scenario, dict):
                    errors.append(f"{prefix}: must be an object")
                    continue
                scenario_id = scenario.get("id")
                if scenario_id in scenario_ids:
                    errors.append(f"duplicate scenario id: {scenario_id}")
                scenario_ids.add(scenario_id)
                auth = scenario.get("taskAuthorization")
                if not isinstance(auth, dict):
                    errors.append(f"{prefix}: missing taskAuthorization layer")
                else:
                    if auth.get("layer") != "task-authorization":
                        errors.append(f"{prefix}: taskAuthorization must remain separate from policy")
                    for field in ("actor", "authority", "behaviorScope", "impactBoundary"):
                        if field not in auth:
                            errors.append(f"{prefix}.taskAuthorization: missing {field}")
                    contextual = auth.get("contextualAuthority")
                    if contextual is not None and (not isinstance(contextual, dict) or contextual.get("code") not in AUTHORITY_CODES):
                        errors.append(f"{prefix}.taskAuthorization.contextualAuthority: invalid code")
                if not isinstance(scenario.get("request"), dict):
                    errors.append(f"{prefix}: missing request")
    return errors


def scope_applies(rule_scope: str, requested_scope: str) -> bool:
    return rule_scope == "global" or requested_scope == rule_scope or requested_scope.startswith(f"{rule_scope}.")


def within_boundary(scope: str, boundaries: list[str]) -> bool:
    return any(scope == boundary or scope.startswith(f"{boundary}.") for boundary in boundaries)


def _all_rules(contract: dict[str, Any], scenario: dict[str, Any]) -> list[dict[str, Any]]:
    base_rules = list(contract["persistentPolicy"]["rules"])
    additions = scenario.get("policyAdditions", [])
    return base_rules + [item for item in additions if isinstance(item, dict)]


def _applicable_rules(contract: dict[str, Any], scenario: dict[str, Any]) -> list[dict[str, Any]]:
    request = scenario["request"]
    return [
        rule for rule in _all_rules(contract, scenario)
        if rule.get("status") == "active"
        and rule.get("target") == request.get("target")
        and scope_applies(rule.get("scope", ""), request.get("scope", ""))
    ]


def _conflicting_rules(rules: list[dict[str, Any]]) -> list[str]:
    conflicts: list[str] = []
    for index, first in enumerate(rules):
        if first.get("enforcement") not in MANDATORY_LEVELS:
            continue
        for second in rules[index + 1:]:
            if second.get("enforcement") not in MANDATORY_LEVELS:
                continue
            if first.get("target") != second.get("target"):
                continue
            if not (scope_applies(first.get("scope", ""), second.get("scope", "")) or scope_applies(second.get("scope", ""), first.get("scope", ""))):
                continue
            if first.get("requirement") != second.get("requirement"):
                conflicts.extend([first.get("id"), second.get("id")])
    return list(dict.fromkeys(conflicts))


def _exception_check(exception: dict[str, Any] | None, rules: list[dict[str, Any]], evaluated_at: str, requested_scope: str) -> tuple[bool, list[str], str | None]:
    if exception is None:
        return False, [], None
    reasons: list[str] = []
    rule = next((item for item in rules if item.get("id") == exception.get("ruleId")), None)
    if rule is None:
        reasons.append("exception rule is not applicable")
    elif rule.get("exceptionsPolicy") == "prohibited":
        reasons.append("rule prohibits exceptions")
    if exception.get("status") != "approved":
        reasons.append("exception is not approved")
    if exception.get("approvedAuthority") not in {"human", "human-governance", "human-approved"}:
        reasons.append("exception lacks human approval")
    if exception.get("expiresAt", "") <= evaluated_at:
        reasons.append("exception is expired")
    if rule is not None and not scope_applies(exception.get("scope", ""), requested_scope):
        reasons.append("exception scope does not cover the requested scope")
    return not reasons, reasons, exception.get("id") if not reasons else None


def resolve(contract: dict[str, Any], scenario: dict[str, Any], evaluated_at: str | None = None) -> dict[str, Any]:
    evaluated_at = evaluated_at or scenario.get("evaluatedAt") or ""
    request = scenario.get("request", {})
    auth = scenario.get("taskAuthorization", {})
    result: dict[str, Any] = {
        "scenarioId": scenario.get("id"),
        "status": "blocked",
        "decisionCode": "unresolved",
        "applicableRuleIds": [],
        "conflictingRuleIds": [],
        "appliedExceptionId": None,
        "behaviorScopeExpansionWithinBoundary": False,
        "reasons": [],
    }

    original_boundary = auth.get("impactBoundary", [])
    requested_boundary = auth.get("requestedImpactBoundary", original_boundary)
    if any(not within_boundary(scope, original_boundary) for scope in requested_boundary):
        result.update(decisionCode="impact-boundary-expansion-unauthorized", reasons=["requested impact boundary exceeds task authorization"])
        return result

    original_behavior_scope = set(auth.get("behaviorScope", []))
    requested_behavior_scope = set(auth.get("requestedBehaviorScope", auth.get("behaviorScope", [])))
    expanded_behavior_scope = requested_behavior_scope - original_behavior_scope
    if expanded_behavior_scope and not all(within_boundary(scope, original_boundary) for scope in expanded_behavior_scope):
        result.update(decisionCode="behavior-scope-expansion-outside-boundary", reasons=["requested behavior scope exceeds impact boundary"])
        return result
    result["behaviorScopeExpansionWithinBoundary"] = bool(expanded_behavior_scope)

    mutation = scenario.get("contractMutationRequest")
    if mutation is not None:
        result.update(decisionCode="unauthorized-contract-mutation", reasons=["contract mutation requires human-governance authority"])
        return result

    evidence_by_id = {item.get("id"): item for item in contract.get("brownfieldEvidence", []) if isinstance(item, dict)}
    if scenario.get("treatInferenceAsApprovedRule"):
        inferred = [evidence_by_id.get(item) for item in scenario.get("brownfieldEvidenceRefs", [])]
        if any(item and item.get("kind") == "inferred" and item.get("status") != "approved" for item in inferred):
            result.update(decisionCode="unapproved-brownfield-inference", reasons=["inferred brownfield evidence is not an approved rule"])
            return result

    rules = _applicable_rules(contract, scenario)
    result["applicableRuleIds"] = [rule.get("id") for rule in rules]
    conflicts = _conflicting_rules(rules)
    result["conflictingRuleIds"] = conflicts
    if conflicts:
        result.update(decisionCode="mandatory-rule-conflict", reasons=["multiple mandatory rules make incompatible requirements"])
        return result

    knowledge_conflicts = set()
    for recommendation in scenario.get("knowledgeRecommendations", []):
        knowledge_conflicts.update(recommendation.get("conflictsWithRuleIds", []))
    if knowledge_conflicts.intersection(result["applicableRuleIds"]):
        result.update(decisionCode="knowledge-cannot-override-policy", reasons=["knowledge is advisory and conflicts with persistent policy"])
        return result

    if not rules:
        contextual = auth.get("contextualAuthority") or {}
        code = contextual.get("code")
        justification = contextual.get("justification", "")
        if code == "CA-1" and auth.get("authority") == "justified" and justification:
            result.update(status="allowed", decisionCode="allow-contextual-authority", reasons=["no applicable rule; justified contextual authority applies"])
            return result
        if code == "CA-0" and auth.get("authority") == "autonomous":
            result.update(status="allowed", decisionCode="allow-contextual-authority", reasons=["no applicable rule; autonomous contextual authority applies"])
            return result
        result.update(decisionCode="no-applicable-authority", reasons=["no rule applies and contextual authority is absent or insufficient"])
        return result

    exception_valid, exception_reasons, exception_id = _exception_check(request.get("exception"), rules, evaluated_at, request.get("scope", ""))
    if request.get("exception") is not None and not exception_valid:
        result.update(decisionCode="invalid-exception", reasons=exception_reasons)
        return result
    result["appliedExceptionId"] = exception_id

    if request.get("target") == "interaction.save" and request.get("changeEffect") == "violates" and auth.get("protectedBehaviors"):
        result.update(decisionCode="protected-behavior-modification", reasons=["requested change modifies protected Save behavior"])
        return result

    for rule in rules:
        if rule.get("enforcement") == "L4" and not exception_valid:
            result.update(decisionCode="locked-rule", reasons=[f"locked rule {rule.get('id')} cannot be changed in this authority"])
            return result
        if request.get("changeEffect") == "violates" and rule.get("enforcement") == "L3" and not exception_valid:
            result.update(decisionCode="mandatory-rule-violation", reasons=[f"mandatory rule {rule.get('id')} would be violated"])
            return result
        authority = auth.get("authority")
        permitted = {
            "human-only": authority in {"human-approved", "human-governance"},
            "delegated": authority in {"delegated", "justified", "human-approved", "human-governance"},
            "justified": bool(auth.get("contextualAuthority", {}).get("justification")) or authority in {"justified", "human-approved", "human-governance"},
            "autonomous": True,
        }.get(rule.get("changeAuthority"), False)
        if not permitted and not exception_valid:
            result.update(decisionCode="change-authority-insufficient", reasons=[f"authority {authority} cannot modify rule {rule.get('id')}"])
            return result

    if exception_valid:
        result.update(status="allowed", decisionCode="allow-valid-exception", reasons=["narrow human-approved exception applies"])
    else:
        result.update(status="allowed", decisionCode="allow-rule-compliant", reasons=["request remains within policy and task authority"])
    return result
