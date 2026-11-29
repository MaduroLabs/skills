import hashlib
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
from contract_model import validate_contract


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
        self.assertEqual({rule["enforcement"] for rule in contract["persistentPolicy"]["rules"]}, {"L2", "L3", "L4"})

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

    def test_resolver_does_not_mutate_contract_inputs(self):
        before = hashlib.sha256(CONTRACT.read_bytes()).hexdigest()
        for scenario_id in json.loads(SCENARIOS.read_text())["scenarios"]:
            resolve(scenario_id["id"])
        after = hashlib.sha256(CONTRACT.read_bytes()).hexdigest()
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
