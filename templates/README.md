# Developer Hub Software Templates

`apiVersion: scaffolder.backstage.io/v1beta3`, `kind: Template` (Red Hat Developer Hub 2.1, Backstage 1.54).

| Template | Quickstart | Status |
|---|---|---|
| `cpu-hr-assistant/` | llm-cpu-serving | Form and pull request work. CI rejects the request with `QUICKSTART_DISABLED` until the session 4 wrapper chart is enabled |
| `smoke-test/` | Platform pipeline check | Works end to end today (platform administrators; decision 31) |

**These files aren't registered directly.** Values that differ per installation (deployments repository, namespace prefix, environment short names, apps domain) are `@@TOKENS@@`. Render them from the site file:

```bash
PYTHONPATH=scripts python3 -m agp render-templates --site <site.yaml> --out build/templates
```

The administrator registers the rendered copy from an administrator-controlled location (spec A3, trust boundary 2), for example `platform-config/templates/` in the deployments repository, where CODEOWNERS covers it.

**What each template does:**
1. Collects a short form. Validation there is for convenience only; CI enforces it.
2. Renders `request.yaml`, `values.yaml`, and `catalog-info.yaml` into `<environment>/<name>/`. `requestedBy` comes from `${{ user.ref }}`, resolved server-side.
3. Opens a pull request with `publish:github:pull-request`.

The task ends there. Sandbox and development requests merge automatically once CI passes, and Argo CD deploys them. The catalog page appears after merge (GitHub discovery, decision 5).
