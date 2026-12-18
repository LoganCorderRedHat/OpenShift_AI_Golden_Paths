# platform-config

Owned by platform administrators (CODEOWNERS).

| File | What it is | Schema (template repository) |
|---|---|---|
| `site.yaml` | This installation's settings. Start from `config/sites/example-connected.yaml` | `schemas/site.schema.json` |
| `teams.yaml` | Users, their GitHub logins, and group membership for the CI ownership check | `schemas/teams.schema.json` |

After changing `site.yaml`, re-render and re-apply the GitOps bootstrap
(`make bootstrap-render SITE=...` in the template repository): the ApplicationSets embed some of
these values.
