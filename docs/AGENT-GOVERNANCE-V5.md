# Candidate governance v5

This is a staged implementation, not active policy. AGENTS.md remains
authoritative until the full migration is approved. Candidate contracts
live in config/next; existing contracts and checks remain unchanged.
The canonical target policy is now recorded in the
[Governance v5 transition section](../AGENTS.md#governance-v5-transition-candidate-policy-not-active-routing).
The active hierarchy remains authoritative for current operations.

Dot coordinates, GitHub holds project state, Grok Build implements by
default, and Codex is a first-class implementer and Dot delegate when
configured. Each issue has one active implementation owner. Independent
review is advisory and excludes the implementer. High and critical risk
require an attempted review; unavailable review requires recorded human
disposition. Critical host changes require explicit authorization and
applicable physical evidence. Final checks must reflect the final commit.
Only the CODEOWNER authorizes merge.

The allocation schema validates a single record, not cross-issue
concurrency or actual GitHub permissions. Those require control-plane
enforcement. Review identity and commit claims require verification
against GitHub evidence. No provider chaining or implicit credentials.

Human implementers, reviewers, and escalation targets use provider
`human` plus a distinct `*_actor` GitHub identity field. Fixture
validators treat GitHub logins as case-insensitive and trim surrounding
whitespace when checking self-review and self-escalation. AI providers
remain mutually exclusive for self-review and self-escalation at the
provider level. High and critical risk allocations require
`review_status`; `requested` and `completed` require an assigned
`independent_reviewer`, and `unavailable` requires both
`unavailable_reason` and `codeowner_disposition` when PR governance
marks disposition mandatory.

## Phase 2B validation (candidate staging)

Candidate instance validation uses `jsonschema.Draft202012Validator` via
`tests/candidate_governance_validate.py`. Schemas in `config/next/` are
meta-validated before instances. JSON Schema enforces types, enums,
trimmed non-empty strings, GitHub login patterns, and conditional review
requirements. Semantic checks (canonical actor form, case-insensitive
self-review/self-escalation bans, and meaningful CODEOWNER disposition)
run after schema validation.

Portable CI runs `tests.test_agent_governance_v5_candidate` and
`tests.test_agent_governance_v5_permissions` with the pinned
`jsonschema` dependency in `tests/requirements-portable.txt`.
This does not copy `config/next/` over active `config/` contracts.

Activation requires synchronized AGENTS.md, architecture documentation,
overlays, compatibility and coverage manifests, consumers, issue and PR
templates, and existing regression suites. Do not activate by copying
candidate files over current contracts without updating consumers.
