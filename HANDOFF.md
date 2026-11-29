# Handoff (read me first in a new session)

Updated: 2026-11-29 (Pi deployed)

## State
- PR #1 `feat/pixel-art-story` open, waiting on Mike to merge. Mike merges, never Claude.
- Tests: `python3 -m unittest discover -s tests -t .` (8 pass).
- ADRs in `docs/adr/` (0001-0004, all Accepted). Write a new ADR for any one-way decision and ask Mike first.
- Planning vault (Obsidian, Mike's PC only, not in cloud sessions): `Coding/Projects/Pi DnD Sandbox/`. If you can't reach it, put notes here and Mike syncs.

## Next (in order)
1. P3 Pi deploy (in progress). Pi `dnd` at 192.168.1.96, Pi OS Trixie, Python 3.13, user `pi`.
   - Done: key-only SSH from Mike's PC (password login off), passwordless sudo, read-only GitHub deploy key, repo at ~/pi-dnd-sandbox, `pi-dnd-sandbox` service + `pi-dnd-update.timer` enabled, survives reboot. Tracker: http://192.168.1.96:8080
   - Pi is on branch `feat/pixel-art-story` until PR #1 merges; then `git checkout main` on the Pi. Merge PR #1 with a merge commit (not squash) or update.sh's ff-only pull will skip.
   - Todo: TV kiosk (`deploy/kiosk.sh` + console autologin), GPIO on real hardware, reserve the IP in the router.
   - Tests take 5.5 min on the Pi; update.sh runs them on every update.
2. P1.5 rules depth (Mike accepted default order): a) conditions + monster abilities, c) economy gold sinks (gold piles up after Mythril), b) hero bonds/rivalries, d) towns/NPC memory.
3. P2 long-run stability: months-long runs, eras, schema migration step before real data (ADR 0002).

## Known nits
- 6-hero party: bottom kit line on hero cards clips slightly.
