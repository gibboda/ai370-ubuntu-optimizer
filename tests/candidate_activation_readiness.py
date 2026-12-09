"""Candidate readiness assessment; never activates governance."""
import json
from pathlib import Path

CAPABILITIES = frozenset({
    "dot_read", "dot_issue_write", "dot_project_write", "dot_codex_delegate",
    "grok_build_implementation", "grok_build_review", "codex_implementation",
    "codex_review", "github_project_discovery", "github_evidence_authentication",
    "human_merge_authority", "assignment_authorization_authentication",
})
# These blockers describe missing implementation, not operator-set flags.
IMPLEMENTATION_BLOCKERS = (
    "protected_shared_assignment_state_missing",
    "trusted_ruleset_discovery_missing",
    "issue_pr_binding_missing",
    "provider_identity_mapping_missing",
    "review_disposition_authentication_missing",
    "hardware_provenance_missing",
    "full_lifecycle_enforcement_missing",
)


def evaluate(report):
    """Compute a conservative readiness report from the current baseline.

    No authenticated capability receipt verifier exists yet. A declared
    verified status cannot substitute for that verifier.
    """
    entries = report.get("capabilities", {})
    blockers = list(IMPLEMENTATION_BLOCKERS)
    if not isinstance(entries, dict) or set(entries) != CAPABILITIES:
        blockers.append("invalid_capability_inventory")
        entries = {}
    for name in sorted(CAPABILITIES):
        entry = entries.get(name)
        if entry != {"status": "unverified", "evidence": []}:
            blockers.append(f"unsupported_capability_receipt:{name}")
        blockers.append(f"capability_unverified:{name}")
    if report.get("activation") != "pending_coordinated_migration":
        blockers.append("unexpected_activation_state")
    return {
        "schema_version": 1,
        "activation_ready": not blockers,
        "activation_authorized": False,
        "capabilities": {"required": len(CAPABILITIES), "verified": 0},
        "blockers": blockers,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    report = json.loads(
        (root / "config/next/agent-capability-verification.json").read_text()
    )
    result = evaluate(report)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["activation_ready"] else 1)
