{{- define "smoke-test.labels" -}}
app.kubernetes.io/name: smoke-test
app.kubernetes.io/instance: {{ .Values.agp.appName }}
app.kubernetes.io/part-of: ai-golden-paths
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{ .Values.agp.labelPrefix }}/app: {{ .Values.agp.appName }}
{{ .Values.agp.labelPrefix }}/environment: {{ .Values.agp.environment }}
{{- end -}}

{{- define "smoke-test.selector" -}}
app.kubernetes.io/name: smoke-test
app.kubernetes.io/instance: {{ .Values.agp.appName }}
{{- end -}}
