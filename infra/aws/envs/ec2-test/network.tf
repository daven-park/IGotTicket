resource "aws_vpc" "test" {
  cidr_block           = "10.253.2.0/24"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "virtual-room-ec2-test" }
}

resource "aws_subnet" "edge" {
  vpc_id                  = aws_vpc.test.id
  availability_zone       = var.availability_zone
  cidr_block              = aws_vpc.test.cidr_block
  map_public_ip_on_launch = false
}

resource "aws_internet_gateway" "test" {
  vpc_id = aws_vpc.test.id
}

resource "aws_route_table" "edge" {
  vpc_id = aws_vpc.test.id
}

resource "aws_route" "public" {
  route_table_id         = aws_route_table.edge.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.test.id
}

resource "aws_route_table_association" "edge" {
  subnet_id      = aws_subnet.edge.id
  route_table_id = aws_route_table.edge.id
}

resource "aws_eip" "test" {
  domain     = "vpc"
  depends_on = [aws_internet_gateway.test]
}

resource "aws_eip_association" "test" {
  allocation_id = aws_eip.test.id
  instance_id   = aws_instance.test.id
  depends_on    = [aws_route_table_association.edge, aws_route.public]
}

resource "aws_security_group" "edge" {
  name   = "virtual-room-ec2-test-edge"
  vpc_id = aws_vpc.test.id
}

resource "aws_vpc_security_group_ingress_rule" "client" {
  for_each          = var.client_ipv4_cidrs
  security_group_id = aws_security_group.edge.id
  cidr_ipv4         = each.value
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_security_group_ingress_rule" "self_probe" {
  security_group_id = aws_security_group.edge.id
  cidr_ipv4         = "${aws_eip.test.public_ip}/32"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_security_group_egress_rule" "https" {
  security_group_id = aws_security_group.edge.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}
