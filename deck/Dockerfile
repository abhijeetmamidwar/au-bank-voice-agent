FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      libreoffice-impress fonts-crosextra-carlito fonts-crosextra-caladea fonts-liberation \
      poppler-utils python3 python3-lxml python3-defusedxml python3-pil python3-pip \
    && rm -rf /var/lib/apt/lists/*
RUN pip3 install --break-system-packages --no-cache-dir python-pptx
RUN mkdir -p /opt/deck && cd /opt/deck && npm init -y >/dev/null && npm i pptxgenjs >/dev/null
ENV NODE_PATH=/opt/deck/node_modules
WORKDIR /work
