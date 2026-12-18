# Decisions

Each entry: status, options, recommendation, and evidence. Session 1 (WP0) opened these on 2026-12-18.

**Status values:** `needs decision` (a human must choose) · `recommended` (a default the agent will use unless overruled) · `decided` (settled, with who decided).

Evidence references:
- `discovery`: `docs/environment-discovery.md`
- `upstream`: `docs/upstream-analysis.md`
- `compat`: `docs/compatibility-matrix.md`

## Summary

On 2026-12-18 the user accepted every recommendation and set the project goal: **a demo to pitch the concept to Red Hat leadership, not a production build** (decision 19). Read each recommendation in that light: the trust model has to be real enough to be credible in the demo, while full hardening is documented as productization work.

| # | Decision | Status | Recommendation |
|---|---|---|---|
| 1 | Git provider, CI, merge controls | decided | GitHub + GitHub Actions + GitHub App; branch protection, CODEOWNERS, auto-merge |
| 2 | Secrets mechanism | decided | External Secrets Operator for Red Hat OpenShift 1.3; in-cluster backend for the sandbox |
| 3 | Shared model credentials | decided | Token-authenticated InferenceService + RBAC; no Models-as-a-Service for now |
| 4 | Argo CD instance and AppProjects | decided | Shared `openshift-gitops`, two AppProjects, one narrow extra ClusterRole |
| 5 | Catalog discovery | decided | GitHub discovery provider with a glob over the deployments repo |
| 6 | Packaging per Quickstart | decided | Vendored and patched charts for all three |
| 7 | Upstream mirroring | decided | Vendor charts into this repo at pinned versions; pin images by digest |
| 8 | Application authentication | decided | Namespace-scoped access checks in front of every UI |
| 9 | Images needing replacement or exception | decided | Allowlist plus a short exception list (see table) |
| 10 | aiquickstarttemplates license | decided | Don't copy code; write our own templates |
| 11 | Development environment approval | decided | Same as sandbox |
| 12 | CPU Quickstart Gen AI Playground on 3.6 | decided | Drop it from the MVP |
| 13 | Developer Hub instance and plugins | decided | Dedicated GitOps-managed instance, Keycloak sign-in |
| 14 | Deployment status in Developer Hub | decided | Kubernetes + Topology (GA); Argo CD plugin optional (community) |
| 15 | OpenShift AI version | decided (user) | 3.6.0 |
| 16 | OpenShift GitOps version | decided (user) | 1.23.0 |
| 17 | vLLM CPU on AMD nodes | decided | Test early in session 4; fall back to a smaller model or tuned settings; Intel nodes only with sign-off |
| 18 | Public repository hygiene | decided | Repo stays public; identifiers in untracked `spec/environment.local.md` |
| 19 | Project goal and scope | decided (user) | Demo / proof of concept for Red Hat leadership; demo-first session plan |

---

## 1. Git provider, CI system, and merge controls

**Status:** decided (user, 2026-12-18): recommendation accepted

**Options:**

| Option | For | Against |
|---|---|---|
| **GitHub + GitHub Actions** | `publish:github:pull-request` is GA in RHDH 2.1. The GitHub discovery provider accepts glob paths, so one provider can find every app in the deployments repo. Branch protection, CODEOWNERS, and auto-merge are native. This repo is already on GitHub | SaaS dependency; Actions runners need egress for disconnected use |
| GitLab + GitLab CI | Common in disconnected/government sites | `publish:gitlab:merge-request` is only Tech Preview in RHDH 2.1. The GitLab discovery provider has no glob: one file name per project, or `useSearch` (needs GitLab Premium) |
| Gitea + Tekton | Fully in-cluster | Not a supported RHDH publish target; most custom work |

**Recommendation:** GitHub.
- Developer Hub authenticates with a **GitHub App** installed only on the deployments repository, with permission to open pull requests. Branch protection blocks it from pushing to `main`.
- CI runs in **GitHub Actions** in the deployments repo.
- Merge controls:
  - Require pull requests and passing status checks on `main` for everyone (admins included).
  - Require **CODEOWNERS** review; `production/` lists the approvers, while `sandbox/` and `development/` have no owners.
  - Enable **auto-merge** so sandbox PRs merge once checks pass.
