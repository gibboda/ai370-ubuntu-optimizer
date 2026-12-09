"""Candidate read-only evidence retrieval. Not an active authorization gate."""
import json
import re
from datetime import datetime
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPOSITORY = "gibboda/ai370-ubuntu-optimizer"
CODEOWNER = "gibboda"
CODEOWNER_ID = 50058390
FIELDS = ("owner", "owner_actor", "risk", "priority", "acceptance_criteria",
          "hardware_required", "planned_reviewer", "planned_reviewer_actor")
RECEIPT_MARKER = "agent-assignment-v1"
# Per-request HTTP bound. Callers must not hold SQLite write locks across
# assignment(): default sqlite3.connect busy wait is only 5 seconds.
REQUEST_TIMEOUT = 20


class EvidenceError(ValueError):
    """Missing or inconsistent authoritative evidence."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise EvidenceError("redirect refused")


def positive_id(value):
    if type(value) is not int or value < 1:
        raise EvidenceError("invalid numeric identifier")
    return value


def is_codeowner(actor):
    return (isinstance(actor, dict)
            and actor.get("login") == CODEOWNER
            and type(actor.get("id")) is int
            and actor["id"] == CODEOWNER_ID
            and actor.get("type") == "User")


def assignment_snapshot(record):
    return {key: record.get(key) for key in FIELDS}


def receipt_marker_prefix(body):
    """True when body begins with the v1 marker and LF or CRLF line ending."""
    if not body.startswith(RECEIPT_MARKER):
        return False
    rest = body[len(RECEIPT_MARKER):]
    return rest.startswith("\r\n") or rest.startswith("\n")


def receipt_json_payload(body):
    """JSON object line(s) after the marker; accepts LF or CRLF after marker."""
    if body.startswith(RECEIPT_MARKER + "\r\n"):
        return body[len(RECEIPT_MARKER) + 2:]
    if body.startswith(RECEIPT_MARKER + "\n"):
        return body[len(RECEIPT_MARKER) + 1:]
    raise EvidenceError("invalid assignment receipt")


def json_values_equal(left, right):
    """Exact JSON structure match; rejects bool/number and int/float coercion."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return False
        return all(json_values_equal(left[k], right[k]) for k in left)
    if isinstance(left, list):
        if len(left) != len(right):
            return False
        return all(json_values_equal(a, b) for a, b in zip(left, right))
    return left == right


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceError("duplicate receipt key")
        result[key] = value
    return result


def unedited_receipt(comment):
    created = comment.get("created_at")
    if not isinstance(created, str) or created != comment.get("updated_at"):
        return False
    try:
        return datetime.fromisoformat(created.replace("Z", "+00:00")).tzinfo is not None
    except ValueError:
        return False


class GitHubEvidence:
    def __init__(self, token):
        if not token:
            raise EvidenceError("read-only token required")
        self._token = token
        self._opener = build_opener(NoRedirect())

    def _get(self, path):
        request = Request(
            "https://api.github.com/repos/" + REPOSITORY + "/" + path,
            headers={"Authorization": "Bearer " + self._token,
                     "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28"},
            method="GET",
        )
        with self._opener.open(request, timeout=REQUEST_TIMEOUT) as response:
            return json.load(response)

    def _pages(self, path, key=None):
        for page in range(1, 101):
            separator = "&" if "?" in path else "?"
            data = self._get(f"{path}{separator}per_page=100&page={page}")
            items = data[key] if key else data
            if not isinstance(items, list):
                raise EvidenceError("invalid page")
            yield from items
            if len(items) < 100:
                return
        raise EvidenceError("pagination limit exceeded")

    def assignment(self, issue, before, after, previous_comment_id):
        """Retrieve latest maintainer assignment receipt; bind full snapshots.

        Previous receipt ID must come from durable trusted state, not a caller.
        This adapter does not yet persist that state. Networked reads may take
        up to REQUEST_TIMEOUT seconds each; do not hold SQLite write locks here.
        """
        positive_id(issue)
        if type(previous_comment_id) is not int or previous_comment_id < 0:
            raise EvidenceError("invalid previous receipt")
        item = self._get(f"issues/{issue}")
        if item.get("number") != issue or "pull_request" in item:
            raise EvidenceError("not the expected issue")
        receipts = []
        for comment in self._pages(f"issues/{issue}/comments"):
            if not is_codeowner(comment.get("user")):
                continue
            body = comment.get("body", "")
            if receipt_marker_prefix(body):
                receipts.append(comment)
        if not receipts:
            raise EvidenceError("assignment receipt missing")
        latest = max(receipts, key=lambda c: positive_id(c["id"]))
        if latest["id"] <= previous_comment_id:
            raise EvidenceError("assignment receipt replay")
        if not unedited_receipt(latest):
            raise EvidenceError("edited assignment receipt")
        expected = {"repository": REPOSITORY, "issue": issue,
                    "previous_comment_id": previous_comment_id,
                    "before": assignment_snapshot(before),
                    "after": assignment_snapshot(after)}
        try:
            parsed = json.loads(receipt_json_payload(latest["body"]), object_pairs_hook=unique_object)
        except json.JSONDecodeError as err:
            raise EvidenceError("assignment receipt invalid") from err
        if not json_values_equal(parsed, expected):
            raise EvidenceError("assignment receipt mismatch")
        return latest["id"]

    def pull_request(self, number, expected_head):
        positive_id(number)
        if not isinstance(expected_head, str) or not re.fullmatch(
            r"[a-f0-9]{40}", expected_head
        ):
            raise EvidenceError("invalid expected head")
        pr = self._get(f"pulls/{number}")
        if (pr.get("number") != number
                or pr.get("base", {}).get("repo", {}).get("full_name") != REPOSITORY
                or pr.get("base", {}).get("ref") != "main"
                or pr.get("head", {}).get("sha") != expected_head):
            raise EvidenceError("pull request identity or head mismatch")
        return pr

    def merge(self, number, expected_head):
        pr = self.pull_request(number, expected_head)
        if (pr.get("merged") is not True
                or not is_codeowner(pr.get("merged_by"))):
            raise EvidenceError("authorized merge missing")
        return {"head": expected_head, "merged": True,
                "merged_head": expected_head, "merged_by": CODEOWNER}

    def check_runs(self, number, expected_head):
        """Retrieve raw final-head check runs, not a required-check verdict."""
        self.pull_request(number, expected_head)
        runs = list(self._pages(
            f"commits/{expected_head}/check-runs?filter=latest", "check_runs"
        ))
        if any(run.get("head_sha") != expected_head for run in runs):
            raise EvidenceError("check head mismatch")
        self.pull_request(number, expected_head)
        return runs

    def reviews(self, number, expected_head):
        """Retrieve raw reviews; provider identity and disposition need policy."""
        self.pull_request(number, expected_head)
        reviews = list(self._pages(f"pulls/{number}/reviews"))
        self.pull_request(number, expected_head)
        return [review for review in reviews
                if review.get("commit_id") == expected_head]
