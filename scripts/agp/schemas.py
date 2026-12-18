"""Offline schema validation of the template repository (make validate-schemas)."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import yaml
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7

from .config import ConfigError, TEMPLATE_ROOT, load

BACKSTAGE = TEMPLATE_ROOT / "schemas" / "backstage" / "v1.54.0"
KIND_SCHEMAS = {
    ("backstage.io/v1alpha1", "Component"): "Component.v1alpha1.schema.json",
    ("backstage.io/v1alpha1", "Location"): "Location.v1alpha1.schema.json",
    ("scaffolder.backstage.io/v1beta3", "Template"): "Template.v1beta3.schema.json",
}


def _backstage_registry() -> Registry:
    registry = Registry()
    for f in BACKSTAGE.glob("*.schema.json"):
        doc = json.loads(f.read_text())
        registry = registry.with_resource(doc["$id"], Resource.from_contents(doc, default_specification=DRAFT7))
    return registry


def check_entities(paths: list[Path]) -> list[str]:
    registry = _backstage_registry()
    envelope = json.loads((BACKSTAGE / "Entity.schema.json").read_text())
    problems = []
    for path in paths:
        for i, doc in enumerate(d for d in yaml.safe_load_all(path.read_text()) if d):
            where = f"{path.relative_to(TEMPLATE_ROOT)}[{i}]"
            key = (doc.get("apiVersion"), doc.get("kind"))
            schemas = [envelope]
            if key in KIND_SCHEMAS:
                schemas.append(json.loads((BACKSTAGE / KIND_SCHEMAS[key]).read_text()))
            else:
                problems.append(f"{where}: no vendored schema for {key[0]} {key[1]}")
            for schema in schemas:
                v = jsonschema.Draft7Validator(schema, registry=registry)
                for err in v.iter_errors(doc):
                    loc = "/".join(str(p) for p in err.absolute_path) or "(root)"
                    problems.append(f"{where} {loc}: {err.message}")
    return problems


def check_json_schemas() -> list[str]:
    problems = []
    for f in sorted(TEMPLATE_ROOT.glob("schemas/**/*.json")):
        if "k8s/openapi" in f.as_posix():
            continue
        try:
            doc = json.loads(f.read_text())
        except json.JSONDecodeError as e:
            problems.append(f"{f.relative_to(TEMPLATE_ROOT)}: invalid JSON: {e}")
            continue
        cls = jsonschema.validators.validator_for(doc, default=jsonschema.Draft202012Validator)
        try:
            cls.check_schema(doc)
        except jsonschema.SchemaError as e:
            problems.append(f"{f.relative_to(TEMPLATE_ROOT)}: not a valid JSON Schema: {e.message}")
    for f in sorted(TEMPLATE_ROOT.glob("charts/*/values.schema.json")) + sorted(TEMPLATE_ROOT.glob("tests/ci/fixtures/*.schema.json")):
        doc = json.loads(f.read_text())
        jsonschema.validators.validator_for(doc).check_schema(doc)
    return problems


def run() -> int:
    problems: list[str] = []
    checked = []
    # Platform defaults, sizes, both example sites, and the example teams file (with cross-file rules).
    for site in sorted((TEMPLATE_ROOT / "config" / "sites").glob("*.yaml")):
        try:
            load(site, TEMPLATE_ROOT / "examples" / "deployments-repo" / "platform-config" / "teams.yaml")
            checked.append(str(site.relative_to(TEMPLATE_ROOT)))
        except ConfigError as e:
            problems.append(str(e))
    checked += ["config/platform.yaml", "platform/profiles/sizes.yaml", "examples/.../teams.yaml"]
    problems += check_json_schemas()
    checked.append("schemas/**/*.json (meta-schema)")
    entity_files = [TEMPLATE_ROOT / "catalog-info.yaml"]
    entity_files += sorted(TEMPLATE_ROOT.glob("examples/deployments-repo/*/*/catalog-info.yaml"))
    entity_files += sorted(TEMPLATE_ROOT.glob("templates/*/template.yaml"))
    problems += check_entities(entity_files)
    checked += [str(p.relative_to(TEMPLATE_ROOT)) for p in entity_files]
    for c in checked:
        print(f"checked  {c}")
    for p in problems:
        print(f"ERROR    {p}")
    print("RESULT: " + ("PASS" if not problems else "FAIL"))
    return 1 if problems else 0
