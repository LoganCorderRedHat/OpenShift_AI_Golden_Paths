"""Load and schema-check the configuration files the validator and bootstrap use."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jsonschema
import yaml

TEMPLATE_ROOT = Path(__file__).resolve().parents[2]


class ConfigError(Exception):
    """A configuration file is missing or invalid. Always fatal."""


def load_yaml(path: Path) -> Any:
    try:
        with path.open(encoding="utf-8") as f:
            return yaml.safe_load(f)
    except FileNotFoundError as e:
        raise ConfigError(f"{path}: not found") from e
    except yaml.YAMLError as e:
        raise ConfigError(f"{path}: invalid YAML: {e}") from e


def load_schema(name: str) -> dict:
    path = TEMPLATE_ROOT / "schemas" / name
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def schema_errors(instance: Any, schema: dict) -> list[str]:
    """Human-readable schema errors, sorted by location."""
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    errors = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path)):
        where = "/".join(str(p) for p in err.absolute_path) or "(root)"
        errors.append(f"{where}: {err.message}")
    return errors


def _checked(path: Path, schema_name: str) -> Any:
    data = load_yaml(path)
    errs = schema_errors(data, load_schema(schema_name))
    if errs:
        raise ConfigError(f"{path} doesn't match schemas/{schema_name}:\n  " + "\n  ".join(errs))
    return data


@dataclass
class PlatformConfig:
    platform: dict
    sizes: list[dict]
    site: dict
    teams: dict | None
    template_root: Path

    # --- sizes -----------------------------------------------------------------------------
    def size(self, name: str) -> dict | None:
        return next((s for s in self.sizes if s["name"] == name), None)

    def size_rank(self, name: str) -> int:
        names = [s["name"] for s in self.sizes]
        return names.index(name) if name in names else -1

    # --- catalog ---------------------------------------------------------------------------
    def quickstart(self, name: str) -> dict | None:
        return self.platform["quickstarts"].get(name)

    def environment(self, name: str) -> dict:
        return self.platform["environments"][name]

    def namespace_for(self, environment: str, app: str) -> str:
        short = self.environment(environment)["shortName"]
        return f"{self.site['gitops']['namespacePrefix']}{short}-{app}"

    @property
    def label_prefix(self) -> str:
        return self.platform["labelPrefix"]

    # --- teams -----------------------------------------------------------------------------
    def group_members(self, group_ref: str) -> set[str] | None:
        if self.teams is None:
            return None
        for g in self.teams["groups"]:
            if g["ref"] == group_ref:
                return set(g["members"])
        return None

    def user_for_github_login(self, login: str) -> str | None:
        if self.teams is None:
            return None
        for u in self.teams["users"]:
            if u.get("github", "").lower() == login.lower():
                return u["ref"]
        return None

    def is_platform_admin(self, user_ref: str) -> bool:
        for group in self.site["identity"]["platformAdminGroups"]:
            members = self.group_members(group)
            if members and user_ref in members:
                return True
        return False


def load(site_path: Path, teams_path: Path | None, template_root: Path = TEMPLATE_ROOT) -> PlatformConfig:
    platform = _checked(template_root / "config" / "platform.yaml", "platform.schema.json")
    sizes = _checked(template_root / "platform" / "profiles" / "sizes.yaml", "sizes.schema.json")["sizes"]
    site = _checked(site_path, "site.schema.json")
    teams = None
    if site["identity"]["membershipSource"] == "file":
        if teams_path is None:
            raise ConfigError("identity.membershipSource is 'file' but no teams file was given")
        teams = _checked(teams_path, "teams.schema.json")

    # Cross-file consistency that JSON Schema can't express.
    size_names = {s["name"] for s in sizes}
    problems = []
    for env_name, env in platform["environments"].items():
        for s in env["allowedSizes"]:
            if s not in size_names:
                problems.append(f"environments.{env_name}.allowedSizes: unknown size {s!r}")
    for qs_name, qs in platform["quickstarts"].items():
        if qs["minimumSize"] not in size_names:
            problems.append(f"quickstarts.{qs_name}.minimumSize: unknown size {qs['minimumSize']!r}")
        if qs["enabled"]:
            for rel in (qs["chart"] + "/Chart.yaml", qs["userValuesSchema"]):
                if not (template_root / rel).is_file():
                    problems.append(f"quickstarts.{qs_name}: enabled but {rel} is missing")
    if problems:
        raise ConfigError("inconsistent configuration:\n  " + "\n  ".join(problems))
    return PlatformConfig(platform, sizes, site, teams, template_root)
