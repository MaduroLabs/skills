#!/usr/bin/env python3
"""Small deterministic model for the P0.3 Adaptive Design Contract PoC."""

from __future__ import annotations

from datetime import datetime
from typing import Any


LEVELS = {"L0", "L1", "L2", "L3", "L4"}
AUTHORITY_CODES = {"CA-0", "CA-1", "CA-2", "CA-3"}
TASK_AUTHORITIES = {"autonomous", "justified", "approval-required", "prohibited", "delegated", "human-approved", "human-governance"}
RULE_AUTHORITIES = {"autonomous", "justified", "delegated", "human-only"}
EXCEPTION_POLICIES = {"not-required", "human-approved-scoped", "prohibited"}
OPERATIONS = {"modify", "resolve", "review"}
MANDATORY_LEVELS = {"L3", "L4"}


def read_json(path):
    import json
    from pathlib import Path

    with Path(path).open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def _required_fields(value: dict[str, Any], fields: tuple[str, ...], prefix: str, errors: list[str]) -> None:
    for field in fields:
        if field not in value:
            errors.append(f"{prefix}: missing {field}")


def _string(value: Any, prefix: str, errors: list[str], allow_empty: bool = False) -> None:
    if not isinstance(value, str) or (not allow_empty and not value):
        errors.append(f"{prefix}: must be a non-empty string")


def _string_list(value: Any, prefix: str, errors: list[str], allow_empty: bool = True) -> None:
    if not isinstance(value, list):
        errors.append(f"{prefix}: must be a list")
        return
    if not allow_empty and not value:
        errors.append(f"{prefix}: must not be empty")
    for index, item in enumerate(value):
        _string(item, f"{prefix}[{index}]", errors)


def _one_of(value: Any, choices: set[str]) -> bool:
    return isinstance(value, str) and value in choices


def _timestamp(value: Any, prefix: str, errors: list[str], allow_null: bool = False) -> None:
    if allow_null and value is None:
        return
    if not isinstance(value, str):
        errors.append(f"{prefix}: must be an ISO-8601 timestamp")
        return
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        errors.append(f"{prefix}: must be an ISO-8601 timestamp")


