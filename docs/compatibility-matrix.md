# Compatibility matrix

Session 1 (WP0), 2026-12-18. Verified product versions, support levels, and documentation sources.

Two kinds of evidence:
- **Live:** read-only checks on the target cluster (`docs/environment-discovery.md`).
- **Docs/source:** the research below. It covers public Red Hat docs sources on GitHub, Red Hat lifecycle and support-configuration pages, and product source code where the docs aren't public.

When they disagree, the live cluster wins. Disagreements are listed explicitly.

## Target environment (live)

| Component | Installed | Channel | Latest GA (per research) | Support status on 2026-12-18 |
|---|---|---|---|---|
| OpenShift Container Platform | 4.22.25 | stable-4.22 | 5.0 (2026-11-03) | Supported. Full support to 2026-12-31, EUS to 2028-06-30 |
| Red Hat OpenShift GitOps | 1.23.0 (Argo CD v3.6.7) | latest | 1.22 per public docs; **1.23.0 CSV is `maturity: GA`** (created 2026-12-11) | Supported (newer than the public docs) |
| Red Hat Developer Hub | 2.1.0 (operator), `rhdh-hub-rhel10` image | fast-2.1 | 2.1 (2026-11-10), bundle 2.1.1, Backstage 1.54.9 | Supported. Supports OCP 4.19–5.0 |
| Red Hat OpenShift AI | 3.6.0 | stable-3.x | 3.6 (2026-12-16) | Supported. Full support to 2027-09-17. Supports OCP 4.20, 4.21, 4.22, 5.0 |
| cert-manager Operator | 1.21.0 | stable-v1 | — | Installed before this project |
| Red Hat build of Keycloak | 26.4.19 | stable-v26.4 | — | Installed before this project |
| External Secrets Operator for Red Hat OpenShift | **not installed** | (`stable-v1` → 1.3.0 in catalog) | 1.3.0 (2026-11-23), GA since 1.0.0 | 1.3 supports OCP 4.20–5.0 |
| Red Hat Connectivity Link | **not installed** | (`stable` → 1.4.3; `stable-1.5` → 1.5.2 in catalog) | — | Only needed for Models-as-a-Service (needs 1.5.0+ with OpenShift AI 3.6) or llm-d |

### OpenShift AI 3.6 on this cluster (live)

- **DataScienceCluster API:** `v3` is the storage version; `v2` is still served but deprecated.
- **Components managed by default:**

  | Needed by our apps | Not needed |
  |---|---|
  | `kserve`, `workbenches`, `aipipelines`, `ogx`, `dashboard` | `aiHub`, `data.featureStore`, `mlflowoperator`, `ray`, `trainer`, `trustyai`, `mcplifecycleoperator` |

- **Removed by default:** `aigateway` (including `modelsAsAService`), `kueue`, `sparkoperator`, `databaseservice`, and the deprecated `llamastackoperator`.
- **Readiness:** every component our apps need reports Ready. `trainer` was still not ready when last checked; it isn't needed.
- **CRDs our charts use:**

  | CRD | Served versions | Status |
  |---|---|---|
  | `serving.kserve.io` InferenceService | v1beta1 | ✅ |
  | `serving.kserve.io` ServingRuntime | v1alpha1 | ✅ |
  | `kubeflow.org` Notebook | v1, v1alpha1, v1beta1 | ✅ |
  | `datasciencepipelinesapplications.opendatahub.io` | v1 | ✅ |
  | `infrastructure.opendatahub.io` HardwareProfile | v1, v1alpha1 | ✅ |
  | `llamastack.io` LlamaStackDistribution | — | ❌ **not installed** (see decision 12) |
  | `ogx.io` OGXServer | v1beta1 | present (replacement) |

- **vLLM CPU runtime templates:**
  - `vllm-cpu-x86-runtime-template`, displayed as **"vLLM CPU (x86) ServingRuntime for KServe - Tech Preview"**;
  - `vllm-cpu-runtime-template` (ppc64le/s390x).

### Disagreements between docs research and the live cluster

| Topic | Docs/source research | Live cluster | Resolution |
|---|---|---|---|
| GitOps 1.23 | Not GA (only a docs branch exists) | 1.23.0 CSV in `redhat-operators` with `maturity: GA` | Treat as GA; public docs not yet published |
| Legacy `LlamaStackDistribution` CRD in 3.6 | The OGX operator source (`ogx-k8s-operator`) contains both `OGXServer` and `LlamaStackDistribution` CRDs | Only `ogxservers.ogx.io` is installed; the deprecated `llamastackoperator` component is `Removed` | The legacy CRD isn't available with default settings. Decision 12 |

### Design implications

| Finding | Effect on the design |
|---|---|
| `publish:github:pull-request`, GitHub discovery, Kubernetes, Topology, RBAC frontend: GA but **disabled by default** in RHDH 2.1 | Developer Hub configuration must enable them (decision 13) |
| Argo CD plugin is **Community Support** in RHDH 1.10 and 2.1 | Optional; supportability note (decision 14) |
| GitHub discovery accepts glob `catalogPath`; GitLab discovery doesn't | Favors GitHub (decisions 1, 5) |
| `${{ user.ref }}` is resolved server-side from the caller's credentials | Trust boundary 3 in A3 holds; needs a sign-in resolver that maps to catalog Users |
| `scaffolder.task.create` is all-or-nothing; template access is controlled through `catalog.entity.read` conditions | RBAC design in session 3 (decision 13) |
| Models-as-a-Service backends: `LLMInferenceService` or `ExternalModel` (TP) only | Not used for the MVP (decision 3) |
| InferenceService token auth (3.x) = kube-rbac-proxy with a SubjectAccessReview on `get inferenceservices/<name>` | Enables RBAC-based shared model access (decision 3) |
| Namespace creation goes through the AppProject `clusterResourceWhitelist`; name-restricted rules exist since Argo CD 3.3 | Platform AppProject design (decision 4) |
| Application-level `Delete=false` / `Prune=false` need Argo CD 3.4+ (GitOps 1.21+) | Available on 1.23.0; used for data retention |
| Helm `pre-install` and `pre-upgrade` hooks both run as PreSync on **every** sync | Confirms the hook findings in `docs/upstream-analysis.md` |
| Dashboard "AI projects" filter shows only namespaces labeled `opendatahub.io/dashboard: "true"` | The platform ApplicationSet labels tenant namespaces |
| KServe Serverless mode removed in 3.x; RawDeployment ("standard") is the only mode | The CPU Quickstart README's Serverless/Service Mesh prerequisite is obsolete |
| ESO for Red Hat OpenShift GA (1.3.0 supports OCP 4.22); Sealed Secrets has no Red Hat support statement | Decision 2 |

---

# Research report

The rest of this document is the documentation and source research, as delivered. Citation shorthand is defined in its first section.

