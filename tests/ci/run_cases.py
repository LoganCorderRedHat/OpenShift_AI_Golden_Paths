"""Deployments-repository CI test cases (session 2 checkpoint; D1 #4, #5, #6, #8 at the CI level).

    python3 -I tests/ci/run_cases.py [--keep] [-k SUBSTRING]

Each case builds a throwaway git repository from examples/deployments-repo, commits a "base"
state on main, applies the case's change on a branch, and runs the real validator
(python3 -m agp deployments) against it, exactly as the GitHub Actions workflow does:
--base main --pr-author <login>. A case passes when the validator's verdict matches the
expectation and every expected rule ID appears among the errors.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples" / "deployments-repo"
KUBECONFORM = os.environ.get("KUBECONFORM", str(ROOT / ".tools" / "bin" / "kubeconform"))


def app(env: str, name: str, *, owner: str = "team-a", requested_by: str = "alice",
        quickstart: str = "smoke-test", size: str = "small", operation: str = "create",
        values: str = "message: Hello\nstorage:\n  size: 1Gi\n", md_name: str | None = None,
        spec_env: str | None = None, request_id: str = "task-0001") -> dict[str, str]:
    md_name = md_name or name
    return {
        f"{env}/{name}/request.yaml": (
            "apiVersion: ai-golden-paths/v1alpha1\nkind: DeploymentRequest\n"
            f"metadata:\n  name: {md_name}\n"
            f"  annotations:\n    ai-golden-paths/request-id: {request_id}\n"
            f"spec:\n  quickstart: {quickstart}\n  environment: {spec_env or env}\n"
            f"  owner: group:default/{owner}\n  requestedBy: user:default/{requested_by}\n"
            f"  operation: {operation}\n  size: {size}\n"
        ),
        f"{env}/{name}/values.yaml": values,
        f"{env}/{name}/catalog-info.yaml": (
            "apiVersion: backstage.io/v1alpha1\nkind: Component\n"
            f"metadata:\n  name: {md_name}\n  namespace: {env}\nspec:\n  type: service\n  lifecycle: experimental\n"
            f"  owner: group:default/{owner}\n"
        ),
    }


def delete(env: str, name: str) -> dict[str, None]:
    return {f"{env}/{name}/{f}": None for f in ("request.yaml", "values.yaml", "catalog-info.yaml")}


@dataclass
class Case:
    name: str
    description: str
    head: dict[str, str | None]
    expect: str                        # "pass" | "fail"
    errors: list[str] = field(default_factory=list)
    base: dict[str, str] = field(default_factory=dict)
    pr_author: str | None = "alice-example"
    site: str | None = None
    overlay: bool = False
    d1: str = ""                       # D1 test-matrix reference


SAMPLE = {p.relative_to(EXAMPLE).as_posix(): p.read_text()
          for p in (EXAMPLE / "sandbox" / "hello-golden-paths").glob("*.yaml")}
SAMPLE = {f"sandbox/hello-golden-paths/{Path(k).name}": v for k, v in SAMPLE.items()}

CASES = [
    Case("valid-sample", "The hand-written sample request (examples/deployments-repo) by its requester",
         SAMPLE, "pass"),
    Case("valid-update", "Owner updates an existing app (operation: update)",
         app("sandbox", "demo-app", operation="update", values="message: Changed\n"), "pass",
         base=app("sandbox", "demo-app")),
    Case("valid-removal", "Owner removes an app (directory deleted)",
         delete("sandbox", "demo-app"), "pass", base=app("sandbox", "demo-app")),
    Case("valid-bot", "Developer Hub bot opens the PR; requestedBy is trusted",
         app("sandbox", "demo-app"), "pass", pr_author="agp-rhdh-test[bot]",
         site="tests/ci/fixtures/site-with-bot.yaml"),
    Case("admin-acts-for-team", "Platform admin updates another team's app",
         app("sandbox", "demo-app", operation="update", requested_by="carol"), "pass",
         base=app("sandbox", "demo-app"), pr_author="carol-example"),

    Case("invalid-name", "Name with uppercase and underscore", app("sandbox", "Bad_Name"), "fail",
         ["INVALID_NAME"], d1="#4"),
    Case("invalid-name-too-long", "Name over 40 characters",
         app("sandbox", "a" * 41), "fail", ["INVALID_NAME"], d1="#4"),
    Case("name-dir-mismatch", "metadata.name differs from the directory",
         app("sandbox", "demo-app", md_name="other-app"), "fail", ["NAME_DIR_MISMATCH"], d1="#4"),

    Case("wrong-owner", "Requester isn't a member of the owner group",
         app("sandbox", "demo-app", owner="team-b"), "fail", ["REQUESTER_NOT_IN_GROUP"], d1="#5"),
    Case("impersonation", "Bob opens a PR claiming to be Alice",
         app("sandbox", "demo-app"), "fail", ["IDENTITY_MISMATCH"], pr_author="bob-example", d1="#5"),
    Case("unknown-submitter", "PR author isn't mapped to a catalog user",
         app("sandbox", "demo-app"), "fail", ["UNKNOWN_SUBMITTER"], pr_author="mallory", d1="#5"),
    Case("bot-stale-requester", "Bot PR that changes values but not request.yaml",
         {"sandbox/demo-app/values.yaml": "message: Changed\n"}, "fail", ["STALE_REQUESTED_BY"],
         base=app("sandbox", "demo-app"), pr_author="agp-rhdh-test[bot]",
         site="tests/ci/fixtures/site-with-bot.yaml", d1="#5"),
    Case("hijack", "Team B takes over Team A's app by changing the owner",
         app("sandbox", "demo-app", owner="team-b", requested_by="bob", operation="update"), "fail",
         ["OWNERSHIP_CHANGE_NOT_AUTHORIZED"], base=app("sandbox", "demo-app"), pr_author="bob-example", d1="#5"),
    Case("removal-by-other-team", "Bob deletes Team A's app",
         delete("sandbox", "demo-app"), "fail", ["REMOVAL_NOT_AUTHORIZED"],
         base=app("sandbox", "demo-app"), pr_author="bob-example", d1="#5"),

    Case("unapproved-image", "Unpatched upstream llm-cpu-serving: Docker Hub and unpinned images",
         app("sandbox", "upstream-cpu", quickstart="upstream-llm-cpu-serving", values="{}\n"), "fail",
         ["IMAGE_NOT_ALLOWED", "IMAGE_NOT_PINNED"], overlay=True),
    Case("values-not-allowlisted", "values.yaml tries to set the image",
         app("sandbox", "demo-app", values="image: docker.io/library/nginx:latest\n"), "fail",
         ["VALUES_NOT_ALLOWED"]),
    Case("policy-violations", "Chart output violating the manifest policy",
         app("sandbox", "bad-app", quickstart="test-bad-policy", values="{}\n"), "fail",
         ["CLUSTER_SCOPED_RESOURCE", "FORBIDDEN_KIND", "SERVICE_TYPE_NOT_ALLOWED", "FOREIGN_NAMESPACE",
          "ROUTE_TLS_REQUIRED", "FORBIDDEN_ROLE_BINDING", "PRIVILEGED_CONTAINER", "HOST_NAMESPACE",
          "HOST_PATH", "CAPABILITY_ADDED", "RESOURCES_MISSING", "IMAGE_NOT_ALLOWED"], overlay=True),

    Case("duplicate-create", "Create request for a name that already exists",
         app("sandbox", "demo-app", owner="team-b", requested_by="bob"), "fail",
         ["DUPLICATE_APP"], base=app("sandbox", "demo-app"), pr_author="bob-example", d1="#8"),
    Case("duplicate-create-same-team", "The owning team re-submits a create for its own app",
         app("sandbox", "demo-app", values="message: Again\n", request_id="task-0002"), "fail", ["DUPLICATE_APP"],
         base=app("sandbox", "demo-app"), d1="#8"),
    Case("name-taken-other-env", "Name already used in another environment by another team",
         app("development", "demo-app", owner="team-b", requested_by="bob"), "fail",
         ["NAME_TAKEN_OTHER_ENV"], base=app("sandbox", "demo-app"), pr_author="bob-example", d1="#8"),
    Case("update-nonexistent", "Update for an app that doesn't exist",
         app("sandbox", "demo-app", operation="update"), "fail", ["APP_NOT_FOUND"]),

    Case("oversize-size", "Size 'large' in sandbox (allows small, medium)",
         app("sandbox", "demo-app", size="large"), "fail", ["SIZE_NOT_ALLOWED"], d1="#6"),
    Case("oversize-storage", "PVC larger than the size profile allows",
         app("sandbox", "demo-app", values="storage:\n  size: 50Gi\n"), "fail",
         ["STORAGE_EXCEEDS_LIMIT"], d1="#6"),
    Case("quota-exceeded", "Rendered workloads need more CPU than the quota",
         app("sandbox", "hungry-app", quickstart="test-hungry", values="{}\n"), "fail",
         ["QUOTA_EXCEEDED", "LIMITRANGE_EXCEEDED"], overlay=True, d1="#6"),
    Case("owner-app-limit", "Sixth sandbox app for one team (limit 5)",
         app("sandbox", "app-six"), "fail", ["OWNER_APP_LIMIT"],
         base={k: v for i in range(1, 6) for k, v in app("sandbox", f"app-{i}x").items()}, d1="#6"),

    Case("valid-cpu-hr-assistant", "CPU HR assistant request (session 4 chart) in sandbox, size medium",
         app("sandbox", "hr-assistant", quickstart="cpu-hr-assistant", size="medium", values="{}\n"), "pass"),
    Case("disabled-quickstart", "Quickstart not enabled yet (enterprise-rag until session 6)",
         app("sandbox", "demo-app", quickstart="enterprise-rag", size="medium", values="{}\n"),
         "fail", ["QUICKSTART_DISABLED"]),
    Case("quickstart-env-not-allowed", "smoke-test isn't allowed in production",
         app("production", "demo-app"), "fail", ["QUICKSTART_ENV_NOT_ALLOWED"]),
    Case("env-dir-mismatch", "File in production/ claims environment sandbox",
         app("production", "demo-app", spec_env="sandbox"), "fail", ["ENV_DIR_MISMATCH"]),
    Case("unexpected-file", "Extra manifest smuggled into an app directory",
         {**app("sandbox", "demo-app"), "sandbox/demo-app/extra.yaml": "kind: ClusterRole\n"}, "fail",
         ["UNEXPECTED_FILE"]),
    Case("unknown-owner-group", "Owner group doesn't exist",
         app("sandbox", "demo-app", owner="team-zzz"), "fail", ["OWNER_UNKNOWN_GROUP"]),
]


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def write_tree(repo: Path, files: dict[str, str | None]) -> None:
    for rel, content in files.items():
        p = repo / rel
        if content is None:
            p.unlink(missing_ok=True)
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)


def run_case(case: Case, keep: bool) -> tuple[bool, str, list[dict]]:
    tmp = Path(tempfile.mkdtemp(prefix=f"agp-ci-{case.name}-"))
    repo = tmp / "repo"
    try:
        repo.mkdir()
        shutil.copytree(EXAMPLE / "platform-config", repo / "platform-config", symlinks=False)
        for env in ("sandbox", "development", "production"):
            (repo / env).mkdir()
            (repo / env / ".gitkeep").write_text("")
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.email", "ci-test@example.com")
        git(repo, "config", "user.name", "ci-test")
        write_tree(repo, case.base)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
        git(repo, "checkout", "-q", "-b", "change")
        write_tree(repo, case.head)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "--allow-empty", "-m", "change")

        args = [sys.executable, "-m", "agp", "deployments", "--repo", str(repo), "--base", "main",
                "--format", "json", "--render-dir", str(tmp / "rendered"), "--kubeconform", KUBECONFORM]
        if case.pr_author:
            args += ["--pr-author", case.pr_author]
        if case.site:
            args += ["--site", str(ROOT / case.site)]
        if case.overlay:
            args += ["--platform-overlay", str(ROOT / "tests" / "ci" / "fixtures" / "platform-overlay.yaml")]
        env = dict(os.environ, PYTHONPATH=str(ROOT / "scripts"))
        env.pop("GITHUB_ACTIONS", None)
        proc = subprocess.run(args, capture_output=True, text=True, env=env, cwd=ROOT)
        if proc.returncode not in (0, 1):
            return False, f"validator crashed (exit {proc.returncode}): {proc.stderr.strip()[-500:]}", []
        findings = json.loads(proc.stdout)
        verdict = "pass" if proc.returncode == 0 else "fail"
        error_rules = {f["rule"] for f in findings if f["severity"] == "error"}
        missing = [r for r in case.errors if r not in error_rules]
        ok = verdict == case.expect and not missing
        detail = f"got {verdict}; errors: {', '.join(sorted(error_rules)) or 'none'}"
        if missing:
            detail += f"; MISSING expected: {', '.join(missing)}"
        return ok, detail, findings
    finally:
        if keep:
            print(f"  kept {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep", action="store_true", help="keep the temporary repositories")
    parser.add_argument("-k", default="", help="only run cases whose name contains this")
    parser.add_argument("--markdown", help="also write a results table here")
    args = parser.parse_args()
    rows, failed = [], 0
    for case in CASES:
        if args.k not in case.name:
            continue
        ok, detail, _ = run_case(case, args.keep)
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {case.name:28} expect {case.expect:4}  {detail}")
        rows.append((case, ok, detail))
    print(f"\n{len(rows) - failed}/{len(rows)} cases behaved as expected")
    if args.markdown:
        lines = ["| Case | D1 | Scenario | Expected | Result | Validator output |", "|---|---|---|---|---|---|"]
        for case, ok, detail in rows:
            exp = case.expect + (f" ({', '.join(case.errors)})" if case.errors else "")
            lines.append(f"| `{case.name}` | {case.d1} | {case.description} | {exp} | {'✅' if ok else '❌'} | {detail} |")
        Path(args.markdown).write_text("\n".join(lines) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
