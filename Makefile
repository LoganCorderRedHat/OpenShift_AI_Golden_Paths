# AI Golden Paths: offline validation. `make validate` runs every check; nothing here touches a
# cluster or a remote repository. `make tools` installs the pinned binaries into .tools/bin once.

SHELL := /bin/bash
.SHELLFLAGS := -euo pipefail -c
.DEFAULT_GOAL := help

ROOT        := $(abspath .)
TOOLS       := $(ROOT)/.tools/bin
BUILD       := $(ROOT)/build
PYTHON      ?= python3
KUBECONFORM ?= $(if $(wildcard $(TOOLS)/kubeconform),$(TOOLS)/kubeconform,kubeconform)
GITLEAKS    ?= $(if $(wildcard $(TOOLS)/gitleaks),$(TOOLS)/gitleaks,gitleaks)
AGP         := PYTHONPATH=$(ROOT)/scripts $(PYTHON) -m agp
KUBE_VERSION := $(shell cat schemas/k8s/kube-version.txt)
SCHEMA_LOCATION := $(ROOT)/schemas/k8s/openapi/{{ if eq .Group .ResourceAPIVersion }}core{{ else }}{{ .Group }}{{ end }}/{{ .ResourceKind }}_{{ .ResourceAPIVersion }}.json
EXAMPLE_REPO := examples/deployments-repo
SITES       := $(wildcard config/sites/*.yaml)

.PHONY: help
help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-20s %s\n", $$1, $$2}'

.PHONY: tools
tools: ## Install pinned kubeconform and gitleaks into .tools/bin (checksum-verified)
	scripts/tools/install-tools.sh

.PHONY: validate
validate: lint-yaml validate-schemas check-vendor lint-helm render validate-k8s check-policy scan-secrets test test-appset ## Run every offline check
	@echo "make validate: all checks passed"

.PHONY: lint-yaml
lint-yaml: ## YAML lint (.yamllint), including the rendered deployments-repository skeleton
	yamllint -s .
	@rm -rf $(BUILD)/deployments-skeleton
	@scripts/deployments-repo/init.sh $(BUILD)/deployments-skeleton --template-repository example-org/OpenShift_AI_Golden_Paths \
	  --template-ref 0000000000000000000000000000000000000000 --platform-admins @example-org/platform-admins \
	  --production-approvers @example-org/production-approvers >/dev/null
	@# .yamllint ignores build/, so lint the rendered skeleton with an inline config.
	yamllint -s -d '{extends: default, rules: {document-start: disable, line-length: {max: 140}, truthy: {check-keys: false}, comments: {min-spaces-from-content: 1}}}' $(BUILD)/deployments-skeleton

.PHONY: validate-schemas
validate-schemas: ## Config files, JSON schemas, catalog entities and templates against their schemas
	$(AGP) schemas

.PHONY: check-vendor
check-vendor: ## Vendored upstream charts are unmodified (CHECKSUMS.sha256, offline)
	scripts/vendor/vendor-upstream.sh check

.PHONY: lint-helm
lint-helm: ## helm lint every chart we own, plus the vendored upstream charts
	helm lint --strict charts/smoke-test
	helm lint --strict platform/tenant-baseline -f config/platform.yaml -f platform/profiles/sizes.yaml
	@for site in $(SITES); do helm lint --strict platform/gitops -f config/platform.yaml -f $$site; done
	@for c in charts/vendor/*/*/; do helm lint $$c >/dev/null && echo "lint ok: $$c"; done

.PHONY: render
render: ## Render the bootstrap for each example site and the example deployments repo into build/
	@mkdir -p $(BUILD)/bootstrap
	@for site in $(SITES); do \
	  out=$(BUILD)/bootstrap/$$(basename $$site .yaml).yaml; \
	  helm template agp platform/gitops -f config/platform.yaml -f $$site > $$out; \
	  echo "rendered $$out"; done
	$(AGP) deployments --repo $(EXAMPLE_REPO) --render-dir $(BUILD)/rendered/example --no-kubeconform

.PHONY: validate-k8s
validate-k8s: render ## kubeconform (strict) on everything rendered, with schemas captured from the cluster
	$(KUBECONFORM) -strict -summary -kubernetes-version $(KUBE_VERSION) -schema-location '$(SCHEMA_LOCATION)' \
	  $(BUILD)/bootstrap $(BUILD)/rendered

.PHONY: check-policy
check-policy: ## The deployments-repo CI on the example repo, then every CI test case
	$(AGP) deployments --repo $(EXAMPLE_REPO) --render-dir $(BUILD)/rendered/example --kubeconform $(KUBECONFORM)
	KUBECONFORM=$(KUBECONFORM) PYTHONPATH=$(ROOT)/scripts $(PYTHON) -I tests/ci/run_cases.py --markdown $(BUILD)/ci-cases.md

.PHONY: scan-secrets
scan-secrets: ## gitleaks on the working tree and the git history (.gitleaks.toml)
	$(GITLEAKS) dir . --no-banner --redact --config .gitleaks.toml
	$(GITLEAKS) git . --no-banner --redact --config .gitleaks.toml

.PHONY: test
test: ## Unit tests
	PYTHONPATH=$(ROOT)/scripts $(PYTHON) -m unittest discover -s tests/unit -t . -v 2>&1 | tail -n 25

.PHONY: test-appset
test-appset: ## ApplicationSets rendered by Argo CD's own code produce exactly what CI renders (needs Go)
	$(PYTHON) -I tests/gitops/test_appset_contract.py

.PHONY: test-templates
test-templates: ## Dry-run the Developer Hub templates on a running Developer Hub (RHDH_URL) and run the output through CI
	KUBECONFORM=$(KUBECONFORM) $(PYTHON) -I tests/templates/run_template_ci.py

.PHONY: render-templates
render-templates: ## Fill in templates/ for SITE=<site file> into build/templates
	@test -n "$(SITE)" || { echo "usage: make render-templates SITE=path/to/site.yaml" >&2; exit 2; }
	$(AGP) render-templates --site $(SITE) --out $(BUILD)/templates

.PHONY: bootstrap-render
bootstrap-render: ## Print the bootstrap manifests for SITE=<site file> (an administrator applies them)
	@test -n "$(SITE)" || { echo "usage: make bootstrap-render SITE=path/to/site.yaml" >&2; exit 2; }
	@helm template agp platform/gitops -f config/platform.yaml -f $(SITE)

.PHONY: clean
clean: ## Remove build output
	rm -rf $(BUILD)