### Documentation sources

Shorthand used in the citations below: `OCPDOCS` = openshift/openshift-docs, `RHDHDOCS` = redhat-developer/red-hat-developers-documentation-rhdh, `ODHDOCS` = opendatahub-io/opendatahub-documentation, `ARGO` = argoproj/argo-cd, `BS` = backstage/backstage, `RHDS/x` = red-hat-data-services/x, `PLC` = Red Hat Product Life Cycles API, `KB-RHOAI` = RHOAI Supported Configurations KB. Everything was retrieved on 2026-12-18.

| Product | Source repo | Branch(es) / refs used | Notes |
|---|---|---|---|
| OCP | `OCPDOCS` | enterprise-5.0, enterprise-4.22, enterprise-4.19, enterprise-4.18 (tree check) | Red Hat product docs (AsciiDoc). 5.0 release notes: `release_notes/ocp-5-0-release-notes.adoc` → `modules/rn-ocp-about-this-release.adoc` |
| OpenShift GitOps | `OCPDOCS` | gitops-docs-1.22, gitops-docs-1.21, gitops-docs-1.20. The gitops-docs-1.23 branch exists but has no 1.23 release notes, so it is pre-GA | Red Hat product docs. Version matrix: `modules/go-compatibility-and-support-matrix.adoc`. Release notes: `modules/gitops-release-notes-1-2x-*.adoc` |
| Argo CD | `ARGO` (and argoproj/applicationset) | release-3.5 docs and source; release-3.3 and release-3.4; tags v1.5.0 through v3.5.0 for "first appeared in" checks; CHANGELOG.md@master; applicationset tags v0.1.0 and v0.2.0 | Upstream |
| RHDH | `RHDHDOCS` | release-2.1, release-1.10, release-1.9 | Red Hat product docs. The repo README says release notes are single-sourced from Jira and an internal GitLab, so they are **not in this repo**. Plugin tables (generated from the catalog index) are in `modules/extend_dynamic-plugins-reference/` |
| RHDH product source | redhat-developer/rhdh | release-2.1 | `packages/backend/src/index.ts` (plugins compiled statically into the backend) |
| Backstage | `BS` | tags v1.54.0, v1.49.0, v1.45.0 | Upstream. The plugin versions at each tag exactly match what RHDH ships (e.g. catalog-backend-module-github 0.13.5 / 0.13.0 / 0.11.2 for RHDH 2.1 / 1.10 / 1.9) |
| RHOAI docs | `ODHDOCS` | v2.25, v3.0, v3.3, main | **Upstream ODH docs.** They are single-sourced with RHOAI: RHOAI-only text sits inside `ifndef::upstream[]`, including the TP warnings. The repo is **archived** (last commit 2026-03-24), so there are no docs for RHOAI 3.4–3.6. I found no public RHOAI product-docs repo; the red-hat-data-services org only has RHAICIC, which holds templates |
| RHOAI product source | `RHDS/`rhods-operator, kserve, odh-model-controller, odh-dashboard, kubeflow, models-as-a-service, ogx-k8s-operator | rhoai-2.25, -3.0, -3.3, -3.4, -3.5, -3.6 as cited | Product source code. I used it wherever the docs are not public |
| RHOAI support statements | `KB-RHOAI`: https://access.redhat.com/kb/rhoai-supported-configs (updated 2026-12-17) and https://access.redhat.com/kb/rhoai-supported-configs-2.x (updated 2026-11-20). Lifecycle: https://access.redhat.com/support/policy/updates/rhoai | — | Red Hat Customer Portal pages, not docs.redhat.com |
| Versions and dates | `PLC`: https://access.redhat.com/product-life-cycles/api/v1/products?name=… | names queried: "OpenShift Container Platform 4", "Red Hat Developer Hub", "Red Hat OpenShift GitOps", "Red Hat OpenShift AI Self-Managed", "External Secrets Operator for Red Hat OpenShift" | Official lifecycle data |
| Other | brancz/kube-rbac-proxy (README); RoadieHQ/roadie-backstage-plugins@main | — | Upstream |

### Current versions

Status is as of 2026-12-18, computed from the PLC dates. PLC's own "type" field is stale for some entries.

| Product | Latest GA (date) | Other supported versions | Key facts | Source |
|---|---|---|---|---|
| OCP | **5.0** (2026-11-03), Kubernetes 1.36 | 4.22 (GA 2026-06-09; full support to 2026-12-31, EUS to 2028-06-30) · 4.21 (maintenance to 2027-08-03) · 4.20 (maintenance to 2027-04-21, EUS to 2027-10-21) · 4.18 (EUS to 2027-02-25). 4.19 maintenance ended 2026-12-17 | — | PLC; `OCPDOCS@enterprise-5.0:modules/rn-ocp-about-this-release.adoc` |
| RHDH | **2.1** (2026-11-10), bundle 2.1.1, Backstage 1.54.9, OCP 4.19–5.0 | 1.10 (GA 2026-06-10; maintenance to 2027-03-09; Backstage 1.49.4). 1.9 reached EOL 2026-11-09 | There is no 2.0: the upgrade path is 1.10 → 2.1 (`modules/migration_migrate-rhdh-1-10-to-rhdh-2-1/`) | PLC; `RHDHDOCS@release-2.1:artifacts/attributes.adoc`; `@release-1.10:artifacts/attributes.adoc` |
| OpenShift GitOps | **1.22** (1.22.0 issued 2026-09-30) → **Argo CD 3.5.x** (3.5.3 at 1.22.0, 3.5.13 at 1.22.7). OCP 4.18–5.0 | 1.21 (GA 2026-06-24; Argo CD 3.4.3–3.4.16; maintenance to 2027-03-31). 1.20 (Argo CD 3.3.2–3.3.18) maintenance ended 2026-12-15 | 1.23 is not GA (docs branch only) | PLC; `OCPDOCS@gitops-docs-1.22:modules/go-compatibility-and-support-matrix.adoc`; `…/gitops-release-notes-1-22-0.adoc`; `@gitops-docs-1.20:` same matrix file |
| RHOAI Self-Managed | **3.6** (2026-12-16). Full support to 2027-09-17. OCP 4.20, 4.21, 4.22, 5.0. Channels stable-3.x, stable-3.6 | 3.5 EUS (GA 2026-08-27; full to 2027-03-29, EUS to 2028-02-28; OCP 4.19.9+ to 5.0; channels incl. eus-3.5) · 2.25 EUS (GA 2025-10-23; EUS to 2027-04-26; PLC lists OCP 4.16–4.21, KB-2.x lists 4.16–4.20). 3.0–3.4 are EOL (3.4 full support ended 2026-11-16) | **Version scheme:** 2.x ended at 2.25, which is an EUS release. 3.0 (2025-11-13) was a major re-architecture, so there is no direct upgrade from 2.25; migration is supported from 2.25.4+ to 3.3+. 3.0, 3.2 and 3.3 used the fast channel (3.3 was the last fast release), stable-3.x after that. GA releases get 7 months of full support; every third GA is an EUS (7 + 11 months). Two unsupported EA builds precede each GA. PLC has no 3.1 | PLC; https://access.redhat.com/support/policy/updates/rhoai |
| External Secrets Operator for Red Hat OpenShift | **1.3.0** (2026-11-23; upstream external-secrets v2.12.0). OCP 4.20–5.0 | 1.2 (OCP 4.19–5.0) · 1.1 (maintenance to 2026-12-19). 1.0.0 was the first GA, on 2025-11-03 | — | PLC; `OCPDOCS@enterprise-5.0:modules/external-secrets-operator-rn-1-3-0.adoc`, `…-rn-1-0.adoc` |

