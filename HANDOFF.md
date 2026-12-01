# Handoff (read me first in a new session)

Updated: 2026-11-29

## State
- PR #1 `feat/pixel-art-story` open, waiting on Mike to merge. Mike merges, never Claude.
- Tests: `python3 -m unittest discover -s tests -t .` (8 pass).
- ADRs in `docs/adr/` (0001-0004, all Accepted). Write a new ADR for any one-way decision and ask Mike first.
- Planning vault (Obsidian, Mike's PC only, not in cloud sessions): `Coding/Projects/Pi DnD Sandbox/`. If you can't reach it, put notes here and Mike syncs.

## Next (in order)
1. P3 Pi deploy: Mike is flashing the Pi now. `deploy/*` are untested drafts; expect fixes:
   - Service assumes user `pi` and `/home/pi/pi-dnd-sandbox`.
   - Bookworm package is `chromium`, not `chromium-browser` (kiosk.sh).
   - Private repo on the Pi needs a read-only deploy key.
   - Test GPIO (`sandbox/inputs.py start_gpio`) on real hardware.
2. P1.5 rules depth: a) conditions + monster abilities, b) bonds/rivalries, c) gold sinks: **done in v2**. Left: d) towns/NPC memory (retired heroes already become town NPCs).
3. P2 long-run stability: months-long runs, eras, schema migration step before real data (ADR 0002).

## Known nits
- 6-hero party: bottom kit line on hero cards clips slightly.
- Long overseas routes can exceed the pathfinder box (80k nodes); those quests abandon with "no way to reach it".
- Kiosk now opens `/?tv` (auto-cycling views). Untested on the Pi's Chromium for frame rate; drop `setInterval(draw, 200)` in app.js if it stutters.
