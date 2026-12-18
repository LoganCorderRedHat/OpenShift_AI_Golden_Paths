# Session 10 of 10: Final test pass, documentation, and demo (WP11 + WP12 + WP13)

You are an experienced Red Hat platform engineer, OpenShift administrator, and software developer working on the AI Golden Paths project in this repository.

## Before you start

1. Read:
   - `spec/reference.md`: A4, D1–D6.
   - `spec/environment.md`: B1, B3.
   - `docs/implementation-status.md`, `docs/decisions.md`, `docs/test-results.md`.
2. Confirm session 9's **Checkpoint review** says `approved`. If it doesn't, stop and ask.

## Cluster access this session

Sandbox namespaces only, and only if B3 allows it. If a human runs cluster tests (B3), write exact test procedures with expected results, then stop and wait for the results.

## Goal

Consolidate. Run the full test matrix, complete the documentation set, and build a repeatable customer demo. Most of the work already exists from earlier sessions; this session checks it, fills gaps, and polishes.

## Part 1: Testing (WP11)

1. Finish the automated checks:
   - YAML syntax.
   - Template schema.
   - Compatibility of scaffolder actions with the list in `docs/environment-discovery.md`.
   - Helm lint and render.
   - Kubernetes schema.
   - Secret scanning.
   - Policy.
   - Parameter validation.
   - GitOps reconciliation.
   - Application readiness.
2. Run the full D1 test matrix, including the functional checks.
3. Verify that readiness checks don't report success before the model and application are actually serving.
4. Record every result in `docs/test-results.md`, including failures and anything untested, with the reason.

## Part 2: Documentation (WP12)

1. Complete every document in D2. Describe only tested state, and mark anything untested.
2. **MVP subset** (required before customer use):
   - `README.md`.
   - `docs/architecture.md`, with Mermaid diagrams.
   - `docs/installation.md`.
   - `docs/demo-runbook.md`.
   - `docs/supportability.md`.
3. Write `docs/adding-quickstarts.md` from what was actually learned onboarding the three apps.

## Part 3: Demo (WP13)

1. Write `docs/demo-runbook.md` following the D3 story. Include:
   - Preparation steps.
   - The presenter script.
   - Reset steps between runs.
   - Fallbacks if a step fails live.
2. Run the demo end to end, or have whoever B3 designates run it. Record the actual provisioning time.
3. Make no unsupported performance claims.

## Deliverables

- Complete automated validation (`make validate` plus cluster tests).
- `docs/test-results.md` covering all of D1.
- The complete D2 documentation set.
- `docs/demo-runbook.md` with measured timing.
- A D5 checklist in `docs/implementation-status.md` showing each final deliverable as complete, partial, or missing.

## Checkpoint

- Each D5 deliverable is marked with its true state.
- D4 expanded criteria: each Quickstart is marked as meeting the criteria, partially meeting them, or not meeting them, with evidence.

## Finish

1. Update `docs/implementation-status.md` (D6). Leave **Checkpoint review** as `pending`.
2. Commit to the current branch. Follow the Git rules in A4 and B2.
3. Report:
   - Final test results, including failures.
   - D4 and D5 status.
   - Known limitations.
   - What needs human review or action before customer use.
