# Session 7 of 10: AI virtual agent (WP6)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

## Before you start

1. Read:
   - `spec/reference.md`: A2, A3, A4, A5, A6, A7 (ai-virtual-agent section), D1, D4, D6.
   - `spec/environment.md`: B1, B3, B5, B6.
   - `docs/implementation-status.md`, `docs/decisions.md`, `docs/upstream-analysis.md`.
2. Confirm session 6's **Checkpoint review** says `approved`. If it doesn't, stop and ask.
3. Decision 8 (application authentication) must be approved for this app. If it isn't, stop and ask.

## Cluster access this session

Sandbox namespaces only, and only if B3 allows it. If a human runs cluster tests (B3), write exact test procedures with expected results, then stop and wait for the results.

## Goal

Third Quickstart. Teams create an AI agent with approved knowledge sources and tool integrations.

Upstream: https://github.com/rh-ai-quickstart/ai-virtual-agent at the tag pinned in `docs/upstream-sources.md`.

## Template inputs

- Application name.
- Owner.
- Approved model.
- Environment.
- Knowledge source.
- Approved tool integrations.

## Tasks

1. Evaluate the upstream RAG, MCP, and guardrail capabilities at the pinned version.
2. Inventory `mcp_servers/`. Classify each tool as read-only or able to write, and record what each one can reach.
3. Create an approved-tools list in `config/`, similar to the model catalog.
4. Use only read-only tools for the initial demo.
5. Tools that modify external systems or access sensitive data need explicit administrator approval and are off by default.
6. Agents get no unrestricted access to external systems or privileged infrastructure. Enforce this with network policy, not just configuration.
7. Reuse the session 5 shared model approach and the session 6 knowledge source approach.
8. Build `templates/ai-virtual-agent/`. Automate the full deployment and return the running application URL.

## Deliverables

- `templates/ai-virtual-agent/` and any wrapper chart or additional resources.
- `config/` approved-tools list.
- MCP tool inventory in `docs/upstream-analysis.md`.
- Updated `docs/installation.md` and `docs/user-guide.md`.

## Checkpoint

- The agent deploys from Developer Hub and meets the D4 criteria.
- It answers using an approved knowledge source and a read-only tool.
- A tool that can write is unavailable unless an administrator approves it.

Record the results in `docs/test-results.md`.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch with small, logical commits. Follow the Git rules in A4 and B2.
3. Report what was done, what was tested with results, and what needs human review or action.