- The **deployments repository should be private.** It holds team names and app inventory.

**Evidence:** compat (RHDH capability table, Q9, Q10).

**Needs from you:** GitHub organization, and whether you can create a GitHub App and private repos there (B2).

---

## 2. Secrets mechanism

**Status:** decided (user, 2026-12-18): recommendation accepted

**Background:**
- No secrets operator is installed (discovery).
- External Secrets Operator for Red Hat OpenShift has been **GA since 1.0.0**. Version **1.3.0** supports OpenShift 4.20–5.0 and is in this cluster's catalog (`openshift-external-secrets-operator`, `stable-v1`).
- Sealed Secrets has no Red Hat support statement (compat Q19).

**Options for the backend:**

| Option | For | Against |
|---|---|---|
| **ESO + in-cluster Kubernetes provider** (source Secrets in a locked-down platform namespace) | No external service, no cloud cost; works disconnected | Source Secrets still live in the cluster; Red Hat support for this provider in their ESO build is unverified |
| ESO + AWS Secrets Manager | Managed, auditable | **New cloud cost** (needs authorization); depends on the sandbox account's IAM |
| ESO + HashiCorp Vault | Common enterprise choice | Vault isn't installed; more to operate |

**ESO generators:** ESO can also generate per-tenant random passwords, which would replace upstream's static defaults (`rag_password`, `s4admin/s4secret`). Whether Red Hat's build supports generators is unverified; check in session 2.

**Recommendation:** ESO for Red Hat OpenShift 1.3.0 with the in-cluster Kubernetes provider for the sandbox. Keep the template and platform design backend-agnostic so production sites can point `ClusterSecretStore` at Vault or AWS Secrets Manager.

**Admin action:** install ESO (operator install is prohibited for agents).

---

## 3. Shared model credentials

**Status:** decided (user, 2026-12-18): recommendation accepted

**Background:**
- **Models-as-a-Service is GA in 3.6, but impractical here:**
  - Its backends are only `LLMInferenceService` (llm-d) or `ExternalModel` (TP). Plain `InferenceService` isn't a supported backend.
  - It needs Red Hat Connectivity Link 1.5+ (available here on `stable-1.5`), Gateway API, and PostgreSQL.
  - llm-d is GPU-oriented, and this cluster has no GPUs.
- **Token auth on a 3.x InferenceService** uses a kube-rbac-proxy sidecar. It authenticates the bearer token (TokenReview), then checks `get` on `inferenceservices/<name>` in the model's namespace (SubjectAccessReview). No Authorino. Derived from source, not yet tested (compat Q6).

**Options, in brief order:**

| Option | For | Against |
|---|---|---|
| Models-as-a-Service | Product feature: API keys, quotas, usage | See above; revisit with GPUs or when `InferenceService` backends are supported |
| **Token-authenticated InferenceService + RBAC** | No secret copying across namespaces; revocable per tenant; works on CPU | Untested; no quotas or usage tracking |
| Per-tenant API key Secrets via ESO | Simple for apps | Keys must be minted and rotated somewhere |

**Recommendation:** token-authenticated InferenceService + RBAC. For each tenant, the platform ApplicationSet creates:
- a ServiceAccount in the tenant namespace;
- a long-lived ServiceAccount token Secret in the tenant namespace (apps like Llama Stack read a static token at startup, so short-lived projected tokens would expire under them);
- a RoleBinding **in the model's namespace** granting `get` on that one InferenceService to the tenant's ServiceAccount;
- a NetworkPolicy allowing the tenant namespace to reach the model.

Session 5 tests it. If it fails, fall back to per-tenant keys.

---

## 4. Argo CD instance and AppProjects

**Status:** decided (user, 2026-12-18): recommendation accepted

