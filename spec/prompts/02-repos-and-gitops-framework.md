# Session 2 of 10: Repositories and GitOps framework (WP1 + WP2)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

## Before you start

1. Read:
   - `spec/reference.md`: A3, A4, A5, A6, A7, D1, D6.
   - `spec/environment.md`: B1, B2, B3, B5, B6.
   - `docs/implementation-status.md` and `docs/decisions.md`.
2. Confirm session 1's **Checkpoint review** says `approved`. If it doesn't, stop and ask.
3. Decisions 1, 2, 4, 6, 7, and 11 must be approved in `docs/decisions.md`. If any isn't, stop and ask.

## Cluster access this session

Offline by default. Create Argo CD objects or sandbox resources only if B3 allows it. Otherwise write test procedures for a human (A4).

## Goal

Set up both repositories, the configuration mechanism, upstream pinning, and offline validation tooling. Then build a working request → pull request → CI → merge → reconcile pipeline, proven with a hand-written sample request before any template exists.

## Part 1: Repositories (WP1)

1. Lay out this repository as the template repository. Suggested structure (adjust if a better one is found, and record why):

   ```
   OpenShift_AI_Golden_Paths/
   ├── README.md
   ├── catalog-info.yaml
   ├── spec/               project brief (don't modify)
   ├── templates/
   │   ├── cpu-hr-assistant/      (template.yaml, skeleton/)
   │   ├── enterprise-rag/        (template.yaml, skeleton/)
   │   └── ai-virtual-agent/      (template.yaml, skeleton/)
   ├── platform/
   │   ├── rhdh/        Developer Hub config fragments, RBAC policies
   │   ├── gitops/      ApplicationSets, AppProjects
   │   ├── rbac/
   │   ├── policies/    CI policy rules
   │   └── profiles/    size and hardware profiles
   ├── charts/          wrapper charts
   ├── config/          environment configuration, approved models, approved images
   ├── schemas/         request schema, values schemas
   ├── examples/
   ├── scripts/
   ├── tests/
   ├── docs/
   └── Makefile
   ```

2. Lay out the deployments repository. If B2 doesn't allow creating it remotely, build it locally (for example under `examples/deployments-repo/`) and list creating the remote as a manual administrator action.

   ```
   ai-golden-paths-deployments/
   ├── sandbox/<app-name>/
   ├── development/<app-name>/
   ├── production/<app-name>/
   ├── CODEOWNERS
   └── CI pipeline definition
   ```

   Each application directory contains:
   - `request.yaml`: validated against the schema; includes owner and `requestedBy`.
   - Allowlisted Helm values.
   - `catalog-info.yaml`.

3. Build the configuration mechanism. No environment-specific values hardcoded in templates. It covers:
   - Cluster names and API endpoints.
   - Application base domain.
   - Git provider and organization.
   - GitOps repositories.
   - Storage classes.
   - Hardware profiles.
   - Approved models.
   - Shared model endpoints.
   - Container registries.
   - Approved image sources.
   - Connected vs disconnected mode.

4. Pin upstream versions:
   - Use tags where they exist (RAG, ai-virtual-agent) and commit SHAs otherwise (llm-cpu-serving).
   - Mirror or vendor the pinned upstream charts into the B6 upstream mirror location, following decision 7. ApplicationSets reference only that location.

5. Write `docs/upstream-sources.md`. For each upstream, record:
   - Source.
   - Pinned version.
   - License.
   - Dependencies.
   - Local modifications.
   - Update procedure.

6. Add Makefile targets for offline validation:
   - YAML lint.
   - Template schema validation.
   - Helm lint and render.
   - Kubernetes schema validation.
   - Secret scanning.
   - Policy checks.

   `make validate` runs them all.

## Part 2: GitOps framework (WP2)

1. **Platform ApplicationSet** (administrator-controlled). It's generated from `request.yaml` files and creates:
   - The namespace, with ownership labels.
   - ResourceQuota and LimitRange from the selected size profile.
   - RoleBindings for the owner group.
   - Deny-by-default NetworkPolicies with required allows.
   - Any OpenShift AI namespace settings the apps need.

   It runs before tenant workloads (sync waves, or a separate Application that the tenant depends on).

2. **Tenant ApplicationSet** (administrator-controlled):
   - Deploys workloads into the tenant namespace.
   - Uses a namespace-scoped AppProject.
   - Sources are limited to the mirrored chart location.
   - Passes only allowlisted request fields to charts.

3. **Pull-request flow:**
   - Every change goes through a pull request. Direct pushes to `main` are blocked for everyone.
   - Sandbox: auto-merge after the required CI checks pass, when the administrator has enabled it.
   - Production: CODEOWNERS approval on `production/` plus passing CI.
   - Development: per decision 11.

4. **CI validation in the deployments repository:**
   - Request schema.
   - Allowlisted values only.
   - Helm render of the resulting manifests.
   - Policy checks on rendered manifests: image sources, no privileged settings, no cluster-scoped resources in tenant output.
   - Ownership: `requestedBy` belongs to the owner group.
   - Duplicate application name.
   - Size and quota limits per environment.

5. **Lifecycle support in GitOps:**
   - Create.
   - Update.
   - Drift reconciliation (self-heal).
   - Rollback (revert the commit).
   - Removal (delete the directory, and the resources are pruned).
   - Explicit data retention: PVCs and other persistent data survive removal unless deletion is explicitly requested and authorized. Use the retention options of the installed GitOps version and verify them in docs.
   - Never delete persistent data automatically on update or removal.

## Deliverables

- Template repository layout, configuration mechanism, schemas, Makefile.
- Deployments repository layout with CI pipeline and CODEOWNERS.
- Platform and tenant ApplicationSets and AppProjects.
- `docs/upstream-sources.md`.
- A sample request in `sandbox/` plus deliberately invalid sample requests.
- Updated `docs/decisions.md` for anything decided this session.

## Checkpoint

- `make validate` passes.
- The valid sample request passes CI and renders correctly offline.
- Invalid requests fail CI: a bad name, a wrong owner, an unapproved image, a duplicate name, and an oversize request (D1 #4, #5, #6, #8 at the CI level).
- If B3 allows it, the valid request reconciles in the sandbox cluster. Otherwise, test procedures for a human are written.

Record the results in `docs/test-results.md`.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch with small, logical commits. Follow the Git rules in A4 and B2.
3. Report what was done, what was tested with results, and what needs human review or action.
