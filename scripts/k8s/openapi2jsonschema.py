"""Generate standalone, strict JSON schemas for kubeconform from a cluster's /openapi/v2 document.

    python3 -I scripts/k8s/openapi2jsonschema.py OPENAPI_V2_JSON OUT_DIR KINDS_FILE

Only the kinds listed in KINDS_FILE (group/version/Kind) are written, as
OUT_DIR/<group or "core">/<kind lowercased>_<version>.json, which matches the kubeconform
schema location used by scripts/agp/checks.py. For core kinds kubeconform sets
.Group to the version ("v1"), hence the comparison:

    {{ if eq .Group .ResourceAPIVersion }}core{{ else }}{{ .Group }}{{ end }}/{{ .ResourceKind }}_{{ .ResourceAPIVersion }}.json

Schemas are "strict": objects with declared properties reject unknown fields, unless the API
marks them x-kubernetes-preserve-unknown-fields. Typed fields also accept null, because Helm
renders empty values as null and the API server accepts them.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

MAX_DEPTH = 40


def load_kinds(path: Path) -> set[tuple[str, str, str]]:
    kinds = set()
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        group, version, kind = line.split("/")
        kinds.add((group, version, kind))
    return kinds


def convert(node, defs: dict, stack: tuple[str, ...] = ()):  # noqa: C901 - straightforward walk
    if isinstance(node, list):
        return [convert(n, defs, stack) for n in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        name = node["$ref"].split("/")[-1]
        if name in stack or len(stack) > MAX_DEPTH:
            return {}  # recursive type (e.g. JSONSchemaProps): accept anything below this point
        return convert(defs[name], defs, stack + (name,))

    out = {}
    for key, value in node.items():
        if key in ("description", "x-kubernetes-group-version-kind", "x-kubernetes-list-map-keys",
                   "x-kubernetes-list-type", "x-kubernetes-map-type", "x-kubernetes-patch-merge-key",
                   "x-kubernetes-patch-strategy", "x-kubernetes-unions", "x-kubernetes-validations"):
            continue
        if key in ("properties", "patternProperties"):
            out[key] = {k: convert(v, defs, stack) for k, v in value.items()}
        elif key in ("items", "additionalProperties", "allOf", "anyOf", "oneOf", "not"):
            out[key] = convert(value, defs, stack)
        else:
            out[key] = value

    if out.get("format") == "int-or-string" or node.get("x-kubernetes-int-or-string"):
        out.pop("type", None)
        out.pop("format", None)
        out["oneOf"] = [{"type": "string"}, {"type": "integer"}]
    if node.get("x-kubernetes-preserve-unknown-fields"):
        out.pop("additionalProperties", None)
    elif "properties" in out and "additionalProperties" not in out:
        out["additionalProperties"] = False
    if isinstance(out.get("type"), str):
        out["type"] = [out["type"], "null"]
    return out


def main() -> int:
    openapi_path, out_dir, kinds_path = map(Path, sys.argv[1:4])
    doc = json.loads(openapi_path.read_text())
    defs = doc["definitions"]
    wanted = load_kinds(kinds_path)
    found = set()
    for name, definition in defs.items():
        for gvk in definition.get("x-kubernetes-group-version-kind", []):
            key = (gvk.get("group", ""), gvk["version"], gvk["kind"])
            if key not in wanted:
                continue
            schema = convert(definition, defs, (name,))
            props = schema.setdefault("properties", {})
            api_version = f"{key[0]}/{key[1]}" if key[0] else key[1]
            props["apiVersion"] = {"enum": [api_version]}
            props["kind"] = {"enum": [key[2]]}
            schema["$schema"] = "http://json-schema.org/draft-07/schema#"
            target = out_dir / (key[0] or "core") / f"{key[2].lower()}_{key[1]}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(schema, separators=(",", ":"), sort_keys=True) + "\n")
            found.add(key)
    missing = wanted - found
    for g, v, k in sorted(missing):
        print(f"WARNING: {g or 'core'}/{v}/{k} is not in the cluster's OpenAPI document", file=sys.stderr)
    print(f"wrote {len(found)} schemas to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
