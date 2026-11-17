output "cluster_name" { value = aws_eks_cluster.dev.name }
output "database_host" {
  value     = aws_db_instance.postgres.address
  sensitive = true
}
output "repositories" { value = { for key, repo in aws_ecr_repository.app : key => repo.repository_url } }
