"""Contract test: CI renders exactly what Argo CD would deploy.

    python3 -I tests/gitops/test_appset_contract.py      (make test-appset)

1. Renders the bootstrap chart (platform/gitops) for the example site.
2. Generates Applications from it with Argo CD's own ApplicationSet template renderer
   (tests/gitops/appset-render, Go, github.com/argoproj/argo-cd/v3 v3.6.7), over a deployments
   tree with apps in every environment, a nested request file, and a disabled Quickstart.
3. For each generated Application, runs `helm template` the way the repo-server does: chart
   path, release name, value files (resolving `$deploy/` to the deployments repository),
   valuesObject, then parameters, in Argo CD's precedence order.
4. Compares the manifests with the CI renderer (scripts/agp/render.py) for the same request.

Needs Go (to build the harness on first run) and network access the first time Go downloads
modules. Exits 0 with SKIP when Go isn't installed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests" / "ci"))

from agp import render  # noqa: E402
from agp.config import load  # noqa: E402
from run_cases import app  # noqa: E402

SITE = ROOT / "config" / "sites" / "example-connected.yaml"
TEAMS = ROOT / "examples" / "deployments-repo" / "platform-config" / "teams.yaml"
HARNESS_DIR = ROOT / "tests" / "gitops" / "appset-render"
HARNESS_BIN = ROOT / "build" / "appset-render"


def build_harness() -> Path | None:
    if os.environ.get("AGP_APPSET_RENDER"):
        return Path(os.environ["AGP_APPSET_RENDER"])
    if shutil.which("go") is None:
        return None
    if not HARNESS_BIN.exists() or any(p.stat().st_mtime > HARNESS_BIN.stat().st_mtime
                                       for p in HARNESS_DIR.glob("*.go")):
        HARNESS_BIN.parent.mkdir(exist_ok=True)
        subprocess.run(["go", "build", "-o", str(HARNESS_BIN), "."], cwd=HARNESS_DIR, check=True)
    return HARNESS_BIN


def write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)


def helm_like_repo_server(appl: dict, deploy_root: Path, cfg) -> list[dict]:
    """Render one Application's Helm source as Argo CD's repo-server would."""
    spec = appl["spec"]
    sources = spec.get("sources") or [spec["source"]]
    refs = {s["ref"]: s for s in sources if "ref" in s}
    chart_src = next(s for s in sources if "path" in s)
    assert set(refs) <= {"deploy"}, refs
    assert chart_src["repoURL"] == cfg.site["git"]["templateRepo"]["url"]
    chart_dir = ROOT / chart_src["path"]
    helm = chart_src["helm"]
    args = render._helm_base(cfg) + [helm["releaseName"], str(chart_dir),
                                     "--namespace", spec["destination"]["namespace"]]
    for vf in helm.get("valueFiles", []):
        if vf.startswith("$deploy/"):
            args += ["-f", str(deploy_root / vf.removeprefix("$deploy/"))]
        else:
            resolved = (chart_dir / vf).resolve()
            assert ROOT in resolved.parents, f"value file outside the repository: {vf}"
            args += ["-f", str(resolved)]
    tmp = None
    if "valuesObject" in helm:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False)
        yaml.safe_dump(helm["valuesObject"], tmp)
        tmp.close()
        args += ["-f", tmp.name]
    for p in helm.get("parameters", []):
        args += ["--set-string" if p.get("forceString") else "--set", f"{p['name']}={p['value']}"]
    try:
        return render._run(args, ROOT)
    finally:
        if tmp:
            os.unlink(tmp.name)


def canonical(docs: list[dict]) -> list[str]:
    return sorted(yaml.safe_dump(d, sort_keys=True) for d in docs)


def main() -> int:
    harness = build_harness()
    if harness is None:
        print("SKIP  Go isn't installed; can't build the ApplicationSet render harness")
        return 0
    cfg = load(SITE, TEAMS)
    failures: list[str] = []

    with tempfile.TemporaryDirectory(prefix="agp-contract-") as tmpdir:
        tmp = Path(tmpdir)
        bootstrap = tmp / "bootstrap.yaml"
        bootstrap.write_text(subprocess.run(
            ["helm", "template", "agp", str(ROOT / "platform" / "gitops"), "-f", str(ROOT / "config" / "platform.yaml"),
             "-f", str(SITE)], check=True, capture_output=True, text=True).stdout)
        deploy = tmp / "deploy"
        tree = {}
        tree.update(app("sandbox", "alpha"))
        tree.update(app("development", "beta", size="medium", values="message: Dev\n"))
        tree.update(app("production", "gamma", owner="team-b", requested_by="bob"))
        tree.update(app("sandbox", "disabled-one", quickstart="cpu-hr-assistant", values="{}\n"))
        tree["sandbox/alpha/nested/request.yaml"] = tree["sandbox/alpha/request.yaml"]   # must be excluded
        write_tree(deploy, tree)

        proc = subprocess.run([str(harness), str(bootstrap), str(deploy)], capture_output=True, text=True)
        if proc.returncode != 0:
            print(proc.stderr)
            return 1
        apps = [d for d in yaml.safe_load_all(proc.stdout) if d]
        by_name = {a["metadata"]["name"]: a for a in apps}

        expected_names = {f"agp-{s}-{n}{suffix}" for s, n in (("sbx", "alpha"), ("dev", "beta"), ("prd", "gamma"),
                                                              ("sbx", "disabled-one"))
                          for suffix in ("", "-platform")}
        if set(by_name) != expected_names:
            failures.append(f"generated Applications {sorted(by_name)} != expected {sorted(expected_names)}")
        generated_from = [a["metadata"]["annotations"]["test.ai-golden-paths/generated-from"] for a in apps]
        if any("nested" in g for g in generated_from):
            failures.append("a nested request.yaml generated an Application (exclude pattern not effective)")

        for a in apps:
            name, spec = a["metadata"]["name"], a["spec"]
            component = a["metadata"]["labels"]["ai-golden-paths/component"]
            expected_project = "agp-platform" if component == "platform" else "agp-tenants"
            if spec["project"] != expected_project:
                failures.append(f"{name}: project {spec['project']} != {expected_project}")
            src = a["metadata"]["annotations"]["test.ai-golden-paths/generated-from"].split(":", 1)[1]
            env, app_name = src.split("/")[:2]
            if spec["destination"]["namespace"] != cfg.namespace_for(env, app_name):
                failures.append(f"{name}: namespace {spec['destination']['namespace']} != CI's {cfg.namespace_for(env, app_name)}")
            request = yaml.safe_load((deploy / env / app_name / "request.yaml").read_text())
            inputs = render.AppInputs(env, app_name, request, deploy / env / app_name / "values.yaml")
            if app_name == "disabled-one":
                chart_path = (spec.get("sources") or [spec.get("source")])[0]["path"]
                if component == "workload" and chart_path != "invalid-quickstart-not-enabled":
                    failures.append(f"{name}: disabled Quickstart mapped to {chart_path!r}")
                continue
            try:
                argo_docs = helm_like_repo_server(a, deploy, cfg)
                ci_docs = (render.render_platform if component == "platform" else render.render_tenant)(cfg, inputs)
            except render.RenderError as e:
                failures.append(f"{name}: render failed: {e}")
                continue
            if canonical(argo_docs) != canonical(ci_docs):
                failures.append(f"{name}: Argo CD-equivalent render differs from the CI render")
            else:
                print(f"PASS  {name}: {len(ci_docs)} manifests identical (Argo CD render == CI render)")

    for f in failures:
        print(f"FAIL  {f}")
    print("RESULT: " + ("PASS" if not failures else "FAIL"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
