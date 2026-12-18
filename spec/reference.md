# AI Golden Paths: Project reference

Shared context for every session prompt in `spec/prompts/`. Section IDs (A1–A7, D1–D6) are stable; prompts refer to them by ID.

Upstream findings in A7 were verified on 2026-12-18. Re-verify them at the start of each session.

---

# Part A: Project context

## A1. Objective

Build a self-service AI enablement platform on Red Hat Developer Hub (RHDH), Red Hat OpenShift AI (RHOAI), and Red Hat OpenShift GitOps.

End users deploy preconfigured AI applications through a graphical interface. They don't need to know Kubernetes, OpenShift, Helm, YAML, or the CLI.

Use the existing Red Hat AI Quickstarts as the foundation. Turn them into automated, enterprise-ready self-service deployment workflows. Reuse upstream implementations; don't rebuild the AI applications themselves.

The goal isn't just to automate installation. The goal is a scalable platform that delivers AI capabilities as a self-service catalog to enterprise and government users.

## A2. User experience

End-user workflow:

1. Log into Red Hat Developer Hub.
2. Open the AI Quickstart catalog.
3. Select an AI application or use case.
4. Complete a short configuration form.
5. Click Create.
6. Follow deployment progress on the application's catalog page.
7. Get the application URL. It's shown when the request is submitted and goes live once the deployment is healthy.
8. Start using the application.

What the user sees at each stage:

- The Developer Hub task finishes when it opens the pull request. It doesn't track the Argo CD sync.
- Deployment progress appears on the application's catalog page through the Argo CD and Kubernetes/Topology plugins.
- Sandbox requests merge automatically once validation passes, so the app deploys without further action.
- Production requests wait for approval. The user is told that and given a link to the pull request.

End users must not have to:

- Use the OpenShift CLI.
- Clone repositories.
- Install Helm charts.
- Write or modify Kubernetes YAML.
- Configure GPU scheduling.
- Create OpenShift projects.
- Configure Argo CD applications.
- Create application credentials.

Platform administrators configure integrations and policies once. After that, approved applications can be provisioned through self-service.

## A3. Architecture

### Logical flow

```
End user
   |
Red Hat Developer Hub (Software Templates)
   |  opens a pull request
Deployments Git repository
   |  CI validation (schema, policy, ownership, quota, images)
   |  merge: auto for sandbox, approval for production
OpenShift GitOps (Argo CD)
   |-- Platform ApplicationSet: namespace, quota, LimitRange, RBAC, NetworkPolicy
   |-- Tenant ApplicationSet: application workloads
   |
OpenShift and OpenShift AI
   |
Running AI application (authenticated route)
```

### Repositories

- **Template repository:** this repository (`OpenShift_AI_Golden_Paths`). Holds Developer Hub templates, platform configuration, wrapper charts, schemas, policies, tests, and docs. `spec/` holds the project brief.
- **Deployments repository:** a separate repository (name in `spec/environment.md` B2). Argo CD watches it. It holds one directory per application instance.

### Component responsibilities

**Red Hat Developer Hub**
- AI application discovery and software template catalog.
- User input collection.
- Self-service request submission.
- Application ownership.
- Deployment status visibility.
- Links to deployed applications.
- Application documentation (TechDocs).

**Backstage Scaffolder**
- Basic input validation, for usability only. It isn't a security control.
- Generate the deployment request, allowlisted values, and catalog metadata.
- Record the requester from the authenticated identity.
- Open a pull request against the deployments repository.

**Deployments repository CI** (the server-side validation point)
- Validate request schema and parameters.
- Verify the requester belongs to the owner group.
- Run policy checks on rendered manifests: image sources, security context, cluster-scoped resources.
- Check quota and size against environment limits.
- Reject duplicate application names.

**OpenShift GitOps**
- Reconcile approved configuration.
- Deploy applications and track health.
- Maintain desired state and reconcile drift.
- Support updates, controlled rollback, and removal.

**OpenShift AI**
- Model serving.
- Workbenches where required.
- Hardware profiles.
- AI workload management.
- Shared model endpoints.

