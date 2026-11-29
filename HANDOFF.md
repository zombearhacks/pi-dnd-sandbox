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
2. P1.5 rules depth (Mike accepted default order): a) conditions + monster abilities, c) economy gold sinks (gold piles up after Mythril), b) hero bonds/rivalries, d) towns/NPC memory.
3. P2 long-run stability: months-long runs, eras, schema migration step before real data (ADR 0002).

## Known nits
- 6-hero party: bottom kit line on hero cards clips slightly.
