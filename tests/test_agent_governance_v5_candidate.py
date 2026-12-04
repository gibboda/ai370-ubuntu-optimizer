"""Deterministic candidate governance contract checks."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "next"
FIXTURES = ROOT / "tests" / "fixtures" / "agent-governance-v5"
COMMIT_SHA = re.compile(r"^[a-f0-9]{40}$")


def _normalize_github_actor(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    if not normalized:
        return None
    return normalized.casefold()


def _same_github_actor(left: object, right: object) -> bool:
    left_norm = _normalize_github_actor(left)
    right_norm = _normalize_github_actor(right)
    return left_norm is not None and left_norm == right_norm


def load(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


def load_fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _matches_if(record: dict, condition: dict) -> bool:
    props = condition.get("properties", {})
    required = condition.get("required", [])
    for key in required:
        if key not in record:
            return False
    for key, rule in props.items():
        if key not in record:
            continue
        value = record[key]
        if "const" in rule and value != rule["const"]:
            return False
        if "enum" in rule and value not in rule["enum"]:
            return False
    return True


def _enum_ok(value, prop_schema) -> bool:
    if value is None:
        return False
    allowed = prop_schema.get("enum")
    if allowed is not None:
        return value in allowed
    const = prop_schema.get("const")
    if const is not None:
        return value == const
    not_rule = prop_schema.get("not", {})
    if "const" in not_rule:
        return value != not_rule["const"]
    return True


class CandidateSchemaValidator:
    """Apply candidate allocation and escalation contracts without a JSON Schema engine."""

    def __init__(self, allocation_schema: dict, escalation_schema: dict) -> None:
        self.allocation_schema = allocation_schema
        self.escalation_schema = escalation_schema

    def allocation_errors(self, record: object) -> list[str]:
        if not isinstance(record, dict):
            return ["allocation record must be an object"]
        schema = self.allocation_schema
        errors: list[str] = []
        allowed = set(schema["properties"])
        extra = set(record) - allowed
        if extra:
            errors.append(f"unexpected properties: {sorted(extra)}")
        for name in schema["required"]:
            if name not in record:
                errors.append(f"missing required property {name!r}")
        props = schema["properties"]
        if record.get("schema_version") != props["schema_version"]["const"]:
            errors.append(f"schema_version must be {props['schema_version']['const']}")
        for field in ("implementation_owner", "independent_reviewer", "review_status", "risk"):
            if field not in record:
                continue
            if record[field] is None:
                errors.append(f"{field} must not be null")
            elif not _enum_ok(record[field], props[field]):
                errors.append(f"{field} {record[field]!r} is not allowed")
        criteria = record.get("acceptance_criteria")
        if criteria is not None:
            if not isinstance(criteria, list) or len(criteria) < 1:
                errors.append("acceptance_criteria must be a non-empty array")
        if "review_commit" in record:
            review_commit = record["review_commit"]
            if review_commit is None:
                errors.append("review_commit must not be null")
            elif not COMMIT_SHA.match(review_commit):
                errors.append("review_commit must be a 40-character lowercase hex SHA")
        for rule in schema["allOf"]:
            if not _matches_if(record, rule.get("if", {})):
                continue
            then = rule["then"]
            for name in then.get("required", []):
                if name not in record:
                    errors.append(f"missing required property {name!r}")
                elif record[name] is None:
                    errors.append(f"{name} must not be null")
            then_props = then.get("properties", {})
            for field, field_schema in then_props.items():
                if field not in record:
                    continue
                if record[field] is None:
                    errors.append(f"{field} must not be null")
                elif not _enum_ok(record[field], field_schema):
                    errors.append(f"{field} {record[field]!r} is not allowed for this record")
        owner = record.get("implementation_owner")
        reviewer = record.get("independent_reviewer")
        if owner == "human" and reviewer == "human":
            if _same_github_actor(
                record.get("implementation_owner_actor"),
                record.get("independent_reviewer_actor"),
            ):
                errors.append("human implementer and human reviewer must use distinct actor identities")
        return errors

    def escalation_errors(self, record: object) -> list[str]:
        if not isinstance(record, dict):
            return ["escalation record must be an object"]
        schema = self.escalation_schema
        errors: list[str] = []
        allowed = set(schema["properties"])
        extra = set(record) - allowed
        if extra:
            errors.append(f"unexpected properties: {sorted(extra)}")
        for name in schema["required"]:
            if name not in record:
                errors.append(f"missing required property {name!r}")
        props = schema["properties"]
        if record.get("schema_version") != props["schema_version"]["const"]:
            errors.append(f"schema_version must be {props['schema_version']['const']}")
        for field in ("current_owner", "selected_resource"):
            if field not in record:
                continue
            if record[field] is None:
                errors.append(f"{field} must not be null")
            elif not _enum_ok(record[field], props[field]):
                errors.append(f"{field} {record[field]!r} is not allowed")
        for rule in schema["allOf"]:
            if not _matches_if(record, rule.get("if", {})):
                continue
            then = rule["then"]
            for name in then.get("required", []):
                if name not in record:
                    errors.append(f"missing required property {name!r}")
                elif record[name] is None:
                    errors.append(f"{name} must not be null")
            then_props = then.get("properties", {})
            for field, field_schema in then_props.items():
                if field not in record:
                    continue
                if record[field] is None:
                    errors.append(f"{field} must not be null")
                elif not _enum_ok(record[field], field_schema):
                    errors.append(f"{field} {record[field]!r} is not allowed for this record")
        current = record.get("current_owner")
        selected = record.get("selected_resource")
        if current == "human" and selected == "human":
            if _same_github_actor(
                record.get("current_owner_actor"),
                record.get("selected_resource_actor"),
            ):
                errors.append("human current_owner and human selected_resource must use distinct actor identities")
        return errors


class CandidateGovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.allocation_schema = load("agent-work-allocation.schema.json")
        cls.escalation_schema = load("agent-escalation-record.schema.json")
        cls.validator = CandidateSchemaValidator(cls.allocation_schema, cls.escalation_schema)

    def test_roles(self):
        roles = load("agent-roles.json")["roles"]
        self.assertFalse(roles["coordinator"]["implementation_agent"])
        self.assertEqual(roles["implementation"]["default_provider"], "grok_build")
        self.assertEqual(roles["implementation"]["max_active_owners"], 1)
        self.assertTrue(roles["independent_review"]["exclude_implementer"])
        self.assertFalse(roles["merge_authority"]["ai_allowed"])

    def test_allocation_excludes_each_ai_owner_from_review(self):
        schema = self.allocation_schema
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
                    schema["allOf"],
                )

    def test_human_implementer_requires_actor_not_provider_ban(self):
        schema = self.allocation_schema
        human_rules = [
            rule
            for rule in schema["allOf"]
            if rule.get("if", {}).get("properties", {}).get("implementation_owner", {}).get("const")
            == "human"
        ]
        self.assertEqual(len(human_rules), 1)
        self.assertEqual(human_rules[0]["then"]["required"], ["implementation_owner_actor"])
        self.assertNotIn(
            "not",
            human_rules[0]["then"].get("properties", {}).get("independent_reviewer", {}),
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

    def test_valid_high_risk_completed_review_fixture(self):
        record = load_fixture("allocation-high-review-completed.json")
        self.assertEqual(self.validator.allocation_errors(record), [])

    def test_valid_human_to_human_review_request_fixture(self):
        record = load_fixture("allocation-human-review-requested.json")
        self.assertEqual(self.validator.allocation_errors(record), [])

    def test_valid_unavailable_review_requires_disposition_fixture(self):
        record = load_fixture("allocation-review-unavailable.json")
        self.assertEqual(self.validator.allocation_errors(record), [])

    def test_high_risk_requested_without_reviewer_rejected(self):
        record = load_fixture("allocation-high-review-completed.json")
        record["review_status"] = "requested"
        del record["independent_reviewer"]
        del record["review_commit"]
        errors = self.validator.allocation_errors(record)
        self.assertIn("missing required property 'independent_reviewer'", errors)

    def test_high_risk_unavailable_without_disposition_rejected(self):
        record = load_fixture("allocation-review-unavailable.json")
        del record["codeowner_disposition"]
        errors = self.validator.allocation_errors(record)
        self.assertIn("missing required property 'codeowner_disposition'", errors)

    def test_implementer_cannot_review_same_ai_provider(self):
        for owner in ("grok_build", "codex"):
            with self.subTest(owner=owner):
                record = load_fixture("allocation-high-review-completed.json")
                record["implementation_owner"] = owner
                record["independent_reviewer"] = owner
                errors = self.validator.allocation_errors(record)
                self.assertTrue(
                    any("independent_reviewer" in err and "not allowed" in err for err in errors)
                )

    def test_human_self_review_rejected_by_actor_identity(self):
        record = load_fixture("allocation-human-review-requested.json")
        record["independent_reviewer_actor"] = record["implementation_owner_actor"]
        errors = self.validator.allocation_errors(record)
        self.assertIn(
            "human implementer and human reviewer must use distinct actor identities",
            errors,
        )

    def test_human_self_review_rejected_for_case_and_whitespace_actor_variants(self):
        record = load_fixture("allocation-human-review-requested.json")
        record["implementation_owner_actor"] = " Contributor-A "
        record["independent_reviewer_actor"] = "contributor-a"
        errors = self.validator.allocation_errors(record)
        self.assertIn(
            "human implementer and human reviewer must use distinct actor identities",
            errors,
        )

    def test_null_review_fields_rejected(self):
        record = load_fixture("allocation-high-review-completed.json")
        record["review_status"] = None
        self.assertIn("review_status must not be null", self.validator.allocation_errors(record))
        record = load_fixture("allocation-high-review-completed.json")
        record["review_commit"] = None
        self.assertIn("review_commit must not be null", self.validator.allocation_errors(record))

    def test_completed_review_requires_commit_and_reviewer(self):
        record = load_fixture("allocation-high-review-completed.json")
        del record["review_commit"]
        self.assertIn(
            "missing required property 'review_commit'",
            self.validator.allocation_errors(record),
        )

    def test_valid_escalation_fixtures(self):
        for name in ("escalation-human-to-human.json", "escalation-grok-to-codex.json"):
            with self.subTest(fixture=name):
                record = load_fixture(name)
                self.assertEqual(self.validator.escalation_errors(record), [])

    def test_escalation_rejects_same_ai_resource(self):
        record = load_fixture("escalation-grok-to-codex.json")
        record["selected_resource"] = "grok_build"
        errors = self.validator.escalation_errors(record)
        self.assertTrue(
            any("selected_resource" in err and "not allowed" in err for err in errors)
        )

    def test_escalation_human_self_target_rejected_by_actor_identity(self):
        record = load_fixture("escalation-human-to-human.json")
        record["selected_resource_actor"] = record["current_owner_actor"]
        errors = self.validator.escalation_errors(record)
        self.assertIn(
            "human current_owner and human selected_resource must use distinct actor identities",
            errors,
        )

    def test_escalation_human_self_target_rejected_for_case_variant_actors(self):
        record = load_fixture("escalation-human-to-human.json")
        record["current_owner_actor"] = "GIBBODA"
        record["selected_resource_actor"] = "gibboda"
        errors = self.validator.escalation_errors(record)
        self.assertIn(
            "human current_owner and human selected_resource must use distinct actor identities",
            errors,
        )


if __name__ == "__main__":
    unittest.main()