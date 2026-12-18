"""Developer Hub template -> deployments CI, offline (session 3 checkpoint).

    python3 -I tests/templates/run_template_ci.py

For each case:
1. Renders templates/ for the test site (python3 -m agp render-templates).
2. Dry-runs the template on a running Developer Hub (default http://localhost:7007), signed in as
   its guest user, so ${{ user.ref }} resolves server-side. The publish step is removed for the
   dry run: publish:github:pull-request needs a GitHub credential even in dry-run mode.
3. Commits the generated files to a throwaway deployments repository and runs the real
   validator, as CI would for a pull request opened by the Developer Hub bot
   (trusted submitter, so the actor is spec.requestedBy).

Needs: a running Developer Hub with guest sign-in (rhdh-local), plus the tools for `make validate`.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RHDH = os.environ.get("RHDH_URL", "http://localhost:7007")
SITE = ROOT / "tests" / "ci" / "fixtures" / "site-with-bot.yaml"
BOT = "agp-rhdh-test[bot]"
KUBECONFORM = os.environ.get("KUBECONFORM", str(ROOT / ".tools" / "bin" / "kubeconform"))

# The guest user of rhdh-local is user:development/guest. Put it in team-a only.
TEAMS = {
    "users": [{"ref": "user:development/guest"}],
    "groups": [
        {"ref": "group:default/team-a", "members": ["user:development/guest"]},
        {"ref": "group:default/team-b", "members": []},
        {"ref": "group:default/platform-admins", "members": []},
    ],
}

CASES = [
    # name, template, parameters, expectation, rules that must appear (or the dry run's error text)
    ("smoke-valid", "smoke-test",
     {"name": "hello-golden-paths", "owner": "group:default/team-a", "environment": "sandbox",
      "message": "Hello from Developer Hub"}, "pass", []),
    ("cpu-valid-until-session-4", "cpu-hr-assistant",
     {"name": "mission-knowledge-assistant", "owner": "group:default/team-a", "environment": "sandbox",
      "size": "medium"}, "fail", ["QUICKSTART_DISABLED"]),
    ("cpu-unauthorized-owner", "cpu-hr-assistant",
     {"name": "mission-knowledge-assistant", "owner": "group:default/team-b", "environment": "sandbox",
      "size": "medium"}, "fail", ["REQUESTER_NOT_IN_GROUP"]),
    ("smoke-unauthorized-owner", "smoke-test",
     {"name": "hello-golden-paths", "owner": "group:default/team-b", "environment": "sandbox",
      "message": "Hi"}, "fail", ["REQUESTER_NOT_IN_GROUP"]),
    ("cpu-invalid-name", "cpu-hr-assistant",
     {"name": "Bad_Name", "owner": "group:default/team-a", "environment": "sandbox", "size": "medium"},
     "fail", ["INVALID_NAME"]),
    ("cpu-oversize-in-sandbox", "cpu-hr-assistant",
     {"name": "big-assistant", "owner": "group:default/team-a", "environment": "sandbox", "size": "large"},
     "fail", ["SIZE_NOT_ALLOWED"]),
]


def guest_token() -> str:
    req = urllib.request.Request(f"{RHDH}/api/auth/guest/refresh", headers={"X-Requested-With": "XMLHttpRequest"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)["backstageIdentity"]["token"]


def dry_run(template_dir: Path, params: dict, token: str) -> tuple[dict | None, str]:
    """Dry-run a copy of the template without the publish step and outputs."""
    with tempfile.TemporaryDirectory(prefix="agp-tpl-") as tmp:
        work = Path(tmp) / template_dir.name
        shutil.copytree(template_dir, work)
        tpl = yaml.safe_load((work / "template.yaml").read_text())
        tpl["spec"]["steps"] = [s for s in tpl["spec"]["steps"] if s["id"] != "publish"]
        tpl["spec"].pop("output", None)
        (work / "template.yaml").write_text(yaml.safe_dump(tpl, sort_keys=False))
        (Path(tmp) / "values.json").write_text(json.dumps(params))
        out = Path(tmp) / "response.json"
        proc = subprocess.run(
            [str(ROOT / "tests" / "rhdh-dry-run" / "dry-run.sh"), "--out", str(out),
             str(work / "template.yaml"), str(Path(tmp) / "values.json")],
            capture_output=True, text=True, env=dict(os.environ, RHDH_TOKEN=token, RHDH_URL=RHDH))
        if proc.returncode != 0:
            return None, (proc.stdout + proc.stderr).strip()
        return json.loads(out.read_text()), proc.stdout.strip()


def run_ci(files: dict[str, bytes]) -> tuple[str, list[dict]]:
    with tempfile.TemporaryDirectory(prefix="agp-tplci-") as tmp:
        repo = Path(tmp) / "repo"
        (repo / "platform-config").mkdir(parents=True)
        (repo / "platform-config" / "teams.yaml").write_text(yaml.safe_dump(TEAMS))
        for env in ("sandbox", "development", "production"):
            (repo / env).mkdir()
            (repo / env / ".gitkeep").write_text("")
        g = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
        g("init", "-q", "-b", "main"); g("config", "user.email", "t@example.com"); g("config", "user.name", "t")
        g("add", "-A"); g("commit", "-q", "-m", "base"); g("checkout", "-q", "-b", "rhdh")
        for rel, content in files.items():
            p = repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content)
        g("add", "-A"); g("commit", "-q", "-m", "request")
        proc = subprocess.run(
            [sys.executable, "-m", "agp", "deployments", "--repo", str(repo), "--base", "main",
             "--pr-author", BOT, "--site", str(SITE), "--format", "json",
             "--render-dir", str(Path(tmp) / "rendered"), "--kubeconform", KUBECONFORM],
            capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=str(ROOT / "scripts")))
        if proc.returncode not in (0, 1):
            raise RuntimeError(proc.stderr)
        return ("pass" if proc.returncode == 0 else "fail"), json.loads(proc.stdout)


def main() -> int:
    rendered = ROOT / "build" / "templates-test"
    subprocess.run([sys.executable, "-m", "agp", "render-templates", "--site", str(SITE), "--out", str(rendered)],
                   check=True, capture_output=True, env=dict(os.environ, PYTHONPATH=str(ROOT / "scripts")))
    token = guest_token()
    failed = 0
    for name, template, params, expect, rules in CASES:
        response, log = dry_run(rendered / template, params, token)
        if response is None:
            # The form/scaffolder rejected it before CI: acceptable for invalid input, recorded as such.
            ok = expect == "fail"
            print(f"{'PASS' if ok else 'FAIL'}  {name:28} rejected by Developer Hub: {log.splitlines()[0][:150]}")
            failed += not ok
            continue
        files = {f["path"]: base64.b64decode(f["base64Content"]) for f in response.get("directoryContents", [])}
        verdict, findings = run_ci(files)
        errors = sorted({f["rule"] for f in findings if f["severity"] == "error"})
        missing = [r for r in rules if r not in errors]
        ok = verdict == expect and not missing
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name:28} files: {', '.join(sorted(files))}; CI {verdict}; "
              f"errors: {', '.join(errors) or 'none'}" + (f"; MISSING {missing}" if missing else ""))
    print(f"\n{len(CASES) - failed}/{len(CASES)} cases behaved as expected")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
