# Productization roadmap

What Red Hat would need to turn this demo into a supported offering (decision 19). Each session adds the gaps it finds.

## GitOps and platform (session 2)

| Gap | Demo state | Product direction |
|---|---|---|
| Argo CD least privilege | The shared `openshift-gitops` controller can already write cluster-wide (decision 20). AppProjects are the only boundary | A dedicated tenant Argo CD instance with `defaultClusterScopedRoleDisabled`, plus the narrow namespace ClusterRole. Optionally sync impersonation (Beta upstream; Red Hat support unverified) |
| Per-tenant isolation in Argo CD | One shared `agp-tenants` AppProject. The ApplicationSet sets each destination from the path | Per-tenant AppProjects or impersonation, so a chart bug can't touch another tenant's namespace |
| Platform-before-tenant ordering | Retry backoff, plus CI resource and quota checks (decision 26) | A hard ordering gate |
| Bootstrap lifecycle | Administrator renders and applies `platform/gitops` by hand; re-apply after site changes | A self-managing bootstrap Application |
| Admission-time policy | CI enforces the manifest policy; the cluster doesn't | The same rules as ValidatingAdmissionPolicy (CEL) or Red Hat Advanced Cluster Security, so nothing bypasses CI |
| Git platform | Public deployments repo on GitHub Free (decision 21); CODEOWNERS are users | A private repo in an org on GitHub Team/Enterprise (or GitLab once its RHDH actions are GA), with team-based CODEOWNERS and a merge queue |
| Group membership for CI | `platform-config/teams.yaml` | The Developer Hub catalog or the identity provider as the source (session 3) |
| Self-service data deletion | Administrator deletes the namespace | An authorized decommission flow (session 8) |
| Secrets backend support | ESO's Kubernetes provider and generators have no Red Hat support statement (decision 32) | Vault or AWS Secrets Manager |
| Upstream charts | Vendored and patched per Quickstart | Quickstarts publish Argo CD-ready charts: idempotent Jobs, no hooks on every sync, digest-pinned images, no static credentials, strict values schemas |
