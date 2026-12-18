# Developer Hub configuration (demo)

Applied to the cluster's Developer Hub (`Backstage` CR `example` in `rhdh-operator`). Files with `@@TOKENS@@` are rendered from the site file with
`PYTHONPATH=scripts python3 -m agp render-templates --src platform/rhdh --site <site.yaml> --out build/rhdh`.

| File | What |
|---|---|
| `app-config.yaml` | Guest sign-in (demo only), GitHub integration (token from Secret `agp-rhdh-secrets`, key `GITHUB_TOKEN`), catalog locations for the templates and the demo org |
| `dynamic-plugins.yaml` | Product defaults + the intelligent assistant already enabled + `scaffolder-backend-module-github` (`publish:github:pull-request`). Package refs from the RHDH 2.1 plugin catalog index (`registry.access.redhat.com/rhdh/plugin-catalog-index@sha256:0e059aa6…`) |
| `catalog/org.yaml` | Demo users and groups: the guest user in `team-a` |
| `catalog/location.yaml` | Location listing the rendered templates |

Backstage CR changes (`example` in `rhdh-operator`): `spec.application.appConfig.configMaps: [agp-app-config]`, `spec.application.dynamicPluginsConfigMapName: agp-dynamic-plugins`, `spec.application.extraEnvs.secrets: [agp-rhdh-secrets]`. The Secret holds `GITHUB_TOKEN`: a fine-grained token limited to the deployments repository (Contents and Pull requests: read/write). An administrator creates it; it's never committed.

**Demo shortcuts** (productization roadmap): guest sign-in instead of Keycloak OIDC (decision 13); a personal access token instead of a GitHub App (decision 1); templates served from a branch of the deployments repository.
