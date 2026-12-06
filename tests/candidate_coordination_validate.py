"""Offline candidate lifecycle validation; no GitHub writes."""
import re

from tests.candidate_governance_validate import (
    _actor_field_errors,
    _meaningful_recorded_decision_errors,
    actors_represent_same_identity,
)

_ACTIVE_ASSIGNMENT_STATES = {
    "ready",
    "in_progress",
    "validation",
    "review",
    "human_approval",
    "done",
}


def transition_errors(policy, before, after, evidence):
    errors = []
    source, target = before.get("status"), after.get("status")
    if target not in policy["transitions"].get(source, []):
        errors.append("invalid transition")
    if before.get("issue") != after.get("issue") or not re.fullmatch(
        r"[1-9][0-9]*", str(after.get("issue", ""))
    ):
        errors.append("invalid issue identity")
    owner = after.get("owner")
    if target in {"in_progress", "validation", "review", "human_approval", "done"}:
        if owner not in policy["owners"]:
            errors.append("one implementation owner required")
        if owner == "human" and _actor_field_errors(after.get("owner_actor"), "owner_actor"):
            errors.append("human actor required")
    if source not in {"backlog", "ready", "blocked"} and (
        before.get("owner"), before.get("owner_actor")
    ) != (owner, after.get("owner_actor")):
        errors.append("return to blocked and ready for explicit reassignment")
    if source not in {"backlog", "blocked"} and (
        before.get("risk") != after.get("risk")
        or before.get("priority") != after.get("priority")
        or before.get("acceptance_criteria") != after.get("acceptance_criteria")
    ):
        errors.append("return to blocked and ready to change assignment")
    if target in _ACTIVE_ASSIGNMENT_STATES and after.get("risk") not in policy["risk"]:
        errors.append("invalid risk assignment")
    if target == "ready" and (
        not isinstance(after.get("acceptance_criteria"), list)
        or not after["acceptance_criteria"]
        or any(
            not isinstance(item, str)
            or not item
            or item != item.strip()
            or "\n" in item
            or "\r" in item
            for item in after["acceptance_criteria"]
        )
        or after.get("risk") not in policy["risk"]
        or after.get("priority") not in policy["priority"]
    ):
        errors.append("incomplete assignment")
    if target in {"human_approval", "done"}:
        head = evidence.get("head")
        if not isinstance(head, str) or not re.fullmatch(r"[a-f0-9]{40}", head):
            errors.append("invalid head")
        if evidence.get("checks") != "passed" or evidence.get("checks_head") != head:
            errors.append("final checks required")
        if evidence.get("hardware_required") is not False and (
            evidence.get("hardware") != "verified" or evidence.get("hardware_head") != head
        ):
            errors.append("hardware evidence required")
        if after.get("risk") in {"high", "critical"} or evidence.get("review_status") == "completed":
            if evidence.get("review_status") == "completed":
                reviewer = evidence.get("reviewer")
                review_invalid = (
                    reviewer not in policy["owners"]
                    or (reviewer == owner and reviewer != "human")
                    or evidence.get("review_head") != head
                )
                if reviewer == "human" and _actor_field_errors(
                    evidence.get("reviewer_actor"), "reviewer_actor"
                ):
                    review_invalid = True
                elif (
                    reviewer == "human"
                    and owner == "human"
                    and actors_represent_same_identity(
                        evidence.get("reviewer_actor"), after.get("owner_actor")
                    )
                ):
                    review_invalid = True
                if review_invalid:
                    errors.append("independent final-head review required")
            elif evidence.get("review_status") == "unavailable":
                unavailable_invalid = False
                for field, value in (
                    ("unavailable_reason", evidence.get("unavailable_reason")),
                    ("codeowner_disposition", evidence.get("codeowner_disposition")),
                ):
                    if _meaningful_recorded_decision_errors(value, field):
                        unavailable_invalid = True
                        break
                if unavailable_invalid:
                    errors.append("review attempt required")
            else:
                errors.append("review attempt required")
    if target == "done" and (
        evidence.get("merged") is not True or evidence.get("merged_head") != evidence.get("head")
    ):
        errors.append("verified merge required")
    return errors
