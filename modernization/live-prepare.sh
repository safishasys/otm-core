#!/bin/bash
set -euo pipefail
cd /opt/mapmytree
umask 077
mkdir live
cd live
cp -a ../modern/{app,static,private,provider.py,compose.yaml,candidate.yaml,nginx.conf,mail.yaml,mail_settings.py,esri.yaml,checks/live-backup.py} .
for script in restore compare migrate backup; do
  sed 's@/opt/mapmytree/modern@/opt/mapmytree/live@g;s/mapmytree-modern/mapmytree-live/g' "../modern/$script.sh" > "$script.sh"
done
sed -i 's/mapmytree-modern/mapmytree-live/' compose.yaml
sed -i 's/8081:80/8082:80/;s/^  preview:/  climate-gateway:/;s/http:\/\/localhost:8000\//http:\/\/localhost:8000\/healthcheck\//' candidate.yaml
sed -i 's/web:8000/climate-web:8000/g;s/tiles:4000/climate-tiles:4000/g; /proxy_set_header Host/a\    proxy_set_header X-Forwarded-Proto https;' nginx.conf
# Keep the header inside the geocode and root locations only.
sed -i '/location \/tile\//{n;d;}' nginx.conf
cat > edge.yaml <<'EOF'
services:
  web:
    networks:
      default:
        aliases: [climate-web]
  tiles:
    networks:
      default:
        aliases: [climate-tiles]
  climate-gateway:
    networks: [default, edge]
networks:
  edge:
    external: true
    name: mapmytree_default
EOF
cat >> mail_settings.py <<'EOF'
ALLOWED_HOSTS = ["app.climatecareafrica.org","localhost","127.0.0.1"]
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
EOF
sed -i "s|urllib.request.urlopen('http://localhost:8000/healthcheck/')|urllib.request.urlopen(urllib.request.Request('http://localhost:8000/',headers={'X-Forwarded-Proto':'https'}))|" candidate.yaml
cat > enable.sh <<'EOF'
#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/live
docker compose exec -T db psql -U postgres -v ON_ERROR_STOP=1 ci -c "UPDATE django_site SET domain='app.climatecareafrica.org',name='Climate Care' WHERE id=1;"
echo 'COMPOSE_FILE=compose.yaml:candidate.yaml:esri.yaml:mail.yaml:edge.yaml' > .env
docker compose config -q
docker compose up -d --wait --wait-timeout 180
docker compose exec -T web python manage.py check --deploy --fail-level WARNING
docker compose exec -T web python manage.py migrate --check
curl -fsS -H 'Host: app.climatecareafrica.org' http://127.0.0.1:8082/ | grep -q 'Explore Map'
EOF
bash ../deployment/backup.sh > snapshot
bash restore.sh
cp ../modern/checks/media-access.py .
python3 media-access.py
bash migrate.sh
bash enable.sh
