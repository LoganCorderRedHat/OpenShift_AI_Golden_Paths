# OpenShift_AI_Golden_Paths

Self-service AI catalog for Red Hat OpenShift: Red Hat Developer Hub templates deploy Red Hat AI Quickstarts through OpenShift GitOps onto OpenShift AI. **A demo / proof of concept** (`docs/decisions.md` #19).

```
Developer Hub template -> pull request to the deployments repo -> CI (scripts/agp) -> merge
  -> Argo CD: platform ApplicationSet (namespace, quota, RBAC, NetworkPolicy)
            + tenant ApplicationSet (the Quickstart chart)
```

| Path | What |
|---|---|
| `spec/` | Project brief and session prompts (not edited by agents) |
| `templates/` | Developer Hub Software Templates (session 3+) |
| `charts/` | Deployable charts (`smoke-test`; Quickstart wrappers from session 4); `charts/vendor/` holds pristine upstream charts |
| `platform/gitops/` | Bootstrap: AppProjects and ApplicationSets (`make bootstrap-render SITE=...`) |
| `platform/tenant-baseline/` | Namespace baseline chart the platform ApplicationSet deploys |
| `platform/profiles/`, `platform/policies/` | Size profiles; manifest policy for CI |
| `platform/deployments-repo/` | Skeleton for the deployments repository (`scripts/deployments-repo/init.sh`) |
| `config/` | Platform defaults and example site files (`config/README.md`) |
| `schemas/` | Request, config, and values schemas; Kubernetes and Backstage schemas for offline checks |
| `scripts/agp/` | The deployments-repository validator (`python3 -m agp`) |
| `tests/` | CI cases, ApplicationSet contract test, Developer Hub dry-run harness, unit tests |
| `docs/` | Decisions, status, test results, upstream sources, roadmap |

`make tools && make validate` runs every offline check.
