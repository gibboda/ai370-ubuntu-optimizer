# Candidate credential and distribution boundaries

Inactive Phase 3B contracts under config/next do not grant authorization.
Dot starts read-only; issue/project writes require verified capability and
explicit authorization. Grok's tracked MCP remains read-only; separately
authorized feature-branch and PR operations may use an operator-approved
GitHub credential path. Codex environment permissions must be verified
before assignment. Vendor credentials are not GitHub credentials.
No provider may merge, approve as a branch-protection gate, change settings
or share credentials. No live write probes are performed by portable CI.

The candidate distribution inventory is intentionally disabled and unpinned.
Pin an immutable reviewed source commit in a subsequent activation change;
never use a moving branch or a self-referential commit hash. Active
distribution and historical compatibility contracts remain unchanged.
Candidate compatibility records the version transitions. The new portable
suite checks declared boundaries, not actual account permissions or secret
storage. Phase 5 must verify capabilities separately.
