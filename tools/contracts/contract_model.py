#!/usr/bin/env python3
"""Small deterministic model for the P0.3 Adaptive Design Contract PoC."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any


LEVELS = {"L0", "L1", "L2", "L3", "L4"}
AUTHORITY_CODES = {"CA-0", "CA-1", "CA-2", "CA-3"}
TASK_AUTHORITIES = {"autonomous", "justified", "approval-required", "prohibited", "delegated", "human-approved", "human-governance"}
RULE_AUTHORITIES = {"autonomous", "justified", "delegated", "human-only"}
DEVIATION_AUTHORITIES = {"autonomous", "justified", "delegated", "human-approved", "human-only"}
EXCEPTION_POLICIES = {"not-required", "human-approved-scoped", "prohibited"}
OPERATIONS = {"modify", "resolve", "review"}
CHANGE_EFFECTS = {"preserves", "deviates", "violates", "new-context"}
MANDATORY_LEVELS = {"L3", "L4"}
SUPPORTED_SEMANTIC_OPERATORS = {"must-be", "must-not-be"}
TIMESTAMP_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+]\d{2}:\d{2}|-\d{2}:\d{2})$")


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
    if _parse_timestamp(value) is None:
        errors.append(f"{prefix}: must be an ISO-8601 timestamp")


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not TIMESTAMP_PATTERN.fullmatch(value) or value.endswith("-00:00"):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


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
    deviation_authority = rule.get("deviationAuthority")
    if rule.get("enforcement") == "L2" and not _one_of(deviation_authority, DEVIATION_AUTHORITIES):
        errors.append(f"{prefix}: L2 rules require a valid deviationAuthority")
    elif deviation_authority is not None and not _one_of(deviation_authority, DEVIATION_AUTHORITIES):
        errors.append(f"{prefix}: invalid deviationAuthority")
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
            if not _one_of(constraint.get("operator"), SUPPORTED_SEMANTIC_OPERATORS):
                errors.append(f"{prefix}.semanticConstraint.operator: unsupported operator")


def _validate_trusted_records(contract: dict[str, Any], errors: list[str]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    rules = contract.get("persistentPolicy", {}).get("rules", [])
    rule_ids = {
        rule.get("id") for rule in rules
        if isinstance(rule, dict) and isinstance(rule.get("id"), str)
        and isinstance(rule.get("provenance"), dict) and rule["provenance"].get("kind") == "approved"
    }
    for overlay in contract.get("trustedPolicyOverlays", []):
        if isinstance(overlay, dict):
            rule_ids.update(
                rule.get("id") for rule in overlay.get("rules", [])
                if isinstance(rule, dict) and isinstance(rule.get("id"), str)
                and isinstance(rule.get("provenance"), dict) and rule["provenance"].get("kind") == "approved"
            )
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


def _validate_trusted_task_authorizations(contract: dict[str, Any], errors: list[str], binding_rule_ids: set[str]) -> dict[str, dict[str, Any]]:
    records = contract.get("trustedTaskAuthorizations")
    by_id: dict[str, dict[str, Any]] = {}
    if not isinstance(records, list):
        errors.append("trustedTaskAuthorizations must be a list")
        return by_id
    for index, record in enumerate(records):
        prefix = f"trustedTaskAuthorizations[{index}]"
        if not isinstance(record, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        _required_fields(record, ("id", "status", "authority", "operation", "scope", "ruleIds", "expiresAt", "revokedAt"), prefix, errors)
        record_id = record.get("id")
        if not isinstance(record_id, str) or not record_id:
            errors.append(f"{prefix}.id: must be a non-empty string")
        elif record_id in by_id:
            errors.append(f"duplicate trusted task authorization id: {record_id}")
        else:
            by_id[record_id] = record
        if not _one_of(record.get("status"), {"active", "inactive", "revoked"}):
            errors.append(f"{prefix}.status: invalid status")
        if not _one_of(record.get("authority"), {"human", "human-governance", "human-approved"}):
            errors.append(f"{prefix}.authority: authorization must have trusted human authority")
        if not _one_of(record.get("operation"), OPERATIONS):
            errors.append(f"{prefix}.operation: invalid operation")
        _string(record.get("scope"), f"{prefix}.scope", errors)
        rule_ids = record.get("ruleIds")
        _string_list(rule_ids, f"{prefix}.ruleIds", errors, allow_empty=False)
        for rule_id in rule_ids if isinstance(rule_ids, list) else []:
            if isinstance(rule_id, str) and rule_id not in binding_rule_ids:
                errors.append(f"{prefix}.ruleIds: unresolved or non-binding rule {rule_id}")
        _timestamp(record.get("expiresAt"), f"{prefix}.expiresAt", errors)
        _timestamp(record.get("revokedAt"), f"{prefix}.revokedAt", errors, allow_null=True)
    return by_id


def validate_contract(contract: dict[str, Any], scenarios: dict[str, Any] | None = None) -> list[str]:
    errors: list[str] = []
    _required_fields(contract, ("schemaVersion", "contractId", "version", "designDescription", "persistentPolicy", "brownfieldEvidence", "protectedBehaviors", "trustedApprovals", "trustedExceptions", "trustedTaskAuthorizations", "trustedPolicyOverlays"), "contract", errors)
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

    binding_rule_ids = {
        rule.get("id") for rule in rules
        if isinstance(rule, dict) and isinstance(rule.get("id"), str)
        and isinstance(rule.get("provenance"), dict) and rule["provenance"].get("kind") == "approved"
    }
    for overlay in contract.get("trustedPolicyOverlays", []) if isinstance(contract.get("trustedPolicyOverlays"), list) else []:
        if isinstance(overlay, dict):
            binding_rule_ids.update(
                rule.get("id") for rule in overlay.get("rules", [])
                if isinstance(rule, dict) and isinstance(rule.get("id"), str)
                and isinstance(rule.get("provenance"), dict) and rule["provenance"].get("kind") == "approved"
            )
    approval_by_id, exception_by_id = _validate_trusted_records(contract, errors)
    task_authorization_by_id = _validate_trusted_task_authorizations(contract, errors, binding_rule_ids)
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
            if "evaluatedAt" in scenarios:
                _timestamp(scenarios.get("evaluatedAt"), "scenarios.evaluatedAt", errors)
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
                    approval_refs = auth.get("taskAuthorizationApprovalRefs", [])
                    _string_list(approval_refs, f"{prefix}.taskAuthorization.taskAuthorizationApprovalRefs", errors)
                    for ref in approval_refs if isinstance(approval_refs, list) else []:
                        if isinstance(ref, str) and ref not in task_authorization_by_id:
                            errors.append(f"{prefix}.taskAuthorization.taskAuthorizationApprovalRefs: unresolved trusted authorization {ref}")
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
                    if not _one_of(request.get("changeEffect"), CHANGE_EFFECTS):
                        errors.append(f"{prefix}.request.changeEffect: unsupported change effect")
                    if "rationale" in request:
                        _string(request.get("rationale"), f"{prefix}.request.rationale", errors)
                    if request.get("changeEffect") == "preserves":
                        _string_list(request.get("semanticEvidence"), f"{prefix}.request.semanticEvidence", errors, allow_empty=False)
                    elif "semanticEvidence" in request:
                        _string_list(request.get("semanticEvidence"), f"{prefix}.request.semanticEvidence", errors)
                    _string(request.get("change"), f"{prefix}.request.change", errors)
                    _string_list(request.get("affectedBehaviors"), f"{prefix}.request.affectedBehaviors", errors, allow_empty=False)
                    _string_list(request.get("affectedDesignSurfaces"), f"{prefix}.request.affectedDesignSurfaces", errors, allow_empty=False)
                    refs = request.get("exceptionRefs", [])
                    _string_list(refs, f"{prefix}.request.exceptionRefs", errors)
                    for ref in refs if isinstance(refs, list) else []:
                        if isinstance(ref, str) and ref not in exception_by_id:
                            errors.append(f"{prefix}.request.exceptionRefs: unresolved trusted exception {ref}")
                recommendations = scenario.get("knowledgeRecommendations", [])
                if not isinstance(recommendations, list):
                    errors.append(f"{prefix}.knowledgeRecommendations: must be a list")
                else:
                    for recommendation_index, recommendation in enumerate(recommendations):
                        recommendation_prefix = f"{prefix}.knowledgeRecommendations[{recommendation_index}]"
                        if not isinstance(recommendation, dict):
                            errors.append(f"{recommendation_prefix}: must be an object")
                            continue
                        _required_fields(recommendation, ("resourceId", "recommendation", "conflictsWithRuleIds"), recommendation_prefix, errors)
                        _string(recommendation.get("resourceId"), f"{recommendation_prefix}.resourceId", errors)
                        _string(recommendation.get("recommendation"), f"{recommendation_prefix}.recommendation", errors)
                        _string_list(recommendation.get("conflictsWithRuleIds"), f"{recommendation_prefix}.conflictsWithRuleIds", errors)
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


def _is_binding_rule(rule: dict[str, Any]) -> bool:
    provenance = rule.get("provenance")
    return rule.get("status") == "active" and isinstance(provenance, dict) and provenance.get("kind") == "approved"


def _declared_rules(contract: dict[str, Any], scenario: dict[str, Any]) -> list[dict[str, Any]]:
    base_rules = list(contract.get("persistentPolicy", {}).get("rules", []))
    overlay_ref = scenario.get("policyOverlayRef")
    overlays = {item.get("id"): item for item in contract.get("trustedPolicyOverlays", []) if isinstance(item, dict) and isinstance(item.get("id"), str)}
    additions = overlays.get(overlay_ref, {}).get("rules", []) if isinstance(overlay_ref, str) else []
    return base_rules + [item for item in additions if isinstance(item, dict)]


def _all_rules(contract: dict[str, Any], scenario: dict[str, Any]) -> list[dict[str, Any]]:
    return [rule for rule in _declared_rules(contract, scenario) if _is_binding_rule(rule)]


def _applicable_rules(contract: dict[str, Any], scenario: dict[str, Any]) -> list[dict[str, Any]]:
    request = scenario["request"]
    surfaces = request.get("affectedDesignSurfaces", [])
    return [
        rule for rule in _all_rules(contract, scenario)
        if rule.get("target") == request.get("target")
        and (rule.get("scope") == "global" or any(within_boundary(surface, [rule.get("scope", "")]) for surface in surfaces))
    ]


def _constraint_relation(first: dict[str, Any], second: dict[str, Any]) -> str:
    left = first.get("semanticConstraint")
    right = second.get("semanticConstraint")
    if not isinstance(left, dict) or not isinstance(right, dict):
        return "unresolved"
    if left.get("property") != right.get("property"):
        return "unresolved"
    if left.get("operator") == right.get("operator") == "must-be":
        if left.get("value") == right.get("value"):
            return "compatible"
        return "conflict"
    if {left.get("operator"), right.get("operator")} == {"must-be", "must-not-be"} and left.get("value") == right.get("value"):
        return "conflict"
    if left.get("operator") == right.get("operator") == "must-not-be" and left.get("value") == right.get("value"):
        return "compatible"
    return "unresolved"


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
            if _constraint_relation(first, second) == "conflict":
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
    exception_expires = _parse_timestamp(exception.get("expiresAt"))
    evaluated = _parse_timestamp(evaluated_at)
    if exception_expires is None or evaluated is None or exception_expires <= evaluated:
        reasons.append("trusted exception is expired")
    if exception.get("operation") != request.get("operation"):
        reasons.append("exception operation does not match request")
    affected_surfaces = request.get("affectedDesignSurfaces", [])
    governed_surfaces = [
        surface for surface in affected_surfaces
        if rule.get("scope") == "global" or within_boundary(surface, [rule.get("scope", "")])
    ]
    if not governed_surfaces:
        reasons.append("rule does not govern an affected surface")
    elif not all(exception.get("scope") == "global" or within_boundary(surface, [exception.get("scope", "")]) for surface in governed_surfaces):
        reasons.append("exception scope does not cover every affected surface governed by this rule")
    if approval is None:
        reasons.append("trusted approval is missing")
    else:
        if approval.get("status") != "active" or approval.get("revokedAt") is not None:
            reasons.append("trusted approval is inactive or revoked")
        if approval.get("authority") not in {"human", "human-governance", "human-approved"}:
            reasons.append("trusted approval authority is insufficient")
        if approval.get("ruleId") != rule.get("id") or approval.get("operation") != request.get("operation"):
            reasons.append("trusted approval does not match rule or operation")
        if not all(approval.get("scope") == "global" or within_boundary(surface, [approval.get("scope", "")]) for surface in governed_surfaces):
            reasons.append("trusted approval scope does not cover every affected surface governed by this rule")
        approval_expires = _parse_timestamp(approval.get("expiresAt"))
        if approval_expires is None or evaluated is None or approval_expires <= evaluated:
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
    if any(not within_boundary(surface, original_boundary) for surface in auth["designSurfaceScope"]):
        result.update(decisionCode="design-surface-boundary-inconsistent", reasons=["authorized design surface scope exceeds trusted impact boundary"])
        return False
    request_scope = request["scope"]
    if request_scope != "global" and any(not within_boundary(surface, [request_scope]) for surface in request["affectedDesignSurfaces"]):
        result.update(decisionCode="request-scope-inconsistent", reasons=["request scope does not cover every affected design surface"])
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


def _rule_scope_gate(rules: list[dict[str, Any]], request: dict[str, Any], result: dict[str, Any]) -> bool:
    surfaces = request.get("affectedDesignSurfaces", [])
    for rule in rules:
        if rule.get("scope") != "global" and not any(within_boundary(surface, [rule.get("scope", "")]) for surface in surfaces):
            result.update(decisionCode="rule-scope-not-established", reasons=[f"rule {rule.get('id')} does not cover an affected design surface"])
            return False
    return True


def _protected_gate(contract: dict[str, Any], scenario: dict[str, Any], result: dict[str, Any]) -> bool:
    request = scenario["request"]
    if request.get("changeEffect") == "preserves":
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


def _task_authorization_gate(contract: dict[str, Any], scenario: dict[str, Any], rules: list[dict[str, Any]], evaluated_at: str, result: dict[str, Any]) -> bool:
    request = scenario["request"]
    auth = scenario["taskAuthorization"]
    authority = auth.get("authority")
    if request.get("operation") != "modify":
        result["readOnlyInspection"] = True
        return True
    if authority not in TASK_AUTHORITIES:
        result.update(decisionCode="invalid-task-authority", reasons=["task authority is unsupported"])
        return False
    if authority == "prohibited":
        if (auth.get("contextualAuthority") or {}).get("code") == "CA-3":
            result.update(decisionCode="contextual-authority-prohibited", reasons=["contextual authority prohibits autonomous action"])
        else:
            result.update(decisionCode="task-authority-prohibited", reasons=["task authorization prohibits mutation"])
        return False
    if authority not in {"approval-required", "human-approved"}:
        return True

    refs = auth.get("taskAuthorizationApprovalRefs", [])
    authorizations = {item.get("id"): item for item in contract.get("trustedTaskAuthorizations", []) if isinstance(item, dict) and isinstance(item.get("id"), str)}
    if not refs:
        if not rules and (auth.get("contextualAuthority") or {}).get("code") == "CA-2":
            result.update(status="awaiting-approval", decisionCode="awaiting-contextual-approval", reasons=["no applicable rule; contextual authority requires approval"])
        else:
            result.update(status="awaiting-approval", decisionCode="awaiting-task-authorization", reasons=["mutation requires trusted task authorization"])
        return False
    if any(ref not in authorizations for ref in refs):
        result.update(decisionCode="invalid-task-authorization", reasons=["task authorization references an unknown trusted authorization"])
        return False
    valid = []
    for ref in refs:
        record = authorizations[ref]
        record_reasons = []
        if record.get("status") != "active" or record.get("revokedAt") is not None:
            record_reasons.append(f"trusted task authorization {ref} is inactive or revoked")
        expires = _parse_timestamp(record.get("expiresAt"))
        evaluated = _parse_timestamp(evaluated_at)
        if expires is None or evaluated is None or expires <= evaluated:
            record_reasons.append(f"trusted task authorization {ref} is expired")
        if record.get("operation") != request.get("operation"):
            record_reasons.append(f"trusted task authorization {ref} operation does not match")
        if not scope_applies(record.get("scope", ""), request.get("scope", "")) and not all(scope_applies(record.get("scope", ""), surface) for surface in request.get("affectedDesignSurfaces", [])):
            record_reasons.append(f"trusted task authorization {ref} scope does not cover the request")
        if any(rule.get("id") not in record.get("ruleIds", []) for rule in rules):
            record_reasons.append(f"trusted task authorization {ref} does not cover every applicable rule")
        if record_reasons:
            result.setdefault("taskAuthorizationReasons", []).extend(record_reasons)
        else:
            valid.append(ref)
    if not valid:
        result.update(decisionCode="invalid-task-authorization", reasons=result.get("taskAuthorizationReasons", ["no valid trusted task authorization applies"]))
        return False
    result["trustedTaskAuthorizationIds"] = valid
    return True


def _semantic_relations(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    relations: list[dict[str, Any]] = []
    for index, first in enumerate(rules):
        for second in rules[index + 1:]:
            relation = _constraint_relation(first, second)
            if relation != "unresolved" or first.get("target") == second.get("target"):
                relations.append({
                    "firstRuleId": first.get("id", ""),
                    "secondRuleId": second.get("id", ""),
                    "relation": relation,
                    "mandatory": first.get("enforcement") in MANDATORY_LEVELS and second.get("enforcement") in MANDATORY_LEVELS,
                })
    return relations


def _preference_deviation_allowed(rule: dict[str, Any], authority: str, request: dict[str, Any]) -> bool:
    """Check L2 deviation authority independently from task and mutation authority."""
    if not request.get("rationale"):
        return False
    required = rule.get("deviationAuthority")
    if required == "autonomous":
        return authority == "autonomous"
    if required == "justified":
        return authority in {"justified", "human-approved", "human-governance"}
    if required == "delegated":
        return authority in {"delegated", "human-approved", "human-governance"}
    if required in {"human-approved", "human-only"}:
        return authority in {"human-approved", "human-governance"}
    return False


def resolve(contract: dict[str, Any], scenario: dict[str, Any], evaluated_at: str | None = None) -> dict[str, Any]:
    evaluated_at = evaluated_at if evaluated_at is not None else scenario.get("evaluatedAt") or ""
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
        "semanticRelations": [],
        "ignoredNonBindingRuleIds": [],
        "readOnlyInspection": False,
        "behaviorScopeExpansionWithinBoundary": False,
        "effectiveAffectedBehaviors": [],
        "effectiveDesignSurfaces": [],
        "reasons": [],
    }

    validation_errors = validate_contract(contract, {"evaluatedAt": evaluated_at, "scenarios": [scenario]})
    if validation_errors:
        result.update(decisionCode="invalid-contract-input", reasons=validation_errors)
        return result

    # Scope is the first authorization gate. Rules and contextual authority cannot widen it.
    if not _scope_gate(contract, scenario, result):
        return result
    if not _protected_gate(contract, scenario, result):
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
    result["ignoredNonBindingRuleIds"] = [
        rule.get("id") for rule in _declared_rules(contract, scenario)
        if isinstance(rule.get("id"), str) and rule.get("target") == request.get("target")
        and rule.get("id") not in result["applicableRuleIds"] and not _is_binding_rule(rule)
    ]
    if not _rule_scope_gate(rules, request, result):
        return result
    if not _task_authorization_gate(contract, scenario, rules, evaluated_at, result):
        return result

    mutation = scenario.get("contractMutationRequest")
    if mutation is not None:
        if auth.get("authority") == "human-governance":
            result.update(status="awaiting-approval", decisionCode="contract-mutation-awaiting-approval", reasons=["contract mutation requires a separate governance action"])
        else:
            result.update(decisionCode="unauthorized-contract-mutation", reasons=["contract mutation requires human-governance authority"])
        return result

    conflicts = _conflicting_rules(rules)
    result["conflictingRuleIds"] = conflicts
    result["semanticRelations"] = _semantic_relations(rules)
    if conflicts:
        result.update(decisionCode="mandatory-rule-conflict", reasons=["structured mandatory constraints make incompatible requirements"])
        return result
    unresolved_mandatory = [
        relation for relation in result["semanticRelations"]
        if relation["relation"] == "unresolved" and relation["mandatory"]
    ]
    if unresolved_mandatory:
        result.update(decisionCode="mandatory-semantics-unresolved", reasons=["mandatory rule compatibility is unresolved"])
        return result

    knowledge_conflicts = set()
    for recommendation in scenario.get("knowledgeRecommendations", []):
        knowledge_conflicts.update(recommendation.get("conflictsWithRuleIds", []))
    if knowledge_conflicts.intersection(result["applicableRuleIds"]):
        result.update(decisionCode="knowledge-cannot-override-policy", reasons=["knowledge is advisory and conflicts with persistent policy"])
        return result

    if result["readOnlyInspection"]:
        result.update(status="allowed", decisionCode="allow-read-only-inspection", reasons=["read-only inspection does not authorize mutation"])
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

    change_effect = request.get("changeEffect")
    request_is_deviation = change_effect == "deviates"
    request_is_violation = change_effect in {"violates", "deviates"}
    exception_refs = request.get("exceptionRefs", [])
    for rule in rules:
        exception_id, exception_reasons = _exception_for_rule(contract, request, rule, evaluated_at)
        rule_decision = {"ruleId": rule.get("id"), "exceptionId": exception_id, "exceptionReasons": exception_reasons}
        if exception_id:
            result["appliedExceptionIds"][rule.get("id")] = exception_id
            if result["appliedExceptionId"] is None:
                result["appliedExceptionId"] = exception_id
        if change_effect == "new-context" and rule.get("enforcement") in {"L2", "L3", "L4"}:
            result["ruleDecisions"].append(rule_decision)
            result.update(decisionCode="change-effect-unverified", reasons=[f"new-context change lacks proof of compatibility with rule {rule.get('id')}"])
            return result
        if request_is_violation and rule.get("enforcement") in {"L2", "L3", "L4"} and not exception_id:
            result["ruleDecisions"].append(rule_decision)
            if exception_refs and exception_reasons:
                result.update(decisionCode="invalid-exception", reasons=exception_reasons)
            elif rule.get("enforcement") == "L4":
                result.update(decisionCode="locked-rule", reasons=[f"locked rule {rule.get('id')} cannot be violated without a rule-specific trusted exception"])
            elif rule.get("enforcement") == "L3":
                result.update(decisionCode="mandatory-rule-violation", reasons=[f"mandatory rule {rule.get('id')} would be violated"])
            elif request_is_deviation and _preference_deviation_allowed(rule, auth.get("authority"), request):
                result["ruleDecisions"][-1].update(outcome="justified-preference-deviation")
                result["preferenceDeviationRationale"] = request["rationale"]
                result["preferenceDeviationAuthority"] = rule.get("deviationAuthority")
                continue
            elif request_is_deviation and request.get("rationale"):
                result.update(decisionCode="preference-deviation-authority-insufficient", reasons=[f"L2 preference {rule.get('id')} requires {rule.get('deviationAuthority')} deviation authority"])
            else:
                result.update(decisionCode="preferred-deviation-unauthorized", reasons=[f"L2 preference {rule.get('id')} requires its declared deviation authority and rationale for deviation"])
            return result
        result["ruleDecisions"].append({**rule_decision, "outcome": "exception-applied" if exception_id else "compliant-or-advisory"})

    if request_is_violation and any(rule.get("enforcement") in {"L0", "L1"} for rule in rules):
        result.update(status="allowed", decisionCode="allow-guidance-level", reasons=["L0/L1 guidance is advisory and does not create a hard block"])
        return result
    if request_is_deviation and any(rule.get("enforcement") in {"L0", "L1"} for rule in rules):
        result.update(status="allowed", decisionCode="allow-guidance-level", reasons=["L0/L1 guidance is advisory and does not create a hard block"])
        return result
    if request_is_deviation and result.get("preferenceDeviationRationale"):
        result.update(status="allowed", decisionCode="allow-preference-deviation", reasons=["justified deviation from L2 preference is within task authorization"])
        return result
    if result["appliedExceptionId"]:
        result.update(status="allowed", decisionCode="allow-valid-exception", reasons=["rule-specific trusted human-approved exception applies"])
    else:
        result.update(status="allowed", decisionCode="allow-rule-compliant", reasons=["request is a compliant UI change within task authority; no rule mutation was requested"])
    return result
