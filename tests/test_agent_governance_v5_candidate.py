"""Deterministic candidate governance validation (Phase 2B)."""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path

_TESTS_DIR = Path(__file__).resolve().parent
_VALIDATE_PATH = _TESTS_DIR / "candidate_governance_validate.py"
_SPEC = importlib.util.spec_from_file_location("candidate_governance_validate", _VALIDATE_PATH)
assert _SPEC and _SPEC.loader
_VALIDATE = importlib.util.module_from_spec(_SPEC)
sys.modules["candidate_governance_validate"] = _VALIDATE
_SPEC.loader.exec_module(_VALIDATE)
CandidateGovernanceContracts = _VALIDATE.CandidateGovernanceContracts
normalize_github_actor = _VALIDATE.normalize_github_actor
same_github_actor = _VALIDATE.same_github_actor

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "next"
FIXTURES = ROOT / "tests" / "fixtures" / "agent-governance-v5"
SUITE = "tests.test_agent_governance_v5_candidate"
WORKFLOW_PATH = ROOT / ".github/workflows/portable-tests.yml"
TESTS_README_PATH = ROOT / "tests/README.md"
AGENTS_PATH = ROOT / "AGENTS.md"


def load(name: str) -> dict:
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def errors_contain(errors: list[str], *fragments: str) -> bool:
    joined = "\n".join(errors)
    return all(fragment in joined for fragment in fragments)


class CandidateGovernanceStructuralTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.contracts = CandidateGovernanceContracts.load()
        cls.allocation_schema = cls.contracts.allocation_schema
        cls.escalation_schema = cls.contracts.escalation_schema

    def test_candidate_schemas_are_valid_json_schema(self) -> None:
        errors = CandidateGovernanceContracts.collect_schema_meta_errors(
            self.allocation_schema,
            self.escalation_schema,
        )
        self.assertEqual(errors, [])

    def test_roles(self) -> None:
        roles = load("agent-roles.json")["roles"]
        self.assertFalse(roles["coordinator"]["implementation_agent"])
        self.assertEqual(roles["implementation"]["default_provider"], "grok_build")
        self.assertEqual(roles["implementation"]["max_active_owners"], 1)
        self.assertTrue(roles["independent_review"]["exclude_implementer"])
        self.assertFalse(roles["merge_authority"]["ai_allowed"])

    def test_allocation_excludes_each_ai_owner_from_review(self) -> None:
        owners = ("grok_build", "codex")
        for owner in owners:
            with self.subTest(owner=owner):
                self.assertIn(
                    {
                        "if": {
                            "properties": {"implementation_owner": {"const": owner}},
                            "required": ["implementation_owner"],
                        },
                        "then": {
                            "properties": {
                                "independent_reviewer": {"not": {"const": owner}}
                            }
                        },
                    },
                    self.allocation_schema["allOf"],
                )

    def test_human_implementer_requires_actor_not_provider_ban(self) -> None:
        human_rules = [
            rule
            for rule in self.allocation_schema["allOf"]
            if rule.get("if", {}).get("properties", {}).get("implementation_owner", {}).get("const")
            == "human"
        ]
        self.assertEqual(len(human_rules), 1)
        self.assertEqual(human_rules[0]["then"]["required"], ["implementation_owner_actor"])
        self.assertNotIn(
            "not",
            human_rules[0]["then"].get("properties", {}).get("independent_reviewer", {}),
        )

    def test_risk_and_merge(self) -> None:
        policy = load("pr-governance.json")
        self.assertEqual(policy["review"]["required_attempt_risk"], ["high", "critical"])
        self.assertTrue(policy["review"]["unavailable_requires_codeowner_disposition"])
        self.assertTrue(policy["validation"]["physical_evidence_when_applicable"])
        self.assertFalse(policy["merge"]["ai_allowed"])

    def test_candidate_versions(self) -> None:
        manifest = load("agent-contract-compatibility.json")
        for name, versions in manifest["contracts"].items():
            contract = load(name)
            version = contract.get("schema_version")
            if version is None:
                version = contract["properties"]["schema_version"]["const"]
            self.assertEqual(version, versions["candidate"])
            self.assertGreater(version, versions["active"])

    def test_candidate_suite_registered_in_portable_ci_and_docs(self) -> None:
        workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
        readme = TESTS_README_PATH.read_text(encoding="utf-8")
        agents = AGENTS_PATH.read_text(encoding="utf-8")
        self.assertIn(SUITE, workflow)
        self.assertIn(SUITE, readme)
        self.assertIn(SUITE, agents)
        self.assertIn("tests/requirements-portable.txt", workflow)
        self.assertIn("python3 -m venv .venv", workflow)
        self.assertNotIn("pip install --user", workflow)


class CandidateGovernanceInstanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.contracts = CandidateGovernanceContracts.load()

    def test_positive_fixtures_validate(self) -> None:
        allocation_names = (
            "allocation-high-review-completed.json",
            "allocation-human-review-requested.json",
            "allocation-review-unavailable.json",
        )
        for name in allocation_names:
            with self.subTest(fixture=name):
                self.assertEqual(self.contracts.allocation_errors(load_fixture(name)), [])
        for name in ("escalation-human-to-human.json", "escalation-grok-to-codex.json"):
            with self.subTest(fixture=name):
                self.assertEqual(self.contracts.escalation_errors(load_fixture(name)), [])

    def test_high_risk_requested_without_reviewer_rejected(self) -> None:
        record = load_fixture("allocation-high-review-completed.json")
        record["review_status"] = "requested"
        record.pop("independent_reviewer", None)
        record.pop("review_commit", None)
        errors = self.contracts.allocation_errors(record)
        self.assertTrue(errors_contain(errors, "independent_reviewer"))

    def test_high_risk_unavailable_without_disposition_rejected(self) -> None:
        record = load_fixture("allocation-review-unavailable.json")
        record.pop("codeowner_disposition", None)
        errors = self.contracts.allocation_errors(record)
        self.assertTrue(errors_contain(errors, "codeowner_disposition"))

    def test_implementer_cannot_review_same_ai_provider(self) -> None:
        for owner in ("grok_build", "codex"):
            with self.subTest(owner=owner):
                record = load_fixture("allocation-high-review-completed.json")
                record["implementation_owner"] = owner
                record["independent_reviewer"] = owner
                errors = self.contracts.allocation_errors(record)
                self.assertTrue(errors)

    def test_human_self_review_rejected_by_actor_identity(self) -> None:
        record = load_fixture("allocation-human-review-requested.json")
        record["independent_reviewer_actor"] = record["implementation_owner_actor"]
        errors = self.contracts.allocation_errors(record)
        self.assertIn(
            "human implementer and human reviewer must use distinct actor identities",
            errors,
        )

    def test_human_self_review_rejected_for_case_and_whitespace_actor_variants(self) -> None:
        record = load_fixture("allocation-human-review-requested.json")
        record["implementation_owner_actor"] = " Contributor-A "
        record["independent_reviewer_actor"] = "contributor-a"
        errors = self.contracts.allocation_errors(record)
        self.assertTrue(
            errors_contain(errors, "implementation_owner_actor", "whitespace")
            or "distinct actor identities" in "\n".join(errors)
        )

    def test_null_and_invalid_enum_values_rejected(self) -> None:
        record = load_fixture("allocation-high-review-completed.json")
        record["review_status"] = None
        self.assertTrue(self.contracts.allocation_errors(record))
        record = load_fixture("allocation-high-review-completed.json")
        record["review_commit"] = None
        self.assertTrue(self.contracts.allocation_errors(record))
        record = load_fixture("allocation-high-review-completed.json")
        record["risk"] = "severe"
        self.assertTrue(self.contracts.allocation_errors(record))

    def test_completed_review_requires_commit(self) -> None:
        record = load_fixture("allocation-high-review-completed.json")
        record.pop("review_commit", None)
        errors = self.contracts.allocation_errors(record)
        self.assertTrue(errors_contain(errors, "review_commit"))

    def test_whitespace_only_text_fields_rejected(self) -> None:
        record = load_fixture("allocation-review-unavailable.json")
        record["codeowner_disposition"] = "                         "
        errors = self.contracts.allocation_errors(record)
        self.assertTrue(errors)

    def test_short_or_meaningless_disposition_rejected(self) -> None:
        record = load_fixture("allocation-review-unavailable.json")
        record["codeowner_disposition"] = "123456789012345678901234"
        errors = self.contracts.allocation_errors(record)
        self.assertTrue(errors_contain(errors, "alphabetic"))

    def test_escalation_rejects_same_ai_resource(self) -> None:
        record = load_fixture("escalation-grok-to-codex.json")
        record["selected_resource"] = "grok_build"
        self.assertTrue(self.contracts.escalation_errors(record))

    def test_escalation_human_self_target_rejected_by_actor_identity(self) -> None:
        record = load_fixture("escalation-human-to-human.json")
        record["selected_resource_actor"] = record["current_owner_actor"]
        errors = self.contracts.escalation_errors(record)
        self.assertIn(
            "human current_owner and human selected_resource must use distinct actor identities",
            errors,
        )

    def test_escalation_human_self_target_rejected_for_case_variant_actors(self) -> None:
        record = load_fixture("escalation-human-to-human.json")
        record["current_owner_actor"] = "GIBBODA"
        record["selected_resource_actor"] = "gibboda"
        errors = self.contracts.escalation_errors(record)
        self.assertIn(
            "human current_owner and human selected_resource must use distinct actor identities",
            errors,
        )

    def test_actor_normalization_helpers(self) -> None:
        self.assertEqual(normalize_github_actor(" GiBbOdA "), "gibboda")
        self.assertIsNone(normalize_github_actor("   "))
        self.assertTrue(same_github_actor("contributor-a", "Contributor-A"))

    def test_blank_whitespace_human_actors_reject_self_review(self) -> None:
        record = load_fixture("allocation-human-review-requested.json")
        record["implementation_owner_actor"] = "   "
        record["independent_reviewer_actor"] = "\t"
        errors = self.contracts.allocation_errors(record)
        self.assertIn("distinct actor identities", "\n".join(errors))

    def test_multiline_escalation_scope_accepted(self) -> None:
        record = load_fixture("escalation-human-to-human.json")
        record["scope"] = "Line one\nLine two"
        self.assertEqual(self.contracts.escalation_errors(record), [])

    def test_invalid_escalation_reason_rejected(self) -> None:
        record = load_fixture("escalation-grok-to-codex.json")
        record["reason"] = "not_a_reason"
        self.assertTrue(self.contracts.escalation_errors(record))

    def test_issue_with_trailing_newline_rejected(self) -> None:
        record = load_fixture("allocation-high-review-completed.json")
        record["issue"] = "42\n"
        self.assertTrue(self.contracts.allocation_errors(record))


