# Phase 6 Terraform Bootstrap

현재 실행 기준은 [AWS 전환 문서](../../docs/CLOUD_TRANSITION.md)를 따른다.
이 문서의 GCP, GKE, GCE 구성과 명령은 이전에 수행한 구현과 검증 이력으로 보존하며 현재 적용 대상으로 사용하지 않는다.
AWS 후보와 실제 운영 상태를 이 과거 선언에서 추정하지 않는다.

This is the first **actual** Phase 6 infrastructure unit. It enables required GCP APIs and creates a versioned, private GCS bucket for Terraform remote state. It does not create GKE, Cloud SQL, Memorystore, or application workloads yet.

## Why this exists separately

Terraform must know where to store state before it can initialize a `gcs` backend, but that bucket must exist first. This bootstrap directory uses local state, which must be securely retained and backed up. The later `infra/envs/dev` environment starts with its own remote state in this bucket. Never merge the bootstrap and dev states. A future bootstrap migration must use a separate prefix such as `phase6/bootstrap`.

## Prerequisites

- Billing is enabled for the target project.
- You have Owner or the minimum equivalent permissions to enable services and create a storage bucket.
- Google Application Default Credentials are configured with `gcloud auth application-default login`.
- The selected bucket name is globally unique; it is not a secret and must not be changed after environments begin using it.

## Safe execution order

```bash
cd infra/bootstrap
cp terraform.tfvars.example terraform.tfvars
# Edit project_id and a globally unique state_bucket_name.
terraform init
terraform fmt -check
terraform validate
terraform plan
```

Review the plan before running `terraform apply`. API enablement and bucket creation affect the selected GCP project and can incur charges through later use; this repository does not run `apply` automatically.

After apply, record the bucket name in a password manager or project setup note. Do not commit `terraform.tfvars`, `.terraform/`, or any `.tfstate` file.

## What comes next

`infra/envs/dev` will use this bucket as its GCS backend and compose modules for VPC, Artifact Registry, GKE, Cloud SQL, Memorystore, IAM, and managed observability.