### Capability matrix

#### Red Hat OpenShift AI

| Capability | Version(s) | Support level | Source |
|---|---|---|---|
| Hardware profiles | 2.25 | TP. Hidden by default (`OdhDashboardConfig spec.dashboardConfig.disableHardwareProfiles: true`). CRD `infrastructure.opendatahub.io/v1alpha1` | `ODHDOCS@v2.25:modules/working-with-hardware-profiles.adoc`, `modules/ref-dashboard-configuration-options.adoc`; `RHDS/rhods-operator@rhoai-2.25:api/infrastructure/v1alpha1/hardwareprofile_types.go` |
| Hardware profiles | 3.0, 3.3, 3.5, 3.6 | No TP label and the disable flags are gone. GA is **inferred** (see Unverified). `infrastructure.opendatahub.io/v1` is the storage version; v1alpha1 is deprecated | `ODHDOCS@v3.0:` same two files; `RHDS/rhods-operator@rhoai-3.0,rhoai-3.3,rhoai-3.6:api/infrastructure/v1/hardwareprofile_types.go`, `…/v1alpha1/hardwareprofile_types.go` |
| Accelerator profiles (`dashboard.opendatahub.io` AcceleratorProfile) | 2.25: superseded once hardware profiles are enabled. 3.0+: the operator webhook **denies create/update** ("…is not supported, please use infrastructure.opendatahub.io/HardwareProfile") | Replaced by hardware profiles | `ODHDOCS@v2.25:modules/ref-dashboard-configuration-options.adoc`; `RHDS/rhods-operator@rhoai-3.6:internal/webhook/dashboard/validating_acceleratorprofile.go`, `internal/webhook/deprecation/validating.go` |
| Models-as-a-Service (MaaS) | 2.25 | Not present | KB-2.x component table; `ODHDOCS@v2.25` has no MaaS content |
| MaaS | 3.2, 3.3 | TP | `ODHDOCS@v3.3:govern-llm-access-with-maas.adoc`; `RHDS/models-as-a-service@rhoai-3.6:docs/content/release-notes/index.md` |
| MaaS | 3.4 | GA according to the MaaS repo only | same release-notes/index.md |
| MaaS | 3.5, 3.6 | GA (KB lists component version 0.2.0) | KB-RHOAI component tables |
| MaaS multi-tenancy (AITenant) and ExternalModel backends | 3.6 | TP | `RHDS/models-as-a-service@rhoai-3.6:docs/content/concepts/multi-tenancy.md`, `concepts/architecture.md` |
| Llama Stack / OGX | 2.25 | TP at release. KB-2.x now lists it as **"Deprecated"** | `ODHDOCS@v2.25:modules/overview-of-llama-stack.adoc`; KB-2.x |
| Llama Stack | 3.0, 3.3 | TP | `ODHDOCS@v3.0,v3.3:modules/overview-of-llama-stack.adoc` |
| OGX (renamed from Llama Stack) | 3.5 | GA, but only through 3.5 Full Support (ends 2027-03-29); excluded from EUS. Requires PostgreSQL 14+ | KB-RHOAI note (4) and dependencies |
| OGX | 3.6 | GA | KB-RHOAI |
| KServe Serverless (Knative) mode | 2.25 | Supported and the **default** (`defaultDeploymentMode` Serverless or RawDeployment) | `RHDS/rhods-operator@rhoai-2.25:api/components/v1alpha1/kserve_types.go`; `ODHDOCS@v2.25:modules/about-kserve-deployment-modes.adoc` |
| KServe Serverless mode | 3.0+ | **Removed.** The serving and defaultDeploymentMode fields are gone, and the deployment-modes doc module is no longer included in any assembly | `RHDS/rhods-operator@rhoai-3.0,3.3,3.6:…/kserve_types.go`; KB-RHOAI runtime tables list "Raw" only, KB-2.x lists "Raw and serverless" |
| KServe RawDeployment ("standard") mode | 2.25 optional; 3.x the only mode | GA (KServe 0.19.0 in 3.5, 0.21.0 in 3.6) | KB-RHOAI |
| llm-d / LLMInferenceService | 2.25 TP; 3.5 and 3.6 GA (llm-d-router 0.10.0 / 1.0.0); needs OCP 4.20+ | as listed | KB-2.x; KB-RHOAI note (1) |
| vLLM CPU ServingRuntime | 2.25: ppc64le/s390x only. 3.5 and 3.6: KB lists aarch64/ppc64le/s390x | GA on those architectures | KB-2.x; KB-RHOAI; `RHDS/odh-model-controller@rhoai-2.25:config/runtimes/vllm-cpu-template.yaml` |
| vLLM CPU (x86) runtime | 3.3–3.6 (absent in 3.0 and 2.25) | Template display name is "…for KServe - Tech Preview". Not listed in KB | `RHDS/odh-model-controller@rhoai-3.6:config/runtimes/vllm/vllm-cpu-x86-template.yaml`; `@rhoai-3.3,3.4:config/runtimes/vllm-cpu-x86-template.yaml` |
| Token auth on InferenceService | all | Annotation `security.opendatahub.io/enable-auth: "true"`; authorization is a SAR for `get` on the InferenceService (details in Q6) | see Q6 |
| Workbench auth annotation | 2.25 `notebooks.opendatahub.io/inject-oauth` (oauth-proxy); 3.0+ `notebooks.opendatahub.io/inject-auth` (kube-rbac-proxy) | — | `RHDS/kubeflow@rhoai-2.25,3.0,3.3,3.6:components/odh-notebook-controller/controllers/notebook_controller.go` |
| DataScienceCluster API | 3.6: `datasciencecluster.opendatahub.io/v3` is storage; v2 deprecated | — | `RHDS/rhods-operator@rhoai-3.6:api/datasciencecluster/v2/datasciencecluster_types.go`, `v3/…` |

