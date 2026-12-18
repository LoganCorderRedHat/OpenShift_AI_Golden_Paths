# Session 2 cluster test: GitOps bootstrap and the sample request

**Status: not run yet.** A human runs this (spec B3). Record the results in `docs/test-results.md`.

It proves, on the cluster, that the session 2 framework:
- creates the namespace baseline before the workload;
- deploys the sample request;
- self-heals drift;
- updates and rolls back through Git;
- removes the app while keeping its data.

Nothing here needs OpenShift AI or GPUs. The sample uses the platform-owned `smoke-test` Quickstart (decision 31).

## What it changes on the cluster

| Object | Where | Why |
|---|---|---|
| AppProjects `agp-platform`, `agp-tenants` | `openshift-gitops` | Scope of what the ApplicationSets may deploy |
| AppProject `default` (**modified:** all sources and destinations removed) | `openshift-gitops` | Nothing deploys through the permissive default project (decision 4). No Applications exist on this cluster, so nothing breaks today |
| ApplicationSets `agp-platform`, `agp-tenants` | `openshift-gitops` | Generate Applications from the deployments repository |
| Namespace `agp-sbx-hello-golden-paths` and its contents | new | Created by Argo CD from the sample request |

No ClusterRole is added (decision 20). No operator is installed. Both repositories are public, so Argo CD needs no repository credentials.

## Prerequisites

- `oc` logged in as a cluster-admin.
- Local checkouts:
  ```bash
  export AGP=~/golden_ai/OpenShift_AI_Golden_Paths          # template repository
  export DEPLOY=~/golden_ai/ai-golden-paths-deployments     # deployments repository
  export NS=agp-sbx-hello-golden-paths
  ```
- The deployments repository's first pull request (repository layout, `session-02-initial-layout`) is merged into `main`. Branch protection is on (see `docs/test-results.md`, GitHub setup).
- `platform-config/site.yaml` in `$DEPLOY` sets `git.templateRepo.revision`. During session 2 that's `session-02-repos-gitops`; after the template pull request merges, set `main`.

## Step 1: Render and review the bootstrap

```bash
cd "$AGP"
git -C "$DEPLOY" checkout main && git -C "$DEPLOY" pull
make bootstrap-render SITE="$DEPLOY/platform-config/site.yaml" > /tmp/agp-bootstrap.yaml
grep -E '^kind:|^  name:' /tmp/agp-bootstrap.yaml
```

Expected:

```
kind: AppProject
  name: agp-platform
kind: AppProject
  name: agp-tenants
kind: AppProject
  name: default
kind: ApplicationSet
  name: agp-platform
kind: ApplicationSet
  name: agp-tenants
```

## Step 2: Server-side dry run, then apply

```bash
oc apply --dry-run=server -f /tmp/agp-bootstrap.yaml
oc apply -f /tmp/agp-bootstrap.yaml
```

Expected (dry run shows the same lines with `(server dry run)`):

```
appproject.argoproj.io/agp-platform created
appproject.argoproj.io/agp-tenants created
appproject.argoproj.io/default configured
applicationset.argoproj.io/agp-platform created
applicationset.argoproj.io/agp-tenants created
```

Check that both ApplicationSets are healthy. They have no requests yet, so they generate nothing:

```bash
for a in agp-platform agp-tenants; do
  oc get applicationset "$a" -n openshift-gitops \
    -o jsonpath='{.metadata.name}{": "}{range .status.conditions[*]}{.type}={.status} {end}{"\n"}'
done
```

Expected: `ErrorOccurred=False` and `ResourcesUpToDate=True` for both.

## Step 3: Create (sample request)

The sample pull request (`sample-hello-golden-paths`) is opened against the deployments repository. CI runs, and because it only touches `sandbox/`, auto-merge is armed and GitHub merges it once the `validate / validate` check passes. Note the merge time, then:

```bash
date; oc get applications -n openshift-gitops -l ai-golden-paths/app=hello-golden-paths -w
```

Expected within about 2 minutes (the generator polls every 60 s): two Applications, both reaching `Synced  Healthy`:

```
NAME                                   SYNC STATUS   HEALTH STATUS
agp-sbx-hello-golden-paths-platform    Synced        Healthy
agp-sbx-hello-golden-paths             Synced        Healthy
```

The workload Application may show `SyncFailed` / retrying for up to a minute first, while the platform Application creates the namespace (decision 26). Record the time to both Healthy, and this:

```bash
oc get application agp-sbx-hello-golden-paths -n openshift-gitops \
  -o jsonpath='{.status.operationState.phase}{" retries="}{.status.operationState.retryCount}{"\n"}'
oc get events -n openshift-gitops --field-selector involvedObject.name=agp-sbx-hello-golden-paths --sort-by=.lastTimestamp | tail -5
```

Verify the baseline came first and is complete:

```bash
oc get ns "$NS" --show-labels
oc get resourcequota,limitrange,rolebinding,networkpolicy -n "$NS"
oc get resourcequota agp-quota -n "$NS" -o jsonpath='{.metadata.creationTimestamp}{"  "}' ; \
  oc get deploy smoke-test -n "$NS" -o jsonpath='{.metadata.creationTimestamp}{"\n"}'
```

