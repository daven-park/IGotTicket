locals {
  install_dir = "/usr/local/lib/virtual-room-test"
  data_device = "/dev/disk/by-id/nvme-Amazon_Elastic_Block_Store_${replace(aws_ebs_volume.data.id, "-", "")}"
  host_config = jsonencode({
    device     = local.data_device
    hostname   = var.test_hostname
    parameters = local.parameter_names
    image_values = {
      POSTGRES_IMAGE = var.postgres_image
      REDIS_IMAGE    = var.redis_image
      CADDY_IMAGE    = var.caddy_image
    }
  })
  cloud_config = {
    ssh_pwauth = false
    write_files = concat(
      [for name in ["test-host.py", "compose.test.yml", "compose.edge.yml", "Caddyfile"] : {
        path        = "${local.install_dir}/${name}"
        permissions = "0600"
        content     = file("${path.module}/files/${name}")
      }],
      [for name in ["virtual-room-test-disk.service", "opt-virtual_room.mount", "virtual-room-test.service", "docker.service.d/virtual-room-test.conf"] : {
        path        = "/etc/systemd/system/${name}"
        permissions = "0644"
        content     = replace(file("${path.module}/files/${name}"), "DATA_DEVICE", local.data_device)
      }],
      [{ path = "${local.install_dir}/host.json", permissions = "0600", content = local.host_config }]
    )
    runcmd = [
      ["mkdir", "-p", "/opt/virtual_room"],
      ["systemctl", "daemon-reload"],
      ["systemctl", "enable", "--now", "--no-block", "virtual-room-test.service"]
    ]
  }
}

resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  type              = "gp3"
  size              = var.data_gib
  encrypted         = true
  tags              = { Name = "virtual-room-ec2-test-data" }

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_instance" "test" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  availability_zone           = var.availability_zone
  subnet_id                   = aws_subnet.edge.id
  vpc_security_group_ids      = [aws_security_group.edge.id]
  associate_public_ip_address = false
  iam_instance_profile        = aws_iam_instance_profile.host.name
  user_data_base64            = base64gzip("#cloud-config\n${yamlencode(local.cloud_config)}")
  user_data_replace_on_change = true
  tags                        = { Name = "virtual-room-ec2-test" }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 20
    encrypted             = true
    delete_on_termination = true
  }

  credit_specification {
    cpu_credits = "standard"
  }

  depends_on = [aws_iam_role_policy.host, aws_iam_role_policy_attachment.ssm]
}

resource "aws_volume_attachment" "data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.data.id
  instance_id = aws_instance.test.id
}

output "test_target" {
  description = "Review against SSM, DNS, TLS and AWS before updating the disabled EC2 test policy."
  value = {
    instance     = aws_instance.test.id
    host_role    = aws_iam_role.host.name
    origin       = "https://${var.test_hostname}"
    address      = aws_eip.test.public_ip
    data_volume  = aws_ebs_volume.data.id
    repositories = [for service in ["backend", "frontend"] : "${var.repository_prefix}/${service}"]
  }
}
