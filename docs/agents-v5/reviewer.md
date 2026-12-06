# Governance v5 candidate — Independent reviewer

Status: inactive until coordinated activation. Follow the active root `AGENTS.md` and existing provider instructions today. This file grants no permissions and is not automatically discovered by any provider. After activation, explicitly supply this file to the assigned agent; root AGENTS.md remains authoritative.

## Assignment and evidence

Accept a scoped review only if you did not implement the change. AI provider must differ from the implementation provider; human actors must be distinct verified GitHub identities. Review the final PR HEAD and record provider, actor where applicable, SHA, scope, findings and limitations.

Inspect correctness, security, stage boundaries, rollback, regression coverage and evidence. Reuse deterministic check results. Do not modify the implementation while acting as independent reviewer; send findings to its owner. Use COMMENT-only advice, never approval satisfying branch protection or merge. If the HEAD changes, verify the new revision before claiming final review.

High and critical risk require a documented attempt. If unavailable, record the reason for CODEOWNER disposition. No automatic vendor chaining. Critical host changes require explicit authorization and applicable physical evidence regardless of review outcome.
