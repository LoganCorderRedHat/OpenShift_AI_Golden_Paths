# Environment discovery

Session 1 (WP0). Read-only discovery on 2026-12-18.

This repository is public, so cluster hostnames, domains, and user names are deliberately left out. Keep them in `spec/environment.md` only if that file stays out of public commits, or in a private location.

## Target cluster: RHDP sandbox

Commands used: `oc get`, `oc auth can-i`, `oc adm top nodes`, all read-only. Logged in as a cluster-admin user.

### Platform

| Item | Value | Source |
|---|---|---|
| OpenShift version | 4.22.25, channel `stable-4.22` | `oc get clusterversion` |
| Platform | AWS, highly available control plane and infrastructure | `oc get infrastructure cluster` |
| Nodes | 5 total: 3 control-plane+worker, 2 worker | `oc get nodes` |
| Instance types | 2× m5a.2xlarge (8 vCPU / 32 GiB), 3× m6a.4xlarge (16 vCPU / 64 GiB) | node labels |
| Architecture | amd64 (AMD EPYC instance families) | node info |
| Allocatable capacity | 61.5 vCPU, 238 GiB | node status |
| In use at discovery | about 2.3 vCPU, 30 GiB | `oc adm top nodes` |
| GPUs | None (no `nvidia.com/gpu` capacity, no GPU operators) | node status, CSVs |
| Network | OVN-Kubernetes | `oc get network.config cluster` |

The llm-cpu-serving README says its vLLM CPU runtime targets Intel x86, with AVX-512 preferred, and gives m6i.4xlarge as an example. These nodes are AMD (m5a/m6a). Whether the runtime works, and how fast, needs testing. See `docs/upstream-analysis.md`.

### Connectivity and registries

| Item | Value | Source |
|---|---|---|
| Connected or disconnected | Connected | catalog sources pull from `registry.redhat.io`; no proxy; no mirror sets |
| Cluster proxy | None | `oc get proxy cluster` |
| ImageDigestMirrorSet / ImageTagMirrorSet / ImageContentSourcePolicy | None | `oc get` |
| Image registry policy (`image.config`) | Not set (no allowed/blocked registries) | `oc get image.config cluster` |
| Operator catalogs | `redhat-operators`, `certified-operators`, `community-operators` (v4.22 indexes), all READY | `oc get catalogsource -n openshift-marketplace` |
| Internal mirror registry | None found | |

### Storage

| StorageClass | Provisioner | Default | Binding | Expansion |
|---|---|---|---|---|
| `gp3-csi` | `ebs.csi.aws.com` | yes | WaitForFirstConsumer | yes |
| `gp2-csi` | `ebs.csi.aws.com` | no | WaitForFirstConsumer | yes |

Block storage only (ReadWriteOnce). No RWX storage class.

### Authentication and identity

| Item | Value | Source |
|---|---|---|
| OAuth identity providers | One, type OpenID, backed by Red Hat build of Keycloak | `oc get oauth cluster` |
| Keycloak | `Keycloak` CR and a `KeycloakRealmImport` (realm `sso`) in namespace `keycloak` | `oc get keycloak,keycloakrealmimport -A` |
| OpenShift users | 1 | `oc get users` |
| OpenShift groups | None | `oc get groups` |

Keycloak could serve as both the Developer Hub sign-in provider and the source of team groups for ownership checks. It has no groups yet.

### TLS

| Item | Value |
|---|---|
| cert-manager | Installed (1.21.0) |
| ClusterIssuers | `letsencrypt-production-aws-fallback`, `zerossl-production-aws`, both Ready |
| Default ingress certificate | Secret `cert-manager-ingress-cert`, issued by cert-manager |

Routes on the default ingress domain get a publicly trusted certificate.

### Operators present before this project

| Operator | Version | Channel | Namespace |
|---|---|---|---|
| cert-manager Operator for Red Hat OpenShift | 1.21.0 | stable-v1 | cert-manager-operator |
| OpenShift Lightspeed Operator | 2.0.3 | stable | openshift-lightspeed |
| Red Hat build of Keycloak Operator | 26.4.19-opr.1 | stable-v26.4 | keycloak |

