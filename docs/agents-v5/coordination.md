# Phase 4 candidate coordination

Inactive until coordinated activation. GitHub issue is the assignment record;
Project fields are a projection, never an independent ownership authority.
Create or update a Project only after verifying access and obtaining explicit
authorization. No live Project or label changes are made by this package.

## Issue handoff template

- Issue number and canonical stage/milestone
- Priority P0–P3 and risk low/standard/high/critical
- Scope, acceptance criteria, dependencies and hardware evidence requirement
- Coordinator and one implementation owner (human login if applicable)
- Assignment authorization and transfer record

## Pull request evidence template

- Linked issue, owner, risk and final HEAD
- Deterministic checks and checked SHA
- Independent reviewer, reviewed SHA or unavailable reason and CODEOWNER decision
- Applicable physical hardware evidence and explicit critical-host authorization
- Human merge decision and verified merged HEAD

## Lifecycle

Backlog → Ready → In progress → Validation → Review (when applicable) →
Human approval → Done. Failed validation returns to In progress. Blocked
work returns through Ready with explicit reassignment. A changed HEAD
invalidates prior check and review evidence. Dot proposes reconciliation;
authorized operators verify GitHub evidence before recording it.

Use the candidate allocation schema for assigned work and the candidate
coordination contract for lifecycle checks. The offline validator is a
prototype, not a live authorization gate; supplied evidence is not proof
of GitHub identity or permissions. Phase 5 verifies those integrations.
Phase 6 must synchronize active issue/PR templates, labels, project fields,
and consumers. Map candidate risk/stage values to existing labels before
enabling automation; do not create duplicate labels.

Before committing run scripts/validate-commit-subject.sh with the proposed
subject; before opening a PR run scripts/validate-pr-title.sh with its title.
