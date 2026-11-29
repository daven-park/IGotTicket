#!/usr/bin/env bash
set -euo pipefail
# Export the index to isolate validation from local state/tfvars and GCP backend configuration.
command -v terraform >/dev/null
command -v helm >/dev/null
task_dir=$(mktemp -d)
trap 'rm -rf -- "$task_dir"' EXIT
git checkout-index --all --prefix="$task_dir/"
cd "$task_dir"
terraform fmt -check -recursive infra
for module in infra/bootstrap infra/envs/dev infra/modules/gke infra/modules/network infra/modules/managed-data infra/vm-baseline; do
  terraform -chdir="$module" init -backend=false -input=false
  terraform -chdir="$module" validate
done
terraform -chdir=infra/envs/dev test
terraform -chdir=infra/modules/gke test
terraform -chdir=infra/aws/envs/ec2-test init -backend=false -input=false -lockfile=readonly
terraform -chdir=infra/aws/envs/ec2-test validate
terraform -chdir=infra/aws/envs/ec2-test test
helm lint deploy/helm/virtual-room --namespace virtual-room-dev -f deploy/envs/dev/virtual-room-values.yaml
helm template virtual-room-dev deploy/helm/virtual-room --namespace virtual-room-dev -f deploy/envs/dev/virtual-room-values.yaml >/dev/null
helm lint deploy/helm/gke-echo -f deploy/envs/dev/echo-values.yaml
helm template echo-dev deploy/helm/gke-echo -f deploy/envs/dev/echo-values.yaml >/dev/null
