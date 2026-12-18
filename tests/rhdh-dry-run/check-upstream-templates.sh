#!/usr/bin/env bash
# Regression check for the upstream redhat-developer/aiquickstarttemplates
# templates at the pinned commit. On RHDH 2.1.0 they fail before running any
# step, because their file-generation steps pass a `content:` input to
# fetch:template, which requires `url` and has no `content` input.
#
# If this check starts failing, upstream behavior changed: re-run the analysis
# in docs/upstream-analysis.md before relying on the old conclusion.
#
# Usage: check-upstream-templates.sh
set -euo pipefail

PIN=3a9c289fab44f18a671f2e251517e33123a5a314
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git clone -q https://github.com/redhat-developer/aiquickstarttemplates "$work/repo"
git -C "$work/repo" checkout -q "$PIN"

status=0
for name in llm-cpu-serving enterprise-rag-chatbot ai-virtual-agent; do
  "$here/dry-run.sh" --expect-error 'requires property "url"' \
    "$work/repo/templates/$name/template.yaml" "$here/cases/upstream/$name.values.json" || status=1
done
exit $status
