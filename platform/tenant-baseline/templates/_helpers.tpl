{{/* Fail early on inputs that CI should already have rejected. */}}
{{- define "tb.size" -}}
{{- $want := .Values.app.size -}}
{{- $found := dict -}}
{{- range .Values.sizes }}{{ if eq .name $want }}{{ $_ := set $found "p" . }}{{ end }}{{ end -}}
{{- if not $found.p }}{{ fail (printf "unknown size profile %q" $want) }}{{ end -}}
{{- toYaml $found.p -}}
{{- end -}}

{{- define "tb.environment" -}}
{{- $env := get .Values.environments .Values.app.environment -}}
{{- if not $env }}{{ fail (printf "unknown environment %q" .Values.app.environment) }}{{ end -}}
{{- toYaml $env -}}
{{- end -}}

{{- define "tb.quickstart" -}}
{{- $qs := get .Values.quickstarts .Values.app.quickstart -}}
{{- if not $qs }}{{ fail (printf "unknown quickstart %q" .Values.app.quickstart) }}{{ end -}}
{{- toYaml $qs -}}
{{- end -}}

{{/* Catalog group reference "group:<namespace>/<name>" -> OpenShift Group "<name>". */}}
{{- define "tb.ownerGroup" -}}
{{- $parts := regexFind "^group:[a-z0-9-]+/([a-z0-9-]+)$" .Values.app.owner -}}
{{- if not $parts }}{{ fail (printf "owner %q is not a group reference" .Values.app.owner) }}{{ end -}}
{{- regexReplaceAll "^group:[a-z0-9-]+/" .Values.app.owner "" -}}
{{- end -}}

{{- define "tb.labels" -}}
app.kubernetes.io/part-of: ai-golden-paths
app.kubernetes.io/managed-by: ai-golden-paths-platform
{{ .Values.labelPrefix }}/app: {{ .Values.app.name }}
{{ .Values.labelPrefix }}/environment: {{ .Values.app.environment }}
{{- end -}}
