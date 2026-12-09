"""Candidate readiness and assignment integration regression tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from tests.candidate_activation_readiness import (
    CAPABILITIES, UNVERIFIED_RECEIPT, evaluate, load_capability_report,
)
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
        self.assertEqual(result["phase_status"], "incomplete")
        self.assertEqual(result["capabilities"], {"required": 12, "verified": 0})

    def test_closure_inventory(self):
        closure = json.loads(
            (ROOT / "config/next/agent-hardening-closure.json").read_text()
        )
        self.assertEqual(closure["status"], "incomplete")
        self.assertFalse(closure["activation_ready"])
        self.assertEqual(set(closure["workstreams"]), {f"5E.{i}" for i in range(1, 8)})
        for item in closure["workstreams"].values():
            self.assertEqual(item["status"], "incomplete")
            self.assertTrue(item["remaining"])

    def test_forged_status(self):
        report = {"activation": "pending_coordinated_migration",
                  "activation_ready": True,
                  "capabilities": {name: {"status": "verified", "evidence": []}
                                   for name in CAPABILITIES}}
        result = evaluate(report)
        self.assertFalse(result["activation_ready"])
        self.assertIn("unsupported_capability_receipt:dot_read", result["blockers"])
        self.assertIn("unexpected_activation_ready_claim", result["blockers"])

    def test_inventory_mismatch_does_not_mislabel_valid_receipts(self):
        capabilities = {
            name: {"status": "unverified", "evidence": []} for name in CAPABILITIES
        }
        capabilities["unexpected_capability"] = dict(UNVERIFIED_RECEIPT)
        report = {
            "activation": "pending_coordinated_migration",
            "capabilities": capabilities,
        }
        result = evaluate(report)
        self.assertIn("invalid_capability_inventory", result["blockers"])
        self.assertNotIn("unsupported_capability_receipt:dot_read", result["blockers"])

    def test_capability_input_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text("{", encoding="utf-8")
            report, errors = load_capability_report(path)
            self.assertIsNone(report)
            self.assertEqual(errors, ["capability_input_invalid_json"])

            path.write_text("[]", encoding="utf-8")
            report, errors = load_capability_report(path)
            self.assertIsNone(report)
            self.assertEqual(errors, ["capability_input_invalid_root"])

            path.write_bytes(b"\xff")
            report, errors = load_capability_report(path)
            self.assertIsNone(report)
            self.assertEqual(errors, ["capability_input_invalid_encoding"])

    def test_initial_assignment_allows_prefilled_backlog_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = AssignmentLedger(Path(directory) / "ledger.sqlite")
            before = {
                "status": "backlog",
                "priority": "P1",
                "acceptance_criteria": ["Tests pass"],
            }
            after = {
                "owner": "codex",
                "acceptance_criteria": ["Tests pass"],
                "priority": "P1",
            }

            def assignment(issue, proposed_before, proposed_after, previous):
                self.assertEqual(previous, 0)
                self.assertEqual(
                    proposed_before["acceptance_criteria"], ["Tests pass"]
                )
                return 10

            receipt = ledger.authorize(
                Mock(assignment=assignment), 42, before, after
            )
            self.assertEqual(receipt, 10)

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
                _, snapshot, _has_row = ledger._read_assignment(db, 42)
            self.assertEqual(snapshot["acceptance_criteria"], ["original"])

    def test_type_sensitive_assignment(self):
        self.assertFalse(unchanged_assignment(
            {"hardware_required": False}, {"hardware_required": 0}
        ))
