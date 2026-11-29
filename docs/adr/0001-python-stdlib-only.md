# ADR 0001: Python, standard library only

- Status: Proposed (needs Mike's sign-off)
- Date: 2026-11-28

## Context
Target is a Raspberry Pi 3B (1GB RAM, slow SD), also developed in WSL. Must run 24/7, be easy to read and modify, and auto-update via `git pull`.

## Decision
Python 3.11+ with **zero third-party packages**: `tomllib` for config, `sqlite3` for storage, `http.server` for the web display. `gpiozero` is the one exception, imported only when GPIO is enabled (it ships with Pi OS).

## Consequences
- `git pull` is the whole deploy. No venv, pip or Docker on the Pi.
- No framework conveniences (routing, websockets). The display polls `/api/state` once a second, which is fine for one TV and a few phones.
- If the web side ever grows (auth, public site), put a real framework or a static export in front of it rather than growing `server.py`.

## Reversibility
Two-way door. The engine doesn't depend on the server; swapping in FastAPI later touches one file.