**Background:**
- GitOps 1.23.0 (Argo CD 3.6.7) created the default `openshift-gitops` instance.
- Its controller has cluster-wide **read-only** access (`*/*: get, list, watch`). It gets write access only in namespaces labeled `argocd.argoproj.io/managed-by`.
- Only the `default` AppProject exists, and `default` is fully permissive.
- Creating a namespace makes Argo CD check `Namespace` against the AppProject's `clusterResourceWhitelist`. Since Argo CD 3.3, that whitelist can restrict by name (compat Q16, Q17).

**Recommendation:**
- **One instance:** the shared `openshift-gitops`. ApplicationSets stay in `openshift-gitops` (not "any namespace"), with `goTemplate: true` and a hardcoded `spec.project`.
- **AppProject `agp-platform`** (platform ApplicationSet):
  - Source: this repository only.
  - Destination: namespaces matching the tenant prefix.
  - Cluster-scoped: `Namespace` restricted by name to the prefix; the virtual agent's `ClusterRoleBinding` to `system:auth-delegator` restricted by name.
  - Namespaced: ResourceQuota, LimitRange, RoleBinding, NetworkPolicy, ServiceAccount, Secret (SA token), ExternalSecret.
- **AppProject `agp-tenants`** (tenant ApplicationSet):
  - Sources: the vendored charts in this repository only.
  - Destinations: the tenant's own namespace.
  - No cluster-scoped resources.
  - Deny ResourceQuota, LimitRange, and NetworkPolicy, so tenants can't loosen the platform's limits.
- **Extra RBAC:** one narrow ClusterRole for the controller covering namespace create/patch (limited by the AppProject name rule) and binding `system:auth-delegator`.
- **Lock down `default`:** no sources or destinations.

**Admin action:** apply the ClusterRole and lock down `default` (cluster-wide RBAC change, needs authorization).

---

## 5. Catalog discovery

**Status:** decided (user, 2026-12-18): recommendation accepted

Use the **GitHub discovery provider** (`catalog-backend-module-github`, GA, disabled by default in RHDH 2.1). Point it at the deployments repository's default branch with `catalogPath: /**/catalog-info.yaml`. Entities appear once the pull request merges, which matches A2.

Users and groups: a catalog org provider must ingest them so `${{ user.ref }}` resolves to a catalog User and ownership checks work. Keycloak already backs cluster sign-in, so use RHDH's Keycloak org provider. Its support level isn't yet verified (session 3).

Depends on decision 1.

---

## 6. Packaging per Quickstart

**Status:** decided (user, 2026-12-18): recommendation accepted

| Quickstart | Packaging | Why (upstream) |
|---|---|---|
| llm-cpu-serving | **Vendored, patched copy** of `helm/` (13 small templates) | Not published to a Helm repo. Values can't remove hook annotations or hardcoded images. Needs fixes for: non-idempotent seed Job; Job deadlines and resources; static API key; `keinos/sqlite3:latest`; sync waves |
| RAG | **Wrapper chart** vendoring `rag` 0.2.47 and its 6 subchart archives, with post-render patches | Chart and subcharts unpublished as a set. Needs: sync waves; ingestion Jobs as PostSync hooks or disabled; `llm-service.secret.enabled: false`; external Secrets; auth proxy for the UI |
| ai-virtual-agent | **Wrapper chart** vendoring the umbrella chart and subcharts, with post-render patches | Needs: `releaseName: ai-virtual-agent`; installer-only values; external Secrets; oauth-proxy SAR; disabling runtime MCP registration and the LangGraph runner (decision 8) |

---

## 7. Upstream mirroring

**Status:** decided (user, 2026-12-18): recommendation accepted

- Vendor each pinned chart (with its subchart archives and upstream LICENSE) into `charts/vendor/<name>/<version>/` in this repository. Record source, pin, and local patches in `docs/upstream-sources.md`.
- ApplicationSets reference only this repository.
- Pin every image by digest in values or patches.
- Model artifacts: modelcar OCI images for the CPU Quickstart; registry location configurable for disconnected sites (WP9).

