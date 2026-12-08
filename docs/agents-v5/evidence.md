# Phase 5B candidate evidence adapter

The read-only Python adapter uses the fixed repository REST API, GET only,
explicit credentials and no redirects. It retrieves assignment receipts,
PR identity, merge actor, check runs and final-head reviews. Portable tests
mock transport. Never log or commit tokens.

Assignment receipts are issue comments authored by the designated maintainer,
with first line agent-assignment-v1 and a JSON object containing repository,
issue, previous_comment_id, before and after snapshots. Snapshots bind owner,
actor, risk, priority, acceptance criteria, hardware flag and planned reviewer.
The latest receipt must match exactly and be unedited. Persist the last consumed
receipt in trusted state before permitting a subsequent transition. Do not
accept a caller-supplied previous receipt as authoritative.

This is an initial adapter, not a complete authorization gate. Required check
names and trusted app identities must be resolved from repository rulesets;
raw checks and reviews are not approval verdicts. Provider identity mapping,
issue-to-PR linkage, durable replay protection, authenticated hardware receipts,
and integration with lifecycle transitions remain activation blockers.
No live provider probes or project mutations are performed.

Use the existing commit and PR title validators before publishing changes.