**OpenShift**
- Namespace isolation, RBAC, networking, routes.
- Resource quotas and limit ranges.
- Persistent storage.
- Application workloads.

### Architecture constraints

- Prefer existing supported integrations.
- No custom Backstage plugins for the MVP unless an essential requirement can't be met otherwise. If one is needed, document why and get approval.
- Don't build a replacement frontend for Developer Hub.
- Ansible Automation Platform is not a dependency. It may be considered later for additional workflows.

### Trust boundaries

**The Developer Hub Git credential is the most privileged credential in the user path.** Any template in the catalog can write anything that credential can write. The scaffolder API also accepts any parameters, whatever the form allows. Design around that:

1. **Credential scope.** The Developer Hub Git credential can only open pull requests against the deployments repository. It can't push to protected branches. Nothing pushes directly to `main`, not even the platform.
2. **Template control.** Templates load only from administrator-controlled locations. Developer Hub RBAC restricts who can register catalog entities and which templates each group can run.
3. **Ownership.** Each request records `requestedBy` from `${{ user.ref }}`, which the server resolves from the caller's identity. CI checks that `requestedBy` belongs to the requested owner group. Group membership comes from the catalog or the identity provider. Form-level restrictions are a convenience, not enforcement.
4. **Argo CD.** Administrators own the ApplicationSet templates. Tenant workloads use an AppProject limited to approved sources, namespace-scoped resources, and destinations inside the tenant's namespace. User input can't change:
   - the AppProject,
   - the destination cluster,
   - Git repository URLs,
   - Helm chart sources,
   - privileged workload settings,
   - cluster-scoped permissions.
5. **Helm values.** The ApplicationSet passes only an allowlist of request fields to charts. Any chart that takes user-influenced values gets a wrapper chart with a `values.schema.json` that rejects unknown keys.
6. **Separation.** Namespace provisioning (privileged, platform-owned) is separate from workload deployment (namespace-scoped, tenant-owned). The platform sets up the namespace, ownership, quota, and policy before any workload deploys.
7. **No cluster-admin.** Developer Hub never gets cluster-admin or broad cluster permissions.

## A4. Standing rules (every session)

- **No invented facts.** Never invent product versions, CRDs, API fields, scaffolder action names, or support statements. Cite the source for each: doc location, repo path at a pinned SHA, or command output.
- **Support classification.** Classify every component as product-supported, community Quickstart, or custom integration.
- **Community code.** Don't assume community repositories or example templates are production-ready or supported.
- **Reuse.** Reuse upstream implementations. Don't rebuild AI applications.
- **Cluster access.**
  - Read-only unless `spec/environment.md` B3 and the session prompt both allow more.
  - Never do any of these without explicit authorization for that specific action: deploy to production, change cluster-wide security settings, install operators, incur cloud costs, delete resources.
  - When a human runs cluster tests (B3), write exact, copy-pasteable test procedures with expected results, then stop and wait for the results.
- **Other projects.** Don't modify unrelated projects or repositories.
- **The brief.** Files under `spec/` are the project brief. Don't change them unless asked. Record decisions and deviations in `docs/decisions.md`.
- **Git.**
  - Make small, logical commits on the current branch.
  - Create remote repositories, push, open pull requests, or merge only if `spec/environment.md` B2 allows it.
  - Never commit directly to `main`.
- **Questions.** Ask only when missing information blocks progress or an action needs authorization. Otherwise choose a configurable default and record it in `docs/decisions.md`.
- **Test results.** Never fabricate them. Record failed tests and anything that couldn't be tested.
- **Documentation.** Describe the tested state. Mark untested content clearly.
- **Status file.** At the end of every session, update `docs/implementation-status.md` using the template in D6.
- **Red Hat docs.** docs.redhat.com blocks automated fetching. Use the AsciiDoc sources on GitHub where they exist (for example `openshift/openshift-docs` on the matching `enterprise-4.x` branch). Find the equivalent sources for Developer Hub, GitOps, and OpenShift AI, and record them in `docs/compatibility-matrix.md`. If a document can't be retrieved, say so. Don't fill the gap from memory.

