#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/require-legacy-gcp.sh"

usage() {
  cat <<'USAGE'
Usage:
  GCP_PROJECT_ID=... \
  GITHUB_REPOSITORY=owner/repo \
  DEV_VM_NAME=ticketing-vm-baseline-app \
  DEV_VM_ZONE=asia-northeast3-a \
  DEV_VM_IP=x.x.x.x \
  scripts/ci/setup-gcp-mvp-ci.sh

Optional env:
  GAR_LOCATION=asia-northeast3
  GAR_REPOSITORY=virtual-room
  WIF_POOL_ID=github-actions-pool
  WIF_PROVIDER_ID=github-actions-provider
  SERVICE_ACCOUNT_ID=github-actions-virtual-room
  PROD_VITE_API_BASE_URL=
  DEV_POSTGRES_PASSWORD_SECRET_ID=dev-postgres-password
  DEV_REDIS_PASSWORD_SECRET_ID=dev-redis-password
  DEV_JWT_SECRET_SECRET_ID=dev-jwt-secret
  PROD_VM_NAME=
  PROD_VM_ZONE=
  PROD_VM_IP=
  PROD_POSTGRES_PASSWORD_SECRET_ID=prod-postgres-password
  PROD_REDIS_PASSWORD_SECRET_ID=prod-redis-password
  PROD_JWT_SECRET_SECRET_ID=prod-jwt-secret

This script prepares non-secret GCP resources for GitHub Actions MVP deploy:
  - enables required GCP APIs
  - creates Artifact Registry Docker repository when missing
  - creates GitHub Actions service account when missing
  - grants required IAM roles
  - creates Workload Identity Federation pool/provider when missing
  - grants repository-scoped workloadIdentityUser binding
  - grants Secret Manager read access to the GitHub Actions service account
  - writes generated GitHub repository variables to .omx/generated/github-actions-vars.env

It does not create Secret Manager secret values. You still need to create/update:
  dev-postgres-password
  dev-redis-password
  dev-jwt-secret
  prod-postgres-password  # only when production VM deploy is enabled
  prod-redis-password     # only when production VM deploy is enabled
  prod-jwt-secret         # only when production VM deploy is enabled
USAGE
}

if [ "${1:-}" = "--help" ]; then
  usage
  exit 0
fi

required() {
  local name="$1"
  if [ -z "${!name:-}" ]; then
    echo "[error] missing required env: $name" >&2
    usage >&2
    exit 1
  fi
}

required GCP_PROJECT_ID
required GITHUB_REPOSITORY
required DEV_VM_NAME
required DEV_VM_ZONE
required DEV_VM_IP

