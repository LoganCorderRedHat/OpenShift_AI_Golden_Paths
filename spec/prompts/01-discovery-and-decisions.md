# Session 1 of 10: Discovery and decisions (WP0)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

## Before you start

1. Read:
   - `spec/reference.md`: all of Part A (A1–A7) and D6.
   - `spec/environment.md`: B1, B3, B4, B5, B6.
   - `docs/implementation-status.md` and `docs/decisions.md`, if they exist.
2. This is the first session, so there's no previous checkpoint to confirm.
3. If B1 lists no cluster, do the upstream analysis offline and mark every cluster discovery item as outstanding.

## Cluster access this session

Read-only only, and only if B3 allows read-only discovery. Don't create, change, or delete anything on the cluster.

## Goal

Establish verified facts and produce a decisions document. Write documentation only. No implementation code.

## Tasks

1. Using read-only commands, determine:
   - OpenShift, OpenShift AI, Developer Hub, and GitOps versions.
   - Installed operators.
   - Available CRDs.
   - Storage classes.
   - CPU and memory capacity.
   - GPU resources and types.
   - Hardware profiles.
   - Existing model endpoints.
   - Authentication providers.
   - Git integrations.
   - Argo CD instances and their permissions.
   - Secrets management.
   - Container registries.
   - Connected or disconnected status.
2. List the scaffolder actions registered in the running Developer Hub, via the API (B4) or output a human pastes. Confirm the pull-request publish action for the B2 Git provider exists.
3. Confirm which catalog discovery providers and frontend plugins are installed (Argo CD, Kubernetes/Topology, TechDocs).
4. For the installed OpenShift AI version, determine what's available and at what support level:
   - Hardware profiles.
   - Models-as-a-Service.
   - Llama Stack.
   - Model serving runtimes.
   - Token-authenticated model endpoints.
5. Re-verify the A7 upstream findings, then analyze each Quickstart (llm-cpu-serving, RAG, ai-virtual-agent) at its pinned version:
   - Chart structure.
   - Helm hooks.
   - Cluster-scoped resources.
   - Required CRDs and operators.
   - Images and digests.
   - Runtime downloads.
   - Application authentication.
   - Required vs installed product versions.
   - Behavior under Argo CD.
6. Review `aiquickstarttemplates` and the RAG `platform/` and `tenant/` charts for reusable patterns.

## Deliverables

- `docs/environment-discovery.md`
- `docs/compatibility-matrix.md`: verified versions, doc sources, support levels.
- `docs/upstream-analysis.md`
- `docs/decisions.md`: each open decision with options, trade-offs, and a recommendation.
- `docs/implementation-status.md`: created from the D6 template, with a block for this session.

## Decisions to bring to review

1. Git provider, CI system, and how auto-merge and CODEOWNERS approval will be enforced.
2. Secrets mechanism.
3. How shared model credentials reach tenant namespaces. Options, in order:
   1. Models-as-a-Service, if available and appropriate in the installed OpenShift AI version.
   2. Token-authenticated model endpoints, if access can be granted to a tenant service account through RBAC.
   3. Per-tenant secrets delivered by the secrets mechanism.
4. Argo CD instance: shared `openshift-gitops` or a dedicated instance, and the resulting AppProject design.
5. Catalog discovery mechanism for the deployments repository.
6. For each Quickstart: use the upstream chart directly or through a wrapper chart.
7. How upstream sources are mirrored and vendored at pinned versions.
8. Application authentication approach for each Quickstart.
9. Which upstream images need replacement or a security exception.
10. Whether to ask the `aiquickstarttemplates` maintainers for a license.
11. Approval behavior for the development environment (default: like sandbox).

## Checkpoint

**STOP.** A human reviews and approves `docs/decisions.md`. Session 2 doesn't start until this session's **Checkpoint review** says `approved`.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch. Follow the Git rules in A4 and B2.
3. Report:
   - What was done.
   - Which discovery items are verified and which are outstanding.
   - The decisions that need a human answer, with your recommendation for each.