### Prerequisites

At the start of discovery, none of the core products were installed. The only CRDs present were cert-manager's and `istiocsrs.operator.openshift.io`. An administrator then installed the three core operators during the session. The brief doesn't let agents install operators.

| Component | Status |
|---|---|
| Red Hat OpenShift GitOps | **Installed by admin:** 1.23.0, channel `latest`, all namespaces |
| Red Hat Developer Hub | **Installed by admin:** 2.1.0, channel `fast-2.1`, all namespaces |
| Red Hat OpenShift AI | **Installed by admin:** 3.6.0, channel `stable-3.x` |
| Secrets management | **None** (no External Secrets, Sealed Secrets, or Vault). Decision 2 |
| Red Hat Connectivity Link, LeaderWorkerSet | Not installed. Only needed for llm-d / Models-as-a-Service (decision 3) |
| GPU stack (NFD, NVIDIA GPU Operator) | Not installed; no GPUs |
| OpenShift Pipelines | Not installed |

### OpenShift GitOps 1.23.0

| Item | Value | Source |
|---|---|---|
| Argo CD version | v3.6.7 | GitOps CSV description |
| CSV maturity | GA, created 2026-12-11 | CSV metadata |
| Instances | `openshift-gitops` (default), phase Available | `oc get argocd -A` |
| SSO | Dex with OpenShift OAuth | ArgoCD CR |
| Argo CD RBAC | `system:cluster-admins` and `cluster-admins` → `role:admin`; no default policy for others | ArgoCD CR |
| ApplicationSet source namespaces | None (ApplicationSets only in `openshift-gitops`) | ArgoCD CR |
| Controller cluster permissions | **Corrected in session 2:** cluster-wide read, plus write on a fixed list that includes namespaces, ClusterRoles/ClusterRoleBindings (with `bind` and `escalate`), and PersistentVolumes. Namespaced resources only in namespaces labeled `argocd.argoproj.io/managed-by`. Session 1's "read-only" reading was wrong (`docs/decisions.md` #20) | `oc auth can-i --as=<controller SA>` |
| AppProjects | `default` only (fully permissive) | `oc get appproject -A` |
| Applications / ApplicationSets | None | |

### Red Hat Developer Hub 2.1.0

| Item | Value | Source |
|---|---|---|
| Instance | `Backstage` CR `example` in `rhdh-operator` (operator sample), Deployed and Running | `oc get backstage -A` |
| Images | `registry.redhat.io/rhdh/rhdh-hub-rhel10`, `lightspeed-core/lightspeed-stack-rhel9` sidecar, `rhel10/postgresql-18` | pod specs |
| Database | Local (operator-managed StatefulSet) | CR spec |
| Route | Enabled, on the default ingress domain | `oc get route` |
| Dynamic plugins | Product defaults (`dynamic-plugins.default.yaml`) plus the AI assistant frontend and backend | ConfigMap `backstage-dynamic-plugins-example` |
| Sign-in | **None configured** (`auth.providers: {}`) | ConfigMap `backstage-appconfig-example-default-appconfig` |
| Registered scaffolder actions | Not checked: no sign-in or static token configured. Per the docs, the GitHub publish module is GA but **disabled by default** | compat |

### Red Hat OpenShift AI 3.6.0

