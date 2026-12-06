#!/usr/bin/env python3
"""Validate staged candidate governance contracts with JSON Schema draft 2020-12.

Candidate files under config/next/ are not active policy. Semantic checks that
JSON Schema cannot express (GitHub actor normalization, self-review bans, and
meaningful CODEOWNER disposition) run after schema validation.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

ROOT = Path(__file__).resolve().parents[1]
CONFIG_NEXT = ROOT / "config" / "next"

MEANINGFUL_RECORDED_DECISION_MIN_LEN = 24
GITHUB_LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
HAS_LETTER = re.compile(r"[A-Za-z]")


def normalize_github_actor(value: Any) -> str | None:
    """Return a casefolded GitHub login key, or None when not a usable login."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped or not GITHUB_LOGIN.fullmatch(stripped):
        return None
    return stripped.casefold()


def actor_identity_key(value: Any) -> str | None:
    """Map actor values to a comparable identity key.

    Returns ``""`` for whitespace-only values, a casefolded login for valid
    logins, and ``None`` for invalid non-blank values.
    """
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped:
        return ""
    if GITHUB_LOGIN.fullmatch(stripped):
        return stripped.casefold()
    return None


def actors_represent_same_identity(left: Any, right: Any) -> bool:
    left_key = actor_identity_key(left)
    right_key = actor_identity_key(right)
    if left_key is not None and right_key is not None:
        return left_key == right_key
    if isinstance(left, str) and isinstance(right, str):
        return left.strip().casefold() == right.strip().casefold()
    return False


def same_github_actor(left: Any, right: Any) -> bool:
    left_norm = normalize_github_actor(left)
    right_norm = normalize_github_actor(right)
    return left_norm is not None and left_norm == right_norm


def canonical_github_login(value: Any) -> str | None:
    """Return the canonical login string when value is valid and already trimmed."""
    if not isinstance(value, str):
        return None
    if value != value.strip():
        return None
    if not GITHUB_LOGIN.fullmatch(value):
        return None
    return value


@dataclass(frozen=True)
class CandidateGovernanceContracts:
    allocation_schema: dict[str, Any]
    escalation_schema: dict[str, Any]
    allocation_validator: Draft202012Validator
    escalation_validator: Draft202012Validator

    @classmethod
    def load(cls, config_dir: Path = CONFIG_NEXT) -> CandidateGovernanceContracts:
        allocation_schema = _read_json(config_dir / "agent-work-allocation.schema.json")
        escalation_schema = _read_json(config_dir / "agent-escalation-record.schema.json")
        schema_errors = cls.collect_schema_meta_errors(allocation_schema, escalation_schema)
        if schema_errors:
            joined = "; ".join(schema_errors)
            raise ValueError(f"candidate governance schemas are invalid: {joined}")
        return cls(
            allocation_schema=allocation_schema,
            escalation_schema=escalation_schema,
            allocation_validator=Draft202012Validator(allocation_schema),
            escalation_validator=Draft202012Validator(escalation_schema),
        )

    @staticmethod
    def collect_schema_meta_errors(
        allocation_schema: dict[str, Any],
        escalation_schema: dict[str, Any],
    ) -> list[str]:
        errors: list[str] = []
        for label, schema in (
            ("agent-work-allocation.schema.json", allocation_schema),
            ("agent-escalation-record.schema.json", escalation_schema),
        ):
            try:
                Draft202012Validator.check_schema(schema)
            except SchemaError as exc:
                errors.append(f"{label}: {exc.message}")
        return errors

    def allocation_errors(self, instance: Any) -> list[str]:
        errors = _json_schema_errors(self.allocation_validator, instance)
        if isinstance(instance, dict):
            errors.extend(_allocation_semantic_errors(instance))
        return _dedupe_sorted(errors)

    def escalation_errors(self, instance: Any) -> list[str]:
        errors = _json_schema_errors(self.escalation_validator, instance)
        if isinstance(instance, dict):
            errors.extend(_escalation_semantic_errors(instance))
        return _dedupe_sorted(errors)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _json_schema_errors(validator: Draft202012Validator, instance: Any) -> list[str]:
    return [error.message for error in validator.iter_errors(instance)]


def _dedupe_sorted(messages: Iterable[str]) -> list[str]:
    return sorted(dict.fromkeys(messages))


