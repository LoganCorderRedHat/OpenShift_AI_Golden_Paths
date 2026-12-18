# AI Golden Paths deployments repository

Argo CD watches this repository. Each directory under an environment is one application:

```
sandbox/<name>/        auto-merges once CI passes
development/<name>/    auto-merges once CI passes
production/<name>/     needs CODEOWNERS approval plus CI
  request.yaml         who asked for what (validated against the request schema)
  values.yaml          allowlisted Helm values for the Quickstart's chart
  catalog-info.yaml    the Developer Hub entity
platform-config/       platform administrators only (CODEOWNERS)
  site.yaml            this installation's settings (cluster, domain, repositories, ...)
  teams.yaml           group membership for the CI ownership check
```

Changes arrive as pull requests, normally opened by Developer Hub. Nobody pushes to `main`.

**On every pull request**, the `validate` workflow runs the AI Golden Paths validator from the
template repository, pinned to a commit. It checks the request, ownership, duplicates, and size
limits, then renders the manifests and applies the platform policy. **After merge**, OpenShift
GitOps creates the namespace baseline (quota, LimitRange, RBAC, NetworkPolicy), then deploys the
workload.

**Removal:** delete the application's directory. The workloads are pruned. The namespace and its
persistent volumes are kept until an administrator deletes them.

**Rollback:** revert the commit.

Generated from `platform/deployments-repo/` in the template repository by
`scripts/deployments-repo/init.sh`.
