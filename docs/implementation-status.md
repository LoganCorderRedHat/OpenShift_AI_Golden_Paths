# Implementation status

One block per session, using the template in `spec/reference.md` D6. The agent fills in everything except **Checkpoint review**; a human sets that to `approved` after reviewing. The next session doesn't start until it says `approved`.

## Session 1: Discovery and decisions (WP0)

**Status:** complete

**Session date:** 2026-12-18

**Completed work:**
- Read-only discovery of the target cluster (RHDP sandbox, OpenShift 4.22.25 on AWS), before and after an administrator installed GitOps 1.23.0, Developer Hub 2.1.0, and OpenShift AI 3.6.0.
- Upstream analysis of llm-cpu-serving, RAG, and ai-virtual-agent at pinned versions, rendered with Helm; review of `aiquickstarttemplates`.
- Product docs and source research: versions, support levels, capabilities.
- Ran the existing upstream templates against a local Developer Hub 2.1.0; built a reusable dry-run test harness (the user asked for runnable tests).
- Drafted 18 decisions with recommendations.

**Files created or changed:**
- `docs/environment-discovery.md`
- `docs/compatibility-matrix.md`
- `docs/upstream-analysis.md`
- `docs/decisions.md`
- `docs/implementation-status.md`
- `tests/rhdh-dry-run/` (`dry-run.sh`, `list-actions.sh`, `check-upstream-templates.sh`, cases, README)

**Decisions made:** see `docs/decisions.md`. The user chose OpenShift AI 3.6.0 (decision 15) and OpenShift GitOps 1.23.0 (decision 16), accepted every other recommendation (decisions 1–14, 17, 18), and set the project goal: a demo for Red Hat leadership, not a production build (decision 19).

**Tests executed:**

