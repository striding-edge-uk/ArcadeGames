#!/usr/bin/env bash
# Build the browser version into build/web (static files: host anywhere).
#   ./web/build.sh            build
#   ./web/build.sh --serve    build, then serve at http://localhost:8000
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP="$ROOT/build/web_app"
rm -rf "$APP"; mkdir -p "$APP"
cp "$ROOT/web/main.py" "$APP/main.py"
cp "$ROOT/config.json" "$APP/config.json"
cp -r "$ROOT/pubcrawl" "$APP/pubcrawl"; find "$APP" -name __pycache__ -prune -exec rm -rf {} +; rm -f "$APP/pubcrawl/selftest.py"
python3 -m pip install --quiet pygbag numpy pygame
# pre-render the sounds so the browser needs no numpy and no start-up synthesis
SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy PYTHONPATH="$ROOT" python3 -c "from pubcrawl.audio import export_wavs; export_wavs('$APP/pubcrawl/_wav')"
# pygbag wants OGG for browser audio: convert (needs ffmpeg); otherwise keep WAV and override its check
PYGBAG_OPTS=""
if command -v ffmpeg >/dev/null; then
  for f in "$APP"/pubcrawl/_wav/*.wav; do
    ffmpeg -loglevel error -y -i "$f" -c:a libvorbis -q:a 4 "${f%.wav}.ogg" && rm "$f"
  done
else
  echo "ffmpeg not found: shipping WAV sounds"; PYGBAG_OPTS="--disable-sound-format-error"
fi
ls "$APP/pubcrawl/_wav"
if [[ "${1:-}" == "--serve" ]]; then
  python3 -m pygbag $PYGBAG_OPTS "$APP"
else
  python3 -m pygbag $PYGBAG_OPTS --build "$APP"
  echo "Built: $APP/build/web  (upload that folder to any static host)"
fi
