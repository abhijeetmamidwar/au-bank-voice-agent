FROM node:22-bookworm-slim
# LibreOffice turns the .pptx into the PDF that gets uploaded. Carlito and Caladea stand in for Calibri and
# Cambria at the same widths; Noto Sans Devanagari draws the Hindi and Marathi lines.
RUN apt-get update && apt-get install -y --no-install-recommends \
      libreoffice-impress fonts-crosextra-carlito fonts-crosextra-caladea fonts-liberation fonts-noto-core \
      fontconfig poppler-utils python3 python3-lxml python3-defusedxml \
    && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /opt/deck && cd /opt/deck && npm init -y >/dev/null && npm i pptxgenjs >/dev/null
ENV NODE_PATH=/opt/deck/node_modules
WORKDIR /work
