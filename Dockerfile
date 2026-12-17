FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# libasound2 and ca-certificates are what Azure's speech SDK needs to load on Linux.
RUN apt-get update && apt-get install -y --no-install-recommends libasound2 ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY aureka ./aureka
RUN pip install ".[azure,groq]"
# One image, four roles: the command in compose.yaml picks which one runs. The network picks what it can reach.
