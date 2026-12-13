FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    git curl ca-certificates make awscli \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --upgrade pip && pip install -e '.[dev]'

# Keep source mounted at runtime; this layer warms dependency cache.
COPY . .
RUN pip install -e '.[dev]'

CMD ["bash"]