Alternative: publish wrapper charts to an OCI registry (for example Quay). Worth doing later for disconnected sites; unnecessary for the MVP.

---

## 8. Application authentication

**Status:** decided (user, 2026-12-18): recommendation accepted

Rule: every user-facing endpoint requires an OpenShift login **and** access to the tenant namespace, which the owner group's RoleBinding grants.

| App | Upstream | Plan |
|---|---|---|
| CPU assistant (AnythingLLM workbench) | 3.x injects kube-rbac-proxy (`inject-auth`), checking `get notebooks/<name>` | Use as-is. The namespace RoleBinding controls access. Lock pod ports 8888/3001 with NetworkPolicy so they can't bypass the proxy |
| RAG (Streamlit) | **No authentication** | Add an auth proxy (oauth-proxy or kube-rbac-proxy) in front of the UI with a namespace access check |
| Virtual agent | oauth-proxy **without** an access check, so any cluster user gets in | Patch oauth-proxy with `--openshift-sar` scoped to the namespace. NetworkPolicy blocks backend port 8000 (it trusts identity headers). Disable runtime MCP and provider registration and the LangGraph runner, or record an exception (they let users read backend secrets and reach arbitrary URLs) |
| Model endpoints | Auth disabled in all three | Enable token auth (decision 3) |

---

## 9. Images needing replacement or exception

**Status:** decided (user, 2026-12-18): recommendation accepted

**Proposed allowlist:** `registry.redhat.io/*`, `registry.access.redhat.com/*`, and the Quickstart organizations' own images `quay.io/rh-ai-quickstart/*` and `quay.io/rh-aiservices-bu/*`. The last two are community images and need a recorded exception.

| Image | Used by | Proposal |
|---|---|---|
| `keinos/sqlite3:latest` (Docker Hub, hardcoded) | CPU workbench sidecar | **Replace** with a Red Hat UBI-based image that has sqlite, or move the key insert into the AnythingLLM container. Must be patched anyway (static API key) |
| `quay.io/curl/curl` (untagged, hardcoded) | CPU seed Job | **Replace** with `registry.access.redhat.com/ubi9/ubi-minimal` (has curl), pinned by digest |
| `docker.io/pgvector/pgvector:pg17` | RAG, virtual agent | **Exception**, pinned by digest, or a Red Hat PostgreSQL image with pgvector if one qualifies (evaluate) |
| `ogxai/distribution-starter:0.6.1` (Docker Hub) | RAG, virtual agent (Llama Stack server) | **Exception**, pinned by digest. Evaluate the OpenShift AI 3.6 OGX image instead (OGX is GA in 3.6) |
| `quay.io/rh-ai-quickstart/*`, `quay.io/rh-aiservices-bu/*` | All three apps | **Exception** (community Quickstart images), pinned by digest |
| `mcp-*:latest` | Virtual agent | Pin to the release tag (`:1.1.19`) or digest |

---

## 10. aiquickstarttemplates license

**Status:** decided (user, 2026-12-18): recommendation accepted

Don't copy code from `redhat-developer/aiquickstarttemplates`. It has no license, and its templates don't run on RHDH 2.1 anyway (upstream: dry-run results). Write new templates, using its parameter ideas as reference only. Asking the maintainers for a license is optional and outward-facing, so it's your call.

---

## 11. Development environment approval

**Status:** decided (user, 2026-12-18): recommendation accepted

`development/` behaves like `sandbox/`: auto-merge once CI passes, no CODEOWNERS approval. Configurable per environment.

---

## 12. CPU Quickstart Gen AI Playground on OpenShift AI 3.6

**Status:** decided (user, 2026-12-18): recommendation accepted

**Background:**
- The chart's Playground (`playground.yaml`) creates a `llamastack.io/v1alpha1 LlamaStackDistribution`.
- **That CRD isn't installed on 3.6.0.** Only `ogxservers.ogx.io/v1beta1` exists, and the deprecated `llamastackoperator` component is `Removed` (discovery).
- The Playground's seed Job also depends on a User-kind `admin` RoleBinding, which GitOps-created namespaces won't have.

