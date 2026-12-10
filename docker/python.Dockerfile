# Image for the nightskill API and worker.
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 UV_SYSTEM_PYTHON=1 \
    FASTEMBED_CACHE_PATH=/data/cache/fastembed HOME=/tmp/home
RUN apt-get update && apt-get install -y --no-install-recommends ripgrep curl git ca-certificates \
    && rm -rf /var/lib/apt/lists/* && pip install uv && mkdir -p /tmp/home && chmod 777 /tmp/home

WORKDIR /app
# Dependencies first, so code changes do not reinstall them.
COPY pyproject.toml README.md ./
RUN mkdir -p nightskill && echo '__version__ = "0.1.0"' > nightskill/__init__.py \
    && uv pip install ".[server,dev]" && rm -rf nightskill
COPY nightskill ./nightskill
COPY config ./config
RUN uv pip install --no-deps -e . && chmod -R a+rX /app

EXPOSE 8000
CMD ["nightskill", "--help"]
