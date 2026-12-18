"""Deployments-repository validation: the server-side enforcement point (spec A3, trust boundary 3).

Developer Hub's form checks are for convenience only. Everything that matters is checked here,
on the pull request, before anything reaches main and Argo CD.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import quantity, render
from .config import PlatformConfig, load_schema, schema_errors
from .findings import Finding
from .policy import PolicyChecker
from .repo import ENVIRONMENTS, REQUIRED_APP_FILES, AppDir, Tree, changed_paths, read_revision, read_worktree, touched_apps

NAME_RE = re.compile(r"^[a-z]([-a-z0-9]{1,38}[a-z0-9])$")
PLATFORM_PATHS = (".github/", "platform-config/", "CODEOWNERS", "README.md", ".gitignore", ".yamllint")
KUBECONFORM_LOCATION = "{{ if eq .Group .ResourceAPIVersion }}core{{ else }}{{ .Group }}{{ end }}/{{ .ResourceKind }}_{{ .ResourceAPIVersion }}.json"


@dataclass
class Options:
    repo: Path
    base: str | None = None              # git revision of the target branch; None = check every app
    pr_author: str | None = None         # GitHub login of the pull request author
    all_apps: bool = False               # check every app even when a base is given (push to main)
    render_dir: Path | None = None       # write rendered manifests here
    kubeconform: str | None = "kubeconform"   # path to kubeconform; None disables schema checks
    teams_path: Path | None = None


@dataclass
class Result:
    findings: list[Finding] = field(default_factory=list)
    checked: list[str] = field(default_factory=list)
    identity: str = ""

    @property
    def ok(self) -> bool:
        return not any(f.failing for f in self.findings)


def _dig(data: dict, dotted: str):
    cur = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


class Validator:
    def __init__(self, cfg: PlatformConfig, opts: Options):
        self.cfg = cfg
        self.opts = opts
        self.policy = PolicyChecker(cfg)
        self.request_schema = load_schema("request.schema.json")
        self.result = Result()

    def add(self, rule: str, severity: str, app: str, file: str, message: str) -> None:
        self.result.findings.append(Finding(rule, severity, app, file, message))

    # --- entry point -------------------------------------------------------------------------
    def run(self) -> Result:
        repo = self.opts.repo
        head = read_worktree(repo)
        if self.opts.base:
            merge_base = subprocess.run(["git", "-C", str(repo), "merge-base", self.opts.base, "HEAD"],
                                        check=True, capture_output=True, text=True).stdout.strip()
            base = read_revision(repo, merge_base)
            changed = changed_paths(repo, self.opts.base)
        else:
            base = Tree({}, [])
            changed = None
        if changed is None:
            # No base revision: treat every application as new in this change.
            touched = {k: set(a.files) | {"request.yaml"} for k, a in head.apps.items()}
        else:
            touched = touched_apps(changed)
            if self.opts.all_apps:
                for k in head.apps:
                    touched.setdefault(k, set())

        self._check_layout(head, changed)
        mode, login_actor = self._identity_mode()

        for key in sorted(touched):
            head_app, base_app = head.apps.get(key), base.apps.get(key)
            self.result.checked.append(key)
            if head_app is None:
                if base_app is not None:
                    self._check_removal(base_app, mode, login_actor)
                continue
            self._check_app(head_app, base_app, head, touched[key], mode, login_actor)
        return self.result

    # --- repository layout -------------------------------------------------------------------
    def _check_layout(self, head: Tree, changed: list[str] | None) -> None:
        relevant = set(changed) if changed is not None else None
        for path in head.stray:
            if relevant is None or path in relevant or any(c.startswith(path + "/") for c in relevant):
                self.add("UNEXPECTED_FILE", "error", "", path,
                         f"{path}: only <environment>/<name>/{{request,values,catalog-info}}.yaml are allowed")
        for path in changed or []:
            top = path.split("/")[0]
            if top in ENVIRONMENTS:
                continue
            if path.startswith(PLATFORM_PATHS):
                self.add("PLATFORM_FILE_CHANGED", "notice", "", path,
                         f"{path} is platform-owned: CODEOWNERS requires a platform administrator's approval")
            else:
                self.add("UNEXPECTED_FILE", "error", "", path, f"{path}: not part of the deployments repository layout")

    # --- identity ----------------------------------------------------------------------------
    def _identity_mode(self) -> tuple[str, str | None]:
        login = self.opts.pr_author
        trusted = self.cfg.site["identity"]["trustedSubmitters"]
        if not login:
            self.result.identity = "no pull request context: each request's spec.requestedBy is taken as the actor"
            return "local", None
        if login in trusted:
            self.result.identity = (f"pull request opened by trusted submitter `{login}` (Developer Hub): "
                                    "actor is each request's spec.requestedBy")
            return "bot", None
        user = self.cfg.user_for_github_login(login)
        if user is None:
            self.result.identity = f"pull request opened by `{login}`, who isn't mapped to a catalog user"
            self.add("UNKNOWN_SUBMITTER", "error", "", "platform-config/teams.yaml",
                     f"GitHub user {login!r} isn't mapped to a catalog user (platform-config/teams.yaml) "
                     "and isn't a trusted submitter; open requests through Developer Hub")
            return "human", None
        self.result.identity = f"pull request opened by `{login}` = `{user}`"
        return "human", user

    def _actor(self, app: AppDir, request: dict | None, files_changed: set[str], mode: str,
               login_actor: str | None) -> str | None:
        requested_by = (request or {}).get("spec", {}).get("requestedBy")
        if mode == "local":
            return requested_by
        if mode == "bot":
            if "request.yaml" not in files_changed:
                self.add("STALE_REQUESTED_BY", "error", app.key, f"{app.key}/request.yaml",
                         "Developer Hub pull requests must rewrite request.yaml, so spec.requestedBy names "
                         "the user who asked for this change")
                return None
            return requested_by
        if login_actor is None:
            return None  # UNKNOWN_SUBMITTER already reported
        if "request.yaml" in files_changed and requested_by and requested_by != login_actor:
            self.add("IDENTITY_MISMATCH", "error", app.key, f"{app.key}/request.yaml",
                     f"spec.requestedBy is {requested_by!r} but the pull request author is {login_actor!r}")
        return login_actor

    def _authorize(self, key: str, file: str, actor: str | None, owner: str, base_owner: str | None) -> None:
        if actor is None:
            return
        if self.cfg.is_platform_admin(actor):
            self.add("ADMIN_OVERRIDE", "notice", key, file, f"{actor} is a platform administrator")
            return
        members = self.cfg.group_members(owner)
        if members is not None and actor not in members:
            self.add("REQUESTER_NOT_IN_GROUP", "error", key, file,
                     f"{actor} isn't a member of the owner group {owner}")
        if base_owner and base_owner != owner:
            base_members = self.cfg.group_members(base_owner) or set()
            if actor not in base_members:
                self.add("OWNERSHIP_CHANGE_NOT_AUTHORIZED", "error", key, file,
                         f"ownership moves from {base_owner} to {owner}, but {actor} isn't a member of {base_owner}")

    # --- removal -----------------------------------------------------------------------------
    def _check_removal(self, base_app: AppDir, mode: str, login_actor: str | None) -> None:
        key, file = base_app.key, f"{base_app.key}/request.yaml"
        request, _ = base_app.yaml("request.yaml")
        owner = (request or {}).get("spec", {}).get("owner", "")
        if mode == "bot":
            self.add("REMOVAL_NOT_AUTHORIZED", "error", key, file,
                     "removal through Developer Hub isn't supported yet (decommission template, session 8)")
            return
        actor = (request or {}).get("spec", {}).get("requestedBy") if mode == "local" else login_actor
        if actor is None:
            return
        if not self.cfg.is_platform_admin(actor):
            members = self.cfg.group_members(owner) or set()
            if actor not in members:
                self.add("REMOVAL_NOT_AUTHORIZED", "error", key, file,
                         f"{actor} isn't a member of the owner group {owner}")
                return
        self.add("APP_REMOVED", "notice", key, file,
                 "the Applications and workloads are pruned; the namespace and its persistent volumes are kept")

    # --- one application ---------------------------------------------------------------------
    def _check_app(self, app: AppDir, base_app: AppDir | None, head: Tree, files_changed: set[str],
                   mode: str, login_actor: str | None) -> None:
        key = app.key
        rfile = f"{key}/request.yaml"
        if not NAME_RE.match(app.name):
            self.add("INVALID_NAME", "error", key, rfile,
                     f"directory name {app.name!r} isn't a valid application name "
                     "(lowercase letters, digits and '-', 3-40 characters, starting with a letter)")
        for missing in sorted(REQUIRED_APP_FILES - set(app.files)):
            self.add("MISSING_FILE", "error", key, f"{key}/{missing}", f"{missing} is missing")

        request, err = app.yaml("request.yaml")
        if err:
            self.add("REQUEST_SCHEMA", "error", key, rfile, err)
            return
        errs = schema_errors(request, self.request_schema)
        for e in errs:
            rule = "INVALID_NAME" if e.startswith("metadata/name") else "REQUEST_SCHEMA"
            self.add(rule, "error", key, rfile, e)
        if errs:
            return
        spec = request["spec"]
        if request["metadata"]["name"] != app.name:
            self.add("NAME_DIR_MISMATCH", "error", key, rfile,
                     f"metadata.name {request['metadata']['name']!r} must equal the directory name {app.name!r}")
        if spec["environment"] != app.environment:
            self.add("ENV_DIR_MISMATCH", "error", key, rfile,
                     f"spec.environment {spec['environment']!r} must equal the directory {app.environment!r}")
        env_cfg = self.cfg.environment(app.environment)

        # Catalog entry -----------------------------------------------------------------------
        qs = self.cfg.quickstart(spec["quickstart"])
        renderable = True
        if qs is None:
            self.add("UNKNOWN_QUICKSTART", "error", key, rfile, f"{spec['quickstart']!r} isn't in the catalog")
            renderable = False
        else:
            if not qs["enabled"]:
                self.add("QUICKSTART_DISABLED", "error", key, rfile,
                         f"{spec['quickstart']!r} isn't available yet: {qs.get('disabledReason', '')}")
                renderable = False
            if app.environment not in qs["environments"]:
                self.add("QUICKSTART_ENV_NOT_ALLOWED", "error", key, rfile,
                         f"{spec['quickstart']!r} can't be deployed to {app.environment}")

        # Size --------------------------------------------------------------------------------
        size = self.cfg.size(spec["size"])
        if size is None:
            self.add("UNKNOWN_SIZE", "error", key, rfile, f"size {spec['size']!r} doesn't exist")
            renderable = False
        else:
            if spec["size"] not in env_cfg["allowedSizes"]:
                self.add("SIZE_NOT_ALLOWED", "error", key, rfile,
                         f"size {spec['size']!r} exceeds what {app.environment} allows ({', '.join(env_cfg['allowedSizes'])})")
            if qs and self.cfg.size_rank(spec["size"]) < self.cfg.size_rank(qs["minimumSize"]):
                self.add("SIZE_BELOW_MINIMUM", "error", key, rfile,
                         f"{spec['quickstart']!r} needs at least size {qs['minimumSize']!r}")

        # Allowlisted values ------------------------------------------------------------------
        vfile = f"{key}/values.yaml"
        values = {}
        if "values.yaml" in app.files:
            try:
                values = yaml.safe_load(app.files["values.yaml"]) or {}
            except yaml.YAMLError as e:
                self.add("VALUES_NOT_ALLOWED", "error", key, vfile, f"invalid YAML: {e}")
                renderable = False
            if not isinstance(values, dict):
                self.add("VALUES_NOT_ALLOWED", "error", key, vfile, "values.yaml must be a mapping")
                renderable, values = False, {}
        if qs:
            schema = json.loads((self.cfg.template_root / qs["userValuesSchema"]).read_text()) \
                if (self.cfg.template_root / qs["userValuesSchema"]).is_file() else None
            if schema is not None:
                for e in schema_errors(values, schema):
                    self.add("VALUES_NOT_ALLOWED", "error", key, vfile, f"not allowed: {e}")
                    renderable = False
            if size:
                pvc_max = quantity.parse(size["limitRange"]["pvcMax"])
                for dotted in qs["storageValues"]:
                    v = _dig(values, dotted)
                    try:
                        if v is not None and quantity.parse(v) > pvc_max:
                            self.add("STORAGE_EXCEEDS_LIMIT", "error", key, vfile,
                                     f"{dotted}: {v} is above the {spec['size']!r} maximum per claim of {size['limitRange']['pvcMax']}")
                    except ValueError:
                        pass  # the values schema reports malformed quantities

        # Catalog metadata --------------------------------------------------------------------
        self._check_catalog_info(app, spec)

        # Ownership, duplicates, limits -------------------------------------------------------
        if self.cfg.group_members(spec["owner"]) is None and self.cfg.teams is not None:
            self.add("OWNER_UNKNOWN_GROUP", "error", key, rfile, f"owner group {spec['owner']} doesn't exist")
        base_request = None
        if base_app is not None:
            base_request, _ = base_app.yaml("request.yaml")
        if "request.yaml" in files_changed:
            if spec["operation"] == "create" and base_app is not None:
                owner = (base_request or {}).get("spec", {}).get("owner", "another team")
                self.add("DUPLICATE_APP", "error", key, rfile,
                         f"{key} already exists (owned by {owner}); choose another name, or request an update")
            if spec["operation"] == "update" and base_app is None:
                self.add("APP_NOT_FOUND", "error", key, rfile, f"{key} doesn't exist yet; use operation: create")
        for other_key, other in head.apps.items():
            if other.name != app.name or other_key == key:
                continue
            other_req, _ = other.yaml("request.yaml")
            other_owner = (other_req or {}).get("spec", {}).get("owner")
            if other_owner and other_owner != spec["owner"]:
                self.add("NAME_TAKEN_OTHER_ENV", "error", key, rfile,
                         f"the name {app.name!r} is used in {other.environment} by {other_owner}")
        owned = [a for a in head.apps.values() if a.environment == app.environment
                 and (a.yaml("request.yaml")[0] or {}).get("spec", {}).get("owner") == spec["owner"]]
        if len(owned) > env_cfg["maxAppsPerOwner"]:
            self.add("OWNER_APP_LIMIT", "error", key, rfile,
                     f"{spec['owner']} would have {len(owned)} applications in {app.environment} "
                     f"(limit {env_cfg['maxAppsPerOwner']})")
        actor = self._actor(app, request, files_changed, mode, login_actor)
        base_owner = (base_request or {}).get("spec", {}).get("owner")
        self._authorize(key, rfile, actor, spec["owner"], base_owner)
        if qs and qs["network"]["kubeApiEgress"] and not self.cfg.site["network"]["kubeApiEgress"]["cidrs"]:
            self.add("KUBE_API_EGRESS_UNSET", "warning", key, rfile,
                     f"{spec['quickstart']!r} needs egress to the Kubernetes API, but the site file sets no "
                     "network.kubeApiEgress.cidrs; its auth proxy won't reach the API")

        # Render and policy -------------------------------------------------------------------
        if renderable and not any(f.failing and f.app == key and f.rule in ("NAME_DIR_MISMATCH", "ENV_DIR_MISMATCH", "INVALID_NAME")
                                  for f in self.result.findings):
            self._render_and_check(app, request, size)

    def _check_catalog_info(self, app: AppDir, spec: dict) -> None:
        key, cfile = app.key, f"{app.key}/catalog-info.yaml"
        if "catalog-info.yaml" not in app.files:
            return
        entity, err = app.yaml("catalog-info.yaml")
        problems = [err] if err else []
        if entity is not None:
            if entity.get("apiVersion") != "backstage.io/v1alpha1" or entity.get("kind") != "Component":
                problems.append("must be a backstage.io/v1alpha1 Component")
            if (entity.get("metadata") or {}).get("name") != app.name:
                problems.append(f"metadata.name must be {app.name!r}")
            if (entity.get("metadata") or {}).get("namespace") != app.environment:
                problems.append(f"metadata.namespace must be the environment {app.environment!r} "
                                "(one catalog namespace per environment)")
            if (entity.get("spec") or {}).get("owner") != spec["owner"]:
                problems.append(f"spec.owner must match the request owner {spec['owner']!r}")
        for p in problems:
            self.add("CATALOG_INFO_INVALID", "error", key, cfile, p)

    def _render_and_check(self, app: AppDir, request: dict, size: dict) -> None:
        key = app.key
        namespace = self.cfg.namespace_for(app.environment, app.name)
        inputs = render.AppInputs(app.environment, app.name, request, self.opts.repo / key / "values.yaml")
        outputs = {}
        for part, fn in (("platform", render.render_platform), ("tenant", render.render_tenant)):
            try:
                outputs[part] = fn(self.cfg, inputs)
            except render.RenderError as e:
                self.add("RENDER_FAILED", "error", key, f"{key}/values.yaml", f"{part} chart: {e}")
        if "tenant" in outputs:
            self.result.findings += self.policy.check(outputs["tenant"], namespace, size, key, f"{key}/values.yaml")
        out_dir = self.opts.render_dir
        for part, docs in outputs.items():
            if out_dir is None:
                continue
            target = out_dir / app.environment / app.name / f"{part}.yaml"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(yaml.safe_dump_all(docs, sort_keys=False))
            self._kubeconform(target, key, part)

    def _kubeconform(self, path: Path, key: str, part: str) -> None:
        exe = self.opts.kubeconform
        if exe is None:
            return
        if shutil.which(exe) is None:
            self.add("K8S_SCHEMA_SKIPPED", "warning", key, str(path), f"kubeconform not found ({exe}); run make tools")
            return
        schema_dir = self.cfg.template_root / "schemas" / "k8s" / "openapi"
        kube_version = (self.cfg.template_root / render.KUBE_VERSION_FILE).read_text().strip()
        proc = subprocess.run(
            [exe, "-strict", "-output", "json", "-kubernetes-version", kube_version,
             "-schema-location", f"{schema_dir}/{KUBECONFORM_LOCATION}", str(path)],
            capture_output=True, text=True)
        try:
            report = json.loads(proc.stdout or "{}")
        except json.JSONDecodeError:
            self.add("K8S_SCHEMA", "error", key, str(path), f"kubeconform failed: {proc.stderr.strip()}")
            return
        for res in report.get("resources", []):
            if res.get("status") in ("statusInvalid", "statusError"):
                self.add("K8S_SCHEMA", "error", key, f"{key}/values.yaml",
                         f"{part}: {res.get('kind')}/{res.get('name')}: {res.get('msg')}")


def validate(cfg: PlatformConfig, opts: Options) -> Result:
    return Validator(cfg, opts).run()
