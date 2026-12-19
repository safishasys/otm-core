#!/bin/bash
set -eu
cd /opt/mapmytree/deployment
existing=$(crontab -l 2>/dev/null || true)
if ! grep -qF '/opt/mapmytree/deployment/backup.sh' <<<"$existing"; then
  printf '%s\n%s\n' "$existing" '15 2 * * * /bin/bash /opt/mapmytree/deployment/backup.sh >>/opt/mapmytree/logs/backup.log 2>&1' | crontab -
fi
crontab -l | grep mapmytree
systemctl is-active cron
