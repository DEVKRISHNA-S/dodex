FROM python:3.11-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends git && \
    rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv pytest

WORKDIR /workspace

# No ENTRYPOINT/CMD - commands are supplied at `docker run` time.