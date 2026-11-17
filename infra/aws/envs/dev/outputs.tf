output "cluster_name" { value = aws_eks_cluster.dev.name }
output "database_host" {
  value     = aws_db_instance.postgres.address
  sensitive = true
}
output "repositories" { value = { for key, repo in aws_ecr_repository.app : key => repo.repository_url } }
output "vpc_id" { value = aws_vpc.dev.id }
output "runtime_parameter_name" { value = local.runtime_parameter_name }
output "runtime_read_policy_arn" { value = aws_iam_policy.runtime_read.arn }
