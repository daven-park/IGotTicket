#!/usr/bin/env bash
# Source this only from retained GCP setup entrypoints, before any external command.
if [[ "${CLOUD_PLATFORM:-aws}" != "gcp" || "${LEGACY_GCP_EXECUTION_ENABLED:-false}" != "true" ]]; then
  printf '%s\n' 'GCP execution is retired. Current AWS entrypoint: docs/CLOUD_TRANSITION.md' >&2
  exit 2
fi