#### Red Hat Developer Hub

Support labels in the RHDH CSV map as follows: "Production" = GA, "Red Hat Tech Preview" = TP, "Community Support" = community (not Red Hat supported).

| Capability | Version(s) | Support level / default | Source |
|---|---|---|---|
| Template `apiVersion: scaffolder.backstage.io/v1beta3` | 1.9, 1.10, 2.1 | The only apiVersion the scaffolder accepts | `BS@v1.54.0:plugins/scaffolder-backend/src/service/router.ts` (`isSupportedTemplate`); `RHDHDOCS@release-2.1:modules/shared/ref-sample-software-template.adoc` |
| Built-in actions `fetch:template`, `catalog:register` (plus fetch:*, catalog:write, fs:*, debug:*) | all | Always available: scaffolder-backend is statically compiled into the RHDH backend | `redhat-developer/rhdh@release-2.1:packages/backend/src/index.ts`; `BS@v1.54.0:plugins/scaffolder-backend/src/scaffolder/actions/builtin/{fetch/template.ts,catalog/register.ts}` |
| `publish:github`, `publish:github:pull-request` (`@backstage/plugin-scaffolder-backend-module-github`) | 1.9 (0.9.2), 1.10 (0.9.7), 2.1 (0.9.13) | GA, **disabled by default** | `RHDHDOCS@release-{1.9,1.10,2.1}:modules/extend_dynamic-plugins-reference/rhdh-supported-plugins.csv`; `BS@v1.54.0:plugins/scaffolder-backend-module-github/src/actions/{github.ts,githubPullRequest.ts}` |
| `publish:gitlab:merge-request` (`…-module-gitlab`) | 1.9, 1.10, 2.1 | TP, disabled | same CSVs; `BS@v1.54.0:plugins/scaffolder-backend-module-gitlab/src/actions/gitlabMergeRequest.ts` |
| Argo CD action `argocd:create-resources` (`@roadiehq/scaffolder-backend-argocd`) | 1.9 TP; 1.10 and 2.1 Community | Not preinstalled | `RHDHDOCS@release-1.9:…/rhdh-supported-plugins.csv`; `@release-1.10,2.1:…/rhdh-community-plugins.csv`; `RoadieHQ/roadie-backstage-plugins@main:plugins/scaffolder-actions/scaffolder-backend-argocd/src/actions/run/argocd.ts` |
| Kubernetes scaffolder module | 1.9, 1.10, 2.1 | GA, disabled | CSVs |
| GitHub discovery provider (`catalog-backend-module-github`) and GitHub org provider | 1.9, 1.10, 2.1 | GA, disabled. `catalogPath` accepts globs (see Q10) | CSVs; `RHDHDOCS@release-2.1:modules/shared/proc-enable-github-repository-discovery.adoc`; `BS@v1.54.0:docs/integrations/github/discovery.md` |
| GitLab discovery provider and GitLab org provider | 1.9, 1.10, 2.1 | GA, disabled. `useSearch` exists only from 1.10 | CSVs; `BS@v1.49.0,v1.54.0:docs/integrations/gitlab/discovery.md` |
| Argo CD frontend and backend (`@backstage-community/plugin-argocd`, `-backend`) | 1.9+ (moved to ghcr.io community builds in 1.9), 1.10, 2.1 | **Community Support**, not preinstalled | `RHDHDOCS@release-1.9:…/ref-community-plugins-migration-to-the-github-container-registry.adoc`; `@release-1.10,2.1:…/rhdh-community-plugins.csv` |
| Kubernetes frontend | 1.9 and 1.10 TP; **2.1 GA** (backend GA in all) | Disabled | CSVs |
| Topology | 1.9, 1.10, 2.1 | GA, disabled | CSVs |
| TechDocs (frontend, backend, addons) | 1.9, 1.10, 2.1 | GA, **enabled by default** | `…/con-preinstalled-dynamic-plugins.adoc`; `…/ref-ga-plugins.adoc` (2.1, 1.10) or `ref-supported-plugins.adoc` (1.9) |
| RBAC | all | GA. The backend is static; the frontend plugin is disabled by default, and the RBAC feature is off until `permission.enabled: true` | `redhat-developer/rhdh@release-2.1:packages/backend/src/index.ts`; `RHDHDOCS@release-2.1:modules/shared/proc-enable-and-give-access-to-the-role-based-access-control-rbac-feature.adoc` |
| OpenShift AI connector for RHDH | 1.10, 2.1 | Developer Preview | `RHDHDOCS@release-{1.10,2.1}:modules/integrate_accelerating-ai-development-with-openshift-ai-connector-for-rhdh/*` (include `snip-developer-preview-rhoai.adoc`) |
| `${{ user.ref }}` / `${{ user.entity }}` | all (upstream Backstage core) | Resolved server-side | see Q13 |

#### OpenShift GitOps / Argo CD

GitOps → Argo CD mapping: 1.20 = 3.3.x, 1.21 = 3.4.x, 1.22 = 3.5.x.

| Capability | Argo CD version | OpenShift GitOps versions with it | Support level | Source |
|---|---|---|---|---|
| Git directory and files generators | core | all | GA | `ARGO@release-3.5:docs/operator-manual/applicationset/Generators-Git.md` |
| Doublestar ("new") git-file globbing | ≥2.8, opt-in flag | all | upstream | `…/Generators-Git-File-Globbing.md` (absent @v2.7.0, present @v2.8.0) |
| `templatePatch` | ≥2.10 | all | upstream | `…/Template.md` (absent @v2.9.0, present @v2.10.0) |
| ApplicationSets in any namespace | ≥2.8 upstream | TP in 1.12–1.21, **GA in 1.22** | as stated | `OCPDOCS@gitops-docs-1.22:modules/go-compatibility-and-support-matrix.adoc`, `modules/gitops-release-notes-1-22-0.adoc` |
| Applications in any namespace | — | TP from 1.7, GA in 1.13 | GA | same matrix |
| SCM/PR generators disabled for any-namespace ApplicationSets unless allow-listed; tokenRef strict mode on by default | — | 1.21+ (strict mode default is a 1.21 breaking change) | GA | `OCPDOCS@gitops-docs-1.22:modules/gitops-allowing-scm-providers.adoc`, `gitops-applicationset-tokenref-strict-mode.adoc`, `gitops-release-notes-1-21-0.adoc` |
| `Prune=false` resource annotation | ≥1.1 | all | GA | `ARGO@master:CHANGELOG.md` (v1.1.0); `…/sync-options.md` |
| `Delete=false` resource annotation | ≥2.7 (first documented there) | all | GA | `ARGO@v2.6.0` vs `@v2.7.0:docs/user-guide/sync-options.md` and `helm.md` |
| `Prune=false` / `Delete=false` set at Application level in `spec.syncPolicy.syncOptions` | **≥3.4** | **1.21, 1.22 only** (not 1.20) | GA | `ARGO@v3.3.0` vs `@v3.4.0:docs/user-guide/sync-options.md`; ARGO PR #23370 |
| `Delete=confirm` | ≥2.14 | all | GA | `ARGO@v2.14.0:docs/user-guide/sync-options.md` |
| ApplicationSet `syncPolicy.preserveResourcesOnDeletion` | ApplicationSet controller ≥0.2.0; bundled with Argo CD ≥2.3 | all | GA | `argoproj/applicationset@v0.2.0:docs/Application-Deletion.md`; `ARGO@v2.5.0:docs/operator-manual/applicationset/index.md` |
| ApplicationSet `syncPolicy.applicationsSync` (create-only, create-update, create-delete, sync) | ≥2.8 | all | GA | `…/Controlling-Resource-Modification.md` (absent @v2.7.0, present @v2.8.0) |
| `CreateNamespace=true` | ≥1.7 | all | GA | `ARGO@master:CHANGELOG.md` (v1.7.0 "Namespace Auto-Creation") |
| `managedNamespaceMetadata` | ≥2.6 | all | GA | `…/sync-options.md` (absent @v2.5.0, present @v2.6.0) |
| AppProject cluster-scoped allow/deny rules **by name** | ≥3.3 | all | GA | `ARGO@v3.2.0` vs `@v3.3.0:docs/user-guide/projects.md` |
| Helm hook mapping | core | all | GA | `ARGO@release-3.5:docs/user-guide/helm.md` |
| Progressive Sync / `deletionOrder` | — | TP since 1.8, not yet GA | TP | GitOps matrix |

