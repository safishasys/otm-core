FROM mapmytree-runtime:local
WORKDIR /app/opentreemap
COPY app /app
COPY deployment/local_settings.py /app/opentreemap/opentreemap/settings/
COPY deployment/staging_urls.py /app/opentreemap/
ENV PYTHONDONTWRITEBYTECODE=1
USER 1001:1001
CMD ["gunicorn","opentreemap.wsgi:application","--bind","0.0.0.0:8000","--workers","2","--timeout","90","--access-logfile","-"]
