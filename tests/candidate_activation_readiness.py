"""Candidate readiness assessment; never activates governance."""
import json
from pathlib import Path

CAPABILITIES = frozenset({
    "dot_read", "dot_issue_write", "dot_project_write", "dot_codex_delegate",
    "grok_build_implementation", "grok_build_review", "codex_implementation",
    "codex_review", "github_project_discovery", "github_evidence_authentication",
    "human_merge_authority", "assignment_authorization_authentication",
})
UNVERIFIED_RECEIPT = {"status": "unverified", "evidence": []}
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


def _result(blockers):
    return {
        "schema_version": 1,
        "activation_ready": not blockers,
        "phase": "5E",
        "phase_status": "incomplete" if blockers else "complete",
        "activation_authorized": False,
        "capabilities": {"required": len(CAPABILITIES), "verified": 0},
        "blockers": blockers,
    }


def evaluate(report):
    """Compute a conservative readiness report from the current baseline.

    No authenticated capability receipt verifier exists yet. A declared
    verified status cannot substitute for that verifier.
    """
    if not isinstance(report, dict):
        blockers = list(IMPLEMENTATION_BLOCKERS)
        blockers.append("invalid_report_root")
        return _result(blockers)

    entries = report.get("capabilities", {})
    blockers = list(IMPLEMENTATION_BLOCKERS)
    inventory_ok = isinstance(entries, dict) and set(entries) == CAPABILITIES
    if not isinstance(entries, dict):
        blockers.append("invalid_capability_inventory")
        entries = {}
    elif not inventory_ok:
        blockers.append("invalid_capability_inventory")

    for name in sorted(CAPABILITIES):
        if name in entries and entries[name] != UNVERIFIED_RECEIPT:
            blockers.append(f"unsupported_capability_receipt:{name}")
        blockers.append(f"capability_unverified:{name}")

    if report.get("activation") != "pending_coordinated_migration":
        blockers.append("unexpected_activation_state")
    if report.get("activation_ready") is True:
        blockers.append("unexpected_activation_ready_claim")
    return _result(blockers)


def load_capability_report(path):
    """Load the capability baseline; return (report, input_error_blockers)."""
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None, ["capability_input_invalid_encoding"]
    except OSError as err:
        return None, [f"capability_input_unavailable:{type(err).__name__}"]
    try:
        report = json.loads(raw)
    except json.JSONDecodeError:
        return None, ["capability_input_invalid_json"]
    if not isinstance(report, dict):
        return None, ["capability_input_invalid_root"]
    return report, []


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    report, input_errors = load_capability_report(
        root / "config/next/agent-capability-verification.json"
    )
    if input_errors:
        result = _result(list(IMPLEMENTATION_BLOCKERS) + input_errors)
    else:
        result = evaluate(report)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["activation_ready"] else 1)