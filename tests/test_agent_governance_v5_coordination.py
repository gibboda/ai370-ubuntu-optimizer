"""Candidate lifecycle regression tests."""
import json
import unittest
from pathlib import Path

from tests.candidate_coordination_validate import transition_errors

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / "config/next/agent-coordination.json").read_text())
HEAD = "a" * 40


class CoordinationTests(unittest.TestCase):
    def test_lifecycle(self):
        record = {"issue": "42", "owner": "grok_build", "risk": "high",
                  "priority": "P1", "acceptance_criteria": ["Tests pass"],
                  "hardware_required": False, "planned_reviewer": "codex"}
        evidence = {"head": HEAD, "checks": "passed", "checks_head": HEAD,
                    "hardware_required": False, "review_status": "completed",
                    "reviewer": "codex", "review_head": HEAD,
                    "merged": True, "merged_head": HEAD, "merged_by": "gibboda"}
        for source, target in zip(
            ["backlog", "ready", "in_progress", "validation", "review", "human_approval"],
            ["ready", "in_progress", "validation", "review", "human_approval", "done"],
            strict=True,
        ):
            self.assertEqual(transition_errors(
                POLICY, dict(record, status=source), dict(record, status=target), evidence
            ), [])
        for mutation in (
            {"review_head": "b" * 40}, {"reviewer": "grok_build"},
            {"checks_head": "b" * 40}, {"merged_by": "other"},
            {"merged": False},
        ):
            self.assertTrue(transition_errors(
                POLICY, dict(record, status="human_approval"),
                dict(record, status="done"), dict(evidence, **mutation)
            ))
        self.assertTrue(transition_errors(
            POLICY, dict(record, status="backlog"), dict(record, status="done"), evidence
        ))
        self.assertTrue(transition_errors(
            POLICY, dict(record, status="ready"),
            dict(record, status="in_progress", owner=["codex", "grok_build"]), evidence
        ))
        self.assertTrue(transition_errors(
            POLICY, dict(record, status="in_progress"),
            dict(record, status="validation", owner="codex"), evidence
        ))

    def test_review_requirements_and_assignment_integrity(self):
        record = {
            "issue": "42",
            "owner": "grok_build",
            "risk": "high",
            "priority": "P1",
            "acceptance_criteria": ["Tests pass"],
            "hardware_required": False,
            "status": "review",
        }
        evidence = {
            "head": HEAD,
            "checks": "passed",
            "checks_head": HEAD,
            "hardware_required": False,
            "review_status": "completed",
            "reviewer": "human",
            "review_head": HEAD,
        }
        self.assertIn("independent final-head review required", transition_errors(
            POLICY, record,
            dict(record, status="human_approval"), evidence
        ))
        self.assertIn("return to blocked and ready to change assignment", transition_errors(
            POLICY, record,
            dict(record, status="human_approval", risk="low"), evidence
        ))
        self.assertIn("invalid risk assignment", transition_errors(
            POLICY, record,
            dict(record, status="human_approval", risk="severe"), evidence
        ))
        self.assertIn("review attempt required", transition_errors(
            POLICY, record,
            dict(record, status="human_approval"),
            dict(evidence, review_status="unavailable", unavailable_reason="   ",
                 codeowner_disposition="   "),
        ))

    def test_hardware_and_transfer(self):
        record = {"issue": "42", "owner": "grok_build", "risk": "low",
                  "priority": "P1", "acceptance_criteria": ["Tests pass"],
                  "hardware_required": True, "status": "human_approval"}
        evidence = {"head": HEAD, "checks": "passed", "checks_head": HEAD,
                    "hardware_required": False, "merged": True,
                    "merged_head": HEAD, "merged_by": "gibboda"}
        self.assertIn("hardware evidence required", transition_errors(
            POLICY, record, dict(record, status="done"), evidence
        ))
        self.assertIn("recorded assignment authorization required", transition_errors(
            POLICY, dict(record, status="blocked"),
            dict(record, status="ready", owner="codex"), {}
        ))
        # Re-entering ready cannot clear a bound hardware flag without auth.
        cleared = dict(record, status="ready", hardware_required=False)
        self.assertIn("recorded assignment authorization required", transition_errors(
            POLICY, dict(record, status="backlog"), cleared, {}
        ))
        owner_only = {
            "issue": "42", "from_owner": "grok_build", "from_actor": None,
            "to_owner": "codex", "to_actor": None, "actor": "gibboda",
            "comment_id": "99",
        }
        self.assertIn("recorded assignment authorization required", transition_errors(
            POLICY, dict(record, status="blocked"),
            dict(record, status="ready", owner="codex", hardware_required=False),
            {"assignment_authorization": owner_only},
        ))
        authorized = dict(owner_only, hardware_required=False)
        self.assertEqual(transition_errors(
            POLICY, dict(record, status="blocked"),
            dict(record, status="ready", owner="codex", hardware_required=False),
            {"assignment_authorization": authorized},
        ), [])

    def test_inactive(self):
        self.assertFalse(POLICY["writes_enabled"])
        self.assertTrue(POLICY["project_is_projection"])
        self.assertEqual(POLICY["activation"], "pending_coordinated_migration")
