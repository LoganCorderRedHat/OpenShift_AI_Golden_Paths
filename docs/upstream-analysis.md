# Upstream analysis

Session 1 (WP0), 2026-12-18. Read-only analysis of the upstream Quickstarts and the existing Developer Hub templates, at pinned versions.

## Pinned versions

| Upstream | Pin | Notes |
|---|---|---|
| [rh-ai-quickstart/llm-cpu-serving](https://github.com/rh-ai-quickstart/llm-cpu-serving) | commit `3c82804eb51d7525a5ee470e2dd0a169f6ae55d7` (2026-09-02) | No releases exist |
| [rh-ai-quickstart/RAG](https://github.com/rh-ai-quickstart/RAG) | tag `v0.2.47` (`a57760e90f92d5f78b34ac3b1318103fb965e2e4`) | Tag equals `main` at analysis time |
| [rh-ai-quickstart/ai-virtual-agent](https://github.com/rh-ai-quickstart/ai-virtual-agent) | tag `v1.1.19` (`81f173c8572d37f2c4cccd11cf42b385894d0912`) | `main` (`c50b5ea4`) only adds a DSPA storage `region` value; the default branch is `dev` (older) |
| [redhat-developer/aiquickstarttemplates](https://github.com/redhat-developer/aiquickstarttemplates) | commit `3a9c289fab44f18a671f2e251517e33123a5a314` (2026-02-21) | No license file |

## Method

- Each repository was cloned at its pin into a scratch directory and read. No upstream Makefiles, scripts, or application code were run.
- Charts were rendered with `helm template` (Helm v4.2.2) using default values plus the variants named in each section, and linted with `helm lint`.
- Citations are `path:line` at the pinned commit. Subchart citations name the subchart version from `Chart.lock`.
- The three Quickstart sections were produced by research agents and spot-checked against the source. The aiquickstarttemplates section was verified by running the templates (see below).

## Summary

| | llm-cpu-serving | RAG | ai-virtual-agent |
|---|---|---|---|
| Stated OpenShift AI | ≥ 3.4.0 (tested 3.4.0) | not stated (images tagged 2.25) | ≥ 2.19 |
| Stated OpenShift | ≥ 4.16.24 (tested 4.21.8) | 4.18+ or 4.16+ (docs disagree) | 4.16+ |
| OpenShift AI components | KServe (Standard), Workbenches, Llama Stack operator (`LlamaStackDistribution`), Gen AI Playground (Early Access flag) | KServe (raw), Workbenches, Data Science Pipelines | Data Science Pipelines (always), KServe (raw), Workbenches (optional) |
| Chart published to a Helm repo | No (git path `helm/`) | No (`deploy/helm/rag`, subcharts from `ai-architecture-charts`) | No (`deploy/cluster/helm`, subcharts from `ai-architecture-charts`) |
| Cluster-scoped resources | None | None (optional `tenant/bootstrap` ClusterRole) | ClusterRoleBinding to `system:auth-delegator` per namespace; Oracle SCC if enabled |
| User-facing authentication | Workbench: controller-injected auth (3.x) or oauth-proxy (2.x) | **None** on the Streamlit UI | oauth-proxy with **no SAR** (any cluster user gets in) |
| Model endpoint authentication | Disabled | Disabled (local); `tls_verify: false` default (remote) | Disabled (local) |
| Static or public credentials | API key `sk-automation-workspace-setup` hardcoded in two places | `rag_password`, `s4admin/s4secret` defaults | `rag_password`, `storageadmin/storagesecret` defaults |
| Runtime internet downloads | Seed docs from four third-party sites; embedder models from Hugging Face / CDN | Gated Meta Llama models (HF token); sample PDFs cloned from GitHub; embedder models | Models (HF token); Tavily/SerpApi calls by MCP tools |
| Supports an external model endpoint | No (AnythingLLM points at the local predictor) | Yes (`global.models.<key>.url`) | Yes (`global.models.<key>.url`) |
| Works under Argo CD as-is | No | No | No |
| Recommended packaging | Vendored, patched copy of the chart | Wrapper chart vendoring `rag` 0.2.47 + subcharts, with post-render patches | Wrapper chart vendoring the umbrella chart + subcharts, with post-render patches |

## Cross-cutting findings

1. **None of the three charts deploys cleanly through Argo CD unchanged.** Every one has Jobs that are immutable or non-idempotent, missing sync ordering, and operator-mutated resources that drift. Every one needs a vendored or wrapper chart. See each section's "Argo CD compatibility" table.
2. **None creates or labels its namespace.** Upstream uses `oc new-project` / `oc create namespace` plus labels outside Helm. This maps directly onto the platform ApplicationSet (A3).
3. **Authentication and isolation are weak everywhere.** Unauthenticated model endpoints, static default credentials, no NetworkPolicies for internal services, and (virtual agent) almost no server-side authorization on mutating APIs. A5 exceptions or patches are needed per app; see `docs/decisions.md`.
4. **Secrets travel in values.** Hugging Face tokens, API keys, and passwords are passed as Helm values or plaintext env. A `lookup`-guarded `huggingface-secret` in the shared `llm-service` subchart always renders under Argo CD and overwrites externally managed copies (`llm-service.secret.enabled: false` avoids it).
5. **Mutable image tags** (`latest`, `pg17`, `tools:latest`, `keinos/sqlite3:latest`) with `imagePullPolicy: Always` appear in all three, some hardcoded in templates.
6. **Disconnected installs need more than image mirroring:** model weights, embedder models, seed documents, and SaaS tool APIs are fetched at runtime.

## OpenShift AI 3.6 compatibility (target cluster)

The cluster runs OpenShift AI 3.6.0, newer than any version the Quickstarts were tested on. Checked on the cluster, read-only:

| Dependency | On 3.6.0 | Impact |
|---|---|---|
| `serving.kserve.io` InferenceService v1beta1, ServingRuntime v1alpha1 | Present | OK |
| `kubeflow.org` Notebook v1 | Present | OK |
| `datasciencepipelinesapplications.opendatahub.io` v1 | Present | OK |
| `infrastructure.opendatahub.io` HardwareProfile | Present (v1, v1alpha1) | OK |
| `datasciencecluster.opendatahub.io/v2` (probed by llm-cpu-serving) | Served (v3 is the storage version) | The chart takes its RHOAI 3.x branch, as intended |
| **`llamastack.io` LlamaStackDistribution** | **Not present.** 3.6 has an `ogx` DSC component and `ogxservers.ogx.io` instead | llm-cpu-serving's Gen AI Playground (`playground.yaml`, plus the `rag-seed` Job that feeds it) fails to apply. RAG and ai-virtual-agent run Llama Stack as a plain Deployment by default and are unaffected |

## Corrections to `spec/reference.md` A7

A7 was written before this analysis. These points supersede it:

| A7 says | Actually |
|---|---|
| llm-cpu-serving: `rag-seed-job.yaml` (with its ServiceAccount, Role, and RoleBinding) uses pre-install/pre-upgrade hooks | The hooked resources are the ServiceAccount, Role, RoleBinding, **and ConfigMap**. The `rag-seed` **Job itself has no hook** |
| llm-cpu-serving: AnythingLLM workbench behind oauth-proxy | Only on RHOAI 2.x. On 3.x the chart uses `notebooks.opendatahub.io/inject-auth` and the controller injects the proxy |
| RAG: `platform/bootstrap` deploys cluster-wide resources and custom plugins | `platform/bootstrap` **doesn't exist**; `platform/` and `infra/` only ever contained a README. The "custom plugins" are planned OpenShift console plugins, never implemented |

---

## redhat-developer/aiquickstarttemplates (3a9c289f)

The repository has Developer Hub templates for `llm-cpu-serving`, `enterprise-rag-chatbot`, `ai-virtual-agent`, `it-self-service-agent`, `ai-observability-summarizer`, and `generic-ai-quickstart`. This section covers the first three.

### Verified by running them: the templates fail on RHDH 2.1.0

All three templates were dry-run against Red Hat Developer Hub 2.1.0 (community build, via rhdh-local) using the scaffolder dry-run API. Every one is rejected before any step runs:

```
Invalid input passed to action fetch:template, instance requires property "url",
instance is not allowed to have the additional property "content"
```

Cause: their file-generation steps pass the file body through a `content:` input to `fetch:template`. In Backstage, `fetch:template` requires `url` and has no `content` input (`backstage/backstage` `plugins/scaffolder-backend/src/scaffolder/actions/builtin/fetch/template.ts`, input schema). A known-good control template passes on the same instance, so the failure isn't caused by the test setup.

Reproduce with `tests/rhdh-dry-run/check-upstream-templates.sh`.

### How they're designed

| | llm-cpu-serving | enterprise-rag-chatbot | ai-virtual-agent |
|---|---|---|---|
| Steps | `fetch:plain` (upstream repo) → 4× `fetch:template` → `publish:github` → `catalog:register` | `fetch:plain` → 7× `fetch:template` → `publish:github` → `catalog:register` | `fetch:plain` → 4× `fetch:template` → `publish:github` → `catalog:register` |
| Deployment | None. Generates a deploy script and Helm values into a new repo | Same, plus local podman-compose | Same |
| Target cluster | Free-text `openshiftCluster` URL and `namespace` | Same | Same, plus a `hasClusterAdmin` checkbox |
| Owner | `OwnerPicker` allowing any Group **or User** | Same | Same |

### Problems, beyond not running

- **Credentials published to Git (RAG).** The template takes `githubToken`, `s3AccessKey`, and `s3SecretKey` as plain form parameters, writes them into a plaintext `Secret` manifest under `rag/manifests/`, and publishes the result to a new GitHub repository.
- **Credentials as plain parameters (virtual agent).** `huggingfaceToken`, `externalLLMApiKey`, and `webSearchApiKey` are form parameters written to a `.env` file. Upstream's `.gitignore` excludes `.env`, which probably keeps it out of the published repo, but the values still appear in task parameters.
- **Arbitrary images (CPU).** The `vllmImage` parameter lets the user pick any container image (default `quay.io/rh-aiservices-bu/vllm-cpu-openai-ubi9:latest`).
- **Stale prerequisites (CPU).** The template claims OpenShift AI 2.16.2+ and asks users to confirm Service Mesh and Serverless. The current chart needs OpenShift AI 3.4+ and uses KServe Standard mode.
- **One repository per application, location chosen by the user.** This conflicts with the central deployments repository and trust boundaries in A3.
- **No license file.** Copying code requires the maintainers' permission (decision 10).

### What's reusable

Parameter ideas and descriptions only. Model and size options, help text, and catalog metadata are useful references. The deployment model, steps, and skeleton content aren't.

---

## llm-cpu-serving (3c82804e)

Repository: https://github.com/rh-ai-quickstart/llm-cpu-serving at commit `3c82804eb51d7525a5ee470e2dd0a169f6ae55d7` (2026-09-02, merge of PR #40). All citations are `path:line` at that commit. I rendered the chart with `helm template t ./helm -n tenant-a` (Helm v4.2.2), once with defaults and once with `--api-versions datasciencecluster.opendatahub.io/v2`. `helm lint` passes, with one INFO note about the missing icon. The repo has no example values file, no CI workflows, no `.github/` directory and no chart dependencies.

### Corrections to the "already known" baseline

| Baseline claim | What the code actually does |
|---|---|
| `rag-seed-job.yaml` hooks the SA, Role, RoleBinding and Job | The **Job `rag-seed` has no hook annotation** (`helm/templates/rag-seed-job.yaml:147-172`). The hooked resources are the ServiceAccount, Role, RoleBinding **and a ConfigMap `rag-seed-script`** (`:5-9`, `:14-18`, `:27-31`, `:43-47`). The rendered output confirms that `rag-seed` is a regular release resource. |
| The workbench uses oauth-proxy | The oauth-proxy sidecar is rendered **only when `datasciencecluster.opendatahub.io/v2` is absent**, which means RHOAI 2.x (`helm/templates/workbench.yaml:98-157`). On RHOAI 3.x the chart sets `notebooks.opendatahub.io/inject-auth: 'true'` and relies on the controller injecting the proxy (`workbench.yaml:6-10`). |
| "an API service" | This is only a ClusterIP Service `anythingllm-api-internal` (`helm/templates/anythingllm-api-service.yaml`) plus a static API-key Secret (`helm/templates/anythingllm-api.yaml:6-18`). There is no separate workload. |
| "a playground" | This is a `LlamaStackDistribution` CR plus its ConfigMap (`helm/templates/playground.yaml`). |
| "a modelcar OCI model image" | The chart deploys no resource for it. It is referenced as `storageUri: oci://...` (`helm/values.yaml:11`), and a dashboard "connection" Secret repeats the same URI as a hardcoded value (`helm/templates/modelcar-dataconnection.yaml:12`). |

### 1. What it deploys and the upstream install procedure

**Summary.** The repo is an "Assistant to the HR Representative" demo (`README.md:1-17`). It serves TinyLlama-1.1B-Chat through a vLLM CPU KServe `InferenceService` packaged as an OCI modelcar. Two chat front ends sit on top: AnythingLLM running as an OpenShift AI workbench (`Notebook` CR), and the RHOAI Gen AI Studio Playground backed by a `LlamaStackDistribution`. Two one-shot Jobs scrape four public web pages into each front end's RAG store, and one of those Jobs also creates an AnythingLLM workspace with a system prompt (`helm/templates/NOTES.txt:3-4`).

**Upstream install procedure (README):**

| Step | Source | Notes |
|---|---|---|
| Clone the repo | `README.md:83-88` | |
| (Optional) edit `storageClassName` in `helm/values.yaml` | `README.md:90-95` | The default `gp3-csi` is AWS-specific (`helm/values.yaml:25`). |
| (Optional) add `LD_PRELOAD=/usr/lib64/libomp.so` to `helm/templates/servingruntime.yaml` | `README.md:97-110` | This means editing a **template**. No values key exists, and the current template has no `LD_PRELOAD` env (`servingruntime.yaml:34-36`). |
| `oc new-project ${PROJECT}` | `README.md:112-118` | Done outside Helm. It also creates the `admin` RoleBinding for the requesting **User**, which the `rag-seed` Job depends on (see section 4). |
| `helm install ${PROJECT} helm/ --namespace ${PROJECT}` | `README.md:120-124` | No required `--set` inputs. |
| Wait for pods | `README.md:126-138` | Expected pods: `anythingllm-0` 3/3, `anythingllm-seed-*` Completed, `tinyllama-1b-cpu-predictor-*` 2/2. The listed predictor name does not match the chart's ISVC name `tinyllama`, so the README output is stale. |
| Dashboard clicks for the Playground: needs the **Early Access "Playground" feature enabled**, then Gen AI studio → Playground → project → Knowledge tab → **enable RAG** | `README.md:146-153` | Enabling the feature flag is a dashboard/admin setting outside the chart. The RAG toggle is a manual step per user. The README's project name `tinyllama-cpu-demo` is stale (`README.md:150,166`). |
| Dashboard clicks for AnythingLLM: Data Science Projects → project → open the workbench → pick the pre-created workspace | `README.md:163-174` | |
| Uninstall with `helm uninstall` | `README.md:185-188` | This leaves behind the hook resources and the PVC (`helm.sh/resource-policy: keep`, `helm/templates/workbench-pvc.yaml:6`). |

`helm/Makefile:1-14` offers an alternative path: `helm install vllm-cpu . --namespace llm-cpu-serving --create-namespace --set username=$(oc whoami) --wait --timeout 10m`. The `username` value it sets is **never used by any template**. `helm/values.yaml:1-3` claims it sets the workbench owner annotation, but `workbench.yaml:19` hardcodes `opendatahub.io/username: quickstart@redhat.com`.

The model image build (`model-image/Containerfile`) is not documented in the README and no automation in the repo builds it.

### 2. Chart inventory

`helm/Chart.yaml:1-4`: `apiVersion: v2`, `name: vllm-cpu`, `version: 1.0.0`. There is no `appVersion`, **no dependencies or subcharts**, and no `Chart.lock`. The chart is not published to any Helm or OCI repository; it is installed from the git path `helm/`.

| Template | Contents |
|---|---|
| `helm/templates/_helpers.tpl:1-7` | Defines `app_domain` using `lookup` of `operator.openshift.io/v1 IngressController openshift-ingress-operator/default`, falling back to `example.com`. **It is never referenced** (grep finds no `include "app_domain"`), so it is dead code. |
| `helm/templates/NOTES.txt` | Post-install message only. |
| `helm/templates/anythingllm-api.yaml` | ServiceAccount `anythingllm` (`:1-4`) and Secret `anythingllm-api` holding a static API key (`:6-18`). |
| `helm/templates/anythingllm-api-service.yaml` | ClusterIP Service `anythingllm-api-internal`, port 3001, selector `app: anythingllm`. |
| `helm/templates/anythingllm-networkpolicy.yaml` | NetworkPolicy `anythingllm-access` (ingress only). |
| `helm/templates/anythingllm-secret.yaml` | Secret `tinyllama-vllm-cpu`, the AnythingLLM env config. |
| `helm/templates/inferenceservice.yaml` | InferenceService `{{ .Values.model.name }}`. |
| `helm/templates/servingruntime.yaml` | ServingRuntime `vllm-cpu`. |
| `helm/templates/modelcar-dataconnection.yaml` | Secret `tinyllama-10-on-quayio` (URI connection). |
| `helm/templates/workbench-pvc.yaml` | PVC `anythingllm`. |
| `helm/templates/workbench.yaml` | Notebook `anythingllm`. |
| `helm/templates/playground.yaml` | ConfigMap `llama-stack-config` and LlamaStackDistribution `lsd-genai-playground`. |
| `helm/templates/init_job.yaml` | Job `anythingllm-seed` (no hook). |
| `helm/templates/rag-seed-job.yaml` | Hooked SA, Role, RoleBinding and ConfigMap, plus the **un-hooked** Job `rag-seed`. |

**Values that matter** (`helm/values.yaml`):

| Key | Default | Used at | Notes |
|---|---|---|---|
| `username` | `""` (`:3`) | **nowhere** | Dead value. |
| `images.vllmRuntime` | `registry.redhat.io/rhaii/vllm-cpu-rhel9@sha256:cf6577f6…` (`:6`) | `servingruntime.yaml:32` | |
| `images.llamaStack` | `registry.redhat.io/rhoai/odh-llama-stack-core-rhel9@sha256:d0375eb3…` (`:7`) | `rag-seed-job.yaml:159` only | It does **not** set the LSD server image. |
| `images.anythingllm` | `quay.io/rh-aiservices-bu/anythingllm-workbench:1.9.1` (`:8`) | `workbench.yaml:17,68,96` | The tag is parsed with `splitList ":"`, which would break if a digest reference is used (see the disconnected section). |
| `model.storageUri` | `oci://quay.io/rh-aiservices-bu/tinyllama:1.0` (`:11`) | `inferenceservice.yaml:39` | Not linked to the connection Secret URI (`modelcar-dataconnection.yaml:12`). |
| `model.name` | `tinyllama` (`:12`) | ISVC name, `--served-model-name`, AnythingLLM base path, LSD config | `LOCAL_AI_MODEL_PREF` is hardcoded to `tinyllama` (`anythingllm-secret.yaml:18`) and does not follow this value. |
| `model.maxModelLen` | `2048` (`:13`) | `servingruntime.yaml:26` | |
| `model.maxOutputTokens` | `512` (`:14`) | `playground.yaml:162` | AnythingLLM's token limit is a separate hardcoded `512` (`anythingllm-secret.yaml:19`). |
| `resources.inference.*` | req 2 CPU / 8Gi, lim 8 CPU / 8Gi (`:16-23`) | `inferenceservice.yaml:31-37` | Only the ISVC resources are configurable. |
| `storageClassName` | `gp3-csi` (`:25`) | `workbench-pvc.yaml:18` | Setting it to `""` renders `storageClassName:` (null), which selects the default StorageClass (tested). |
| `aiLifecoach.workspace.name` / `.systemPrompt` | (`:27-68`) | `init_job.yaml:25,67` | |
| `rag.seedDocuments` | 4 public URLs (`:70-79`) | `init_job.yaml:27`, `rag-seed-job.yaml:165` | `--set-json 'rag.seedDocuments=[]'` renders cleanly (`SEED_URL=""`, `SEED_DOCS="[]"`). Setting it to `null` renders `"null"`, which would crash `seed.py`. |

### 3. Rendered resources

There are 18 resources in both renders and **no cluster-scoped resources**: no Namespace, ClusterRole, ClusterRoleBinding, SCC or Route. Only the NetworkPolicy sets `metadata.namespace` explicitly (`anythingllm-networkpolicy.yaml:6`). Every name is fixed and has no release-name prefix, so only one install fits per namespace.

| Kind (apiVersion) | Name | Scope | Hook | Notes |
|---|---|---|---|---|
| NetworkPolicy (networking.k8s.io/v1) | `anythingllm-access` | Namespaced | – | See section 12. |
| ServiceAccount (v1) | `anythingllm` | Namespaced | – | Used by the Notebook (`workbench.yaml:234`). |
| Secret (v1) | `anythingllm-api` | Namespaced | – | Static key; also labelled as a dashboard connection. |
| Secret (v1) | `tinyllama-vllm-cpu` | Namespaced | – | AnythingLLM `envFrom` (`workbench.yaml:93-95`). |
| Secret (v1) | `tinyllama-10-on-quayio` | Namespaced | – | `uri-v1` connection, referenced by the ISVC annotation (`inferenceservice.yaml:15`). |
| ConfigMap (v1) | `llama-stack-config` | Namespaced | – | Llama Stack `config.yaml`. |
| PersistentVolumeClaim (v1) | `anythingllm` | Namespaced | – | 5Gi RWO, `helm.sh/resource-policy: keep`. |
| Service (v1) | `anythingllm-api-internal` | Namespaced | – | ClusterIP 3001 → pods labelled `app: anythingllm`. |
| Job (batch/v1) | `anythingllm-seed` | Namespaced | **none** | `quay.io/curl/curl`. |
| Job (batch/v1) | `rag-seed` | Namespaced | **none** | Llama Stack core image; SA `rag-seed`. |
| InferenceService (serving.kserve.io/v1beta1) | `tinyllama` | Namespaced | – | `deploymentMode: Standard`, auth disabled. |
| LlamaStackDistribution (llamastack.io/v1alpha1) | `lsd-genai-playground` | Namespaced | – | `distribution.name: rh-dev`, `exposeRoute: false`. |
| Notebook (kubeflow.org/v1) | `anythingllm` | Namespaced | – | 2 containers on RHOAI 3.x (the controller adds a third), 3 containers on RHOAI 2.x. |
| ServingRuntime (serving.kserve.io/v1alpha1) | `vllm-cpu` | Namespaced | – | |
| ServiceAccount (v1) | `rag-seed` | Namespaced | pre-install,pre-upgrade, weight -2 | |
| ConfigMap (v1) | `rag-seed-script` | Namespaced | pre-install,pre-upgrade, weight -1 | `seed.py`. |
| Role (rbac/v1) | `rag-seed-role` | Namespaced | pre-install,pre-upgrade, weight -2 | `list rolebindings` (`rag-seed-job.yaml:19-22`). |
| RoleBinding (rbac/v1) | `rag-seed-rolebinding` | Namespaced | pre-install,pre-upgrade, weight -2 | Subject SA `rag-seed` with **no `namespace` field** (`:32-34`). Kubernetes accepts this in a RoleBinding (it resolves to the binding's namespace). |

The only difference between the two renders is inside the Notebook. With DSC v2 present you get `inject-auth` and no oauth-proxy container. Without it you get `inject-oauth` plus the oauth-proxy container, which mounts volumes `oauth-config` and `tls-certificates` (`workbench.yaml:137-141`). Those volumes are **not defined** in the chart's volume list (`workbench.yaml:235-248`); the RHOAI 2.x notebook controller is expected to inject them.

### 4. Helm hooks

| Resource | Hook | Weight | Delete policy | Source |
|---|---|---|---|---|
| ServiceAccount `rag-seed` | pre-install,pre-upgrade | -2 | before-hook-creation | `rag-seed-job.yaml:1-9` |
| Role `rag-seed-role` | pre-install,pre-upgrade | -2 | before-hook-creation | `:11-22` |
| RoleBinding `rag-seed-rolebinding` | pre-install,pre-upgrade | -2 | before-hook-creation | `:24-38` |
| ConfigMap `rag-seed-script` | pre-install,pre-upgrade | -1 | before-hook-creation | `:40-145` |

**Under plain Helm.** These four objects are created before the release resources, and the regular Job `rag-seed` consumes them. Because hook resources are not part of the release manifest, `helm uninstall` leaves all four behind.

**Under Argo CD.** `pre-install` and `pre-upgrade` both map to **PreSync**, `hook-weight` maps to sync-wave, and `before-hook-creation` maps to `BeforeHookCreation`. All four objects are therefore deleted and recreated on **every** sync: manual, automated, and each self-heal sync. Frequent self-heal syncs are likely because of webhook drift on the Notebook and ISVC (section 16). Argo does not track or prune these objects as normal app resources, and whether they are removed when the Application is deleted needs verifying. Creating a SA, Role, RoleBinding or ConfigMap is idempotent, so the churn itself is harmless. One exception: if the `rag-seed` pod is still running when a sync recreates the SA, its bound token is invalidated. The pod only calls the Kubernetes API at startup, so the risk is low.

**What the seed job actually does.** The Job `rag-seed` is not a hook, but it is the consumer. It runs `python3 /scripts/seed.py` in the Llama Stack core image (`rag-seed-job.yaml:158-160`) and does the following:

1. Reads its SA token and lists **RoleBindings in its own namespace** through `https://kubernetes.default.svc` (`:57-70`). It takes the first RoleBinding whose `roleRef.name == 'admin'` and that has a subject of `kind: User` (`:72-80`). If none exists it raises `RuntimeError`, the Job fails, and with `backoffLimit: 0` it does not retry (`:82-83`, `:152`).
2. Computes `sha256(username)[:32]` as the vector-store name (`:85`). A comment says this is the same name the Gen AI Playground backend auto-provisions per user (`:98-100`).
3. Polls `http://lsd-genai-playground-service.<ns>.svc.cluster.local:8321/v1/version` forever, with no deadline (`:88-96`, `:163`).
4. Finds or creates that vector store (`:101-115`), lists existing files (`:117`), then fetches each seed URL from the **public internet** with a `Mozilla/5.0` User-Agent, strips the HTML, truncates to 60,000 characters, uploads the text as a file and indexes it (`:120-143`).

**Idempotency of the seed job.** It is mostly idempotent: it reuses the vector store by name and skips filenames that are already uploaded (`:132-134`). If an upload succeeds but indexing fails, a re-run skips that file forever. It seeds **only one user's** store (the first admin User found), so other users of the Playground get no seeded documents.

**GitOps impact.** A namespace created by Argo CD or Developer Hub usually has no User subject bound to `admin`. For example, it may bind a Group, or only the Argo CD service accounts. In that case `rag-seed` fails and the Application shows Degraded.

### 5. Plain Jobs without hooks

| Job | What it does | Source |
|---|---|---|
| `anythingllm-seed` | `curl` image, `set -eu`. Loops forever every 10 s until `GET http://anythingllm-api-internal.<ns>:3001/api/v1/system` with the bearer key returns 200 (`init_job.yaml:39-49`). Then: `POST /workspace/new` (`:53-54`); slug parsing or lookup, failing if no slug is found (`:57-62`); `POST /workspace/<slug>/update` with `openAiPrompt` (`:66-67`); `POST /document/upload-link` for each seed URL, so **the AnythingLLM pod** fetches the URLs (`:69-75`). `backoffLimit: 0`, `restartPolicy: Never` (`:6,9`). No resources, no `activeDeadlineSeconds`, no `ttlSecondsAfterFinished`. | `helm/templates/init_job.yaml` |
| `rag-seed` | Described in section 4. No resources, no deadline, no TTL. | `helm/templates/rag-seed-job.yaml:147-172` |

**Idempotency of `anythingllm-seed`.** It is **not idempotent**, despite the comment "Create workspace (idempotent)" (`init_job.yaml:53`). In AnythingLLM v1.9.1, `Workspace.new` appends a random 8-digit suffix when the slug already exists (Mintplex-Labs/anything-llm `v1.9.1` `server/models/workspace.js:187-193`, checked outside this repo). A re-run therefore creates a duplicate workspace, and the `upload-link` calls re-ingest the documents.

**Risks under Argo CD:**
- **Immutable spec.** Any change to `aiLifecoach.workspace.*`, `rag.seedDocuments`, `images.llamaStack` or the release namespace changes `spec.template`. The sync then fails with "field is immutable" unless `Replace=true` or `Force=true` is used, and either option re-runs the Job (duplicate workspaces for AnythingLLM).
- **Completed Jobs persist.** No TTL is set, which avoids the Argo "recreate after TTL" loop. The flip side is that the Jobs never re-run. That matters because the LSD has no declared storage (section 13): if Llama Stack storage is ephemeral, a pod restart loses the Playground RAG data and nothing re-seeds it.
- **No deadline.** If AnythingLLM or LSD never becomes ready (wrong key, image pull failure, NetworkPolicy), the Job runs forever. Health stays Progressing and blocks any later sync wave or PostSync hook a wrapper might add.
- **One failure is final.** `backoffLimit: 0` turns a single transient failure (for example a third-party site returning 403 inside `seed.py`) into a permanently Degraded Job.
- **No resources.** Neither Job sets requests or limits, so a tenant `ResourceQuota` that requires them will reject both Jobs unless a `LimitRange` supplies defaults.

### 6. Cluster-scoped and privileged requirements

- **No ClusterRole, ClusterRoleBinding, SCC, or cluster-scoped object** is rendered (rendered output, 18 namespaced kinds).
- **No `securityContext` anywhere.** There is no `runAsUser`, `privileged`, `capabilities`, `hostPath`, `hostNetwork`, `nodeSelector` or `tolerations` (grep finds nothing). Pods rely on SCC defaulting, and nothing requests elevated privilege, so restricted-v2 is expected to admit every pod. The only special volume is a memory-backed `emptyDir` on `/dev/shm` (`workbench.yaml:87-88,239-241`), which restricted-v2 allows.
- **Arbitrary-UID concerns, to verify:**
  - `keinos/sqlite3:latest` (`workbench.yaml:159`) is a third-party image. It must write to `/opt/app-root/src/anythingllm/storage/anythingllm.db` on the shared PVC (`:179`, `:209-222`) while running as the namespace's assigned UID.
  - `quay.io/curl/curl` only needs network access.
- **Namespaced RBAC.** The Role `rag-seed-role` grants `list rolebindings` (`rag-seed-job.yaml:19-22`), which lets the Job pod read every RoleBinding subject (usernames) in the namespace. Creating that Role is subject to RBAC escalation checks, so the Argo CD controller identity needs `list rolebindings` in the namespace. An AppProject `namespaceResourceWhitelist` that excludes Role/RoleBinding would block the sync.
- **README claim.** `README.md:72-74` says "Standard user. No elevated cluster permissions required." That is true for the chart itself. However, enabling the Playground feature (`README.md:148`) is a dashboard or cluster-level setting.

### 7. Required CRDs, operators, labels and annotations

| API | Kind | Template | Provided by |
|---|---|---|---|
| `serving.kserve.io/v1beta1` | InferenceService | `inferenceservice.yaml:2-3` | RHOAI KServe (single-model serving). Uses `oci://` modelcar storage. |
| `serving.kserve.io/v1alpha1` | ServingRuntime | `servingruntime.yaml:1-2` | RHOAI KServe. |
| `kubeflow.org/v1` | Notebook | `workbench.yaml:2-3` | RHOAI workbenches (ODH and Kubeflow notebook controllers). |
| `llamastack.io/v1alpha1` | LlamaStackDistribution | `playground.yaml:133-134` | RHOAI Llama Stack operator component. The fields `spec.network.allowedFrom.namespaces` and `spec.network.exposeRoute` (`:142-146`) must exist in the installed CRD version (verify). |
| `datasciencecluster.opendatahub.io/v2` | (capability probe only) | `workbench.yaml:6,98` | Detected, not created. Present means the RHOAI 3.x path. |
| `operator.openshift.io/v1` IngressController | (`lookup` in unused helper) | `_helpers.tpl:2-3` | Not effective. |

**Objects referenced but not created by the chart:**
- HardwareProfile `default-profile` in `redhat-ods-applications` (`inferenceservice.yaml:13-14`). The annotation `opendatahub.io/hardware-profile-resource-version: '20020372'` (`:12`) is a resourceVersion copied from the author's cluster.
- Dashboard connection types `uri-v1` (`modelcar-dataconnection.yaml:8`) and `anythingllm-generic-openai` (`anythingllm-secret.yaml:10`, `anythingllm-api.yaml:13`). The second is non-standard, and both Secrets share the display name "vLLM CPU TinyLlama".
- A workbench ImageStream `anythingllm-workbench` in the release namespace, implied by `opendatahub.io/notebook-image-name`, `workbench-image-namespace` and `last-image-selection` (`workbench.yaml:12-13,17`). It is not created; the pod uses the image directly.
- ConfigMap `workbench-trusted-ca-bundle`, marked `optional: true` (`workbench.yaml:242-247`). It is normally created by RHOAI.
- ServingRuntime template `vllm-cpu`, referenced only as annotation metadata (`servingruntime.yaml:10-11`).

**Resource labels and annotations the chart sets:**
- `opendatahub.io/dashboard: 'true'` on the ISVC, ServingRuntime, all three Secrets, the PVC, the Notebook, the llama-stack ConfigMap and the LSD (for example `inferenceservice.yaml:20`, `servingruntime.yaml:15`, `workbench.yaml:23`, `playground.yaml:7,139`).
- On the ISVC (`inferenceservice.yaml:5-22`):
  - `opendatahub.io/genai-asset: 'true'` (exposes the model to Gen AI Studio)
  - `opendatahub.io/genai-use-case`
  - `opendatahub.io/model-type: generative`
  - `opendatahub.io/connections: tinyllama-10-on-quayio`
  - `security.opendatahub.io/enable-auth: 'false'`
  - `serving.kserve.io/deploymentMode: Standard`
  - `networking.knative.dev/visibility: cluster-local`
- On the Notebook: `opendatahub.io/odh-managed: 'true'` (`workbench.yaml:24`).

**Namespace labels.** The chart creates and labels **no namespace**. The README says the chart deploys "An OpenShift AI Project" (`README.md:21`), but that is not true: it uses `oc new-project`. `opendatahub.io/dashboard=true` on the namespace and `modelmesh-enabled` are not referenced anywhere (grep). Whether the project appears in the RHOAI project list without the namespace label must be verified on the cluster.

### 8. Images

| Image | Tag / digest | Registry | Digest-pinned | Used by | Configurable |
|---|---|---|---|---|---|
| `registry.redhat.io/rhaii/vllm-cpu-rhel9` | `@sha256:cf6577f6d526561651df5390aad916c53820a18a1659e3fb39c1c5a62aef0e3c` | registry.redhat.io | Yes | ServingRuntime `kserve-container` (`servingruntime.yaml:32`) | Yes, `images.vllmRuntime` (`values.yaml:6`) |
| `registry.redhat.io/rhoai/odh-llama-stack-core-rhel9` | `@sha256:d0375eb3cb815b9e750efaee4809715b3ebf64a126ca179dc3da8b9b1f36443a` | registry.redhat.io | Yes | Job `rag-seed` (`rag-seed-job.yaml:159`) | Yes, `images.llamaStack` (`values.yaml:7`) |
| `quay.io/rh-aiservices-bu/anythingllm-workbench` | `1.9.1` | quay.io | No | Notebook main container and `JUPYTER_IMAGE` env (`workbench.yaml:68,96`), `imagePullPolicy: Always` (`:83`) | Yes, `images.anythingllm` (`values.yaml:8`) |
| `registry.redhat.io/openshift4/ose-oauth-proxy` | `@sha256:4bef31eb993feb6f1096b51b4876c65a6fb1f4401fee97fa4f4542b6b7c9bc46` | registry.redhat.io | Yes | Notebook oauth-proxy, **RHOAI 2.x render only** (`workbench.yaml:142`) | No (hardcoded) |
| `keinos/sqlite3` | `latest` | Docker Hub (unqualified short name, resolved by node `registries.conf`) | No | Notebook sidecar `anythingllm-automation` (`workbench.yaml:159`) | No (hardcoded) |
| `quay.io/curl/curl` | none (implicit `latest`) | quay.io | No | Job `anythingllm-seed` (`init_job.yaml:12`) | No (hardcoded) |
| `quay.io/rh-aiservices-bu/tinyllama` (modelcar) | `1.0` | quay.io | No | ISVC `storageUri` (KServe modelcar) | Partly: `model.storageUri` (`values.yaml:11`), but the connection Secret hardcodes the same URI (`modelcar-dataconnection.yaml:12`) |
| LSD server image | chosen by the operator for `distribution.name: rh-dev` (`playground.yaml:176-177`) | operator-defined | n/a | LlamaStackDistribution pod | No chart value |
| kube-rbac-proxy (RHOAI 3.x) | injected by the notebook controller | operator-defined | n/a | Notebook pod | No chart value |
| Build-time only: `quay.io/redhat-ai-services/huggingface-downloader:latest`, `registry.access.redhat.com/ubi9/ubi-minimal:9.4` | `latest` / `9.4` | quay.io / registry.access.redhat.com | No | `model-image/Containerfile:2,14` | n/a |

### 9. Runtime downloads

| What | Who fetches it, and when | Source |
|---|---|---|
| **Model weights.** Baked into the modelcar image at **build time** by downloading `TinyLlama/TinyLlama-1.1B-Chat-v1.0` from Hugging Face (optional `HF_TOKEN` build arg), then copied into `ubi-minimal` under `/models/` with `USER 1001`. At runtime the kubelet pulls the image from quay.io. | Build time: `model-image/Containerfile:2-22` | No runtime download is expected. vLLM loads `/mnt/models` (`servingruntime.yaml:21-22`), and `HF_HOME=/tmp/hf_home` is set (`inferenceservice.yaml:41-42`). `HF_HUB_OFFLINE` is not set (verify). |
| **Seed documents.** Four third-party URLs: mihcm.com, crosscheckcompliance.com, online.law.pitt.edu, hsi.com. | The `rag-seed` pod (`rag-seed-job.yaml:120-143`), and the **AnythingLLM pod** through `/document/upload-link` triggered by `anythingllm-seed` (`init_job.yaml:69-75`) | `values.yaml:70-79`. The content is uncontrolled and can change, block bots, or disappear. |
| **AnythingLLM native embedder** `Xenova/all-MiniLM-L6-v2`. Downloaded on first embed from the transformers.js default host (huggingface.co) with fallback `https://cdn.anythingllm.com/support/models/`, then cached under `STORAGE_DIR/models` (on the PVC). | The AnythingLLM pod on first use. `EMBEDDING_ENGINE=native` (`anythingllm-secret.yaml:15`). | AnythingLLM v1.9.1 `server/utils/EmbeddingEngines/native/index.js:8,30,36-41,138-142` (outside this repo). Whether the workbench image pre-caches the model: not found. |
| **Llama Stack embedding model** `ibm-granite/granite-embedding-125m-english` via `inline::sentence-transformers`. | The LSD pod on first use, unless the `rh-dev` image bundles it (verify) | `playground.yaml:24-26,108-117` |
| Llama Stack `remote::huggingface` datasetio and `remote::model-context-protocol` tool runtime | Only when used | `playground.yaml:64-70,82-84` |
| Kubernetes API (`https://kubernetes.default.svc`) | The `rag-seed` pod | `rag-seed-job.yaml:65-70` |
| pip or npm installs | **Not found.** All scripts use preinstalled tools: curl/sh, sqlite3, python3 with `llama_stack_client` in the image. | |
| Telemetry | AnythingLLM `DISABLE_TELEMETRY=true` (`anythingllm-secret.yaml:14`). Llama Stack telemetry: not configured. | |

### 10. Application authentication

| Endpoint | How it is exposed | Auth |
|---|---|---|
| AnythingLLM UI (workbench) | No Route in the chart. Exposure is created by the RHOAI notebook controller (verify: the gateway path `/notebook/<ns>/anythingllm` matches `--ServerApp.base_url`, `workbench.yaml:64`). | RHOAI 3.x: `notebooks.opendatahub.io/inject-auth: 'true'`, so auth is controller-injected (`workbench.yaml:6-7`). RHOAI 2.x: oauth-proxy with `--openshift-sar` `get notebooks/anythingllm` in the namespace and `--email-domain=*` (`:143-156`). Jupyter token and password are blanked (`:59-65`). Direct pod ports 8888 and 3001 **bypass the proxy** and are allowed by the NetworkPolicy from the same namespace and from `redhat-ods-applications` (`anythingllm-networkpolicy.yaml:15-39`). |
| AnythingLLM API (`anythingllm-api-internal:3001`, ClusterIP) | In-cluster only | Bearer API key **`sk-automation-workspace-setup`**. It is static, public in the repo, and hardcoded in two places: Secret `anythingllm-api.yaml:17` (base64) and the sidecar SQL `workbench.yaml:204,221`, which inserts it directly into AnythingLLM's SQLite `api_keys` table. Any pod in the namespace can drive the AnythingLLM admin API. |
| Model endpoint (`tinyllama-predictor.<ns>.svc`) | Cluster-internal. `Standard` mode; no `networking.kserve.io/visibility: exposed`, so no route is expected. | **No token auth**: `security.opendatahub.io/enable-auth: 'false'` (`inferenceservice.yaml:7`). Clients send none: `LOCAL_AI_API_KEY: ''` (`anythingllm-secret.yaml:17`) and `VLLM_API_TOKEN_1: fake` (`playground.yaml:30,163-164`). Reachable by any pod the cluster NetworkPolicies allow; the chart adds none for the predictor. |
| Llama Stack (`lsd-genai-playground-service:8321`) | `exposeRoute: false`, `allowedFrom: [<release ns>]` (`playground.yaml:142-146`). Users reach it through the RHOAI Gen AI Studio. | No `server.auth` in `config.yaml` (`playground.yaml:130-131`). Access control depends on the operator-created NetworkPolicy and the dashboard backend (verify). |

### 11. Secrets

No `randAlphaNum`, `randAscii`, `genPrivateKey` or similar appears anywhere. `lookup` appears **only** in the unused `app_domain` helper (`_helpers.tpl:2-3`). Under Argo CD it would return empty and fall back to `example.com`, but it has no effect because nothing calls it. All Secrets are static, so no perpetual diffs come from generated values.

| Secret | Contents (decoded) | How it is generated | Source |
|---|---|---|---|
| `anythingllm-api` | `key=sk-automation-workspace-setup` | Static base64, not a value. Duplicated in the sidecar SQL, so overriding the Secret alone breaks the Job. | `anythingllm-api.yaml:6-18`; `workbench.yaml:204,221` |
| `tinyllama-vllm-cpu` | `DISABLE_TELEMETRY=true`, `EMBEDDING_ENGINE=native`, `LLM_PROVIDER=localai`, `LOCAL_AI_API_KEY=""`, `LOCAL_AI_MODEL_PREF=tinyllama`, `LOCAL_AI_MODEL_TOKEN_LIMIT=512`, `VECTOR_DB=lancedb`; `stringData.LOCAL_AI_BASE_PATH=http://<model.name>-predictor.<ns>.svc.cluster.local/v1` | Static `data` plus a templated `stringData`. Argo CD normalizes `stringData` for diffing, so no diff is expected (verify). | `anythingllm-secret.yaml:13-22` |
| `tinyllama-10-on-quayio` | `URI=oci://quay.io/rh-aiservices-bu/tinyllama:1.0` | Static base64, **not linked to `model.storageUri`** | `modelcar-dataconnection.yaml:11-12` |
| Controller-provided (RHOAI 2.x path): `oauth-config` (`cookie_secret`), `tls-certificates` | Not in the chart | Expected from notebook controller injection | `workbench.yaml:137-148` |

### 12. Networking

- **Routes, Ingresses, HTTPRoutes:** none in the chart (rendered output). Exposure relies on RHOAI (workbench) and the dashboard (Playground).
- **NetworkPolicy `anythingllm-access`** (`anythingllm-networkpolicy.yaml`):
  - `podSelector: app: anythingllm`, `policyTypes: [Ingress]` (`:10-14`).
  - Allows TCP 3001, 8888 and 8443 from the namespace `kubernetes.io/metadata.name: redhat-ods-applications`, which is **hardcoded** (`:16-27`).
  - Allows the same ports from the release namespace (`:28-39`).
  - No egress rules.
  - Whether it lets the RHOAI 3.x gateway (in another namespace) reach the proxy port depends on the NetworkPolicies the notebook controller creates (verify). It also depends on the `app: anythingllm` Notebook label propagating to the pod, which the Service selector needs too (`anythingllm-api-service.yaml:9-10`).
- **LSD network:** `allowedFrom.namespaces: [<release ns>]`, `exposeRoute: false` (`playground.yaml:142-146`). The operator creates any resulting NetworkPolicy (verify).
- **No NetworkPolicy for the predictor or the Jobs.** A tenant default-deny policy would break AnythingLLM → predictor, LSD → predictor, Job → LSD, dashboard → LSD, and all internet egress.
- **External egress required:**
  - Image registries: registry.redhat.io, quay.io, docker.io.
  - The four seed-document hosts (`values.yaml:73-79`).
  - huggingface.co or cdn.anythingllm.com for the AnythingLLM embedder, and huggingface.co for the granite embedder if it is not bundled.
- **Internal:** kubernetes.default.svc (`rag-seed`).

### 13. Storage

| PVC | Size | Access mode | StorageClass | Notes |
|---|---|---|---|---|
| `anythingllm` | 5Gi (`workbench-pvc.yaml:17`) | ReadWriteOnce, Filesystem (`:13-14,19`) | `{{ .Values.storageClassName }}`, default `gp3-csi` (AWS EBS CSI) (`values.yaml:25`) | `helm.sh/resource-policy: keep` (`:6`). Mounted at `/opt/app-root/src` by AnythingLLM and the sqlite sidecar (`workbench.yaml:84-86,168-170`). Holds the AnythingLLM DB, LanceDB, and the embedder model cache. |

- **LSD:** no storage declared in the CR (`playground.yaml:141-179`). The data paths are under `/opt/app-root/src/.llama/distributions/rh/` (`playground.yaml:38,63,88,92,95`). Whether the operator defaults to ephemeral storage needs verifying; if it does, Playground RAG data is lost on restart.
- **vLLM:** no PVC; the model comes from the modelcar image, which uses node image and ephemeral storage. The README calls for "Storage: 5Gi" (`README.md:50,57`).
- On non-AWS clusters, `gp3-csi` usually does not exist and the PVC stays Pending unless the value is overridden.

### 14. Hardware

| Container | Requests | Limits | Configurable | Source |
|---|---|---|---|---|
| ISVC predictor (`kserve-container`) | 2 CPU / 8Gi | 8 CPU / 8Gi | Yes, `resources.inference.*` | `values.yaml:16-23`; `inferenceservice.yaml:31-37` |
| Notebook `anythingllm` | 2 CPU / 8Gi | 3 CPU / 8Gi | No | `workbench.yaml:30-36` |
| Notebook `anythingllm-automation` (sqlite) | 50m / 64Mi | 100m / 128Mi | No | `workbench.yaml:161-167` |
| Notebook `oauth-proxy` (RHOAI 2.x only) | 100m / 64Mi | 100m / 64Mi | No | `workbench.yaml:99-105` |
| LSD `llama-stack` | 250m / 500Mi | 2 CPU / 12Gi | No | `playground.yaml:169-175` |
| Job `anythingllm-seed` | none | none | No | `init_job.yaml:10-13` |
| Job `rag-seed` | none | none | No | `rag-seed-job.yaml:157-168` |
| Controller-injected (kube-rbac-proxy, KServe modelcar sidecar and init) | controller-defined | controller-defined | – | verify |

- **Totals.** Chart-declared totals on RHOAI 3.x come to about **4.3 CPU / 16.6Gi requested** and **13.1 CPU / 28.1Gi limits**, excluding injected sidecars and the Jobs. The README's "minimum 2 cores / 4Gi" (`README.md:45-50`) understates this.
- **vLLM tuning.** `VLLM_CPU_KVCACHE_SPACE` is `2` in the runtime (`servingruntime.yaml:35-36`) and `4` in the ISVC env (`inferenceservice.yaml:43-44`).
- **Hardware profile.** The ISVC sets `opendatahub.io/hardware-profile-name: default-profile` and `hardware-profile-namespace: redhat-ods-applications` (`inferenceservice.yaml:13-14`). The Notebook has no hardware-profile annotation, only `last-size-selection: Small` and an empty `accelerator-name` (`workbench.yaml:14,18`). The ServingRuntime has empty accelerator annotations (`servingruntime.yaml:5,9`).
- **Scheduling.** There are no nodeSelectors, tolerations or arch constraints; the Notebook has `affinity: {}` (`workbench.yaml:28`). The README says the runtime is built for **Intel x86**, with AVX512 preferred, and gives m6i.4xlarge as an example (`README.md:61-62`). Nothing in the chart enforces this.

### 15. Product version requirements

| Requirement | Source |
|---|---|
| OpenShift 4.16.24 or later; tested on 4.21.8 | `README.md:66,81` |
| OpenShift AI 3.4.0 or later; tested on 3.4.0 | `README.md:67,81` |
| "Dependencies for Single-model server: OpenShift Service Mesh, OpenShift Serverless" | `README.md:68-70`. This looks stale: the ISVC uses `serving.kserve.io/deploymentMode: Standard`, with `RawDeployment` commented out (`inferenceservice.yaml:12,17`). Verify which mode RHOAI 3.4 applies and whether Serverless is needed. |
| Gen AI Studio Playground Early Access feature enabled | `README.md:148` |
| RHOAI 3.x vs 2.x workbench auth branch, chosen by whether `datasciencecluster.opendatahub.io/v2` exists | `workbench.yaml:6-10,98` |
| vLLM runtime-version annotation `v0.18.0` | `servingruntime.yaml:7` |
| AnythingLLM workbench 1.9.1 | `values.yaml:8` |
| Llama Stack config schema `version: "2"`, `distro_name: rh`; LSD `distribution.name: rh-dev` | `playground.yaml:11-12,176-177` |
| x86 Intel CPU, AVX512 optional | `README.md:61` |

### 16. Argo CD compatibility summary

| # | Problem | Evidence | Suggested fix |
|---|---|---|---|
| 1 | Hooked SA, Role, RoleBinding and ConfigMap become PreSync hooks, deleted and recreated on every sync and not tracked or pruned normally. | `rag-seed-job.yaml:5-9,14-18,27-31,43-47` | Acceptable as-is, since it is harmless churn. Cleaner option: vendor the chart (13 small templates) and drop the hook annotations so these become normal resources at sync-wave -1. Values cannot remove the annotations, and the chart is not in a Helm repo, so a wrapper subchart cannot override them either. Use a vendored copy, or a Kustomize/CMP post-render patch. |
| 2 | `anythingllm-seed` is a plain Job: immutable spec, never re-runs, runs forever without a deadline, has no resources, `backoffLimit: 0`, and re-running it creates duplicate workspaces. | `init_job.yaml:1-75`; AnythingLLM `workspace.js:187-193` | Convert it to a `PostSync` hook with `BeforeHookCreation`, or name it with a hash of its inputs. Make the script look up the workspace by name before creating it and skip documents already present. Add `activeDeadlineSeconds`, `backoffLimit` > 0 and resources. Avoid `Replace=true` unless the script is idempotent. |
| 3 | `rag-seed` is a plain Job with the same immutability, deadline and resource issues. It **needs a namespace RoleBinding `admin` → `kind: User`** and seeds only that one user's vector store. | `rag-seed-job.yaml:57-83,147-172` | Have the RHDH template or ApplicationSet create the tenant's `admin` RoleBinding for the requesting user, or patch the script to take the username from a value or env. If Llama Stack storage is ephemeral, run it as an idempotent PostSync hook so each sync re-seeds. Add a deadline, retries and resources. |
| 4 | `lookup` in `_helpers.tpl` | `_helpers.tpl:1-7` | Unused; no action needed. Delete it in the vendored copy for clarity. |
| 5 | Static, public API key in two unlinked places | `anythingllm-api.yaml:17`; `workbench.yaml:204,221` | Patch the sidecar to read the key from the Secret via env. Generate a per-tenant key outside Helm (RHDH template, External Secrets, or a sealed Secret). Do **not** use `randAlphaNum`. |
| 6 | Hardcoded `redhat-ods-applications` | `inferenceservice.yaml:13`; `anythingllm-networkpolicy.yaml:20` | Fine on RHOAI. Parameterize it in the vendored copy if Open Data Hub (`opendatahub` namespace) must be supported. |
| 7 | Resources created outside Helm: the namespace (`oc new-project` / `--create-namespace`), no `opendatahub.io/dashboard` namespace label, the implicit User `admin` RoleBinding, the Playground feature flag | `README.md:112-118,148`; `Makefile:9` | Create the Namespace with labels, plus the RoleBinding, in a tenant-bootstrap app or via `managedNamespaceMetadata` with `CreateNamespace=true`. The feature flag is a cluster prerequisite. |
| 8 | Ordering: the Jobs need AnythingLLM or LSD ready; the ISVC needs the ServingRuntime; the Notebook needs the PVC, SA and Secret. Everything is in wave 0, and the Jobs poll forever. | rendered output | Add sync waves: wave 0 for Secrets, ConfigMaps, PVC, SA, Service, NetworkPolicy and ServingRuntime; wave 1 for ISVC, Notebook and LSD; Jobs as PostSync or wave 2. |
| 9 | CRD readiness: InferenceService, ServingRuntime, Notebook and LlamaStackDistribution CRDs must already exist (RHOAI KServe, workbenches and Llama Stack operator components Managed). | section 7 | Treat them as cluster prerequisites in a separate platform app. Use `SkipDryRunOnMissingResource=true` only if operators install in the same sync. |
| 10 | Health checks: Argo CD ships a built-in check for `serving.kserve.io/InferenceService`. Checks for `kubeflow.org/Notebook` and `llamastack.io/LlamaStackDistribution` in the installed OpenShift GitOps version must be verified; without them those CRs report Healthy immediately. Jobs use Argo's built-in Job health. | – | Add `resource.customizations.health.<group_kind>` Lua checks for Notebook (ready replicas or conditions) and LSD (status phase), after inspecting live status fields. |
| 11 | Mutating-webhook and dashboard drift. The Notebook webhook injects a proxy container, volumes and env. Dashboard Stop/Start adds `kubeflow-resource-stopped`. On the ISVC, the hardware-profile webhook may inject resources or scheduling, the connection annotation may rewrite `storageUri`, and `spec.predictor.model.name: ''` may be defaulted (`inferenceservice.yaml:30`). | `workbench.yaml`; `inferenceservice.yaml:12-15,30` | Use `ignoreDifferences` (jqPathExpressions or `managedFieldsManagers`) with `RespectIgnoreDifferences=true`, or ServerSideApply/ServerSideDiff. Drop the stale `hardware-profile-resource-version` annotation in the vendored copy. Confirm the exact fields on a live cluster. |
| 12 | The `.Capabilities.APIVersions.Has "datasciencecluster.opendatahub.io/v2"` switch | `workbench.yaml:6,98` | Argo CD passes the destination cluster's API versions to `helm template`, so it works in-cluster. Offline CI renders need `--api-versions datasciencecluster.opendatahub.io/v2`, or they render the RHOAI 2.x oauth-proxy branch, which has undefined volumes. |
| 13 | `helm.sh/resource-policy: keep` on the PVC | `workbench-pvc.yaml:6` | Decide the tenant-teardown policy. Add `argocd.argoproj.io/sync-options: Delete=false` explicitly if retention is wanted, or remove the annotation. Verify how the installed Argo CD treats the Helm annotation. |
| 14 | Values coupling bugs: `model.name` does not update `LOCAL_AI_MODEL_PREF` or the connection names; `model.storageUri` does not update the connection URI; `username` is unused; the README's `LD_PRELOAD` needs a template edit. | `anythingllm-secret.yaml:18`; `modelcar-dataconnection.yaml:4,12`; `inferenceservice.yaml:15`; `workbench.yaml:19` | Template these in the vendored copy. |
| 15 | Multi-tenant quotas: the Jobs have no requests or limits. | `init_job.yaml`, `rag-seed-job.yaml` | Add resources (vendored copy) or a tenant LimitRange. |
| 16 | AppProject restrictions: the chart creates Role and RoleBinding (namespaced). | `rag-seed-job.yaml:11-38` | Allow `rbac.authorization.k8s.io` Role/RoleBinding in the AppProject `namespaceResourceWhitelist`, or remove them along with the user discovery. |
| 17 | Fixed resource names | all templates | Fine for one install per tenant namespace. Two releases in one namespace collide. |

### 17. Disconnected readiness

| Item | Configurable? | Notes |
|---|---|---|
| vLLM runtime image | Yes, `images.vllmRuntime` | Digest-pinned, so an ImageDigestMirrorSet works. |
| Llama Stack core image (seed Job) | Yes, `images.llamaStack` | Digest-pinned. |
| AnythingLLM workbench image | Yes, `images.anythingllm` | Tag only, so you need an ImageTagMirrorSet or a value override. A digest value would break the `splitList ":"` annotation logic (`workbench.yaml:17`). Check the rendering before using `@sha256`. |
| oauth-proxy (RHOAI 2.x only) | No, hardcoded | Digest-pinned. |
| `keinos/sqlite3:latest` | **No, hardcoded** | Docker Hub short name with a tag. Needs a vendored patch or an ImageTagMirrorSet plus short-name resolution. |
| `quay.io/curl/curl` | **No, hardcoded** | Untagged. Needs a vendored patch or an ImageTagMirrorSet. |
| Modelcar `quay.io/rh-aiservices-bu/tinyllama:1.0` | Partly, `model.storageUri` | The connection Secret URI is hardcoded (`modelcar-dataconnection.yaml:12`). |
| LSD server and kube-rbac-proxy images | Operator-managed | Mirrored with the RHOAI operator images. |
| Seed documents (public internet) | Yes, `rag.seedDocuments` | Set to `[]`, or point to internal URLs. |
| AnythingLLM embedder download (huggingface.co, cdn.anythingllm.com) | No chart value (`EMBEDDING_ENGINE=native` is hardcoded in the Secret) | Needs a pre-cached image or PVC, or a different embedding engine. |
| Llama Stack granite embedding model | No chart value | Verify whether the `rh-dev` image bundles it. |
| Model build (Hugging Face at build time) | n/a | Build and mirror the modelcar from a connected environment. |

### 18. Live-cluster verification needed

1. Which auth branch renders under Argo CD (DSC v2 present?). How the RHOAI 3.x controller injects kube-rbac-proxy and exposes `/notebook/<ns>/anythingllm`, and whether the hardcoded `opendatahub.io/username: quickstart@redhat.com` affects the dashboard link.
2. Whether the Notebook label `app: anythingllm` reaches the pod (needed by the Service selector and NetworkPolicy). Whether the controller-created NetworkPolicies let the gateway reach the proxy.
3. AnythingLLM workbench image internals: ports 3001 and 8888, the DB path (`workbench.yaml:179`), and whether the sidecar's `CREATE TABLE IF NOT EXISTS api_keys` and `INSERT` match the image's Prisma schema (`:209-222`).
4. Whether `keinos/sqlite3` runs and writes the PVC DB under restricted-v2 with an arbitrary UID. Docker Hub pull rate limits.
5. ISVC: `deploymentMode: Standard` acceptance, and whether Serverless or Service Mesh are needed. Whether `default-profile` exists and what the hardware-profile webhook mutates. Whether `opendatahub.io/connections` rewrites `storageUri`. Defaulting of `spec.predictor.model.name: ''`. Built-in Argo CD health for InferenceService.
6. LSD: CRD support for `spec.network.allowedFrom` and `exposeRoute`. Default storage (ephemeral or not). The Service name `lsd-genai-playground-service`. That the userConfig mounts at `/etc/llama-stack/config.yaml` (`playground.yaml:150-153`). Dashboard backend reachability given `allowedFrom`. Whether the backend's per-user vector-store naming really is `sha256(username)[:32]`.
7. Whether the granite embedding model and the AnythingLLM MiniLM embedder are bundled or downloaded.
8. Argo CD health checks for Notebook and LSD in the installed OpenShift GitOps version. Exact webhook drift fields for `ignoreDifferences`. Handling of `helm.sh/resource-policy: keep`. Fate of the hook resources on Application deletion.
9. vLLM CPU performance and memory on the target nodes (AVX512, 8Gi with a 4GiB KV cache). Node ephemeral storage for the modelcar image.
10. Reachability and stability of the four third-party seed URLs from the cluster (egress proxy, bot blocking).
11. Whether a project without the `opendatahub.io/dashboard=true` namespace label shows in the RHOAI project list.


---

## RAG (v0.2.47)

**Source:** `https://github.com/rh-ai-quickstart/RAG`, tag `v0.2.47`, commit `a57760e90f92d5f78b34ac3b1318103fb965e2e4` (2026-10-19).

**How citations work.** Plain paths point into the RAG repo at that commit. A prefix like `llm-service-0.5.10:` points to a file inside a packaged subchart, pulled from `https://rh-ai-quickstart.github.io/ai-architecture-charts` at the version pinned in `deploy/helm/rag/Chart.lock`. The prefix `aac@ingestion-pipeline/v0.7.5:` points to the source of the ingestion-pipeline image in the `rh-ai-quickstart/ai-architecture-charts` git repo, at the tag that matches the subchart version.

**How the rendering was done.**
- Tool: helm v4.2.2, with `helm dependency build` run against isolated `HELM_*` directories.
- Base render: `helm template t deploy/helm/rag -n tenant-a`.
- The default values and `-f deploy/helm/rag-values.yaml.example` produce byte-identical output, because the example file enables no model.
- Extra variants rendered:
  - **GPU:** `llama-3-2-3b-instruct` plus `llama-guard-3-8b`.
  - **CPU:** `llama-3-2-1b-instruct-cpu` with `llm-service.device=cpu`.
  - **Remote:** `llm-service.enabled=false` plus `global.models.remotellm.*`.
  - **Minimal:** every optional subchart disabled.
- `helm lint` passes; the only message is an INFO that an icon is recommended.
- Nothing from the upstream repo was executed.

> **Key finding up front:** `platform/bootstrap` and `infra/bootstrap` **do not exist** at this ref. Each of `platform/` and `infra/` contains only a `README.md`. The only bootstrap chart is `tenant/bootstrap`. Details are in §4.

---

### 1. What it deploys and the upstream install procedure

**What it deploys.**
- A Streamlit chat and document-upload UI (`quay.io/rh-ai-quickstart/llamastack-dist-ui`).
- Behind it, a Llama Stack server (`ogxai/distribution-starter:0.6.1`, a plain Deployment, not an operator CR). It uses PGVector (a plain StatefulSet) as its vector store and inline sentence-transformers for embeddings.
- Inference runs either on vLLM served by KServe `InferenceService`s in RawDeployment mode, or on a remote OpenAI/vLLM-compatible endpoint.
- An optional-but-on-by-default ingestion stack:
  - S4, an S3-compatible store (`aws-compatible-storage`).
  - An OpenShift AI `DataSciencePipelinesApplication`.
  - A Jupyter workbench (`Notebook`).
  - An `ingestion-pipeline` FastAPI service.
  - Five Jobs. Each registers a Kubeflow pipeline that clones sample PDFs from GitHub and loads them into Llama Stack vector stores.

**Upstream procedure** (README.md:105-309, docs/openshift_setup_guide.md:58-452, deploy/helm/Makefile):

| Step | What happens | Source |
|---|---|---|
| Prereqs | `oc`, `helm`, HF token, access granted to gated `meta-llama/Llama-3.2-3B-Instruct` and `Llama-Guard-3-8B` | README.md:69-91 |
| Find GPU/HPU taints | Manual `oc get nodes ... \| grep taint` | README.md:119-143 |
| `make list-models` | Runs `helm dependency update`, then `helm template --set llm-service._debugListModels=true` | Makefile:554-557; llm-service-0.5.10:templates/list-models.yaml |
| `make install NAMESPACE=… [LLM=…] [SAFETY=…] [LLM_TOLERATION=…] [DEVICE=gpu\|hpu\|cpu\|xeon] [LLM_URL/LLM_API_TOKEN/LLM_ID]` | See the install sequence below | Makefile:564-639 |
| Outside Helm | `oc new-project` plus label `modelmesh-enabled=false`; `oc delete jobs --all` before every install; uninstall deletes PVCs `pg-data*` and `aws-compatible-storage-data*` and all pods | Makefile:351-355, 570, 692-697, 649-662 |
| Optional dashboard steps | Open the OpenShift AI dashboard and run the ingestion notebook from the workbench | openshift_setup_guide.md:336-390 |

The `make install` sequence:
1. `oc new-project`
2. `helm dependency update`
3. `oc delete jobs -n NS --all`
4. Copy `rag-values.yaml.example` to `rag-values.yaml`. In interactive mode it prints a banner and **blocks on `read -p` until the user edits the file in another terminal**. It then prompts for the HF token and the Tavily key, and edits the file with `sed`.
5. `helm upgrade --install rag rag -f rag-values.yaml --set …`
6. `oc rollout status deploy/llamastack`

`INTERACTIVE=false` disables the prompts (Makefile:29, 38-153).

Dead code in the Makefile: `helm_pgvector_args`, `helm_llm_service_args`, `helm_llama_stack_args` and `helm_ingestion_args` are defined but never used. Only `helm_storage_args` and `EXTRA_HELM_ARGS` are passed (Makefile:176-211, 635). `install-ingestion-pipeline` points to a nonexistent `rag/charts/ingestion-pipeline-0.1.0.tgz` (Makefile:689).

**Model selection.** Everything is driven by `global.models.<key>`, which the `llm-service` and `llama-stack` subcharts merge with their own `models:` maps (llm-service-0.5.10:templates/_helpers.tpl:1-7; llama-stack-0.8.7:templates/_helpers.tpl:64-80).

- **Chart default is `global.models: {}`** (values.yaml:148-150). The chart deploys with **no LLM** unless one is enabled. The Makefile banner says one "MUST" be enabled (Makefile:54-55).
- **Local model** (`enabled: true`, no `url`) renders three things:
  - `InferenceService <key>`
  - `Service <key>-vllm`
  - `ServingRuntime vllm-serving-runtime-<device>`

  (llm-service-0.5.10:templates/inference-service.yaml:4, vllm-service.yaml:3-8, serving-runtime.yaml:10-16.) Llama Stack then points to `http://<key>-vllm.<ns>.svc.cluster.local/v1` in raw mode, or `https://<key>.<ns>.svc.cluster.local/v1` in serverless mode (llama-stack-0.8.7:templates/_helpers.tpl:71-75).
- **Remote model** (`url` set) gets no InferenceService. Llama Stack registers a `remote::vllm` provider with `base_url: url`, `api_token: apiToken`, and `model_id: id` (llama-stack-0.8.7:templates/configmap.yaml:32-41, 162-172). README and tenant/bootstrap use the key `remotellm` (README.md:243-277; tenant/bootstrap/values.yaml:41-45).
  - The subchart's own `remote-llm` key behaves differently: it registers a provider but **no model** (llama-stack-0.8.7:values.yaml:166-171, _helpers.tpl:94, configmap.yaml:166).
- **Device:** `global.models.<key>.device`, otherwise the global `llm-service.device` (default `gpu`).
  - Options: `gpu`, `gpu-nightly-vllm`, `hpu`, `gpu-amd`, `cpu`, `xeon`.
  - Each device chooses an image, default tolerations and the accelerator resource (llm-service-0.5.10:values.yaml:1-78; inference-service.yaml:5-6, 32-107, 121-130).
  - `xeon` ignores per-model resources and forces 16-32 CPU / 64Gi (values.yaml:52-68).
- **Pre-defined keys** (llm-service-0.5.10:values.yaml:117-317): `llama-3-2-1b-instruct`, `llama-guard-3-1b`, `llama-3-2-3b-instruct`, `llama-guard-3-8b`, `llama-3-1-8b-instruct`, `llama-3-3-70b-instruct`, `llama-3-3-70b-instruct-quantization-fp8`, `llama-3-2-1b-instruct-quantized`, `gpt-oss-20b`, `qwen-2-5-vl-3b-instruct`. The example file adds `llama-3-2-1b-instruct-cpu` (rag-values.yaml.example:45-65).
- Other per-model keys: `args`, `resources`, `tolerations`, `accelerators`, `storageSize`, `minReplicas`/`maxReplicas`, `env`, `registerShield`, `maxTokens` (default 4096), `tlsVerify` (**default false**) (inference-service.yaml; llama-stack configmap.yaml:37-40).
- **Bug:** the documented custom-model example (openshift_setup_guide.md:505-516, `resources.limits` only) **fails to render**: `wrong type for value` at llm-service-0.5.10:templates/inference-service.yaml:42, because `resources.requests` is missing.

---

### 2. Chart inventory: `deploy/helm/rag`

`Chart.yaml`: `name: rag`, `version: 0.2.47`, `appVersion: "0.2.47"` (Chart.yaml:1-6). The chart is **not published** to the chart repo; the repo index lists 13 charts and no `rag`. `charts/` is git-ignored (deploy/helm/rag/.gitignore:1), so Argo CD has to run `helm dependency build` itself.

**Templates (own):**

| File | Renders |
|---|---|
| templates/deployment.yaml | Streamlit UI Deployment (`<release>-rag`). TAVILY key and PGVECTOR_* values injected **as plaintext env** (39-54); suggested questions taken from a ConfigMap (55-61) |
| templates/service.yaml | ClusterIP 8501 |
| templates/route.yaml | Route, edge TLS, Redirect, `haproxy.router.openshift.io/timeout: 600s` (1-21) |
| templates/configmap-suggested-questions.yaml | `RAG_QUESTION_SUGGESTIONS` JSON |
| templates/_helpers.tpl | Standard name/label helpers |

**Dependencies** (Chart.yaml:8-32; Chart.lock:1-21):

| Name | Version | Repository | Condition (default) | Contents |
|---|---|---|---|---|
| pgvector | 0.5.6 | https://rh-ai-quickstart.github.io/ai-architecture-charts | `pgvector.enabled` (true) | StatefulSet, Secret, Service, initdb ConfigMap |
| llm-service | 0.5.10 | same | `llm-service.enabled` (true) | ServingRuntime, InferenceService, `<key>-vllm` Service, huggingface-secret, chat-template ConfigMap |
| configure-pipeline | 0.6.0 | same | `configure-pipeline.enabled` (true) | DSPA, Notebook, notebook PVC, 2 Secrets. **Nested dependency** `aws-compatible-storage` 0.2.0 from the same repo (configure-pipeline Chart.yaml:3-7) |
| ingestion-pipeline | 0.7.5 | same | `ingestion-pipeline.enabled` (true) | FastAPI Deployment and Service, SA, Role/RoleBinding, per-pipeline Jobs, optional CronJob |
| llama-stack | 0.8.7 | same | `llama-stack.enabled` (true) | Deployment (or LlamaStackDistribution), Service, run-config ConfigMap, env Secret, 2Gi PVC |
| mcp-servers | 0.5.18 | same | `mcp-servers.enabled` (true) | Nothing by default (all servers `enabled: false`, mcp-servers-0.5.18:values.yaml). Its `Chart.lock` lists toolhive dependencies that are **not** in its `Chart.yaml` and not packaged |

**Important values** (deploy/helm/rag/values.yaml):

| Key | Default | Line |
|---|---|---|
| `image.repository` / `tag` / `pullPolicy` | `quay.io/rh-ai-quickstart/llamastack-dist-ui` / `0.2.47` / `Always` | 3-6 |
| `env[LLAMA_STACK_ENDPOINT]` | `http://llamastack:8321` | 29-31 |
| `global.models`, `global.mcp-servers` | `{}` | 148-150 |
| `llm-service.secret.hf_token` | `""` | 153-157 |
| `pgvector.secret.*` | `postgres` / `rag_password` / `rag_blueprint` / `pgvector` / `5432` | 159-166 |
| `llama-stack.fileProcessors` | pypdf. **Unused**: no llama-stack 0.8.7 template references it | 168-174 |
| `llama-stack.secrets.TAVILY_SEARCH_API_KEY` | `Paste-your-key-here` | 176-177 |
| `configure-pipeline.aws-compatible-storage.*` | auth off, route off, sample upload on, bucket `documents`, 3 GitHub raw URLs | 179-198 |
| `suggestedQuestions` | 5 departments | 207-246 |
| `ingestion-pipeline.pipelines.*` | 5 GITHUB pipelines (hr, legal, sales, procurement, techsupport) on `github.com/rh-ai-quickstart/RAG.git`, branch `main`, path `notebooks/<dept>`, `token: auth_token` | 249-319 |

Subchart values worth knowing:
- `llama-stack.managedByOperator` (false), `auth` ({}), `extraSecretRefs` ([]), `storage` (commented) (llama-stack-0.8.7:values.yaml:14, 213, 136, 181).
- `llm-service.rawDeploymentMode` (true), `servingRuntime.env/volumes`, `deviceConfigs.*.image` (llm-service-0.5.10:values.yaml:2, 80-111, 5-78).
- `aws-compatible-storage.s3.existingSecret`, `storage.data.storageClass` (aws-compatible-storage-0.2.0:values.yaml:38, 78).
- `configure-pipeline.notebook.create`, `pipelineStorage.externalStorage` (configure-pipeline-0.6.0:values.yaml:15-46).
- `ingestion-pipeline.enableSigning`, `authUser` (ingestion-pipeline-0.7.5:values.yaml:130-133).
- `configure-pipeline.notebook.image` exists (values.yaml:17) but is **ignored**: the template hardcodes the image (notebook.yaml:32, 84).

---

### 3. Rendered resources (default values = example values; release `t`, namespace `tenant-a`)

All 37 resources are namespace-scoped. **No cluster-scoped resources** come from `deploy/helm/rag`.

| Kind | Name | Scope | Notes |
|---|---|---|---|
| ServiceAccount | aws-compatible-storage | ns | S4 pod |
| ServiceAccount | rag-pipeline-notebook | ns | Ingestion service SA, `automountServiceAccountToken: true` |
| Secret | aws-compatible-storage-credentials | ns | `s4admin` / `s4secret` |
| Secret | rag-ingestion-pipeline-secret | ns | Duplicate S3 creds plus endpoint; label `opendatahub.io/dashboard: 'true'` |
| Secret | rag-pipeline-secrets | ns | Endpoint URLs only. `OGX_AI_BASE_URL` points to an `ogx-ai` Service that does not exist |
| Secret | llama-stack-env | ns | TAVILY key, plus any `llama-stack.secrets` |
| Secret | huggingface-secret | ns | `HF_TOKEN`, guarded by `lookup` |
| Secret | pgvector | ns (explicit `namespace:`) | Creds plus `uri` / `jdbc-uri` containing the password |
| ConfigMap | aws-compatible-storage-config | ns | S4 settings |
| ConfigMap | run-config | ns | Llama Stack `config.yaml` |
| ConfigMap | vllm-chat-templates | ns | `lookup`-guarded; rendered even with no model |
| ConfigMap | pgvector-initsql | ns | `CREATE DATABASE`; `CREATE EXTENSION VECTOR` |
| ConfigMap | t-rag-suggested-questions | ns | |
| PersistentVolumeClaim | aws-compatible-storage-data | ns | 10Gi RWO |
| PersistentVolumeClaim | pipeline-vol | ns | 1Gi RWO (notebook) |
| PersistentVolumeClaim | llama-stack-data | ns | 2Gi RWO |
| Role | secret-writer | ns | secrets: create/get/list/watch/update/delete |
| RoleBinding | secret-writer-binding | ns | → SA `rag-pipeline-notebook` |
| Service | aws-compatible-storage | ns | 7480 (S3), 5000 (web UI) |
| Service | t-ingestion-pipeline | ns | 80→8000 |
| Service | llamastack | ns | 8321 |
| Service | pgvector | ns | 5432 |
| Service | t-rag | ns | 8501 |
| Deployment | aws-compatible-storage | ns | S4, Recreate |
| Deployment | t-ingestion-pipeline | ns | Init container polls DSPA and Llama Stack forever |
| Deployment | llamastack | ns | Recreate, `progressDeadlineSeconds: 3600` |
| Deployment | t-rag | ns | UI |
| StatefulSet | pgvector | ns | volumeClaimTemplate `pg-data` 5Gi, which creates PVC `pg-data-pgvector-0` outside Argo CD tracking |
| Job | aws-compatible-storage-upload-sample-docs | ns | `ttlSecondsAfterFinished: 86400` |
| Job ×5 | add-{hr,legal,procurement,sales,techsupport}-pipeline-pipeline | ns | POST to the ingestion service |
| DataSciencePipelinesApplication | dspa | ns | `datasciencepipelinesapplications.opendatahub.io/v1` |
| Notebook | rag-pipeline-notebook | ns | `kubeflow.org/v1` |
| Route | t-rag | ns | edge TLS, 600s timeout |

**Added when a local model is enabled:** `ServingRuntime vllm-serving-runtime-<device>` (one per device in use, `serving.kserve.io/v1alpha1`), `InferenceService <key>` (`serving.kserve.io/v1beta1`), and `Service <key>-vllm`. **The remote variant** adds nothing and also drops `huggingface-secret` and `vllm-chat-templates`.

**Off by default:**
- `LlamaStackDistribution` (`llamastack.io/v1alpha1`, when `managedByOperator=true`).
- MCP Deployments, Services and `toolhive.stacklok.dev/v1alpha1 MCPServer`.
- S4 Route, Ingress and local-storage PVC.
- `Job add-default-ingestion-pipeline`.
- `CronJob validate-embeddings` plus Roles/RoleBindings **in the `openshift-pipelines` and `trusted-artifact-signer` namespaces** (ingestion-pipeline-0.7.5:templates/rbac.yaml:27-77; db-validation-cronjob.yaml).

**Minimal profile** (llm-service, configure-pipeline, ingestion-pipeline and mcp-servers disabled, remote model): 13 resources, namely 2 Secrets, 3 ConfigMaps, 1 PVC, 3 Services, 2 Deployments, 1 StatefulSet, 1 Route. This matches the upstream kind-based e2e profile (tests/e2e/values-e2e.yaml:103-125).

**Created by operators or at runtime, not by the chart:** DSPA components (API server, MariaDB with a 10Gi PVC, persistence agent, scheduled workflow, workflow controller, metadata services), Notebook StatefulSet/Service/auth proxy, KServe predictor Deployment, KFP run pods, and one Secret per pipeline created by the ingestion service through the Kubernetes API (aac@ingestion-pipeline/v0.7.5:ingestion-pipeline/src/ingestion_pipeline/k8s.py:28-70).

---

### 4. platform/bootstrap and tenant/bootstrap

**platform/bootstrap — does not exist.**
- `platform/` contains only README.md, which says the directory "contains a Helm chart … to deploy cluster-wide resources and custom plugins" (platform/README.md:3).
- `infra/` likewise contains only README.md (infra/README.md:3).
- Full git history across all remote branches shows `platform/` and `infra/` only ever held a README (commits `f97aa2f`, `741ac42`, March 2026).
- **What "custom plugins" means:** docs/RHDP_Onboarding.md defines them as "**OpenShift console/UI plugins** and related configuration" (lines 13, 39-48). They are not Developer Hub/Backstage plugins and not Argo CD plugins. No `ConsolePlugin`, Backstage or Developer Hub artifact exists anywhere in the repo.
- **Cluster-scoped resources created by platform:** none, because there is no chart.
- The intended flow is infra (operators), then platform (CRs and console plugins), then tenant (Argo CD Application) (RHDP_Onboarding.md:50-59).

**tenant/bootstrap** (Chart.yaml: `bootstrap` 0.1.0). Every resource it creates:

| Kind | Name | Scope | Created when | Source |
|---|---|---|---|---|
| Application (argoproj.io/v1alpha1) | `{{ tenant.name }}` (default `tenant-name`) in `gitops.namespace` (default `openshift-gitops`) | ns | `.Values.rag` non-empty (the default) | templates/application-rag.yaml:1-32 |
| ClusterRole | `argocd-rag-bootstrap-manager` (fixed name) | **cluster** | `rbac.enabled: true` (default false) | templates/rbac-argocd-controller.yaml:1-31 |
| ClusterRoleBinding | `argocd-rag-bootstrap-manager-binding` | **cluster** | `rbac.enabled: true` | rbac-argocd-controller.yaml:33-45 |

The ClusterRole binds `openshift-gitops-argocd-application-controller` **cluster-wide**. It grants:
- namespaces: get/list/watch/create
- full CRUD on configmaps, PVCs, **secrets**, serviceaccounts, services, deployments, statefulsets, jobs, **roles/rolebindings**, routes, `kubeflow.org/notebooks`, and DSPAs.

It does **not** grant `serving.kserve.io` (InferenceService/ServingRuntime) or `llamastack.io`, so enabling llm-service under this RBAC would fail with Forbidden.

**How the Application is parameterized:**

| Field | Value | Line | Who controls it |
|---|---|---|---|
| `metadata.name` | `.Values.tenant.name` | application-rag.yaml:6 | value |
| `metadata.namespace` | `.Values.gitops.namespace` (openshift-gitops) | :7; values.yaml:17 | value |
| `spec.project` | `default` | :9 | **hardcoded** (permissive project) |
| `source.repoURL` | `.Values.rag.git.url` (`https://github.com/rh-ai-quickstart/RAG.git`) | :11; values.yaml:28 | value |
| `source.targetRevision` | `.Values.rag.git.revision` = **`main`** (unpinned) | :12; values.yaml:29 | value |
| `source.path` | `deploy/helm/rag` | :13; values.yaml:30 | value |
| `source.helm.values` | `toYaml .Values.rag.values`, **including** `hf_token`, `TAVILY_SEARCH_API_KEY` and `remotellm.apiToken` inline | :14-16; values.yaml:31-45 | value |
| `source.helm.releaseName` | not set, so it defaults to the Application name | — | — |
| `destination` | `https://kubernetes.default.svc`, namespace `.Values.rag.namespace` (default **`rag`**, the same for every tenant) | :17-19; values.yaml:26 | value |
| `syncPolicy` | automated, `prune: false`, `selfHeal: false`, `CreateNamespace=true`, retry 30 (5s ×2, max 5m) | :20-31 | hardcoded |

Further details:
- Default tenant values turn **`llm-service` off and leave `remotellm.enabled: false`**, so the deployed app has no LLM unless overridden (values.yaml:31-45).
- `deployer.domain/apiUrl/guid` and `tenant.user.name/password` are declared (values.yaml:5-14) but **unused** by any template.
- An unmerged branch `rj_test_config` (commits `7c24ba8`, `a723f68`, not ancestors of the tag) adds `ignoreDifferences` for DSPA `/status`, Notebook `/status` and Route `/spec/host`, plus `helm.releaseName: "user-<tenant>"`. This is a hint about drift the upstream authors saw.

**Can this split serve as an admin platform ApplicationSet plus a namespace-scoped tenant ApplicationSet?**
- The *concept* maps: infra/platform become admin-owned and tenant becomes one Application per tenant.
- There is **nothing to reuse on the platform side**. The admin must define the prerequisites (OpenShift AI components DSP, Workbenches and KServe raw mode; GPU operator; optionally the Llama Stack operator) independently.
- `tenant/bootstrap` should not be used as-is. Its single template is easy to reproduce in an ApplicationSet template.

**Conflicts with the stated rules:**
- **"No custom Backstage plugins":** no conflict. Upstream has none, and the only plugins mentioned (OpenShift console plugins) are unimplemented.
- **"No cluster-admin for Developer Hub":** conflicts if Developer Hub were to install `tenant/bootstrap`. That requires creating `Application`s in `openshift-gitops`, and with `rbac.enabled` it creates a ClusterRole and ClusterRoleBinding with fixed names that collide across tenants. Developer Hub should instead only write tenant parameters, such as a values file or PR, that an admin-owned ApplicationSet consumes.
- **"Users can't choose repo URLs, projects or destinations":** `rag.git.url/revision/path`, `rag.namespace` and `gitops.namespace` are free-form values. `project: default` normally allows any source and destination. The ApplicationSet template must hardcode repoURL, path, a pinned `targetRevision` (`v0.2.47` or a vendored wrapper chart), a per-tenant AppProject and a generator-derived destination namespace. It should pass only an allow-listed set of Helm values (model choice, sizes).
- **Secrets:** they travel inline in `spec.source.helm.values`, so they are readable by anyone who can read Applications. Move them to external Secrets.
- **Cluster-wide RBAC:** the optional bootstrap ClusterRole gives the shared controller write on secrets and RBAC in **all** namespaces. Replace it with per-tenant namespaces labelled `argocd.argoproj.io/managed-by`, or with an Argo CD instance scoped to those namespaces, and pre-create namespaces instead of using `CreateNamespace=true`.

---

### 5. Helm hooks

**None.** No `helm.sh/hook` annotation exists in `deploy/helm/rag/templates` or in any of the 7 packaged subchart template trees. There are also no `argocd.argoproj.io/*` annotations. Nothing maps to PreSync or PostSync. The flip side is that there is **no ordering**: Argo CD applies everything in one wave, and ordering relies on init containers that poll forever (see §6 and §20).

---

### 6. Jobs, CronJobs and pipelines (none hooked)

| Resource | What it does | Risks under Argo CD |
|---|---|---|
| `Job aws-compatible-storage-upload-sample-docs` (aws-compatible-storage-0.2.0:templates/upload-sample-docs.yaml) | `pip install boto3 requests` from PyPI at runtime (line 29), creates bucket `documents` if missing, downloads 3 Zippity-Zoo PDFs from `raw.githubusercontent.com/.../refs/heads/main/...` (unpinned) and uploads them. `backoffLimit: 2`, `activeDeadlineSeconds: 1800`, **`ttlSecondsAfterFinished: 86400`** (10-12) | **Deleted by the TTL controller after 24h, leaving the app OutOfSync.** With selfHeal it is recreated and re-run; uploads overwrite, so this is mostly idempotent. Needs PyPI and GitHub egress. No default pipeline ingests from S3 (all 5 are GITHUB), so these PDFs only serve the notebook flow. |
| `Job add-<key>-pipeline` ×5 (ingestion-pipeline-0.7.5:templates/pipeline-job.yaml) | Init container waits for `http://<release>-ingestion-pipeline/ping` (27-41). Then `curl POST /add` with the pipeline JSON (58-68). The service creates or replaces a per-pipeline Secret and registers a KFP pipeline and run (aac@…:main.py:27-33). Images: `openshift/tools:latest` from the internal registry (29, 44) | **Immutable `spec.template`.** The pod template carries the `helm.sh/chart: ingestion-pipeline-0.7.5` and `app.kubernetes.io/version` labels, so any subchart bump or pipeline change causes a "field is immutable" sync failure. Upstream works around this by running `oc delete jobs --all` before every install (Makefile:570, 692-697). The script has **no `set -e`**, so the Job reports success even when the POST fails (58-68). It also **echoes the pipeline JSON (including tokens) to logs** (60). Each re-run calls `vector_stores.create(name=…)` with no existence check (aac@…:tasks.py:153-155), so **duplicate vector stores** are likely. `backoffLimit: 3`, no TTL. |
| KFP pipeline runs `fetch-and-store-pipeline` (created by DSPA, not by Argo CD) | `fetch_from_github` runs `git clone --depth 1` of the configured repo and branch (aac@…:tasks.py:65-90), then `store_documents` uploads files to the Llama Stack Files API and attaches them to a vector store (111-205). Component base image = the `INGESTION_PIPELINE_IMAGE` env (tasks.py:7) | Runtime objects invisible to Argo CD. GitHub egress. Content tracks upstream `main`, not the pinned tag. |
| `Job add-default-ingestion-pipeline` (off; `defaultPipeline.enabled: false`) | Same pattern | Same as above |
| `CronJob validate-embeddings` (off; `enableSigning: false`) | Every 5 min: `oc exec` into pgvector, downloads cosign/rekor, yq from GitHub `latest`, and sigstage.dev staging roots (db-validation-cronjob.yaml:1-147) | Cross-namespace RBAC, external egress, needs SA `pipeline-runner-dspa`. Keep it disabled. |
| `Notebook` init container `clone-notebook-repo` (configure-pipeline-0.6.0:templates/notebook.yaml:14-29) | **`rm -rf /opt/app-root/src/*`** on the PVC, then clones `notebook.repo` (`main`) on every pod start | Wipes user work in the notebook on every restart. GitHub egress. Image `alpine/git` with no tag. |

---

### 7. Cluster-scoped and privileged requirements

- **ClusterRoles, ClusterRoleBindings, SCCs:** none in `deploy/helm/rag` or its subcharts. There are no `runAsUser`, `privileged`, `hostPath`, `hostNetwork`, added capabilities or `fsGroup` anywhere (grep over all templates).
- The only cluster-scoped RBAC is the optional `tenant/bootstrap` ClusterRole and ClusterRoleBinding (§4).
- `enableSigning=true` creates Roles in `openshift-pipelines` and `trusted-artifact-signer` (ingestion-pipeline-0.7.5:templates/rbac.yaml:27-77).

| Workload | securityContext as rendered | restricted-v2 expectation |
|---|---|---|
| UI `t-rag` | pod and container `null` (deploy/helm/rag/templates/deployment.yaml:29-34) | SCC mutates. Image is `python:3.12-slim` with `chown -R 1001:0 /app; chmod g+rwX` (frontend/Containerfile:4, 26-27), and `/.streamlit` is an emptyDir. Should run. |
| llamastack | `{}` (llama-stack-0.8.7:values.yaml:45-47) | Writes to `/.llama` (PVC) and `/.cache` (emptyDir), which assumes HOME=`/` for a random UID. Image `ogxai/distribution-starter` user not verified. |
| pgvector | none | `docker.io/pgvector/pgvector:pg17` (official postgres base) with a random UID; PVC mounted at `/var/lib/postgresql`. **Verify.** |
| S4 | pod `runAsNonRoot`; container drop ALL, no privilege escalation, `seccompProfile: RuntimeDefault` (aws-compatible-storage-0.2.0:values.yaml:211-227) | Restricted-compatible |
| upload Job | container drop ALL, `runAsNonRoot` (upload-sample-docs.yaml:108-113) | UBI python-311 (uid 1001); OK |
| ingestion Deployment, Jobs | `{}` / none | `openshift/tools` and quay ingestion image (`python:3.13-slim` base per aac Containerfile). Probably OK; verify |
| vLLM predictors | none set by chart | Upstream `vllm/vllm-openai` (root by default); `HOME=/vllm` emptyDir set (llm-service-0.5.10:values.yaml:84-85, 100-111). **Verify** under a random UID |
| Notebook, DSPA pods | operator-managed | — |

No other restricted-v2 failures are visible in the manifests. The flagged images need a live check.

---

### 8. Required CRDs, operators and namespace labels

| API (group/version/kind) | When used | Provided by |
|---|---|---|
| `route.openshift.io/v1` Route | always (UI) | OpenShift |
| `datasciencepipelinesapplications.opendatahub.io/v1` DataSciencePipelinesApplication | `configure-pipeline.enabled` (default) (pipeline.yaml:2) | OpenShift AI, Data Science Pipelines component (`dspVersion: v2`, `enableOauth: true`, `podToPodTLS: true`, MariaDB 10Gi) |
| `kubeflow.org/v1` Notebook | `configure-pipeline.notebook.create` (default) (notebook.yaml:3) | OpenShift AI Workbenches. Also needs imagestream tag `redhat-ods-applications/s2i-generic-data-science-notebook:2024.2` |
| `serving.kserve.io/v1beta1` InferenceService, `serving.kserve.io/v1alpha1` ServingRuntime | when a local model is enabled | OpenShift AI KServe. **RawDeployment** (`serving.kserve.io/deploymentMode: RawDeployment`, inference-service.yaml:17-19). Leftover serverless annotations (`serving.knative.openshift.io/enablePassthrough`, `sidecar.istio.io/inject: "true"`) are present (12-16) |
| `llamastack.io/v1alpha1` LlamaStackDistribution | only with `llama-stack.managedByOperator=true` | Llama Stack operator (llama-stack-0.8.7:values.yaml:14-20; llamastackdistribution.yaml:3) |
| `toolhive.stacklok.dev/v1alpha1` MCPServer | only for MCP servers in `mcpserver` or `auto` mode | Toolhive operator (mcp-servers-0.5.18:templates/_helpers.tpl:57-71) |
| PGVector | always | **Plain StatefulSet**, no Postgres operator |
| OpenShift internal image registry plus `openshift/tools:latest` imagestream | ingestion-pipeline (default) | OpenShift image registry. Fails on clusters where the registry is removed |
| NVIDIA GPU / Habana / AMD device plugins | per `device` | GPU/accelerator operators |

**Namespace labels:** only `modelmesh-enabled=false`, set by the Makefile (Makefile:353). No `opendatahub.io/dashboard` namespace label is set anywhere, even though the guide expects the project in the dashboard (openshift_setup_guide.md:346). Resources carry `opendatahub.io/dashboard: "true"` labels (InferenceService, ServingRuntime, rag-ingestion-pipeline-secret).

---

### 9. Images

| Image | Tag / digest | Registry | Digest-pinned | Used by | Configurable via |
|---|---|---|---|---|---|
| rh-ai-quickstart/llamastack-dist-ui | 0.2.47, pull `Always` | quay.io | no | UI | `image.repository/tag/pullPolicy` (values.yaml:3-6) |
| ogxai/distribution-starter | 0.6.1 | docker.io (implicit) | no | llamastack plus `wait-for-models` init | `llama-stack.image.repository/tag` (llama-stack-0.8.7:values.yaml:31-33) |
| pgvector/pgvector | pg17 (mutable) | docker.io | no | pgvector | `pgvector.image.*` (pgvector-0.5.6:values.yaml:11-14) |
| rh-aiservices-bu/s4 | 0.3.2 | quay.io | no | aws-compatible-storage | `configure-pipeline.aws-compatible-storage.image.*` (values.yaml:10-12) |
| ubi9/python-311 | latest | registry.access.redhat.com | no | upload Job | **hardcoded** (upload-sample-docs.yaml:22) |
| rh-ai-quickstart/ingestion-pipeline | 0.7.5 (Chart.Version), pull `Always` | quay.io | no | ingestion Deployment **and KFP component base image** | `ingestion-pipeline.image.repository/tag` (values.yaml:8-9; deployment.yaml:73, 80-81) |
| openshift/tools | latest | `image-registry.openshift-image-registry.svc:5000` | no | ingestion init and Job containers, CronJob | **hardcoded** (ingestion deployment.yaml:38; pipeline-job.yaml:29, 44; default-pipeline-job.yaml:24, 57; db-validation-cronjob.yaml:17) |
| alpine/git | none (latest) | docker.io | no | Notebook init | **hardcoded** (notebook.yaml:16) |
| redhat-ods-applications/s2i-generic-data-science-notebook | 2024.2 | internal registry | no | Notebook | **hardcoded** (notebook.yaml:32, 84; value `notebook.image` ignored) |
| vllm/vllm-openai | v0.11.1 | docker.io | no | ServingRuntime `gpu` | `llm-service.deviceConfigs.gpu.image` (values.yaml:7) |
| vllm/vllm-openai | nightly | docker.io | no | `gpu-nightly-vllm` | `deviceConfigs.gpu-nightly-vllm.image` (16) |
| modh/vllm | rhoai-2.25-gaudi | quay.io | no | `hpu` | `deviceConfigs.hpu.image` (25) |
| modh/vllm | rhoai-2.25-rocm | quay.io | no | `gpu-amd` | `deviceConfigs.gpu-amd.image` (34) |
| rhaii/vllm-cpu-rhel9 | 3.4.0 | registry.redhat.io (pull secret) | no | `cpu`, `xeon` | `deviceConfigs.cpu/xeon.image` (43, 53) |
| rh-ai-quickstart/mcp-weather, oracle-sqlcl, github-mcp:0.5.7; containers/kubernetes_mcp_server:latest; korotovsky/slack-mcp-server:latest | various | quay.io, ghcr.io | no | MCP (all disabled) | `mcp-servers.mcp-servers.<name>.image` |
| DSPA, KServe and notebook-proxy images | — | from OpenShift AI | — | operator-managed | operator |

Upstream release CI pushes images by version tag only (.github/workflows/release.yml:98).

---

### 10. Runtime downloads

| What | From | When | Token? | Evidence |
|---|---|---|---|---|
| LLM and guard weights (`meta-llama/*`, `RedHatAI/*`, `Qwen/*`, `openai/gpt-oss-20b`, `ibm-granite/*`) | Hugging Face Hub. `--model <id>`, `--download-dir /vllm/model` on an **emptyDir**; `HF_HUB_OFFLINE=0` | every predictor pod start | **Yes for gated meta-llama** (`HF_TOKEN` from `huggingface-secret`) | llm-service-0.5.10:serving-runtime.yaml:39-42; values.yaml:83-111; README.md:88-90 |
| Embedding model **`nomic-ai/nomic-embed-text-v1.5`** (the Llama Stack `default_embedding_model`, inline sentence-transformers) | Hugging Face (expected) into `/.cache` (emptyDir) | first use after each pod start | public model | llama-stack-0.8.7:configmap.yaml:50-51, 215-219. **all-MiniLM-L6-v2 (README.md:53) is not what the code uses:** both UI and pipeline call `vector_stores.create(name=…)` without an embedding model (frontend/.../upload.py:179-181; aac@…:tasks.py:153-155). The `embedding_model` value only goes into env and provenance metadata. |
| Python packages | PyPI | upload Job start | no | upload-sample-docs.yaml:29 |
| Sample PDFs (3) | raw.githubusercontent.com (`main`) | upload Job | no | values.yaml:190-194 |
| Department PDFs | `git clone github.com/rh-ai-quickstart/RAG.git` branch `main` | each KFP run | `token: auth_token` placeholder | values.yaml:263-319; aac@…:tasks.py:65-90 |
| Notebook content | `git clone` of `notebook.repo` (`main`) | every notebook pod start | no | notebook.yaml:24 |
| Notebook pip / KFP `packages_to_install` | PyPI (kfp, docling, llama-stack-client==0.2.22, …), base image `python:3.12` (docker.io) | when a user runs the notebook | no | notebooks/data-ingestion-pipeline.ipynb |
| Docling models | not used in the OpenShift path at this ref. Used only by `deploy/local` ingestion-service (ingestion-service/ingest.py:21-26) and the notebook | — | — | — |
| Tavily web search | api.tavily.com | when the agent uses `builtin::websearch` | `TAVILY_SEARCH_API_KEY` | llama-stack configmap.yaml:122-126, 189-191 |
| Remote LLM | `global.models.<k>.url` (init container polls `<url>/models`) | startup and every request | Bearer `apiToken` | llama-stack deployment.yaml:66-80 |

---

### 11. Ingestion

| Source | Configuration | Notes |
|---|---|---|
| **UI upload** | "Upload Documents" page: create a vector store, upload `.txt/.pdf/.md` (server-side extraction) or `.docx/.xlsx` (extracted in the UI) | frontend/.../modules/local_extractors.py:16-17; upload.py:179-181, 320-332. Uses the Llama Stack Files API plus `vector_stores.files.create`. **Works through the Route** (600s timeout, route.yaml:8-9). Files persist on `llama-stack-data` (§16). The UI can also delete files from stores (upload.py:371). |
| **GITHUB** | `ingestion-pipeline.pipelines.<k>.GITHUB.{url,path,token,branch}` | Default: 5 pipelines (values.yaml:249-319). Token is put into the clone URL (aac@…:tasks.py:72-79). |
| **S3** | `…pipelines.<k>.S3.{access_key_id,secret_access_key,bucket_name,endpoint_url,region}` | Example in ingestion-pipeline-0.7.5:values.yaml:79-97 (off). S3 client uses `verify=False` (aac@…:tasks.py:32). |
| **URL** | `…pipelines.<k>.URL.urls[]` | Example in values.yaml:115-126 (off). **Looks broken at v0.7.5:** `fetch_from_urls` downloads nothing (tasks.py:60-61) and `store_documents` calls `open()` on the URL strings (123-124, 168). Verify. |
| **Notebook (manual)** | KFP pipeline from `data-ingestion-pipeline.ipynb` reading the S3 `documents` bucket | Uses `llama-stack-client==0.2.22` `vector_dbs.register` against a 0.6.x server. Compatibility unverified. |

Ingestion flow: Job → ingestion service `/add` → per-pipeline Secret plus a KFP pipeline on `https://ds-pipeline-dspa:8888` (`verify_ssl=False`, no explicit token; aac@…:pipelines/__init__.py:48-50, 114-116) → KFP pod → Llama Stack. The chart grants the ingestion SA no RBAC on the DSPA. `llama-stack.fileProcessors` (pypdf) is not wired into run-config by llama-stack 0.8.7.

---

### 12. Application authentication

| Endpoint | Exposure | Authenticated? |
|---|---|---|
| Streamlit UI | Route `<release>-rag`, edge TLS | **No.** No OAuth proxy or login code (frontend/.../app.py:11-31). Anyone with the URL can chat, create vector stores, upload and delete documents, and see the Inspect page. All users share all vector stores. |
| Llama Stack API :8321 | ClusterIP only (no Route; `network.exposeRoute: false` applies only to operator mode) | **No** (`llama-stack.auth: {}`, values.yaml:213; server auth block optional in configmap.yaml:202-212). Reachable by any pod in the cluster absent NetworkPolicies. |
| vLLM `<key>-vllm` :80 | ClusterIP; ISVC labelled `networking.knative.dev/visibility: cluster-local`, with no `networking.kserve.io/visibility: exposed` or auth annotation | **No.** Llama Stack sends `api_token: fake` (configmap.yaml:38). |
| Remote model | external | Bearer `apiToken`. **`tls_verify: false` by default** (configmap.yaml:40). |
| pgvector :5432 | ClusterIP | Password; default `rag_password` |
| S4 S3 API :7480 / web :5000 | ClusterIP (routes off) | S3 keys `s4admin/s4secret`; **web UI auth disabled** (values.yaml:183-187) |
| ingestion-pipeline :80 (`/add`, delete, status) | ClusterIP | **No.** Any in-cluster caller can create pipelines and Secrets through its SA. |
| Notebook | OpenShift AI-managed route | `notebooks.opendatahub.io/inject-auth: "true"` (notebook.yaml:8); Jupyter token disabled behind the proxy (77-82) |
| DSP API | DSPA `enableOauth: true` (pipeline.yaml:12); internal :8888 used without a token | operator-dependent |

---

### 13. Secrets

| Secret / location | Contents | How generated | Argo CD notes |
|---|---|---|---|
| `huggingface-secret` | `HF_TOKEN` | `llm-service.secret.hf_token` (default `""`), rendered only if `lookup` finds none (llm-service-0.5.10:templates/secret.yaml:1-10) | Argo CD's `helm template` has no cluster access, so `lookup` returns empty and the Secret is **always rendered**. This is stable, but it **overwrites a pre-created or ExternalSecret-managed `huggingface-secret`**. Use `llm-service.secret.enabled=false` for external management. (Under plain `helm upgrade` this pattern drops the Secret from the manifest and Helm deletes it.) Same pattern for ConfigMap `vllm-chat-templates` (configmap.yaml:1-2). |
| `pgvector` | user, password, host, port, dbname, `jdbc-uri` and `uri` (password embedded) | static values; default `rag_password` (pgvector-0.5.6:templates/secret.yaml:1-18) | `pgvector.secret.create: false` is supported, but llama-stack hard-references Secret name `pgvector` and its keys (llama-stack deployment.yaml:107-132). |
| `llama-stack-env` | every key under `llama-stack.secrets` (TAVILY placeholder) | static (llama-stack secret.yaml:1-13) | `extraSecretRefs` lets you mount external Secrets instead (values.yaml:136). |
| `aws-compatible-storage-credentials` | AWS key pair `s4admin/s4secret` | static defaults (values.yaml:32-34) | `s3.existingSecret` exists but **fails rendering** when `notebook.create` and `secret.create` are both true (configure-pipeline pipeline-ingestion-secret.yaml:18-20). |
| `rag-ingestion-pipeline-secret` | S3 creds, endpoint, bucket | copied from values | duplicate of the above |
| `rag-pipeline-secrets` | URLs only | static | — |
| **Plaintext outside Secrets** | `PGVECTOR_PASSWORD` and `TAVILY_SEARCH_API_KEY` in the UI Deployment env (deploy/helm/rag/templates/deployment.yaml:39-53). The UI code never reads `PGVECTOR_*` (no reference under frontend/). Remote `apiToken` lands in ConfigMap `run-config` (configmap.yaml:38) unless written as `${env.VAR}`, which works: the minimal render showed `api_token: ${env.REMOTE_TOKEN}` with the value in `llama-stack-env`. Pipeline JSON (tokens and S3 keys) sits in the Job command and is echoed to logs (pipeline-job.yaml:60, 66). | — | Patch or override |
| Runtime-created | one Secret per pipeline (all fields of the pipeline model, base64) created or replaced by the ingestion service (aac@…:k8s.py:28-70) | at runtime | Not tracked by Argo CD. The `secret-writer` Role gives that SA read and write on **all** Secrets in the namespace. |

No `randAlphaNum`, `genCA` or `now`, so nothing drifts on re-render.

---

### 14. Guardrails and safety

- **Llama Guard only.** Enable `llama-guard-3-1b` or `llama-guard-3-8b` (or any model with `registerShield: true`). This deploys a vLLM ISVC, registers it as a model, and adds shield `<key>/<id>` on provider `inline::llama-guard` (llama-stack-0.8.7:values.yaml:146-159; configmap.yaml:3-8, 73-77, 176-184). Verified in the GPU render.
- Makefile shortcut: `SAFETY=<key>` (Makefile:596-617).
- Shields are **opt-in per chat session in the UI** (input and output multiselects; chat.py:233-250; agent.py:409-484; direct.py:205-206, 221, 275). The server does not enforce them.
- **Errors fail open:** an exception while running a shield returns "not blocked" (frontend/.../modules/utils.py:183-185, 223-225).
- TrustyAI and guardrails orchestrator: **not found.**

---

### 15. Networking

- **Routes:** a single Route `<release>-rag`, edge TLS with HTTP→HTTPS redirect and 600s HAProxy timeout (route.yaml). S4 Route and S3-API Route exist but are off (values.yaml:186-187). DSPA and Notebook routes are created by operators.
- **NetworkPolicies:** **none** in the chart. With default-deny, allow at least:

| From | To | Port |
|---|---|---|
| UI | llamastack | 8321 |
| llamastack | pgvector | 5432 |
| llamastack | `<key>-vllm` | 80/8080 |
| llamastack | remote model | egress |
| ingestion Deployment | ds-pipeline-dspa | 8888 |
| ingestion Deployment | llamastack | 8321 |
| Jobs | ingestion Service | 80 |
| upload Job, DSPA, notebook, KFP pods | S4 | 7480 |
| KFP pods | llamastack | 8321 |
| router | UI | 8501 |

  The ingestion objects carry label `pipelines.kubeflow.org/v2_component: 'true'` (ingestion-pipeline _helpers.tpl:37), probably to satisfy operator-generated DSPA policies. Verify.

- **External egress needed by default:** huggingface.co (and its CDN) for model weights and the embedding model; pypi.org (upload Job); raw.githubusercontent.com and github.com (sample PDFs, 5 pipelines, notebook clone); docker.io, quay.io, ghcr.io, registry.redhat.io and registry.access.redhat.com (images); api.tavily.com (if a key is set); the remote LLM URL. Signing CronJob (off): github.com, sigstage.dev.

---

### 16. Storage

| PVC | Size | Mode | StorageClass | Holds |
|---|---|---|---|---|
| `pg-data-pgvector-0` (StatefulSet VCT) | 5Gi | RWO | default (not settable without overriding `pgvector.volumeClaimTemplates`) | **Vectors and chunks** (PGVector) |
| `llama-stack-data` → `/.llama` | 2Gi | RWO | default (hardcoded, llama-stack pvc.yaml) | SQLite `kvstore.db` and `sql_store.db` (registry, agents, responses, conversations, files metadata) and **uploaded raw files** (localfs `storage_dir ~/.llama/distributions/starter/files`, configmap.yaml:65-72, 138-149) |
| `aws-compatible-storage-data` | 10Gi | RWO | `aws-compatible-storage.storage.data.storageClass` (values.yaml:76-78) | S3 objects: sample docs, KFP artifacts bucket `mlpipeline` |
| `pipeline-vol` | 1Gi | RWO | default (hardcoded) | Notebook workspace (wiped on every restart, §6) |
| DSPA MariaDB (operator) | 10Gi (`pvcSize`) | — | default | KFP metadata |
| vLLM | emptyDir `/vllm` plus `/dev/shm` memory 2Gi; `ephemeral-storage` requests only when `storageSize` is set (70B: 150Gi, gpt-oss: 80Gi) | — | — | Model cache, lost on restart |

Single-replica Recreate Deployments match the RWO PVCs. There is no support for `storageUri`, modelcars or model PVCs in the llm-service templates.

---

### 17. Hardware

| Component | Requests / limits | GPU, tolerations, node selection |
|---|---|---|
| UI, llamastack, pgvector, ingestion, Jobs | **none set** (`resources: null` or `{}`) | — (namespace ResourceQuota needs LimitRange defaults) |
| S4 | 250m / 512Mi request, 2 / 2Gi limit | — |
| Notebook | 1 CPU / 2Gi (both) | — |
| vLLM, known models (llm-service values) | request 1 CPU / 16Gi, limit 2 / 32Gi, plus `nvidia.com/gpu: 1` (request and limit) for gpu/hpu/gpu-amd (`acceleratorType`) | default toleration `nvidia.com/gpu`, `habana.ai/gaudi` or `amd.com/gpu` NoSchedule |
| vLLM, model without `resources` | 1 / 4Gi request, 2 / 8Gi limit, plus accelerator | inference-service.yaml:57-78 |
| 70B | 4 accelerators, 200Gi request / 300Gi limit memory, 150Gi ephemeral | values.yaml:230-259 |
| xeon | 16 CPU / 64Gi request, 32 / 64Gi limit (forced) | values.yaml:62-68 |
| CPU example (`llama-3-2-1b-instruct-cpu`) | 2 / 6Gi request, 6 / 12Gi limit | rag-values.yaml.example:49-55 |

No `nodeSelector` or affinity on ISVCs. No HardwareProfile or AcceleratorProfile CRs; only the annotation `opendatahub.io/recommended-accelerators` on the ServingRuntime (serving-runtime.yaml:19-21). README minimums: 1 GPU with 24GB VRAM for the LLM and 1 for the guard model; Xeon needs at least 16 vCPU / 64GB (README.md:62-67).

---

### 18. Stated product versions

| Item | Value | Source |
|---|---|---|
| OpenShift | **4.18+** (README) vs **4.16+** (guide), which is inconsistent | README.md:71; openshift_setup_guide.md:35 |
| OpenShift AI | no version stated. Docs link points to RHOAI 2.8 pipelines; vLLM images tagged `rhoai-2.25-*` | README.md:72; openshift_setup_guide.md:360; llm-service values.yaml:25, 34 |
| Llama Stack | server `ogxai/distribution-starter:0.6.1`; UI uses `llama-stack==0.6.0` and `llama-stack-client==0.6.0`; ingestion image `llama-stack-client==0.6.0`; notebook and local ingestion use `0.2.22` | llama-stack values.yaml:31-33; frontend/pyproject.toml:13, 16; aac@…/src/requirements.txt; ingestion-service/requirements.txt:1 |
| KServe mode | RawDeployment default (`rawDeploymentMode: true`); serverless via `RAW_DEPLOYMENT=false` | llm-service values.yaml:2; llama-stack values.yaml:6; Makefile:626-630; README.md:291 |
| vLLM | `vllm/vllm-openai:v0.11.1`; RHAIIS CPU `vllm-cpu-rhel9:3.4.0` | llm-service values.yaml:7, 43 |
| DSP / KFP | DSPA `dspVersion: v2`; `kfp[kubernetes]==2.14.6` | pipeline.yaml:25; aac@…/src/requirements.txt |
| Workbench image | `s2i-generic-data-science-notebook:2024.2` | notebook.yaml:32 |

---

### 19. Multi-tenancy

- **Two instances in different namespaces:** no cluster-scoped name collisions from `deploy/helm/rag`. Everything is namespaced, Route hosts are generated per namespace, and service URLs use `.Release.Namespace`.
- **Two instances in one namespace:** not possible. Fixed names include `llamastack`, `pgvector`, `run-config`, `llama-stack-env`, `llama-stack-data`, `huggingface-secret`, `vllm-chat-templates`, `dspa`, `rag-pipeline-notebook`, `pipeline-vol`, `aws-compatible-storage*`, `secret-writer`, `add-*-pipeline-pipeline`, and `vllm-serving-runtime-<device>`. See llama-stack values.yaml:36-37 and pgvector values.yaml:18-19.
- **Collisions from tenant/bootstrap:**
  - The Application name `tenant.name` must be unique in `openshift-gitops`.
  - The default destination namespace is `rag` for everyone.
  - The optional ClusterRole and ClusterRoleBinding have fixed names, so a second tenant install conflicts.
- **Collisions with `enableSigning` (off):** fixed-name Roles in shared `openshift-pipelines` and `trusted-artifact-signer` namespaces.
- **Shared resources:** GPU capacity, Hugging Face rate limits per token, the `openshift/tools` and `redhat-ods-applications` imagestreams, the OpenShift AI operators.
- **Inside a tenant:** no per-user isolation (shared vector stores, unauthenticated UI), and the ingestion SA can read every Secret in the namespace.

---

### 20. Argo CD compatibility summary

| # | Problem | Evidence | Suggested fix |
|---|---|---|---|
| 1 | Dependencies not vendored; `rag` chart not in any Helm repo; tenant Application tracks `main` | rag/.gitignore:1; chart index; tenant values.yaml:29 | **Wrapper chart** in our repo that vendors `rag` 0.2.47 and its 6 subchart tgz (or a mirrored chart repo); pin the revision |
| 2 | No hooks or waves; ordering by infinite-wait init containers; llamastack `progressDeadlineSeconds: 3600` | llama-stack deployment.yaml:39-82; ingestion deployment.yaml:36-68 | Add sync waves in the wrapper (Secrets/PVC/pgvector/S4 → DSPA/ISVC → llamastack → UI/ingestion → Jobs as PostSync) |
| 3 | Five ingestion Jobs: immutable template (chart-version labels), no `set -e`, non-idempotent (duplicate vector stores) | pipeline-job.yaml:13-70; Makefile:570, 692-697; aac@…:tasks.py:153-155 | Convert to `argocd.argoproj.io/hook: PostSync` with `hook-delete-policy: BeforeHookCreation` (kustomize post-render patch in wrapper), or `Replace=true,Force=true`. Or set `ingestion-pipeline.enabled=false` and provide our own idempotent ingestion |
| 4 | Upload Job TTL 24h causes OutOfSync | upload-sample-docs.yaml:12 | Hook with `HookSucceeded`, or `sampleFileUpload.enabled=false` (only feeds the notebook) |
| 5 | `lookup`-guarded `huggingface-secret` always rendered | llm-service secret.yaml:1-2 | `llm-service.secret.enabled=false` plus an externally managed Secret |
| 6 | Secrets in values, Application spec and plaintext env/ConfigMap; static default passwords | §13 | External secrets; `${env.VAR}` for `apiToken`; `llama-stack.extraSecretRefs`; `pgvector.secret.create=false` with our own `pgvector` Secret; patch UI env to drop `PGVECTOR_*` and TAVILY |
| 7 | Operator-mutated CRs (Notebook webhook, DSPA, ISVC defaults; Route `spec.host`) | unmerged branch `rj_test_config` ignoreDifferences | `ignoreDifferences` plus `RespectIgnoreDifferences=true`, or ServerSideDiff; consider `configure-pipeline.notebook.create=false` |
| 8 | CRDs (DSPA, Notebook, KServe) missing means sync errors | §8 | Admin platform ApplicationSet ensures components; `SkipDryRunOnMissingResource=true`; or disable `configure-pipeline` / `llm-service` |
| 9 | Default profile has no LLM; tenant defaults also none; custom models without `requests` fail to render | values.yaml:148-150; inference-service.yaml:42 | Wrapper `values.schema.json` / `required` checks; always emit `resources.requests` |
| 10 | Mutable tags (`latest`, `pg17`, `nightly`) plus `pullPolicy: Always`; hardcoded images | §9 | Override tags or digests where values exist; patch hardcoded ones (tools, alpine/git, ubi python, notebook) |
| 11 | Deleting the app removes Argo-managed PVCs; STS PVC orphaned; runtime objects (KFP runs, per-pipeline Secrets, vector stores) untracked | §16, §13 | `argocd.argoproj.io/sync-options: Delete=false` on data PVCs if retention is wanted; namespace deletion for full cleanup |
| 12 | `tenant/bootstrap`: `project: default`, free repo/destination, `CreateNamespace=true`, cluster-wide ClusterRole, inline secrets, `prune: false` | §4 | Replace with an admin-owned ApplicationSet (hardcoded source and project, generator-derived namespace, allow-listed values); namespace pre-created with labels |
| 13 | Release name is part of resource names (`<release>-rag`, `<release>-ingestion-pipeline`) | _helpers.tpl | Set `helm.releaseName` explicitly and stably in the ApplicationSet |

---

### 21. Disconnected readiness

| Item | Status |
|---|---|
| UI, llamastack, pgvector, S4, ingestion, vLLM (per device), MCP images | **Configurable** via values (§9) |
| `openshift/tools`, `alpine/git`, `ubi9/python-311:latest`, workbench image | **Hardcoded**; needs a patch or mirror plus ICSP/IDMS (the internal-registry ones need the registry and imagestreams) |
| Chart dependencies | Fetched from a GitHub Pages chart repo at render time unless vendored |
| Model weights | HF Hub at runtime. Partial levers: `llm-service.servingRuntime.env` (e.g. `HF_ENDPOINT`, `HF_HUB_OFFLINE`) and `servingRuntime.volumes/volumeMounts` (e.g. a PVC with weights, `id` = local path). No `storageUri` or modelcar support. Remote model avoids it entirely. |
| Embedding model `nomic-ai/nomic-embed-text-v1.5` | Hardcoded in run-config (configmap.yaml:219). Can pre-seed `/.cache` by overriding `llama-stack.volumes` with a PVC and adding HF env via `llama-stack.env` |
| Sample docs URLs, GitHub pipeline URLs, notebook repo | Configurable (`sampleFileUpload.urls`, `pipelines.*.GITHUB.url`, `notebook.repo`) or disable |
| Upload Job `pip install` from PyPI | Hardcoded; disable the Job |
| Tavily toolgroup | Always registered (configmap.yaml:189-191); harmless without a key |
| Remote LLM URL | Configurable |

---

### 22. Needs live-cluster verification

1. pgvector `pgvector:pg17`, `vllm/vllm-openai`, `ogxai/distribution-starter` and S4 run under restricted-v2 with random UIDs and default-StorageClass permissions.
2. Llama Stack 0.6.1 actually downloads `nomic-ai/nomic-embed-text-v1.5` at runtime (or bundles it), and PDF extraction works with no file-processor provider configured (`fileProcessors` value is unused).
3. DSPA v1 with `enableOauth` and `podToPodTLS` reconciles on the target OpenShift AI version; bucket `mlpipeline` gets created (no chart object creates it); the DSPO-generated NetworkPolicies and Route.
4. The ingestion SA can call the DSP API on :8888 without a token or DSPA RBAC, and `pipelines.kubeflow.org/v2_component` is what admits it.
5. URL-source pipelines (code appears to `open()` URL strings) and whether re-running Jobs duplicates vector stores.
6. Notebook webhook mutations, DSPA/ISVC defaulting, and Route `spec.host` behaviour in Argo CD diffs (including `resources: null` and `alternateBackends: []` normalization).
7. ISVC RawDeployment pods with `sidecar.istio.io/inject: "true"` (README expects 2/2 containers); no external exposure by default; `vllm-serving-runtime-<device>` acceptance.
8. Imagestream tag `s2i-generic-data-science-notebook:2024.2` exists in `redhat-ods-applications`, and `openshift/tools` is pullable from tenant namespaces (internal registry enabled).
9. Shield `<key>/<id>` resolution on `inline::llama-guard` with Llama Stack 0.6.1.
10. Notebook-path compatibility of `llama-stack-client==0.2.22` (`vector_dbs` API) against a 0.6.x server.
11. Hugging Face gated-model access and download time; GPU scheduling with the default `nvidia.com/gpu` toleration and no nodeSelector.
12. Whether the Llama Stack Inspect/providers page exposes provider configs (e.g. remote `api_token`) to the unauthenticated UI.
---

## ai-virtual-agent (v1.1.19)

**Source:** https://github.com/rh-ai-quickstart/ai-virtual-agent, tag `v1.1.19` (commit `81f173c8572d37f2c4cccd11cf42b385894d0912`, 2026-10-22).
**Citations:** Paths with no prefix are repo paths at the pinned commit. Paths written as `{chart-x.y.z}/…` are files inside the subchart tarballs that `helm dependency build` pulled from `https://rh-ai-quickstart.github.io/ai-architecture-charts`, at the versions in `deploy/cluster/helm/Chart.lock`. Those files are not in the git repo.
**Method:** I read the code and ran `helm lint` and `helm template` (Helm v4.2.2). Lint passes with one INFO: icon missing. Renders used:
- `helm template t deploy/cluster/helm -n tenant-a` (defaults)
- `helm template ai-virtual-agent … --set configure-pipeline.notebook.create=false` plus (a) local models `global.models.llama-3-2-3b-instruct.enabled=true`, `llama-guard-3-8b.enabled=true`; (b) a remote model `global.models.my-llm.{enabled,id,url,apiToken}`; (c) all optional components (`oracle-db`, `oracle-sqlcl`, `github-mcp`, `defaultPipeline`).

I did not run any upstream scripts or code.

**Changes on `main` (c50b5ea4, 2026-11-10):** The only difference from the tag is three added lines in `deploy/cluster/helm/values.yaml:167-169`, which set `configure-pipeline.pipelineStorage.externalStorage.region: default`. On the tag, the DSPA object-storage block has no region. Also note that the repo's default branch is `dev` (85f3f1c0, chart 1.1.18, older). A plain `git clone` gets `dev`, not `main`.

---

### 1. What it deploys and how upstream installs it

**What it is.** A multi-user web app (React UI served by a FastAPI backend behind an OpenShift `oauth-proxy`) for creating "virtual agents". Each agent has a model, a prompt, optional knowledge bases (RAG over pgvector) and tools (Llama Stack built-ins and MCP servers). Agents run through Llama Stack, or through optional LangGraph/CrewAI runners (README.md:6-35).

The umbrella chart also deploys:
- Llama Stack
- pgvector (PostgreSQL)
- S3-compatible storage (S4)
- an ingestion service plus a Data Science Pipelines (DSPA) instance for building knowledge bases
- three demo travel MCP servers
- optionally, vLLM KServe InferenceServices for the models (`deploy/cluster/helm/Chart.yaml:26-48`)

**Upstream install procedure** (`deploy/cluster/Makefile`, `deploy/cluster/scripts/`):

1. `make install NAMESPACE=<ns> [LLM=… LLM_ID=… LLM_URL=… LLM_API_TOKEN=… LLM_TOLERATION=… SAFETY=… SAFETY_URL=… ORACLE=true …]` (README.md:87-96; INSTALLING.md:190-235). `NAMESPACE` is mandatory (Makefile:61-65).
2. `install-namespace`: `oc create namespace` and `oc label namespace <ns> modelmesh-enabled=false`. **This happens outside Helm** (Makefile:117-119).
3. `deps`: `helm dependency update` (Makefile:107-109).
4. `scripts/install_with_env.sh` sources `collect_env_vars.sh`, which **prompts interactively** unless the variables are already set:
   - `HF_TOKEN` (collect_env_vars.sh:71)
   - `ADMIN_USERNAME`, `ADMIN_EMAIL` (:75-76)
   - `TAVILY_API_KEY` (:85)
   - `SERPAPI_API_KEY` (:93)
   - `MAAS_API_BASE/KEY/MODEL_NAME` (:101-105)

   DB and S3 credentials are not prompted; they default to `postgres/rag_password/rag_blueprint` and `storageadmin/storagesecret` (:109-115).
5. The script runs `helm upgrade --install ai-virtual-agent helm -n <ns>` (install_with_env.sh:29) with many `--set` flags. **An Argo CD values file must reproduce these:**
   - pgvector creds (:32-34) and S3 creds (:37-38, :93-94)
   - `llm-service.secret.hf_token` (:41)
   - `global.models.<LLM|SAFETY>.{enabled,id,tolerations,url,apiToken}` (:50-77)
   - `llama-stack.secrets.TAVILY_SEARCH_API_KEY` (:78-80); `LLAMA_STACK_ENV` → `llama-stack.secrets` (:81-83)
   - **`configure-pipeline.notebook.create=false`** (:86)
   - **`ingestion-pipeline.defaultPipeline.enabled=false`** (:91)
   - **`ingestion-pipeline.authUser=ingestion-pipeline`** (:95)
   - `seed.admin_user.*` (:98-103) and `runners.*` (:106-136)
   - SerpApi/Tavily keys into `apiKeys.*` and into **plaintext `env` of the MCP Deployments** (:139-147)
   - Oracle (:150-153) and GCP/Vertex (:156-164)
   - free-form `EXTRA_HELM_ARGS` (:167-172)
6. Post-install steps outside Helm: `oc rollout status deploy/ai-virtual-agent` (hardcoded name), and `oc wait job/oracle-db-tpcds-populate` when Oracle is enabled (Makefile:124-129).
7. Xeon: users must uncomment blocks in `values.yaml` (README.md:97; values.yaml:298-347).
8. Uninstall runs `helm uninstall`, then deletes PVCs matching `pg|aws-compatible-storage|oracle-data` and all pods in the namespace (Makefile:143-153).

Other notes:
- README.md:282 says Makefile targets load `.env`. No `.env` include was found in `deploy/cluster/Makefile`.
- README/INSTALLING require **cluster-admin**, "for installing ClusterRole resources for OAuth authentication" (README.md:64-66; INSTALLING.md:110-115).

### 2. Chart inventory

**Parent chart:** `deploy/cluster/helm`, `ai-virtual-agent` 1.1.19, appVersion "1.1.19" (Chart.yaml:1-24).

| Template | Renders |
|---|---|
| templates/deployment.yaml | Backend Deployment: init `wait-for-llamastack` (:37-51), `oauth-proxy` sidecar (:53-85, omitted when `e2e.enabled`), app container (:87-228) |
| templates/service.yaml | Service with ports 8888 (proxy https), 8887 (proxy http), 8000 (backend direct); serving-cert annotation `ai-virtual-agent-tls` hardcoded (:6) |
| templates/route.yaml | Route `<fullname>-authenticated`, reencrypt → port `proxy` |
| templates/rbac.yaml | Role, RoleBinding, ClusterRoleBinding to `system:auth-delegator` |
| templates/secret.yaml | `<fullname>-env` (runner/API keys) |
| templates/sessionsecret.yaml | `ai-virtual-agent-proxy` cookie secret (fixed name) |
| templates/serviceaccount.yaml | SA (name fixed to `ai-virtual-agent-proxy-sa` via values.yaml:33) |
| templates/hpa.yaml | HPA if `autoscaling.enabled` |
| templates/tests/test-connection.yaml | Helm test Pod (busybox) |

**Dependencies** (Chart.yaml:26-48; Chart.lock:1-24; all from `https://rh-ai-quickstart.github.io/ai-architecture-charts`):

| Subchart | Version | Condition | Notes |
|---|---|---|---|
| pgvector | 0.5.5 | always | StatefulSet `pgvector`, image `docker.io/pgvector/pgvector:pg17` |
| mcp-servers | 0.5.15 | always | Generic MCP deployer (Deployment or ToolHive `MCPServer`). Its Chart.lock lists `toolhive-operator-crds` 0.0.34 and `toolhive-operator` 0.2.21 from stacklok, but its Chart.yaml declares no dependencies (stale lock) |
| llm-service | 0.5.10 | always (renders only for enabled models) | KServe ServingRuntime/InferenceService for vLLM |
| **llama-stack** | **0.8.6** | always | Plain Deployment by default (`managedByOperator: false`, {llama-stack-0.8.6}/values.yaml:14) |
| configure-pipeline | 0.6.0 | always | DSPA and an optional Notebook. Nests `aws-compatible-storage` 0.2.0 (S4) under condition `aws-compatible-storage.enabled` ({configure-pipeline-0.6.0}/Chart.yaml:3-7) |
| ingestion-pipeline | 0.7.9 | always | Ingestion API Deployment and optional seed Jobs |
| oracle-db | 0.5.5 | `oracle-db.enabled` (default false) | Oracle 23ai, TPC-DS loader, **custom SCC** |

**RAG quickstart and Llama Stack:** It depends on the **llama-stack chart 0.8.6** from ai-architecture-charts. It does **not** depend on the RAG quickstart chart. The only RAG-repo references are the optional Notebook, which clones `https://github.com/rh-ai-quickstart/RAG.git` ({configure-pipeline-0.6.0}/values.yaml:18), and an example pipeline in ingestion-pipeline values ({ingestion-pipeline-0.7.9}/values.yaml:108-112).

**Important parent values** (`deploy/cluster/helm/values.yaml`):

| Key | Default | Line |
|---|---|---|
| `image.repository/tag/pullPolicy` | `quay.io/rh-ai-quickstart/ai-virtual-agent` / `1.1.19` / `Always` | 9-14 |
| `serviceAccount.annotations` | OAuth redirect reference to Route **`ai-virtual-agent-authenticated`** (hardcoded) | 29-30 |
| `serviceAccount.name` | `ai-virtual-agent-proxy-sa` | 33 |
| `podSecurityContext` / `securityContext` | `{}` | 42-51 |
| `resources` | `{}` | 61 |
| `volumes` | secrets `ai-virtual-agent-tls`, `ai-virtual-agent-proxy` | 92-100 |
| `pgSecret` | `pgvector` | 118 |
| `llama_stack_url` | `http://llamastack:8321` | 120 |
| `e2e.enabled` | false (true removes oauth-proxy and sets `LOCAL_DEV_ENV_MODE`) | 126-127 |
| `runners.{langgraph,crewai}.{llm_api_base,llm_api_key,default_model}` | "" | 131-139 |
| `mcp.{travel_research,hotel,flight}_url` | `http://mcp-*:8000/mcp` | 143-146 |
| `apiKeys.{tavily,serpapi}` | "" | 149-151 |
| `sessionSecret` | `{}` (falls back to random) | 153 |
| `seed.admin_user.username` | `kubeadmin` | 156-158 |
| `pgvector.extraDatabases` | `ai_virtual_agent` | 161-164 |
| `configure-pipeline.aws-compatible-storage` | enabled; `sampleFileUpload.enabled: true` (GitHub PDF); s3 `storageadmin/storagesecret` | 166-178 |
| `ingestion-pipeline.defaultPipeline.S3` | storageadmin creds, `http://aws-compatible-storage:7480` | 180-187 |
| `attachments` | enabled, endpoint `aws-compatible-storage:7480`, bucket `attachments` | 191-196 |
| `oracle-db.enabled` | false | 198-199 |
| `llama-stack.auth.provider_config` | custom, endpoint **`http://ai-virtual-agent:8887/validate`** (hardcoded) | 202-205 |
| `llama-stack.auth.access_policy` | ABAC rules (admin-only create/update/delete) | 206-262 |
| `llama-stack.secrets.TAVILY_SEARCH_API_KEY` | "" | 263-264 |
| `mcp-servers.mcp-servers.{travel-research,hotel,flight}` | enabled, `deploymentMode: deployment`, image tag `latest` | 268-296 |
| `global.models` / `global.mcp-servers` | commented-out examples | 298-351 |

### 3. Rendered resources

Default values, release `t`, namespace `tenant-a`. With the upstream release name `ai-virtual-agent`, the `t-ai-virtual-agent*` names become `ai-virtual-agent*`.

| Kind | Name | Scope | Notes |
|---|---|---|---|
| ServiceAccount | ai-virtual-agent-proxy-sa | NS | OAuth redirect annotation; token automounted |
| ServiceAccount | aws-compatible-storage | NS | |
| ServiceAccount | t-ingestion-pipeline | NS | |
| Secret | ai-virtual-agent-proxy | NS | `randAlphaNum 32` (drift, see §13) |
| Secret | t-ai-virtual-agent-env | NS | empty `data` unless keys set |
| Secret | pgvector | NS | default password `rag_password` |
| Secret | huggingface-secret | NS | rendered unless a `lookup` finds an existing one |
| Secret | llama-stack-env | NS | |
| Secret | aws-compatible-storage-credentials | NS | storageadmin/storagesecret |
| Secret | rag-pipeline-secrets, rag-ingestion-pipeline-secret | NS | only when `notebook.create` (subchart default true; installer sets false) |
| ConfigMap | run-config | NS | Llama Stack config. **Model `apiToken` lands here in plaintext.** Backend patches it at runtime |
| ConfigMap | vllm-chat-templates | NS | `lookup`-guarded |
| ConfigMap | pgvector-initsql | NS | creates DBs on first init only |
| ConfigMap | aws-compatible-storage-config | NS | |
| PVC | llama-stack-data | NS | 2Gi RWO |
| PVC | aws-compatible-storage-data | NS | 10Gi RWO |
| PVC | pipeline-vol | NS | 1Gi RWO (notebook only) |
| Role / RoleBinding | t-ai-virtual-agent | NS | secrets get/list; configmaps and deployments get/list/patch/update; toolhive mcpservers get/list |
| Role / RoleBinding | secret-writer / secret-writer-binding | NS | ingestion SA: secrets create/get/list/watch/update/delete |
| **ClusterRoleBinding** | proxy-can-create-token-reviews-tenant-a | **Cluster** | → ClusterRole `system:auth-delegator` (rbac.yaml:55-69) |
| Service | t-ai-virtual-agent | NS | 8888/8887/8000 |
| Service | llamastack | NS | 8321 |
| Service | pgvector | NS | 5432 |
| Service | aws-compatible-storage | NS | 5000 UI, 7480 S3 |
| Service | t-ingestion-pipeline | NS | 80→8000 |
| Service | mcp-travel-research, mcp-hotel, mcp-flight | NS | 8000, label `app.kubernetes.io/component=mcp-server` |
| Deployment | t-ai-virtual-agent | NS | backend and oauth-proxy |
| Deployment | llamastack | NS | Recreate; init waits for model endpoints |
| Deployment | aws-compatible-storage | NS | only component with resources and a restricted securityContext |
| Deployment | t-ingestion-pipeline | NS | init waits for DSPA and Llama Stack |
| Deployment | mcp-travel-research, mcp-hotel, mcp-flight | NS | |
| StatefulSet | pgvector | NS | volumeClaimTemplate `pg-data` 5Gi (PVC `pg-data-pgvector-0` is not a chart object) |
| Job | aws-compatible-storage-upload-sample-docs | NS | plain Job (not a hook), `ttlSecondsAfterFinished: 86400` |
| DataSciencePipelinesApplication | dspa | NS | always rendered; MariaDB 10Gi |
| Notebook | rag-pipeline-notebook | NS | only when `notebook.create` |
| Route | t-ai-virtual-agent-authenticated | NS | reencrypt, Redirect |
| Pod | t-ai-virtual-agent-test-connection | NS | `helm.sh/hook: test` |

**Conditional resources** (seen in the other renders):
- InferenceService `<model-key>` and Service `<model-key>-vllm` per enabled model **without** `url`.
- ServingRuntime `vllm-serving-runtime-<device>` per device of **any** enabled model. This includes remote-URL models ({llm-service-0.5.10}/templates/serving-runtime.yaml:4-8), so KServe CRDs are needed even when the model is external.
- HPA.
- `MCPServer` (ToolHive modes).
- `LlamaStackDistribution` (operator mode).
- Secret `gcp-service-account`.
- Jobs `add-default-ingestion-pipeline` / `add-<key>-pipeline`.
- Oracle: SA, three `oracle-db-user-*` Secrets, ConfigMap, Service, StatefulSet, Job `oracle-db-tpcds-populate`, and the **cluster-scoped SCC `oracle-db-scc`**.
- `mcp-oracle-sqlcl` and `mcp-github-mcp` Deployments/Services.
- With `ingestion-pipeline.enableSigning`: Roles/RoleBindings **in other namespaces** (`openshift-pipelines`, `trusted-artifact-signer`) and a CronJob ({ingestion-pipeline-0.7.9}/templates/rbac.yaml:27-77).

**Operator-created (not in the chart):** DSPA pods, MariaDB PVC and API route; KServe predictor resources; the `ai-virtual-agent-tls` serving-cert Secret from service-ca.

### 4. MCP servers inventory

**How they are deployed.**
- The `mcp_servers/` code is built into images `quay.io/rh-ai-quickstart/mcp-{travel-research,hotel,flight}`. CI publishes `:<version>` and `:latest` tags (.github/workflows/release.yml:73-101).
- They are deployed by the mcp-servers subchart as plain Deployment + Service (`deploymentMode: deployment`), **enabled by default** (values.yaml:268-296).
- To disable one, set `mcp-servers.mcp-servers.<name>.enabled: false`.
- Pods have no securityContext, resources, probes or authentication ({mcp-servers-0.5.15}/templates/deployment.yaml:14-99). Image tag is `latest` with `imagePullPolicy: Always` (:50-51).
- API keys go in via `env` (plaintext in the pod spec) or `envSecrets` (:58-77). The installer uses plaintext `env` (install_with_env.sh:139-147).

**How they are wired.**
- They are **not** registered as Llama Stack tool groups by default. Only `builtin::websearch` and `builtin::rag` are registered ({llama-stack-0.8.6}/templates/configmap.yaml:189-199; `global.mcp-servers` is commented out in values.yaml:349-351).
- The backend gets their URLs as env vars (deployment.yaml:183-194). Only the LangGraph/CrewAI "Travel Vacation Planner" templates use them (backend/agent_templates/travel_vacation_planner.yaml:17-27; travel_vacation_planner_crewai.yaml:24-28).
- The UI "discover" feature lists Services labeled `app.kubernetes.io/component=mcp-server` and ToolHive `MCPServer`s **in the backend's own namespace** (backend/app/services/k8s_mcp_discovery.py:40-47, 90-100, 175-181, 207). The user can then register them (§5).

All three servers are Python 3.11 FastMCP using streamable-http on `0.0.0.0:8000`, with no auth (`mcp_servers/*/server.py`). They run as the image default user from `python:3.11-slim` with no `USER` set (`mcp_servers/*/Containerfile:1-12`). Dependencies: `mcp>=1.26.0,<2` and unpinned `requests` (`requirements.txt`).

| Server (default) | Tool | Purpose / external call | Credentials | Classification |
|---|---|---|---|---|
| travel-research (**on**) | `tavily_travel_search(query, max_results=5)` (travel_research_mcp/server.py:25-63) | POST `https://api.tavily.com/search` with the query (:34-44) | `TAVILY_API_KEY` env (:29); without it, returns an error string (:30-31) | Read-only. Sends user/LLM query text to a third-party SaaS |
| hotel (**on**) | `google_hotels_search(destination, start_date, end_date, adults=2, preferences="")` (hotel_mcp/server.py:26-107) | GET `https://serpapi.com/search.json` engine `google_hotels` (:46-65) | `SERPAPI_API_KEY` (:36) | Read-only. Query text sent to SerpApi |
| flight (**on**) | `iata_lookup(location)` (flight_mcp/server.py:181-193) | Static city map, else GET `https://serpapi.com/locations.json` (:141-178) | `SERPAPI_API_KEY` | Read-only |
| flight (**on**) | `google_flights_search(origin, destination, depart_date, return_date, passengers=1, cabin="economy")` (:196-328) | GET `serpapi.com/search.json` engine `google_flights` (:252-270). Upstream error bodies are echoed back (:271-275) | `SERPAPI_API_KEY` | Read-only |
| weather (off) | Not in this repo; image `quay.io/rh-ai-quickstart/mcp-weather`, transport sse ({mcp-servers-0.5.15}/values.yaml:3-14) | Unknown | Unknown | Unknown (not found) |
| oracle-sqlcl (off; on with installer `ORACLE=true`, install_with_env.sh:150-153) | Tool list not in this repo ({mcp-servers-0.5.15}/values.yaml:16-34) | SQL against in-namespace Oracle DB, mounting secret `oracle-db-user-sales-reader` (a read-only DB user, {oracle-db-0.5.5}/values.yaml:117-120) | Oracle user secret | **Accesses sensitive data.** Needs admin approval |
| github-mcp (off) | Tool list not in this repo. The values comment shows a `GITHUB_TOOLS` filter example including `create_pull_request` ({mcp-servers-0.5.15}/values.yaml:36-50) | GitHub API | `GITHUB_PERSONAL_ACCESS_TOKEN` from `github-mcp-secret` (not created by the chart) | **Can write to external systems.** Needs admin approval |

**Related non-MCP tools:**

| Tool | Where it runs | Notes | Classification |
|---|---|---|---|
| `builtin::websearch` | Llama Stack `remote::tavily-search` provider; key `TAVILY_SEARCH_API_KEY` (configmap.yaml:122-126, 190-191) | Registered even when the key is empty | Read-only, external |
| `builtin::rag` | Llama Stack rag-runtime / `file_search` over vector stores (configmap.yaml:127-128, 192-193; backend/app/services/runners/llamastack_runner.py:432-436) | | Read-only, reads knowledge-base content |
| `brave-search` provider | Configured with an empty key; no tool group registered (configmap.yaml:117-121) | | n/a |
| CrewAI local tools `TavilySearchTool`, `GoogleHotelsTool`, `GoogleFlightsTool` | Run **inside the backend pod** using the backend's `TAVILY_API_KEY`/`SERPAPI_API_KEY` (backend/app/lib/agent_tools/*.py; crewai_runner.py:240-244) | Same calls as the MCP servers | Read-only, external |

**Tool allowlisting:** None. When an agent uses an `mcp::*` tool group, the runner passes `{"type":"mcp","server_label","server_url"}` with no `allowed_tools` and no approval setting. Every tool on that server is exposed to the model (llamastack_runner.py:439-456). Any tool id containing "search" is mapped to built-in `web_search` (:437-438).

### 5. How agents, knowledge bases and tools are configured

**Set at deploy time (values):**
- Models and shields: `global.models.*` with `registerShield` ({llama-stack-0.8.6}/values.yaml:139-171; configmap.yaml:162-184).
- Built-in tool groups (hardcoded in the template) and MCP tool groups via `global.mcp-servers.<name>.uri` (configmap.yaml:194-199).
- MCP server Deployments (mcp-servers values) and the URLs for LangGraph/CrewAI (`mcp.*`).
- Llama Stack ABAC `access_policy` (values.yaml:206-262).
- Runner LLM endpoints (`runners.*`).
- Admin seed user. `ADMIN_USERNAME` and a hardcoded `ingestion-pipeline` user are seeded as **admin** by Alembic at every pod start (backend/migrations/env.py:72-79).
- Agent templates are baked into the image (`backend/agent_templates/*.yaml`) and synced into the DB at startup (backend/main.py:47-65; app/core/template_startup.py:23-112).

**Set at runtime (UI/API).** Agents, knowledge bases, MCP server registrations, inference providers, models, users, chat. **The backend enforces almost no server-side authorization on the mutating endpoints.** The frontend hides admin pages from non-admins, but that is client-side only (frontend/src/routes/_protected/_admin/route.tsx:17).

| Capability | Endpoint | Server-side check | Effect |
|---|---|---|---|
| Register / update / delete MCP server with **any URL** | POST/PUT/DELETE `/api/v1/mcp_servers` (mcp_servers.py:32-92, 270-338, 341-415) | **None** (no `get_current_user`/`require_admin_role`). `endpoint_url` is a bare `str` (schemas/mcp_servers.py:14) | Registered through `sync_client`, which sends `X-Forwarded-User: $ADMIN_USERNAME` (api/llamastack.py:75-98). This **bypasses Llama Stack's admin-only `tool_group` policy** |
| Create / delete agent (tools, KB ids, shields, `runner_type`, **`graph_config` with arbitrary MCP URLs**) | POST/DELETE `/api/v1/virtual_agents` (virtual_agents.py:181-200, 235-262; schemas/agent.py:18-33) | None | LangGraph's `GraphEngine` expands `${VAR:default}` from **backend pod env** across the whole user-supplied `graph_config` (graph_engine.py:38-55, 480). Backend env includes `DB_PASS`, API keys and the S3 secret, so user-supplied config can read pod secrets. Backend also makes direct HTTP calls to the MCP URLs in the config (graph_engine.py:255-409) |
| Initialize agents from templates | POST `/api/v1/agent_templates/initialize*` (agent_templates.py:204, 402, 466) | None | |
| Create / delete knowledge base (sources S3 with any endpoint/creds, URL list, GitHub repo/token) | POST/DELETE `/api/v1/knowledge_bases` (knowledge_bases.py:38-56; schemas/knowledge_bases.py:22-47) | None | Backend POSTs directly to the ingestion service (knowledge_bases.py:154-160); pipeline pods fetch the URLs |
| Register inference provider | POST `/api/v1/models/providers` (providers_management.py:106-235) | None | **Patches the Helm-managed `run-config` ConfigMap** (:181) and **restarts the `llamastack` Deployment** with a `restartedAt` annotation (:199-206), using the backend SA |
| Models CRUD | `/api/v1/models` (models_management.py:27-200) | None in backend | Forwards user headers, so Llama Stack's admin-only policy applies |
| Guardrails CRUD | `/api/v1/guardrails` (guardrails.py:18-58) | None | DB rows only; never enforced (§14) |
| User admin | `/api/v1/users` | `require_admin_role` (users.py:147-157, 211-265) | Enforced |
| Assign agents | POST `/api/v1/users/{id}/agents` | The user may modify **their own** list (users.py:352) | Users can self-assign any agent. Agents are also auto-assigned to all users by default (config.py:44-46; virtual_agents.py:85) |

**Answer:** Yes. Any user who can log in (§12) can add arbitrary MCP servers or URLs, inference-provider URLs, knowledge-base source URLs, and LangGraph graph configs at runtime. The existing controls are:
- UI hiding (client-side only)
- Llama Stack ABAC, which is bypassed for MCP registration because the backend registers with admin identity
- discovery that is limited to the backend's own namespace

No egress restriction exists and no URL allowlist was found.

### 6. Helm hooks and Jobs

No `pre-install`, `pre-upgrade` or `post-*` hooks exist anywhere in the parent chart or subcharts. A grep across all templates found only `helm.sh/hook: test`. So nothing maps to Argo CD PreSync/PostSync.

| Resource | Kind / trigger | What it does | Argo CD behavior | Idempotent |
|---|---|---|---|---|
| `<fullname>-test-connection` (templates/tests/test-connection.yaml:1-15) | Pod, `helm.sh/hook: test` | busybox `wget <svc>:8000` | Argo CD does not support Helm test hooks, so it is not applied during sync (verify on your Argo version) | n/a |
| `aws-compatible-storage-upload-sample-docs` ({configure-pipeline-0.6.0}/charts/aws-compatible-storage/templates/upload-sample-docs.yaml:1-114) | Plain Job, **on by default** (values.yaml:170-174) | `pip install boto3 requests` from PyPI, creates bucket `documents`, downloads the PDF from raw.githubusercontent.com and uploads it | Applied as a normal resource. **`ttlSecondsAfterFinished: 86400`** (:12) deletes it after 24h, so the app goes OutOfSync and the next sync re-creates and re-runs it. The Job template is immutable, so value changes cause sync errors without Replace | Yes (head_bucket then create; overwrite) |
| `add-default-ingestion-pipeline` ({ingestion-pipeline-0.7.9}/templates/default-pipeline-job.yaml) | Plain Job, off (installer sets false; e2e sets true) | curl POST `/add` to the ingestion service | One-shot, immutable, no TTL | Not verifiable (repeat POST behavior unknown) |
| `add-<key>-pipeline` (pipeline-job.yaml) | Plain Job, off | Same | Same | Same |
| `oracle-db-tpcds-populate` ({oracle-db-0.5.5}/templates/tpcds-job.yaml) | Plain Job, off | Loads TPC-DS (deadline 3600s) | One-shot | Unknown |
| `validate-embeddings` (db-validation-cronjob.yaml) | CronJob, off (`enableSigning`) | Every 5 min, downloads cosign/rekor/yq and checks the DB hash | n/a | — |
| Alembic migrations and admin seeding | Container entrypoint, not a hook (deploy/cluster/scripts/entrypoint.sh:10-12; migrations/env.py:72-79) | Runs at every backend pod start | Outside Argo control | Yes (seed checks for existing user) |

### 7. Cluster-scoped and privileged requirements

**Cluster-scoped:**
- **ClusterRoleBinding `proxy-can-create-token-reviews-<ns>` → `system:auth-delegator`** (rbac.yaml:55-69). Needed for the oauth-proxy delegate URL (TokenReview/SAR). A namespace admin cannot create it.
- **SCC `oracle-db-scc`** (oracle only): `runAsUser MustRunAs 54321`, `allowPrivilegeEscalation: true`, capabilities SETUID/SETGID, priority 10 ({oracle-db-0.5.5}/templates/oracle-scc.yaml:1-46). The name is fixed, so two namespaces conflict.

**Broad namespace RBAC:**
- Backend SA can get/list **all Secrets**, and get/list/patch/update **all ConfigMaps and Deployments** in the namespace (rbac.yaml:7-33). Patching any Deployment effectively allows arbitrary code execution inside the namespace.
- Ingestion SA has full Secret create/update/delete ({ingestion-pipeline-0.7.9}/templates/rbac.yaml:1-25).

**securityContext:** Parent and most subcharts set none:
- values.yaml:42-51 is empty; oauth-proxy, MCP, pgvector, llama-stack (`{}`) and ingestion (`{}`) set nothing.
- No privileged containers, hostPath, host networking, added capabilities or fixed UIDs, except Oracle.
- S4 and the upload Job are explicitly restricted-compliant ({configure-pipeline-0.6.0}/charts/aws-compatible-storage/values.yaml:211-227; upload-sample-docs.yaml:108-113).

Under restricted-v2 the pods should be admitted and mutated (random UID, caps dropped). Runtime risks to verify:
- pgvector (official postgres image, PVC at `/var/lib/postgresql`)
- llama-stack writing to `/.llama` (PVC) and `/.cache` (emptyDir)
- the backend image's `USER 1001` (deploy/cluster/Containerfile:47)

Oracle fails restricted-v2 without its SCC.

### 8. CRDs, operators and namespace labels

| API group/version | Kind | When rendered | Provider |
|---|---|---|---|
| route.openshift.io/v1 | Route | always | OpenShift |
| datasciencepipelinesapplications.opendatahub.io/v1 | DataSciencePipelinesApplication (`dspVersion: v2`) | **always** ({configure-pipeline-0.6.0}/templates/pipeline.yaml:1-37). Ingestion init blocks on `ds-pipeline-dspa:8888` health ({ingestion-pipeline-0.7.9}/templates/deployment.yaml:49-55) | OpenShift AI Data Science Pipelines |
| kubeflow.org/v1 | Notebook | `configure-pipeline.notebook.create` (subchart default **true**) | OpenShift AI workbenches |
| serving.kserve.io/v1beta1 | InferenceService (RawDeployment annotation) | Enabled model without `url` | OpenShift AI KServe |
| serving.kserve.io/v1alpha1 | ServingRuntime | Any enabled model | OpenShift AI KServe |
| toolhive.stacklok.dev/v1alpha1 | MCPServer | `deploymentMode: mcpserver`, or `auto` when CRD and `toolhive-system` namespace exist. Also referenced in the backend Role (rbac.yaml:34-42) | Stacklok ToolHive (not Red Hat) |
| llamastack.io/v1alpha1 | LlamaStackDistribution | `llama-stack.managedByOperator=true` (default false) | Llama Stack operator |
| security.openshift.io/v1 | SecurityContextConstraints | oracle-db enabled | OpenShift |
| autoscaling/v2 | HorizontalPodAutoscaler | `autoscaling.enabled` | core |

Also required implicitly:
- service-ca operator (service.yaml:6)
- OpenShift OAuth server
- the internal image registry with the `openshift/tools` imagestream
- the `redhat-ods-applications` notebook imagestream, if the Notebook is enabled
- the NVIDIA GPU stack for local models

**Namespace labels:** The upstream Makefile applies only `modelmesh-enabled=false` (Makefile:118). `opendatahub.io/dashboard=true` is set on InferenceService/ServingRuntime objects ({llm-service-0.5.10}/templates/inference-service.yaml:21; serving-runtime.yaml:26) but **not** on the namespace. No other namespace label requirement was found.

### 9. Images

| Image | Tag | Registry | Digest | Used by | Configurable via |
|---|---|---|---|---|---|
| quay.io/rh-ai-quickstart/ai-virtual-agent | 1.1.19 | quay.io | No | Backend and its init container (deployment.yaml:39, 92) | `image.repository/tag` (values.yaml:9-14). Pull `Always` |
| quay.io/openshift/origin-oauth-proxy | 4.17 | quay.io (OKD) | No | oauth-proxy sidecar | **Not configurable** (deployment.yaml:71) |
| busybox | none (latest) | docker.io (unqualified) | No | Helm test Pod | No (tests/test-connection.yaml:12) |
| docker.io/pgvector/pgvector | pg17 (floating) | docker.io | No | pgvector | `pgvector.image.*` ({pgvector-0.5.5}/values.yaml:10-14) |
| ogxai/distribution-starter | 0.6.1 | docker.io (unqualified) | No | llamastack and its init container | `llama-stack.image.*` ({llama-stack-0.8.6}/values.yaml:30-33) |
| vllm/vllm-openai | v0.11.1 (gpu), nightly (gpu-nightly-vllm) | docker.io (unqualified) | No | ServingRuntime | `llm-service.deviceConfigs.<dev>.image` ({llm-service-0.5.10}/values.yaml:7, 16) |
| quay.io/modh/vllm | rhoai-2.25-gaudi / rhoai-2.25-rocm | quay.io | No | hpu / gpu-amd | same (values.yaml:25, 34) |
| registry.redhat.io/rhaii/vllm-cpu-rhel9 | 3.4.0 | registry.redhat.io | No | cpu / xeon | same (values.yaml:43, 53) |
| quay.io/rh-ai-quickstart/mcp-travel-research, mcp-hotel, mcp-flight | latest | quay.io | No | MCP Deployments | `mcp-servers.mcp-servers.<n>.image.*` (values.yaml:273-293). Pull `Always` |
| quay.io/rh-aiservices-bu/s4 | 0.3.2 | quay.io | No | aws-compatible-storage | `configure-pipeline.aws-compatible-storage.image.*` |
| registry.access.redhat.com/ubi9/python-311 | latest | registry.access.redhat.com | No | upload-sample-docs Job | **No** (upload-sample-docs.yaml:22) |
| quay.io/rh-ai-quickstart/ingestion-pipeline | 0.7.9 | quay.io | No | Ingestion Deployment; also passed as `INGESTION_PIPELINE_IMAGE` to pipeline runs | `ingestion-pipeline.image.*`. Pull `Always` |
| image-registry.openshift-image-registry.svc:5000/openshift/tools | latest | internal | No | Ingestion init container, Jobs, CronJob | **No** (deployment.yaml:38; default-pipeline-job.yaml:24, 57; pipeline-job.yaml:29, 44) |
| …/redhat-ods-applications/s2i-generic-data-science-notebook | 2024.2 | internal | No | Notebook | **No.** The `notebook.image` value exists but the template hardcodes the image ({configure-pipeline-0.6.0}/templates/notebook.yaml:32, 84) |
| alpine/git | none | docker.io (unqualified) | No | Notebook init container | **No** (notebook.yaml:16) |
| quay.io/rh-ai-quickstart/mcp-weather, oracle-sqlcl, github-mcp | 0.5.15 (chart version), 0.5.15, 0.5.7 | quay.io | No | Optional MCP | mcp-servers values |
| container-registry.oracle.com/database/free | 23.5.0.0 | Oracle | No | Oracle (optional) | `oracle-db.oracle.image.*` |
| quay.io/rh-ai-quickstart/oracle-db-tpcds | 0.5.5 | quay.io | No | TPC-DS Job | **No** (tpcds-job.yaml:30, 108) |

No image is pinned by digest. Build-only base images: `python:3.11-slim` (MCP), `ubi9/nodejs-22` and `ubi9/python-312:latest` (deploy/cluster/Containerfile:2, 23). npm runs only at build time (:11).

### 10. Runtime downloads

| What | Who | Source | Ref |
|---|---|---|---|
| LLM and guard model weights | vLLM pods | Hugging Face Hub (`--model <id>`, `HF_TOKEN`, `HF_HUB_OFFLINE=0`, `--download-dir /vllm/model` on an **emptyDir**, so weights re-download on every restart) | {llm-service-0.5.10}/values.yaml:80-111; serving-runtime.yaml:39-42; inference-service.yaml:110-113 |
| Embedding models | Llama Stack inline `sentence-transformers` | Hugging Face. Default `nomic-ai/nomic-embed-text-v1.5`; knowledge bases default to `all-MiniLM-L6-v2`. Cache in `/.cache` emptyDir | configmap.yaml:50-51, 215-219 (verify behavior) |
| pip packages | upload-sample-docs Job | PyPI (`boto3`, `requests`) | upload-sample-docs.yaml:29 |
| Sample PDF | upload Job | `https://raw.githubusercontent.com/burrsutter/sample-pdfs/main/FantaCo/HR/FantaCo-Fabulous-HR-Benefits.pdf` | values.yaml:173-174 |
| Git repo | Notebook init (if enabled) | `https://github.com/rh-ai-quickstart/RAG.git` | configure-pipeline values.yaml:18; notebook.yaml:24 |
| Knowledge-base documents | DSPA pipeline pods | User-supplied S3 / URLs / GitHub. Docling processing (docs/knowledge-base-architecture.md:252-254); any Docling model download is not visible in this repo | schemas/knowledge_bases.py:22-47 |
| Tool calls | MCP pods, backend (CrewAI tools), Llama Stack (websearch) | api.tavily.com, serpapi.com | §4 |
| HF datasets | Llama Stack `datasetio` huggingface provider (configured; used only if dataset APIs are called) | Hugging Face | configmap.yaml:94-100 |
| Signing CronJob (off) | cosign/rekor from TAS route, yq from GitHub releases, sigstage TUF root | db-validation-cronjob.yaml:43-78 |
| Browser asset | UI | `cdn.dribbble.com` GIF | frontend/src/components/chat.tsx:60 |

### 11. Model connectivity

**Llama Stack runner (default).**
- Each enabled `global.models.<key>` becomes a `remote::vllm` inference provider with `base_url`, `api_token` (default `"fake"`), `max_tokens` (default 4096) and **`tls_verify` defaulting to false** ({llama-stack-0.8.6}/templates/configmap.yaml:32-42).
- **Dedicated model:** leave `url` empty. llm-service deploys a KServe InferenceService, and Llama Stack targets `http://<key>-vllm.<ns>.svc.cluster.local/v1` (_helpers.tpl:71-75; {llm-service-0.5.10}/templates/vllm-service.yaml).
- **External or shared endpoint:** set `global.models.<key>.url` and `apiToken` (installer: install_with_env.sh:66-77). No InferenceService is created, but a ServingRuntime still is.
- `remote-llm` key: a provider with no registered model ({llama-stack-0.8.6}/values.yaml:166-171).
- Vertex AI: `llama-stack.vertexai.*` plus `gcpServiceAccountFile` (configmap.yaml:43-49).
- **Endpoint auth is a bearer `api_token`, rendered in plaintext into the `run-config` ConfigMap** (configmap.yaml:38) **and into the init-container script in the Deployment spec** (deployment.yaml:66). The init container supports a `${env.VAR}` form, resolved from `llama-stack-env` or `extraSecretRefs` (deployment.yaml:43-65); use that pattern to keep tokens in Secrets (verify that Llama Stack resolves it at runtime).
- The `wait-for-models` init container blocks Llama Stack startup until every enabled model URL answers `/models` (deployment.yaml:66-80).

**LangGraph/CrewAI runners.** These call OpenAI-compatible endpoints directly, configured by `runners.<r>.llm_api_base/llm_api_key/default_model` (values.yaml:131-139; deployment.yaml:153-182; keys go to `<fullname>-env`).
- LangGraph falls back to env `LLAMA_STACK_URL` (config.py:27; langgraph_runner.py:106-108), but the chart sets **`LLAMASTACK_URL`** (deployment.yaml:119-120). Without `runners.langgraph.llm_api_base`, the base URL is unset and the client library default is used.
- CrewAI defaults to model `meta/llama-3.1-70b-instruct` or `gpt-4o-mini` with no base URL (crewai_runner.py:492-494, 541-571).
- In practice both runners need an explicit endpoint (verify).

Runtime additions are also possible through `/api/v1/models` and `/api/v1/models/providers` (§5).

### 12. Application authentication

| Entry point | Auth |
|---|---|
| Route `<fullname>-authenticated` → oauth-proxy :8888 | OpenShift OAuth (`-provider=openshift`, `-email-domain=*`). **No `-openshift-sar`, so any user who can log in to the cluster gets in.** Skip-auth for `^/metrics` and `^/validate$` (deployment.yaml:55-70). `/validate` is therefore reachable from outside without auth, but the handler itself checks the bearer token |
| Service port 8887 (oauth-proxy HTTP, in-cluster) | Same proxy. `/validate-token` is protected by delegate SAR "get secrets in namespace" (deployment.yaml:62) |
| **Service port 8000 (backend direct, in-cluster)** | **No auth.** The backend trusts `X-Forwarded-User` / `X-Forwarded-Email` (users.py:73-123). Any pod that can reach it can impersonate any user, including admins. Llama Stack also uses this port for attachment URLs (config.py:35-37; llamastack_runner.py:397-405) |
| Llama Stack :8321 | Custom auth provider → backend `/validate` (validate.py:67-109) → oauth-proxy `/validate-token` (token must be able to get secrets in the namespace) plus a user from `X-Forwarded-User`; then ABAC |
| MCP Services :8000 | None |
| pgvector :5432 / S4 :7480 | Static default credentials. S4 UI auth and Route are disabled ({configure-pipeline-0.6.0}/values.yaml:10-13) |
| Notebook (if enabled) | `inject-auth` annotation, but `NOTEBOOK_ARGS` sets an empty token and password (notebook.yaml:8, 75-79) |
| `e2e.enabled=true` | Removes oauth-proxy and sets `LOCAL_DEV_ENV_MODE`, making every auto-created user admin (deployment.yaml:53, 121-124; users.py:110; auth.py:64-71). Test-only |

**Users inside the app:**
- Users are auto-created on first request with role `user` (users.py:107-117).
- Chat sessions are scoped per user (chat_sessions.py:156, 217).
- Agents, knowledge bases, MCP servers and guardrails are global to the instance.
- Agent assignment is not a security boundary: auto-assign is on, self-assign is allowed, and `/chat` does not check assignment (chat.py:40-47).
- Attachments have no ownership check (attachments.py:103-104, 140-141).
- CORS is `*` with credentials (backend/main.py:101-109).

### 13. Secrets

| Secret | Contents | Generation | Argo CD / security issue |
|---|---|---|---|
| `ai-virtual-agent-proxy` (fixed name) | `session_secret` | `sessionSecret.value` or **`randAlphaNum 32`** (sessionsecret.yaml:9) | **Changes every render**, so the app is permanently OutOfSync and each sync rotates the cookie secret. Fix: set a value, or `ignoreDifferences` on `/data/session_secret` with `RespectIgnoreDifferences=true` |
| `<fullname>-env` | `LANGGRAPH_LLM_API_KEY`, `CREWAI_LLM_API_KEY`, `TAVILY_API_KEY`, `SERPAPI_API_KEY` (only if set) | Plain values (secret.yaml:10-21) | Secrets end up in Git values. No `existingSecret` option |
| `pgvector` | user, password, host, port, dbname, jdbc-uri, uri | Defaults `postgres/rag_password/rag_blueprint` ({pgvector-0.5.5}/values.yaml:84-90; templates/secret.yaml:1-18) | Same well-known password in every tenant. Use `pgvector.secret.create: false` plus your own Secret |
| `huggingface-secret` | `HF_TOKEN` | Skipped if a **`lookup`** finds an existing one ({llm-service-0.5.10}/templates/secret.yaml:1-10) | `lookup` returns empty under Argo, so it is always rendered (empty token by default) and conflicts with a pre-created Secret. Use `llm-service.secret.enabled: false` |
| `llama-stack-env` | Keys from `llama-stack.secrets`; `GOOGLE_APPLICATION_CREDENTIALS` path | Plain values ({llama-stack-0.8.6}/templates/secret.yaml:1-13) | Use `extraSecretRefs` ({llama-stack-0.8.6}/values.yaml:136) |
| `gcp-service-account` | SA JSON | `--set-file` (secret.yaml:15-24) | File content in values |
| `aws-compatible-storage-credentials` | `AWS_ACCESS_KEY_ID/SECRET` (+UI creds if auth on) | AVA values `storageadmin/storagesecret` (values.yaml:175-178) | Static. `s3.existingSecret` is supported but `fail`s when `notebook.create` and `secret.create` are both true (pipeline-ingestion-secret.yaml:18-19) |
| `rag-pipeline-secrets`, `rag-ingestion-pipeline-secret` | Endpoints; copies of S3 creds | Notebook only | |
| `oracle-db-user-{system,sales,sales-reader}` | username, password, connection strings | **`lookup`, else `randAlphaNum 16`** ({oracle-db-0.5.5}/templates/oracle-user-secrets.yaml:8-14) | Under Argo, a new password on every render, which drifts and breaks DB logins |
| `github-mcp-secret` | GitHub PAT | Referenced, not created | Must be provided |
| `ai-virtual-agent-tls` | Serving cert | service-ca | Not chart-managed |
| Runtime-created secrets | Created by ingestion service (SA can create/delete) | Names not in repo | Not tracked by Argo |
| *(not Secrets)* | Model `apiToken` in the `run-config` ConfigMap and Deployment spec; MCP API keys as plaintext `env` from the installer | | Move to Secrets |

### 14. Guardrails and safety

- **Llama Guard shields:** Enable a guard model, for example `global.models.llama-guard-3-8b.enabled=true` (installer `SAFETY=`). Llama Stack registers shield `<key>/<id>` with the `inline::llama-guard` provider ({llama-stack-0.8.6}/values.yaml:146-159; configmap.yaml:73-77, 176-184).
- **Input shields:** Per-agent `input_shields` (schemas/agent.py:24). Run manually before each turn in the Llama Stack runner (llamastack_runner.py:504-552, 614-617). **Fails open:** shield errors are logged and the content passes (:550-552).
- **Output shields:** Stored per agent (schemas/agent.py:25), but **no enforcement was found** in any runner.
- **LangGraph/CrewAI runners:** no shield handling found.
- **Guardrails API/table:** DB CRUD only (models/guardrails.py:14-26; api/v1/guardrails.py). Not used by the runners.
- **Llama Stack ABAC** `access_policy` (values.yaml:206-262). Partially bypassed (§5).
- No TrustyAI or NeMo Guardrails integration was found.

### 15. Networking

**Routes:**
- One Route, `<fullname>-authenticated`: reencrypt with service-ca, insecure traffic redirected, no explicit host (route.yaml:1-18).
- S4 UI and S3 API Routes and Ingresses are disabled (configure-pipeline values.yaml:12-13).
- DSPA object-storage external route is disabled (pipeline.yaml:28). The DSPA API server route is operator-managed (`enableOauth: true`, pipeline.yaml:12).
- Llama Stack is not exposed (`network.exposeRoute` applies to operator mode only).

**NetworkPolicies:** None in any chart.

**In-namespace traffic:**
- backend → llamastack:8321, pgvector:5432, aws-compatible-storage:7480, `<release>-ingestion-pipeline`:80, mcp-*:8000 (LangGraph), the Kubernetes API (discovery, ConfigMap/Deployment patch)
- llamastack → backend :8887 (/validate) and :8000 (attachments), `<key>-vllm`:80, pgvector, any registered MCP URL
- ingestion → `ds-pipeline-dspa:8888`, llamastack

**External egress required:**
- huggingface.co and its CDN (vLLM, embeddings)
- api.tavily.com (travel-research MCP, Llama Stack websearch, CrewAI tool)
- serpapi.com (hotel and flight MCP, CrewAI tools)
- External model or MaaS endpoints
- PyPI and raw.githubusercontent.com (upload Job)
- github.com (Notebook, if enabled)
- User-supplied knowledge-base source URLs
- **Any user-registered MCP / provider / graph URLs** (SSRF surface from backend and Llama Stack pods)
- Image registries: quay.io, docker.io, registry.redhat.io, registry.access.redhat.com, internal registry

### 16. Storage

| PVC | Size | Access | Owner | Notes |
|---|---|---|---|---|
| `pg-data-pgvector-0` (volumeClaimTemplate) | 5Gi | RWO | pgvector StatefulSet ({pgvector-0.5.5}/values.yaml:61-68) | PostgreSQL 17 with DBs `rag_blueprint` (vector) and `ai_virtual_agent` (backend). Survives uninstall and app deletion. The DB init script runs only on first init |
| `llama-stack-data` | 2Gi | RWO | {llama-stack-0.8.6}/templates/pvc.yaml:1-11 | Llama Stack SQLite kv/sql stores and files (configmap.yaml:138-149). Forces a single replica (Recreate) |
| `aws-compatible-storage-data` | 10Gi | RWO | S4 (aws-compatible-storage values.yaml:74-82) | Buckets `documents`, `attachments`, `mlpipeline` (no bucket-creation step for `mlpipeline` was found) |
| `pipeline-vol` | 1Gi | RWO | Notebook only | |
| DSPA MariaDB | 10Gi | operator | pipeline.yaml:20-24 | |
| `oracle-data` | 10Gi | RWO | Oracle only | |

No `storageClassName` is set on the pgvector or Llama Stack PVCs; S4 has `storage.data.storageClass`. Ephemeral volumes: vLLM `/vllm` (model cache) and `/dev/shm` 2Gi in memory; Llama Stack `/.cache`.

### 17. Hardware

| Component | Requests / limits |
|---|---|
| vLLM, models with a `resources` block (e.g. 1B/3B/8B, guard models) | Requests cpu 1 / 16Gi, limits cpu 2 / 32Gi, plus `nvidia.com/gpu: 1` ({llm-service-0.5.10}/values.yaml:128-134; inference-service.yaml:32-46) |
| vLLM, models without `resources` | cpu 1-2 / 4-8Gi plus one accelerator (inference-service.yaml:57-78) |
| Llama 3.3 70B | 4 GPUs, 200Gi / 300Gi memory |
| Xeon device | 16-32 vCPU, 64Gi (values.yaml:52-78) |
| Default tolerations | `nvidia.com/gpu` NoSchedule. Default device `gpu` (values.yaml:1, 9-11) |
| S4 | 250m / 512Mi → 2 / 2Gi |
| Notebook | 1 CPU / 2Gi |
| Backend, oauth-proxy, Llama Stack, pgvector, ingestion, MCP | **No requests or limits** |

INSTALLING.md:75-76 calls for one 24GB+ GPU for the LLM and one for the safety model. No OpenShift AI hardware profiles or accelerator profiles are used; ServingRuntime carries only the `opendatahub.io/recommended-accelerators` annotation (serving-runtime.yaml:19-21). No GPU is needed when only external endpoints are used.

### 18. Stated product versions

- "OpenShift Cluster 4.16+ with OpenShift AI 2.19+" (INSTALLING.md:99).
- The `oc` link points to OCP 4.18 docs (INSTALLING.md:100).
- Implied by images: oauth-proxy 4.17 (deployment.yaml:71); vLLM `rhoai-2.25-*` and `rhaii/vllm-cpu-rhel9:3.4.0` ({llm-service-0.5.10}/values.yaml:25, 34, 43); notebook imagestream tag `2024.2`; DSP `v2`.
- No upper bound and no Helm version is stated. README lists only the products (README.md:56-62).

### 19. Multi-tenancy

**One instance per namespace.** Many names are fixed:
- `pgvector`, `llamastack`, `run-config`, `llama-stack-env`, `llama-stack-data`, `huggingface-secret`, `vllm-chat-templates`
- `mcp-*`, `aws-compatible-storage*`, `dspa`, `secret-writer`
- `ai-virtual-agent-proxy`, `ai-virtual-agent-tls`, `ai-virtual-agent-proxy-sa`
- InferenceServices named after model keys
- hardcoded `ai-virtual-agent` hostnames

**Different namespaces can coexist.**
- The only cluster-scoped default object is the ClusterRoleBinding, and its name carries the namespace suffix.
- Exception: the Oracle SCC `oracle-db-scc` has a fixed name and collides.
- Discovery and provider patching act only on the backend's own namespace.
- Route hosts default to `<name>-<ns>`.

**Isolation gaps:**
- No NetworkPolicies.
- Backend :8000 trusts identity headers.
- MCP servers have no auth.
- Identical default DB and S3 credentials in every tenant.
- Any cluster user can log in to any tenant's UI (no SAR).
- Runtime MCP / provider / knowledge-base URLs are unrestricted.
- The backend SA can read all Secrets and patch any Deployment in its namespace.

### 20. Argo CD compatibility: problems and fixes

| # | Problem | Evidence | Suggested fix |
|---|---|---|---|
| 1 | Release-name coupling. OAuth redirect and Llama Stack auth break unless the fullname is `ai-virtual-agent` (Argo uses the Application name as the release name) | values.yaml:30, 205; config.py:35-37; Route/Service named `<fullname>` (render with release `t` gave `t-ai-virtual-agent*`) | Set `spec.source.helm.releaseName: ai-virtual-agent` or `fullnameOverride: ai-virtual-agent` |
| 2 | Random session secret drift | sessionsecret.yaml:9 | Supply `sessionSecret.value` from a secret store, or use ignoreDifferences |
| 3 | `lookup` is empty under Argo: HF secret always rendered; Oracle passwords random per render; MCPServer auto-detection is false | llm-service secret.yaml:1-2, configmap.yaml:1-2; oracle-user-secrets.yaml:8-14; mcp-servers _helpers.tpl:61 | `llm-service.secret.enabled: false` with an external Secret; keep Oracle off or pre-create its Secrets; keep `deploymentMode: deployment` |
| 4 | Cluster-scoped ClusterRoleBinding (and Oracle SCC) | rbac.yaml:55-69 | Pre-provision per namespace from a platform/admin Application, or allow the specific kind in the AppProject |
| 5 | Upload Job with 24h TTL is re-created on every sync after expiry | upload-sample-docs.yaml:12; values.yaml:170-174 | Disable `sampleFileUpload.enabled`, or convert to an Argo hook (`argocd.argoproj.io/hook: PostSync` with a delete policy) in a wrapper |
| 6 | Backend mutates Helm-managed objects (`run-config` data; `llamastack` restartedAt annotation) | providers_management.py:181, 199-206 | Block `/api/v1/models/providers`, or `ignoreDifferences` on those fields. Self-heal reverts them otherwise |
| 7 | Installer-only values missing from chart defaults | install_with_env.sh:86, 91, 95 | Set explicitly in Argo values: `configure-pipeline.notebook.create=false`, `ingestion-pipeline.defaultPipeline.enabled=false`, `ingestion-pipeline.authUser=ingestion-pipeline`, credentials |
| 8 | Namespace creation and `modelmesh-enabled=false` label are outside Helm | Makefile:117-119 | Create the namespace and labels via the platform template or `managedNamespaceMetadata` |
| 9 | Secrets in values (HF token, API keys, model tokens in ConfigMap, MCP keys in plaintext env, DB/S3 defaults) | §13 | External Secrets plus `pgvector.secret.create:false`, `s3.existingSecret`, `llama-stack.extraSecretRefs`, MCP `envSecrets`, model `apiToken: ${env.VAR}` |
| 10 | Operator- or webhook-mutated CRs (DSPA, Notebook with inject-auth, InferenceService, ServingRuntime) may diff | pipeline.yaml; notebook.yaml:8 | Use ServerSideDiff or targeted ignoreDifferences (verify) |
| 11 | ServingRuntime rendered even for remote-only models (KServe CRD needed) | serving-runtime.yaml:4-8 | Accept, or drop it with a post-renderer or wrapper |
| 12 | Floating tags with `Always` pull (`mcp-*:latest`, `pg17`, `tools:latest`, `ubi9/python-311:latest`) | §9 | Pin version tags (MCP `:1.1.19` is published per release.yml:79-101) or digests via values; hardcoded ones need a wrapper or post-renderer |
| 13 | Helm test Pod not run by Argo | tests/test-connection.yaml:8 | Ignore |
| 14 | StatefulSet PVC not pruned on app deletion | {pgvector-0.5.5}/values.yaml:61-68 | Add a cleanup step in the deprovision flow |
| 15 | Long startup chains (init loops until models are up; progressDeadline 1800s backend / 3600s Llama Stack) can surface as Progressing or Degraded | deployment.yaml:9; {llama-stack-0.8.6}/values.yaml:49 | Expect long first syncs; no sync waves required |

### 21. Disconnected readiness

**Configurable through values:** backend, pgvector, Llama Stack, vLLM (per device), MCP, S4, ingestion and Oracle images; model URLs; MCP URLs; sample-file URLs.

**Hardcoded:**
- Images: oauth-proxy (`quay.io/openshift/origin-oauth-proxy:4.17`), busybox, alpine/git, the notebook image, `ubi9/python-311:latest`, `openshift/tools:latest` (internal registry), `oracle-db-tpcds`.
- Unqualified docker.io names: `ogxai/distribution-starter`, `vllm/vllm-openai`, `alpine/git`, `busybox`.
- All references are by tag, so mirroring needs ImageTagMirrorSet or value overrides; ImageDigestMirrorSet alone will not match.
- Endpoints compiled into code: Tavily and SerpApi (MCP servers and backend tools); Llama Stack default embedding model `nomic-ai/nomic-embed-text-v1.5` (configmap.yaml:219).
- Runtime Hugging Face downloads (vLLM with `HF_HUB_OFFLINE=0`, overridable via `llm-service.servingRuntime.env`; sentence-transformers); PyPI and GitHub in the upload Job.

**Outcome:** Offline operation needs pre-staged models (for example, an external model endpoint), mirrored images, disabled web-search MCP servers, and the upload Job disabled.

### 22. Verify on a live cluster

- pgvector (official postgres image) initializes under restricted-v2 with a random UID on the PVC.
- Llama Stack 0.6.1 writes correctly to `/.llama` and `/.cache`.
- The backend runs as a random UID.
- Llama Stack resolves `${env.VAR}` in `api_token`.
- Embedding models download successfully and `nomic-embed` vs `all-MiniLM-L6-v2` behaves as expected.
- The DSPA becomes ready against S4 without a `region` (main adds `region: default`) and the `mlpipeline` bucket exists or is auto-created.
- What the ingestion-pipeline image does at runtime (Docling model downloads, the Secrets it creates, repeated `/add` behavior).
- The `<key>-vllm` Service selector `app: isvc.<key>-predictor` matches KServe RawDeployment pod labels on the target OpenShift AI version, and the `sidecar.istio.io/inject` annotation has no effect.
- The notebook imagestream tag `2024.2` exists on the target OpenShift AI version.
- Argo CD diff noise on DSPA, Notebook, InferenceService and ServingRuntime.
- Argo CD skips the Helm test hook.
- The LangGraph/CrewAI fallback endpoint behavior when `runners.*` is unset (`LLAMA_STACK_URL` vs `LLAMASTACK_URL`).
- OAuth login works with the SA redirect reference under the chosen release name.
- Cross-namespace reachability of backend :8000, MCP, pgvector and S3 with the cluster's default network policy posture.
- Real tool lists for the `oracle-sqlcl`, `github-mcp` and `mcp-weather` images.
- First-sync duration with large model downloads relative to the progress deadlines.
