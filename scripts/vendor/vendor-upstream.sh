#!/usr/bin/env bash
# Vendor pinned upstream Helm charts into charts/vendor/<name>/<version>/ (decision 7).
#
#   vendor-upstream.sh fetch [NAME...]   Re-vendor from upstream (needs network). Default: all.
#   vendor-upstream.sh check [NAME...]   Offline integrity check of the committed copies.
#
# fetch:
#   1. Clones the upstream repository and checks out the pinned commit. If a tag is pinned,
#      verifies that the tag points at that commit.
#   2. Copies the chart directory and the upstream LICENSE, unchanged.
#   3. If the chart has a Chart.lock, pulls the subchart archives with `helm dependency build`
#      using an isolated Helm config, then verifies each archive's sha256 against the
#      repository index.
#   4. Writes UPSTREAM.yaml (provenance) and CHECKSUMS.sha256 (every vendored file).
# No upstream code is executed: only git, helm (reading Chart.yaml/Chart.lock), and file copies.
#
# check: verifies CHECKSUMS.sha256 and that no unlisted files were added.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SOURCES="${ROOT}/charts/vendor/sources.yaml"
VENDOR_DIR="${ROOT}/charts/vendor"

die() { echo "ERROR: $*" >&2; exit 1; }
need() { command -v "$1" >/dev/null || die "$1 is required"; }

need yq
need sha256sum

mode="${1:-}"; shift || true
[[ "$mode" == "fetch" || "$mode" == "check" ]] || die "usage: $0 fetch|check [NAME...]"

