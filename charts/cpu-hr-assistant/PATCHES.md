# Patches to llm-cpu-serving (3c82804e)

`charts/cpu-hr-assistant` is a patched copy of `charts/vendor/llm-cpu-serving/3c82804e` (decision 24). See the full diff with
`diff -ru charts/vendor/llm-cpu-serving/3c82804e/templates charts/cpu-hr-assistant/templates`.

| File | Change | Why |
|---|---|---|
| `playground.yaml`, `rag-seed-job.yaml` | Removed | `LlamaStackDistribution` doesn't exist on OpenShift AI 3.6 (decision 12); the seed Job only fed it |
| `anythingllm-networkpolicy.yaml` | Removed | NetworkPolicy is platform-owned; the same ingress (dashboard namespace, ports 3001/8888/8443) is in the catalog entry's `network.ingressFrom` |
| `_helpers.tpl` | Removed | Dead code (an unused `lookup`) |
| `workbench.yaml` | API-key sidecar rewritten in Python on pinned `ubi9/python-312`; pull policy `IfNotPresent`; image annotation from `images.anythingllmTag`; app label | Replaces `keinos/sqlite3:latest` (Docker Hub, unpinned; decision 9); digest-pinned images |
| `init_job.yaml` | Pinned `ubi9/ubi`; resources; dropped capabilities; app label | Replaces `quay.io/curl/curl` (unpinned); CI requires resources |
| `modelcar-dataconnection.yaml` | URI from `model.storageUri` | Matches the digest-pinned modelcar |
| `workbench-pvc.yaml` | `Delete=false,Prune=false`; storage class from the site | Data retention (decision 29) |
| `inferenceservice.yaml` | App label | Developer Hub Kubernetes plugin |
| `anythingllm-secret.yaml` | Model URL uses port `:8080` | OpenShift AI 3.6 makes the predictor Service headless, so port 80 is refused (found on the cluster) |
| `workbench.yaml` | `AGP_CONFIG_CHECKSUM` env var | Restarts the workbench when its config Secret changes |
| `workbench.yaml` | `postStart` hook patches Vite's preload helper to the `/notebook/<ns>/anythingllm/` prefix | OpenShift AI 3.x serves workbenches through a shared gateway path; the image's own prefix rewrite misses the helper, so the UI failed with "Unable to preload CSS for /skeleton.css" (found on the cluster) |
| `imagestream.yaml` (new) | Project-scoped `anythingllm-workbench` ImageStream, pinned by digest | The dashboard showed "Notebook image deleted": the Notebook's annotations reference this image and upstream never creates it |
| `values.yaml` | All images and the modelcar pinned by digest; `agp.*` block | Decision 7 |

**Known gaps (demo):** the internal AnythingLLM API key is still upstream's static value; model endpoint auth stays off inside the namespace (session 5); the namespace allows all egress for runtime downloads (decision 33).
