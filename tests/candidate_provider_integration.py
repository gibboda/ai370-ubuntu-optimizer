"""Inactive integration primitives; trusted operator configuration required."""
import json
import sqlite3

from tests.candidate_github_evidence import (
    EvidenceError, assignment_snapshot, json_values_equal, positive_id,
)


class AssignmentLedger:
    """Local durable compare-and-swap ledger, not shared GitHub state."""

    def __init__(self, path):
        self.path = path
        with sqlite3.connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS assignments "
                "(issue INTEGER PRIMARY KEY, receipt INTEGER NOT NULL, snapshot TEXT NOT NULL)"
            )

    def authorize(self, adapter, issue, before, after):
        positive_id(issue)
        with sqlite3.connect(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT receipt, snapshot FROM assignments WHERE issue=?", (issue,)
            ).fetchone()
            previous = row[0] if row else 0
            expected = json.loads(row[1]) if row else assignment_snapshot({})
            if not json_values_equal(expected, assignment_snapshot(before)):
                raise EvidenceError("assignment history mismatch")
            receipt = adapter.assignment(issue, before, after, previous)
            if positive_id(receipt) <= previous:
                raise EvidenceError("assignment receipt replay")
            db.execute(
                "INSERT INTO assignments VALUES (?, ?, ?) "
                "ON CONFLICT(issue) DO UPDATE SET receipt=excluded.receipt, "
                "snapshot=excluded.snapshot",
                (issue, receipt, json.dumps(assignment_snapshot(after), sort_keys=True)),
            )
            return receipt


def required_checks_pass(runs, required, head):
    """Require newest same-name/app run on head; stale suites must not veto."""
    if not required:
        raise EvidenceError("required check policy unavailable")
    for name, app_id in required:
        positive_id(app_id)
        matches = [
            run for run in runs
            if run.get("name") == name
            and (run.get("app") or {}).get("id") == app_id
            and run.get("head_sha") == head
        ]
        if not matches:
            return False
        latest = max(matches, key=lambda run: positive_id(run["id"]))
        if (latest.get("status") != "completed"
                or latest.get("conclusion") != "success"):
            return False
    return True


def independent_review(reviews, head, reviewer_id, implementer_id):
    """Strict COMMENTED review identity check, not a no-findings verdict."""
    positive_id(reviewer_id)
    positive_id(implementer_id)
    if reviewer_id == implementer_id:
        raise EvidenceError("self review")
    return any(
        (review.get("user") or {}).get("id") == reviewer_id
        and review.get("commit_id") == head
        and review.get("state") == "COMMENTED"
        for review in reviews
    )