names=("$@")
if [[ ${#names[@]} -eq 0 ]]; then
  mapfile -t names < <(yq -r '.upstreams[].name' "$SOURCES")
fi

field() { yq -r ".upstreams[] | select(.name == \"$1\") | .$2" "$SOURCES"; }

write_checksums() {
  local dir="$1"
  (cd "$dir" && find . -type f ! -name CHECKSUMS.sha256 -print0 | LC_ALL=C sort -z \
    | xargs -0 sha256sum > CHECKSUMS.sha256)
}

check_one() {
  local name="$1" version dir
  version="$(field "$name" version)"
  [[ "$version" != "null" ]] || die "unknown upstream: $name"
  dir="${VENDOR_DIR}/${name}/${version}"
  [[ -f "${dir}/CHECKSUMS.sha256" ]] || die "${name}: ${dir}/CHECKSUMS.sha256 missing (run fetch)"
  (cd "$dir" && sha256sum --quiet -c CHECKSUMS.sha256) || die "${name}: vendored files were modified"
  local listed actual
  listed="$(cd "$dir" && awk '{print $2}' CHECKSUMS.sha256 | LC_ALL=C sort)"
  actual="$(cd "$dir" && find . -type f ! -name CHECKSUMS.sha256 | LC_ALL=C sort)"
  [[ "$listed" == "$actual" ]] || die "${name}: files added or removed since vendoring:
$(diff <(echo "$listed") <(echo "$actual") || true)"
  local commit
  commit="$(yq -r '.commit' "${dir}/UPSTREAM.yaml")"
  [[ "$commit" == "$(field "$name" commit)" ]] || die "${name}: UPSTREAM.yaml commit ${commit} != sources.yaml pin"
  echo "OK    ${name} ${version} (${commit:0:12})"
}

fetch_one() {
  local name="$1"
  local version repo commit tag chart_path license_file license_spdx
  version="$(field "$name" version)"
  [[ "$version" != "null" ]] || die "unknown upstream: $name"
  repo="$(field "$name" repo)"
  commit="$(field "$name" commit)"
  tag="$(field "$name" tag)"
  chart_path="$(field "$name" chartPath)"
  license_file="$(field "$name" license.file)"
  license_spdx="$(field "$name" license.spdx)"

  need git
  need helm
  need curl

  local work; work="$(mktemp -d)"
  trap 'rm -rf "$work"' RETURN

  echo "FETCH ${name}: ${repo} @ ${commit}"
  git -c advice.detachedHead=false clone --quiet --filter=blob:none --no-checkout "$repo" "${work}/src"
  git -C "${work}/src" -c advice.detachedHead=false checkout --quiet "$commit"
  [[ "$(git -C "${work}/src" rev-parse HEAD)" == "$commit" ]] || die "${name}: checkout mismatch"
  if [[ -n "$tag" ]]; then
    local tag_commit
    tag_commit="$(git -C "${work}/src" rev-parse "refs/tags/${tag}^{commit}")" \
      || die "${name}: tag ${tag} not found"
    [[ "$tag_commit" == "$commit" ]] || die "${name}: tag ${tag} points at ${tag_commit}, not ${commit}"
  fi
  [[ -f "${work}/src/${chart_path}/Chart.yaml" ]] || die "${name}: no Chart.yaml at ${chart_path}"

  local dest="${VENDOR_DIR}/${name}/${version}"
  rm -rf "$dest"
  mkdir -p "$dest"
  cp -a "${work}/src/${chart_path}/." "$dest/"
  cp "${work}/src/${license_file}" "${dest}/LICENSE.upstream"
  # Upstream .gitignore files (RAG's ignores charts/) would hide vendored subchart archives
  # from git. Rename them; the content is unchanged and Helm ignores the renamed file.
  local renamed="[]" gi
  while IFS= read -r -d '' gi; do
    mv "$gi" "${gi}.upstream"
    renamed="$(yq -n -o=json "${renamed} + [\"${gi#"$dest"/}\"]")"
  done < <(find "$dest" -name .gitignore -print0)

  local subcharts_yaml="[]"
  if [[ -f "${dest}/Chart.lock" ]]; then
    export HELM_CONFIG_HOME="${work}/helm/config" HELM_CACHE_HOME="${work}/helm/cache" \
      HELM_DATA_HOME="${work}/helm/data"
    local i=0 url
    while IFS= read -r url; do
      i=$((i + 1))
      helm repo add "vendor${i}" "$url" >/dev/null
      curl -fsSL "${url%/}/index.yaml" -o "${work}/index${i}.yaml"
    done < <(yq -r '.dependencies[].repository' "${dest}/Chart.lock" | sort -u)
    (cd "$dest" && helm dependency build . >/dev/null) || die "${name}: helm dependency build failed"

    # Verify every archive against the repository index digest.
    local dep_name dep_version dep_repo archive actual expected idx
    while IFS=$'\t' read -r dep_name dep_version dep_repo; do
      archive="${dest}/charts/${dep_name}-${dep_version}.tgz"
      [[ -f "$archive" ]] || die "${name}: missing ${archive}"
      actual="$(sha256sum "$archive" | awk '{print $1}')"
      expected=""
      for idx in "${work}"/index*.yaml; do
        expected="$(yq -r ".entries[\"${dep_name}\"][] | select(.version == \"${dep_version}\") | .digest" "$idx" 2>/dev/null | head -1)"
        [[ -n "$expected" && "$expected" != "null" ]] && break
      done
      [[ "$actual" == "$expected" ]] \
        || die "${name}: ${dep_name}-${dep_version}.tgz sha256 ${actual} != index digest ${expected:-<none>}"
      subcharts_yaml="$(yq -n -o=json "${subcharts_yaml} + [{\"name\": \"${dep_name}\", \"version\": \"${dep_version}\", \"repository\": \"${dep_repo}\", \"sha256\": \"${actual}\"}]")"
    done < <(yq -r '.dependencies[] | [.name, .version, .repository] | @tsv' "${dest}/Chart.lock")
  fi

  NAME="$name" VERSION="$version" REPO="$repo" COMMIT="$commit" TAG="$tag" CHART_PATH="$chart_path" \
  SPDX="$license_spdx" LICENSE_FILE="$license_file" SUBCHARTS="$subcharts_yaml" RENAMED="$renamed" \
    yq -n '
      .name = strenv(NAME) |
      .version = strenv(VERSION) |
      .repository = strenv(REPO) |
      .commit = strenv(COMMIT) |
      .tag = strenv(TAG) |
      .chartPath = strenv(CHART_PATH) |
      .license.spdx = strenv(SPDX) |
      .license.upstreamFile = strenv(LICENSE_FILE) |
      .license.vendoredAs = "LICENSE.upstream" |
      .subcharts = (strenv(SUBCHARTS) | from_json) |
      .renamedAtVendoring = (strenv(RENAMED) | from_json | map(. + " -> " + . + ".upstream")) |
      .localModifications = "none: file contents are pristine; patches live in the wrapper charts" |
      ... style=""
    ' > "${dest}/UPSTREAM.yaml"
  write_checksums "$dest"
  echo "OK    ${name} ${version} -> ${dest#"$ROOT"/}"
}

rc=0
for n in "${names[@]}"; do
  if [[ "$mode" == "fetch" ]]; then fetch_one "$n"; else check_one "$n" || rc=1; fi
done
exit $rc