#### OpenShift Container Platform (secrets)

| Capability | Version | Support level | Source |
|---|---|---|---|
| External Secrets Operator 0.1.0 | issued 2025-06-26 | TP | `OCPDOCS@enterprise-5.0:modules/external-secrets-operator-rn-0-1.adoc` |
| External Secrets Operator 1.0.0 | issued 2025-11-03 (upstream v0.19.0) | **GA.** Operator API renamed to `externalsecretsconfigs.operator.openshift.io` | `…/external-secrets-operator-rn-1-0.adoc` |
| ESO OCP compatibility | 1.0: OCP 4.20–4.22 · 1.1: 4.18–4.22 · 1.2: 4.19–5.0 · 1.3: 4.20–5.0 | GA | PLC. The docs live under `security/external_secrets_operator/` in enterprise-4.18 through 5.0, and are absent in 4.17 |
| Sealed Secrets | — | No Red Hat product or support statement found | see Q19 and Unverified |

### Answers to specific questions

1. **Versions.** See the Current versions table.
   - OCP 5.0 (2026-11-03).
   - RHDH 2.1 (2026-11-10); there is no 2.0.
   - OpenShift GitOps 1.22 (2026-09-30), shipping Argo CD 3.5.x (3.5.13 at 1.22.7).
   - RHOAI 3.6 (2026-12-16). Also supported: 3.5 (EUS) and 2.25 (EUS until 2027-04-26). The 3.x line restarted the architecture: no direct upgrade from 2.25, migration only from 2.25.4+, and an EUS every third GA.
   - Sources: PLC; `OCPDOCS@gitops-docs-1.22:modules/go-compatibility-and-support-matrix.adoc`; https://access.redhat.com/support/policy/updates/rhoai.

2. **Hardware profiles.**
   - 2.25: Technology Preview, hidden unless `disableHardwareProfiles: false`. When enabled they supersede accelerator profiles (the `disableHardwareProfiles` flag overrides `disableAcceleratorProfiles`).
   - 3.0 and later: no TP label and no disable flags. HardwareProfile is `infrastructure.opendatahub.io/v1`.
   - Creating or updating a `dashboard.opendatahub.io` AcceleratorProfile is **rejected** by the operator webhook, so hardware profiles are the only mechanism. Treat this as GA in 3.5/3.6, but that is an inference.
   - Sources: as in the matrix.

3. **MaaS.**
   - **Support:** TP in 3.2/3.3; GA from 3.4 per the MaaS repo; GA in 3.5 and 3.6 per KB-RHOAI. Not in 2.25.
   - **What it provides:**
     - API keys: `sk-oai-*`, stored as SHA-256 hashes in PostgreSQL, with a configurable TTL (default maximum e.g. 90 days) and revocation.
     - Access control: tier-based in 3.2/3.3. From 3.4 it is subscription-based: `MaaSSubscription` defines per-model token rate limits, enforced as Kuadrant TokenRateLimitPolicy by Limitador. `MaaSAuthPolicy` defines which groups or users can reach which models.
     - Model registration: `MaaSModelRef`, all in `maas.opendatahub.io/v1alpha1`.
     - Usage tracking: Limitador, Prometheus and Loki metrics, plus metering metadata (costCenter, organizationId).
     - Tenant isolation: multi-tenancy (`AITenant`, a per-tenant namespace, Gateway and maas-api) is **TP** in 3.6.
   - **Limitations:**
     - The backend can only be an `LLMInferenceService` (llm-d) or an `ExternalModel` (TP). The 3.3 docs say only the "Distributed inference with llm-d" runtime can be published as a MaaS endpoint. Plain `InferenceService` is not a listed kind.
   - **Dependencies:**
     - KServe.
     - Gateway API: a GatewayClass for `openshift.io/gateway-controller` and a Gateway named `maas-default-gateway` in `openshift-ingress`.
     - Kuadrant (Authorino plus Limitador) via Red Hat Connectivity Link: RHCL v1.2+ for MaaS v0.0.2; v1.3+ for v0.1.0+; **v1.5.0+ for RHOAI 3.6**; avoid RHCL 1.4.0 because of an auth-bypass bug.
     - PostgreSQL. From 3.4, RHCL is included in Red Hat AI SKUs for MaaS use only.
     - No 3scale references anywhere in the MaaS docs.
   - **How to enable it:** `spec.components.kserve.modelsAsService` in 3.3–3.4. That field is deprecated in 3.5 and later, replaced by `spec.components.aigateway.modelsAsAService.managementState: Managed`.
   - Sources: `ODHDOCS@main:modules/{maas-overview,prerequisites-for-installing-maas,enable-the-models-as-a-service-component}.adoc`; `ODHDOCS@v3.3:modules/deploy-models-using-dashboard-wizard.adoc`; `RHDS/models-as-a-service@rhoai-3.6:README.md`, `docs/content/{concepts/architecture.md,concepts/multi-tenancy.md,concepts/api-key-authentication.md,reference/crds/*.md,install/prerequisites.md,release-notes/index.md}`; `RHDS/rhods-operator@rhoai-3.5:api/components/v1alpha1/kserve_types.go`, `@rhoai-3.6:api/components/v1alpha1/aigateway_types.go`; KB-RHOAI.

