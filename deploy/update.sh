#!/usr/bin/env bash
# Fast-forward only: never clobbers local changes. Runs tests before restarting.
set -euo pipefail
cd "$(dirname "$0")/.."
before=$(git rev-parse HEAD)
git fetch --quiet origin main
git merge --ff-only --quiet origin/main || { echo "not fast-forward; skipping"; exit 0; }
after=$(git rev-parse HEAD)
[ "$before" = "$after" ] && exit 0
if python3 -m unittest discover -s tests -t . >/dev/null 2>&1; then
  sudo systemctl restart pi-dnd-sandbox
  echo "updated $before -> $after"
else
  git reset --hard --quiet "$before"
  echo "tests failed on $after; rolled back to $before"
fi
