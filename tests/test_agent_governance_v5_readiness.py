"""Candidate readiness and assignment integration regression tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from tests.candidate_activation_readiness import CAPABILITIES, evaluate
from tests.candidate_authorized_transition import unchanged_assignment
from tests.candidate_provider_integration import AssignmentLedger

ROOT = Path(__file__).resolve().parents[1]


class ReadinessTests(unittest.TestCase):
    def test_baseline(self):
        report = json.loads(
            (ROOT / "config/next/agent-capability-verification.json").read_text()
        )
        result = evaluate(report)
        self.assertFalse(result["activation_ready"])
        self.assertFalse(result["activation_authorized"])
        self.assertEqual(result["capabilities"], {"required": 12, "verified": 0})

    def test_forged_status(self):
        report = {"activation": "pending_coordinated_migration",
                  "activation_ready": True,
                  "capabilities": {name: {"status": "verified", "evidence": []}
                                   for name in CAPABILITIES}}
        result = evaluate(report)
        self.assertFalse(result["activation_ready"])
        self.assertIn("unsupported_capability_receipt:dot_read", result["blockers"])

    def test_mutable_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = AssignmentLedger(Path(directory) / "ledger.sqlite")
            after = {"owner": "codex", "acceptance_criteria": ["original"]}

            def assignment(issue, before, proposed, previous):
                proposed["acceptance_criteria"].append("injected")
                after["acceptance_criteria"].append("external")
                return 10

            ledger.authorize(Mock(assignment=assignment), 42, {}, after)
            import sqlite3
            with sqlite3.connect(ledger.path) as db:
                _, snapshot = ledger._read_assignment(db, 42)
            self.assertEqual(snapshot["acceptance_criteria"], ["original"])

    def test_type_sensitive_assignment(self):
        self.assertFalse(unchanged_assignment(
            {"hardware_required": False}, {"hardware_required": 0}
        ))
