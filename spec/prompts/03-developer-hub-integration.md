# Session 3 of 10: Developer Hub integration (WP3)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

## Before you start

1. Read:
   - `spec/reference.md`: A2, A3, A4, A5, A7, D1, D6.
   - `spec/environment.md`: B2, B3, B4.
   - `docs/implementation-status.md`, `docs/decisions.md`, and `docs/environment-discovery.md` (for the registered scaffolder actions).
2. Confirm session 2's **Checkpoint review** says `approved`. If it doesn't, stop and ask.
3. Decision 5 (catalog discovery) must be approved. If it isn't, stop and ask.

## Cluster access this session

Offline by default. Change Developer Hub configuration or register templates only if B3 allows it. Otherwise produce the configuration fragments and steps for an administrator.

## Goal

Expose the AI Quickstart catalog in Developer Hub and connect it to the session 2 pipeline. Build the first template for the CPU HR assistant. Session 4 deploys and tests it end to end.

## Tasks

1. Use `apiVersion: scaffolder.backstage.io/v1beta3`, `kind: Template`. Verify it's appropriate for the installed Developer Hub version.

2. Each template includes:
   - Name, title, description, owner, tags.
   - Friendly parameters with validation.
   - Actions.
   - Request generation.
   - Pull request creation.
   - Output links.

3. Steps:
   - Generate files from the skeleton.
   - Open a pull request with the publish action for the B2 provider. Use only actions listed as registered in `docs/environment-discovery.md`.
   - Output links: the pull request, the future catalog entity, and the expected application URL (the route hostname is predictable from the app name and base domain).

4. **Catalog:** Register applications with a discovery provider that scans the deployments repository's default branch. `catalog:register` can't register files from a pull request that hasn't merged yet.

5. **Ownership:**
   - Limit the owner picker to the user's groups, for convenience only.
   - Write `requestedBy` from `${{ user.ref }}`.
   - CI enforces ownership (A3 trust boundary 3).

6. **RBAC:**
   - Templates load only from administrator-controlled locations.
   - Restrict who can register catalog entities and which templates each group can run.

7. **Entity annotations:** Annotate entities so the Argo CD, Kubernetes/Topology, and TechDocs plugins show status and documentation.

8. **Defaults** (users enter only what their use case needs):
   - Application name: e.g. `mission-knowledge-assistant`.
   - Owner: from the user's groups.
   - Model: an approved shared endpoint (until session 5, the CPU assistant uses its own model).
   - Environment: Sandbox.
   - Storage: Standard.
   - Advanced options: hidden or minimized.

9. **CPU HR assistant template inputs:**
   - Application name.
   - Owner team (from the user's groups).
   - Environment.
   - Resource size (with a default).
   - Storage size (if needed).

10. Add the template location to `catalog-info.yaml` and write the Developer Hub configuration fragments under `platform/rhdh/`: template location, discovery provider, RBAC policy, required plugins.

## Deliverables

- `templates/cpu-hr-assistant/` (template.yaml and skeleton).
- Developer Hub configuration fragments in `platform/rhdh/`.
- Updated `catalog-info.yaml`.
- Offline tests that render the skeleton with sample parameters and run the output through deployments-repo CI.

## Checkpoint

- The template is registered if B3 allows it; otherwise it's validated offline.
- Rendering the template with valid inputs produces a request that passes deployments-repo CI.
- Invalid name and unauthorized owner produce requests that fail CI (D1 #4, #5).
- If registered, submitting the form opens a correct pull request.

Record the results in `docs/test-results.md`.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch. Follow the Git rules in A4 and B2.
3. Report what was done, what was tested with results, and what needs human review or action, including any Developer Hub configuration an administrator must apply.