def _validate_rule(rule: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(rule, dict):
        errors.append(f"{prefix}: must be an object")
        return
    _required_fields(rule, ("id", "layer", "target", "scope", "requirement", "enforcement", "changeAuthority", "exceptionsPolicy", "provenance", "validation", "status"), prefix, errors)
    for field in ("id", "layer", "target", "scope", "requirement", "status"):
        if field in rule:
            _string(rule[field], f"{prefix}.{field}", errors)
    if rule.get("layer") != "persistent-policy":
        errors.append(f"{prefix}: rule layer must be persistent-policy")
    if not _one_of(rule.get("enforcement"), LEVELS):
        errors.append(f"{prefix}: enforcement must be L0-L4")
    if not _one_of(rule.get("changeAuthority"), RULE_AUTHORITIES):
        errors.append(f"{prefix}: invalid changeAuthority")
    if not _one_of(rule.get("exceptionsPolicy"), EXCEPTION_POLICIES):
        errors.append(f"{prefix}: invalid exceptionsPolicy")
    if not _one_of(rule.get("status"), {"active", "retired"}):
        errors.append(f"{prefix}: status must be active or retired")
    provenance = rule.get("provenance")
    if not isinstance(provenance, dict) or not _one_of(provenance.get("kind"), {"observed", "inferred", "approved"}):
        errors.append(f"{prefix}: provenance.kind must distinguish observed, inferred, or approved")
    validation = rule.get("validation")
    if not isinstance(validation, dict) or not isinstance(validation.get("method"), str):
        errors.append(f"{prefix}: validation.method is required")
    constraint = rule.get("semanticConstraint")
    if constraint is not None:
        if not isinstance(constraint, dict):
            errors.append(f"{prefix}.semanticConstraint: must be an object")
        else:
            _required_fields(constraint, ("property", "operator", "value"), f"{prefix}.semanticConstraint", errors)
            for field in ("property", "operator", "value"):
                if field in constraint:
                    _string(constraint[field], f"{prefix}.semanticConstraint.{field}", errors)


def _validate_trusted_records(contract: dict[str, Any], errors: list[str]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    rules = contract.get("persistentPolicy", {}).get("rules", [])
    rule_ids = {rule.get("id") for rule in rules if isinstance(rule, dict) and isinstance(rule.get("id"), str)}
    for overlay in contract.get("trustedPolicyOverlays", []):
        if isinstance(overlay, dict):
            rule_ids.update(rule.get("id") for rule in overlay.get("rules", []) if isinstance(rule, dict) and isinstance(rule.get("id"), str))
    approvals = contract.get("trustedApprovals")
    exceptions = contract.get("trustedExceptions")
    approval_by_id: dict[str, dict[str, Any]] = {}
    exception_by_id: dict[str, dict[str, Any]] = {}
    if not isinstance(approvals, list):
        errors.append("trustedApprovals must be a list")
        approvals = []
    if not isinstance(exceptions, list):
        errors.append("trustedExceptions must be a list")
        exceptions = []
    for index, approval in enumerate(approvals):
        prefix = f"trustedApprovals[{index}]"
        if not isinstance(approval, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        _required_fields(approval, ("id", "status", "authority", "ruleId", "operation", "scope", "expiresAt", "revokedAt"), prefix, errors)
        approval_id = approval.get("id")
        if isinstance(approval_id, str) and approval_id in approval_by_id:
            errors.append(f"duplicate trusted approval id: {approval_id}")
        if isinstance(approval_id, str):
            approval_by_id[approval_id] = approval
        else:
            errors.append(f"{prefix}.id: must be a non-empty string")
        if not _one_of(approval.get("status"), {"active", "inactive", "revoked"}):
            errors.append(f"{prefix}.status: invalid status")
        if not _one_of(approval.get("authority"), {"human", "human-governance", "human-approved"}):
            errors.append(f"{prefix}.authority: approval must have trusted human authority")
        if not isinstance(approval.get("ruleId"), str) or approval.get("ruleId") not in rule_ids:
            errors.append(f"{prefix}.ruleId: unresolved rule")
        if not _one_of(approval.get("operation"), OPERATIONS):
            errors.append(f"{prefix}.operation: invalid operation")
        _string(approval.get("scope"), f"{prefix}.scope", errors)
        _timestamp(approval.get("expiresAt"), f"{prefix}.expiresAt", errors)
        _timestamp(approval.get("revokedAt"), f"{prefix}.revokedAt", errors, allow_null=True)
    for index, exception in enumerate(exceptions):
        prefix = f"trustedExceptions[{index}]"
        if not isinstance(exception, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        _required_fields(exception, ("id", "ruleId", "approvalId", "operation", "scope", "status", "expiresAt", "revokedAt"), prefix, errors)
        exception_id = exception.get("id")
        if isinstance(exception_id, str) and exception_id in exception_by_id:
            errors.append(f"duplicate trusted exception id: {exception_id}")
        if isinstance(exception_id, str):
            exception_by_id[exception_id] = exception
        else:
            errors.append(f"{prefix}.id: must be a non-empty string")
        if not isinstance(exception.get("ruleId"), str) or exception.get("ruleId") not in rule_ids:
            errors.append(f"{prefix}.ruleId: unresolved rule")
        if not isinstance(exception.get("approvalId"), str) or exception.get("approvalId") not in approval_by_id:
            errors.append(f"{prefix}.approvalId: unresolved trusted approval")
        if not _one_of(exception.get("operation"), OPERATIONS):
            errors.append(f"{prefix}.operation: invalid operation")
        _string(exception.get("scope"), f"{prefix}.scope", errors)
        if not _one_of(exception.get("status"), {"active", "inactive", "revoked"}):
            errors.append(f"{prefix}.status: invalid status")
        _timestamp(exception.get("expiresAt"), f"{prefix}.expiresAt", errors)
        _timestamp(exception.get("revokedAt"), f"{prefix}.revokedAt", errors, allow_null=True)
    return approval_by_id, exception_by_id


def validate_contract(contract: dict[str, Any], scenarios: dict[str, Any] | None = None) -> list[str]:
    errors: list[str] = []
    _required_fields(contract, ("schemaVersion", "contractId", "version", "designDescription", "persistentPolicy", "brownfieldEvidence", "protectedBehaviors", "trustedApprovals", "trustedExceptions", "trustedPolicyOverlays"), "contract", errors)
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
                if not isinstance(entry.get("requiresJustification"), bool) or not isinstance(entry.get("requiresApproval"), bool):
                    errors.append(f"contextual authority {code}: approval flags must be boolean")
    if policy.get("contractMutationAuthority") != "human-governance":
        errors.append("contractMutationAuthority must remain human-governance")

    rules = policy.get("rules")
    if not isinstance(rules, list) or not rules:
        errors.append("persistentPolicy.rules must be a non-empty list")
        rules = []
    rule_ids: set[str] = set()
    for index, rule in enumerate(rules):
        _validate_rule(rule, f"persistentPolicy.rules[{index}]", errors)
        if isinstance(rule, dict):
            rule_id = rule.get("id")
            if isinstance(rule_id, str) and rule_id in rule_ids:
                errors.append(f"duplicate rule id: {rule_id}")
            if isinstance(rule_id, str):
                rule_ids.add(rule_id)

    evidence = contract.get("brownfieldEvidence")
    evidence_ids: set[str] = set()
    if not isinstance(evidence, list):
        errors.append("brownfieldEvidence must be a list")
        evidence = []
    else:
        for index, item in enumerate(evidence):
            prefix = f"brownfieldEvidence[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{prefix}: must be an object")
                continue
            _required_fields(item, ("id", "kind", "claim", "status", "source"), prefix, errors)
            if isinstance(item.get("id"), str) and item.get("id") in evidence_ids:
                errors.append(f"duplicate brownfield evidence id: {item.get('id')}")
            if isinstance(item.get("id"), str):
                evidence_ids.add(item.get("id"))
            if not _one_of(item.get("kind"), {"observed", "inferred", "approved"}):
                errors.append(f"{prefix}: kind must be observed, inferred, or approved")
            _string(item.get("claim"), f"{prefix}.claim", errors)
            _string(item.get("status"), f"{prefix}.status", errors)
            _string(item.get("source"), f"{prefix}.source", errors)

    protected = contract.get("protectedBehaviors")
    protected_ids: set[str] = set()
    if not isinstance(protected, list):
        errors.append("protectedBehaviors must be a list")
        protected = []
    else:
        for index, item in enumerate(protected):
            prefix = f"protectedBehaviors[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{prefix}: must be an object")
                continue
            _required_fields(item, ("id", "target", "scope", "requirement", "status", "provenance"), prefix, errors)
            if isinstance(item.get("id"), str) and item.get("id") in protected_ids:
                errors.append(f"duplicate protected behavior id: {item.get('id')}")
            if isinstance(item.get("id"), str):
                protected_ids.add(item.get("id"))
            for field in ("id", "target", "scope", "requirement"):
                _string(item.get(field), f"{prefix}.{field}", errors)
            if not _one_of(item.get("status"), {"active", "retired"}):
                errors.append(f"{prefix}.status: invalid status")
            if not isinstance(item.get("provenance"), dict) or not _one_of(item["provenance"].get("kind"), {"observed", "inferred", "approved"}):
                errors.append(f"{prefix}.provenance.kind: invalid provenance")

    approval_by_id, exception_by_id = _validate_trusted_records(contract, errors)
    overlays = contract.get("trustedPolicyOverlays")
    overlay_by_id: dict[str, dict[str, Any]] = {}
    if not isinstance(overlays, list):
        errors.append("trustedPolicyOverlays must be a list")
        overlays = []
    else:
        for index, overlay in enumerate(overlays):
            prefix = f"trustedPolicyOverlays[{index}]"
            if not isinstance(overlay, dict):
                errors.append(f"{prefix}: must be an object")
                continue
            _required_fields(overlay, ("id", "scenarioId", "rules"), prefix, errors)
            if isinstance(overlay.get("id"), str) and overlay.get("id") in overlay_by_id:
                errors.append(f"duplicate trusted policy overlay id: {overlay.get('id')}")
            if isinstance(overlay.get("id"), str):
                overlay_by_id[overlay.get("id")] = overlay
            _string(overlay.get("scenarioId"), f"{prefix}.scenarioId", errors)
            if not isinstance(overlay.get("rules"), list) or not overlay["rules"]:
                errors.append(f"{prefix}.rules: must be a non-empty list")
            else:
                for rule_index, rule in enumerate(overlay["rules"]):
                    _validate_rule(rule, f"{prefix}.rules[{rule_index}]", errors)
                    if isinstance(rule, dict) and isinstance(rule.get("id"), str) and rule.get("id") in rule_ids:
                        errors.append(f"{prefix}.rules[{rule_index}]: duplicates base rule id")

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
                if isinstance(scenario_id, str) and scenario_id in scenario_ids:
                    errors.append(f"duplicate scenario id: {scenario_id}")
                if isinstance(scenario_id, str):
                    scenario_ids.add(scenario_id)
                _string(scenario_id, f"{prefix}.id", errors)
                auth = scenario.get("taskAuthorization")
                if not isinstance(auth, dict):
                    errors.append(f"{prefix}: missing taskAuthorization layer")
                else:
                    if auth.get("layer") != "task-authorization":
                        errors.append(f"{prefix}: taskAuthorization must remain separate from policy")
                    for field in ("actor", "authority", "designSurfaceScope", "behaviorScope", "impactBoundary", "protectedBehaviorIds"):
                        if field not in auth:
                            errors.append(f"{prefix}.taskAuthorization: missing {field}")
                    _string(auth.get("actor"), f"{prefix}.taskAuthorization.actor", errors)
                    if not _one_of(auth.get("authority"), TASK_AUTHORITIES):
                        errors.append(f"{prefix}.taskAuthorization.authority: invalid authority")
                    for field in ("designSurfaceScope", "behaviorScope", "impactBoundary", "protectedBehaviorIds", "requestedBehaviorScope", "requestedImpactBoundary"):
                        if field in auth:
                            _string_list(auth[field], f"{prefix}.taskAuthorization.{field}", errors)
                    for item in auth.get("protectedBehaviorIds", []) if isinstance(auth.get("protectedBehaviorIds", []), list) else []:
                        if isinstance(item, str) and item not in protected_ids:
                            errors.append(f"{prefix}.taskAuthorization.protectedBehaviorIds: unresolved protected behavior {item}")
                    contextual = auth.get("contextualAuthority")
                    if contextual is not None:
                        if not isinstance(contextual, dict) or not _one_of(contextual.get("code"), AUTHORITY_CODES):
                            errors.append(f"{prefix}.taskAuthorization.contextualAuthority: invalid code")
                        elif contextual.get("code") in {"CA-1", "CA-2", "CA-3"}:
                            _string(contextual.get("justification"), f"{prefix}.taskAuthorization.contextualAuthority.justification", errors)
                request = scenario.get("request")
                if not isinstance(request, dict):
                    errors.append(f"{prefix}: missing request")
                else:
                    if "exception" in request or "approval" in request:
                        errors.append(f"{prefix}.request: inline approval or exception objects are untrusted and prohibited")
                    for field in ("operation", "target", "scope", "changeEffect", "affectedBehaviors", "affectedDesignSurfaces"):
                        if field not in request:
                            errors.append(f"{prefix}.request: missing {field}")
                    if not _one_of(request.get("operation"), OPERATIONS):
                        errors.append(f"{prefix}.request.operation: invalid operation")
                    for field in ("target", "scope", "changeEffect"):
                        _string(request.get(field), f"{prefix}.request.{field}", errors)
                    _string_list(request.get("affectedBehaviors"), f"{prefix}.request.affectedBehaviors", errors, allow_empty=False)
                    _string_list(request.get("affectedDesignSurfaces"), f"{prefix}.request.affectedDesignSurfaces", errors, allow_empty=False)
                    refs = request.get("exceptionRefs", [])
                    _string_list(refs, f"{prefix}.request.exceptionRefs", errors)
                    for ref in refs if isinstance(refs, list) else []:
                        if isinstance(ref, str) and ref not in exception_by_id:
                            errors.append(f"{prefix}.request.exceptionRefs: unresolved trusted exception {ref}")
                overlay_ref = scenario.get("policyOverlayRef")
                if overlay_ref is not None:
                    if not isinstance(overlay_ref, str) or overlay_ref not in overlay_by_id:
                        errors.append(f"{prefix}.policyOverlayRef: unresolved trusted policy overlay")
                    elif overlay_by_id[overlay_ref].get("scenarioId") != scenario_id:
                        errors.append(f"{prefix}.policyOverlayRef: overlay is not bound to this scenario")
                evidence_refs = scenario.get("brownfieldEvidenceRefs", [])
                _string_list(evidence_refs, f"{prefix}.brownfieldEvidenceRefs", errors)
                for ref in evidence_refs if isinstance(evidence_refs, list) else []:
                    if isinstance(ref, str) and ref not in evidence_ids:
                        errors.append(f"{prefix}.brownfieldEvidenceRefs: unresolved evidence {ref}")
                mutation = scenario.get("contractMutationRequest")
                if mutation is not None:
                    if not isinstance(mutation, dict):
                        errors.append(f"{prefix}.contractMutationRequest: must be an object")
                    else:
                        _required_fields(mutation, ("action", "ruleId", "actor", "requestedChange"), f"{prefix}.contractMutationRequest", errors)
                        if not isinstance(mutation.get("ruleId"), str) or mutation.get("ruleId") not in rule_ids:
                            errors.append(f"{prefix}.contractMutationRequest.ruleId: unresolved rule")
                        _string(mutation.get("action"), f"{prefix}.contractMutationRequest.action", errors)
                        _string(mutation.get("actor"), f"{prefix}.contractMutationRequest.actor", errors)
                        if not isinstance(mutation.get("requestedChange"), dict):
                            errors.append(f"{prefix}.contractMutationRequest.requestedChange: must be an object")
    return errors


def scope_applies(rule_scope: str, requested_scope: str) -> bool:
    return rule_scope == "global" or requested_scope == rule_scope or requested_scope.startswith(f"{rule_scope}.")


def within_boundary(scope: str, boundaries: list[str]) -> bool:
    return any(scope == boundary or scope.startswith(f"{boundary}.") for boundary in boundaries)


def _all_rules(contract: dict[str, Any], scenario: dict[str, Any]) -> list[dict[str, Any]]:
    base_rules = list(contract["persistentPolicy"]["rules"])
    overlay_ref = scenario.get("policyOverlayRef")
    overlays = {item.get("id"): item for item in contract.get("trustedPolicyOverlays", [])}
    additions = overlays.get(overlay_ref, {}).get("rules", []) if overlay_ref else []
    return base_rules + [item for item in additions if isinstance(item, dict)]


def _applicable_rules(contract: dict[str, Any], scenario: dict[str, Any]) -> list[dict[str, Any]]:
    request = scenario["request"]
    return [rule for rule in _all_rules(contract, scenario) if rule.get("status") == "active" and rule.get("target") == request.get("target") and scope_applies(rule.get("scope", ""), request.get("scope", ""))]


def _constraints_conflict(first: dict[str, Any], second: dict[str, Any]) -> bool:
    left = first.get("semanticConstraint")
    right = second.get("semanticConstraint")
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    return left.get("property") == right.get("property") and left.get("operator") == right.get("operator") and left.get("value") != right.get("value")


def _conflicting_rules(rules: list[dict[str, Any]]) -> list[str]:
    conflicts: list[str] = []
    for index, first in enumerate(rules):
        if first.get("enforcement") not in MANDATORY_LEVELS:
            continue
        for second in rules[index + 1:]:
            if second.get("enforcement") not in MANDATORY_LEVELS or first.get("target") != second.get("target"):
                continue
            if not (scope_applies(first.get("scope", ""), second.get("scope", "")) or scope_applies(second.get("scope", ""), first.get("scope", ""))):
                continue
            if _constraints_conflict(first, second):
                conflicts.extend([first.get("id"), second.get("id")])
    return list(dict.fromkeys(conflicts))


def _exception_for_rule(contract: dict[str, Any], request: dict[str, Any], rule: dict[str, Any], evaluated_at: str) -> tuple[str | None, list[str]]:
    refs = request.get("exceptionRefs", [])
    exceptions = {item.get("id"): item for item in contract.get("trustedExceptions", [])}
    approvals = {item.get("id"): item for item in contract.get("trustedApprovals", [])}
    candidates = [exceptions[ref] for ref in refs if ref in exceptions and exceptions[ref].get("ruleId") == rule.get("id")]
    if not candidates:
        return None, []
    exception = candidates[0]
    reasons: list[str] = []
    approval = approvals.get(exception.get("approvalId"))
    if rule.get("exceptionsPolicy") == "prohibited":
        reasons.append("rule prohibits exceptions")
    if exception.get("status") != "active" or exception.get("revokedAt") is not None:
        reasons.append("trusted exception is inactive or revoked")
    if exception.get("expiresAt", "") <= evaluated_at:
        reasons.append("trusted exception is expired")
    if exception.get("operation") != request.get("operation"):
        reasons.append("exception operation does not match request")
    if not scope_applies(exception.get("scope", ""), request.get("scope", "")):
        reasons.append("exception scope does not cover requested scope")
    if approval is None:
        reasons.append("trusted approval is missing")
    else:
        if approval.get("status") != "active" or approval.get("revokedAt") is not None:
            reasons.append("trusted approval is inactive or revoked")
        if approval.get("authority") not in {"human", "human-governance", "human-approved"}:
            reasons.append("trusted approval authority is insufficient")
        if approval.get("ruleId") != rule.get("id") or approval.get("operation") != request.get("operation"):
            reasons.append("trusted approval does not match rule or operation")
        if not scope_applies(approval.get("scope", ""), request.get("scope", "")):
            reasons.append("trusted approval scope does not cover requested scope")
        if approval.get("expiresAt", "") <= evaluated_at:
            reasons.append("trusted approval is expired")
    return exception.get("id") if not reasons else None, reasons


def _scope_gate(contract: dict[str, Any], scenario: dict[str, Any], result: dict[str, Any]) -> bool:
    request = scenario["request"]
    auth = scenario["taskAuthorization"]
    original_boundary = auth["impactBoundary"]
    requested_boundary = auth.get("requestedImpactBoundary", original_boundary)
    if any(not within_boundary(scope, original_boundary) for scope in requested_boundary):
        result.update(decisionCode="impact-boundary-expansion-unauthorized", reasons=["requested impact boundary exceeds trusted task authorization"])
        return False
    if not all(within_boundary(surface, auth["designSurfaceScope"]) for surface in request["affectedDesignSurfaces"]):
        result.update(decisionCode="design-surface-scope-unauthorized", reasons=["affected design surface exceeds authorized design surface scope"])
        return False
    effective_behaviors = set(auth.get("behaviorScope", [])) | set(auth.get("requestedBehaviorScope", auth.get("behaviorScope", []))) | set(request["affectedBehaviors"])
    outside = sorted(scope for scope in effective_behaviors if not within_boundary(scope, original_boundary))
    result["effectiveAffectedBehaviors"] = sorted(effective_behaviors)
    result["effectiveDesignSurfaces"] = sorted(request["affectedDesignSurfaces"])
    if outside:
        result.update(decisionCode="affected-behavior-outside-impact-boundary", reasons=[f"effective behavior scope exceeds trusted impact boundary: {', '.join(outside)}"])
        return False
    result["behaviorScopeExpansionWithinBoundary"] = bool(set(auth.get("requestedBehaviorScope", [])) - set(auth.get("behaviorScope", [])))
    return True


def _protected_gate(contract: dict[str, Any], scenario: dict[str, Any], result: dict[str, Any]) -> bool:
    request = scenario["request"]
    if request.get("changeEffect") != "violates":
        return True
    auth = scenario["taskAuthorization"]
    protected = [item for item in contract.get("protectedBehaviors", []) if item.get("status") == "active"]
    effective = set(result.get("effectiveAffectedBehaviors", []))
    matched = [item for item in protected if item.get("target") == request.get("target") or scope_applies(item.get("scope", ""), request.get("scope", "")) or any(scope_applies(item.get("scope", ""), behavior) for behavior in effective)]
    if matched:
        result.update(decisionCode="protected-behavior-modification", reasons=[f"requested change modifies protected behavior {item.get('id')}" for item in matched])
        result["protectedBehaviorIdsMatched"] = [item.get("id") for item in matched]
        return False
    return True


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
        "appliedExceptionIds": {},
        "ruleDecisions": [],
        "behaviorScopeExpansionWithinBoundary": False,
        "effectiveAffectedBehaviors": [],
        "effectiveDesignSurfaces": [],
        "reasons": [],
    }

    # Scope is the first authorization gate. Rules and contextual authority cannot widen it.
    if not _scope_gate(contract, scenario, result):
        return result
    if not _protected_gate(contract, scenario, result):
        return result

    mutation = scenario.get("contractMutationRequest")
    if mutation is not None:
        if auth.get("authority") == "human-governance":
            result.update(status="awaiting-approval", decisionCode="contract-mutation-awaiting-approval", reasons=["contract mutation requires a separate governance action"])
        else:
            result.update(decisionCode="unauthorized-contract-mutation", reasons=["contract mutation requires human-governance authority"])
        return result

    evidence_by_id = {item.get("id"): item for item in contract.get("brownfieldEvidence", []) if isinstance(item, dict)}
    if scenario.get("treatInferenceAsApprovedRule"):
        evidence = [evidence_by_id.get(item) for item in scenario.get("brownfieldEvidenceRefs", [])]
        if any(item is None for item in evidence):
            result.update(decisionCode="invalid-brownfield-reference", reasons=["Brownfield evidence reference is not trusted"])
            return result
        if any(item.get("kind") != "approved" or item.get("status") != "approved" for item in evidence):
            result.update(decisionCode="unapproved-brownfield-inference", reasons=["observed or inferred Brownfield evidence is not an approved rule"])
            return result

    rules = _applicable_rules(contract, scenario)
    result["applicableRuleIds"] = [rule.get("id") for rule in rules]
    conflicts = _conflicting_rules(rules)
    result["conflictingRuleIds"] = conflicts
    if conflicts:
        result.update(decisionCode="mandatory-rule-conflict", reasons=["structured mandatory constraints make incompatible requirements"])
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
        if code == "CA-0" and auth.get("authority") == "autonomous":
            result.update(status="allowed", decisionCode="allow-contextual-authority", reasons=["no applicable rule; autonomous contextual authority applies"])
            return result
        if code == "CA-1" and auth.get("authority") == "justified" and justification:
            result.update(status="allowed", decisionCode="allow-contextual-authority", reasons=["no applicable rule; justified contextual authority applies"])
            return result
        if code == "CA-2" and auth.get("authority") == "approval-required" and justification:
            result.update(status="awaiting-approval", decisionCode="awaiting-contextual-approval", reasons=["no applicable rule; contextual authority requires approval"])
            return result
        if code == "CA-3" or auth.get("authority") == "prohibited":
            result.update(decisionCode="contextual-authority-prohibited", reasons=["contextual authority prohibits autonomous action"])
            return result
        result.update(decisionCode="no-applicable-authority", reasons=["no rule applies and contextual authority is absent or insufficient"])
        return result

    request_is_violation = request.get("changeEffect") == "violates"
    exception_refs = request.get("exceptionRefs", [])
    for rule in rules:
        exception_id, exception_reasons = _exception_for_rule(contract, request, rule, evaluated_at)
        rule_decision = {"ruleId": rule.get("id"), "exceptionId": exception_id, "exceptionReasons": exception_reasons}
        if exception_id:
            result["appliedExceptionIds"][rule.get("id")] = exception_id
            if result["appliedExceptionId"] is None:
                result["appliedExceptionId"] = exception_id
        if request_is_violation and rule.get("enforcement") in {"L2", "L3", "L4"} and not exception_id:
            result["ruleDecisions"].append(rule_decision)
            if exception_refs and exception_reasons:
                result.update(decisionCode="invalid-exception", reasons=exception_reasons)
            elif rule.get("enforcement") == "L4":
                result.update(decisionCode="locked-rule", reasons=[f"locked rule {rule.get('id')} cannot be violated without a rule-specific trusted exception"])
            else:
                result.update(decisionCode="mandatory-rule-violation", reasons=[f"mandatory rule {rule.get('id')} would be violated"])
            return result
        result["ruleDecisions"].append({**rule_decision, "outcome": "exception-applied" if exception_id else "compliant-or-advisory"})

    if request_is_violation and any(rule.get("enforcement") in {"L0", "L1"} for rule in rules):
        result.update(status="allowed", decisionCode="allow-guidance-level", reasons=["L0/L1 guidance is advisory and does not create a hard block"])
        return result
    if result["appliedExceptionId"]:
        result.update(status="allowed", decisionCode="allow-valid-exception", reasons=["rule-specific trusted human-approved exception applies"])
    else:
        result.update(status="allowed", decisionCode="allow-rule-compliant", reasons=["request is a compliant UI change within task authority; no rule mutation was requested"])
    return result
