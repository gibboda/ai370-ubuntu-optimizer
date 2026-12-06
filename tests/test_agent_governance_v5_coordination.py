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
        self.assertTrue(transition_errors(
            POLICY, record,
            dict(record, status="human_approval"), evidence
        ))
        self.assertTrue(transition_errors(
            POLICY, record,
            dict(record, status="human_approval", risk="low"), evidence
        ))
        self.assertTrue(transition_errors(
            POLICY, record,
            dict(record, status="human_approval", risk="severe"), evidence
        ))
        self.assertTrue(transition_errors(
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

    def test_inactive(self):
        self.assertFalse(POLICY["writes_enabled"])
        self.assertTrue(POLICY["project_is_projection"])
        self.assertEqual(POLICY["activation"], "pending_coordinated_migration")
