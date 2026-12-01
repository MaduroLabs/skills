import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.verification.validate_p0_4_evidence import validate_manifest


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "evaluations/fixtures/p0.4-dashboard"
MANIFEST = ROOT / "evaluations/reports/p0.4-remediation-evidence.json"


class P04EvidenceValidationTests(unittest.TestCase):
    def _copy_fixture(self, temporary: Path) -> tuple[Path, dict]:
        fixture = temporary / "evaluations/fixtures/p0.4-dashboard"
        shutil.copytree(
            FIXTURE,
            fixture,
            ignore=shutil.ignore_patterns("node_modules", "test-results", "playwright-results.json"),
        )
        manifest = json.loads(MANIFEST.read_text())
        return temporary, manifest

    def test_current_evidence_validates(self):
        result = validate_manifest(ROOT, json.loads(MANIFEST.read_text()))
        self.assertEqual(result["status"], "passed", result["errors"])

    def test_css_change_invalidates_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root, manifest = self._copy_fixture(Path(directory))
            css = root / "evaluations/fixtures/p0.4-dashboard/styles.css"
            css.write_text(css.read_text() + "\n/* staleness probe */\n")
            result = validate_manifest(root, manifest)
            self.assertEqual(result["status"], "failed")
            self.assertIn("styles.css", " ".join(result["errors"]))

    def test_js_change_invalidates_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root, manifest = self._copy_fixture(Path(directory))
            app = root / "evaluations/fixtures/p0.4-dashboard/app.js"
            app.write_text(app.read_text() + "\n// staleness probe\n")
            result = validate_manifest(root, manifest)
            self.assertEqual(result["status"], "failed")
            self.assertIn("app.js", " ".join(result["errors"]))

    def test_tampered_artifact_fails_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root, manifest = self._copy_fixture(Path(directory))
            artifact = root / "evaluations/fixtures/p0.4-dashboard/artifacts/clean-desktop.png"
            artifact.write_bytes(artifact.read_bytes() + b"tampered")
            result = validate_manifest(root, manifest)
            self.assertEqual(result["status"], "failed")
            self.assertIn("clean-desktop.png", " ".join(result["errors"]))

    def test_reverification_of_unchanged_evidence_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            root, manifest = self._copy_fixture(Path(directory))
            result = validate_manifest(root, manifest)
            self.assertEqual(result["status"], "passed", result["errors"])
