"""Offline integration tests; no provider credentials."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from tests.candidate_github_evidence import EvidenceError
from tests.candidate_provider_integration import (
    AssignmentLedger, independent_review, required_checks_pass,
)

HEAD = "a" * 40


class IntegrationTests(unittest.TestCase):
    def test_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.sqlite"
            adapter = Mock()
            adapter.assignment.return_value = 10
            after = {"owner": "codex", "risk": "high"}
            self.assertEqual(AssignmentLedger(path).authorize(adapter, 42, {}, after), 10)
            with self.assertRaises(EvidenceError):
                AssignmentLedger(path).authorize(adapter, 42, {}, after)
            with self.assertRaises(EvidenceError):
                AssignmentLedger(path).authorize(adapter, 42, after, after)

    def test_checks(self):
        run = {"name": "Portable tests", "app": {"id": 15368}, "id": 10,
               "head_sha": HEAD, "status": "completed", "conclusion": "success"}
        required = [("Portable tests", 15368)]
        failed = dict(run, id=9, conclusion="failure")
        cancelled = dict(run, id=8, conclusion="cancelled")
        other_sha = dict(run, id=11, head_sha="b" * 40, conclusion="failure")
        newer_failure = dict(run, id=12, conclusion="failure")
        self.assertTrue(required_checks_pass([run], required, HEAD))
        self.assertTrue(required_checks_pass([failed, cancelled, run], required, HEAD))
        self.assertTrue(required_checks_pass([other_sha, run], required, HEAD))
        self.assertFalse(required_checks_pass([dict(run, app={"id": 1})], required, HEAD))
        self.assertFalse(required_checks_pass([dict(run, conclusion="failure")], required, HEAD))
        self.assertFalse(required_checks_pass([run, newer_failure], required, HEAD))
        with self.assertRaises(EvidenceError):
            required_checks_pass([run], [], HEAD)

    def test_review(self):
        review = {"user": {"id": 2}, "commit_id": HEAD, "state": "COMMENTED"}
        self.assertTrue(independent_review([review], HEAD, 2, 1))
        self.assertFalse(independent_review([review], HEAD, 3, 1))
        with self.assertRaises(EvidenceError):
            independent_review([review], HEAD, 2, 2)
