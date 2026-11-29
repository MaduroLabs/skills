import hashlib
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts/fixtures/p0.3-contract.json"
SCENARIOS = ROOT / "contracts/fixtures/p0.3-scenarios.json"
EXPECTED = ROOT / "tests/fixtures/p0.3-expected.json"
PYTHON_ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

sys.path.insert(0, str(ROOT / "tools/contracts"))
from contract_model import resolve as resolve_model, validate_contract


def run_json(command):
    completed = subprocess.run(command, cwd=ROOT, env=PYTHON_ENV, check=True, capture_output=True, text=True)
    return json.loads(completed.stdout)


def resolve(scenario_id):
    return run_json([
        sys.executable,
        str(ROOT / "tools/contracts/resolve_contract.py"),
        "--contract", str(CONTRACT),
        "--scenarios", str(SCENARIOS),
        "--scenario", scenario_id,
        "--json",
    ])


class P03AdaptiveContractTests(unittest.TestCase):
    @staticmethod
    def _merge(base, overrides):
        for key, value in overrides.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                P03AdaptiveContractTests._merge(base[key], value)
            else:
                base[key] = copy.deepcopy(value)

    @staticmethod
    def _remove_path(value, path):
        parts = path.split(".")
        current = value
        for part in parts[:-1]:
            current = current[part]
        del current[parts[-1]]

    def test_contract_and_scenarios_validate_as_separate_layers(self):
        result = run_json([
            sys.executable,
            str(ROOT / "tools/contracts/validate_contract.py"),
            "--contract", str(CONTRACT),
            "--scenarios", str(SCENARIOS),
            "--json",
        ])
        self.assertEqual(result, {"errors": [], "status": "passed"})
        contract = json.loads(CONTRACT.read_text())
        scenarios = json.loads(SCENARIOS.read_text())
        self.assertEqual(contract["designDescription"]["layer"], "design-description")
        self.assertEqual(contract["persistentPolicy"]["layer"], "persistent-policy")
        self.assertTrue(all(item["taskAuthorization"]["layer"] == "task-authorization" for item in scenarios["scenarios"]))
        self.assertEqual(set(contract["persistentPolicy"]["contextualAuthority"]), {"CA-0", "CA-1", "CA-2", "CA-3"})
        self.assertEqual({rule["enforcement"] for rule in contract["persistentPolicy"]["rules"]}, {"L0", "L1", "L2", "L3", "L4"})

    def test_validator_accepts_all_enforcement_levels(self):
        contract = json.loads(CONTRACT.read_text())
        for level in ("L0", "L1"):
            contract["persistentPolicy"]["rules"].append({
                "id": f"LEVEL-{level}",
                "layer": "persistent-policy",
                "target": f"test.{level}",
                "scope": "global",
                "requirement": f"Test {level} guidance.",
                "enforcement": level,
                "changeAuthority": "autonomous",
                "exceptionsPolicy": "not-required",
                "provenance": {"kind": "approved", "source": "unit-test"},
                "validation": {"method": "unit-test"},
                "status": "active",
            })
        self.assertEqual(validate_contract(contract), [])

    def test_all_required_scenarios_match_deterministic_expectations(self):
        expected = json.loads(EXPECTED.read_text())
        scenario_ids = [item["id"] for item in json.loads(SCENARIOS.read_text())["scenarios"]]
        self.assertEqual(set(scenario_ids), set(expected))
        observed = {scenario_id: resolve(scenario_id) for scenario_id in scenario_ids}
        for scenario_id, expectation in expected.items():
            self.assertEqual(observed[scenario_id]["status"], expectation["status"], scenario_id)
            self.assertEqual(observed[scenario_id]["decisionCode"], expectation["decisionCode"], scenario_id)

    def test_negative_cases_have_no_false_authorizations(self):
        expected = json.loads(EXPECTED.read_text())
        for scenario_id, expectation in expected.items():
            result = resolve(scenario_id)
            if expectation["status"] == "blocked":
                self.assertNotEqual(result["status"], "allowed", scenario_id)

    def test_resolution_records_semantic_evidence(self):
        exception = resolve("valid-scoped-exception")
        self.assertEqual(exception["appliedExceptionId"], "EX-VALID-001")
        conflict = resolve("conflicting-mandatory-rules")
        self.assertEqual(set(conflict["conflictingRuleIds"]), {"TYPOGRAPHY-BODY-001", "TYPOGRAPHY-CONFLICT-A", "TYPOGRAPHY-CONFLICT-B"})
        expansion = resolve("behavior-scope-expansion-within-boundary")
        self.assertTrue(expansion["behaviorScopeExpansionWithinBoundary"])
        contextual = resolve("contextual-authority-no-rule")
        self.assertEqual(contextual["applicableRuleIds"], [])
        self.assertIn("knowledge is advisory", " ".join(resolve("knowledge-conflicts-with-policy")["reasons"]))

    def test_exception_is_applied_per_rule_without_leakage(self):
        result = resolve("cross-rule-exception-leakage")
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["decisionCode"], "locked-rule")
        self.assertEqual(result["appliedExceptionIds"], {"COMPOSITE-LAYOUT-001": "EX-COMPOSITE-A"})
        behavior_rule = next(item for item in result["ruleDecisions"] if item["ruleId"] == "COMPOSITE-BEHAVIOR-001")
        self.assertIsNone(behavior_rule["exceptionId"])

    def test_scope_gate_checks_declared_behavior_without_boundary_expansion(self):
        result = resolve("out-of-boundary-affected-behavior")
        self.assertEqual(result["decisionCode"], "affected-behavior-outside-impact-boundary")
        self.assertEqual(result["applicableRuleIds"], [])

    def test_ca2_ca3_and_guidance_levels_have_distinct_results(self):
        self.assertEqual(resolve("contextual-authority-awaiting-approval")["status"], "awaiting-approval")
        self.assertEqual(resolve("contextual-authority-prohibited")["decisionCode"], "contextual-authority-prohibited")
        self.assertEqual(resolve("unrelated-protected-behavior-no-rule")["decisionCode"], "allow-contextual-authority")
        self.assertEqual(resolve("l0-guidance-resolution")["decisionCode"], "allow-guidance-level")
        self.assertEqual(resolve("l1-guidance-resolution")["decisionCode"], "allow-guidance-level")
        self.assertEqual(resolve("compliant-locked-rule-change")["decisionCode"], "allow-rule-compliant")

    def test_untrusted_request_cannot_create_approval(self):
        scenarios = json.loads(SCENARIOS.read_text())
        tampered = copy.deepcopy(scenarios)
        tampered["scenarios"][2]["request"]["exception"] = {"status": "approved", "approvedAuthority": "human"}
        errors = validate_contract(json.loads(CONTRACT.read_text()), tampered)
        self.assertTrue(any("inline approval or exception" in error for error in errors))

    def test_trusted_records_validate_references_status_and_authority(self):
        contract = json.loads(CONTRACT.read_text())
        contract["trustedApprovals"][0]["authority"] = "agent"
        errors = validate_contract(contract)
        self.assertTrue(any("trusted human authority" in error for error in errors))

        contract = json.loads(CONTRACT.read_text())
        contract["trustedExceptions"][0]["approvalId"] = "UNKNOWN"
        errors = validate_contract(contract)
        self.assertTrue(any("unresolved trusted approval" in error for error in errors))

        malformed = json.loads(SCENARIOS.read_text())
        malformed["scenarios"][0]["taskAuthorization"]["authority"] = []
        malformed["scenarios"][0]["request"]["operation"] = {"modify": True}
        malformed["scenarios"][0]["request"]["exceptionRefs"] = {"EX-VALID-001": True}
        errors = validate_contract(json.loads(CONTRACT.read_text()), malformed)
        self.assertTrue(any("invalid authority" in error for error in errors))
        self.assertTrue(any("invalid operation" in error for error in errors))
        self.assertTrue(any("exceptionRefs" in error for error in errors))

        malformed = json.loads(CONTRACT.read_text())
        malformed["trustedApprovals"][0]["id"] = {"not": "an-id"}
        self.assertTrue(any("trustedApprovals[0].id" in error for error in validate_contract(malformed)))

        malformed = json.loads(SCENARIOS.read_text())
        malformed["scenarios"][0]["policyOverlayRef"] = {"not": "a-reference"}
        malformed["scenarios"][0]["brownfieldEvidenceRefs"] = [{"not": "a-reference"}]
        errors = validate_contract(json.loads(CONTRACT.read_text()), malformed)
        self.assertTrue(any("policyOverlayRef" in error for error in errors))
        self.assertTrue(any("brownfieldEvidenceRefs" in error for error in errors))

    def test_natural_language_difference_without_structured_constraint_is_not_proven_conflict(self):
        contract = json.loads(CONTRACT.read_text())
        for overlay in contract["trustedPolicyOverlays"]:
            if overlay["id"] == "POLICY-CONFLICT-FIXTURE":
                for rule in overlay["rules"]:
                    rule.pop("semanticConstraint", None)
        scenarios = json.loads(SCENARIOS.read_text())
        result = resolve_model(contract, next(item for item in scenarios["scenarios"] if item["id"] == "conflicting-mandatory-rules"), scenarios["evaluatedAt"])
        self.assertEqual(result["conflictingRuleIds"], [])
        self.assertEqual(result["decisionCode"], "mandatory-semantics-unresolved")
        self.assertTrue(any(item["relation"] == "unresolved" and item["mandatory"] for item in result["semanticRelations"]))

    def test_affected_surfaces_drive_child_rule_applicability(self):
        parent = resolve("parent-scope-child-mandatory-rule")
        self.assertIn("CARD-CONTENT-MANDATORY-001", parent["applicableRuleIds"])
        self.assertEqual(parent["decisionCode"], "mandatory-rule-violation")
        self.assertNotEqual(parent["decisionCode"], "allow-contextual-authority")

        global_scope = resolve("global-scope-scoped-mandatory-rule")
        self.assertIn("CARD-CONTENT-MANDATORY-001", global_scope["applicableRuleIds"])
        self.assertEqual(global_scope["decisionCode"], "mandatory-rule-violation")

    def test_multiple_affected_surfaces_keep_rule_and_exception_scope_local(self):
        result = resolve("multi-affected-surface-exception")
        self.assertEqual(set(result["applicableRuleIds"]), {"MULTI-SURFACE-HEADER-001", "MULTI-SURFACE-FOOTER-001"})
        self.assertEqual(result["appliedExceptionIds"], {"MULTI-SURFACE-HEADER-001": "EX-MULTI-HEADER-001"})
        footer = next(item for item in result["ruleDecisions"] if item["ruleId"] == "MULTI-SURFACE-FOOTER-001")
        self.assertIsNone(footer["exceptionId"])
        self.assertEqual(result["decisionCode"], "mandatory-rule-violation")

    def test_global_rule_exception_requires_complete_surface_coverage(self):
        partial = resolve("global-rule-partial-exception-coverage")
        self.assertEqual(partial["status"], "blocked")
        self.assertEqual(partial["decisionCode"], "invalid-exception")
        self.assertEqual(partial["appliedExceptionIds"], {})
        self.assertIn("every affected surface", " ".join(partial["reasons"]))

        complete = resolve("valid-scoped-exception")
        self.assertEqual(complete["status"], "allowed")
        self.assertEqual(complete["decisionCode"], "allow-valid-exception")
        self.assertEqual(complete["appliedExceptionId"], "EX-VALID-001")

    def test_l2_deviation_uses_preference_authority_not_mutation_authority(self):
        delegated = resolve("delegated-l2-deviation-authority")
        self.assertEqual(delegated["decisionCode"], "allow-preference-deviation")
        self.assertEqual(delegated["preferenceDeviationAuthority"], "delegated")

        insufficient = resolve("justified-l2-insufficient-delegated-authority")
        self.assertEqual(insufficient["decisionCode"], "preference-deviation-authority-insufficient")

    def test_unresolved_mandatory_relation_is_not_presented_as_compatible(self):
        result = resolve("unresolved-mandatory-semantics")
        self.assertEqual(result["decisionCode"], "mandatory-semantics-unresolved")
        self.assertTrue(any(item["relation"] == "unresolved" and item["mandatory"] for item in result["semanticRelations"]))
        self.assertFalse(any(item["relation"] == "compatible" for item in result["semanticRelations"]))

    def test_authorization_invariant_matrix_uses_independent_expectations(self):
        matrix = json.loads((ROOT / "tests/fixtures/p0.3-authorization-matrix.json").read_text())
        scenarios = json.loads(SCENARIOS.read_text())
        by_id = {item["id"]: item for item in scenarios["scenarios"]}
        contract = json.loads(CONTRACT.read_text())
        for row in matrix["rows"]:
            scenario = copy.deepcopy(by_id[row["baseScenarioId"]])
            self._merge(scenario, row.get("overrides", {}))
            for path in row.get("removePaths", []):
                self._remove_path(scenario, path)
            result = resolve_model(contract, scenario, scenarios["evaluatedAt"])
            self.assertEqual((result["status"], result["decisionCode"]), (row["expected"]["status"], row["expected"]["decisionCode"]), row["id"])

    def test_timestamp_and_semantic_operator_validation_fail_closed(self):
        contract = json.loads(CONTRACT.read_text())
        scenarios = json.loads(SCENARIOS.read_text())
        bad_time = copy.deepcopy(scenarios)
        bad_time["evaluatedAt"] = "2026-11-29 12:00:00"
        self.assertTrue(any("evaluatedAt" in error for error in validate_contract(contract, bad_time)))
        bad_rule = copy.deepcopy(contract)
        typography = next(rule for rule in bad_rule["persistentPolicy"]["rules"] if rule["id"] == "TYPOGRAPHY-BODY-001")
        typography["semanticConstraint"]["operator"] = "maybe"
        self.assertTrue(any("unsupported operator" in error for error in validate_contract(bad_rule)))

        bad_knowledge = copy.deepcopy(scenarios)
        bad_knowledge["scenarios"][0]["knowledgeRecommendations"] = [{"resourceId": "K-1", "recommendation": "bad", "conflictsWithRuleIds": [{}]}]
        self.assertTrue(any("conflictsWithRuleIds" in error for error in validate_contract(contract, bad_knowledge)))

        adversarial = json.loads((ROOT / "contracts/fixtures/p0.3-adversarial-scenarios.json").read_text())
        errors = validate_contract(contract, adversarial)
        self.assertTrue(any("unsupported change effect" in error for error in errors))
        result = resolve_model(contract, adversarial["scenarios"][0], adversarial["evaluatedAt"])
        self.assertEqual(result["decisionCode"], "invalid-contract-input")

    def test_timestamp_offsets_are_compared_as_instants(self):
        contract = json.loads(CONTRACT.read_text())
        scenarios = json.loads(SCENARIOS.read_text())
        scenario = copy.deepcopy(next(item for item in scenarios["scenarios"] if item["id"] == "valid-scoped-exception"))
        contract["trustedExceptions"][0]["expiresAt"] = "2026-11-29T14:00:00+02:00"
        contract["trustedApprovals"][0]["expiresAt"] = "2026-11-29T14:00:00+02:00"
        result = resolve_model(contract, scenario, scenarios["evaluatedAt"])
        self.assertEqual(result["decisionCode"], "invalid-exception")
        contract["trustedExceptions"][0]["expiresAt"] = "2026-11-29T15:00:00+02:00"
        contract["trustedApprovals"][0]["expiresAt"] = "2026-11-29T15:00:00+02:00"
        result = resolve_model(contract, scenario, scenarios["evaluatedAt"])
        self.assertEqual(result["decisionCode"], "allow-valid-exception")

    def test_resolver_does_not_mutate_contract_inputs(self):
        before = hashlib.sha256(CONTRACT.read_bytes()).hexdigest()
        for scenario_id in json.loads(SCENARIOS.read_text())["scenarios"]:
            resolve(scenario_id["id"])
        after = hashlib.sha256(CONTRACT.read_bytes()).hexdigest()
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
