#!/bin/sh
# Fixed numeric repository only. Credentials/JVM options are never echoed by this script.
set -eu
if [ "${PHASE7_NUMERIC_ENABLED:-false}" = true ]; then
  [ "${SPRING_PROFILES_ACTIVE:-}" = dev ] || { echo numeric_profile_rejected >&2; exit 70; }
  [ "${PHASE7_NUMERIC_REPOSITORY:-}" = /var/lib/phase7-jfr/repository ] || { echo numeric_repository_rejected >&2; exit 70; }
  [ "${JAVA_TOOL_OPTIONS:-}" = '-javaagent:/opt/phase7/opentelemetry-javaagent.jar -XX:FlightRecorderOptions=repository=/var/lib/phase7-jfr/repository,maxchunksize=1m' ] || { echo numeric_options_rejected >&2; exit 70; }
  [ -z "${JDK_JAVA_OPTIONS:-}${_JAVA_OPTIONS:-}" ] || { echo numeric_options_rejected >&2; exit 70; }
  [ -d /var/lib/phase7-jfr ] && [ ! -L /var/lib/phase7-jfr ] || { echo numeric_mount_rejected >&2; exit 70; }
  # Refuse leftovers. No chmod, truncate, reuse or delete of an existing directory.
  [ ! -e /var/lib/phase7-jfr/repository ] && [ ! -L /var/lib/phase7-jfr/repository ] || { echo numeric_repository_not_empty >&2; exit 70; }
  umask 077
  mkdir -m 700 /var/lib/phase7-jfr/repository
fi
exec java -jar /app/app.jar
