"""Fail-closed candidate capability inventory."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class VerificationTests(unittest.TestCase):
    def test_activation_blocked(self):
        report = json.loads(
            (ROOT / "config/next/agent-capability-verification.json").read_text()
        )
        self.assertIs(report["activation_ready"], False)
        self.assertEqual(report["activation"], "pending_coordinated_migration")
        self.assertEqual(set(report["capabilities"]), {
            "dot_read", "dot_issue_write", "dot_project_write", "dot_codex_delegate",
            "grok_build_implementation", "grok_build_review", "codex_implementation",
            "codex_review", "github_project_discovery", "github_evidence_authentication",
            "human_merge_authority", "assignment_authorization_authentication",
        })
        for entry in report["capabilities"].values():
            self.assertEqual(entry, {"status": "unverified", "evidence": []})
