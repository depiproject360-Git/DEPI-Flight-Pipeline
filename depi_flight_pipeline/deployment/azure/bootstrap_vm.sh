#!/usr/bin/env bash
# Fresh Ubuntu VM only. Run as root; install Docker from its official apt repository.
set -euo pipefail
test "$(id -u)" -eq 0
operator="${1:?Supply the dedicated VM operator username}"
[[ "$operator" =~ ^[a-z][a-z0-9_-]*$ ]] || exit 2
id "$operator" >/dev/null
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl python3
install -m 0755 -d /etc/apt/keyrings
curl --fail --show-error --silent --location https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
test "$ID" = ubuntu
printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu %s stable\n' \
    "$(dpkg --print-architecture)" "$VERSION_CODENAME" >/etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
# Dedicated demo operator already has sudo; this grants equivalent Docker access.
usermod -aG docker "$operator"
if [ ! -e /swapfile ] && [ "$(swapon --show --noheadings | wc -l)" -eq 0 ]; then
    fallocate -l 4G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    printf '/swapfile none swap sw 0 0\n' >>/etc/fstab
fi
docker version --format '{{.Server.Version}}'
docker compose version --short
echo 'Docker ready. Reconnect SSH to apply operator group membership.'
