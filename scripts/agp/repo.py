"""Read a deployments repository: the application tree at HEAD, the base revision, and the diff."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ENVIRONMENTS = ("sandbox", "development", "production")
APP_FILES = {"request.yaml", "values.yaml", "catalog-info.yaml"}
REQUIRED_APP_FILES = {"request.yaml", "values.yaml", "catalog-info.yaml"}


@dataclass
class AppDir:
    environment: str
    name: str
    files: dict[str, str] = field(default_factory=dict)   # filename -> text

    @property
    def key(self) -> str:
        return f"{self.environment}/{self.name}"

    def yaml(self, filename: str) -> tuple[Any, str | None]:
        """(parsed document, error message)."""
        text = self.files.get(filename)
        if text is None:
            return None, f"{filename} is missing"
        try:
            docs = list(yaml.safe_load_all(text))
        except yaml.YAMLError as e:
            return None, f"{filename}: invalid YAML: {e}"
        docs = [d for d in docs if d is not None]
        if len(docs) != 1:
            return None, f"{filename}: expected exactly one YAML document, found {len(docs)}"
        return docs[0], None


@dataclass
class Tree:
    apps: dict[str, AppDir]          # "env/name" -> AppDir
    stray: list[str]                 # paths under an environment directory that aren't app files


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


def read_worktree(repo: Path) -> Tree:
    apps: dict[str, AppDir] = {}
    stray: list[str] = []
    for env in ENVIRONMENTS:
        env_dir = repo / env
        if not env_dir.is_dir():
            continue
        for entry in sorted(env_dir.iterdir()):
            rel = f"{env}/{entry.name}"
            if entry.name in (".gitkeep", "README.md"):
                continue
            if not entry.is_dir():
                stray.append(rel)
                continue
            if not any(f.is_file() for f in entry.rglob("*")):
                continue  # git can't hold empty directories; a removed app leaves none in CI
            app = AppDir(env, entry.name)
            for f in sorted(entry.rglob("*")):
                if f.is_dir():
                    continue
                frel = f.relative_to(entry).as_posix()
                if frel in APP_FILES:
                    app.files[frel] = f.read_text(encoding="utf-8")
                else:
                    stray.append(f"{rel}/{frel}")
            apps[app.key] = app
    return Tree(apps, stray)


def read_revision(repo: Path, rev: str) -> Tree:
    apps: dict[str, AppDir] = {}
    stray: list[str] = []
    listing = _git(repo, "ls-tree", "-r", "--name-only", rev).splitlines()
    for path in listing:
        parts = path.split("/")
        if parts[0] not in ENVIRONMENTS or len(parts) < 2:
            continue
        if len(parts) == 2:
            if parts[1] not in (".gitkeep", "README.md"):
                stray.append(path)
            continue
        key = f"{parts[0]}/{parts[1]}"
        app = apps.setdefault(key, AppDir(parts[0], parts[1]))
        frel = "/".join(parts[2:])
        if frel in APP_FILES:
            app.files[frel] = _git(repo, "show", f"{rev}:{path}")
        else:
            stray.append(path)
    return Tree(apps, stray)


def changed_paths(repo: Path, base: str, head: str = "HEAD") -> list[str]:
    """Paths changed between the merge base of base..head and head."""
    merge_base = _git(repo, "merge-base", base, head).strip()
    out = _git(repo, "diff", "--name-only", "--no-renames", merge_base, head)
    return [p for p in out.splitlines() if p]


def touched_apps(paths: list[str]) -> dict[str, set[str]]:
    """'env/name' -> set of changed filenames inside that application directory."""
    result: dict[str, set[str]] = {}
    for p in paths:
        parts = p.split("/")
        if parts[0] in ENVIRONMENTS and len(parts) >= 3:
            result.setdefault(f"{parts[0]}/{parts[1]}", set()).add("/".join(parts[2:]))
    return result
