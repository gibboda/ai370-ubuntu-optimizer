# Provider instruction staging

Phase 3A follows PR #340. These explicit handoff documents supplement the inactive governance v5 transition in [AGENTS.md](../../AGENTS.md). They are not active overlays or native discovery configuration.

| Assignment | Instructions |
| --- | --- |
| Dot | [Coordinator](coordinator.md) |
| Grok Build or Codex implementation | [Implementer](implementer.md) |
| Non-implementing agent or human | [Reviewer](reviewer.md) |

Existing .github/grok, .github/instructions, .grok, .cursor and Antigravity/Copilot overlays remain active and unchanged. At activation replace conflicting routing in those surfaces and nested AGENTS.md together with contract consumers and tests. Cursor Bugbot and Copilot may be retained as optional advisory services only after an explicit maintainer decision; they are not v5 independent-review providers by default.

Phase 3B must audit actual credentials, MCP permissions, distribution and discovery manifests. No credential or settings change is made here. Verify Dot and Codex capabilities separately; use GitHub issue handoff for Grok. Do not assume these documents are automatically loaded.

Before activation verify one-owner enforcement, distinct reviewer identity, final-head evidence, portable regression tests and human approval.