| Item | Value |
|---|---|
| DSCInitialization | `default-dsci`, Ready |
| DataScienceCluster | `default-dsc`, API `v3` (storage; `v2` served, deprecated) |
| Managed components | `aiHub`, `aipipelines`, `dashboard` (standard), `data` (feature store), `kserve`, `mcplifecycleoperator`, `mlflowoperator`, `ogx`, `ray`, `trainer`, `trustyai`, `workbenches` |
| Removed components | `aigateway` (incl. `modelsAsAService`), `databaseservice`, `kueue`, `sparkoperator`, deprecated `llamastackoperator` |
| Readiness | Ready except `trainer` (still not ready after 15 minutes; not needed). KServe dependency conditions for confidential containers and `LLMInferenceService` fail because Connectivity Link and LeaderWorkerSet aren't installed; those features aren't used |
| KServe settings | `rawDeploymentServiceConfig: Headless`; NIM managed |
| Workbench namespace | `rhods-notebooks` |
| vLLM CPU runtime templates | `vllm-cpu-x86-runtime-template` ("vLLM CPU (x86) ServingRuntime for KServe - Tech Preview"); `vllm-cpu-runtime-template` (ppc64le/s390x) |
| Internal image registry | Managed; `openshift/tools:latest` imagestream present (RAG and virtual-agent ingestion need it) |

CRDs the Quickstart charts use:

| CRD | Served versions |
|---|---|
| `inferenceservices.serving.kserve.io` | v1beta1 |
| `servingruntimes.serving.kserve.io` | v1alpha1 |
| `notebooks.kubeflow.org` | v1, v1alpha1, v1beta1 |
| `datasciencepipelinesapplications.datasciencepipelinesapplications.opendatahub.io` | v1 |
| `hardwareprofiles.infrastructure.opendatahub.io` | v1, v1alpha1 |
| `llamastackdistributions.llamastack.io` | **not installed** |
| `ogxservers.ogx.io` | v1beta1 |

## Local Developer Hub (rhdh-local)

Used for offline template testing. See `tests/rhdh-dry-run/README.md`.

| Item | Value |
|---|---|
| Source | [redhat-developer/rhdh-local](https://github.com/redhat-developer/rhdh-local) at commit `9bbe02d` |
| Image | `quay.io/rhdh-community/rhdh:2.1.0` (community build) |
| Plugin catalog index | `quay.io/rhdh/plugin-catalog-index:2.1` |
| Started with | `compose.yaml` + `compose.intelligent-assistant-disabled.override.example.yaml` |

### Registered scaffolder actions (30)

From `GET /api/scaffolder/v2/actions` with rhdh-local's default plugin configuration:

| Group | Actions |
|---|---|
| Catalog | `catalog:annotate`, `catalog:fetch`, `catalog:register`, `catalog:scaffolded-from`, `catalog:template:version`, `catalog:timestamping`, `catalog:write` |
| Fetch | `fetch:plain`, `fetch:plain:file`, `fetch:template`, `fetch:template:file` |
| Filesystem | `fs:delete`, `fs:readdir`, `fs:rename` |
| GitHub | `github:actions:dispatch`, `github:autolinks:create`, `github:branch-protection:create`, `github:deployKey:create`, `github:environment:create`, `github:issues:create`, `github:issues:label`, `github:pages:enable`, `github:repo:create`, `github:repo:push`, `github:webhook`, `publish:github`, `publish:github:pull-request` |
| Other | `debug:log`, `debug:wait`, `regex:replace` |

Not registered with this default configuration: any GitLab action (including `publish:gitlab:merge-request`), any Argo CD action, any Kubernetes action, and `fs:write`-style community actions. Anything beyond this list requires enabling a dynamic plugin.

These are rhdh-local's defaults, not necessarily the product defaults on the cluster. Re-run `tests/rhdh-dry-run/list-actions.sh` against the cluster's Developer Hub once it's installed.

## Outstanding discovery items

| Item | Blocked by |
|---|---|
| Registered scaffolder actions and Git integrations on the cluster's Developer Hub | Sign-in and a static API token aren't configured yet (decision 13) |
| Argo CD health checks for `Notebook` and `OGXServer` | Need a test Application (session 2 or 4) |
| Existing hardware profiles and model endpoints | Not checked in detail; no InferenceServices exist yet |
| InferenceService token auth across namespaces | Session 5 test (decision 3) |
| Secrets mechanism | Not installed; decision 2 |
| Git provider and organization for the deployments repository | `spec/environment.md` B2 not filled in (decision 1) |
| vLLM CPU runtime on AMD (m5a/m6a) nodes, including whether they have AVX-512 | Session 4 test (decision 17) |