def _trimmed_text_errors(value: Any, field: str, *, allow_multiline: bool) -> list[str]:
    if not isinstance(value, str):
        return [f"{field} must be a string"]
    if value != value.strip():
        return [f"{field} must not include leading or trailing whitespace"]
    if not value:
        return [f"{field} must not be empty"]
    if not allow_multiline and re.search(r"[\n\r]", value):
        return [f"{field} must be a single line"]
    return []


def _meaningful_recorded_decision_errors(value: Any, field: str) -> list[str]:
    if not isinstance(value, str):
        return [f"{field} must be a string"]
    stripped = value.strip()
    if stripped != value:
        return [f"{field} must not include leading or trailing whitespace"]
    if len(stripped) < MEANINGFUL_RECORDED_DECISION_MIN_LEN:
        return [
            f"{field} must record a meaningful decision (at least "
            f"{MEANINGFUL_RECORDED_DECISION_MIN_LEN} characters)"
        ]
    if not HAS_LETTER.search(stripped):
        return [f"{field} must include alphabetic text"]
    return []


def _actor_field_errors(value: Any, field: str) -> list[str]:
    if not isinstance(value, str):
        return [f"{field} must be a string"]
    if value != value.strip():
        return [f"{field} must be a canonical GitHub login without surrounding whitespace"]
    if not GITHUB_LOGIN.fullmatch(value):
        return [f"{field} must be a valid GitHub login"]
    return []


def _forbidden_actor_field(record: dict[str, Any], provider_field: str, actor_field: str) -> list[str]:
    if record.get(provider_field) == "human":
        return []
    if actor_field in record:
        return [f"{actor_field} is only valid when {provider_field} is human"]
    return []


def _allocation_semantic_errors(record: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if "issue" in record:
        errors.extend(_trimmed_text_errors(record["issue"], "issue", allow_multiline=False))
    criteria = record.get("acceptance_criteria")
    if isinstance(criteria, list):
        for index, item in enumerate(criteria):
            errors.extend(
                _trimmed_text_errors(item, f"acceptance_criteria[{index}]", allow_multiline=False)
            )
    errors.extend(_forbidden_actor_field(record, "implementation_owner", "implementation_owner_actor"))
    errors.extend(_forbidden_actor_field(record, "independent_reviewer", "independent_reviewer_actor"))

    if record.get("implementation_owner") == "human" and "implementation_owner_actor" in record:
        errors.extend(_actor_field_errors(record["implementation_owner_actor"], "implementation_owner_actor"))
    if record.get("independent_reviewer") == "human" and "independent_reviewer_actor" in record:
        errors.extend(_actor_field_errors(record["independent_reviewer_actor"], "independent_reviewer_actor"))

    if record.get("implementation_owner") == "human" and record.get("independent_reviewer") == "human":
        if actors_represent_same_identity(
            record.get("implementation_owner_actor"),
            record.get("independent_reviewer_actor"),
        ):
            errors.append(
                "human implementer and human reviewer must use distinct actor identities"
            )

    if record.get("review_status") == "unavailable":
        if "unavailable_reason" in record:
            errors.extend(_meaningful_recorded_decision_errors(record["unavailable_reason"], "unavailable_reason"))
        if "codeowner_disposition" in record:
            errors.extend(_meaningful_recorded_decision_errors(record["codeowner_disposition"], "codeowner_disposition"))

    return errors


def _escalation_semantic_errors(record: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    errors.extend(_forbidden_actor_field(record, "current_owner", "current_owner_actor"))
    errors.extend(_forbidden_actor_field(record, "selected_resource", "selected_resource_actor"))

    if record.get("current_owner") == "human" and "current_owner_actor" in record:
        errors.extend(_actor_field_errors(record["current_owner_actor"], "current_owner_actor"))
    if record.get("selected_resource") == "human" and "selected_resource_actor" in record:
        errors.extend(_actor_field_errors(record["selected_resource_actor"], "selected_resource_actor"))

    if record.get("current_owner") == "human" and record.get("selected_resource") == "human":
        if actors_represent_same_identity(
            record.get("current_owner_actor"),
            record.get("selected_resource_actor"),
        ):
            errors.append(
                "human current_owner and human selected_resource must use distinct actor identities"
            )

    for field in (
        "deterministic_tooling_assessment",
        "scope",
        "completion_criterion",
        "stop_condition",
        "authorization",
    ):
        if field in record:
            errors.extend(_trimmed_text_errors(record[field], field, allow_multiline=True))
    return errors