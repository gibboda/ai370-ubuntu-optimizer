"""Offline candidate lifecycle validation; no GitHub writes."""
import re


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
        if owner == "human" and not after.get("owner_actor"):
            errors.append("human actor required")
    if source not in {"backlog", "ready", "blocked"} and (
        before.get("owner"), before.get("owner_actor")
    ) != (owner, after.get("owner_actor")):
        errors.append("return to blocked and ready for explicit reassignment")
    if target == "ready" and (
        not after.get("acceptance_criteria")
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
        if after.get("risk") in {"high", "critical"}:
            if evidence.get("review_status") == "completed":
                reviewer = evidence.get("reviewer")
                if reviewer not in policy["owners"] or (
                    reviewer == owner and reviewer != "human"
                ) or (
                    reviewer == owner == "human" and (
                        not evidence.get("reviewer_actor")
                        or str(evidence["reviewer_actor"]).strip().lower()
                        == str(after.get("owner_actor", "")).strip().lower()
                    )
                ) or evidence.get("review_head") != head:
                    errors.append("independent final-head review required")
            elif not (
                evidence.get("review_status") == "unavailable"
                and evidence.get("unavailable_reason")
                and evidence.get("codeowner_disposition")
            ):
                errors.append("review attempt required")
    if target == "done" and (
        evidence.get("merged") is not True or evidence.get("merged_head") != evidence.get("head")
    ):
        errors.append("verified merge required")
    return errors
