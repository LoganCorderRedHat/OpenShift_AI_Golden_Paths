# AI Golden Paths: Project brief

This directory is the project brief for building AI Golden Paths: a self-service AI catalog on Red Hat Developer Hub, OpenShift GitOps, and OpenShift AI, built from the Red Hat AI Quickstarts.

The work is split into 10 agent sessions. Each session has its own prompt, does one slice of the work, and ends at a checkpoint a human reviews before the next one starts.

## Files

| File | What it is |
|---|---|
| `reference.md` | Shared context every session reads: objective, architecture, trust boundaries, standing rules, security and disconnected principles, upstream findings, test matrix, docs set, demo story, acceptance criteria. |
| `environment.md` | Fill-in environment details: cluster, Git, authorization, Developer Hub, operators, platform. **Fill this in before session 1.** |
| `prompts/01–10` | One prompt per session, in run order. |

## Session order

| # | Prompt | Work packages | Notes |
|---|---|---|---|
| 1 | `01-discovery-and-decisions.md` | WP0 | Hard stop: a human approves `docs/decisions.md` |
| 2 | `02-repos-and-gitops-framework.md` | WP1 + WP2 | |
| 3 | `03-developer-hub-integration.md` | WP3 | Builds the CPU template, tested offline |
| 4 | `04-cpu-assistant-mvp.md` | WP4 | **MVP.** May need more than one sitting |
| 5 | `05-shared-model-consumption.md` | WP7 | Before RAG: RAG's default mode needs it |
| 6 | `06-enterprise-rag.md` | WP5 | May need more than one sitting |
| 7 | `07-ai-virtual-agent.md` | WP6 | |
| 8 | `08-lifecycle-management.md` | WP10 | Can run right after session 4 instead |
| 9 | `09-security-review-and-disconnected.md` | WP8 + WP9 | |
| 10 | `10-testing-docs-demo.md` | WP11 + WP12 + WP13 | |

Testing, documentation, and security work happen in every session. Sessions 9 and 10 audit and consolidate.

## How to run a session

1. Fill in `environment.md` (once), and adjust B3 authorization for the session if needed.
2. Start a fresh agent session at the repository root.
3. Tell it: `Follow spec/prompts/NN-<name>.md`.
4. When it stops, review its report and `docs/implementation-status.md`.
5. When you're satisfied, set that session's **Checkpoint review** to `approved (your name, date)` in `docs/implementation-status.md`. The next session checks for it before starting.

## Changing the brief

Agents don't modify `spec/`. Decisions and deviations go in `docs/decisions.md`. If the brief itself needs to change, edit it by hand (or ask an agent to explicitly), and commit the change on its own.