## A5. Security and governance principles

These apply throughout. Session 9 (WP8) verifies them.

**Implement:**
- Role-based authorization.
- Namespace isolation.
- Network policies, deny by default, with explicit allows.
- Resource quotas and limit ranges.
- Approved model catalog.
- Approved container image sources, checked in CI on rendered manifests.
- TLS on all application endpoints.
- Application-level authentication on every user-facing endpoint.
- Auditable deployment requests: every request is a reviewed, merged pull request.
- Least-privilege service accounts.
- Persistent data retention policies.
- Controlled application removal.

**Secrets:**
- Use Kubernetes Secret references and the approved secrets mechanism from `spec/environment.md` B5.
- No plaintext credentials in Git, template parameters, task logs, or catalog metadata.

**Avoid:**
- Privileged containers.
- Unnecessary custom SCCs.
- Wildcard RBAC.
- Disabled TLS verification.
- Public unauthenticated model endpoints.
- Arbitrary user-supplied images.
- Unrestricted outbound network access.
- Unreviewed cluster-scoped resources.

**Default posture:**
- Use the default OpenShift restricted security posture (restricted-v2 SCC).
- When an upstream component needs an exception, document it and get approval. Never weaken platform security silently.

## A6. Disconnected design principles

Design for disconnected and restricted networks from the start. Full offline testing happens in session 9 (WP9).

Every external location must be configurable:
- Git servers.
- Container registries.
- Helm chart repositories.
- Model artifacts and model registries.
- Object storage.
- Package repositories.
- Embedding models.
- Other dependencies.

Provisioning must not need public source repositories or public model downloads.

Mirroring container images alone isn't enough. AI applications also download model weights, tokenizers, and Python/JS packages at runtime. Inventory those too.

## A7. Upstream sources and findings (verified 2026-12-18)