class CandidateGovernanceMutationTests(unittest.TestCase):
    """Mutation cases derived from historical Bugbot and Copilot review findings."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.contracts = CandidateGovernanceContracts.load()

    def _mutate_allocation(self, base: str, mutator) -> list[str]:
        record = copy.deepcopy(load_fixture(base))
        mutator(record)
        return self.contracts.allocation_errors(record)

    def test_mutations_fail_closed(self) -> None:
        cases = [
            (
                "allocation-high-review-completed.json",
                lambda r: r.update({"review_status": "requested", "independent_reviewer": None}),
                ("not one of",),
            ),
            (
                "allocation-review-unavailable.json",
                lambda r: r.pop("codeowner_disposition", None),
                ("codeowner_disposition",),
            ),
            (
                "allocation-high-review-completed.json",
                lambda r: r.update({"implementation_owner": "grok_build", "independent_reviewer": "grok_build"}),
                (),
            ),
            (
                "allocation-human-review-requested.json",
                lambda r: r.update({"independent_reviewer_actor": r["implementation_owner_actor"]}),
                ("distinct actor identities",),
            ),
            (
                "allocation-high-review-completed.json",
                lambda r: r.update({"implementation_owner": "human"}),
                ("implementation_owner_actor",),
            ),
            (
                "allocation-high-review-completed.json",
                lambda r: r.update({"review_status": None}),
                (),
            ),
        ]
        for base, mutator, fragments in cases:
            with self.subTest(base=base):
                errors = self._mutate_allocation(base, mutator)
                self.assertTrue(errors, msg=f"expected errors for mutation of {base}")
                if fragments:
                    self.assertTrue(errors_contain(errors, *fragments), msg="\n".join(errors))

    def test_corrupted_allocation_schema_fails_meta_validation(self) -> None:
        corrupted = copy.deepcopy(self.contracts.allocation_schema)
        corrupted["properties"]["issue"] = {
            "type": "string",
            "exclusiveMaximum": "not-a-number",
        }
        errors = CandidateGovernanceContracts.collect_schema_meta_errors(
            corrupted,
            self.contracts.escalation_schema,
        )
        self.assertTrue(errors)

    def test_boundary_low_risk_skips_review_fields(self) -> None:
        record = {
            "schema_version": 3,
            "issue": "1",
            "implementation_owner": "grok_build",
            "risk": "low",
            "acceptance_criteria": ["documented"],
        }
        self.assertEqual(self.contracts.allocation_errors(record), [])


if __name__ == "__main__":
    unittest.main()