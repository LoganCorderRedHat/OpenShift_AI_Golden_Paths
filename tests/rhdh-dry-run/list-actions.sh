#!/usr/bin/env bash
# List the scaffolder actions registered in a running Developer Hub, and
# optionally check that every action used by templates under a directory is
# registered.
#
# Usage: list-actions.sh [--check DIR]
#
# Environment: RHDH_URL (default http://localhost:7007),
#              RHDH_TOKEN (default "development", rhdh-local's static token)
#
# Exit codes: 0 ok, 1 unregistered actions found, 2 usage or connection error.
set -euo pipefail

RHDH_URL=${RHDH_URL:-http://localhost:7007}
RHDH_TOKEN=${RHDH_TOKEN:-development}

check_dir=""
case ${1:-} in
  --check) check_dir=${2:?--check needs a directory} ;;
  "") ;;
  *) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac

registered=$(curl -sf -H "Authorization: Bearer $RHDH_TOKEN" "$RHDH_URL/api/scaffolder/v2/actions" | jq -r '.[].id' | sort) ||
  { echo "cannot list actions from $RHDH_URL" >&2; exit 2; }

if [[ -z $check_dir ]]; then
  echo "$registered"
  exit 0
fi

status=0
while IFS= read -r -d '' tpl; do
  [[ $(yq '.kind' "$tpl") == "Template" ]] || continue
  while IFS= read -r action; do
    [[ -z $action ]] && continue
    if grep -qxF "$action" <<<"$registered"; then
      echo "ok       $action  ($tpl)"
    else
      echo "MISSING  $action  ($tpl)"
      status=1
    fi
  done < <(yq -r '.spec.steps[]?.action' "$tpl" | sort -u)
done < <(find "$check_dir" -name '*.yaml' -print0)
exit $status
