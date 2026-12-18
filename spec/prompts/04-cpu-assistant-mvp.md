# Session 4 of 10: CPU HR assistant end to end, MVP (WP4)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

This session may need more than one sitting. If you run low on context, update the status file, commit, and report where you stopped.

## Before you start

1. Read:
   - `spec/reference.md`: A2, A3, A4, A5, A6, A7 (llm-cpu-serving section), D1, D4, D6.
   - `spec/environment.md`: B1, B3, B5, B6.
   - `docs/implementation-status.md`, `docs/decisions.md`, `docs/upstream-analysis.md`.
2. Confirm session 3's **Checkpoint review** says `approved`. If it doesn't, stop and ask.
3. Decision 8 (application authentication) must be approved for this app. If it isn't, stop and ask.

## Cluster access this session

Deploy only to sandbox namespaces, and only if B3 allows it. If a human runs cluster tests (B3), write exact, copy-pasteable test procedures with expected results, then stop and wait for the results.

## Goal

First end-to-end vertical slice. A user deploys the CPU HR assistant from Developer Hub with no manual deployment steps. This is the MVP milestone.

Upstream: https://github.com/rh-ai-quickstart/llm-cpu-serving at the commit pinned in `docs/upstream-sources.md`.

## Where each step runs

| Step | Runs in |
|---|---|
| Validate request | Scaffolder (usability), then CI (enforcement) |
| Generate configuration | Scaffolder |
| Submit to Git | Scaffolder (pull request) |
| Provision project, quota, RBAC, network policy | Platform ApplicationSet |
| Deploy upstream chart (via wrapper if needed) | Tenant ApplicationSet |
| CPU model serving | Tenant (InferenceService + ServingRuntime) |
| Chat interface / workbench | Tenant |
| App-to-model connectivity | Chart values + NetworkPolicy |
| Readiness | Argo CD health + readiness probes that check the model is actually serving |
| Authenticated endpoint | Route + oauth-proxy (already in the upstream workbench) |
| Return links | Scaffolder output + catalog entity |

## Tasks

1. Inspect the pinned upstream:
   - Helm chart.
   - README.
   - Dependencies.
   - Model artifacts.
   - Persistent storage.
   - Workbench configuration.
   - Version requirements.
2. Turn the documented manual deployment into the GitOps deployment above. Don't assume the upstream Helm install works unchanged under Argo CD.
3. Handle the known upstream issues (A7):
   - PreSync seed hooks that run on every sync must be idempotent.
   - Behavior of the plain init Job on configuration updates.
   - The `keinos/sqlite3:latest` image: replace it, mirror and pin it, or record an exception for approval.
   - Notebook CR namespace requirements: add them to the platform ApplicationSet.
   - Source of the modelcar image: use the configured registry (A6).
4. Use the upstream chart wherever possible. Add a wrapper chart, extra declarative resources, or sync ordering only where needed, and document why in `docs/decisions.md`.
5. Make readiness honest: Argo CD health and the Developer Hub status must not report success before the model is actually serving.
6. Make sure Developer Hub shows the application link and meaningful deployment status on the entity page, including a failed sync (D1 #10).

## Deliverables

- Wrapper chart or additional resources for llm-cpu-serving, if needed.
- Updated template, platform ApplicationSet settings, and policies.
- End-to-end test procedure (or executed test) covering D1 #1 and #10, plus every D4 MVP criterion.
- First drafts of `docs/installation.md` and `docs/user-guide.md` covering this app, marked with what's tested.

## Checkpoint

A user deploys the CPU assistant from Developer Hub with no manual deployment steps, and every D4 MVP criterion is met for this app. Whoever B3 designates runs the end-to-end test. Record the results, including failures, in `docs/test-results.md`.

**STOP** before session 5.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch with small, logical commits. Follow the Git rules in A4 and B2.
3. Report:
   - What was done.
   - Each D4 criterion: met, not met, or not tested.
   - Measured provisioning time, if a deployment ran.
   - What needs human review or action.
