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
| 20 | Argo CD controller permissions (corrects #4) | decided | Default instance already writes cluster-wide; AppProjects are the boundary; dedicated instance on the roadmap |
| 21 | Deployments repository visibility and GitHub plan | decided (user) | Public, so branch protection, CODEOWNERS and auto-merge work on GitHub Free |
| 22 | Names, namespaces, labels | recommended | `agp-<env>-<app>`, app names 3–40 characters, label prefix `ai-golden-paths/` |
| 23 | Configuration mechanism | recommended | `config/platform.yaml` + a site file in the deployments repo + `platform/profiles/sizes.yaml` |
| 24 | Chart packaging under Argo CD | recommended | Plain Helm sources; pristine vendored charts; patches applied in wrapper charts, no CMP or Kustomize |
| 25 | Passing request data to Applications | recommended | Multi-source with `$deploy` values file; only pattern-constrained fields as parameters |
| 26 | Platform-before-tenant ordering | recommended | Two ApplicationSets plus retry backoff; CI makes quota correctness independent of ordering |
| 27 | Owner access in tenant namespaces | recommended | `view` by default |
| 28 | CI identity and ownership model | recommended | Trusted bot → `requestedBy`; humans → their mapped identity; teams file until session 3 |
| 29 | Data retention and removal | recommended | Namespace and PVCs `Delete=false,Prune=false`; data deletion is an admin action |
| 30 | Image policy and disconnected images | recommended | Digest pins everywhere; disconnected sites use ImageDigestMirrorSet, not rewritten references |
| 31 | Pipeline smoke-test Quickstart | recommended | Platform-owned `smoke-test` (sandbox and development only) |
| 32 | External Secrets Operator support caveats (affects #2) | needs decision later | Kubernetes provider and generators have no Red Hat support statement; decide by session 5 |
| 33 | CPU HR assistant demo exceptions | recommended | All egress allowed, static internal API key, model auth off in-namespace; logged as gaps |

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
- The **deployments repository should be private.** It holds team names and app inventory. (For the demo it's public; see decision 21.)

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

**Status:** decided (user, 2026-12-18): recommendation accepted. **Corrected by decision 20:** the controller isn't read-only cluster-wide, so the extra ClusterRole isn't needed on the default instance.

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

---

## 20. Argo CD controller permissions (corrects decision 4)

**Status:** decided (agent, session 2), on live evidence

**Correction.** Session 1 recorded that the `openshift-gitops` application controller has cluster-wide read-only access. That's wrong. Read-only checks on the cluster (`oc auth can-i ... --as=system:serviceaccount:openshift-gitops:openshift-gitops-argocd-application-controller`, 2026-12-18) show it can already:
- create, patch, and delete namespaces;
- create ClusterRoles and ClusterRoleBindings, including the `bind` and `escalate` verbs;
- create PersistentVolumes.

It still can't write namespaced resources such as Deployments or ResourceQuotas in a namespace until that namespace carries `argocd.argoproj.io/managed-by`. Source: GitOps operator `release-1.23`, `controllers/argocd/openshift/openshift.go` (default ClusterRole rule list; the managed-namespace Role adds the `admin` ClusterRole's rules).

**Consequences:**
- The extra namespace-provisioning ClusterRole from decision 4 isn't needed on the default instance. The bootstrap chart keeps it as an option (`bootstrap.namespaceProvisionerClusterRole`, default `false`) for a least-privilege instance.
- **The AppProjects are the security boundary** for what Argo CD will deploy: `agp-platform` (Namespace by name `agp-*`, plus quota, LimitRange, RoleBinding, NetworkPolicy) and `agp-tenants` (no cluster-scoped kinds, platform-owned kinds denied).
- `default` AppProject lockdown still applies. Argo CD creates `default` only if it's missing (`argo-cd release-3.6 server/server.go`, `initializeDefaultProject`), so the lockdown persists.

**Productization roadmap:** a dedicated Argo CD instance for tenant workloads with `spec.defaultClusterScopedRoleDisabled: true` and only the narrow ClusterRole; optionally sync impersonation (Beta in Argo CD 3.5+, Red Hat support unverified).

## 21. Deployments repository visibility and GitHub plan

**Status:** decided (user, 2026-12-18)

**Finding.** The GitHub account is on the Free plan. For a private repository, GitHub refused both branch protection and rulesets ("Upgrade to GitHub Pro or make this repository public to enable this feature"). GitHub auto-merge isn't available either. Without them, required checks and CODEOWNERS approval can't be enforced, and the trust model doesn't hold.

**Resolution:** the user made the deployments repository **public** ("it's fine, this is a demo env"). Decision 1's "should be private" no longer applies to the demo.

**Consequence:** `platform-config/site.yaml` and `teams.yaml` in the deployments repository are public. They include the demo cluster's API URL, apps domain, and internal Kubernetes API endpoint IPs. The template repository still keeps identifiers out (decision 18).

**Production:** a private repository in an organization on GitHub Team or Enterprise.

## 22. Names, namespaces, and labels

**Status:** recommended (session 2)

- **Application name:** lowercase DNS label, 3–40 characters, starting with a letter. That keeps `agp-<env>-<app>-platform` Application names and namespace names under 63 characters.
- **Namespace:** `<namespacePrefix><env short name>-<app>`, for example `agp-sbx-hello-golden-paths`. The prefix is a site setting (`agp-`); short names are `sbx`, `dev`, `prd` (`config/platform.yaml`).
  - Uniqueness is per environment.
  - The same name in another environment is allowed only for the same owner (promotion), otherwise CI fails with `NAME_TAKEN_OTHER_ENV`.
- **Label and annotation prefix:** `ai-golden-paths/` (a bare DNS label, so it doesn't claim a domain the project doesn't own). Red Hat would pick a product domain.
- **Request file:** `apiVersion: ai-golden-paths/v1alpha1`, `kind: DeploymentRequest` (`schemas/request.schema.json`).

## 23. Configuration mechanism

**Status:** recommended (session 2)

| Layer | File | Holds | Changed by |
|---|---|---|---|
| Platform defaults | `config/platform.yaml` (template repo) | Environments (approval mode, allowed sizes, per-team app limits, owner role), the Quickstart catalog, approved image sources | Template repo PR |
| Sizes | `platform/profiles/sizes.yaml` (template repo) | Quota and LimitRange per size | Template repo PR |
| Site | `platform-config/site.yaml` (deployments repo); examples in `config/sites/` | Cluster and API URL, apps domain, Git provider and repositories, Argo CD namespace and destinations, namespace prefix, storage classes, registry mirrors, extra approved registries, model artifact registry, shared model endpoints, hardware profiles, Kubernetes API egress CIDRs, identity settings | Deployments repo PR (CODEOWNERS: platform admins) |

- CI and Argo CD read the **same** platform and sizes files at the **same** template revision (`site.git.templateRepo.revision`), so CI validates what Argo CD deploys. `tests/gitops` proves the renders match.
- The bootstrap chart bakes some site values into the ApplicationSets (repository URLs, destinations, namespace prefix, storage class, enabled Quickstart map). After changing those, an administrator re-renders and re-applies the bootstrap. Roadmap: a self-managing bootstrap Application.

## 24. Chart packaging under Argo CD

**Status:** recommended (session 2); refines decisions 6 and 7

- `charts/vendor/<name>/<version>/` holds **pristine** upstream copies, plus `UPSTREAM.yaml` (provenance) and `CHECKSUMS.sha256`. `make check-vendor` proves they're unmodified. Subchart archives are verified against the Helm repository index digests at vendoring time.
- Each Quickstart's deployable chart is `charts/<quickstart>/` (sessions 4, 6, 7). It carries the patched upstream chart **unpacked under its own `charts/`**, without a `dependencies:` entry, plus a strict `values.schema.json`. Patches are recorded in `docs/upstream-sources.md`.
- **No Config Management Plugin and no Kustomize post-rendering.** Argo CD renders plain Helm. That keeps the Argo CD configuration stock, and lets CI render exactly what the cluster renders.
- Verified: repo-server runs `helm dependency build` only when `helm template` fails with Helm's "missing in charts/" error (`argo-cd release-3.6 reposerver/repository/repository.go`), so unpacked subcharts are used as committed.
- Upstream `.gitignore` files are renamed to `.gitignore.upstream`, because RAG's ignores `charts/` and would have kept the subchart archives out of git.

## 25. Passing request data to Applications

**Status:** recommended (session 2)

- **Tenant Applications are multi-source:**
  - the chart from the template repository;
  - the deployments repository as `ref: deploy`, so the request's own `values.yaml` is passed as `$deploy/<env>/<app>/values.yaml`.
  - Multi-source is GA in OpenShift GitOps since 1.15 (`gitops-docs-1.23` support matrix).
- **Platform values** (`agp.*`, `app.*`) go in as `helm.parameters` with `forceString: true`. They take precedence over value files.
- Only fields the request schema constrains to strict patterns are templated: path segments, owner, requestedBy, quickstart, size. Free text (`description`) never reaches an Application.
- **The environment and name come from the file's path, not its contents.** There's one git files generator per environment, and `values` carries the environment's short name and destination.
- **The chart path is a map of enabled Quickstarts,** baked in at bootstrap. An unknown or disabled Quickstart maps to a nonexistent path, so it fails to render instead of deploying something else.
- Generator globbing: without the new-globbing flag, `*` also matches `/` (`git ls-files`). An exclude pattern (`<env>/*/*/request.yaml`) drops nested request files, and CI rejects them as well.

## 26. Platform-before-tenant ordering

**Status:** recommended (session 2); known limitation

There are two ApplicationSets (platform and tenant), as the spec asks. Argo CD has no dependency between Applications, so ordering comes from three things:
1. The tenant Application can't write anything until the platform Application has created the namespace and the operator has granted Argo CD access (managed-by label). Until then its syncs fail and retry with backoff (30 s, doubling, 5 min cap).
2. The platform Application retries quickly (5 s), so in practice it finishes first.
3. CI makes correctness independent of the race. Every rendered container must declare CPU and memory requests and limits (`RESOURCES_MISSING`), so LimitRange defaults aren't needed. The rendered total must fit the size's quota (`QUOTA_EXCEEDED`).

**Not tested on the cluster yet** (test procedure in `docs/test-procedures/session-02-gitops.md`). Roadmap: a hard ordering gate.

## 27. Owner access in tenant namespaces

**Status:** recommended (session 2)

The owner group gets ClusterRole `view` in its namespaces (per environment: `ownerClusterRole`).
- With `edit`, team members could create NetworkPolicies or workloads that Argo CD neither tracks nor prunes, which would undo the isolation.
- Changes go through pull requests.

Session 4 checks whether opening the OpenShift AI workbench needs more than `view`.

The OpenShift Group name is the catalog group's name (`group:default/team-a` → `team-a`). Session 3 makes sure Keycloak groups reach OpenShift with those names.

## 28. CI identity and ownership model

**Status:** recommended (session 2)

- **Pull requests from a trusted submitter** (the Developer Hub GitHub App's bot login; site `identity.trustedSubmitters`): the actor is each request's `spec.requestedBy`. Developer Hub writes it server-side from `${{ user.ref }}`. Each such PR must rewrite `request.yaml` (`STALE_REQUESTED_BY` otherwise).
- **Pull requests from anyone else:** the actor is the PR author's catalog identity (GitHub login mapped in `platform-config/teams.yaml`). An unmapped author fails (`UNKNOWN_SUBMITTER`). If `request.yaml` changes, its `requestedBy` must equal that identity (`IDENTITY_MISMATCH`).
- **Authorization:**
  - The actor must be in the owner group.
  - Changing the owner also needs membership in the previous owner group (`OWNERSHIP_CHANGE_NOT_AUTHORIZED`).
  - Removal needs membership in the base owner group (`REMOVAL_NOT_AUTHORIZED`).
  - Members of the site's platform admin groups may act on any app (reported as `ADMIN_OVERRIDE`).
- **Create vs update:** `spec.operation` records intent. A `create` for an existing app fails (`DUPLICATE_APP`); an `update` for a missing one fails (`APP_NOT_FOUND`). Developer Hub stamps `metadata.annotations["ai-golden-paths/request-id"]` with its task ID, so every submission changes `request.yaml`.
- **Membership source:** `teams.yaml` for now. Session 3 adds the Developer Hub catalog (decision 5). Removal through Developer Hub is blocked until the decommission template (session 8).
- **The policy can't be bypassed from a pull request:**
  - The deployments repository calls the validator as a reusable workflow pinned to a template-repository commit.
  - `.github/`, `platform-config/`, and `CODEOWNERS` are owned by platform admins.
  - Branch protection requires the check and applies to administrators.

## 29. Data retention and removal

**Status:** recommended (session 2)

- Removing an application directory deletes both Applications. Their `resources-finalizer.argocd.argoproj.io` prunes what they created.
- The **Namespace** (platform chart) and **PersistentVolumeClaims** (tenant charts) carry `argocd.argoproj.io/sync-options: Delete=false,Prune=false`, so they survive both removal and updates. StatefulSet claim templates create PVCs Argo CD doesn't track, and Kubernetes keeps those by default.
- `helm.sh/resource-policy: keep` is also set on PVCs, for plain Helm users. Argo CD treats it like `Delete=false` on Application deletion, but **it doesn't stop pruning** (verified in `argo-cd release-3.6 controller/appcontroller.go` and gitops-engine `sync_context.go`), hence the explicit `Prune=false`.
- Re-creating an app with the same name reuses the retained namespace and claims.
- **Deleting data** is an explicit administrator action (`oc delete namespace`) for now. Session 8 designs authorized deletion (D1 #13).
- **Mass-deletion risk:** if a generator fails, the ApplicationSet controller keeps existing Applications (`applicationset_controller.go`, error path). A successful generator with fewer results deletes Applications, but CI requires owner or admin authorization per removed app, and data is retained anyway.

## 30. Image policy and disconnected images

**Status:** recommended (session 2); implements decisions 7 and 9

- CI checks every `image` field and every `oci://` `storageUri` in rendered tenant manifests. Images must come from `registry.redhat.io/*` or `registry.access.redhat.com/*` (plus site-approved registries). The decision 9 community sources are reported as approved exceptions.
- Every image must be pinned by digest (`requireDigest: true`).
- Disconnected sites keep the digest-pinned upstream references and redirect pulls with an ImageDigestMirrorSet (the site file lists source → mirror pairs). Templates and charts never rewrite image references, and the allowlist is the same connected or disconnected.

## 31. Pipeline smoke-test Quickstart

**Status:** recommended (session 2)

`smoke-test` (`charts/smoke-test`) is a platform-owned catalog entry, allowed only in sandbox and development:
- a UBI httpd Deployment, pinned by digest;
- a retained PVC.

It proves request → pull request → CI → merge → reconcile, drift, update, rollback, removal, and retention without OpenShift AI or GPUs. It's labelled `custom-integration` and isn't part of the end-user catalog story.

## 32. External Secrets Operator support caveats (affects decision 2)

**Status:** needs decision later (by session 5, when secrets are first needed)

The ESO for Red Hat OpenShift 1.3 docs list the providers Red Hat **tested** with: AWS Secrets Manager, HashiCorp Vault, Google Secret Manager, Azure Key Vault, IBM Cloud Secrets Manager. They add that Red Hat doesn't test all third-party provider functionality (`openshift-docs enterprise-4.22: modules/external-secrets-provider-types.adoc`).
- The **Kubernetes provider** (decision 2's sandbox backend) isn't listed.
- **Generators** (Password) have no support statement.

Both are compiled into the operand. For the demo they're likely fine. For a supported story, use Vault or AWS Secrets Manager. ESO isn't installed yet (admin action).

## 33. CPU HR assistant demo exceptions

**Status:** recommended (session 4 slice, at the user's request for a working demo)

The patched chart (`charts/cpu-hr-assistant`, `PATCHES.md`) passes the manifest policy. Three demo exceptions remain, logged in `docs/productization-roadmap.md`:
- **All egress allowed** in its namespaces (`network.internetEgress`). The seed Job fetches four public web pages, AnythingLLM downloads its embedding model, and the workbench auth proxy calls the Kubernetes API. Production: mirror the documents and the embedder, then narrow egress to the API server only.
- **Static internal API key** (upstream's value) between the seed Job and AnythingLLM. It's reachable only inside the namespace.
- **Model endpoint auth off** inside the namespace. Token auth comes with shared models (session 5, decision 3).