**Options:**

| Option | For | Against |
|---|---|---|
| **Drop the Playground for the MVP** | Removes the LSD, the `rag-seed` Job and its hooks, and the RoleBinding hack. The AnythingLLM workbench is the main HR assistant UI | Loses the second front end |
| Port to `OGXServer` | Uses the GA 3.6 API | New, untested work; Playground also needs a dashboard feature flag |
| Re-enable the deprecated `llamastackoperator` | No chart change | Deprecated; DataScienceCluster change; unclear it would install the legacy CRD |

**Recommendation:** drop it for the MVP. Revisit with `OGXServer` after session 4.

---

## 13. Developer Hub instance and plugins

**Status:** decided (user, 2026-12-18): recommendation accepted

**Background:**
- RHDH 2.1.0 is installed with an operator-created `Backstage` CR named `example` in `rhdh-operator`.
- It has **no sign-in provider** (auth providers empty), a local Postgres, and the AI assistant sidecar enabled.
- The GitHub publish module, GitHub discovery, Kubernetes, Topology, and RBAC frontend are **GA but disabled by default** (compat).

**Recommendation:**
- Create a dedicated `Backstage` CR (for example `developer-hub` in its own namespace), managed from `platform/rhdh/` through GitOps. Leave or remove `example` at your discretion.
- Sign-in: OIDC against the existing Keycloak realm, with a resolver that maps to catalog Users.
- Enable these plugins:
  - `scaffolder-backend-module-github`;
  - GitHub discovery;
  - Keycloak org provider;
  - Kubernetes;
  - Topology;
  - RBAC (`permission.enabled: true`).
- RBAC policy:
  - Only platform admins can register entities.
  - Templates load only from this repository's location.
  - Template visibility is controlled by `catalog.entity.read` conditions (compat Q12).
- Disable the AI assistant unless you want to configure an LLM for it.

**Admin action:** Keycloak client for Developer Hub, the GitHub App (decision 1), and applying the configuration (Developer Hub config changes need B3 authorization).

---

## 14. Deployment status in Developer Hub

**Status:** decided (user, 2026-12-18): recommendation accepted

- **Baseline (supported):** Kubernetes (frontend GA in RHDH 2.1) and Topology (GA) show workloads and pod status on each app's catalog page.
- **Optional:** the Argo CD plugin shows sync status, but it's **Community Support** (not Red Hat supported) in RHDH 1.10 and 2.1. Include it only if a community plugin is acceptable; record it in `docs/supportability.md` either way.

A2 says progress appears "through the Argo CD and Kubernetes/Topology plugins". If the Argo CD plugin is excluded, sync status is visible only in the Argo CD UI.

---

## 15. OpenShift AI version

**Status:** decided (user, 2026-12-18): **3.6.0** on `stable-3.x`.

**Context:**
- The agent first recommended 3.4.6 because it was the only version a Quickstart was tested on. That was wrong: **3.4 reached end of life on 2026-11-16.**
- The supported choices were 3.5 EUS and 3.6.
- 3.6 (GA 2026-12-16, full support to 2027-09-17) is newer than any Quickstart was tested on. Known consequences are decision 12 and the TP status of the x86 vLLM CPU runtime ("vLLM CPU (x86) ServingRuntime for KServe - Tech Preview", confirmed on the cluster).
- OGX (formerly Llama Stack) is GA in 3.6.

---

## 16. OpenShift GitOps version

**Status:** decided (user, 2026-12-18): **1.23.0** on `latest`, with Argo CD v3.6.7.

**Context:** the public docs only cover up to 1.22 (Argo CD 3.5.x), but the 1.23.0 CSV in `redhat-operators` is marked `maturity: GA` (created 2026-12-11). Every capability the design relies on predates Argo CD 3.4:
- name-restricted cluster resources in AppProjects (3.3+);
- Application-level `Delete=false` / `Prune=false` (3.4+);
- `templatePatch`;
- `managedNamespaceMetadata`.

