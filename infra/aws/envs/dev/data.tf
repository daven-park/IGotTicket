resource "aws_db_subnet_group" "dev" {
  name       = local.name
  subnet_ids = [for subnet in aws_subnet.db : subnet.id]
}
resource "aws_db_instance" "postgres" {
  identifier                   = local.name
  engine                       = "postgres"
  engine_version               = var.db_engine_version
  engine_lifecycle_support     = "open-source-rds-extended-support-disabled"
  instance_class               = "db.t4g.micro"
  allocated_storage            = 20
  max_allocated_storage        = 0
  storage_type                 = "gp3"
  storage_encrypted            = true
  db_name                      = "ticketing"
  username                     = "ticketing"
  password_wo                  = var.db_password
  password_wo_version          = var.db_password_version
  db_subnet_group_name         = aws_db_subnet_group.dev.name
  vpc_security_group_ids       = [aws_security_group.db.id]
  publicly_accessible          = false
  multi_az                     = false
  backup_retention_period      = 1
  deletion_protection          = true
  skip_final_snapshot          = false
  final_snapshot_identifier    = "${local.name}-final-${var.experiment_end_date}"
  copy_tags_to_snapshot        = true
  auto_minor_version_upgrade   = false
  apply_immediately            = false
  performance_insights_enabled = false
  tags                         = { ReviewAfter = var.experiment_end_date }
}
resource "aws_ecr_repository" "app" {
  for_each             = toset(["backend", "frontend"])
  name                 = "virtual-room/aws-dev/${each.value}"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false
  encryption_configuration { encryption_type = "AES256" }
}
resource "aws_ecr_lifecycle_policy" "untagged" {
  for_each   = aws_ecr_repository.app
  repository = each.value.name
  policy = jsonencode({ rules = [{
    rulePriority = 1, description = "Expire untagged images after seven days",
    selection    = { tagStatus = "untagged", countType = "sinceImagePushed", countUnit = "days", countNumber = 7 },
    action       = { type = "expire" }
  }] })
}
