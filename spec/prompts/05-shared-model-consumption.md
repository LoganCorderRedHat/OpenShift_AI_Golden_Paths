# Session 5 of 10: Shared model consumption (WP7)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

This session comes before the RAG chatbot because RAG's default mode uses a shared model endpoint, which depends on the credential approach settled here.

## Before you start

1. Read:
   - `spec/reference.md`: A3, A4, A5, A6, D1, D6.
   - `spec/environment.md`: B1, B3, B5, B6.
   - `docs/implementation-status.md`, `docs/decisions.md`, `docs/environment-discovery.md` (Models-as-a-Service and token authentication findings).
2. Confirm session 4's **Checkpoint review** says `approved`. If it doesn't, stop and ask.
3. Decision 3 (shared model credentials) must be approved. If it isn't, stop and ask.

## Cluster access this session

Sandbox namespaces only, and only if B3 allows it. Don't create or change shared model deployments unless B3 explicitly allows it. Otherwise write test procedures for a human (A4).

## Goal

Applications use shared, approved model endpoints instead of each running its own model.

## Tasks

1. Create a central approved-model catalog in `config/`. Each entry has:
   - Display name.
   - Internal model identifier.
   - Endpoint.
   - Authentication reference (never the credential itself).
   - Supported use cases.
   - Resource requirements.
   - License.
   - Availability status.
2. Show friendly model names in templates, not raw inference URLs.
3. Implement the credential approach from decision 3. The options, in order of preference:
   1. **Models-as-a-Service**, if available and appropriate in the installed OpenShift AI version. Evaluate access control, API key management, token quotas, usage tracking, and tenant isolation.
   2. **Token-authenticated model endpoints**, if access can be granted to the tenant's service account through RBAC, so no secret has to be copied.
   3. **Per-tenant secrets** delivered by the approved secrets mechanism and provisioned by the platform ApplicationSet.
4. Implement only features that are available and supported in the target version. If Models-as-a-Service isn't available, use an approved authenticated endpoint.
5. Add a "use shared model" option to the CPU HR assistant template if upstream supports pointing the app at an external endpoint. If it doesn't, record that.
6. Make missing or invalid credentials fail clearly, both in Argo CD health and in the application (D1 #9).

## Deliverables

- `config/` approved-model catalog and its schema.
- Platform and template changes for the credential approach.
- Tests for D1 #3 (deployment using an existing endpoint) and #9 (missing or invalid credentials).
- Updated `docs/decisions.md`.

## Checkpoint

- Two apps owned by different teams use the same model endpoint.
- Each app's credentials work only for its own namespace.
- No reusable credential appears in Git, template parameters, task logs, or catalog metadata.

Record the results in `docs/test-results.md`.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch. Follow the Git rules in A4 and B2.
3. Report what was done, what was tested with results, and what needs human review or action.
