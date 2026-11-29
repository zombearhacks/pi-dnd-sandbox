#!/usr/bin/env bash
# Package names verified on Pi OS Trixie; kiosk not yet tested on the TV. On Pi OS Lite: sudo apt install -y cage chromium
# Autostart: add `exec ~/pi-dnd-sandbox/deploy/kiosk.sh` to ~/.bash_profile with console autologin (raspi-config).
until curl -sf http://localhost:8080/api/state >/dev/null; do sleep 2; done
exec cage -- chromium --kiosk --noerrdialogs --disable-infobars --incognito \
  --disable-features=Translate --check-for-update-interval=31536000 http://localhost:8080/
