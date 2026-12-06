#!/usr/bin/env python3
"""Contract tests for repository implementation instructions."""

import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_PATH = ROOT / "VERSION"
_LAST_REVIEWED = re.compile(r"\*\*Last reviewed:\*\* (\d{4}-\d{2}-\d{2})")
_MILESTONE_ID = re.compile(r"^S[1-5]-M\d+$")
_MILESTONE_STATUS = frozenset({"Implemented", "In progress", "Planned"})
_README_S2_IN_PROGRESS_GROUP = re.compile(
    r"(S2-M\d+(?:/S2-M\d+)*)(?: are\s+\*\*In progress\*\*| In progress)"
)
_README_S2_IMPLEMENTED = re.compile(
    r"(S2-M\d+)(?: is \*\*Implemented\*\*|\nImplemented| Implemented)"
)
_PORTABLE_UNITTEST_CMD = re.compile(
    r"(?:python3|\.venv/bin/python) -m unittest\s+"
    r"((?:\\\n\s*)?(?:tests\.test_[a-z0-9_]+(?:\s+|\\\n\s*)*)+)",
    re.MULTILINE,
)


def parse_requirement_pins(path: Path) -> dict[str, str]:
    """Parse `name==version` pins, ignoring comments and blank lines."""
    pins: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "==" not in line:
            continue
        name, version = line.split("==", 1)
        pins[name.strip()] = version.strip()
    return pins


def numeric_version(version: str) -> tuple[int, ...]:
    """Return the leading numeric dotted version as an int tuple."""
    parts: list[int] = []
    for token in version.split("."):
        digits = ""
        for char in token:
            if char.isdigit():
                digits += char
            else:
                break
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts)


def repository_version() -> str:
    return VERSION_PATH.read_text(encoding="utf-8").split()[0]


def parse_portable_unittest_modules(text: str) -> list[str]:
    """Return portable unittest modules from every documented invocation."""
    modules = []
    seen = set()
    for match in _PORTABLE_UNITTEST_CMD.finditer(text):
        for module in re.findall(r"tests\.test_[a-z0-9_]+", match.group(1)):
            if module not in seen:
                seen.add(module)
                modules.append(module)
    return modules


def parse_roadmap_milestone_statuses(roadmap: str) -> dict[str, str]:
    """Parse ROADMAP canonical-deliverable table rows into ID -> status."""
    statuses: dict[str, str] = {}
    for line in roadmap.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) != 5:
            continue
        milestone_id, _deliverable, _outputs, _evidence, status = cells
        if _MILESTONE_ID.fullmatch(milestone_id) and status in _MILESTONE_STATUS:
            statuses[milestone_id] = status
    return statuses


def _milestone_sort_key(milestone_id: str) -> tuple[int, int]:
    stage, mile = milestone_id.split("-M")
    return int(stage[1:]), int(mile)


class PortableUnittestModuleParseTests(unittest.TestCase):
    def test_collects_modules_from_every_unittest_invocation(self) -> None:
        text = (
            "python3 -m unittest \\\n"
            "  tests.test_agent_contract_compatibility\n"
            ".venv/bin/python -m unittest tests.test_agent_architecture_conformance\n"
        )
        self.assertEqual(
            parse_portable_unittest_modules(text),
            [
                "tests.test_agent_contract_compatibility",
                "tests.test_agent_architecture_conformance",
            ],
        )


class RepositoryInstructionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.agent_instructions = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        cls.contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        cls.pull_request_template = (ROOT / ".github/PULL_REQUEST_TEMPLATE.md").read_text(
            encoding="utf-8"
        )
        cls.copilot_pointer = (ROOT / ".github/copilot-instructions.md").read_text(encoding="utf-8")
        cls.copilot_instructions = (
            ROOT / ".github/instructions/copilot.instructions.md"
        ).read_text(encoding="utf-8")
        cls.codex_instructions = (ROOT / ".github/instructions/codex.instructions.md").read_text(
            encoding="utf-8"
        )
        cls.cursor_rules = (ROOT / ".cursor/rules/cursor.mdc").read_text(encoding="utf-8")

    def test_instruction_hierarchy_files_exist(self) -> None:
        for path in (
            ROOT / "AGENTS.md",
            ROOT / "docs/AI-AGENT-ARCHITECTURE.md",
            ROOT / ".github/copilot-instructions.md",
            ROOT / ".github/instructions/copilot.instructions.md",
            ROOT / ".github/instructions/codex.instructions.md",
            ROOT / ".cursor/rules/cursor.mdc",
            ROOT / ".github/grok/README.md",
            ROOT / ".github/antigravity/README.md",
            ROOT / ".github/github-mcp.md",
            ROOT / ".grok/config.toml",
            ROOT / ".github/agents/reviewer.agent.md",
            ROOT / ".github/agents/security-reviewer.agent.md",
            ROOT / ".github/agents/test-reviewer.agent.md",
            ROOT / ".agents/agents/architecture-reviewer/agent.md",
            ROOT / ".agents/agents/security-reviewer/agent.md",
            ROOT / ".agents/agents/test-reviewer/agent.md",
        ):
            with self.subTest(path=path):
                self.assertTrue(path.is_file(), path)

        instruction_names = sorted(
            path.name for path in (ROOT / ".github/instructions").iterdir() if path.is_file()
        )
        self.assertEqual(
            instruction_names,
            ["codex.instructions.md", "copilot.instructions.md"],
        )

        agent_names = sorted(
            path.name for path in (ROOT / ".github/agents").iterdir() if path.is_file()
        )
        self.assertEqual(
            agent_names,
            [
                "reviewer.agent.md",
                "security-reviewer.agent.md",
                "test-reviewer.agent.md",
            ],
        )

    def test_all_contributors_must_follow_commit_policy(self) -> None:
        for policy in (
            self.agent_instructions,
            self.contributing,
            self.pull_request_template,
        ):
            with self.subTest(policy=policy[:20]):
                self.assertIn("contributors and co-contributors", policy)
                self.assertIn("Conventional Commit", policy)

        self.assertIn("must follow this policy", self.contributing)
        self.assertIn("Co-authored-by", self.agent_instructions)
        self.assertIn("Co-authored-by", self.contributing)
        self.assertIn("bash scripts/validate-pr-title.sh", self.agent_instructions)
        self.assertIn(
            "Do not open the PR unless the title validation command passes",
            self.agent_instructions,
        )

    def test_agent_specific_files_point_to_shared_policy(self) -> None:
        self.assertIn("[`../AGENTS.md`](../AGENTS.md)", self.copilot_pointer)
        self.assertIn(
            "compatibility pointer, not a second policy surface",
            self.copilot_pointer,
        )
        self.assertIn("[`../../AGENTS.md`](../../AGENTS.md)", self.copilot_instructions)
        self.assertIn("[`../../AGENTS.md`](../../AGENTS.md)", self.codex_instructions)
        self.assertIn("[`AGENTS.md`](../../AGENTS.md)", self.cursor_rules)
        self.assertIn(
            "[`AGENTS.md`](AGENTS.md)",
            self.contributing,
        )

    def test_shared_policy_names_authoritative_documents(self) -> None:
        self.assertIn("`docs/ROADMAP.md`", self.agent_instructions)
        self.assertIn("HARDWARE_AWARE_RYZEN_AI_LINUX_PLATFORM.md", self.agent_instructions)
        self.assertIn("RYZEN_AI_LINUX_PLATFORM_MIGRATION_PLAN.md", self.agent_instructions)
        self.assertIn("configs/schemas/system-profile.schema.json", self.agent_instructions)
        self.assertIn("`docs/AUTHORITATIVE-SOURCES.md`", self.agent_instructions)
        self.assertIn("`docs/TEST-PLATFORMS.md`", self.agent_instructions)
        self.assertRegex(
            self.agent_instructions,
            r"not the exclusive\s+consumer of those two registries",
        )
        self.assertTrue((ROOT / "docs/AUTHORITATIVE-SOURCES.md").is_file())
        self.assertTrue((ROOT / "docs/TEST-PLATFORMS.md").is_file())
        self.assertIn("Before changing code", self.agent_instructions)
        self.assertIn("reading order in `AGENTS.md`", self.copilot_instructions)

    def test_shared_evidence_registries_lock_portability_invariants(self) -> None:
        sources = (ROOT / "docs/AUTHORITATIVE-SOURCES.md").read_text(encoding="utf-8")
        platforms = (ROOT / "docs/TEST-PLATFORMS.md").read_text(encoding="utf-8")
        self.assertIn(
            "do not define the hardware-independent project architecture",
            sources,
        )
        self.assertRegex(
            sources,
            r"must not\s+silently redefine the hardware-independent project architecture",
        )
        self.assertIn("is not NPU, XDNA, or reference-platform authority", sources)
        self.assertIn("Linux XRT / XDNA", sources)
        self.assertIn("https://github.com/amd/xdna-driver", sources)
        self.assertIn("Windows-primary", sources)
        self.assertIn("## AMD ecosystem references", sources)
        self.assertNotIn("### 5. AMD AI Developer Program", sources)
        self.assertIn(
            "not definitions of the project architecture",
            platforms,
        )
        for exclusion in (
            "Minisforum hardware",
            "Ryzen AI 9 HX 370",
            "Strix Point",
            "Radeon 890M",
            "`gfx1150`",
            "XDNA2",
            "BIOS 2.01",
            "ROCm",
            "an AMD-specific runtime",
        ):
            with self.subTest(exclusion=exclusion):
                self.assertIn(exclusion, platforms)

    def test_shared_policy_preserves_stage_1_boundary(self) -> None:
        self.assertIn("Stage 1 is read-only", self.agent_instructions)
        self.assertNotIn("Stage 1 is read-only", self.copilot_instructions)
        self.assertNotIn("Stage 1 is read-only", self.codex_instructions)
        self.assertNotIn("Stage 1 is read-only", self.cursor_rules)

    def test_shared_policy_prohibits_new_tier_names(self) -> None:
        self.assertIn("do not introduce new tier", self.agent_instructions.casefold())
        self.assertNotIn("do not introduce new tier", self.copilot_instructions.casefold())
        self.assertNotIn("do not introduce new tier", self.codex_instructions.casefold())

    def test_shared_policy_defines_elitemini_as_reference_only(self) -> None:
        self.assertIn("EliteMini AI370 is", self.agent_instructions)
        self.assertIn("not a universal hardware assumption", self.agent_instructions)
        self.assertNotIn("EliteMini AI370 is", self.copilot_instructions)
        self.assertNotIn("EliteMini AI370 is", self.codex_instructions)

    def test_agent_instructions_preserve_roadmap_authority_and_plan_docs(self) -> None:
        self.assertIn("`docs/ROADMAP.md` is authoritative", self.agent_instructions)
        self.assertIn("HARDWARE_AWARE_RYZEN_AI_LINUX_PLATFORM.md", self.agent_instructions)
        self.assertIn("RYZEN_AI_LINUX_PLATFORM_MIGRATION_PLAN.md", self.agent_instructions)
        self.assertIn("not public command names", self.agent_instructions)
        self.assertIn("Never label planned functionality as implemented", self.agent_instructions)
        self.assertIn(
            "first-party technical-source",
            self.agent_instructions,
        )
        self.assertIn(
            "records validation hardware",
            self.agent_instructions,
        )
        self.assertIn(
            "README high-level status must match `docs/ROADMAP.md` milestone rows",
            self.agent_instructions,
        )
        self.assertNotIn(
            "README high-level status must match",
            self.copilot_instructions,
        )
        self.assertNotIn(
            "README high-level status must match",
            self.codex_instructions,
        )
        self.assertIn(
            "Do not add public `stage6` through `stage11` commands",
            self.agent_instructions,
        )

    def test_agent_instructions_define_cost_efficient_multi_agent_policy(
        self,
    ) -> None:
        self.assertIn(
            "Cursor is the primary development orchestrator",
            self.agent_instructions,
        )
        self.assertIn(
            "Google Antigravity** is the secondary / specialist agent",
            self.agent_instructions,
        )
        self.assertIn(
            "Grok / Grok Build** is the exclusive independent AI reviewer",
            self.agent_instructions,
        )
        self.assertIn(
            "If Grok Build is unavailable",
            self.agent_instructions,
        )
        self.assertIn(
            "Use GitHub Copilot when the work is GitHub-native",
            self.agent_instructions,
        )
        self.assertIn(
            "another explicitly approved agent",
            self.agent_instructions,
        )
        self.assertIn(
            "GitHub remains the source of truth and control plane",
            self.agent_instructions,
        )
        self.assertIn("GitHub-native fallback / specialist", self.agent_instructions)
        self.assertIn(
            "must not be invoked automatically for",
            self.agent_instructions,
        )
        self.assertIn(
            "Do not treat this repository as Cursor-exclusive",
            self.agent_instructions,
        )
        self.assertIn(
            "Keep routine work with Cursor whenever practical",
            self.agent_instructions,
        )
        self.assertIn(
            "Do not invoke multiple paid or cloud agents for the same routine task",
            self.agent_instructions,
        )
        self.assertIn(
            "Minimize duplicate paid-agent analysis",
            self.agent_instructions,
        )
        self.assertIn(
            "reuse prior agent findings, logs, issue/PR",
            self.agent_instructions,
        )
        self.assertIn(
            "CI results, tests, and local validation output",
            self.agent_instructions,
        )
        self.assertIn("independent-developer budget", self.agent_instructions)
        self.assertIn(
            "Use the least expensive capable agent for the task",
            self.agent_instructions,
        )
        self.assertIn(
            "Prefer deterministic validation over AI review",
            self.agent_instructions,
        )
        self.assertIn(
            "Deterministic tooling and GitHub Actions take precedence over AI opinions",
            self.agent_instructions,
        )
        self.assertIn("AI reviews are advisory", self.agent_instructions)
        self.assertIn("not required merge gates", self.agent_instructions)
        self.assertIn(
            "**GitHub Copilot** is the GitHub-native fallback / specialist",
            self.agent_instructions,
        )
        self.assertNotIn(
            "GitHub Copilot, Codex, Claude, Gemini, and other approved agents",
            self.agent_instructions,
        )
        self.assertNotIn(
            "Grok Build is the preferred secondary agent when available",
            self.agent_instructions,
        )

    def test_agent_hierarchy_and_duplicate_usage_policy(self) -> None:
        self.assertIn("## Agent hierarchy", self.agent_instructions)
        self.assertIn("## Precedence", self.agent_instructions)
        self.assertIn("GitHub is not an implementation agent", self.agent_instructions)
        self.assertIn("default task owner", self.agent_instructions)
        self.assertIn("before another AI agent is invoked", self.agent_instructions)
        self.assertIn("narrowly scoped and capability-driven", self.agent_instructions)
        self.assertIn("### Prevent duplicate AI usage", self.agent_instructions)
        self.assertIn("### Secrets model", self.agent_instructions)
        self.assertIn("equivalent routine analysis", self.agent_instructions)
        self.assertIn(
            "Parallel multi-agent analysis requires an explicit reason",
            self.agent_instructions,
        )
        self.assertIn("GitHub Actions and repository checks", self.agent_instructions)
        self.assertIn("final merge authority", self.agent_instructions)
        self.assertIn("deterministic merge validation", self.agent_instructions)
        self.assertNotIn("## Agent hierarchy", self.copilot_instructions)
        self.assertNotIn("## Agent hierarchy", self.codex_instructions)
        self.assertNotIn("## Agent hierarchy", self.cursor_rules)
        self.assertNotIn("### Prevent duplicate AI usage", self.copilot_instructions)
        self.assertNotIn("### Prevent duplicate AI usage", self.codex_instructions)
        self.assertEqual(self.agent_instructions.count("## Agent hierarchy"), 1)
        self.assertIn("### CODEOWNER review assignment", self.agent_instructions)
        self.assertIn(
            "`@gibboda` is the only GitHub CODEOWNER identity",
            self.agent_instructions,
        )
        self.assertIn(
            "must not APPROVE in a way that satisfies branch protection",
            self.agent_instructions,
        )
        self.assertIn("process-required, result-advisory", self.agent_instructions)
        self.assertIn("on high-risk pull requests", self.agent_instructions)
        self.assertIn(
            "Standard and low-risk pull requests skip this pass by default",
            self.agent_instructions,
        )
        self.assertIn(
            "AI unavailability must not block merge",
            self.agent_instructions,
        )
        self.assertIn("No AI agent is merge authority", self.agent_instructions)
        self.assertIn(
            "CODEOWNER @gibboda requested as reviewer",
            self.pull_request_template,
        )
        self.assertIn(
            "CODEOWNER assigned Grok and/or `agy` for advisory review",
            self.pull_request_template,
        )
        self.assertIn(
            "Assigned `grok`/`agy` advice recorded as a COMMENT-only PR comment",
            self.pull_request_template,
        )
        self.assertIn("Risk tier:", self.pull_request_template)
        self.assertIn("Specialist pass:", self.pull_request_template)
        self.assertIn("high | standard | low", self.pull_request_template)
        self.assertIn(
            "completed | skipped | unavailable | requested",
            self.pull_request_template,
        )
        self.assertIn(
            "blank value is not a valid skip record",
            self.pull_request_template,
        )
        self.assertNotIn("Pull-request risk tier recorded", self.pull_request_template)
        self.assertNotIn(
            "Copilot and/or Codex completed a final advisory specialist pass",
            self.pull_request_template,
        )
        self.assertNotIn(
            "required for `high`; N/A for `standard`/`low` unless requested",
            self.pull_request_template,
        )
        governance = json.loads((ROOT / "config/pr-governance.json").read_text(encoding="utf-8"))
        final_pass = governance["review_pipeline"]["final_advisory_specialist_pass"]
        self.assertTrue(final_pass["skip_record_required_when_not_run"])
        self.assertIn(final_pass["template_risk_tier_field"], self.pull_request_template)
        self.assertIn(final_pass["template_specialist_pass_field"], self.pull_request_template)
        for value in final_pass["specialist_pass_record_values"]:
            self.assertIn(value, self.pull_request_template)
        self.assertIn(
            "No AI approval is being used as merge authority",
            self.pull_request_template,
        )
        self.assertIn("See the Agent hierarchy", self.cursor_rules)
        self.assertIn("See the Agent hierarchy", self.copilot_instructions)
        self.assertIn("See the Agent hierarchy", self.codex_instructions)
        self.assertNotIn("narrowly scoped and capability-driven", self.copilot_instructions)
        self.assertNotIn("narrowly scoped and capability-driven", self.codex_instructions)
        self.assertNotIn("narrowly scoped and capability-driven", self.cursor_rules)
        self.assertIn(
            "Use Antigravity as the secondary / specialist agent",
            self.agent_instructions,
        )
        self.assertIn("agent hierarchy", self.contributing)

    def test_agent_planes_and_capability_routing_are_additive(self) -> None:
        self.assertIn(
            "The human maintainer retains final decision authority",
            self.agent_instructions,
        )
        self.assertIn(
            "No AI agent is merge",
            self.agent_instructions,
        )
        self.assertIn("four concerns", self.agent_instructions)
        self.assertIn("Validation / evidence", self.agent_instructions)
        self.assertIn(
            "not a step in an agent ladder",
            self.agent_instructions,
        )
        self.assertIn(
            "Do not treat this map as Cursor → Grok Build → Claude → Gemini → Codex",
            self.agent_instructions,
        )
        self.assertIn(
            "explicitly approved agents → AI execution (fallback / specialist)",
            self.agent_instructions,
        )
        self.assertIn(
            "Independent review is not an implementation overlay",
            self.agent_instructions,
        )
        self.assertIn(
            "Do not add an implementation overlay for a vendor until",
            self.agent_instructions,
        )
        self.assertIn("| Other explicitly approved agent |", self.agent_instructions)
        self.assertNotIn("| Claude | Specialist |", self.agent_instructions)
        self.assertIn(
            "Independent review and specialist advice (not implementation overlays)",
            self.contributing,
        )
        self.assertIn("**Exclusive (SuperGrok)**", self.contributing)
        self.assertIn(
            "Do not transfer independent review to",
            self.contributing,
        )
        self.assertIn("`agy` remains specialist-only", self.contributing)
        self.assertNotIn(
            "If Grok Build is unavailable, use Antigravity CLI",
            self.contributing,
        )
        self.assertIn("What remains unresolved?", self.agent_instructions)
        self.assertIn(
            "Do not chain the next vendor automatically",
            self.agent_instructions,
        )
        self.assertIn(
            "Capability routing does not change the preferred order above",
            self.agent_instructions,
        )
        self.assertIn("Default peer to Grok Build", self.agent_instructions)
        self.assertNotIn("xAI Actions job", self.agent_instructions)
        self.assertIn(
            "using Gemini CLI as the product name",
            self.agent_instructions,
        )
        self.assertIn("Antigravity CLI (`agy`)", self.agent_instructions)
        self.assertIn(
            "treating a GitHub API key as Grok Build",
            self.agent_instructions,
        )
        self.assertIn(
            "GitHub Actions does not call xAI or Gemini",
            self.agent_instructions,
        )
        self.assertIn(
            "This repository does not run a formatter or type-checker",
            self.agent_instructions,
        )
        self.assertIn(
            "The human maintainer retains final decision authority",
            self.contributing,
        )
        self.assertIn(
            "coding agent, Copilot code review, Projects MCP",
            " ".join(self.copilot_instructions.split()),
        )
        for overlay in (
            self.copilot_instructions,
            self.codex_instructions,
            self.cursor_rules,
        ):
            with self.subTest(overlay=overlay[:40]):
                self.assertNotIn("four concerns", overlay)
                self.assertNotIn(
                    "Capability routing does not change the preferred order above",
                    overlay,
                )
                self.assertNotIn("Default peer to Grok Build", overlay)
                self.assertNotIn("What remains unresolved?", overlay)

    def test_custom_and_workspace_agents_defer_to_shared_policy(self) -> None:
        for path in (
            ROOT / ".github/agents/reviewer.agent.md",
            ROOT / ".github/agents/security-reviewer.agent.md",
            ROOT / ".github/agents/test-reviewer.agent.md",
            ROOT / ".agents/agents/architecture-reviewer/agent.md",
            ROOT / ".agents/agents/security-reviewer/agent.md",
            ROOT / ".agents/agents/test-reviewer/agent.md",
        ):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path):
                self.assertTrue(text.startswith("---\n"), path)
                self.assertIn("name:", text)
                self.assertIn("description:", text)
                self.assertIn("AGENTS.md", text)
                self.assertNotRegex(
                    text,
                    r"gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|AIza[0-9A-Za-z_-]+|xai-[A-Za-z0-9]+",
                )
                self.assertNotIn("## Agent hierarchy", text)
                self.assertNotIn("Stage 1 is read-only", text)

        architecture = (ROOT / "docs/AI-AGENT-ARCHITECTURE.md").read_text(encoding="utf-8")
        self.assertIn("Primary Development Orchestrator", architecture)
        self.assertIn("Primary does not mean exclusive", architecture)
        self.assertIn("docs/AUTHORITATIVE-SOURCES.md", architecture)
        self.assertIn("docs/TEST-PLATFORMS.md", architecture)
        self.assertIn("GitHub Actions", architecture)
        self.assertIn("Independent", architecture)
        self.assertIn("`AGENTS.md`", architecture)
        self.assertIn("CODEOWNER @gibboda", architecture)
        self.assertIn("control plane", architecture.casefold())
        self.assertIn("CURSOR_GH_PAT", architecture)
        self.assertNotRegex(
            architecture,
            r"gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+",
        )

    def test_actions_do_not_call_xai_or_gemini(self) -> None:
        for path in (
            ROOT / ".github/workflows/grok-pr-review.yml",
            ROOT / ".github/workflows/gemini-pr-review.yml",
            ROOT / "scripts/grok_pr_review.py",
            ROOT / "scripts/gemini_pr_review.py",
            ROOT / "tests/test_grok_pr_review.py",
            ROOT / "tests/test_gemini_pr_review.py",
            ROOT / "tests/fixtures/grok-review",
            ROOT / ".github/grok/review_prompt.md",
            ROOT / ".github/grok/schema.json",
            ROOT / ".github/grok/config.json",
            ROOT / ".github/antigravity/review_prompt.md",
            ROOT / ".github/antigravity/config.json",
        ):
            with self.subTest(path=path):
                self.assertFalse(path.exists(), path)

        self.assertTrue((ROOT / ".github/grok/README.md").is_file())
        self.assertTrue((ROOT / ".github/grok/policy.md").is_file())
        self.assertTrue((ROOT / ".github/antigravity/README.md").is_file())
        self.assertTrue((ROOT / ".github/antigravity/settings.json").is_file())

        wrapper = ROOT / "scripts/external-agent"
        self.assertTrue(wrapper.is_file(), wrapper)
        wrapper_text = wrapper.read_text(encoding="utf-8")
        self.assertIn("S5-M6", wrapper_text)
        listed = subprocess.check_output(
            ["git", "ls-files", "-s", "--", "scripts/external-agent"],
            cwd=ROOT,
            text=True,
        )
        self.assertRegex(listed, r"^100755\s")
        roadmap = (ROOT / "docs/ROADMAP.md").read_text(encoding="utf-8")
        self.assertIn("`scripts/external-agent`", roadmap)

        settings_path = ROOT / ".github/antigravity/settings.json"
        raw = settings_path.read_text(encoding="utf-8")
        self.assertNotRegex(raw, r"AIza[0-9A-Za-z_-]+")
        self.assertNotIn("GEMINI_API_KEY", raw)
        settings = json.loads(raw)
        self.assertEqual(settings, {})
        self.assertNotIn("modelProvider", settings)

        antigravity_readme = (ROOT / ".github/antigravity/README.md").read_text(encoding="utf-8")
        self.assertNotIn("emergency fallback", antigravity_readme)
        self.assertNotIn('data["modelProvider"] = "gemini"', antigravity_readme)
        self.assertIn('Path(".github/antigravity/settings.json")', antigravity_readme)
        self.assertIn('data.pop("modelProvider", None)', antigravity_readme)
        self.assertIn("repository root", antigravity_readme)
        self.assertIn("account login", antigravity_readme)
        self.assertIn(
            "Assigned `agy` specialist advice must be recorded",
            antigravity_readme,
        )
        self.assertIn("must post the attributed local output", antigravity_readme)
        self.assertNotIn(
            "Assigned `agy` specialist advice should be recorded",
            antigravity_readme,
        )

        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".gemini/", gitignore)
        self.assertFalse((ROOT / ".gemini").exists())

        portable_tests = (ROOT / ".github/workflows/portable-tests.yml").read_text(encoding="utf-8")
        self.assertNotIn("tests.test_grok_pr_review", portable_tests)
        self.assertNotIn("tests.test_gemini_pr_review", portable_tests)
        self.assertNotIn("tests.test_grok_pr_review", self.agent_instructions)
        self.assertNotIn("tests.test_gemini_pr_review", self.agent_instructions)
        self.assertIn("tests.test_agent_role_contract", portable_tests)
        self.assertIn("tests.test_agent_role_contract", self.agent_instructions)
        tests_readme = (ROOT / "tests/README.md").read_text(encoding="utf-8")
        self.assertIn("tests.test_agent_role_contract", tests_readme)
        self.assertIn("tests.test_agent_work_allocation", portable_tests)
        self.assertIn("tests.test_agent_work_allocation", self.agent_instructions)
        self.assertIn("tests.test_agent_work_allocation", tests_readme)
        self.assertIn("tests.test_agent_credential_capabilities", portable_tests)
        self.assertIn("tests.test_agent_credential_capabilities", self.agent_instructions)
        self.assertIn("tests.test_agent_credential_capabilities", tests_readme)
        self.assertIn("tests.test_agent_mcp_contract", portable_tests)
        self.assertIn("tests.test_agent_mcp_contract", self.agent_instructions)
        self.assertIn("tests.test_agent_mcp_contract", tests_readme)
        self.assertIn("tests.test_pr_governance_contract", portable_tests)
        self.assertIn("tests.test_pr_governance_contract", self.agent_instructions)
        self.assertIn("tests.test_pr_governance_contract", tests_readme)
        self.assertIn("tests.test_agent_cross_contract_consistency", portable_tests)
        self.assertIn("tests.test_agent_cross_contract_consistency", self.agent_instructions)
        self.assertIn("tests.test_agent_cross_contract_consistency", tests_readme)
        self.assertIn("tests.test_agent_contract_compatibility", portable_tests)
        self.assertIn("tests.test_agent_contract_compatibility", self.agent_instructions)
        self.assertIn("tests.test_agent_contract_compatibility", tests_readme)
        self.assertIn("tests.test_agent_distribution_contract", portable_tests)
        self.assertIn("tests.test_agent_distribution_contract", self.agent_instructions)
        self.assertIn("tests.test_agent_distribution_contract", tests_readme)
        self.assertIn("tests.test_agent_governance_v5_candidate", portable_tests)
        self.assertIn("tests.test_agent_governance_v5_candidate", self.agent_instructions)
        self.assertIn("tests.test_agent_governance_v5_candidate", tests_readme)
        self.assertIn("tests.test_agent_governance_v5_permissions", portable_tests)
        self.assertIn("tests.test_agent_governance_v5_permissions", self.agent_instructions)
        self.assertIn("tests.test_agent_governance_v5_permissions", tests_readme)
        self.assertIn("tests.test_agent_architecture_conformance", portable_tests)
        self.assertIn("tests.test_agent_architecture_conformance", self.agent_instructions)
        self.assertIn("tests.test_agent_architecture_conformance", tests_readme)

        workflow_modules = parse_portable_unittest_modules(portable_tests)
        agents_modules = parse_portable_unittest_modules(self.agent_instructions)
        readme_modules = parse_portable_unittest_modules(tests_readme)
        migration_plan = (ROOT / "docs/RYZEN_AI_LINUX_PLATFORM_MIGRATION_PLAN.md").read_text(
            encoding="utf-8"
        )
        plan_modules = parse_portable_unittest_modules(migration_plan)
        self.assertEqual(workflow_modules, agents_modules)
        self.assertEqual(workflow_modules, readme_modules)
        self.assertEqual(workflow_modules, plan_modules)
        self.assertIn("tests.test_agent_cross_contract_consistency", workflow_modules)
        self.assertIn("tests.test_agent_contract_compatibility", workflow_modules)
        self.assertIn("tests.test_agent_distribution_contract", workflow_modules)
        self.assertIn("tests.test_agent_governance_v5_candidate", workflow_modules)
        self.assertIn("tests.test_agent_governance_v5_permissions", workflow_modules)
        self.assertIn("tests.test_agent_architecture_conformance", workflow_modules)

        self.assertIn(
            "GitHub Actions does not call xAI or Gemini",
            self.contributing,
        )
        self.assertRegex(
            self.cursor_rules,
            r"This repository's\s+GitHub Actions do not call xAI or Gemini",
        )

    def test_cursor_cloud_notes_live_in_cursor_rules(self) -> None:
        self.assertIn(
            "These notes apply when the agent is running in Cursor Cloud",
            self.cursor_rules,
        )
        self.assertNotIn(
            "These notes apply when the agent is running in Cursor Cloud",
            self.agent_instructions,
        )
        self.assertIn("alwaysApply: true", self.cursor_rules)
        self.assertIn("startup update script", self.cursor_rules)
        self.assertIn("markdownlint-cli2", self.cursor_rules)

    def test_markdownlint_is_not_a_github_actions_gate(self) -> None:
        self.assertIn("`markdownlint-cli2` is not a CI gate", self.agent_instructions)
        self.assertFalse((ROOT / ".github/workflows/markdownlint.yml").exists())
        self.assertFalse((ROOT / ".markdownlint.json").exists())
        workflow_dir = ROOT / ".github/workflows"
        for path in sorted(workflow_dir.glob("*.yml")):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertNotIn("markdownlint", text)
                self.assertNotIn("markdownlint-cli2", text)

    def test_cursor_overlay_keeps_exclusive_grok_independent_review(self) -> None:
        self.assertIn(
            "Grok Build (`grok`) is the exclusive independent AI reviewer",
            self.cursor_rules,
        )
        self.assertRegex(
            self.cursor_rules,
            r"are not an\s+independent-review fallback",
        )
        self.assertRegex(
            self.cursor_rules,
            r"does\s+not transfer independent-review authority",
        )
        self.assertIn("docs/AUTHORITATIVE-SOURCES.md", self.cursor_rules)
        self.assertIn("docs/TEST-PLATFORMS.md", self.cursor_rules)
        self.assertIn("not Cursor-only reading notes", self.cursor_rules)
        self.assertRegex(
            self.cursor_rules,
            r"not the exclusive\s+consumer",
        )
        self.assertIn(
            "Independent review and specialist advice are",
            self.cursor_rules,
        )
        self.assertRegex(
            self.cursor_rules,
            r"different roles;\s+both are advisory, not merge authority",
        )
        self.assertNotIn(
            "Independent review is Grok Build (`grok`) or Antigravity CLI",
            self.cursor_rules,
        )
        self.assertNotIn(
            "Both are advisory independent reviewers",
            self.cursor_rules,
        )
        self.assertNotIn("Both roles are advisory.", self.cursor_rules)
        self.assertNotIn(
            "Independent review is Grok Build (`grok`) or Antigravity CLI (`agy`)",
            self.agent_instructions,
        )
        overlay = self.cursor_rules
        residual = re.sub(
            r"(?s)[^.]*are not an\s+independent-review fallback[^.]*\.?",
            "",
            overlay,
            flags=re.IGNORECASE,
        )
        residual = re.sub(
            r"(?s)[^.]*does\s+not transfer independent-review authority[^.]*\.?",
            "",
            residual,
            flags=re.IGNORECASE,
        )
        self.assertNotRegex(
            residual,
            r"(?is)(agy|antigravity)[^.]*independent(?:-review| (?:ai )?reviewer)",
        )
        self.assertNotRegex(
            residual,
            r"(?is)independent(?:-review| (?:ai )?reviewer)[^.]*?(agy|antigravity)",
        )
        self.assertNotRegex(
            overlay,
            r"(?is)if grok.{0,80}unavailable.{0,80}(agy|antigravity).{0,80}independent review",
        )

    def test_cursor_hybrid_orchestration_stays_cursor_specific(self) -> None:
        self.assertIn("Hybrid orchestration boundary", self.cursor_rules)
        self.assertIn("If the task produces repository changes", self.cursor_rules)
        self.assertIn("automated orchestration boundary", self.cursor_rules)
        self.assertIn("vendor/model credentials", self.cursor_rules)
        self.assertNotIn("XAI_API_KEY", self.cursor_rules)
        self.assertNotIn("GEMINI_API_KEY", self.cursor_rules)
        self.assertIn(
            "Follow the shared escalation, cost, and default-implementation policy",
            self.cursor_rules,
        )
        self.assertNotIn(
            "Do not invoke a secondary AI agent merely because it is available",
            self.cursor_rules,
        )
        self.assertNotIn(
            "Cursor remains responsible for the default implementation path",
            self.cursor_rules,
        )
        self.assertNotIn("If the task produces repository changes", self.agent_instructions)

    def test_cursor_github_mcp_uses_hosted_endpoint_without_secrets(self) -> None:
        mcp_path = ROOT / ".cursor/mcp.json"
        self.assertTrue(mcp_path.is_file(), mcp_path)
        raw = mcp_path.read_text(encoding="utf-8")
        self.assertNotRegex(
            raw,
            r"gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|YOUR_GITHUB_PAT",
        )
        config = json.loads(raw)
        self.assertNotIn("github-projects", config["mcpServers"])
        self.assertEqual(list(config["mcpServers"]), ["github"])
        server = config["mcpServers"]["github"]
        self.assertEqual(server["url"], "https://api.githubcopilot.com/mcp/")
        self.assertEqual(
            server["headers"]["X-MCP-Toolsets"],
            "default,projects",
        )
        self.assertNotIn("all", server["headers"]["X-MCP-Toolsets"].split(","))
        self.assertIn("${env:CURSOR_GH_PAT}", server["headers"]["Authorization"])
        self.assertIn("https://api.githubcopilot.com/mcp/", self.cursor_rules)
        self.assertIn("X-MCP-Toolsets: default,projects", self.cursor_rules)
        self.assertIn("CURSOR_GH_PAT", self.cursor_rules)
        self.assertIn(
            "repository access as needed, plus\n`project` scope",
            self.cursor_rules,
        )
        self.assertNotIn("/mcp/x/projects", self.cursor_rules)
        self.assertIn("mcpServerAllowlist", self.cursor_rules)
        self.assertIn("Do not commit `.cursor/environment.json`", self.cursor_rules)
        self.assertFalse(
            (ROOT / ".cursor/environment.json").exists(),
            "A committed environment.json would override the dashboard Cloud Agent environment",
        )

    def test_grok_github_mcp_is_readonly_and_secret_free(self) -> None:
        grok_path = ROOT / ".grok/config.toml"
        self.assertTrue(grok_path.is_file(), grok_path)
        raw = grok_path.read_text(encoding="utf-8")
        self.assertNotRegex(
            raw,
            r"gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|YOUR_GITHUB_PAT",
        )
        self.assertIn("https://api.githubcopilot.com/mcp/", raw)
        self.assertIn("${GROK_GH_PAT}", raw)
        self.assertIn('"X-MCP-Toolsets" = "default,projects"', raw)
        self.assertIn('"X-MCP-Readonly" = "true"', raw)
        self.assertNotIn("XAI_API_KEY", raw.split("[mcp_servers.github]")[1])
        self.assertNotRegex(raw, r'(?i)toolsets["\s=]+all\b|/mcp/x/all')

    def test_github_mcp_architecture_doc_and_policy_boundaries(self) -> None:
        doc = (ROOT / ".github/github-mcp.md").read_text(encoding="utf-8")
        self.assertNotRegex(
            doc,
            r"gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+",
        )
        self.assertIn("https://api.githubcopilot.com/mcp/", doc)
        self.assertIn("default,projects", doc)
        self.assertIn("Do not enable", doc)
        self.assertIn("`all`", doc)
        self.assertIn("CURSOR_GH_PAT", doc)
        self.assertIn("GROK_GH_PAT", doc)
        self.assertIn("ANTIGRAVITY_GH_PAT", doc)
        self.assertIn("does **not** interpolate", doc)
        self.assertIn("Prefer GitHub-native OAuth", doc)
        self.assertIn("[`.github/github-mcp.md`](.github/github-mcp.md)", self.agent_instructions)
        self.assertIn("GitHub MCP is the shared GitHub interface", self.agent_instructions)
        self.assertRegex(
            self.agent_instructions,
            r"must not mutate\s+Project state by default",
        )
        self.assertIn(
            "MCP availability is capability",
            self.agent_instructions,
        )
        self.assertNotIn("CURSOR_GH_PAT", self.agent_instructions)
        self.assertNotIn("GITHUB_CURSOR_PAT", self.agent_instructions)
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("*.secret", gitignore)
        self.assertIn("*.secrets", gitignore)
        self.assertIn("[`.github/github-mcp.md`](.github/github-mcp.md)", self.contributing)

    def test_codex_pr_title_requirements_live_in_codex_instructions(self) -> None:
        self.assertIn("Codex is the **Codex Coding Agent**", self.codex_instructions)
        self.assertIn(
            "[`../../CONTRIBUTING.md`](../../CONTRIBUTING.md)",
            self.codex_instructions,
        )
        self.assertIn("bash scripts/validate-pr-title.sh", self.codex_instructions)
        self.assertIn(
            "Do not open the PR unless the title validation command passes",
            self.codex_instructions,
        )
        self.assertNotIn("## Codex PR creation policy", self.agent_instructions)
        self.assertNotIn("- `feat`", self.agent_instructions)
        self.assertNotIn("- `audit`", self.agent_instructions)


class MigrationPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.plan = (ROOT / "docs/RYZEN_AI_LINUX_PLATFORM_MIGRATION_PLAN.md").read_text(
            encoding="utf-8"
        )
        cls.architecture = (ROOT / "docs/HARDWARE_AWARE_RYZEN_AI_LINUX_PLATFORM.md").read_text(
            encoding="utf-8"
        )
        cls.roadmap = (ROOT / "docs/ROADMAP.md").read_text(encoding="utf-8")

    def test_migration_plan_exists(self) -> None:
        self.assertTrue((ROOT / "docs/RYZEN_AI_LINUX_PLATFORM_MIGRATION_PLAN.md").is_file())

    def test_migration_plan_names_current_and_future_repository(self) -> None:
        self.assertIn("gibboda/ai370-ubuntu-optimizer", self.plan)
        self.assertIn("gibboda/ryzen-ai-linux-platform", self.plan)
        self.assertNotIn("gibboda/ryzen-ai-linux\n", self.plan)
        self.assertIn("Do not rename", self.plan)

    def test_migration_plan_preserves_roadmap_authority(self) -> None:
        self.assertIn("`docs/ROADMAP.md` remains the implementation authority", self.plan)
        self.assertIn("not public command names", self.plan)
        self.assertIn("Do not add `stage6` through", self.plan)
        self.assertIn("RYZEN_AI_LINUX_PLATFORM_MIGRATION_PLAN.md", self.roadmap)

    def test_migration_plan_defines_status_and_capability_terms(self) -> None:
        for token in (
            "IMPLEMENTED",
            "PARTIAL",
            "PLANNED",
            "DEPRECATED",
            "PASS",
            "WARN",
            "FAIL",
            "UNSUPPORTED",
            "SKIPPED",
            "SUPPORTED",
            "TESTED",
            "EXPERIMENTAL",
            "DETECTED",
            "DRIVER_READY",
            "APPLICATION_READY",
            "KEEP",
            "REFACTOR",
            "MOVE",
            "SPLIT",
            "MERGE",
            "DEPRECATE",
            "REMOVE",
            "REFERENCE_PLATFORM_FACT",
            "CAPABILITY_DETECTION_RULE",
            "TEMPORARY_COMPATIBILITY_RULE",
            "UNNECESSARY_HARDCODE",
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.plan)

    def test_migration_plan_does_not_claim_planned_work_implemented(self) -> None:
        self.assertIn("FastFlowLM is PLANNED", self.plan)
        self.assertIn("`desktop/macos-like/`", self.plan)
        self.assertIn("| `desktop/macos-like/` | PLANNED |", self.plan)
        self.assertIn("VS Code / Continue / Aider local coding AI | PLANNED", self.plan)
        self.assertIn("Never describe `PLANNED` functionality as implemented", self.plan)
        self.assertIn("mark any ROADMAP milestone Implemented", self.plan)

    def test_architecture_document_remains_the_target_source(self) -> None:
        self.assertIn("gibboda/ryzen-ai-linux-platform", self.architecture)
        self.assertIn("Task 24", self.architecture)
        self.assertIn("HARDWARE_AWARE_RYZEN_AI_LINUX_PLATFORM.md", self.plan)

    def test_migration_plan_inventories_tracked_runtime_pins(self) -> None:
        for path in (
            ".ai370-ai/ryzen-ai/source/install_ryzen_ai.sh",
            "configs/ai-runtime/requirements-offline.txt",
            ".ai370-ai/tools/llama.cpp",
        ):
            with self.subTest(path=path):
                self.assertIn(path, self.plan)
        self.assertIn("python3.12", self.plan)
        self.assertIn("ryzen-ai>=1.7.0.dev0,<1.8.0.dev0", self.plan)
        self.assertIn("onnxruntime==1.31.1", self.plan)
        self.assertIn("160000", self.plan)
        self.assertIn("86b94708f22478f900b76ca02e316f4f3418faff", self.plan)

    def test_migration_plan_matches_current_stage1_and_ladder_inventory(self) -> None:
        self.assertNotIn("only S1-M1 is canonically Implemented", self.plan)
        self.assertIn(
            "S1-M1 through S1-M5 are Implemented; `stage1` is read-only profile publication",
            self.plan,
        )
        for path in (
            "scripts/lib/capability_ladder.py",
            "scripts/s2-m3-validate-gpu-stack.sh",
            "scripts/s2-m3-publish-gpu-visibility.py",
            "scripts/s2-m4-validate-npu-stack.sh",
            "scripts/s2-m4-publish-npu-visibility.py",
            "scripts/s2-m7-publish-platform-validation.py",
            "scripts/s2-m5-publish-optimization-plan.py",
            "scripts/s2-m6-publish-optimization-application.py",
            "scripts/lib/optimization_plan.py",
            "scripts/s2-m1-publish-firmware-validation.py",
            "scripts/s2-m2-publish-kernel-driver-validation.py",
            "scripts/lib/kernel_validation.py",
            "tests/test_capability_ladder.py",
            "tests/test_s2_visibility_schemas.py",
            "tests/test_s2_m3_gpu_visibility.py",
            "tests/test_s2_m4_npu_visibility.py",
            "tests/test_s2_m7_platform_validation.py",
            "tests/test_s2_m7_gate.py",
            "tests/test_s2_m1_firmware.py",
            "tests/test_s2_m2_kernel_driver.py",
            "tests/test_s2_optimize_profile.py",
            "tests/test_s2_m5_optimization_plan.py",
            "tests/test_s2_m6_optimization_apply.py",
            "tests/smoke_stage2_platform.sh",
        ):
            with self.subTest(path=path):
                self.assertIn(path, self.plan)
        self.assertIn("tests.test_capability_ladder", self.plan)
        self.assertIn("tests.test_s2_visibility_schemas", self.plan)
        self.assertIn("tests.test_s2_m3_gpu_visibility", self.plan)
        self.assertIn("tests.test_s2_m4_npu_visibility", self.plan)
        self.assertIn("tests.test_s2_m7_platform_validation", self.plan)
        self.assertIn("tests.test_s2_m7_gate", self.plan)
        self.assertIn("tests.test_s2_m1_firmware", self.plan)
        self.assertIn("tests.test_s2_m2_kernel_driver", self.plan)
        self.assertIn("tests.test_s2_optimize_profile", self.plan)
        self.assertIn("tests.test_s2_m5_optimization_plan", self.plan)
        self.assertIn("tests.test_s2_m6_optimization_apply", self.plan)
        self.assertIn("issues/168", self.plan)
        self.assertIn("issues/169", self.plan)
        self.assertIn("target_gpu_arch", self.plan)
        self.assertIn("0.20.0", self.plan)
        self.assertIn("0.21.0", self.plan)
        self.assertIn("#176", self.plan)
        self.assertIn("#180", self.plan)
        self.assertIn("tests/test_s2_m4_npu_visibility.py", self.roadmap)
        self.assertIn("tests/test_s2_m7_platform_validation.py", self.roadmap)
        self.assertIn("tests/test_s2_m7_gate.py", self.roadmap)
        self.assertIn("tests/test_s2_m5_optimization_plan.py", self.roadmap)
        self.assertIn("tests/test_s2_m6_optimization_apply.py", self.roadmap)
        self.assertIn("tests/test_s2_m2_kernel_driver.py", self.roadmap)
        self.assertNotIn("S2-M4 publisher tests remain issue #168", self.roadmap)
        self.assertNotIn(
            "JSON still hardcodes `target_gpu_arch=gfx1150`",
            self.plan,
        )
        self.assertNotIn("no publisher CLI yet", self.plan)
        self.assertNotIn("NPU publisher remains", self.plan)
        self.assertNotIn("NPU publisher CLI remains issue #168", self.plan)

    def test_migration_plan_defines_documentation_sync_contract(self) -> None:
        version = repository_version()
        plan_last_reviewed = _LAST_REVIEWED.search(self.plan)
        self.assertIsNotNone(plan_last_reviewed, "migration plan missing Last reviewed date")
        last_reviewed = plan_last_reviewed.group(1)
        roadmap_last_reviewed = _LAST_REVIEWED.search(self.roadmap)
        self.assertIsNotNone(roadmap_last_reviewed, "ROADMAP missing Last reviewed date")
        self.assertEqual(roadmap_last_reviewed.group(1), last_reviewed)
        self.assertIn("## Documentation sync", self.plan)
        self.assertIn("README follows ROADMAP", self.plan)
        self.assertIn("Same commit as the code", self.plan)
        self.assertIn("Not a sequence 4–11 issue", self.plan)
        self.assertIn("Do not file GitHub issues\n4–11 for documentation sync", self.plan)
        self.assertIn("| 3-docs Documentation sync | **done** (this change)", self.plan)
        self.assertIn(f"Current version at last review: `{version}`.", self.plan)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"Current repository version: `{version}`.", readme)
        self.assertNotIn(
            "| 4–11 later boundaries | **planned** | Not filed |",
            self.plan,
        )
        self.assertIn(
            "| 4–11 later boundaries | **planned** (no implementation PRs) | Filed 2026-08-24 as OPEN `needs-triage` issues #209–#239 |",
            self.plan,
        )
        self.assertNotIn(
            "S2-M1/S2-M2/S2-M3/S2-M4/S2-M5/S2-M6/S2-M7 In progress",
            self.plan,
        )
        self.assertNotIn(
            "Reports canonical Planned milestones as implemented",
            self.plan,
        )
        self.assertIn(
            "User-facing `README.md` status must match this",
            self.roadmap,
        )
        self.assertIn(
            f"Current repository version `{version}` and the\nearlier `1.0.0` Release Please / agent-architecture bump are not R1.",
            self.roadmap,
        )

    def test_open_issue_templates_match_remaining_publisher_work(self) -> None:
        issue168 = (ROOT / ".github/issues/pr2-capability-ladders.md").read_text(encoding="utf-8")
        issue169 = (ROOT / ".github/issues/pr3-read-only-stage1.md").read_text(encoding="utf-8")
        self.assertIn("Workstream C GPU publisher", issue168)
        self.assertIn("Workstream D NPU publisher", issue168)
        self.assertIn("`#180`", issue168)
        self.assertIn("0.21.0", issue168)
        self.assertNotIn("command does not exist yet", issue168)
        self.assertIn("visibility-only NPU", issue168)
        self.assertIn("Remaining GitHub issue work is none", issue168)
        self.assertIn("NPU visibility-only publisher", issue169)
        self.assertIn("`#176`", issue169)
        self.assertIn("`#180`", issue169)
        self.assertIn("PR 3a", issue169)
        self.assertIn("do not recreate", issue169)
        self.assertIn("stage2-platform-validate", issue169)
        self.assertNotIn("landed with GPU publisher", issue169)
        self.assertIn("#183", issue169)
        self.assertIn("#184", issue169)
        self.assertIn("#197", issue169)
        self.assertIn("#199", issue169)
        self.assertIn("#201", issue169)
        self.assertIn("#203", issue169)
        self.assertIn("This issue's PR 3 workstreams are **complete**", issue169)
        self.assertIn(
            "- [x] Make `stage1` / `tier1` call `run_stage1_profile` only",
            issue169,
        )
        self.assertIn(
            "- [x] Fix `full-stack` / `all` sequence: profile → platform validate → runtime",
            issue169,
        )
        self.assertIn(
            "- [x] Legacy commands (`kernel-amd`, `tune`, `firmware`) warn toward `stage2-*`",
            issue169,
        )
        self.assertIn(
            "- [x] Keep compat `tier1-platform-tuning.json` until R1",
            issue169,
        )
        self.assertIn(
            "- [x] Remove tuning from all Stage 1 / `full-stack` Stage 1 paths",
            issue169,
        )
        self.assertIn(
            "- [x] PR title passes `bash scripts/validate-pr-title.sh`",
            issue169,
        )
        self.assertIn("- [x] Add `scripts/s2-m7-publish-platform-validation.py`", issue169)
        self.assertIn(
            "- [x] Add `configs/schemas/s2-m7-platform-validation.schema.json`",
            issue169,
        )
        self.assertIn(
            "- [x] Publish `reports/latest/s2-m7-platform-validation.json`",
            issue169,
        )
        self.assertIn(
            "- [x] Slim `90-validate.sh` to compat shim writing `tier1-validation.json`",
            issue169,
        )
        self.assertIn(
            "- [x] Remove inline gfx1150/NPU re-detection from `90-validate.sh`",
            issue169,
        )
        self.assertIn(
            "- [x] Split plan vs apply in `40-platform-tuning.sh`; apply requires `--approve`",
            issue169,
        )
        self.assertIn(
            "- [x] Canonical outputs: `s2-m5-optimization-plan.json`, `s2-m6-optimization-application.json`",
            issue169,
        )
        self.assertIn(
            "- [x] `s2-m1-firmware-validation.json` from `20-check-bios.sh`; keep `tier1-firmware.json` compat",
            issue169,
        )
        self.assertIn("- [x] Split BIOS facts vs policy in `20-check-bios.sh`", issue169)
        self.assertIn(
            "- [x] `s2-m2-kernel-driver-validation.json` from `30-validate-kernel.sh`",
            issue169,
        )
        self.assertIn(
            "- [x] `require_tier123_pass` prefers `s2-m7-platform-validation.json`; fallback `tier1-validation.json`",
            issue169,
        )
        self.assertIn(
            "- [x] Switch `10-detect-hardware.sh` callers to `stage1-probe` + `stage1-profile`",
            issue169,
        )
        self.assertIn(
            "- [x] `tests/test_s2_m7_platform_validation.py` — aggregate from fixture milestone JSONs",
            issue169,
        )
        self.assertIn(
            "- [x] `tests/test_s2_m7_gate.py` — `require_tier123_pass` prefers S2-M7",
            issue169,
        )
        self.assertIn(
            "- [x] `tests/test_s2_m5_optimization_plan.py` — plan-only, no mutation",
            issue169,
        )
        self.assertIn(
            "- [x] `tests/test_s2_m6_optimization_apply.py` — apply requires `--approve`",
            issue169,
        )
        self.assertIn(
            "- [x] `tests/test_s2_m2_kernel_driver.py` — canonical S2-M2 JSON",
            issue169,
        )
        self.assertIn("- [x] Mark migration plan step 3 done", issue169)
        self.assertIn("- [x] Deprecate `TASK_PROPOSALS.md` Tier language", issue169)
        self.assertIn(
            "- [x] Update ROADMAP milestone status for S2-M1/M2/M5/M7 only when exit evidence exists",
            issue169,
        )
        proposals = (ROOT / "TASK_PROPOSALS.md").read_text(encoding="utf-8")
        self.assertIn("compatibility backlog", proposals.casefold())
        self.assertIn("Do not add new Tier-named tasks", proposals)
        self.assertIn("| 3 Stop Stage 1 mutation | **done**", self.plan)
        self.assertIn(
            "- [x] `s2-m7-platform-validation.json` validates against schema",
            issue169,
        )
        self.assertIn(
            "- [x] `tier1-validation.json` compat shim preserves `require_tier123_pass`",
            issue169,
        )
        self.assertNotIn(
            "- [ ] `stage2-validate` alias for platform validate until S3 gates split",
            issue169,
        )
        self.assertIn(
            "The original alias-to-platform-validate item is **superseded**",
            issue169,
        )
        self.assertIn(
            "Aliasing `stage2-validate` to platform validate (PR 3a kept it as the runtime/NPU cheap gate)",
            issue169,
        )

    def test_orchestrator_help_mentions_visibility_only_npu_path(self) -> None:
        orchestrator = (ROOT / "ai370-optimize.sh").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("stage2-npu-validate is visibility-only (S2-M4)", orchestrator)
        self.assertIn("s2-m4-validate-npu-stack", orchestrator)
        self.assertIn("always refreshes tier3-validation.json", orchestrator)
        self.assertIn("stage2-platform-validate", orchestrator)
        self.assertIn("stage2-optimize-apply --approve", orchestrator)
        self.assertIn("s2-m7-platform-validation.json", orchestrator)
        inventory_fn = orchestrator.split("run_stage2_platform_inventory()", 1)[1].split(
            "run_stage2_platform_validate()", 1
        )[0]
        validate_fn = orchestrator.split("run_stage2_platform_validate()", 1)[1].split(
            "run_stage2_optimize_plan()", 1
        )[0]
        self.assertNotIn("10-detect-hardware.sh", inventory_fn)
        self.assertNotIn("10-detect-hardware.sh", validate_fn)
        self.assertIn("ensure_stage1_profile", inventory_fn)
        self.assertIn("ensure_stage1_profile", validate_fn)
        gate_fn = orchestrator.split("require_tier123_pass()", 1)[1].split(
            "load_runtime_config()", 1
        )[0]
        self.assertLess(
            gate_fn.find("s2-m7-platform-validation.json"),
            gate_fn.find("tier1-validation.json"),
        )
        self.assertIn("s2-m4-npu-runtime-validation.json", readme)
        self.assertIn("visibility-only", readme.casefold())
        self.assertIn("stage2-npu-validate", readme)
        self.assertIn("tier3-validation.json", readme)

    def test_stage1_orchestrator_is_read_only_profile(self) -> None:
        orchestrator = (ROOT / "ai370-optimize.sh").read_text(encoding="utf-8")
        self.assertIn("Stage 1 is read-only probe + profile", orchestrator)
        self.assertNotIn(
            "export AI370_APPLY_TUNING=true", orchestrator.split("run_stage2_optimize_apply")[0]
        )
        self.assertIn("run_stage1_profile", orchestrator)
        self.assertNotIn("\nrun_stage1()\n", orchestrator)
        self.assertIn("stage2-validate is a cheap runtime/NPU gate refresh", orchestrator)
        firmware_case = orchestrator.split("stage2-firmware-validate)", 1)[1].split(
            "stage2-kernel-validate)", 1
        )[0]
        self.assertIn("ensure_stage1_profile", firmware_case)
        kernel_case = orchestrator.split("stage2-kernel-validate)", 1)[1].split(
            "stage2-optimize-plan)", 1
        )[0]
        self.assertIn("ensure_stage1_profile", kernel_case)
        plan_fn = orchestrator.split("run_stage2_optimize_plan()", 1)[1].split(
            "run_stage2_optimize_apply()", 1
        )[0]
        self.assertIn("ensure_stage1_profile", plan_fn)
        apply_fn = orchestrator.split("run_stage2_optimize_apply()", 1)[1].split(
            "run_stage2_runtime_core()", 1
        )[0]
        self.assertIn("ensure_stage1_profile", apply_fn)
        self.assertIn("Optional pack: lemonade (S3-M5)", orchestrator)
        self.assertIn("Optional pack: digest (S3-M4 diagnostics)", orchestrator)
        self.assertIn("Optional pack: rag (S4-M3)", orchestrator)
        self.assertNotIn("Optional pack: lemonade (S2-M6)", orchestrator)
        self.assertNotIn("Optional pack: digest (S2-M7)", orchestrator)

    def test_readme_stage2_status_matches_roadmap(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        issue169 = (ROOT / ".github/issues/pr3-read-only-stage1.md").read_text(encoding="utf-8")
        self.assertNotIn("scope is **implemented** (S2-M1–S2-M7)", readme)
        self.assertIn("stage2-platform-validate", readme)
        statuses = parse_roadmap_milestone_statuses(self.roadmap)
        s2 = {
            milestone_id: status
            for milestone_id, status in statuses.items()
            if milestone_id.startswith("S2-")
        }
        self.assertGreaterEqual(len(s2), 7, "ROADMAP Stage 2 table missing rows")
        self.assertEqual(
            set(s2),
            {f"S2-M{index}" for index in range(1, 8)},
            "ROADMAP Stage 2 table must list S2-M1 through S2-M7",
        )
        in_progress = sorted(
            (milestone_id for milestone_id, status in s2.items() if status == "In progress"),
            key=_milestone_sort_key,
        )
        implemented = sorted(
            (milestone_id for milestone_id, status in s2.items() if status == "Implemented"),
            key=_milestone_sort_key,
        )
        progress_groups = _README_S2_IN_PROGRESS_GROUP.findall(readme)
        if in_progress:
            self.assertTrue(
                progress_groups,
                "README must list Stage 2 In progress milestones",
            )
            for group in progress_groups:
                self.assertEqual(
                    group.split("/"),
                    in_progress,
                    "README In progress group must match ROADMAP Stage 2 rows",
                )
        else:
            self.assertEqual(progress_groups, [])
        mentioned_implemented = set(_README_S2_IMPLEMENTED.findall(readme))
        self.assertEqual(
            mentioned_implemented,
            set(implemented),
            "README Implemented S2 labels must match ROADMAP Stage 2 rows",
        )
        self.assertNotIn("Next implementation steps", readme)
        self.assertIn("S3-M5", readme)
        self.assertIn("does not label Planned Stage 2 milestones as implemented", issue169)
        self.assertNotIn(
            "firmware                               -> Stage 1",
            readme,
        )
        self.assertIn(
            "firmware                               -> Stage 2 platform BIOS check",
            readme,
        )
        self.assertIn(
            "| S2-M7 | Platform validation aggregate | `stage2-platform-validate`",
            self.roadmap,
        )
        validate = (ROOT / "scripts/90-validate.sh").read_text(encoding="utf-8")
        self.assertNotIn("stage1 --with-ai-smoke", validate)
        self.assertIn("stage2-platform-validate", validate)
        self.assertIn("stage2-platform-inventory", validate)
        self.assertNotIn("--inventory for the inventory alias", validate)
        tuning = (ROOT / "scripts/40-platform-tuning.sh").read_text(encoding="utf-8")
        self.assertNotIn("Stage 1:", tuning)
        self.assertIn("Stage 2 / 40-platform-tuning.sh", tuning)
        self.assertIn("s1-m5-system-profile.json", tuning)
        self.assertNotIn(
            "accel-validate | gpu | npu             -> Stage 2 GPU/NPU visibility",
            readme,
        )
        self.assertIn(
            "npu                                    -> mixed: Stage 2 NPU visibility (210/220) + S3-M6 benchmark (230)",
            readme,
        )

    def test_compatibility_docs_use_roadmap_owners(self) -> None:
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        proposals = (ROOT / "TASK_PROPOSALS.md").read_text(encoding="utf-8")
        npu_status = (ROOT / "docs/npu-status.md").read_text(encoding="utf-8")
        reports = (ROOT / "reports/README.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("scripts/legacy/01-hardware-audit.sh", contributing)
        self.assertIn("scripts/legacy/10-amd-baseline.sh", contributing)
        self.assertIn("scripts/420-benchmark-comfyui.sh", proposals)
        self.assertNotIn("scripts/comfyui-benchmark.sh", proposals)
        self.assertIn("S2-M2 is kernel and driver validation", npu_status)
        self.assertIn("stage2-platform-validate", reports)
        self.assertIn("deprecated alias", reports.casefold())
        self.assertNotIn("Implemented offline lifecycle (S2-M3)", readme)
        self.assertIn("**Stage gate policy.**", self.roadmap)
        self.assertIn("0.25.0", self.plan)
        firmware = (ROOT / "scripts/25-check-firmware.sh").read_text(encoding="utf-8")
        self.assertIn("is deprecated", firmware)

    def test_readme_stage2_status_detects_roadmap_drift(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        drifted_roadmap = self.roadmap.replace(
            "| Supported/unsupported matrix tests and docs | In progress |",
            "| Supported/unsupported matrix tests and docs | Implemented |",
            1,
        )
        statuses = parse_roadmap_milestone_statuses(drifted_roadmap)
        self.assertEqual(statuses.get("S2-M2"), "Implemented")
        in_progress = sorted(
            (
                milestone_id
                for milestone_id, status in statuses.items()
                if milestone_id.startswith("S2-") and status == "In progress"
            ),
            key=_milestone_sort_key,
        )
        progress_groups = _README_S2_IN_PROGRESS_GROUP.findall(readme)
        self.assertTrue(progress_groups)
        self.assertNotEqual(progress_groups[0].split("/"), in_progress)
        mentioned_implemented = set(_README_S2_IMPLEMENTED.findall(readme))
        implemented = {
            milestone_id
            for milestone_id, status in statuses.items()
            if milestone_id.startswith("S2-") and status == "Implemented"
        }
        self.assertNotEqual(mentioned_implemented, implemented)


class ConventionalCommitScopeTests(unittest.TestCase):
    """Keep Conventional Commit allowlists aligned, including Dependabot `deps` and Release Please."""

    ALLOWED_SCOPES = (
        "audit",
        "baseline",
        "amd",
        "ai-stack",
        "rocm",
        "npu",
        "acceleration",
        "comfyui",
        "config",
        "architecture",
        "agents",
        "governance",
        "mcp",
        "contract",
        "workflows",
        "lint",
        "vscode",
        "workspace",
        "settings",
        "release",
        "changelog",
        "deps",
        "stage",
        "stage1",
        "stage2",
        "stage3",
        "stage4",
        "stage5",
        "tier",
        "tier1",
        "tier2",
    )
    MILESTONE_SCOPE_PATTERN = "s[1-5]-m[1-9][0-9]*"

    def test_validate_pr_title_accepts_dependabot_deps_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "chore(deps): bump setuptools from 80.9.0 to 83.0.0 in /configs/ai-runtime",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_commit_subject_accepts_dependabot_deps_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "chore(deps): bump pillow from 11.2.1 to 12.3.0 in /configs/ai-runtime",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_pr_title_accepts_release_please_title(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "chore(release): release 1.2.3",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Release Please", result.stdout)

    def test_validate_pr_title_accepts_release_scope_uppercase_subject(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "chore(release): Release 2.4.0",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)
        self.assertNotIn("Release Please", result.stdout)

    def test_validate_commit_subject_accepts_release_please_subject(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "chore(release): release 1.2.3",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Release Please", result.stdout)

    def test_validate_commit_subject_accepts_release_scope_uppercase_subject(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "chore(release): Release 2.4.0",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)
        self.assertNotIn("Release Please", result.stdout)

    def test_validate_pr_title_rejects_release_please_non_release_subject(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "chore(release): something else",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("uppercase letter", result.stderr)

    def test_validate_commit_subject_rejects_release_please_non_release_subject(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "chore(release): something else",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("uppercase letter", result.stderr)

    def test_validate_pr_title_accepts_dependabot_ci_deps_github_actions(self) -> None:
        sample = "ci(deps): bump actions/checkout from 4.2.2 to 4.3.0"
        result = subprocess.run(
            ["bash", str(ROOT / "scripts/validate-pr-title.sh"), sample],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Dependabot deps", result.stdout)

    def test_validate_pr_title_rejects_lowercase_non_dependabot_subject(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "chore(lint): apply ruff autofixes",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("uppercase letter", result.stderr)

    def test_validate_pr_title_accepts_agents_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "chore(agents): Define hybrid orchestration boundary",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_commit_subject_accepts_agents_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "chore(agents): Define Cursor hybrid orchestration boundary",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_pr_title_accepts_governance_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "test(governance): Verify advisory AI review boundary",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_commit_subject_accepts_governance_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "test(governance): Verify advisory review boundary",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_pr_title_accepts_mcp_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "docs(mcp): Restore Antigravity GitHub MCP setup contract",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_commit_subject_accepts_mcp_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "docs(mcp): Restore Antigravity GitHub MCP setup contract",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_pr_title_accepts_contract_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "fix(contract): Align PR governance specialist pass keys",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_commit_subject_accepts_contract_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "fix(contract): Align PR governance specialist pass keys",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_pr_title_accepts_settings_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "feat(settings): Add snyk-secure-development plugin configuration",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_pr_title_accepts_changelog_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "chore(changelog): Move released entries out of Unreleased",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_commit_subject_accepts_settings_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "feat(settings): Add snyk-secure-development plugin configuration",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_pr_title_accepts_workspace_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "chore(workspace): Update CodeQL query pack location in workspace settings",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_commit_subject_accepts_workspace_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "fix(workspace): Remove machine-specific CodeQL pack location path",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_commit_subject_accepts_changelog_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "chore(changelog): Move released entries out of Unreleased",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_pr_title_accepts_canonical_milestone_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "fix(s5-m6): Remove undocumented external-agent alias",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_commit_subject_accepts_canonical_milestone_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-commit-subject.sh"),
                "fix(s5-m6): Remove undocumented external-agent alias",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conventional Commit compliant", result.stdout)

    def test_validate_pr_title_rejects_unknown_scope(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "scripts/validate-pr-title.sh"),
                "chore(unknown): Bump a package",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Allowed scopes:", result.stderr)
        self.assertIn("deps", result.stderr)

    def test_policy_and_validators_list_the_same_scopes(self) -> None:
        pr_title = (ROOT / "scripts/validate-pr-title.sh").read_text(encoding="utf-8")
        commit_subject = (ROOT / "scripts/validate-commit-subject.sh").read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/pr-title-lint.yml").read_text(encoding="utf-8")
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        template = (ROOT / ".github/PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8")
        codex = (ROOT / ".github/instructions/codex.instructions.md").read_text(encoding="utf-8")

        pr_scopes = re.search(r"allowed_scopes='([^']+)'", pr_title)
        commit_scopes = re.search(r"allowed_scopes='([^']+)'", commit_subject)
        self.assertIsNotNone(pr_scopes)
        self.assertIsNotNone(commit_scopes)
        self.assertEqual(tuple(pr_scopes.group(1).split("|")), self.ALLOWED_SCOPES)
        self.assertEqual(tuple(commit_scopes.group(1).split("|")), self.ALLOWED_SCOPES)
        self.assertIn(
            f"milestone_scope='{self.MILESTONE_SCOPE_PATTERN}'",
            pr_title,
        )
        self.assertIn(
            f"milestone_scope='{self.MILESTONE_SCOPE_PATTERN}'",
            commit_subject,
        )

        self.assertIn("[`CONTRIBUTING.md`](CONTRIBUTING.md)", agents)
        self.assertIn("authoritative for allowed types", agents)
        self.assertIn("CONTRIBUTING.md", codex)
        self.assertIn("bash scripts/validate-pr-title.sh", workflow)
        self.assertIn('"$PR_TITLE"', workflow)
        self.assertIn("PR_TITLE: ${{ github.event.pull_request.title }}", workflow)
        self.assertNotRegex(
            workflow,
            r"run:.*\$\{\{\s*github\.event\.pull_request\.title",
        )
        self.assertIn("scripts/validate-commit-subject.sh", workflow)
        self.assertIn("`s5-m6`", contributing)
        self.assertIn("milestone", contributing)
        self.assertIn("canonical milestone scopes like s5-m6", template)

        for scope in self.ALLOWED_SCOPES:
            with self.subTest(scope=scope):
                self.assertIn(f"`{scope}`", contributing)
                self.assertIn(scope, template)


class OfflineAiRuntimePinTests(unittest.TestCase):
    """Keep the S3 offline CPU pin file installable with transformers 5.22.1."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.pins = parse_requirement_pins(ROOT / "configs/ai-runtime/requirements-offline.txt")

    def test_huggingface_hub_satisfies_transformers_5_22_1(self) -> None:
        # transformers==5.22.1 requires huggingface-hub>=1.31.0,<3.0
        hub = self.pins["huggingface-hub"]
        numeric = numeric_version(hub)
        self.assertGreaterEqual(numeric, (1, 31, 0), hub)
        self.assertLess(numeric, (3, 0, 0), hub)

    def test_tokenizers_satisfies_transformers_5_22_1(self) -> None:
        # transformers==5.22.1 requires tokenizers>=0.23.1,<0.24.0
        tokenizers = self.pins["tokenizers"]
        numeric = numeric_version(tokenizers)
        self.assertGreaterEqual(numeric, (0, 23, 1), tokenizers)
        self.assertLess(numeric, (0, 24, 0), tokenizers)

    def test_migration_plan_describes_current_transformers_pin(self) -> None:
        plan = (ROOT / "docs/RYZEN_AI_LINUX_PLATFORM_MIGRATION_PLAN.md").read_text(encoding="utf-8")
        self.assertIn("transformers==5.22.1", plan)
        self.assertIn("huggingface-hub==2.4.0", plan)
        self.assertNotIn("transformers 4.52.4", plan)


if __name__ == "__main__":
    unittest.main()
