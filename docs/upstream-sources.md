# Upstream sources

Every upstream this project deploys, pinned and vendored into `charts/vendor/` (decisions 6, 7, 24). ApplicationSets reference only this repository; nothing is fetched from upstream at deploy time.

- Pins are defined in `charts/vendor/sources.yaml`.
- Each vendored directory has `UPSTREAM.yaml` (provenance) and `CHECKSUMS.sha256` (every file).
- `make check-vendor` verifies the committed copies offline.
- Support classification follows spec A4. All three Quickstarts are **community Quickstarts**, not Red Hat supported products.

## Summary

| Upstream | Pinned version | License | Vendored at | Local modifications |
|---|---|---|---|---|
| [rh-ai-quickstart/llm-cpu-serving](https://github.com/rh-ai-quickstart/llm-cpu-serving) | commit `3c82804eb51d7525a5ee470e2dd0a169f6ae55d7` (no releases exist) | Apache-2.0 | `charts/vendor/llm-cpu-serving/3c82804e/` | None yet. Wrapper chart in session 4 |
| [rh-ai-quickstart/RAG](https://github.com/rh-ai-quickstart/RAG) | tag `v0.2.47` = `a57760e90f92d5f78b34ac3b1318103fb965e2e4` | MIT | `charts/vendor/rag/0.2.47/` | None yet. Wrapper chart in session 6 |
| [rh-ai-quickstart/ai-virtual-agent](https://github.com/rh-ai-quickstart/ai-virtual-agent) | tag `v1.1.19` = `81f173c8572d37f2c4cccd11cf42b385894d0912` | MIT | `charts/vendor/ai-virtual-agent/1.1.19/` | None yet. Wrapper chart in session 7 (stretch) |
| [rh-ai-quickstart/ai-architecture-charts](https://github.com/rh-ai-quickstart/ai-architecture-charts) (subcharts, via the Helm repository `https://rh-ai-quickstart.github.io/ai-architecture-charts`) | Versions from each chart's `Chart.lock` (below) | MIT | `charts/vendor/{rag,ai-virtual-agent}/<version>/charts/*.tgz` | None |

The only vendoring-time change is a file rename. Upstream `.gitignore` files become `.gitignore.upstream`, because RAG's ignores `charts/` and would have hidden the subchart archives from git. Contents are unchanged. It's recorded in each `UPSTREAM.yaml` under `renamedAtVendoring`.

Not vendored, reference only: [redhat-developer/aiquickstarttemplates](https://github.com/redhat-developer/aiquickstarttemplates) at `3a9c289f`. It has no license, so no code is copied (decision 10).

## llm-cpu-serving

| | |
|---|---|
| Source | `https://github.com/rh-ai-quickstart/llm-cpu-serving`, path `helm/` |
| Pin | commit `3c82804eb51d7525a5ee470e2dd0a169f6ae55d7` (2026-09-02). No tags or releases exist, so the vendored directory is named after the short SHA |
| Chart | `vllm-cpu` 1.0.0; no dependencies |
| License | Apache-2.0 (`LICENSE.upstream`) |
| Runtime dependencies | OpenShift AI KServe (InferenceService, ServingRuntime), Workbenches (Notebook), the vLLM CPU runtime image from `registry.redhat.io`, a modelcar OCI image from `quay.io/rh-aiservices-bu`. Also a `LlamaStackDistribution` CRD, which doesn't exist on OpenShift AI 3.6 (decision 12) |
| Images (as vendored) | `registry.redhat.io/rhaii/vllm-cpu-rhel9@sha256:…`, `registry.redhat.io/rhoai/odh-llama-stack-core-rhel9@sha256:…`, `quay.io/rh-aiservices-bu/anythingllm-workbench:1.9.1`, `keinos/sqlite3:latest`, `quay.io/curl/curl` (untagged), modelcar `oci://quay.io/rh-aiservices-bu/tinyllama:1.0` |
| Local modifications | None in the vendored copy. CI shows what session 4 must change: the `unapproved-image` case in `docs/test-results.md` lists every policy failure of the unpatched chart |

## RAG

| | |
|---|---|
| Source | `https://github.com/rh-ai-quickstart/RAG`, path `deploy/helm/rag` |
| Pin | tag `v0.2.47` → commit `a57760e90f92d5f78b34ac3b1318103fb965e2e4` (the vendoring script verifies the tag points at the commit) |
| Chart | `rag` 0.2.47 |
| License | MIT (`LICENSE.upstream`) |
| Subcharts (`Chart.lock`, archives verified against the repository index sha256) | `pgvector` 0.5.6, `llm-service` 0.5.10, `configure-pipeline` 0.6.0, `ingestion-pipeline` 0.7.5, `llama-stack` 0.8.7, `mcp-servers` 0.5.18 |
| Runtime dependencies | OpenShift AI KServe, Data Science Pipelines, Workbenches; pgvector and Llama Stack (OGX) images from Docker Hub (decision 9 exceptions); runtime downloads listed in `docs/upstream-analysis.md` |
| Local modifications | None yet |

## ai-virtual-agent

| | |
|---|---|
| Source | `https://github.com/rh-ai-quickstart/ai-virtual-agent`, path `deploy/cluster/helm` |
| Pin | tag `v1.1.19` → commit `81f173c8572d37f2c4cccd11cf42b385894d0912` |
| Chart | `ai-virtual-agent` 1.1.19 |
| License | MIT (`LICENSE.upstream`) |
| Subcharts | `pgvector` 0.5.5, `mcp-servers` 0.5.15, `llm-service` 0.5.10, `llama-stack` 0.8.6, `configure-pipeline` 0.6.0, `ingestion-pipeline` 0.7.9, `oracle-db` 0.5.5 |
| Runtime dependencies | Data Science Pipelines, KServe; MCP servers calling SaaS APIs; see `docs/upstream-analysis.md` |
| Local modifications | None yet |

Exact subchart sha256 values are in each `UPSTREAM.yaml`.

## How wrapper charts carry patches (sessions 4, 6, 7)

1. Keep `charts/vendor/` pristine.
2. Build `charts/<quickstart>/` (a wrapper chart with a strict `values.schema.json`). It contains a copy of the vendored chart, unpacked under `charts/<quickstart>/charts/<upstream>/`, with the patches applied (decision 24).
3. Record every patch here, in a "Local modifications" table per upstream: file, change, reason, and the decision or finding it implements.

## Update procedure

1. Pick the new upstream tag or commit. Read its changelog and diff, especially `templates/`, `values.yaml`, and `Chart.lock`.
2. Edit `charts/vendor/sources.yaml`: `version`, `commit`, `tag`. Keep the old directory until the wrapper chart moves over.
3. Run `scripts/vendor/vendor-upstream.sh fetch <name>`. This needs network access, and the script verifies the tag→commit match and the subchart digests.
4. Re-apply the wrapper chart's patches to the new copy. Update the "Local modifications" table.
5. Run `make validate`. The policy and kubeconform checks show new images, kinds, or settings that need attention.
6. Update this file and `docs/upstream-analysis.md` (re-check A7 facts), then open a pull request.
7. After merge, the tenant ApplicationSet picks up the new chart at the next sync of each application. Roll out per environment by pinning `site.git.templateRepo.revision`.