Expected:
- Labels include:
  - `ai-golden-paths/app=hello-golden-paths`
  - `ai-golden-paths/owner=team-a`
  - `ai-golden-paths/environment=sandbox`
  - `argocd.argoproj.io/managed-by=openshift-gitops`
- `agp-quota`, `agp-limits`, `agp-owner` exist.
- Six NetworkPolicies (`agp-default-deny`, `agp-allow-same-namespace`, `agp-allow-from-openshift-ingress`, `agp-allow-from-openshift-monitoring`, `agp-allow-from-kube-apiserver-operator`, `agp-allow-egress-dns`).
- The quota timestamp is not later than the Deployment's.

Verify the workload:

```bash
oc get pods,pvc -n "$NS"
oc exec -n "$NS" deploy/smoke-test -- curl -s localhost:8080 | grep '<h1>'
oc describe resourcequota agp-quota -n "$NS" | sed -n '1,20p'
```

Expected:
- One pod `1/1 Running`.
- PVC `smoke-test-data` `Bound` (1Gi, `gp3-csi`).
- `<h1>Hello from the AI Golden Paths sample request</h1>`.
- The quota shows `requests.cpu 20m/2` and similar figures.

Network isolation (deny by default). A pod in another namespace can't reach the app:

```bash
oc run agp-np-test -n default --rm -i --restart=Never \
  --image=registry.access.redhat.com/ubi9/ubi-minimal -- \
  curl -s -o /dev/null -w '%{http_code}\n' --max-time 5 http://smoke-test.$NS.svc:8080 ; echo "exit=$?"
```

Expected: `000` and a non-zero exit (timeout). Then write a data marker for the retention tests:

```bash
oc exec -n "$NS" deploy/smoke-test -- sh -c 'date -u > /var/www/html/data/marker.txt; cat /var/www/html/data/marker.txt'
```

## Step 4: Drift (self-heal)

```bash
oc scale deploy/smoke-test -n "$NS" --replicas=0
oc delete networkpolicy agp-default-deny -n "$NS"
sleep 20
oc get deploy smoke-test -n "$NS" -o jsonpath='{.spec.replicas}{"\n"}'
oc get networkpolicy agp-default-deny -n "$NS"
```

Expected: replicas back to `1`; `agp-default-deny` exists again.

## Step 5: Update

In `$DEPLOY`, on a new branch:
1. Set `spec.operation: update` and a new `metadata.annotations["ai-golden-paths/request-id"]` in `sandbox/hello-golden-paths/request.yaml`.
2. Change `message` in `values.yaml`.
3. Open a pull request. It auto-merges after CI.

Then:

```bash
oc exec -n "$NS" deploy/smoke-test -- curl -s localhost:8080 | grep '<h1>'
oc exec -n "$NS" deploy/smoke-test -- cat /var/www/html/data/marker.txt
```

Expected: the new message (the pod restarts because the content checksum changed), and the **same** marker.

## Step 6: Rollback

Revert the update commit in a pull request (`git revert <sha>`). It auto-merges.

Expected: the original message returns, and the marker is unchanged.

## Step 7: Removal keeps data

Open a pull request that deletes `sandbox/hello-golden-paths/`. CI reports `APP_REMOVED` (notice) and passes for the owner. It auto-merges. Then:

```bash
oc get applications -n openshift-gitops -l ai-golden-paths/app=hello-golden-paths
oc get all,resourcequota,limitrange,networkpolicy,rolebinding -n "$NS"
oc get ns "$NS"; oc get pvc -n "$NS"
```

Expected:
- No Applications.
- No Deployment, Service, ConfigMap, quota, LimitRange, NetworkPolicies, or RoleBinding.
- The **namespace still exists** and **PVC `smoke-test-data` is still `Bound`**.

## Step 8: Re-create reuses the data

Open a pull request that re-adds the directory with `operation: create` and a new request ID. It auto-merges.

```bash
oc exec -n "$NS" deploy/smoke-test -- cat /var/www/html/data/marker.txt
```

Expected: the marker from step 3.

## Step 9: Negative checks on GitHub (optional, no cluster change)

Each of these must fail the `validate / validate` check and stay unmerged:
- A request with `owner: group:default/team-b` (`REQUESTER_NOT_IN_GROUP` or `OWNER_UNKNOWN_GROUP`).
- `size: large` in `sandbox/` (`SIZE_NOT_ALLOWED`).
- A direct `git push origin main` (rejected by branch protection).

## Cleanup (explicit data deletion, administrator only)

Remove the app first (step 7), then:

```bash
oc delete namespace "$NS"
```

To remove the framework itself, delete the ApplicationSets **before** the AppProjects (`oc delete applicationset agp-platform agp-tenants -n openshift-gitops`). Deleting the ApplicationSets deletes their Applications, which prunes workloads. Namespaces and PVCs stay.
