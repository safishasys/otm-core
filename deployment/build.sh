#!/bin/bash
set -eu
cd /opt/mapmytree
tar cf - app deployment/Dockerfile deployment/local_settings.py deployment/staging_urls.py | docker build -t mapmytree-app:${RELEASE:-current} -f deployment/Dockerfile -
