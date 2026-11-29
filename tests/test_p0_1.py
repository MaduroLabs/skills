import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_json(script: str) -> dict:
    completed = subprocess.run(
        [sys.executable, str(ROOT / script), "--json"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)


class P01PrototypeTests(unittest.TestCase):
    def test_registry_is_consistent(self):
        result = run_json("tools/validation/validate_registry.py")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["capabilityDomainCount"], 6)
        self.assertEqual(result["atomicCapabilityCount"], 6)
        self.assertEqual(result["skillCount"], 6)
        self.assertEqual(result["routingCaseCount"], 4)

    def test_routing_cases_match_expected_routes(self):
        result = run_json("tools/routing/route_probe.py")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["passedCaseCount"], 4)
        blocked = next(item for item in result["results"] if item["caseId"] == "missing-mandatory-capability")
        self.assertEqual(blocked["status"], "blocked")
        self.assertEqual(blocked["missingMandatorySkillIds"], ["DI-01"])
        self.assertEqual(blocked["missingMandatoryAtomicCapabilityIds"], ["CAP-08.02"])


if __name__ == "__main__":
    unittest.main()
