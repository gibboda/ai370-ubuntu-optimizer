"""Inactive assignment transition integration; no completion authorization."""
from copy import deepcopy

from tests.candidate_coordination_validate import transition_errors
from tests.candidate_github_evidence import (
    EvidenceError, assignment_snapshot, json_values_equal,
)


def authorize_ready(policy, ledger, adapter, before, after):
    """Validate a ready transition and consume an authoritative receipt.

    Only assignment entry is supported. No other transition is authorized
    by this function. Ledger storage must be controlled by the operator.
    """
    before, after = deepcopy(before), deepcopy(after)
    if after.get("status") != "ready":
        raise EvidenceError("only ready entry supported")
    issue = after.get("issue")
    # The legacy validator requires a shaped receipt on some ready paths.
    # Use a placeholder only for structural preflight; never return it.
    transfer = {
        "issue": issue, "from_owner": before.get("owner"),
        "from_actor": before.get("owner_actor"), "to_owner": after.get("owner"),
        "to_actor": after.get("owner_actor"),
        "hardware_required": after.get("hardware_required"),
        "actor": "gibboda", "comment_id": "1",
    }
    errors = transition_errors(
        policy, before, after, {"assignment_authorization": transfer}
    )
    if errors:
        raise EvidenceError("; ".join(errors))
    if after.get("owner") not in policy["owners"]:
        raise EvidenceError("one implementation owner required")
    return ledger.authorize(adapter, int(issue), before, after)


def unchanged_assignment(before, after):
    """Type-sensitive comparison for non-assignment transitions."""
    return json_values_equal(assignment_snapshot(before), assignment_snapshot(after))