---

## 17. vLLM CPU on AMD nodes

**Status:** decided (user, 2026-12-18): recommendation accepted

**Background:**
- The CPU Quickstart's README says the vLLM CPU runtime targets Intel x86, with AVX-512 preferred.
- This cluster's workers are AMD EPYC instance families (m5a, m6a). These generations aren't expected to have AVX-512; confirm on a node.
- The runtime might be slow or might not start.

**Recommendation:** test it first in session 4, before building anything on top of it. Agree a fallback now:

| Fallback | Cost |
|---|---|
| Add an Intel instance type to a MachineSet (for example m6i.4xlarge) | **New cloud cost** and a cluster change; needs authorization |
| Smaller model or more conservative vLLM settings | None |
| Point the assistant at a shared model endpoint elsewhere | Depends on availability |

---

## 18. Public repository hygiene

**Status:** decided (user, 2026-12-18): recommendation accepted

**Background:**
- `LoganCorderRedHat/OpenShift_AI_Golden_Paths` is **public**.
- `spec/environment.md` asks for cluster API URLs, domains, and user details, which shouldn't be published.
- Committed docs so far omit them deliberately.

**Options:**
1. Make the repository private.
2. Keep it public, and keep identifiers in an untracked `spec/environment.local.md` (add it to `.gitignore`). The committed `environment.md` stays generic.

**Recommendation:** option 2 if the repo should stay shareable; option 1 otherwise.

**Resolution:** option 2. The repo is meant to be shown to others, so it stays public. `.gitignore` excludes `spec/environment.local.md`, which holds cluster identifiers and account details. The committed `spec/environment.md` keeps only non-identifying values (versions, choices, defaults).

---

## 19. Project goal and scope

**Status:** decided (user, 2026-12-18)

**Goal:** a working demo and proof of concept to show the user's leadership, aimed at getting Red Hat to adopt AI Golden Paths into its portfolio. It isn't a production deployment.

**What this means for the work:**

| Area | Approach |
|---|---|
| End-to-end demo story (D3) | **Top priority.** Reliable, repeatable, and polished |
| Trust model (PR-based audit trail, namespace isolation, quotas, server-side owner check, authenticated endpoints, shared model access) | **Build it for real.** It's what makes the concept credible to enterprise and public sector buyers, and the demo shows it |
| Upstream security gaps | Fix the ones the demo touches, such as the RAG UI login and model endpoint auth. Record the rest as productization gaps instead of patching everything |
| Community images | Approved exceptions (decision 9) are fine for the demo |
| Disconnected support (WP9) | Dependency inventory and documentation only; no offline test |
| Lifecycle (WP10) | Update and decommission templates if time allows |
| Virtual agent (WP7) | Stretch goal after RAG. It needs the most hardening |
| Productization roadmap | **New deliverable:** `docs/productization-roadmap.md`. What Red Hat would need to make this a supported offering: supported plugin gaps, upstream Quickstart fixes, Models-as-a-Service integration, disconnected support |

**Demo-first session order** (proposed changes to `spec/README.md`; the spec isn't edited without the user's go-ahead):

| Order | Session | Status |
|---|---|---|
| 1 | Session 1: discovery and decisions | Done |
| 2 | Session 2: repositories and GitOps framework | Core |
| 3 | Session 3: Developer Hub integration | Core |
| 4 | Session 4: CPU assistant end to end (MVP) | Core |
| 5 | Session 5: shared model consumption | Core: "shared model" is part of the pitch |
| 6 | Session 6: Enterprise RAG | Core: the demo's main story (upload a policy, ask questions) |
| 7 | Session 10: demo runbook, docs, productization roadmap | Core |
| — | Session 7 (virtual agent), session 8 (lifecycle), session 9 (security audit and disconnected) | Stretch / roadmap |
