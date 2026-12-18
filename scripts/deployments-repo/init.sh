#!/usr/bin/env bash
# Lay out a deployments repository from platform/deployments-repo/.
#
#   scripts/deployments-repo/init.sh TARGET_DIR \
#     --template-repository OWNER/OpenShift_AI_Golden_Paths --template-ref <commit sha> \
#     --platform-admins @user-or-@org/team --production-approvers @user-or-@org/team
#
# Writes the README, CODEOWNERS, the validate workflow (pinned to --template-ref), the
# environment directories, and platform-config/README.md. It does not write site.yaml or
# teams.yaml: copy config/sites/example-connected.yaml and
# examples/deployments-repo/platform-config/teams.yaml and fill them in.
# Existing files are left alone unless --force is given.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SKEL="${ROOT}/platform/deployments-repo"

target="${1:-}"; shift || true
repo="" ref="" admins="" approvers="" force=false
while [[ $# -gt 0 ]]; do
  case "$1" in
    --template-repository) repo="$2"; shift 2 ;;
    --template-ref) ref="$2"; shift 2 ;;
    --platform-admins) admins="$2"; shift 2 ;;
    --production-approvers) approvers="$2"; shift 2 ;;
    --force) force=true; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
[[ -n "$target" && -n "$repo" && -n "$ref" && -n "$admins" && -n "$approvers" ]] || {
  sed -n '2,12p' "$0" >&2; exit 2; }
[[ "$ref" =~ ^[0-9a-f]{40}$ ]] || { echo "--template-ref must be a full commit SHA" >&2; exit 2; }

mkdir -p "$target"
while IFS= read -r -d '' src; do
  rel="${src#"$SKEL"/}"
  dest="${target}/${rel}"
  if [[ -e "$dest" && "$force" != true ]]; then echo "keep   ${rel}"; continue; fi
  mkdir -p "$(dirname "$dest")"
  sed -e "s|@@TEMPLATE_REPOSITORY@@|${repo}|g" -e "s|@@TEMPLATE_REF@@|${ref}|g" \
      -e "s|@@PLATFORM_ADMINS@@|${admins}|g" -e "s|@@PRODUCTION_APPROVERS@@|${approvers}|g" "$src" > "$dest"
  echo "write  ${rel}"
done < <(find "$SKEL" -type f -print0 | sort -z)
for env in sandbox development production; do
  mkdir -p "${target}/${env}"
  [[ -n "$(ls -A "${target}/${env}")" ]] || : > "${target}/${env}/.gitkeep"
done
echo "Next: add platform-config/site.yaml and platform-config/teams.yaml."
