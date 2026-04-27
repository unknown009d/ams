FROM python:3.13-slim

ARG UID=1000
ARG GID=1000

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y \
    build-essential \
    default-libmysqlclient-dev \
    pkg-config \
    netcat-openbsd \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -g ${GID} appuser \
    && useradd -m -u ${UID} -g ${GID} -s /bin/sh appuser
    
# Python deps
COPY docker/django/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY docker/django/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
