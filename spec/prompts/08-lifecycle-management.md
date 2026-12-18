# Session 8 of 10: Lifecycle management (WP10)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

## Before you start

1. Read:
   - `spec/reference.md`: A2, A3, A4, A5, D1, D6.
   - `spec/environment.md`: B2, B3, B4.
   - `docs/implementation-status.md` and `docs/decisions.md`.
2. Confirm session 7's **Checkpoint review** says `approved`. If it doesn't, stop and ask.

## Cluster access this session

Sandbox namespaces only, and only if B3 allows it. Deletion tests touch only resources this project created in sandbox namespaces, and only if B3 allows it. If a human runs cluster tests (B3), write exact test procedures with expected results, then stop and wait for the results.

## Goal

Day-2 operations through Developer Hub where practical.

## Covers

- Viewing status.
- Opening the app.
- Updating configuration.
- Updating the app version.
- Changing the approved model.
- Restarting or recovering workloads.
- Decommissioning.
- Retaining or deleting data.
- Identifying ownership.
- Troubleshooting failed deployments.

## Tasks

1. Add Software Templates for update and decommission. They open pull requests that modify or remove the app's directory in the deployments repository, and they go through the same CI and ownership checks.
2. Deletion needs authorization and explicit confirmation when persistent data is at risk.
3. Data is retained by default. Never delete persistent data automatically on update or removal.
4. Document how to restart or recover workloads without the CLI, where the installed plugins allow it.
5. Optional: expiration for sandbox apps.
6. Write `docs/troubleshooting.md`, covering:
   - Provisioning failures.
   - GitOps failures.
   - Storage failures.
   - Model serving failures.
   - GPU scheduling failures.
   - Authentication failures.

## Deliverables

- Update and decommission templates under `templates/`.
- CI rules for update and removal requests.
- `docs/troubleshooting.md`.
- Tests for D1 #11, #12, #13, and #15.

## Checkpoint

D1 #11 (configuration update), #12 (rollback), #13 (authorized deletion), and #15 (data retained on removal) pass. An unauthorized decommission request is rejected by CI.

Record the results in `docs/test-results.md`.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch. Follow the Git rules in A4 and B2.
3. Report what was done, what was tested with results, and what needs human review or action.
