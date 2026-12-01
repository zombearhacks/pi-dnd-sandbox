#!/usr/bin/env bash
# P3 draft. On Pi OS Lite: sudo apt install -y cage chromium-browser
# Autostart: add `exec ~/pi-dnd-sandbox/deploy/kiosk.sh` to ~/.bash_profile with console autologin (raspi-config).
until curl -sf http://localhost:8080/api/state >/dev/null; do sleep 2; done
exec cage -- chromium-browser --kiosk --noerrdialogs --disable-infobars --incognito \
  --disable-features=Translate --check-for-update-interval=31536000 'http://localhost:8080/?tv'
