# Phase 5 capability verification runbook

This is a blocked readiness baseline, not proof of provider access.
The connected GitHub session is not a Dot, Grok Build or Codex credential.
Do not copy tokens into reports. Record provider identity, repository,
operation, timestamp, immutable evidence reference and maintainer decision
for each capability. Keep failed or unavailable probes unverified.

## Operator verification

1. In each provider's own session, verify repository read and authenticated
   identity. Inspect granted scopes without printing secrets.
2. With explicit authorization, test feature-branch and draft PR writes
   for implementers, and COMMENT-only review for a distinct provider.
   Never test prohibited merge or settings writes by attempting them.
3. Verify Dot issue/project permissions and native Codex delegation separately.
   Discover Project fields and map existing labels; do not create duplicates.
4. Retrieve issue assignment history and maintainer authorization comments
   from GitHub, binding repository, issue, prior/new owner and actor.
5. Retrieve PR final HEAD, required check results, review receipt and merge
   actor from GitHub. Bind hardware evidence to the assignment and final HEAD;
   verify physical target provenance and critical-host authorization.
6. Record unavailable providers and stop or explicitly reassign; quota
   exhaustion is not completion. No automatic vendor chaining.

The offline validator now checks assignment-bound hardware requirements,
merge actor, transfer record shape and shared allocation validation.
Re-entering Ready may clear or change a previously bound hardware flag
only when the recorded assignment authorization explicitly binds the
resulting `hardware_required` value; owner-only transfer records are
rejected. These checks do not authenticate caller-supplied evidence. A
trusted GitHub retrieval adapter and operator verification remain
mandatory before activation. A comment ID alone does not establish
authorization.
Reconcile PR #343 final HEAD 47687dcc6d359a02be2bb43db372ea98a4a3f75d
with a fresh independent review; prior Codex review covered 69c1f37.
Record the disposition without rewriting historical review evidence.

All entries in the readiness baseline remain unverified until actual
provider-specific evidence is collected. Phase 6 must not proceed while
required capabilities or evidence authentication remain unverified.
