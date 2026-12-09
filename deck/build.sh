#!/bin/sh
# Builds the deck inside the aureka-deck-tools container. Usage: build.sh <output directory>
set -e
OUT=${1:-/out}
cp -r /src /tmp/w
cd /tmp/w
mkdir -p "$HOME/.fonts" && cp fonts/*.ttf "$HOME/.fonts/" && fc-cache -f >/dev/null
npm ci --no-audit --no-fund >/dev/null
NODE_PATH=/tmp/w/node_modules:/opt/deck/node_modules node build.js "$OUT/AUreka-voice-agent-idea-deck.pptx"
soffice --headless --convert-to pdf --outdir "$OUT" "$OUT/AUreka-voice-agent-idea-deck.pptx" >/dev/null 2>&1
pdffonts "$OUT/AUreka-voice-agent-idea-deck.pdf" | awk 'NR>2 {print $1}' | sed 's/^[A-Z]*+//' | sort -u | tr '\n' ' '
echo