if [[ "${GITHUB_REPOSITORY}" == http://* || "${GITHUB_REPOSITORY}" == https://* || "${GITHUB_REPOSITORY}" == *.git ]]; then
  echo "[error] GITHUB_REPOSITORY must be owner/repo, not a URL: ${GITHUB_REPOSITORY}" >&2
  exit 1
fi

GAR_LOCATION="${GAR_LOCATION:-asia-northeast3}"
GAR_REPOSITORY="${GAR_REPOSITORY:-virtual-room}"
WIF_POOL_ID="${WIF_POOL_ID:-github-actions-pool}"
WIF_PROVIDER_ID="${WIF_PROVIDER_ID:-github-actions-provider}"
SERVICE_ACCOUNT_ID="${SERVICE_ACCOUNT_ID:-github-actions-virtual-room}"
SERVICE_ACCOUNT_EMAIL="${SERVICE_ACCOUNT_ID}@${GCP_PROJECT_ID}.iam.gserviceaccount.com"
DEV_POSTGRES_PASSWORD_SECRET_ID="${DEV_POSTGRES_PASSWORD_SECRET_ID:-dev-postgres-password}"
DEV_REDIS_PASSWORD_SECRET_ID="${DEV_REDIS_PASSWORD_SECRET_ID:-dev-redis-password}"
DEV_JWT_SECRET_SECRET_ID="${DEV_JWT_SECRET_SECRET_ID:-dev-jwt-secret}"
DEV_CORS_ALLOWED_ORIGINS="http://${DEV_VM_IP}:5173"
DEV_VITE_API_BASE_URL="http://${DEV_VM_IP}:8080"
PROD_VM_NAME="${PROD_VM_NAME:-}"
PROD_VM_ZONE="${PROD_VM_ZONE:-}"
PROD_VM_IP="${PROD_VM_IP:-}"
PROD_CORS_ALLOWED_ORIGINS="${PROD_CORS_ALLOWED_ORIGINS:-}"
if [ -z "$PROD_CORS_ALLOWED_ORIGINS" ] && [ -n "$PROD_VM_IP" ]; then
  PROD_CORS_ALLOWED_ORIGINS="http://${PROD_VM_IP}:5173"
fi
PROD_VITE_API_BASE_URL="${PROD_VITE_API_BASE_URL:-}"
if [ -z "$PROD_VITE_API_BASE_URL" ] && [ -n "$PROD_VM_IP" ]; then
  PROD_VITE_API_BASE_URL="http://${PROD_VM_IP}:8080"
fi
PROD_POSTGRES_PASSWORD_SECRET_ID="${PROD_POSTGRES_PASSWORD_SECRET_ID:-prod-postgres-password}"
PROD_REDIS_PASSWORD_SECRET_ID="${PROD_REDIS_PASSWORD_SECRET_ID:-prod-redis-password}"
PROD_JWT_SECRET_SECRET_ID="${PROD_JWT_SECRET_SECRET_ID:-prod-jwt-secret}"

command -v gcloud >/dev/null 2>&1 || { echo "[error] gcloud CLI is required" >&2; exit 1; }

echo "[setup] project=${GCP_PROJECT_ID} repo=${GITHUB_REPOSITORY}"
gcloud config set project "${GCP_PROJECT_ID}" >/dev/null

PROJECT_NUMBER="$(gcloud projects describe "${GCP_PROJECT_ID}" --format='value(projectNumber)')"
WIF_PROVIDER_RESOURCE="projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${WIF_POOL_ID}/providers/${WIF_PROVIDER_ID}"

APIS=(
  artifactregistry.googleapis.com
  compute.googleapis.com
  iam.googleapis.com
  iamcredentials.googleapis.com
  secretmanager.googleapis.com
  sts.googleapis.com
)

echo "[setup] enabling APIs"
for api in "${APIS[@]}"; do
  gcloud services enable "$api" --project "${GCP_PROJECT_ID}"
done

if gcloud artifacts repositories describe "${GAR_REPOSITORY}" --location "${GAR_LOCATION}" --project "${GCP_PROJECT_ID}" >/dev/null 2>&1; then
  echo "[setup] Artifact Registry exists: ${GAR_LOCATION}/${GAR_REPOSITORY}"
else
  echo "[setup] creating Artifact Registry: ${GAR_LOCATION}/${GAR_REPOSITORY}"
  gcloud artifacts repositories create "${GAR_REPOSITORY}" \
    --repository-format=docker \
    --location "${GAR_LOCATION}" \
    --description "Virtual Room MVP Docker images" \
    --project "${GCP_PROJECT_ID}"
fi

if gcloud iam service-accounts describe "${SERVICE_ACCOUNT_EMAIL}" --project "${GCP_PROJECT_ID}" >/dev/null 2>&1; then
  echo "[setup] service account exists: ${SERVICE_ACCOUNT_EMAIL}"
else
  echo "[setup] creating service account: ${SERVICE_ACCOUNT_EMAIL}"
  gcloud iam service-accounts create "${SERVICE_ACCOUNT_ID}" \
    --display-name "GitHub Actions Virtual Room" \
    --project "${GCP_PROJECT_ID}"
fi

ROLES=(
  roles/artifactregistry.writer
  roles/compute.instanceAdmin.v1
  roles/iam.serviceAccountUser
  roles/secretmanager.secretAccessor
)

echo "[setup] granting project IAM roles to ${SERVICE_ACCOUNT_EMAIL}"
for role in "${ROLES[@]}"; do
  gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
    --member "serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role "$role" \
    --condition=None >/dev/null
done

if gcloud iam workload-identity-pools describe "${WIF_POOL_ID}" --location global --project "${GCP_PROJECT_ID}" >/dev/null 2>&1; then
  echo "[setup] Workload Identity Pool exists: ${WIF_POOL_ID}"
else
  echo "[setup] creating Workload Identity Pool: ${WIF_POOL_ID}"
  gcloud iam workload-identity-pools create "${WIF_POOL_ID}" \
    --location global \
    --display-name "GitHub Actions Pool" \
    --project "${GCP_PROJECT_ID}"
fi

if gcloud iam workload-identity-pools providers describe "${WIF_PROVIDER_ID}" --workload-identity-pool "${WIF_POOL_ID}" --location global --project "${GCP_PROJECT_ID}" >/dev/null 2>&1; then
  echo "[setup] Workload Identity Provider exists: ${WIF_PROVIDER_ID}"
else
  echo "[setup] creating Workload Identity Provider: ${WIF_PROVIDER_ID}"
  gcloud iam workload-identity-pools providers create-oidc "${WIF_PROVIDER_ID}" \
    --workload-identity-pool "${WIF_POOL_ID}" \
    --location global \
    --issuer-uri "https://token.actions.githubusercontent.com" \
    --attribute-mapping "google.subject=assertion.sub,attribute.actor=assertion.actor,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
    --attribute-condition "assertion.repository=='${GITHUB_REPOSITORY}'" \
    --display-name "GitHub Actions Provider" \
    --project "${GCP_PROJECT_ID}"
fi

PRINCIPAL_SET="principalSet://iam.googleapis.com/projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${WIF_POOL_ID}/attribute.repository/${GITHUB_REPOSITORY}"

echo "[setup] granting workloadIdentityUser for ${GITHUB_REPOSITORY}"
gcloud iam service-accounts add-iam-policy-binding "${SERVICE_ACCOUNT_EMAIL}" \
  --project "${GCP_PROJECT_ID}" \
  --role roles/iam.workloadIdentityUser \
  --member "${PRINCIPAL_SET}" >/dev/null

mkdir -p .omx/generated
cat > .omx/generated/github-actions-vars.env <<VARS
GCP_PROJECT_ID=${GCP_PROJECT_ID}
GAR_LOCATION=${GAR_LOCATION}
GAR_REPOSITORY=${GAR_REPOSITORY}
DEV_VM_NAME=${DEV_VM_NAME}
DEV_VM_ZONE=${DEV_VM_ZONE}
DEV_CORS_ALLOWED_ORIGINS=${DEV_CORS_ALLOWED_ORIGINS}
DEV_VITE_API_BASE_URL=${DEV_VITE_API_BASE_URL}
DEV_POSTGRES_PASSWORD_SECRET_ID=${DEV_POSTGRES_PASSWORD_SECRET_ID}
DEV_REDIS_PASSWORD_SECRET_ID=${DEV_REDIS_PASSWORD_SECRET_ID}
DEV_JWT_SECRET_SECRET_ID=${DEV_JWT_SECRET_SECRET_ID}
PROD_VM_NAME=${PROD_VM_NAME}
PROD_VM_ZONE=${PROD_VM_ZONE}
PROD_CORS_ALLOWED_ORIGINS=${PROD_CORS_ALLOWED_ORIGINS}
PROD_VITE_API_BASE_URL=${PROD_VITE_API_BASE_URL}
PROD_POSTGRES_PASSWORD_SECRET_ID=${PROD_POSTGRES_PASSWORD_SECRET_ID}
PROD_REDIS_PASSWORD_SECRET_ID=${PROD_REDIS_PASSWORD_SECRET_ID}
PROD_JWT_SECRET_SECRET_ID=${PROD_JWT_SECRET_SECRET_ID}
GCP_WORKLOAD_IDENTITY_PROVIDER=${WIF_PROVIDER_RESOURCE}
GCP_SERVICE_ACCOUNT=${SERVICE_ACCOUNT_EMAIL}
VARS

cat <<DONE
[done] GCP MVP CI resources are ready.

Generated GitHub variables file:
  .omx/generated/github-actions-vars.env

Next non-secret step:
  scripts/ci/set-github-actions-vars.sh --repo ${GITHUB_REPOSITORY} --file .omx/generated/github-actions-vars.env

Manual Secret Manager values still required:
  ${DEV_POSTGRES_PASSWORD_SECRET_ID}
  ${DEV_REDIS_PASSWORD_SECRET_ID}
  ${DEV_JWT_SECRET_SECRET_ID}
DONE
