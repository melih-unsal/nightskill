# Image for the nightskill API and worker.
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 UV_SYSTEM_PYTHON=1 \
    FASTEMBED_CACHE_PATH=/data/cache/fastembed HOME=/tmp/home HF_HUB_DISABLE_TELEMETRY=1
# Behind a TLS-inspecting proxy, pip and uv trust its CA given as the build secret proxy_ca (docker/with-proxy-ca.sh).
COPY docker/with-proxy-ca.sh /usr/local/bin/with-proxy-ca
RUN --mount=type=secret,id=proxy_ca \
    apt-get update && apt-get install -y --no-install-recommends ripgrep curl git ca-certificates \
    && rm -rf /var/lib/apt/lists/* && with-proxy-ca pip install uv && mkdir -p /tmp/home && chmod 777 /tmp/home

WORKDIR /app
# Dependencies first, so code changes do not reinstall them.
# The dependencies come from pyproject.toml alone: the package itself is not built until its files are here.
COPY pyproject.toml README.md ./
RUN --mount=type=secret,id=proxy_ca with-proxy-ca uv pip install -r pyproject.toml --extra server --extra dev
# What the package's build reads (the readme and the files it force-includes, see pyproject.toml).
COPY docs/pypi.md ./docs/pypi.md
COPY docker/desktop ./docker/desktop
COPY docker/with-proxy-ca.sh ./docker/with-proxy-ca.sh
COPY nightskill ./nightskill
COPY config ./config
# The containers run as the host user (UID/GID), so HOME and its caches must be writable by anyone.
RUN --mount=type=secret,id=proxy_ca with-proxy-ca uv pip install --no-deps -e . && chmod -R a+rX /app && rm -rf /tmp/home/.cache && chmod 1777 /tmp/home

EXPOSE 8000
CMD ["nightskill", "--help"]
