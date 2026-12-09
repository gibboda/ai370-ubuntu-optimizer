"""Offline evidence adapter fixtures; no credentials or network."""
import json
import unittest
from unittest.mock import Mock

from tests.candidate_github_evidence import (
    EvidenceError, GitHubEvidence, REPOSITORY, assignment_snapshot,
    receipt_marker_prefix,
)

HEAD = "a" * 40


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.adapter = GitHubEvidence("fixture")
        self.pr = {"number": 7, "base": {"repo": {"full_name": REPOSITORY},
                                        "ref": "main"},
                   "head": {"sha": HEAD}, "merged": True,
                   "merged_by": {"login": "gibboda", "id": 50058390, "type": "User"}}

    def test_merge(self):
        self.adapter._get = Mock(return_value=self.pr)
        self.assertTrue(self.adapter.merge(7, HEAD)["merged"])
        for change in ({"merged_by": {"login": "other"}},
                       {"merged_by": {"login": "gibboda", "id": 1, "type": "User"}},
                       {"head": {"sha": "b" * 40}}, {"merged": False}):
            self.adapter._get.return_value = dict(self.pr, **change)
            with self.assertRaises(EvidenceError):
                self.adapter.merge(7, HEAD)

    def test_assignment(self):
        before = {"owner": "codex", "risk": "high"}
        after = {"owner": "grok_build", "risk": "high", "hardware_required": True}
        payload = {"repository": REPOSITORY, "issue": 42,
                   "previous_comment_id": 9,
                   "before": assignment_snapshot(before),
                   "after": assignment_snapshot(after)}
        comment = {"id": 10, "user": {"login": "gibboda", "id": 50058390, "type": "User"},
                   "created_at": "2026-12-06T00:00:00Z", "updated_at": "2026-12-06T00:00:00Z",
                   "body": "agent-assignment-v1\n" + json.dumps(payload)}
        self.adapter._get = Mock(return_value={"number": 42})
        self.adapter._pages = Mock(return_value=[comment])
        self.assertEqual(self.adapter.assignment(42, before, after, 9), 10)
        with self.assertRaises(EvidenceError):
            self.adapter.assignment(42, before, after, 10)
        with self.assertRaises(EvidenceError):
            self.adapter.assignment(42, before, dict(after, risk="low"), 9)
        for change in ({"user": {"login": "other"}},
                       {"user": {"login": "gibboda", "id": 1, "type": "User"}},
                       {"updated_at": "2026-12-07T00:00:00Z"}):
            self.adapter._pages.return_value = [dict(comment, **change)]
            with self.assertRaises(EvidenceError):
                self.adapter.assignment(42, before, after, 9)

    def test_assignment_crlf_marker(self):
        before = {"owner": "codex", "risk": "high"}
        after = {"owner": "grok_build", "risk": "high", "hardware_required": False}
        payload = {"repository": REPOSITORY, "issue": 42,
                   "previous_comment_id": 9,
                   "before": assignment_snapshot(before),
                   "after": assignment_snapshot(after)}
        comment = {"id": 10, "user": {"login": "gibboda", "id": 50058390, "type": "User"},
                   "created_at": "2026-12-06T00:00:00Z", "updated_at": "2026-12-06T00:00:00Z",
                   "body": "agent-assignment-v1\r\n" + json.dumps(payload)}
        self.assertTrue(receipt_marker_prefix(comment["body"]))
        self.adapter._get = Mock(return_value={"number": 42})
        self.adapter._pages = Mock(return_value=[comment])
        self.assertEqual(self.adapter.assignment(42, before, after, 9), 10)

    def test_assignment_rejects_bool_number_type_drift(self):
        before = {"owner": "codex", "risk": "high"}
        after = {"owner": "grok_build", "risk": "high", "hardware_required": False}
        payload = {"repository": REPOSITORY, "issue": 42,
                   "previous_comment_id": 9,
                   "before": assignment_snapshot(before),
                   "after": dict(assignment_snapshot(after), hardware_required=0)}
        comment = {"id": 10, "user": {"login": "gibboda", "id": 50058390, "type": "User"},
                   "created_at": "2026-12-06T00:00:00Z", "updated_at": "2026-12-06T00:00:00Z",
                   "body": "agent-assignment-v1\n" + json.dumps(payload)}
        self.adapter._get = Mock(return_value={"number": 42})
        self.adapter._pages = Mock(return_value=[comment])
        with self.assertRaises(EvidenceError):
            self.adapter.assignment(42, before, after, 9)

    def test_strict_receipts(self):
        from tests.candidate_github_evidence import unedited_receipt, unique_object

        self.assertFalse(unedited_receipt({}))
        self.assertFalse(unedited_receipt({"created_at": "bad", "updated_at": "bad"}))
        with self.assertRaises(EvidenceError):
            json.loads('{"risk":"high","risk":"low"}', object_pairs_hook=unique_object)

    def test_check_head(self):
        self.adapter._get = Mock(return_value=self.pr)
        self.adapter._pages = Mock(return_value=[{"head_sha": "b" * 40}])
        with self.assertRaises(EvidenceError):
            self.adapter.check_runs(7, HEAD)
