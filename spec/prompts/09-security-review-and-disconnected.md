# Session 9 of 10: Security review and disconnected compatibility (WP8 + WP9)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

## Before you start

1. Read:
   - `spec/reference.md`: A3, A4, A5, A6, A7, D1, D6.
   - `spec/environment.md`: B1, B3, B5, B6.
   - `docs/implementation-status.md`, `docs/decisions.md`, `docs/upstream-analysis.md`, `docs/upstream-sources.md`.
2. Confirm session 8's **Checkpoint review** says `approved`. If it doesn't, stop and ask.

## Cluster access this session

Read-only, plus sandbox namespaces if B3 allows it. Offline testing (blocking outbound access) happens only if B3 allows it and only inside sandbox namespaces, for example with a NetworkPolicy. Never change cluster-wide network or proxy settings.

## Goal

Check the whole implementation against the security principles, record exceptions, inventory every external dependency, and show that provisioning doesn't need public network access.

## Part 1: Security and governance review (WP8)

1. Audit every chart, template, ApplicationSet, AppProject, RBAC object, and CI policy against A5.
2. List each upstream component that needs an exception. Include the reason, the risk, and the approval status.
3. Verify isolation:
   - D1 #14: cross-namespace access is blocked.
   - D1 #5: unauthorized owner requests are rejected server-side.
4. Write `docs/security.md` (D2).

## Part 2: Disconnected compatibility (WP9)

1. Inventory per Quickstart:
   - Container images with digests.
   - Helm chart dependencies.
   - Model weights.
   - Tokenizers.
   - Python packages.
   - JavaScript packages.
   - Sample datasets.
   - Build dependencies.
   - Anything downloaded at runtime.
2. Write mirroring and staging documentation: images, charts, models (modelcar OCI images where possible), packages.
3. Confirm every external location is configurable (A6).
4. Add a disconnected example environment configuration to `config/`.
5. Where feasible and authorized, test with outbound network access blocked.
6. Write `docs/disconnected.md` (D2), including the remaining limitations.

## Deliverables

- `docs/security.md` with the exception register.
- `docs/disconnected.md` with the dependency inventory.
- Disconnected example configuration.
- Test results for D1 #14 and #5, and the offline test if run.

## Checkpoint

- Every A5 item is either implemented or a documented exception awaiting or holding approval.
- The dependency inventory is complete.
- The offline test is either run with recorded results, or documented as not yet run, with the reason.

Record the results in `docs/test-results.md`.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch. Follow the Git rules in A4 and B2.
3. Report what was done, what was tested with results, the exceptions that need approval, and what needs human review or action.
