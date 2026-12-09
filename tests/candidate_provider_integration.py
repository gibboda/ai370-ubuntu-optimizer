"""Inactive integration primitives; trusted operator configuration required."""
import json
from copy import deepcopy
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

    def _read_assignment(self, db, issue):
        row = db.execute(
            "SELECT receipt, snapshot FROM assignments WHERE issue=?", (issue,)
        ).fetchone()
        if not row:
            return 0, assignment_snapshot({}), False
        return row[0], json.loads(row[1]), True

    def authorize(self, adapter, issue, before, after):
        """Compare-and-swap without holding the write lock across GitHub I/O."""
        positive_id(issue)
        before = deepcopy(before)
        after = deepcopy(after)
        before_snapshot = assignment_snapshot(before)
        after_snapshot = assignment_snapshot(after)
        serialized = json.dumps(after_snapshot, sort_keys=True, allow_nan=False)
        with sqlite3.connect(self.path) as db:
            previous, expected, has_row = self._read_assignment(db, issue)
            if (has_row
                    and not json_values_equal(expected, before_snapshot)):
                raise EvidenceError("assignment history mismatch")
        # Networked adapter reads must run outside BEGIN IMMEDIATE: sqlite waits
        # only 5s by default while GitHubEvidence._get allows 20s per request.
        receipt = adapter.assignment(issue, deepcopy(before), deepcopy(after), previous)
        if positive_id(receipt) <= previous:
            raise EvidenceError("assignment receipt replay")
        with sqlite3.connect(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            committed, committed_snapshot, has_row = self._read_assignment(db, issue)
            snapshot_mismatch = (
                has_row
                and not json_values_equal(committed_snapshot, before_snapshot)
            )
            if committed != previous or snapshot_mismatch:
                raise EvidenceError("assignment history mismatch")
            if receipt <= committed:
                raise EvidenceError("assignment receipt replay")
            db.execute(
                "INSERT INTO assignments VALUES (?, ?, ?) "
                "ON CONFLICT(issue) DO UPDATE SET receipt=excluded.receipt, "
                "snapshot=excluded.snapshot",
                (issue, receipt, serialized),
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
