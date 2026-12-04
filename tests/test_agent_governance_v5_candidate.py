"""Deterministic candidate governance contract checks."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "config" / "next"


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


class CandidateGovernanceTests(unittest.TestCase):
    def test_roles(self):
        roles = load("agent-roles.json")["roles"]
        self.assertFalse(roles["coordinator"]["implementation_agent"])
        self.assertEqual(roles["implementation"]["default_provider"], "grok_build")
        self.assertEqual(roles["implementation"]["max_active_owners"], 1)
        self.assertTrue(roles["independent_review"]["exclude_implementer"])
        self.assertFalse(roles["merge_authority"]["ai_allowed"])

    def test_allocation_excludes_each_owner_from_review(self):
        schema = load("agent-work-allocation.schema.json")
        owners = schema["properties"]["implementation_owner"]["enum"]
        for owner in owners:
            with self.subTest(owner=owner):
                self.assertIn(
                    {
                        "if": {"properties": {"implementation_owner": {"const": owner}}},
                        "then": {"properties": {
                            "independent_reviewer": {"not": {"const": owner}}
                        }},
                    },
                    schema["allOf"],
                )

    def test_risk_and_merge(self):
        policy = load("pr-governance.json")
        self.assertEqual(policy["review"]["required_attempt_risk"], ["high", "critical"])
        self.assertTrue(policy["review"]["unavailable_requires_codeowner_disposition"])
        self.assertTrue(policy["validation"]["physical_evidence_when_applicable"])
        self.assertFalse(policy["merge"]["ai_allowed"])

    def test_candidate_versions(self):
        manifest = load("agent-contract-compatibility.json")
        for name, versions in manifest["contracts"].items():
            contract = load(name)
            version = contract.get("schema_version")
            if version is None:
                version = contract["properties"]["schema_version"]["const"]
            self.assertEqual(version, versions["candidate"])
            self.assertGreater(version, versions["active"])