| Repository | License | Latest release | Role |
|---|---|---|---|
| [rh-ai-quickstart](https://github.com/rh-ai-quickstart) | varies | n/a | Quickstart organization |
| [rh-ai-quickstart/llm-cpu-serving](https://github.com/rh-ai-quickstart/llm-cpu-serving) | Apache-2.0 | none (pin a SHA) | CPU HR assistant |
| [rh-ai-quickstart/RAG](https://github.com/rh-ai-quickstart/RAG) | MIT | v0.2.47 | Enterprise RAG chatbot |
| [rh-ai-quickstart/ai-virtual-agent](https://github.com/rh-ai-quickstart/ai-virtual-agent) | MIT | v1.1.19 | AI virtual agent |
| [redhat-developer/aiquickstarttemplates](https://github.com/redhat-developer/aiquickstarttemplates) | **none** | none | Existing RHDH templates for the Quickstarts |
| [redhat-ai-dev/ai-lab-template](https://github.com/redhat-ai-dev/ai-lab-template) | Apache-2.0 | v0.11.0 | **Archived.** Reference only |
| [redhat-ai-dev/ai-rhdh-installer](https://github.com/redhat-ai-dev/ai-rhdh-installer) | Apache-2.0 | v0.11.0 | RHDH + GitOps/Pipelines installer. Reference only; don't run it (it installs operators) |

Also review:
- Official AI Quickstart catalog: https://docs.redhat.com/en/learn/ai-quickstarts (may block automated fetching; see A4).
- 2024 article on AI software templates in RHDH: https://developers.redhat.com/articles/2024/11/12/template-ai-software-red-hat-developer-hub. Historical context. It probably predates the current RHDH release.

### aiquickstarttemplates

**What it has:**
- Templates for `llm-cpu-serving`, `enterprise-rag-chatbot`, `ai-virtual-agent`, `it-self-service-agent`, `ai-observability-summarizer`, and `generic-ai-quickstart`.

**How it works:**
- Creates one new GitHub repository per application (`publish:github`).
- Lets the user choose the repository location (`RepoUrlPicker`).
- Registers it with `catalog:register`.
- Has no Argo CD deployment step.
- The README says the templates are examples, not for production use.

**What to reuse:**
- Parameter design, descriptions, and catalog metadata.

**What not to reuse:**
- The deployment model. It conflicts with A3.

**License:**
- There's no license file. Ask the maintainers for one before copying any code. Until then, write new code and treat the repo as a reference.

### llm-cpu-serving

- The Helm chart is in `helm/`. It deploys:
  - an InferenceService and a ServingRuntime (vLLM on CPU),
  - a model packaged as an OCI modelcar image,
  - an AnythingLLM workbench (a Notebook CR) behind oauth-proxy,
  - a playground,
  - an API service,
  - a NetworkPolicy,
  - seed and init Jobs.
- **Hooks.** `rag-seed-job.yaml` (with its ServiceAccount, Role, and RoleBinding) uses `helm.sh/hook: pre-install,pre-upgrade`. Argo CD maps both to PreSync, so these hooks run on **every sync**. They must be idempotent.
- **Init Job.** `init_job.yaml` is a plain Job with no hook annotation. Check how it behaves when the configuration changes under Argo CD, since a Job's spec can't be changed after creation.
- **Images.**
  - The workbench uses `keinos/sqlite3:latest` from Docker Hub. That breaks the approved-image rule and disconnected installs. Replace it, mirror and pin it, or get an approved exception.
  - The init Job uses `quay.io/curl/curl`. Check whether it's pinned.
- **Workbench.** The Notebook CR needs OpenShift AI workbench support in the target namespace. Verify which namespace labels and settings are required.

### RAG

- Tagged releases exist, so pin a tag.
- The Helm chart is in `deploy/helm/rag`.
- **Platform/tenant split.**
  - `platform/bootstrap` deploys cluster-wide resources and "custom plugins".
  - `tenant/bootstrap` deploys an Argo CD Application for the RAG app.
  - Evaluate this as the reference pattern for the split in A3.
  - Find out what the custom plugins are, and whether they conflict with the no-custom-plugins constraint.
- **User interface.** The UI is Streamlit. Check whether the app has its own authentication, or needs a proxy in front of it.

### ai-virtual-agent

- Tagged releases exist, so pin a tag.
- It includes `mcp_servers/`. Inventory each MCP server and classify it as read-only or able to write.

---

# Part D: Reference material

## D1. Test matrix

| # | Test | WP (session) | Needs |
|---|---|---|---|
| 1 | Successful CPU assistant deployment | WP4 (4) | Cluster |
| 2 | Successful RAG chatbot deployment | WP5 (6) | Cluster |
| 3 | Deployment using an existing model endpoint | WP7 (5), WP5 (6) | Shared endpoint |
| 4 | Invalid application name rejected | WP2 (2), WP3 (3) | Offline (CI) |
| 5 | Unauthorized owner rejected | WP2 (2), WP3 (3) | Offline (CI) + RHDH |
| 6 | Request exceeding quota rejected or contained | WP2 (2) | Offline (CI) + cluster |
| 7 | Unavailable GPU resources handled clearly | WP5 (6) | GPU profile, cluster |
| 8 | Duplicate deployment request rejected | WP2 (2) | Offline (CI) |
| 9 | Missing or invalid credentials reported clearly | WP7 (5) | Cluster |
| 10 | Failed GitOps sync surfaced in Developer Hub | WP3 (3), WP4 (4) | Cluster |
| 11 | Configuration update | WP10 (8) | Cluster |
| 12 | Rollback | WP10 (8) | Cluster |
| 13 | Authorized deletion | WP10 (8) | Cluster |
| 14 | Cross-namespace access blocked | WP8 (9) | Cluster |
| 15 | Persistent data retained on removal | WP10 (8) | Cluster |

Functional checks:
- **RAG:** retrieve a known fact from an uploaded synthetic document.
- **All apps:** readiness doesn't report success before the model is serving.

## D2. Documentation set

**README.md**
- Overview.
- Architecture.
- Supported deployment patterns.
- Quick installation.

**docs/architecture.md**
- Component responsibilities.
- Deployment flow.
- Trust boundaries.
- GitOps architecture.

**docs/installation.md**
- Administrator setup.
- Required operators.
- Developer Hub configuration.
- Git integration.
- GitOps configuration.
- Template registration.

**docs/user-guide.md**
- Choosing an app.
- Completing a template.
- Following progress.
- Accessing the app.

**docs/security.md**
- Authentication.
- RBAC.
- Secrets.
- Namespace isolation.
- Model governance.
- Networking.
- Approved exceptions.

**docs/disconnected.md**
- Mirroring.
- Internal registries.
- Offline model distribution.
- Offline installation.
- Limitations.

**docs/adding-quickstarts.md**
- Onboarding process.
- Template structure.
- Required metadata.
- Validation requirements.

**docs/troubleshooting.md**
- Provisioning, GitOps, storage, model serving, GPU scheduling, and authentication failures.

**docs/demo-runbook.md**
- The D3 demo for enterprise and public sector audiences.

**docs/supportability.md**
- Product-supported capabilities.
- Community Quickstart components.
- Custom integrations.
- Version dependencies.
- Known limitations.

**Working docs** (kept current throughout):
- `docs/environment-discovery.md`
- `docs/compatibility-matrix.md`
- `docs/upstream-analysis.md`
- `docs/upstream-sources.md`
- `docs/decisions.md`
- `docs/test-results.md`
- `docs/implementation-status.md`

Use Mermaid (or another maintainable format) for diagrams.

## D3. Demo story

An agency wants to make AI available to its employees. It doesn't want every mission team to become experts in Kubernetes, model serving, or AI infrastructure.

1. A user logs into Developer Hub.
2. The user selects an approved AI Golden Path from the catalog.
3. The user enters an application name and selects an approved model.
4. The request becomes a pull request. It passes validation, merges, and OpenShift GitOps deploys it.
5. The user follows progress on the application's catalog page and opens the app when it's ready.
6. The user uploads an internal policy document with synthetic data and asks questions about it.

The administrator then shows:
- Git-based auditability: the pull request, CI results, and merge history.
- Namespace isolation.
- Resource quotas.
- Shared model consumption.
- Deployment health.
- Application ownership.
- Controlled lifecycle management.

Record the actual provisioning time. Make no unsupported performance claims.

## D4. Acceptance criteria

**MVP** (met at the end of session 4):

- At least one upstream Red Hat AI Quickstart deploys directly from Developer Hub.
- An authorized end user deploys it without running CLI commands.
- The deployment request is a merged pull request in the deployments repository.
- OpenShift GitOps reconciles the approved deployment automatically.
- The application runs in an isolated namespace with enforced quotas, limit ranges, and network policies.
- An unauthorized owner request is rejected by server-side checks, not just by the form.
- Credentials are stored outside Git.
- The application is reachable through an authenticated TLS endpoint.
- Developer Hub shows the application link and meaningful deployment status.
- The application works functionally.
- The process is documented and repeatable.

**Expanded:** all three initial Quickstarts meet the MVP criteria.

## D5. Final deliverables

1. Working template repository and deployments repository.
2. Developer Hub Software Templates (create, update, decommission).
3. GitOps deployment framework: ApplicationSets, AppProjects, and CI validation.
4. Environment configuration examples (connected and disconnected).
5. Automated validation tests.
6. Installation procedures.
7. Administrator and user documentation.
8. Customer demo runbook.
9. Known limitations and supportability assessment.

## D6. `docs/implementation-status.md` template

One block per session:

```
## Session N: <name> (WPx)
Status: not started | in progress | blocked | complete
Session date:
Completed work:
Files created or changed:
Decisions made (link to docs/decisions.md):
Tests executed:
Test results (pass / fail / not run, with reason):
Outstanding issues:
Required manual administrator actions:
Next steps:
Checkpoint review: pending | approved (reviewer, date)
```

The agent sets everything except **Checkpoint review**. A human sets that to `approved` after reviewing. The next session doesn't start until it says `approved`.
