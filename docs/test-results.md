# Test results

Results from real runs only. Untested items are marked as such.

## Session 2: repositories and GitOps framework (2026-12-18)

### Offline: `make validate`

**Result: pass.** Every target passed in one run:

| Check | Result |
|---|---|
| YAML lint, including the rendered deployments-repo skeleton | pass |
| Schema checks: platform, sizes, both example sites, teams, JSON schemas, catalog entities | pass |
| Vendored charts unmodified (`CHECKSUMS.sha256` for all three upstreams) | pass |
| helm lint (strict) for our charts and the bootstrap with each example site; lint of the vendored charts | pass |
| kubeconform (strict, schemas captured from the cluster) on the bootstrap and the sample's rendered manifests | pass: 24 resources valid, 0 invalid, 0 skipped |
| Deployments CI on `examples/deployments-repo` (the valid sample request) | pass |
| CI test cases (`tests/ci/run_cases.py`) | **30/30 behaved as expected** (table below) |
| gitleaks on the working tree and the history | pass (one documented allowlist entry: upstream's public demo API key in the vendored llm-cpu-serving chart) |
| Unit tests | pass (7) |
| ApplicationSet contract test (`tests/gitops`): Argo CD v3.6.7's own renderer generates the Applications, and a repo-server-style render of each is identical to the CI render | pass: 6 of 6 Applications identical; nested request file excluded; disabled Quickstart maps to a nonexistent path |

Checkpoint mapping:
- Valid sample passes CI and renders correctly offline: `valid-sample`, plus kubeconform.
- Bad name: `invalid-name`, `invalid-name-too-long` (D1 #4).
- Wrong owner: `wrong-owner`, `impersonation`, `hijack` (D1 #5).
- Unapproved image: `unapproved-image`, `policy-violations`.
- Duplicate name: `duplicate-create`, `duplicate-create-same-team`, `name-taken-other-env` (D1 #8).
- Oversize request: `oversize-size`, `oversize-storage`, `quota-exceeded` (D1 #6).

#### CI test cases

| Case | D1 | Scenario | Expected | Result | Validator output |
|---|---|---|---|---|---|
| `valid-sample` |  | The hand-written sample request (examples/deployments-repo) by its requester | pass | ✅ | got pass; errors: none |
| `valid-update` |  | Owner updates an existing app (operation: update) | pass | ✅ | got pass; errors: none |
| `valid-removal` |  | Owner removes an app (directory deleted) | pass | ✅ | got pass; errors: none |
| `valid-bot` |  | Developer Hub bot opens the PR; requestedBy is trusted | pass | ✅ | got pass; errors: none |
| `admin-acts-for-team` |  | Platform admin updates another team's app | pass | ✅ | got pass; errors: none |
| `invalid-name` | #4 | Name with uppercase and underscore | fail (INVALID_NAME) | ✅ | got fail; errors: INVALID_NAME |
| `invalid-name-too-long` | #4 | Name over 40 characters | fail (INVALID_NAME) | ✅ | got fail; errors: INVALID_NAME |
| `name-dir-mismatch` | #4 | metadata.name differs from the directory | fail (NAME_DIR_MISMATCH) | ✅ | got fail; errors: CATALOG_INFO_INVALID, NAME_DIR_MISMATCH |
| `wrong-owner` | #5 | Requester isn't a member of the owner group | fail (REQUESTER_NOT_IN_GROUP) | ✅ | got fail; errors: REQUESTER_NOT_IN_GROUP |
| `impersonation` | #5 | Bob opens a PR claiming to be Alice | fail (IDENTITY_MISMATCH) | ✅ | got fail; errors: IDENTITY_MISMATCH, REQUESTER_NOT_IN_GROUP |
| `unknown-submitter` | #5 | PR author isn't mapped to a catalog user | fail (UNKNOWN_SUBMITTER) | ✅ | got fail; errors: UNKNOWN_SUBMITTER |
| `bot-stale-requester` | #5 | Bot PR that changes values but not request.yaml | fail (STALE_REQUESTED_BY) | ✅ | got fail; errors: STALE_REQUESTED_BY |
| `hijack` | #5 | Team B takes over Team A's app by changing the owner | fail (OWNERSHIP_CHANGE_NOT_AUTHORIZED) | ✅ | got fail; errors: OWNERSHIP_CHANGE_NOT_AUTHORIZED |
| `removal-by-other-team` | #5 | Bob deletes Team A's app | fail (REMOVAL_NOT_AUTHORIZED) | ✅ | got fail; errors: REMOVAL_NOT_AUTHORIZED |
| `unapproved-image` |  | Unpatched upstream llm-cpu-serving: Docker Hub and unpinned images | fail (IMAGE_NOT_ALLOWED, IMAGE_NOT_PINNED) | ✅ | got fail; errors: FORBIDDEN_KIND, IMAGE_NOT_ALLOWED, IMAGE_NOT_PINNED, K8S_SCHEMA, LIMITRANGE_EXCEEDED, QUOTA_EXCEEDED, RESOURCES_MISSING, UNKNOWN_KIND |
| `values-not-allowlisted` |  | values.yaml tries to set the image | fail (VALUES_NOT_ALLOWED) | ✅ | got fail; errors: VALUES_NOT_ALLOWED |
| `policy-violations` |  | Chart output violating the manifest policy | fail (CLUSTER_SCOPED_RESOURCE, FORBIDDEN_KIND, SERVICE_TYPE_NOT_ALLOWED, FOREIGN_NAMESPACE, ROUTE_TLS_REQUIRED, FORBIDDEN_ROLE_BINDING, PRIVILEGED_CONTAINER, HOST_NAMESPACE, HOST_PATH, CAPABILITY_ADDED, RESOURCES_MISSING, IMAGE_NOT_ALLOWED) | ✅ | got fail; errors: CAPABILITY_ADDED, CLUSTER_SCOPED_RESOURCE, FORBIDDEN_KIND, FORBIDDEN_ROLE_BINDING, FOREIGN_NAMESPACE, HOST_NAMESPACE, HOST_PATH, IMAGE_NOT_ALLOWED, IMAGE_NOT_PINNED, PRIVILEGED_CONTAINER, RESOURCES_MISSING, ROUTE_TLS_REQUIRED, SERVICE_TYPE_NOT_ALLOWED |
| `duplicate-create` | #8 | Create request for a name that already exists | fail (DUPLICATE_APP) | ✅ | got fail; errors: DUPLICATE_APP, OWNERSHIP_CHANGE_NOT_AUTHORIZED |
| `duplicate-create-same-team` | #8 | The owning team re-submits a create for its own app | fail (DUPLICATE_APP) | ✅ | got fail; errors: DUPLICATE_APP |
| `name-taken-other-env` | #8 | Name already used in another environment by another team | fail (NAME_TAKEN_OTHER_ENV) | ✅ | got fail; errors: NAME_TAKEN_OTHER_ENV |
| `update-nonexistent` |  | Update for an app that doesn't exist | fail (APP_NOT_FOUND) | ✅ | got fail; errors: APP_NOT_FOUND |
| `oversize-size` | #6 | Size 'large' in sandbox (allows small, medium) | fail (SIZE_NOT_ALLOWED) | ✅ | got fail; errors: SIZE_NOT_ALLOWED |
| `oversize-storage` | #6 | PVC larger than the size profile allows | fail (STORAGE_EXCEEDS_LIMIT) | ✅ | got fail; errors: QUOTA_EXCEEDED, STORAGE_EXCEEDS_LIMIT |
| `quota-exceeded` | #6 | Rendered workloads need more CPU than the quota | fail (QUOTA_EXCEEDED, LIMITRANGE_EXCEEDED) | ✅ | got fail; errors: LIMITRANGE_EXCEEDED, QUOTA_EXCEEDED |
| `owner-app-limit` | #6 | Sixth sandbox app for one team (limit 5) | fail (OWNER_APP_LIMIT) | ✅ | got fail; errors: OWNER_APP_LIMIT |
| `disabled-quickstart` |  | Quickstart not enabled yet (cpu-hr-assistant until session 4) | fail (QUICKSTART_DISABLED) | ✅ | got fail; errors: QUICKSTART_DISABLED |
| `quickstart-env-not-allowed` |  | smoke-test isn't allowed in production | fail (QUICKSTART_ENV_NOT_ALLOWED) | ✅ | got fail; errors: QUICKSTART_ENV_NOT_ALLOWED |
| `env-dir-mismatch` |  | File in production/ claims environment sandbox | fail (ENV_DIR_MISMATCH) | ✅ | got fail; errors: ENV_DIR_MISMATCH, QUICKSTART_ENV_NOT_ALLOWED |
| `unexpected-file` |  | Extra manifest smuggled into an app directory | fail (UNEXPECTED_FILE) | ✅ | got fail; errors: UNEXPECTED_FILE |
| `unknown-owner-group` |  | Owner group doesn't exist | fail (OWNER_UNKNOWN_GROUP) | ✅ | got fail; errors: OWNER_UNKNOWN_GROUP |

#### The unpatched upstream llm-cpu-serving chart under the policy

The `unapproved-image` case runs the vendored chart unchanged. CI reports what session 4's wrapper chart must fix:
- `keinos/sqlite3:latest` and `quay.io/curl/curl` aren't approved sources, and aren't pinned.
- The AnythingLLM image and the modelcar `oci://` URI aren't pinned (both are approved exceptions otherwise).
- `LlamaStackDistribution` isn't served on the cluster (`UNKNOWN_KIND`; decision 12).
- The chart ships its own NetworkPolicy (`FORBIDDEN_KIND`: platform-owned).
- Seed Jobs have no resources.
- The workbench limit is above the `small` size maximum, and the total exceeds the `small` quota.
- Its Secrets carry data (warning).

### GitHub (deployments repository)

| Test | Result |
|---|---|
| Branch protection on `main` (required check `validate / validate`, CODEOWNERS reviews, enforced for admins, no force pushes) | Applied after the repository was made public. Private repos on GitHub Free refuse it (decision 21) |
| Direct push to `main` | **Rejected**: `GH006: Protected branch update failed` |
| PR #1 (repository layout): reusable validator pinned to template commit `c284bd2`, running in GitHub Actions | **Pass** in 19 s. Identity resolved (`LoganCorderRedHat` = `user:default/admin`); every platform file reported as needing CODEOWNERS approval |
| Auto-merge job on a platform-only PR | Correctly **not armed** |
| PR #1 merge | **Not done:** Claude Code's auto mode blocked the agent from merging. Waiting for the user |

### Cluster

| Test | Result |
|---|---|
| `oc apply --dry-run=server` of the bootstrap rendered with the real site file | **Pass:** both AppProjects (including the name-restricted Namespace rule), the `default` lockdown, and both ApplicationSets accepted by the API server |
| Apply the bootstrap and reconcile the sample request (`docs/test-procedures/session-02-gitops.md`) | **Not run.** The user stopped the apply. Nothing on the cluster changed |
| Drift, update, rollback, removal with data retention | Not run (same procedure) |