4. **Llama Stack.**
   - **Support:** TP in 2.25, 3.0 and 3.3. KB-2.x now shows 2.25 as "Deprecated". **GA as "OGX" in 3.5** (Full Support phase only) **and in 3.6**. OGX needs PostgreSQL 14+.
   - **Deployment:** it is operator-based, enabled through the DataScienceCluster.
     - 2.25–3.4: `spec.components.llamastackoperator.managementState: Managed`, with CRD `LlamaStackDistribution` in `llamastack.io/v1alpha1` (shortName `llsd`).
     - 3.5 and 3.6: `spec.components.ogx`. The `llamastackoperator` field is deprecated. The operator (`RHDS/ogx-k8s-operator`) installs both `OGXServer` (`ogx.io/v1beta1`, used in the README examples) and the legacy `LlamaStackDistribution` (`llamastack.io/v1alpha1`).
   - Sources: `ODHDOCS@v2.25,v3.3:modules/overview-of-llama-stack.adoc`, `@v3.3:modules/activating-the-llama-stack-operator.adoc`; `RHDS/rhods-operator@rhoai-3.5:api/datasciencecluster/v2/datasciencecluster_types.go`, `@rhoai-3.6:api/components/v1alpha1/{ogx_types.go,llamastackoperator_types.go}`, `build/manifests-config.yaml`; `RHDS/ogx-k8s-operator@f6527e4e:config/crd/bases/`, `api/v1alpha1/groupversion_info.go`, `api/v1beta1/groupversion_info.go`, `README.md`; KB-RHOAI.

5. **Model serving.**
   - **2.25:** KServe Serverless (Knative plus Service Mesh) is the default and RawDeployment is optional; ModelMesh is deprecated.
   - **3.0 and later:** Serverless is removed. Only Raw ("standard") deployment exists for `InferenceService`, plus `LLMInferenceService` (llm-d, GA in 3.5/3.6, OCP 4.20+).
   - **vLLM CPU:**
     - Shipped and supported as "vLLM CPU ServingRuntime for KServe" only for non-x86 architectures: ppc64le/s390x in 2.x; the 3.x KB lists aarch64/ppc64le/s390x.
     - Since 3.3, an x86 template "vLLM CPU (x86) ServingRuntime for KServe - Tech Preview" is preinstalled. Treat x86 vLLM CPU as TP, not GA; it is not in the KB.
   - Sources: as in the matrix.

