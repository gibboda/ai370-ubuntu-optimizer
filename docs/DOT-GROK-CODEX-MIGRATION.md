# Dot, Grok Build and Codex migration

Status: proposed; not active policy. AGENTS.md remains authoritative until
the coordinated contract migration is reviewed and merged.

## Target responsibilities

| Role | Owner |
| --- | --- |
| Project coordination | Dot |
| Control plane and shared state | GitHub |
| Default implementation | Grok Build |
| Native Dot engineering delegate | Codex, when configured |
| Independent review | Non-implementing engineering agent |
| Deterministic validation | GitHub Actions and repository checks |
| Hardware evidence | Physical target host |
| Final merge authority | CODEOWNER |

Dot reads the roadmap, identifies blockers, proposes scoped issues and tracks
evidence. Start read-only; verify write permissions and delegation before
enabling them. GitHub is the source of truth. No direct Dot-to-Grok integration
is assumed. One active implementation owner per issue; transfer ownership
explicitly with branch, commit, outstanding checks and acceptance criteria.
Do not automatically chain providers. Independent reviews are advisory;
the implementation owner remediates findings. If independent review is
unavailable, record the gap and escalate to the CODEOWNER for risk disposition.

## Migration work packages

Complete the following as a coordinated change before activating the target
policy. Preserve current checks rather than disabling them to obtain green CI.

1. Rewrite the agent hierarchy and routing sections in AGENTS.md; retain
   stage boundaries, naming, security, secrets and change discipline.
2. Synchronize docs/AI-AGENT-ARCHITECTURE.md and the nested AGENTS.md files.
3. Version config/agent-roles.json, agent-work-allocation.schema.json,
   agent-escalation-record.schema.json and pr-governance.json as needed.
   Replace exclusive Grok review and Cursor ownership with role-based routing.
   Preserve historical fixture interpretation and document compatibility.
4. Audit agent-credential-capabilities.json, agent-mcp-contract.json,
   agent-distribution.json, agent-distribution-lock.json and
   agent-contract-compatibility.json. Do not grant credentials implicitly.
5. Update Grok and Codex overlays, retire Cursor/Copilot/Antigravity from
   active routing, and add an explicit Dot coordination contract. Audit
   scripts/external-agent and provider discovery before removing files.
6. Update agent-architecture-coverage.json, contract tests, mutation fixtures,
   repository instruction tests, distribution tests and documentation together.
   Keep portable CI deterministic and secret-free.
7. Add structured issue fields for milestone, risk, implementation owner,
   acceptance criteria and hardware evidence; check existing label automation.
8. Verify actual Dot/Codex environment access and Grok handoff separately.
   Do not claim that cloud CI validates physical GPU/NPU execution.

## Acceptance criteria

- One canonical policy and consistent versioned contracts.
- No self-review represented as independent review; no duplicate ownership.
- Low-risk changes use one agent plus deterministic checks; high-risk changes
  request independent review; critical host changes require explicit approval
  and applicable physical evidence.
- Required checks reflect the final commit; no AI merge authority.
- Existing stage and rollback safeguards remain intact.
- Run all portable contract, conformance, mutation and governance suites,
  lint and smoke checks; report failures and unavailable hardware honestly.
- CODEOWNER approves activation; no direct push to main.

## Rollout

This proposal is deliberately non-operative. Implement and validate the
contract migration on a feature branch, then review the complete diff.
Until that change merges, the existing agent policy and CI remain in force.
