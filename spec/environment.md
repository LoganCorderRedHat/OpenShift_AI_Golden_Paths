# AI Golden Paths: Environment inputs

Fill this in before session 1. Each session prompt lists the sections it needs. If a field the session needs is blank, the agent asks for it before starting.

Fields marked *(default)* are pre-filled. Change them if they don't fit.

Never put credentials in this file. Reference where they live instead (for example "kubeconfig context `sandbox-admin`" or "GitHub App installed on org X").

## B1. Cluster

- Cluster name / API URL:
- Access method (kubeconfig path and context):
- OpenShift version:
- Connected or disconnected:
- Application base domain:
- Sandbox namespace prefix:

## B2. Git

- Provider and host (GitHub, GitLab, Gitea, other):
- Organization or group:
- Template repository: `OpenShift_AI_Golden_Paths` (this repository) *(default)*
- Deployments repository name: `ai-golden-paths-deployments` *(default)*
- Agent may create remote repositories: no *(default)*
- Agent may push: no *(default)*. Options: no / feature branches only.
- Agent may open pull requests: no *(default)*
- Developer Hub Git credential type (GitHub App, PAT, GitLab token) and scope:
- CI system for the deployments repository (GitHub Actions, GitLab CI, Tekton):
- Can CODEOWNERS approval and auto-merge be enforced? (yes/no):

## B3. Authorization

Applies to every session unless a session prompt narrows it.

- Read-only cluster discovery (`oc get/describe`, `helm list`): yes *(default, when a cluster is listed in B1)*
- Create resources in sandbox namespaces (yes/no; which namespaces): no *(default)*
- Create or modify Argo CD Applications, ApplicationSets, AppProjects (yes/no; which Argo CD instance): no *(default)*
- Modify Developer Hub configuration (app-config, dynamic plugins, RBAC) (yes/no): no *(default)*
- Who runs cluster tests: human *(default)*. The agent writes copy-pasteable test procedures with expected results and waits for the results.
- Always prohibited: production deployments, cluster-wide security changes, operator installs, new cloud costs, deletions.

## B4. Developer Hub

- URL:
- Version:
- Authentication provider:
- API token for the agent, used to list registered actions via `/api/scaffolder/v2/actions` (provided / not provided; if not, a human pastes the output):
- RBAC plugin enabled (yes/no):
- Installed plugins (Argo CD, Kubernetes, Topology, TechDocs, catalog discovery providers):

## B5. Prerequisite operators

These are assumed installed. The agent must not install them.

- Red Hat Developer Hub (version):
- OpenShift GitOps (version):
- OpenShift AI (version):
- Secrets mechanism (External Secrets Operator + backend, Sealed Secrets, Vault, other):
- Other operators OpenShift AI depends on in this environment:
- GPU stack, if any (Node Feature Discovery, NVIDIA GPU Operator, etc.):

## B6. Platform

- Storage classes (default RWO; RWX if needed):
- Container registry or mirror:
- Helm chart source or mirror:
- Model artifact source (OCI registry for modelcars, S3, model registry):
- Shared model endpoints available:
- GPU availability and types:
- Source of truth for team groups (identity provider, LDAP, catalog):
- Upstream mirror location (where pinned upstream charts and sources will live):