6. **Token auth on model endpoints.**
   - **Enabling it:** set `security.opendatahub.io/enable-auth: "true"` on the InferenceService (the dashboard's "Require token authentication" checkbox). The dashboard then creates SA `<name>-sa`, Role `<name>-view-role` (verbs `get` on `serving.kserve.io` `inferenceservices` or `llminferenceservices`, `resourceNames: [<name>]`), RoleBinding `<name>-view`, and a token Secret.
   - **How requests are authorized, by version:**
     - **3.x Raw InferenceService:** a kube-rbac-proxy sidecar. It authenticates the bearer token with a TokenReview, then runs a SubjectAccessReview for `get` on `serving.kserve.io/v1beta1 inferenceservices/<name>` in the model's namespace (SAR config generated into a ConfigMap). No Authorino is involved.
     - **2.25 Raw:** oauth-proxy (default) with `--openshift-sar` / `--openshift-delegate-urls` for the same `get` check; kube-rbac-proxy is opt-in via the `security.opendatahub.io/auth-proxy-type` annotation.
     - **2.25 Serverless:** an Authorino `AuthConfig` with `kubernetesTokenReview` plus `kubernetesSubjectAccessReview` (`get inferenceservices/<name>`).
     - **3.x LLMInferenceService:** a Kuadrant `AuthPolicy` (RHCL) with TokenReview (audience `https://kubernetes.default.svc`) plus SAR `get llminferenceservices/<name>`.
   - **Cross-namespace service account:** yes, RBAC alone should work. Create a Role in the model namespace granting `get` on that InferenceService and bind it to `system:serviceaccount:<other-ns>:<sa>`. Authorization is purely a SAR against the caller's identity. This is derived from source; I have not tested it.
   - **Caveats:** tokens must pass a TokenReview with the default API-server audience (kube-rbac-proxy is started without `--auth-token-audiences`). Network reachability is a separate concern.
   - Sources: `RHDS/kserve@rhoai-3.6:pkg/controller/v1beta1/inferenceservice/reconcilers/deployment/deployment_reconciler_odh.go` (`createSarCm`, args), `pkg/constants/constants_odh.go`; `RHDS/kserve@rhoai-2.25:pkg/controller/v1beta1/inferenceservice/reconcilers/deployment/deployment_reconciler.go`; `RHDS/odh-model-controller@rhoai-2.25:internal/controller/resources/template/authconfig_isvc_userdefined.yaml`; `RHDS/odh-model-controller@rhoai-3.6:internal/controller/resources/template/authpolicy_llm_isvc_userdefined.yaml`; `RHDS/odh-dashboard@rhoai-3.6:packages/model-serving/src/concepts/auth.ts`, `packages/kserve/src/deployUtils.ts`; brancz/kube-rbac-proxy README; `ODHDOCS@main:modules/enabling-authentication-and-authorization-for-llm-inference-service.adoc`.

7. **Workbenches.**
   - **Dashboard project list:**
     - The dashboard lists every Project the user can see, except `openshift-*`, `kube-*`, `default`, `system`, `openshift` and the dashboard namespace.
     - The Projects page **defaults to an "AI projects" filter**, which shows only namespaces labeled `opendatahub.io/dashboard: "true"`.
     - Projects created from the dashboard get that label, plus `kueue.openshift.io/managed: "true"` when Kueue is enabled. A namespace with the Kueue label rejects workloads, including Notebooks, that lack `kueue.x-k8s.io/queue-name`.
   - **Declarative Notebooks:** yes, in any namespace.
     - The odh-notebook-controller watches cluster-wide (no namespace restriction in the cache options).
     - The mutating and validating webhooks have no namespaceSelector.
     - Upstream docs document creating Notebooks with `oc` (their prerequisite is cluster-admin).
   - **Labels to mirror** from dashboard-created Notebooks: labels `app`, `opendatahub.io/odh-managed: "true"`, `opendatahub.io/dashboard: "true"`, and annotation `notebooks.opendatahub.io/inject-auth: "true"` (3.x). The archived ODH example still shows the 2.x `inject-oauth`.
   - Sources: `RHDS/odh-dashboard@rhoai-3.6:packages/k8s-core/src/projectUtils.ts`, `frontend/src/pages/projects/screens/projects/ProjectListView.tsx`, `frontend/src/api/k8s/{projects.ts,notebooks.ts}`, `backend/src/routes/api/namespaces/namespaceUtils.ts`; `RHDS/kubeflow@rhoai-3.6:components/odh-notebook-controller/{controllers/cache.go,config/webhook/manifests.yaml}`; `ODHDOCS@main:modules/api-workbench-creating.adoc`, `modules/overview-of-managing-workloads-with-kueue.adoc`.

8. **Template apiVersion.** `scaffolder.backstage.io/v1beta3` is supported, and it is the only version the scaffolder backend accepts. Sources: as in the matrix.

9. **Scaffolder actions.**
   - `fetch:template` and `catalog:register` are built in and always on.
   - `publish:github` and `publish:github:pull-request` are GA but **disabled by default**; enable `@backstage/plugin-scaffolder-backend-module-github`.
   - `publish:gitlab:merge-request` is TP and disabled.
   - Argo CD's `argocd:create-resources` was TP in 1.9 and is community-only in 1.10/2.1.
   - The preinstalled and default-enabled list is in `RHDHDOCS@release-<ver>:modules/extend_dynamic-plugins-reference/con-preinstalled-dynamic-plugins.adoc`: 19 plugins enabled in 2.1, 15 in 1.10, 16 in 1.9; no publish or Argo CD modules among them. The per-plugin support/default CSVs are `rhdh-supported-plugins.csv` and `rhdh-community-plugins.csv`, with the 1.10.8 → 2.1.1 diff in `ref-preinstalled-dynamic-plugin-changes-1-10-8-to-2-1-1.adoc`.

10. **Catalog discovery.**
    - **GitHub:** GitHub (`catalog-backend-module-github`) and GitHub Org are GA dynamic plugins, disabled by default, in 1.9, 1.10 and 2.1. `catalog.providers.github.<id>.catalogPath` accepts `*`, `**` or minimatch globs, e.g. `/groups/**/*.yaml`. That allows many catalog files per repo, but not together with `validateLocationsExist: true`.
    - **GitLab:** GitLab and GitLab Org are GA, disabled. There is **no glob**: `entityFilename` is a single file name per project at `/-/blob/<branch>/<file>`. With `useSearch: true` (needs GitLab Premium/Ultimate; available from RHDH 1.10) it registers every file named `entityFilename` found by the group search API, at any path.
    - The RHDH docs only show minimal provider config; the glob details come from upstream Backstage at the matching versions.
    - Sources: the CSVs; `RHDHDOCS@release-2.1:modules/shared/proc-enable-github-repository-discovery.adoc`; `BS@v1.54.0:docs/integrations/github/discovery.md`, `docs/integrations/gitlab/discovery.md`, `plugins/catalog-backend-module-gitlab/src/providers/GitlabDiscoveryEntityProvider.ts`; `BS@v1.45.0` has no `useSearch`.

11. **Frontend plugins.**
    - Argo CD: Community Support since 1.9; not Red Hat supported.
    - Kubernetes frontend: TP in 1.9/1.10, GA in 2.1 (backend GA throughout).
    - Topology: GA.
    - TechDocs: GA and enabled by default.
    - Sources: the CSVs and `ref-ga-plugins.adoc`.

12. **RBAC.** Yes, with some limits.
    - **Who can register entities:** controlled by `catalog.entity.create` and `catalog.location.create`, which are basic permissions. `catalog:register` calls `addLocation` with the **initiating user's credentials**, so the template runner needs those permissions.
    - **Which templates a user can run:**
      - The scaffolder looks templates up in the catalog with the caller's credentials. A `catalog.entity.read` conditional policy (rules `IS_ENTITY_KIND`, `HAS_LABEL`, `HAS_METADATA`, `HAS_ANNOTATION`, `HAS_SPEC`, `IS_ENTITY_OWNER`) therefore hides templates and prevents running them.
      - `scaffolder.task.create` is basic: all-or-nothing.
    - **Finer-grained conditions:**
      - `scaffolder.template.parameter.read` and `scaffolder.template.step.read` accept `HAS_TAG`, matched against `backstage:permissions.tags`.
      - `scaffolder.action.execute` accepts `HAS_ACTION_ID` and `HAS_{BOOLEAN,NUMBER,STRING}_PROPERTY`.
      - Task read/cancel accept `IS_TASK_OWNER`.
      - There is also `scaffolder.template.management`.
    - Sources: `RHDHDOCS@release-2.1:modules/shared/{ref-scaffolder-permissions,ref-catalog-permissions,ref-conditional-policy-plugin-examples,proc-share-software-templates-with-your-organization}.adoc`; `BS@v1.54.0:plugins/scaffolder-backend/src/service/{rules.ts,helpers.ts,router.ts}`, `plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/register.ts`, `plugins/catalog-backend/src/permissions/rules/index.ts`, `docs/features/software-templates/authorizing-scaffolder-template-details.md`.

13. **`${{ user.ref }}` / `${{ user.entity }}`.** Both are available, and both are resolved **server-side**.
    - At task creation, the backend takes `userEntityRef` from the authenticated credentials and fetches the User entity from the catalog with those credentials. It stores both as `spec.user`, which becomes the template context `user`.
    - `user.entity` requires a sign-in resolver that maps to a catalog User. Service principals get no ref.
    - The Backstage docs only document `user.entity`, but `user.ref` is in the context type.
    - RHDH docs do not mention either.
    - Sources: `BS@v1.54.0:plugins/scaffolder-backend/src/service/router.ts` (task creation), `…/scaffolder/tasks/NunjucksWorkflowRunner.ts` (TemplateContext), `docs/features/software-templates/writing-templates.md`.

14. **ApplicationSet generators and admin control.**
    - The git directory generator (with `exclude`) and the git files generator are core features. Doublestar globbing needs `applicationsetcontroller.enable.new.git.file.globbing: "true"`.
    - **templatePatch:** Argo CD ≥2.10; needs `goTemplate: true`; **cannot change `spec.project`**; upstream warns about injection from untrusted parameters.
    - **ApplicationSet in any namespace:** GA in GitOps 1.22 (TP 1.12–1.21). It needs `spec.applicationSet.sourceNamespaces` plus Applications-in-any-namespace, and the generated Applications land in the ApplicationSet's own namespace. SCM/PR generators are disabled unless `spec.applicationSet.scmProviders` is set, and tokenRef strict mode is on by default (1.21+).
    - **Upstream security guidance:** only admins may create or update ApplicationSets. If `project` is templated, admins must control every generator source.
    - **For admin-controlled templates:** keep ApplicationSets in `openshift-gitops`, hard-code `template.spec.project`, and let tenants contribute only data files through reviewed PRs.
    - Sources: `ARGO@release-3.5:docs/operator-manual/applicationset/{Generators-Git.md,Generators-Git-File-Globbing.md,Template.md,Security.md,Appset-Any-Namespace.md}`; `OCPDOCS@gitops-docs-1.22:argocd_application_sets/managing-app-sets-in-non-control-plane-namespaces.adoc` and its modules.

15. **Retention.**
    - **Resource annotations:** `argocd.argoproj.io/sync-options: Prune=false` (Argo CD ≥1.1). `Delete=false` keeps a resource when its Application is deleted (documented from 2.7; `helm.sh/resource-policy: keep` maps to it). Both are in every supported GitOps release.
    - **Application-level** `spec.syncPolicy.syncOptions: [Prune=false | Delete=false]` needs **Argo CD ≥3.4, i.e. GitOps 1.21+** (not 1.20).
    - **ApplicationSet `preserveResourcesOnDeletion: true`:** stops the `resources-finalizer.argocd.argoproj.io` finalizer from being added to generated Applications. Available since ApplicationSet v0.2.0, bundled in Argo CD 2.3+.
    - **`applicationsSync`** (create-only, create-update, create-delete, sync): Argo CD ≥2.8. Note that create-only and create-update do **not** stop Application deletion via ownerReferences when the ApplicationSet itself is deleted.
    - `deletionOrder` is part of Progressive Sync, which is TP in GitOps.
    - Sources: as in the matrix; `ARGO@release-3.5:docs/operator-manual/applicationset/{Controlling-Resource-Modification.md,Application-Deletion.md,Progressive-Syncs.md}`.

16. **Namespaces.**
    - `CreateNamespace=true` exists since Argo CD 1.7. `managedNamespaceMetadata` (≥2.6) requires `CreateNamespace=true` and is overridden by any Namespace manifest in the app. Auto-created namespaces are not tracked or deleted unless you add the tracking annotation.
    - **AppProject gotcha** (from source, untested): when a namespace is *new*, or `managedNamespaceMetadata` is set (every sync), a Namespace sync task is generated. That task goes through the AppProject permission check. So **Namespace must be allowed in `clusterResourceWhitelist`**, which you can restrict by name (e.g. `name: team1-*`) since Argo CD 3.3. An empty whitelist breaks namespace creation.
    - GitOps docs recommend extra RBAC (cluster-admin) for the default `openshift-gitops` controller when it manages cluster configuration.
    - Sources: `ARGO@release-3.5:docs/user-guide/sync-options.md`, `controller/sync.go` (`validateSyncPermissions`), `controller/sync_namespace.go`, `gitops-engine/pkg/sync/sync_context.go` (`autoCreateNamespace`); `OCPDOCS@gitops-docs-1.22:modules/configuring-permissions.adoc`.

17. **AppProject fields for tenants.**
    - `sourceRepos` and `destinations` (server/name plus namespace) are allow-lists, with `!` deny entries.
    - Cluster-scoped kinds use an **allow-list** (`clusterResourceWhitelist`), so an empty list permits none. `clusterResourceBlacklist` is also available.
    - Namespaced kinds use a **deny-list** (`namespaceResourceBlacklist`, or `namespaceResourceWhitelist`).
    - `sourceNamespaces` is used with apps in any namespace.
    - The `default` project starts out fully permissive (`*`); upstream shows how to lock it down.
    - Source: `ARGO@release-3.5:docs/user-guide/projects.md`.

18. **Helm hook mapping, confirmed.**
    - `pre-install` and `pre-upgrade` → `PreSync`; `post-install` and `post-upgrade` → `PostSync`; `pre-delete` → `PreDelete`; `post-delete` → `PostDelete`; `hook-weight` → sync-wave.
    - Rollback and test hooks are not supported.
    - If any Argo CD hook is present, all Helm hooks are ignored. Because Argo CD cannot tell install from upgrade, pre-install and pre-upgrade hooks run together on every sync.
    - Source: `ARGO@release-3.5:docs/user-guide/helm.md` ("Helm Hooks").

19. **Secrets.**
    - **External Secrets Operator for Red Hat OpenShift:** TP at 0.1.0 (2025-06-26), **GA at 1.0.0 (2025-11-03)**, current version 1.3.0. OCP support per version: 1.0 on 4.20–4.22; 1.1 on 4.18–4.22; 1.2 on 4.19–5.0; 1.3 on 4.20–5.0. The docs appear in OCP doc branches from 4.18 onward.
    - **Sealed Secrets:** I found no Red Hat product, operator or support statement. GitOps docs mention it only as an example third-party tool. The documented Red Hat paths are ESO and the Secrets Store CSI driver with Vault or AWS providers.
    - Sources: as in the matrix; `OCPDOCS@gitops-docs-1.22:modules/gitops-declarative-webhook-secrets-git-providers.adoc`, `modules/gitops-secrets-store-providers.adoc`.

### Unverified

- **RHOAI 3.4–3.6 docs text.** ODHDOCS was archived in March 2026 and no public RHOAI product-docs source exists; I checked GitHub search and the red-hat-data-services and opendatahub-io org repo lists. Support levels for 3.5/3.6 come from KB-RHOAI plus source code.
- **Explicit "GA" statement for hardware profiles in 3.x.** This is inferred from the removed TP admonition and the operator rejecting AcceleratorProfile. The KB has no hardware-profile row.
- **MaaS version discrepancies.**
  - 3.4 GA: only the MaaS repo says so (`release-notes/index.md`); KB only shows 3.5/3.6.
  - Version numbers: KB says MaaS 0.2.0 for both 3.5 and 3.6, while the repo says 3.5 = v0.2.1 and 3.6 = "TBD/Planned" (stale snapshot).
- **x86 vLLM CPU support level.** Only the template display name says "Tech Preview"; it is absent from KB.
- **Llama Stack in 2.25.** Docs at release said TP; KB-2.x now says "Deprecated". I did not find a reason or date for the change.
- **Cross-namespace SA access to an InferenceService** (Q6) and **CreateNamespace needing Namespace in `clusterResourceWhitelist`** (Q16). Both are derived from source code and not tested on a cluster.
- **Whether the default `openshift-gitops` controller can create namespaces without extra RBAC.** The docs only recommend cluster-admin for cluster-config use.
- **`Delete=false` code introduction.** 2.7 is the first tag where it is documented; I did not find the code PR.
- **Sealed Secrets support status.** KB 6116981 ("Can secrets be encrypted with OpenShift GitOps?") exists but is subscriber-only, so I could not read it.
- **RHDH release notes** (needed to confirm the support-level changes per release). They are not in the public repo; it points to an internal GitLab.
- **PLC data staleness.** Some PLC "type" fields contradict their own end dates (e.g. GitOps 1.19/1.20, ESO 1.0). I computed status from the dates. OCP 4.22 full-support end of 2026-12-31 is as reported by PLC.
