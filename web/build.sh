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
python3 -m pip install --quiet pygbag
if [[ "${1:-}" == "--serve" ]]; then
  python3 -m pygbag "$APP"
else
  python3 -m pygbag --build "$APP"
  echo "Built: $APP/build/web  (upload that folder to any static host)"
fi
