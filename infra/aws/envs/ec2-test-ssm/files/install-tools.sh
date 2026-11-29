#!/usr/bin/env bash
set -euo pipefail
systemctl disable --now sshd.service
systemctl mask sshd.service
systemctl daemon-reload

# Wait for Terraform to attach the new EIP before using public repositories.
for attempt in {1..18}; do
  if timeout 45 dnf install -y docker e2fsprogs openssl python3; then
    break
  fi
  test "$attempt" != 18
  sleep 10
done

plugin=/usr/local/lib/docker/cli-plugins
install -d -m 0755 "$plugin"
candidate=$(mktemp)
trap 'rm -f -- "$candidate"' EXIT
curl --fail --silent --show-error --location --proto '=https' --retry 5 --max-time 90 \
  https://github.com/docker/compose/releases/download/v5.8.1/docker-compose-linux-x86_64 -o "$candidate"
printf '%s  %s\n' cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359 "$candidate" | sha256sum --check --status
install -m 0755 "$candidate" "$plugin/docker-compose"
install -d -m 0700 /opt/virtual_room
systemctl daemon-reload
systemctl enable --now --no-block virtual-room-test-data.service
