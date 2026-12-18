#!/usr/bin/env bash
# Install pinned validation tools into .tools/bin (gitignored). Checksums are pinned here, taken
# from each release's published checksum file, and verified before anything is unpacked.
#
#   scripts/tools/install-tools.sh            install anything missing
#   TOOLS_DIR=/path scripts/tools/install-tools.sh
#   AGP_TOOLS_ALL=1 scripts/tools/install-tools.sh   also install helm v4 and yq (CI runners)
#
# Also needed, not installed here: python3 with PyYAML and jsonschema
# (scripts/agp/requirements.txt), yamllint, git, curl. Without AGP_TOOLS_ALL, helm (v4) and
# yq (mikefarah v4) must already be on PATH.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BIN="${TOOLS_DIR:-${ROOT}/.tools/bin}"
mkdir -p "$BIN"

os="$(uname -s | tr '[:upper:]' '[:lower:]')"
arch="$(uname -m)"
case "$arch" in x86_64|amd64) arch=amd64 ;; aarch64|arm64) arch=arm64 ;; *) echo "unsupported arch $arch" >&2; exit 1 ;; esac

KUBECONFORM_VERSION=v0.8.0
GITLEAKS_VERSION=8.30.1
HELM_VERSION=v4.2.2
YQ_VERSION=v4.53.3
declare -A SHA=(
  [kubeconform-linux-amd64]=9bc2bffbf71f261128533edaf912153948b7ff238f9a531ae6d34466ec287883
  [kubeconform-linux-arm64]=1f53fc8e81258197a35e8603054162a5af1de8c5af13746c71ab680d9534ed87
  [kubeconform-darwin-arm64]=f84f4dfbebf4a6b0b230385fa065a39ea35e02608c2b50d025dcf64775a69d67
  [gitleaks-linux-amd64]=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
  [gitleaks-linux-arm64]=e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080
  [gitleaks-darwin-arm64]=b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5
  [helm-linux-amd64]=9adafecab4d406853bba163a70e9f104f47dbbf65ce24b7653bae7e36150bcb6
  [yq-linux-amd64]=b4077cab0f9ee5ce8381e602d090daa69a0afb7e57eb9a5b20e9cb416d7f6794
)

fetch() {  # name url binary-in-archive
  local name="$1" url="$2" member="$3" key="$1-${os}-${arch}"
  if [[ -x "${BIN}/${name}" ]]; then echo "ok     ${name} (already installed)"; return; fi
  local want="${SHA[$key]:-}"
  [[ -n "$want" ]] || { echo "no pinned checksum for ${key}" >&2; exit 1; }
  local tmp; tmp="$(mktemp -d)"
  curl -fsSL -o "${tmp}/archive.tar.gz" "$url"
  echo "${want}  ${tmp}/archive.tar.gz" | sha256sum -c --quiet - || { echo "checksum mismatch for ${name}" >&2; exit 1; }
  tar -xzf "${tmp}/archive.tar.gz" -C "$tmp" "$member"
  install -m 0755 "${tmp}/${member}" "${BIN}/${name}"
  rm -rf "$tmp"
  echo "ok     ${name} -> ${BIN}/${name}"
}

fetch kubeconform \
  "https://github.com/yannh/kubeconform/releases/download/${KUBECONFORM_VERSION}/kubeconform-${os}-${arch}.tar.gz" \
  kubeconform
gl_arch="$arch"; [[ "$arch" == amd64 ]] && gl_arch=x64
fetch gitleaks \
  "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_${os}_${gl_arch}.tar.gz" \
  gitleaks

if [[ "${AGP_TOOLS_ALL:-}" == "1" ]]; then
  fetch helm "https://get.helm.sh/helm-${HELM_VERSION}-${os}-${arch}.tar.gz" "${os}-${arch}/helm"
  fetch yq "https://github.com/mikefarah/yq/releases/download/${YQ_VERSION}/yq_${os}_${arch}.tar.gz" "./yq_${os}_${arch}"
fi
