# Implementation status

One block per session, using the template in `spec/reference.md` D6. The agent fills in everything except **Checkpoint review**; a human sets that to `approved` after reviewing. The next session doesn't start until it says `approved`.

## Session 1: Discovery and decisions (WP0)

**Status:** complete

**Session date:** 2026-12-18

**Completed work:**
- Read-only discovery of the target cluster (RHDP sandbox, OpenShift 4.22.25 on AWS), before and after an administrator installed GitOps 1.23.0, Developer Hub 2.1.0, and OpenShift AI 3.6.0.
- Upstream analysis of llm-cpu-serving, RAG, and ai-virtual-agent at pinned versions, rendered with Helm; review of `aiquickstarttemplates`.
- Product docs and source research: versions, support levels, capabilities.
- Ran the existing upstream templates against a local Developer Hub 2.1.0; built a reusable dry-run test harness (the user asked for runnable tests).
- Drafted 18 decisions with recommendations.

**Files created or changed:**
- `docs/environment-discovery.md`
- `docs/compatibility-matrix.md`
- `docs/upstream-analysis.md`
- `docs/decisions.md`
- `docs/implementation-status.md`
- `tests/rhdh-dry-run/` (`dry-run.sh`, `list-actions.sh`, `check-upstream-templates.sh`, cases, README)

**Decisions made:** see `docs/decisions.md`. Two were decided by the user: OpenShift AI 3.6.0 (decision 15) and OpenShift GitOps 1.23.0 (decision 16). Nine need a human decision: 1, 2, 3, 4, 9, 12, 13, 17, 18. The rest are recommendations the agent will follow unless overruled.

**Tests executed:**

| Test | Where | Result |
|---|---|---|
| Harness control template (`cases/control`) | Local RHDH 2.1.0 (rhdh-local, community build) | Pass |
| Harness negative control (expect an error that doesn't happen) | Local RHDH 2.1.0 | Correctly fails |
| Upstream `aiquickstarttemplates` llm-cpu-serving, enterprise-rag-chatbot, ai-virtual-agent | Local RHDH 2.1.0 | All three rejected before any step runs: `fetch:template` requires `url`; `content` not allowed. Matches the source analysis |
| Action availability check (`list-actions.sh --check`) | Local RHDH 2.1.0 | Pass (30 actions registered with rhdh-local defaults) |
| Helm lint and render of the three Quickstart charts (default and variant values) | Offline | Lint passes (INFO: icon missing) for all three; rendered manifests analyzed in `docs/upstream-analysis.md` |
| CRD presence for the charts on OpenShift AI 3.6.0 | Target cluster (read-only) | All present except `llamastack.io` LlamaStackDistribution |

**Test results:** as above. Nothing was deployed to the cluster.

**Outstanding issues:**
- **CPU Quickstart's Gen AI Playground** can't install on OpenShift AI 3.6 (no `LlamaStackDistribution` CRD). Decision 12.
- **vLLM CPU on AMD nodes** is untested, and the x86 runtime is Tech Preview. Decision 17.
- **The cluster's Developer Hub has no sign-in configured**, so its registered actions couldn't be listed.
- **Security gaps in all three Quickstarts** (unauthenticated UIs or model endpoints, static credentials). The virtual agent's backend lacks server-side authorization. Decisions 8 and 9; session 9 audits.
- **`spec/reference.md` A7 has three inaccuracies,** corrected in `docs/upstream-analysis.md` ("Corrections"). The spec wasn't edited, per the standing rules.
- **The repository is public** (decision 18).
- **`trainer` in the DataScienceCluster** stays not-ready. Not needed; set it to `Removed` if a clean Ready status is wanted.

**Required manual administrator actions:**
1. Answer the open decisions in `docs/decisions.md` (1, 2, 3, 4, 9, 12, 13, 17, 18).
2. Fill in `spec/environment.md` B2 (Git) and B4 (Developer Hub). Keep cluster identifiers out of the public repo (decision 18).
3. Depending on decisions:
   - install the External Secrets Operator (decision 2);
   - create a GitHub App and a private deployments repo (decision 1);
   - create a Keycloak client and team groups for Developer Hub (decision 13);
   - apply the Argo CD controller ClusterRole and lock down the `default` AppProject (decision 4).

**Next steps:**
- After approval, session 2 (`spec/prompts/02-repos-and-gitops-framework.md`).
- Session 2 can start offline (repo layout, schemas, CI, ApplicationSets) before decisions 2, 4, and 13 are applied on the cluster, but it needs decisions 1, 2, 4, 6, 7, and 11 approved.

**Checkpoint review:** pending
