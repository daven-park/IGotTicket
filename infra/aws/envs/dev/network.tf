locals {
  name  = "virtual-room-aws-dev"
  zones = { for i, az in var.availability_zones : az => i }
}
resource "aws_vpc" "dev" {
  cidr_block           = "10.72.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = local.name, ReviewAfter = var.experiment_end_date }
}
resource "aws_internet_gateway" "dev" { vpc_id = aws_vpc.dev.id }
resource "aws_subnet" "nodes" {
  for_each                = local.zones
  vpc_id                  = aws_vpc.dev.id
  availability_zone       = each.key
  cidr_block              = cidrsubnet(aws_vpc.dev.cidr_block, 8, each.value)
  map_public_ip_on_launch = true
  tags = {
    Name                     = "${local.name}-nodes-${each.key}",
    "kubernetes.io/role/elb" = "1"
  }
}
resource "aws_subnet" "db" {
  for_each                = local.zones
  vpc_id                  = aws_vpc.dev.id
  availability_zone       = each.key
  cidr_block              = cidrsubnet(aws_vpc.dev.cidr_block, 8, each.value + 10)
  map_public_ip_on_launch = false
  tags                    = { Name = "${local.name}-db-${each.key}" }
}
resource "aws_route_table" "public" { vpc_id = aws_vpc.dev.id }
resource "aws_route" "internet" {
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.dev.id
}
resource "aws_route_table_association" "nodes" {
  for_each       = aws_subnet.nodes
  subnet_id      = each.value.id
  route_table_id = aws_route_table.public.id
}
# Explicit isolated DB route table: no public/NAT route even if VPC main changes.
resource "aws_route_table" "db" { vpc_id = aws_vpc.dev.id }
resource "aws_route_table_association" "db" {
  for_each       = aws_subnet.db
  subnet_id      = each.value.id
  route_table_id = aws_route_table.db.id
}
resource "aws_security_group" "nodes" {
  name_prefix = "${local.name}-nodes-"
  description = "No public ingress; EKS control plane, node peers, and later ALB rules only."
  vpc_id      = aws_vpc.dev.id
}
resource "aws_vpc_security_group_ingress_rule" "node_peers" {
  security_group_id            = aws_security_group.nodes.id
  referenced_security_group_id = aws_security_group.nodes.id
  ip_protocol                  = "-1"
}
resource "aws_vpc_security_group_egress_rule" "nodes_out" {
  security_group_id = aws_security_group.nodes.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}
resource "aws_security_group" "db" {
  name_prefix = "${local.name}-db-"
  description = "PostgreSQL from application nodes only."
  vpc_id      = aws_vpc.dev.id
}
resource "aws_vpc_security_group_ingress_rule" "postgres" {
  security_group_id            = aws_security_group.db.id
  referenced_security_group_id = aws_security_group.nodes.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}
