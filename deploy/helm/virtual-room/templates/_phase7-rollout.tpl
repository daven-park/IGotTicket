{{- define "virtual-room.rolloutTarget" -}}
{{- printf "%s\n%s" (include "virtual-room.backend" .) (.Files.Get "files/phase7-request-profile.json") | sha256sum -}}
{{- end -}}
