# Phase 5D candidate readiness and enforcement

Run python -m tests.candidate_activation_readiness from repository root.
Exit 1 means blocked; JSON enumerates implementation and capability blockers.
The printed JSON from evaluate() is authoritative. The
activation_ready field inside config/next/agent-capability-verification.json
is not trusted by the diagnostic. Malformed or unreadable capability input
still prints blocked JSON with capability_input_* blockers before exit 1.
This is a conservative diagnostic, not a complete dynamic capability verifier.
No supplied verified flag can establish readiness. All twelve capabilities
remain unverified until provider-specific authenticated receipt verification
is implemented. Human activation authorization is always false here.

The candidate ready-entry wrapper validates lifecycle structure before
consuming a GitHub assignment receipt through the local ledger, including
initial assignments. Its synthetic receipt is structural preflight only,
never evidence. The ledger freezes snapshots before network I/O.
No active workflow invokes this wrapper. Other transitions, especially
human approval and completion, are not authorized by it.

Remaining activation blockers: protected shared ledger and atomic lifecycle
state, trusted ruleset and workflow identity discovery, issue-to-PR binding,
provider identity and review disposition authentication, hardware provenance,
full lifecycle enforcement, authenticated capability receipt schema/verifier,
provider runtime probes, historical reconciliation and executable preflight.
The previous connector returned 403 for branch protection. Do not weaken
permissions or rulesets to obtain a green report. No live writes or probes
were performed. Phase 6 remains blocked.
