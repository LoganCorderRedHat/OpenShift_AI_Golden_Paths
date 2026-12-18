# Session 6 of 10: Enterprise RAG chatbot (WP5)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

This session may need more than one sitting. If you run low on context, update the status file, commit, and report where you stopped.

## Before you start

1. Read:
   - `spec/reference.md`: A2, A3, A4, A5, A6, A7 (RAG section), D1, D4, D6.
   - `spec/environment.md`: B1, B3, B5, B6.
   - `docs/implementation-status.md`, `docs/decisions.md`, `docs/upstream-analysis.md`.
2. Confirm session 5's **Checkpoint review** says `approved`. If it doesn't, stop and ask.
3. Decision 8 (application authentication) must be approved for this app. If it isn't, stop and ask.

## Cluster access this session

Sandbox namespaces only, and only if B3 allows it. If a human runs cluster tests (B3), write exact test procedures with expected results, then stop and wait for the results.

## Goal

Second Quickstart, built on the common framework from sessions 2–5.

Upstream: https://github.com/rh-ai-quickstart/RAG at the tag pinned in `docs/upstream-sources.md`.

## Deployment modes

Support these where verified:

1. Existing enterprise model endpoint, using the session 5 model catalog. This is the default when one is available.
2. Dedicated CPU model.
3. Dedicated GPU model.

## Template inputs

- Application name.
- Owner.
- Environment.
- Approved model or model profile.
- Knowledge source.
- Storage size.
- Optional approved guardrails.

## Tasks

1. Evaluate the upstream `platform/` and `tenant/` bootstrap charts. Decide whether to adopt them, adapt them, or replace them with the session 2 framework. Find out what the platform chart's "custom plugins" are. Record the decision in `docs/decisions.md`.
2. Inspect the upstream deployment scripts, Makefile, Helm charts, and model configurations. Turn interactive installation steps into declarative configuration.
3. Deploy only the components the pinned upstream version actually needs. Candidates:
   - Model connectivity or serving.
   - Embedding model access.
   - Vector database.
   - Ingestion.
   - Backend.
   - Chat UI.
   - Persistent storage.
   - Application authentication (the UI is Streamlit; check whether it needs a proxy in front of it).
   - Route.
4. **Knowledge sources:**
   - Start with document upload.
   - Add approved S3-compatible storage or Git sources only after the basic workflow works.
   - No arbitrary external URLs or uncontrolled network access by default.
5. **Isolation:** Users can't access other teams' documents, vector databases, or secrets.
6. **GPU mode:** If GPUs are unavailable, the request must fail or wait clearly, not hang silently (D1 #7).
7. **Test data:** Use synthetic, non-sensitive documents only.
8. Build `templates/enterprise-rag/` on the same structure as the CPU template.

## Deliverables

- `templates/enterprise-rag/` and any wrapper chart or additional resources.
- Platform and policy updates.
- A synthetic test document with a known fact.
- Tests for D1 #2, #3, and #7.
- Updated `docs/installation.md` and `docs/user-guide.md`.

## Checkpoint

- The RAG chatbot deploys from Developer Hub and meets the D4 criteria.
- Functional test passes: upload the synthetic document, then ask a question that can only be answered by retrieving the known fact.
- Readiness doesn't report success before the model and app are serving.

Record the results in `docs/test-results.md`.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch with small, logical commits. Follow the Git rules in A4 and B2.
3. Report what was done, what was tested with results, and what needs human review or action.
