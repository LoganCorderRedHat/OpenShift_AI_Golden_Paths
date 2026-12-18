"""Render an application's manifests offline, the same way the ApplicationSets do on the cluster.

Keep this in step with platform/gitops/templates/applicationsets.yaml. tests/gitops checks the
two agree (same charts, value files, parameter names).
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml

from .config import PlatformConfig

# Kubernetes version and API groups the cluster serves, passed to `helm template` as Argo CD
# does (--kube-version / --api-versions). Captured read-only from the target cluster.
API_VERSIONS_FILE = "schemas/k8s/api-versions.txt"
KUBE_VERSION_FILE = "schemas/k8s/kube-version.txt"


class RenderError(Exception):
    pass


@dataclass
class AppInputs:
    environment: str
    name: str
    request: dict
    values_path: Path


def _helm_base(cfg: PlatformConfig) -> list[str]:
    args = ["helm", "template"]
    kv = cfg.template_root / KUBE_VERSION_FILE
    if kv.is_file():
        args += ["--kube-version", kv.read_text().strip()]
    av = cfg.template_root / API_VERSIONS_FILE
    if av.is_file():
        for line in av.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                args += ["--api-versions", line]
    return args


def _run(args: list[str], cwd: Path) -> list[dict]:
    env = dict(os.environ)
    env.setdefault("HELM_CACHE_HOME", tempfile.gettempdir() + "/agp-helm-cache")
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        raise RenderError(proc.stderr.strip() or proc.stdout.strip())
    return [d for d in yaml.safe_load_all(proc.stdout) if d]


def _set_string(pairs: dict[str, str]) -> list[str]:
    out = []
    for k, v in pairs.items():
        # Request fields are pattern-constrained (no commas or backslashes); assert it anyway.
        if any(c in v for c in ",\\\n"):
            raise RenderError(f"refusing to pass {k}={v!r}: unexpected characters")
        out += ["--set-string", f"{k}={v}"]
    return out


# Helm parameters, mirroring helm.parameters in the two ApplicationSets.
def platform_parameters(cfg: PlatformConfig, app: AppInputs) -> dict[str, str]:
    spec = app.request["spec"]
    return {
        "app.name": app.name,
        "app.environment": app.environment,
        "app.namespace": cfg.namespace_for(app.environment, app.name),
        "app.owner": spec["owner"],
        "app.requestedBy": spec["requestedBy"],
        "app.quickstart": spec["quickstart"],
        "app.size": spec["size"],
    }


def tenant_parameters(cfg: PlatformConfig, app: AppInputs) -> dict[str, str]:
    return {
        "agp.appName": app.name,
        "agp.environment": app.environment,
        "agp.owner": app.request["spec"]["owner"],
        "agp.labelPrefix": cfg.label_prefix,
        "agp.storageClass": cfg.site["storage"]["defaultClass"],
    }


def render_platform(cfg: PlatformConfig, app: AppInputs) -> list[dict]:
    """Platform ApplicationSet -> platform/tenant-baseline."""
    root = cfg.template_root
    site_values = {
        "site": {
            "argocdInstance": cfg.site["gitops"]["argocdNamespace"],
            "kubeApiEgress": cfg.site["network"]["kubeApiEgress"],
        }
    }
    # The ApplicationSet passes config/platform.yaml itself; here we pass the loaded copy, which
    # is identical unless a test overlay added catalog entries.
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as platform_tmp:
        yaml.safe_dump(cfg.platform, platform_tmp)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as tmp:
        yaml.safe_dump(site_values, tmp)
    try:
        args = _helm_base(cfg) + [
            "tenant-baseline", str(root / "platform" / "tenant-baseline"),
            "--namespace", cfg.namespace_for(app.environment, app.name),
            "-f", platform_tmp.name,
            "-f", str(root / "platform" / "profiles" / "sizes.yaml"),
            "-f", tmp.name,
        ] + _set_string(platform_parameters(cfg, app))
        return _run(args, root)
    finally:
        os.unlink(tmp.name)
        os.unlink(platform_tmp.name)


def render_tenant(cfg: PlatformConfig, app: AppInputs) -> list[dict]:
    """Tenant ApplicationSet -> the Quickstart's chart with the request's values file."""
    qs = cfg.quickstart(app.request["spec"]["quickstart"])
    args = _helm_base(cfg) + [
        qs["releaseName"], str(cfg.template_root / qs["chart"]),
        "--namespace", cfg.namespace_for(app.environment, app.name),
        "-f", str(app.values_path),
    ] + _set_string(tenant_parameters(cfg, app))
    return _run(args, cfg.template_root)
