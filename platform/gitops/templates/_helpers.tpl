{{- define "agp.requireInputs" -}}
{{- if not .Values.site }}{{ fail "missing site values: pass the site file with -f" }}{{ end -}}
{{- if not .Values.quickstarts }}{{ fail "missing platform values: pass config/platform.yaml with -f" }}{{ end -}}
{{- end -}}

{{/* Unique Argo CD destination names across environments. */}}
{{- define "agp.destinationNames" -}}
{{- $names := list -}}
{{- range $env, $d := .Values.gitops.environments }}{{ $names = append $names $d.destinationName }}{{ end -}}
{{- $names | uniq | sortAlpha | toJson -}}
{{- end -}}

{{- define "agp.labels" -}}
app.kubernetes.io/part-of: ai-golden-paths
app.kubernetes.io/managed-by: ai-golden-paths-bootstrap
{{- end -}}

{{/*
Go-template expression (Argo CD ApplicationSet, not Helm) mapping spec.quickstart to a value
for every ENABLED Quickstart. Unknown or disabled Quickstarts map to a path that doesn't exist,
so a request that somehow skipped CI fails to render instead of deploying something else.
Usage: include "agp.quickstartMap" (list $ "chart")
*/}}
{{- define "agp.quickstartMap" -}}
{{- $root := index . 0 -}}
{{- $field := index . 1 -}}
{{- $pairs := list -}}
{{- range $name, $qs := $root.Values.quickstarts }}
{{- if $qs.enabled }}{{ $pairs = append $pairs (printf "%q %q" $name (get $qs $field)) }}{{ end }}
{{- end -}}
{{- printf "{{ get (dict %s) .spec.quickstart | default %q }}" (join " " $pairs) "invalid-quickstart-not-enabled" -}}
{{- end -}}
