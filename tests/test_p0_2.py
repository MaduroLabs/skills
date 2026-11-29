import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON_ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def run_json(command):
    completed = subprocess.run(command, cwd=ROOT, env=PYTHON_ENV, check=True, capture_output=True, text=True)
    return json.loads(completed.stdout)


class P02KnowledgeTests(unittest.TestCase):
    def test_ownership_matches_g1_id_mapping(self):
        baseline = json.loads((ROOT / "tests/fixtures/g1-capability-ownership.json").read_text())
        skills = json.loads((ROOT / "registry/skills.json").read_text())["skills"]
        expected = {item["skillId"]: item["atomicCapabilityId"] for item in baseline["mappings"]}
        actual = {
            skill["id"]: skill["ownedAtomicCapabilityIds"][0]
            for skill in skills
        }
        self.assertEqual(actual, expected)

    def test_ownership_semantics_match_g1_baseline(self):
        baseline = json.loads((ROOT / "tests/fixtures/g1-capability-ownership.json").read_text())
        capabilities = json.loads((ROOT / "registry/capabilities.json").read_text())
        skills = json.loads((ROOT / "registry/skills.json").read_text())
        domains = {item["id"]: item for item in capabilities["capabilityDomains"]}
        atomic = {item["id"]: item for item in capabilities["atomicCapabilities"]}
        indexed_skills = {item["id"]: item for item in skills["skills"]}

        for mapping in baseline["mappings"]:
            skill = indexed_skills[mapping["skillId"]]
            capability = atomic[mapping["atomicCapabilityId"]]
            domain = domains[mapping["capabilityDomainId"]]
            self.assertEqual(skill["name"], mapping["skillName"])
            self.assertEqual(skill["ownedAtomicCapabilityIds"], [mapping["atomicCapabilityId"]])
            self.assertEqual(capability["ownerSkillId"], mapping["skillId"])
            self.assertEqual(capability["domainId"], mapping["capabilityDomainId"])
            self.assertEqual(capability["name"], mapping["atomicName"])
            self.assertEqual(domain["atomicCapabilityIds"], [mapping["atomicCapabilityId"]])

    def test_selective_retrieval_and_missing_knowledge(self):
        script = str(ROOT / "tools/retrieval/retrieve_knowledge.py")
        swiss = run_json([sys.executable, script, "--query", "Swiss grid typography hierarchy", "--kind", "design-pack", "--max-results", "1", "--load-content"])
        self.assertEqual([item["id"] for item in swiss["selected"]], ["DP-SWISS-01"])
        self.assertEqual(swiss["contentFilesAccessed"], 1)
        self.assertEqual(swiss["status"], "passed")

        missing = run_json([sys.executable, script, "--query", "Bauhaus-only architectural reference", "--kind", "design-pack", "--max-results", "1"])
        self.assertEqual(missing["status"], "no-match")
        self.assertEqual(missing["selected"], [])

    def test_dashboard_composition_uses_three_dimensions(self):
        script = str(ROOT / "tools/retrieval/retrieve_knowledge.py")
        queries = [
            (["--kind", "design-pack"], "Swiss grid dashboard hierarchy", "DP-SWISS-01"),
            (["--kind", "product-archetype"], "dashboard status filters recovery", "PA-DASH-01"),
            (["--kind", "technology-pack"], "web platform semantic responsive controls", "TP-WEB-01"),
        ]
        for filters, query, expected_id in queries:
            result = run_json([sys.executable, script, "--query", query, *filters, "--max-results", "1", "--load-content"])
            self.assertEqual([item["id"] for item in result["selected"]], [expected_id])

    def test_generated_skill_reference_records_source(self):
        script = str(ROOT / "tools/packaging/generate_skill_refs.py")
        with tempfile.TemporaryDirectory(prefix="madurolabs-p0.2-test-") as output_dir:
            result = run_json([sys.executable, script, "--output-root", output_dir, "--binding", "anti-slop=AP-TYPE-01"])
            self.assertEqual(result["status"], "passed")
            generated = Path(output_dir) / ".agents/skills/anti-slop/references/generated/AP-TYPE-01.md"
            manifest = Path(output_dir) / ".agents/skills/anti-slop/references/generated/MANIFEST.json"
            self.assertTrue(generated.is_file())
            self.assertTrue(manifest.is_file())
            self.assertIn("GENERATED FROM CANONICAL RESOURCE: AP-TYPE-01", generated.read_text())
            self.assertEqual(json.loads(manifest.read_text())["entries"][0]["resourceId"], "AP-TYPE-01")


if __name__ == "__main__":
    unittest.main()
