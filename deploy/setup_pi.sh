#!/usr/bin/env bash
# PUB CRAWL - one-shot installer for Raspberry Pi OS Lite (Bookworm, Pi 4 / Pi 5).
#
#   sudo ./deploy/setup_pi.sh [--user NAME] [--rotate 0|90|180|270] [--app-dir DIR]
#   sudo ./deploy/setup_pi.sh --uninstall
#
# What it does:
#   1. installs pygame, numpy, gpiozero/lgpio and the KMS/DRM + ALSA libraries (apt)
#   2. copies the game to /opt/pubcrawl (keeping any existing config.json and data/)
#   3. gives the game user access to the screen, keyboard, audio and GPIO
#   4. installs + enables a systemd service that boots straight into the game,
#      with no desktop, and restarts it a second after any crash
#   5. hides the text-mode cursor / boot noise and stops the screen blanking
set -euo pipefail

APP_USER="${SUDO_USER:-pi}"
APP_DIR="/opt/pubcrawl"
ROTATE=""
UNINSTALL=0
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --user)      APP_USER="$2"; shift 2 ;;
    --rotate)    ROTATE="$2"; shift 2 ;;
    --app-dir)   APP_DIR="$2"; shift 2 ;;
    --uninstall) UNINSTALL=1; shift ;;
    -h|--help)   sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "unknown option: $1"; exit 1 ;;
  esac
done

[[ $EUID -eq 0 ]] || { echo "Please run with sudo."; exit 1; }
id "$APP_USER" >/dev/null 2>&1 || { echo "User '$APP_USER' does not exist (use --user NAME)."; exit 1; }

# Raspberry Pi OS keeps the boot files in /boot/firmware (Bookworm) or /boot (older)
BOOT=/boot/firmware; [[ -d $BOOT ]] || BOOT=/boot
CMDLINE="$BOOT/cmdline.txt"

if [[ $UNINSTALL -eq 1 ]]; then
  systemctl disable --now pubcrawl.service 2>/dev/null || true
  rm -f /etc/systemd/system/pubcrawl.service
  systemctl daemon-reload
  systemctl enable getty@tty1.service 2>/dev/null || true
  echo "Service removed. $APP_DIR (config + scores) was left in place."
  exit 0
fi

echo "==> [1/5] Installing packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  python3 python3-pygame python3-numpy python3-gpiozero python3-lgpio \
  libdrm2 libgbm1 libegl1 libgles2 libasound2 alsa-utils rsync

echo "==> [2/5] Installing the game to $APP_DIR"
mkdir -p "$APP_DIR"
rsync -a --delete \
  --exclude '.git' --exclude '__pycache__' --exclude 'data' --exclude 'config.json' \
  "$SRC"/ "$APP_DIR"/
[[ -f "$APP_DIR/config.json" ]] || cp "$SRC/config.json" "$APP_DIR/config.json"
mkdir -p "$APP_DIR/data"
if [[ -n "$ROTATE" ]]; then
  python3 - "$APP_DIR/config.json" "$ROTATE" <<'PY'
import json, sys
path, rot = sys.argv[1], int(sys.argv[2])
cfg = json.load(open(path)); cfg["display"]["rotate"] = rot
json.dump(cfg, open(path, "w"), indent=2)
print("   screen rotation set to", rot)
PY
fi
chown -R "$APP_USER":"$APP_USER" "$APP_DIR"
chmod +x "$APP_DIR/main.py"

echo "==> [3/5] Permissions for $APP_USER (video, render, input, audio, gpio)"
for g in video render input audio gpio; do
  getent group "$g" >/dev/null && usermod -aG "$g" "$APP_USER" || true
done

echo "==> [4/5] Installing systemd service (boot to game, auto-restart)"
sed -e "s|@USER@|$APP_USER|g" -e "s|@APPDIR@|$APP_DIR|g" \
    "$SRC/deploy/pubcrawl.service" > /etc/systemd/system/pubcrawl.service
systemctl daemon-reload
systemctl set-default multi-user.target          # never start a desktop
systemctl disable getty@tty1.service 2>/dev/null || true   # the game owns tty1
systemctl enable pubcrawl.service

echo "==> [5/5] Quiet boot, hidden cursor, no screen blanking"
if [[ -f $CMDLINE ]]; then
  cp -n "$CMDLINE" "$CMDLINE.pubcrawl.bak"
  line="$(tr -d '\n' < "$CMDLINE")"
  for opt in quiet loglevel=3 logo.nologo vt.global_cursor_default=0 consoleblank=0; do
    [[ " $line " == *" $opt "* ]] || line="$line $opt"
  done
  echo "$line" > "$CMDLINE"
fi
# the mouse pointer is also disabled inside the game (config: display.hide_cursor)

cat <<MSG

Done.  Reboot to start the cabinet:   sudo reboot

  Logs:         journalctl -u pubcrawl -f
  Restart:      sudo systemctl restart pubcrawl
  Stop (to work on the Pi):   sudo systemctl stop pubcrawl
  Settings:     $APP_DIR/config.json   (or the hidden operator menu: hold Start, then U U D D L R)
  Uninstall:    sudo $0 --uninstall
MSG
