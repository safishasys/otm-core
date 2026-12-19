FROM python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends libgdal36 g++ && rm -rf /var/lib/apt/lists/*
COPY requirements.* /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.lock && pip check
RUN sed -i 's/force_text/force_str/g' /usr/local/lib/python3.13/site-packages/django_tinsel/utils.py
WORKDIR /app/opentreemap
USER 1001:1001
