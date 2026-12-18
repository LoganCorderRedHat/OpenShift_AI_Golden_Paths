#!/usr/bin/env bash
# Dry-run a Software Template against a running Developer Hub, using the
# scaffolder dry-run API. Nothing is published: actions that don't support
# dry-run are skipped by the scaffolder.
#
# Usage: dry-run.sh [--expect-error SUBSTRING] [--out FILE] TEMPLATE_YAML [VALUES_JSON]
#
#   TEMPLATE_YAML   path to template.yaml. Every other file in its directory
#                   (for example skeleton/) is sent along, so relative
#                   fetch:template URLs like ./skeleton work.
#   VALUES_JSON     optional JSON file of parameter values. Parameter
#                   defaults from the template are applied first, because the
#                   dry-run API doesn't apply form defaults.
#   --expect-error  pass only if the dry-run fails with a message containing
#                   SUBSTRING (for negative tests).
#   --out FILE      save the raw API response.
#
# Environment:
#   RHDH_URL    default http://localhost:7007
#   RHDH_TOKEN  default "development" (rhdh-local's built-in static token)
#
# Exit codes: 0 pass, 1 fail, 2 usage or connection error.
set -euo pipefail

RHDH_URL=${RHDH_URL:-http://localhost:7007}
RHDH_TOKEN=${RHDH_TOKEN:-development}

usage() { sed -n '2,24p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

expect=""
out=""
while [[ $# -gt 0 ]]; do
  case $1 in
    --expect-error) expect=$2; shift 2 ;;
    --out) out=$2; shift 2 ;;
    -h|--help) usage ;;
    -*) echo "unknown option: $1" >&2; usage ;;
    *) break ;;
  esac
done
[[ $# -ge 1 && $# -le 2 ]] || usage

tpl=$1
vals_file=${2:-}
for tool in curl jq yq base64; do
  command -v "$tool" >/dev/null || { echo "missing tool: $tool" >&2; exit 2; }
done
[[ -f $tpl ]] || { echo "no such template: $tpl" >&2; exit 2; }

tdir=$(cd "$(dirname "$tpl")" && pwd)
tname=$(basename "$tpl")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

yq -o=json "$tpl" > "$work/template.json"

# Defaults from every parameter page, then caller overrides on top.
jq '[.spec.parameters[]?.properties // {} | to_entries[]
     | select(.value.default != null) | {(.key): .value.default}] | add // {}' \
  "$work/template.json" > "$work/defaults.json"
if [[ -n $vals_file ]]; then cp "$vals_file" "$work/overrides.json"; else echo '{}' > "$work/overrides.json"; fi
jq -s '.[0] + .[1]' "$work/defaults.json" "$work/overrides.json" > "$work/values.json"

# Every file in the template directory except the template itself.
(
  cd "$tdir"
  find . -type f ! -path "./$tname" -print0 | sort -z |
    while IFS= read -r -d '' f; do
      base64 -w0 < "$f" > "$work/b64"
      jq -n --arg p "${f#./}" --rawfile c "$work/b64" '{path: $p, base64Content: $c}'
    done
) | jq -s '.' > "$work/contents.json"

jq -n --slurpfile t "$work/template.json" --slurpfile v "$work/values.json" \
      --slurpfile dc "$work/contents.json" \
  '{template: $t[0], values: $v[0], secrets: {}, directoryContents: $dc[0]}' > "$work/body.json"

if ! http=$(curl -s -o "$work/resp.json" -w '%{http_code}' -X POST \
      -H "Authorization: Bearer $RHDH_TOKEN" -H 'Content-Type: application/json' \
      --data @"$work/body.json" "$RHDH_URL/api/scaffolder/v2/dry-run"); then
  echo "cannot reach $RHDH_URL" >&2
  exit 2
fi
[[ -n $out ]] && cp "$work/resp.json" "$out"

if ! jq -e . "$work/resp.json" >/dev/null 2>&1; then
  echo "non-JSON response (HTTP $http):" >&2
  head -c 500 "$work/resp.json" >&2
  exit 2
fi

err=$(jq -r 'if .errors then ([.errors[].message] | join("; "))
             elif .error then .error.message
             else empty end' "$work/resp.json")

label="$(jq -r '.metadata.name' "$work/template.json") ($tpl)"

if [[ -n $err ]]; then
  if [[ -n $expect && $err == *"$expect"* ]]; then
    echo "PASS  $label: failed as expected: $err"
    exit 0
  fi
  echo "FAIL  $label: $err"
  exit 1
fi

if [[ -n $expect ]]; then
  echo "FAIL  $label: expected an error containing '$expect', but the dry-run succeeded"
  exit 1
fi

echo "PASS  $label"
jq -r '"  steps: " + ([.steps[]?.id] | join(", ")),
       "  files: " + ([.directoryContents[]?.path] | join(", "))' "$work/resp.json"
