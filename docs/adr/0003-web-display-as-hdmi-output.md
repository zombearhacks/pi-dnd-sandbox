# ADR 0003: One web page is both the website and the HDMI display

- Status: Proposed (needs Mike's sign-off). Matches Q2 default in the vault.
- Date: 2026-11-28

## Context
Mike wants the tracker on a webpage and/or the local TV.

## Decision
The engine serves one page (`web/index.html`). The TV shows it in Chromium kiosk mode under `cage` (no desktop needed). Phones open the same URL; `?panel=1` adds god buttons.

## Consequences
- One UI to build and iterate on from the PC.
- Risk: Chromium on a 1GB Pi 3B is heavy. Fallback if it struggles in P3: a pygame or curses renderer that reads the same `engine.public` dict. Nothing in the engine changes.
- A public view on mmcclary.dev should **not** expose this server directly (it has the god panel POST). Push a read-only snapshot instead (later phase).

## Reversibility
Two-way door.
