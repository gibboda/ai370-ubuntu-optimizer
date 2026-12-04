# Candidate governance v5

This is a staged implementation, not active policy. AGENTS.md remains
authoritative until the full migration is approved. Candidate contracts
live in config/next; existing contracts and checks remain unchanged.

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

Activation requires synchronized AGENTS.md, architecture documentation,
overlays, compatibility and coverage manifests, consumers, issue and PR
templates, and existing regression suites. Do not activate by copying
candidate files over current contracts without updating consumers.
