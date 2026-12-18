"""Render Developer Hub templates for one site (python3 -m agp render-templates).

Templates in templates/ carry @@TOKENS@@ for values that differ per installation, so no
environment-specific value is committed in them (spec WP1). This fills them in from the site file
and config/platform.yaml.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from urllib.parse import urlparse

from .config import TEMPLATE_ROOT, ConfigError, _checked

TOKEN = re.compile(r"@@([A-Z_]+)@@")


def tokens(site_path: Path) -> dict[str, str]:
    site = _checked(site_path, "site.schema.json")
    platform = _checked(TEMPLATE_ROOT / "config" / "platform.yaml", "platform.schema.json")
    repo = urlparse(site["git"]["deploymentsRepo"]["url"])
    parts = repo.path.strip("/").removesuffix(".git").split("/")
    if len(parts) != 2:
        raise ConfigError(f"git.deploymentsRepo.url: expected https://<host>/<owner>/<repo>, got {repo.geturl()}")
    envs = platform["environments"]
    return {
        "GIT_HOST": repo.netloc,
        "DEPLOYMENTS_OWNER": parts[0],
        "DEPLOYMENTS_REPO": parts[1],
        "DEPLOYMENTS_BRANCH": site["git"]["deploymentsRepo"]["revision"],
        "NAMESPACE_PREFIX": site["gitops"]["namespacePrefix"],
        "APPS_DOMAIN": site["cluster"]["appsDomain"],
        "SHORT_SANDBOX": envs["sandbox"]["shortName"],
        "SHORT_DEVELOPMENT": envs["development"]["shortName"],
        "SHORT_PRODUCTION": envs["production"]["shortName"],
        # Branch of the deployments repository Developer Hub reads templates and the demo org from.
        "CATALOG_BRANCH": "devhub-catalog",
    }


def render(site_path: Path, out: Path, src: Path | None = None) -> list[Path]:
    values = tokens(site_path)
    src_root = src.resolve() if src else TEMPLATE_ROOT / "templates"
    if out.exists():
        shutil.rmtree(out)
    written = []
    for path in sorted(src_root.rglob("*")):
        if path.is_dir() or path.name == "README.md":
            continue
        dest = out / path.relative_to(src_root)
        dest.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text()
        unknown = set(TOKEN.findall(text)) - set(values)
        if unknown:
            raise ConfigError(f"{path}: unknown tokens {sorted(unknown)}")
        dest.write_text(TOKEN.sub(lambda m: values[m.group(1)], text))
        written.append(dest)
    return written
