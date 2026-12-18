"""Policy checks on rendered tenant manifests (spec A5; platform/policies/manifest-policy.yaml)."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator

from . import quantity
from .config import PlatformConfig, load_yaml
from .findings import Finding

POD_KINDS_REPLICAS = {"Deployment", "StatefulSet", "ReplicaSet"}


def load_scopes(root: Path) -> dict[tuple[str, str], str]:
    scopes = {}
    for line in (root / "schemas" / "k8s" / "scopes.txt").read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        gk, scope = line.split()
        group, kind = gk.split("/", 1)
        scopes[(group, kind)] = scope
    return scopes


def group_of(api_version: str) -> str:
    return api_version.split("/")[0] if "/" in api_version else ""


# --- images ----------------------------------------------------------------------------------

def normalize_image(ref: str) -> str:
    """Add the implicit docker.io registry and library/ namespace, as container runtimes do."""
    ref = ref.removeprefix("oci://")
    first = ref.split("/")[0]
    if "/" not in ref:
        return f"docker.io/library/{ref}"
    if "." not in first and ":" not in first and first != "localhost":
        return f"docker.io/{ref}"
    return ref


def repository_of(ref: str) -> str:
    """Strip the tag and digest: registry/namespace/name."""
    ref = ref.split("@", 1)[0]
    last = ref.rsplit("/", 1)
    if ":" in last[-1]:
        ref = ref.rsplit(":", 1)[0]
    return ref


def image_matches(repo: str, pattern: str) -> bool:
    if pattern.endswith("/*"):
        return repo.startswith(pattern[:-1])
    return fnmatch.fnmatchcase(repo, pattern)


def _walk(node: Any, path: str = "") -> Iterator[tuple[str, Any, Any]]:
    """Yield (path, key, value) for every dict entry, depth first."""
    if isinstance(node, dict):
        for k, v in node.items():
            p = f"{path}.{k}" if path else str(k)
            yield p, k, v
            yield from _walk(v, p)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, f"{path}[{i}]")


def _pod_specs(node: Any, path: str = "") -> Iterator[tuple[str, dict]]:
    """Any mapping with a list of containers is treated as a pod spec (covers CRDs too)."""
    if isinstance(node, dict):
        if isinstance(node.get("containers"), list) and any(
            isinstance(c, dict) and "image" in c for c in node["containers"]
        ):
            yield path, node
        for k, v in node.items():
            yield from _pod_specs(v, f"{path}.{k}" if path else str(k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _pod_specs(v, f"{path}[{i}]")


@dataclass
class Totals:
    requests_cpu: Decimal = Decimal(0)
    requests_memory: Decimal = Decimal(0)
    limits_cpu: Decimal = Decimal(0)
    limits_memory: Decimal = Decimal(0)
    storage: Decimal = Decimal(0)
    pvcs: int = 0


class PolicyChecker:
    def __init__(self, cfg: PlatformConfig):
        self.cfg = cfg
        self.rules = load_yaml(cfg.template_root / "platform" / "policies" / "manifest-policy.yaml")
        self.scopes = load_scopes(cfg.template_root)
        image_policy = cfg.platform["imagePolicy"]
        self.allowed = list(image_policy["allowed"]) + list(cfg.site["imagePolicy"]["additionalAllowed"])
        self.exceptions = list(image_policy["exceptions"])
        self.require_digest = image_policy["requireDigest"]

    # -----------------------------------------------------------------------------------------
    def check_image(self, ref: str, where: str, app: str, file: str) -> list[Finding]:
        out = []
        norm = normalize_image(ref)
        repo = repository_of(norm)
        if self.require_digest and "@sha256:" not in norm:
            out.append(Finding("IMAGE_NOT_PINNED", "error", app, file,
                               f"{where}: image {ref!r} isn't pinned by digest (decision 7)"))
        if any(image_matches(repo, p["pattern"]) for p in self.allowed):
            return out
        exc = next((e for e in self.exceptions if image_matches(repo, e["pattern"])), None)
        if exc:
            out.append(Finding("IMAGE_EXCEPTION", "warning", app, file,
                               f"{where}: {repo} is an approved exception: {exc.get('reason', '')}"))
            return out
        out.append(Finding("IMAGE_NOT_ALLOWED", "error", app, file,
                           f"{where}: image {ref!r} isn't from an approved source "
                           f"(config/platform.yaml imagePolicy)"))
        return out

    # -----------------------------------------------------------------------------------------
    def check(self, docs: list[dict], namespace: str, size: dict, app: str, file: str) -> list[Finding]:
        findings: list[Finding] = []
        totals = Totals()
        lr = size["limitRange"]
        cmax_cpu = quantity.parse(lr["containerMax"]["cpu"])
        cmax_mem = quantity.parse(lr["containerMax"]["memory"])
        pvc_max = quantity.parse(lr["pvcMax"])

        def add(rule: str, severity: str, msg: str) -> None:
            findings.append(Finding(rule, severity, app, file, msg))

        for doc in docs:
            api_version = doc.get("apiVersion", "")
            kind = doc.get("kind", "")
            meta = doc.get("metadata") or {}
            name = meta.get("name", "?")
            ident = f"{kind}/{name}"
            group = group_of(api_version)

            # Scope, kinds, and namespace ------------------------------------------------------
            scope = self.scopes.get((group, kind))
            if scope is None:
                add("UNKNOWN_KIND", "error", f"{ident}: {api_version} {kind} isn't served by the target cluster")
            elif scope == "cluster":
                add("CLUSTER_SCOPED_RESOURCE", "error", f"{ident}: cluster-scoped resources aren't allowed in tenant output")
            for fk in self.rules["forbiddenKinds"]:
                if fk["group"] == group and fnmatch.fnmatchcase(kind, fk["kind"]):
                    add("FORBIDDEN_KIND", "error", f"{ident}: {kind} is platform-owned; tenants can't create it")
            ns = meta.get("namespace")
            if ns and ns != namespace:
                add("FOREIGN_NAMESPACE", "error", f"{ident}: targets namespace {ns!r}, not {namespace!r}")

            # Images ---------------------------------------------------------------------------
            for p, key, value in _walk(doc):
                if key == "image" and isinstance(value, str) and value:
                    findings += self.check_image(value, f"{ident} {p}", app, file)
                elif key == "storageUri" and isinstance(value, str) and value.startswith("oci://"):
                    findings += self.check_image(value, f"{ident} {p}", app, file)

            # Pod-level security and resources -------------------------------------------------
            replicas = 1
            if kind in POD_KINDS_REPLICAS:
                replicas = int((doc.get("spec") or {}).get("replicas", 1) or 1)
            # KServe: ServingRuntime containers are templates; the InferenceService supplies the
            # resources (spec.predictor.model.resources) and the replica count.
            runtime_template = group == "serving.kserve.io" and kind in ("ServingRuntime", "ClusterServingRuntime")
            if group == "serving.kserve.io" and kind == "InferenceService":
                predictor = (doc.get("spec") or {}).get("predictor") or {}
                model = predictor.get("model")
                if isinstance(model, dict):
                    res = model.get("resources") or {}
                    req, lim = res.get("requests") or {}, res.get("limits") or {}
                    missing = [f"requests.{k}" for k in ("cpu", "memory") if k not in req] + \
                              [f"limits.{k}" for k in ("cpu", "memory") if k not in lim]
                    if self.rules["requireContainerResources"] and missing:
                        add("RESOURCES_MISSING", "error", f"{ident} spec.predictor.model: missing {', '.join(missing)}")
                    n = max(int(predictor.get("minReplicas", 1) or 1), 1)
                    try:
                        totals.requests_cpu += n * quantity.parse(req.get("cpu", 0))
                        totals.requests_memory += n * quantity.parse(req.get("memory", 0))
                        totals.limits_cpu += n * quantity.parse(lim.get("cpu", 0))
                        totals.limits_memory += n * quantity.parse(lim.get("memory", 0))
                    except ValueError as e:
                        add("INVALID_QUANTITY", "error", f"{ident}: {e}")
            for ppath, pod in _pod_specs(doc):
                where = f"{ident} {ppath}" if ppath else ident
                for hk in ("hostNetwork", "hostPID", "hostIPC"):
                    if pod.get(hk) is True:
                        add("HOST_NAMESPACE", "error", f"{where}: {hk}: true")
                for vol in pod.get("volumes") or []:
                    if isinstance(vol, dict) and "hostPath" in vol:
                        add("HOST_PATH", "error", f"{where}: hostPath volume {vol.get('name')!r}")
                psc = pod.get("securityContext") or {}
                if psc.get("runAsUser") == 0 or psc.get("runAsNonRoot") is False:
                    add("RUN_AS_ROOT", "error", f"{where}: pod securityContext runs as root")
                for ctype in ("initContainers", "containers"):
                    for c in pod.get(ctype) or []:
                        if not isinstance(c, dict):
                            continue
                        cwhere = f"{where} {ctype}[{c.get('name', '?')}]"
                        sc = c.get("securityContext") or {}
                        if sc.get("privileged") is True:
                            add("PRIVILEGED_CONTAINER", "error", f"{cwhere}: privileged: true")
                        if sc.get("allowPrivilegeEscalation") is True:
                            add("PRIVILEGE_ESCALATION", "error", f"{cwhere}: allowPrivilegeEscalation: true")
                        if sc.get("runAsUser") == 0 or sc.get("runAsNonRoot") is False:
                            add("RUN_AS_ROOT", "error", f"{cwhere}: runs as root")
                        added = set((sc.get("capabilities") or {}).get("add") or [])
                        extra = added - set(self.rules["allowedCapabilities"])
                        if extra:
                            add("CAPABILITY_ADDED", "error", f"{cwhere}: adds capabilities {sorted(extra)}")
                        for port in c.get("ports") or []:
                            if isinstance(port, dict) and port.get("hostPort"):
                                add("HOST_PORT", "error", f"{cwhere}: hostPort {port['hostPort']}")
                        res = c.get("resources") or {}
                        req, lim = res.get("requests") or {}, res.get("limits") or {}
                        missing = [f"requests.{k}" for k in ("cpu", "memory") if k not in req] + \
                                  [f"limits.{k}" for k in ("cpu", "memory") if k not in lim]
                        if self.rules["requireContainerResources"] and missing and not runtime_template:
                            add("RESOURCES_MISSING", "error", f"{cwhere}: missing {', '.join(missing)}")
                        if runtime_template:
                            continue
                        try:
                            if "cpu" in lim and quantity.parse(lim["cpu"]) > cmax_cpu:
                                add("LIMITRANGE_EXCEEDED", "error", f"{cwhere}: limits.cpu {lim['cpu']} > size maximum {lr['containerMax']['cpu']}")
                            if "memory" in lim and quantity.parse(lim["memory"]) > cmax_mem:
                                add("LIMITRANGE_EXCEEDED", "error", f"{cwhere}: limits.memory {lim['memory']} > size maximum {lr['containerMax']['memory']}")
                            if ctype == "containers":
                                totals.requests_cpu += replicas * quantity.parse(req.get("cpu", 0))
                                totals.requests_memory += replicas * quantity.parse(req.get("memory", 0))
                                totals.limits_cpu += replicas * quantity.parse(lim.get("cpu", 0))
                                totals.limits_memory += replicas * quantity.parse(lim.get("memory", 0))
                        except ValueError as e:
                            add("INVALID_QUANTITY", "error", f"{cwhere}: {e}")

            # Storage --------------------------------------------------------------------------
            claims = []
            if kind == "PersistentVolumeClaim" and group == "":
                claims.append((ident, doc.get("spec") or {}, 1))
            if kind == "StatefulSet":
                for t in (doc.get("spec") or {}).get("volumeClaimTemplates") or []:
                    claims.append((f"{ident} volumeClaimTemplate {t.get('metadata', {}).get('name')}", t.get("spec") or {}, replicas))
            for cident, cspec, count in claims:
                req = ((cspec.get("resources") or {}).get("requests") or {}).get("storage")
                if req is None:
                    add("RESOURCES_MISSING", "error", f"{cident}: no storage request")
                    continue
                try:
                    q = quantity.parse(req)
                except ValueError as e:
                    add("INVALID_QUANTITY", "error", f"{cident}: {e}")
                    continue
                if q > pvc_max:
                    add("STORAGE_EXCEEDS_LIMIT", "error", f"{cident}: {req} > size maximum per claim {lr['pvcMax']}")
                totals.storage += q * count
                totals.pvcs += count

            # Networking and RBAC --------------------------------------------------------------
            spec = doc.get("spec") or {}
            if kind == "Service" and group == "":
                stype = spec.get("type", "ClusterIP")
                if stype not in self.rules["allowedServiceTypes"]:
                    add("SERVICE_TYPE_NOT_ALLOWED", "error", f"{ident}: type {stype}")
                if spec.get("externalIPs"):
                    add("SERVICE_TYPE_NOT_ALLOWED", "error", f"{ident}: externalIPs set")
            if kind == "Route" and group == "route.openshift.io" and self.rules["requireRouteTLS"]:
                tls = spec.get("tls") or {}
                if not tls.get("termination"):
                    add("ROUTE_TLS_REQUIRED", "error", f"{ident}: no TLS termination")
                elif tls.get("insecureEdgeTerminationPolicy") == "Allow":
                    add("ROUTE_TLS_REQUIRED", "error", f"{ident}: insecureEdgeTerminationPolicy: Allow")
            if kind == "RoleBinding" and group == "rbac.authorization.k8s.io":
                ref = doc.get("roleRef") or {}
                if ref.get("kind") == "ClusterRole" and ref.get("name") in self.rules["forbiddenClusterRoles"]:
                    add("FORBIDDEN_ROLE_BINDING", "error", f"{ident}: binds ClusterRole {ref.get('name')}")
            if kind == "Role" and group == "rbac.authorization.k8s.io":
                for rule in doc.get("rules") or []:
                    if "*" in (rule.get("verbs") or []) or "*" in (rule.get("resources") or []):
                        add("WILDCARD_RBAC", "error", f"{ident}: wildcard verbs or resources")
            if kind == "Secret" and group == "" and (doc.get("data") or doc.get("stringData")):
                add("PLAINTEXT_SECRET", "warning",
                    f"{ident}: the chart renders Secret data; credentials should come from the secrets mechanism (spec A5)")

        # Quota fit (D1 #6 at the CI level) -----------------------------------------------------
        quota = size["quota"]
        checks = [
            ("requests.cpu", totals.requests_cpu, quantity.fmt_cpu),
            ("requests.memory", totals.requests_memory, quantity.fmt_bytes),
            ("limits.cpu", totals.limits_cpu, quantity.fmt_cpu),
            ("limits.memory", totals.limits_memory, quantity.fmt_bytes),
            ("requests.storage", totals.storage, quantity.fmt_bytes),
        ]
        for key, used, fmt in checks:
            if key in quota and used > quantity.parse(quota[key]):
                add("QUOTA_EXCEEDED", "error",
                    f"rendered workloads need {key} {fmt(used)}, above the {size['name']!r} quota of {quota[key]}")
        if "persistentvolumeclaims" in quota and totals.pvcs > int(quota["persistentvolumeclaims"]):
            add("QUOTA_EXCEEDED", "error",
                f"rendered workloads need {totals.pvcs} PVCs, above the {size['name']!r} quota of {quota['persistentvolumeclaims']}")
        return findings