| Test | Where | Result |
|---|---|---|
| Harness control template (`cases/control`) | Local RHDH 2.1.0 (rhdh-local, community build) | Pass |
| Harness negative control (expect an error that doesn't happen) | Local RHDH 2.1.0 | Correctly fails |
| Upstream `aiquickstarttemplates` llm-cpu-serving, enterprise-rag-chatbot, ai-virtual-agent | Local RHDH 2.1.0 | All three rejected before any step runs: `fetch:template` requires `url`; `content` not allowed. Matches the source analysis |
| Action availability check (`list-actions.sh --check`) | Local RHDH 2.1.0 | Pass (30 actions registered with rhdh-local defaults) |
| Helm lint and render of the three Quickstart charts (default and variant values) | Offline | Lint passes (INFO: icon missing) for all three; rendered manifests analyzed in `docs/upstream-analysis.md` |
| CRD presence for the charts on OpenShift AI 3.6.0 | Target cluster (read-only) | All present except `llamastack.io` LlamaStackDistribution |

**Test results:** as above. Nothing was deployed to the cluster.

**Outstanding issues:**
- **CPU Quickstart's Gen AI Playground** can't install on OpenShift AI 3.6 (no `LlamaStackDistribution` CRD). Decision 12.
- **vLLM CPU on AMD nodes** is untested, and the x86 runtime is Tech Preview. Decision 17.
- **The cluster's Developer Hub has no sign-in configured**, so its registered actions couldn't be listed.
- **Security gaps in all three Quickstarts** (unauthenticated UIs or model endpoints, static credentials). The virtual agent's backend lacks server-side authorization. Decisions 8 and 9; session 9 audits.
- **`spec/reference.md` A7 has three inaccuracies,** corrected in `docs/upstream-analysis.md` ("Corrections"). The spec wasn't edited, per the standing rules.
- **The repository is public.** Cluster identifiers go in the untracked `spec/environment.local.md` (decision 18; `.gitignore` added).
- **`trainer` in the DataScienceCluster** stays not-ready. Not needed; set it to `Removed` if a clean Ready status is wanted.
- **Proposed demo-first session order** (decision 19) isn't reflected in `spec/README.md` yet; the spec changes only with the user's go-ahead.

**Required manual administrator actions:**

Before session 2:
1. Provide B2 details: which GitHub account or organization hosts the deployments repo, and whether the agent may create it and push to feature branches. Put identifiers in `spec/environment.local.md`.

During session 2, when its cluster work starts:

2. Install External Secrets Operator for Red Hat OpenShift (`openshift-external-secrets-operator`, `stable-v1`, 1.3.0) (decision 2).
3. Create a GitHub App for Developer Hub, installed only on the private deployments repo (decision 1). To show the production approval step in the demo, a second GitHub user is needed as the CODEOWNERS approver; GitHub doesn't let authors approve their own pull requests.
4. Apply, or authorize the agent to apply, the Argo CD controller ClusterRole and the `default` AppProject lockdown that session 2 produces (decision 4).

Before session 3:

5. Create a Keycloak client for Developer Hub and test team groups and users in the `sso` realm (decision 13).

**Next steps:**
- Session 2 (`spec/prompts/02-repos-and-gitops-framework.md`). Decisions 1, 2, 4, 6, 7, and 11 are approved, so it can start. The offline parts (repo layout, schemas, CI, ApplicationSets) need only item 1 above.

**Checkpoint review:** approved (user, 2026-12-18, in chat: accepted all recommendations in `docs/decisions.md`)

## Session 2: Repositories and GitOps framework (WP1 + WP2)

**Status:** complete offline. The cluster reconcile test isn't run yet: the user stopped the apply.

**Session date:** 2026-12-18

**Completed work:**
- **Template repository layout:** `config/`, `schemas/`, `charts/`, `platform/`, `scripts/`, `tests/`, `examples/`, Makefile.
- **Configuration mechanism:** `config/platform.yaml` (platform defaults and the Quickstart catalog), site files (examples in `config/sites/`; the real one in the deployments repo), `platform/profiles/sizes.yaml`. All have JSON schemas.
- **Upstream pinning:** all three upstream charts and 13 subchart archives vendored and verified (`charts/vendor/`, `docs/upstream-sources.md`).
- **Platform charts:** `platform/tenant-baseline` (namespace, quota, LimitRange, owner RoleBinding, deny-by-default NetworkPolicies) and `charts/smoke-test` (pipeline check with a retained PVC).
- **GitOps bootstrap** (`platform/gitops`): AppProjects `agp-platform` and `agp-tenants`, the platform and tenant ApplicationSets, and the `default` lockdown.
- **Deployments-repository CI** (`scripts/agp`): schema, allowlisted values, ownership and identity, duplicates, sizes and limits, Helm render, manifest policy, kubeconform. It's a reusable GitHub workflow pinned by SHA, with an auto-merge job.
- **Deployments repository** `ai-golden-paths-deployments`: created, made public (decision 21), branch protection on. Layout PR #1 open with passing CI. Sample-request branch pushed.
- **Tests:** 30 CI cases, the ApplicationSet contract test using Argo CD v3.6.7's own renderer, unit tests.

**Files created or changed:** `config/`, `schemas/`, `charts/`, `platform/`, `scripts/`, `tests/ci`, `tests/gitops`, `tests/unit`, `examples/`, `catalog-info.yaml`, `Makefile`, `.github/workflows/`, `.yamllint`, `.gitleaks.toml`; docs: `decisions.md` (20–32), `upstream-sources.md`, `test-results.md`, `test-procedures/session-02-gitops.md`, `productization-roadmap.md`, a correction in `environment-discovery.md`.

**Decisions made:** `docs/decisions.md` 20–32. Notable ones:
- #20 corrects session 1: the default Argo CD controller already has cluster-wide write access.
- #21: the user made the deployments repo public so branch protection works on GitHub Free.

**Tests executed:** see `docs/test-results.md`, session 2.

**Test results:**

| Test | Result |
|---|---|
| `make validate` | Pass |
| CI test cases | 30/30 as expected |
| ApplicationSet contract test | Pass |
| Direct push to `main` | Rejected |
| PR #1 CI in GitHub Actions | Pass |
| Server-side dry run of the bootstrap | Pass |
| Cluster apply and reconcile | Not run (stopped by the user) |

**Outstanding issues:**
- **Cluster reconcile, drift, update, rollback, and removal are untested.** The procedure is written.
- **Ordering between platform and tenant Applications** relies on retry timing (decision 26).
- **ESO support caveats** (decision 32).

**Required manual administrator actions:**
1. Merge deployments PR #1. Auto mode blocked the agent from merging.
2. When ready, run `docs/test-procedures/session-02-gitops.md` (bootstrap apply plus the sample request).
3. Install ESO before secrets are needed (decision 2; not needed for the CPU slice).

**Next steps:** session 3, the Developer Hub template for the CPU HR assistant. The user asked for a working vertical slice over the full product.

**Checkpoint review:** pending. The user directed the agent in chat (2026-12-18) to wrap up session 2 and start the Developer Hub template.
