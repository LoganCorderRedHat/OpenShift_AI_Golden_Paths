# Developer Hub template dry-run tests

Runs Software Templates against a real Developer Hub through the scaffolder dry-run API (`POST /api/scaffolder/v2/dry-run`). The scaffolder validates parameters and action inputs, then runs every step that supports dry-run in a temporary workspace. Steps that publish (for example `publish:github:pull-request`) are skipped, so nothing leaves the machine.

This catches problems offline that YAML linting can't: unregistered actions, invalid action inputs, broken Nunjucks expressions, and skeleton rendering errors.

## Prerequisites

A running Developer Hub. For local testing we use [rhdh-local](https://github.com/redhat-developer/rhdh-local) (verified at commit `9bbe02d`, image `quay.io/rhdh-community/rhdh:2.1.0`):

```bash
git clone https://github.com/redhat-developer/rhdh-local
cd rhdh-local
podman compose -f compose.yaml -f compose.intelligent-assistant-disabled.override.example.yaml up -d
```

The first start installs dynamic plugins and takes a few minutes. It's ready when `./list-actions.sh` prints action IDs.

Tools: `curl`, `jq`, `yq` (mikefarah v4), `base64`, `git`.

**Caveat:** rhdh-local runs the community build with its own default plugin set. Results show what the scaffolder engine accepts, but the actions registered on the target cluster's Developer Hub can differ. Re-run `list-actions.sh` against the target before relying on an action.

## Scripts

| Script | What it does |
|---|---|
| `dry-run.sh TEMPLATE [VALUES]` | Dry-runs one template. Applies the template's parameter defaults, then the values file. Sends the template's directory (for example `skeleton/`) along. `--expect-error TEXT` turns it into a negative test. |
| `list-actions.sh` | Lists registered scaffolder actions. |
| `list-actions.sh --check DIR` | Fails if any template under `DIR` uses an action that isn't registered. |
| `check-upstream-templates.sh` | Regression check: the upstream `aiquickstarttemplates` templates at the pinned commit fail on RHDH 2.1.0 (see `docs/upstream-analysis.md`). |

Point the scripts at another Developer Hub with `RHDH_URL` and `RHDH_TOKEN`. The default token `development` is rhdh-local's built-in static token, not a secret.

## Cases

| Case | Expectation |
|---|---|
| `cases/control/` | Must pass. If it fails, the test setup is broken, not the template under test. |
| `cases/upstream/*.values.json` | Inputs for `check-upstream-templates.sh`. Credentials in them are fake. |

## Example

```bash
./dry-run.sh cases/control/template.yaml
# PASS  agp-control (cases/control/template.yaml)
#   steps: generate
#   files: app.yaml
```
