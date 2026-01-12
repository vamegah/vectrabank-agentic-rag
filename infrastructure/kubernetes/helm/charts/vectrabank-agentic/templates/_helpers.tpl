{{/*
Expand the name of the chart.
*/}}
{{- define "vectrabank-agentic.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "vectrabank-agentic.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "vectrabank-agentic.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "vectrabank-agentic.labels" -}}
helm.sh/chart: {{ include "vectrabank-agentic.chart" . }}
{{ include "vectrabank-agentic.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: vectrabank
app.kubernetes.io/component: ai-agents
environment: {{ .Values.global.environment }}
region: {{ .Values.global.region }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "vectrabank-agentic.selectorLabels" -}}
app.kubernetes.io/name: {{ include "vectrabank-agentic.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "vectrabank-agentic.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "vectrabank-agentic.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Create image name
*/}}
{{- define "vectrabank-agentic.image" -}}
{{- printf "%s/%s:%s" .Values.global.image.repository .image.name .Values.global.image.tag }}
{{- end }}

{{/*
Create environment variables from config
*/}}
{{- define "vectrabank-agentic.envVars" -}}
{{- range $key, $value := . }}
- name: {{ $key }}
  value: {{ $value | quote }}
{{- end }}
{{- end }}