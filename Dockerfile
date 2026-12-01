# syntax=docker/dockerfile:1
#
#   docker compose up -d --build                      # recommended
#
#   docker build -t ipython-exec-server .
#   docker run --rm -p 127.0.0.1:8000:8000 -p 127.0.0.1:8001:8001 -p 127.0.0.1:8002:8002/udp \
#              -v "$PWD/workspace:/workspace" ipython-exec-server
#
# Run the whole test suite (including real-kernel and integration tests) inside the image:
#   docker build --target test -t ipython-exec-server:test . && docker run --rm ipython-exec-server:test

# ---------------------------------------------------------------- base ----
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# tini forwards Ctrl-C / SIGTERM properly and reaps the kernel's child processes.
RUN apt-get update \
 && apt-get install -y --no-install-recommends tini \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /srv
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install .

# Your own library: either drop it into ./workspace (on sys.path), or install it here, e.g.
#   COPY my_library /tmp/my_library
#   RUN pip install /tmp/my_library

COPY config ./config
COPY client ./client
RUN pip install ./client

# Run as an unprivileged user: the kernel executes whatever clients send.
RUN useradd --create-home --uid 1000 appuser \
 && mkdir -p /workspace \
 && chown appuser:appuser /workspace

# Fixed inside the container (they override config.json); publish other host ports in compose.
ENV BIND_HOST=0.0.0.0 \
    HTTP_PORT=8000 \
    TCP_PORT=8001 \
    UDP_PORT=8002 \
    WORKSPACE_DIR=/workspace \
    CONFIG_FILE=/srv/config/config.json

EXPOSE 8000/tcp 8001/tcp 8002/udp

# ---------------------------------------------------------------- test ----
FROM base AS test
RUN pip install ".[dev]"
COPY tests ./tests
COPY examples ./examples
USER appuser
ENV CONFIG_FILE=
CMD ["python", "-m", "pytest", "-v"]

# ------------------------------------------------------------- runtime ----
FROM base AS runtime
USER appuser
VOLUME ["/workspace"]

# /health answers 200 only while the kernel is alive (needs "http" in enabled_servers).
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD exec-client --transport http ping > /dev/null || exit 1

ENTRYPOINT ["tini", "--"]
CMD ["exec-server"]
