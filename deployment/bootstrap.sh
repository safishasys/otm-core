#!/bin/bash
set -euo pipefail
sudo -v
sudo apt-get update
sudo env DEBIAN_FRONTEND=noninteractive apt-get -y upgrade
sudo apt-get install -y docker.io docker-compose-v2 ufw curl
sudo ufw allow 22/tcp
sudo ufw default deny incoming
sudo ufw --force enable
sudo systemctl enable --now docker
sudo install -d -o "$(id -un)" -g "$(id -gn)" -m 750 /opt/mapmytree
cd /opt/mapmytree
mkdir -p app deployment config media static backups logs
chmod 700 config backups
echo 'Docker group membership grants root-equivalent access to the current user for ongoing deployments.'
read -rp 'Allow this? Type yes or press Enter to use interactive sudo instead: ' choice
if [[ $choice == yes ]]; then sudo usermod -aG docker "$(id -un)"; fi
echo 'Server preparation complete'
