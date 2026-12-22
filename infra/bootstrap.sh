#!/usr/bin/env bash

set -euo pipefail

echo "=== Installation des dependances ==="

sudo apt-get update
sudo apt-get install -y ca-certificates curl git openssl

echo "=== Configuration du depot Docker ==="

sudo install -m 0755 -d /etc/apt/keyrings

sudo curl -fsSL \
    https://download.docker.com/linux/ubuntu/gpg \
    -o /etc/apt/keyrings/docker.asc

sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt-get update

sudo apt-get install -y \
    docker-ce \
    docker-ce-cli \
    containerd.io \
    docker-buildx-plugin \
    docker-compose-plugin

echo "=== Activation des services ==="

sudo systemctl enable --now docker
sudo systemctl enable --now containerd

sudo usermod -aG docker "$USER"

echo "=== Verification ==="

sudo docker --version
sudo docker compose version
git --version

echo "Installation terminee."
echo "Reconnectez-vous pour utiliser Docker sans sudo."
