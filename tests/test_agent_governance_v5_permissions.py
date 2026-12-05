"""Offline candidate credential and distribution contract regression tests."""
import copy
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEXT = ROOT / "config" / "next"


def load(name):
    return json.loads((NEXT / name).read_text(encoding="utf-8"))


def credential_errors(contract):
    expected = {
        "dot": ("coordinator", False, {"issues", "projects"}),
        "grok_build": ("implementation_or_independent_review", True,
                       {"feature_branches", "pull_requests", "advisory_comments"}),
        "codex": ("implementation_or_independent_review", True,
                  {"feature_branches", "pull_requests", "advisory_comments"}),
    }
    errors = []
    if set(contract.get("clients", {})) != set(expected):
        errors.append("unexpected clients")
    for name, (role, implementation, writes) in expected.items():
        client = contract.get("clients", {}).get(name, {})
        if (client.get("role") != role
                or client.get("implementation") is not implementation
                or client.get("default_access") != "read_only"
                or set(client.get("conditional_writes", [])) != writes):
            errors.append(name + ": capability drift")
        for key in ("verified_capability_required", "explicit_authorization_required"):
            if client.get(key) is not True:
                errors.append(name + ": " + key)
        for key in ("shared_credentials", "merge", "branch_protection_changes",
                    "settings_changes", "approval"):
            if client.get(key) is not False:
                errors.append(name + ": " + key)
    if contract.get("vendor_credentials_are_not_github_authorization") is not True:
        errors.append("credential domain")
    if contract.get("contains_secret_values") is not False:
        errors.append("secret values")
    return errors


class CandidatePermissionTests(unittest.TestCase):
    def test_credentials_and_mutations(self):
        contract = load("agent-credential-capabilities.json")
        self.assertEqual(credential_errors(contract), [])
        for name in contract["clients"]:
            for key, value in (("merge", True), ("shared_credentials", True),
                               ("explicit_authorization_required", False),
                               ("verified_capability_required", False),
                               ("conditional_writes", ["settings"])):
                with self.subTest(client=name, field=key):
                    mutated = copy.deepcopy(contract)
                    mutated["clients"][name][key] = value
                    self.assertTrue(credential_errors(mutated))

    def test_mcp_remains_read_only(self):
        mcp = load("agent-mcp-contract.json")
        self.assertEqual(mcp["capability_contract"],
                         "config/next/agent-credential-capabilities.json")
        self.assertEqual(set(mcp["clients"]), {"dot", "grok_build", "codex"})
        self.assertIs(mcp["live_write_probe"], False)
        for client in mcp["clients"].values():
            self.assertIs(client["write_enabled"], False)
        grok = mcp["clients"]["grok_build"]
        self.assertEqual(grok["readonly_header"], "true")
        self.assertEqual(grok["path"], ".grok/config.toml")
        self.assertIn('"X-MCP-Readonly" = "true"',
                      (ROOT / grok["path"]).read_text(encoding="utf-8"))

    def test_distribution_is_not_enabled(self):
        manifest = load("agent-distribution.json")
        lock = load("agent-distribution-lock.json")
        compatibility = load("agent-contract-compatibility.json")
        portable = set(manifest["portable"])
        local = set(manifest["repository_local"])
        required_portable = {
            "config/next/agent-roles.json",
            "config/next/agent-escalation-record.schema.json",
            "config/next/agent-work-allocation.schema.json",
            "config/next/agent-credential-capabilities.json",
            "config/next/agent-mcp-contract.json",
        }
        protected_local = {
            "AGENTS.md",
            "config/next/pr-governance.json",
            "config/next/agent-contract-compatibility.json",
        }
        syncable_contracts = {
            f"config/next/{name}"
            for name in compatibility["contracts"]
            if name
            not in (
                "pr-governance.json",
                "agent-distribution.json",
                "agent-distribution-lock.json",
            )
        }

        self.assertTrue(portable)
        self.assertTrue(local)
        self.assertFalse(portable & local)
        self.assertTrue(required_portable <= portable)
        self.assertTrue(protected_local <= local)
        self.assertTrue(syncable_contracts <= portable)
        for path in protected_local:
            self.assertNotIn(path, portable)

        self.assertEqual(manifest["portable"], lock["managed_files"])
        self.assertEqual(manifest["package_version"], lock["package_version"])
        self.assertIs(lock["distribution_enabled"], False)
        self.assertIsNone(lock["source_ref"])
        self.assertEqual(lock["source_pin_status"], "pending_release_commit")
        self.assertEqual(manifest["sync"]["mode"], "pull_request_only")
        self.assertIs(manifest["sync"]["automatic_merge"], False)
        self.assertIs(manifest["sync"]["overwrite_repository_local"], False)
        self.assertIs(manifest["sync"]["require_immutable_source_pin"], True)
        for path in manifest["portable"]:
            self.assertTrue(re.fullmatch(r"config/next/[a-z.-]+\.json", path))
            self.assertTrue((ROOT / path).is_file())
            self.assertNotIn(path, manifest["repository_local"])

    def test_candidate_versions_and_activation(self):
        compatibility = load("agent-contract-compatibility.json")
        for name in ("agent-credential-capabilities.json", "agent-mcp-contract.json",
                     "agent-distribution.json", "agent-distribution-lock.json"):
            candidate = load(name)
            active = json.loads((ROOT / "config" / name).read_text(encoding="utf-8"))
            self.assertEqual(candidate["activation"], "pending_coordinated_migration")
            self.assertEqual(candidate["schema_version"],
                             compatibility["contracts"][name]["candidate"])
            self.assertEqual(active["schema_version"],
                             compatibility["contracts"][name]["active"])
