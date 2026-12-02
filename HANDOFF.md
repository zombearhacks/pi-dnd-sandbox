# Handoff (read me first in a new session)

Updated: 2026-12-01

## State
- `main` = v2 (PR #2 merged): infinite seas, ships, lore, six views. Running on the Pi since 2026-12-01; its v1 world is in `saves/archive/main-v1-20261201-114632.db`.
- PR #3 `feat/public-readonly` open, waiting on Mike: read-only for internet visitors + edge-cache headers (ADR 0006). Mike merges (merge commit, never squash), never Claude.
- Tests: `python3 -m unittest discover -s tests -t .` (17 pass; ~15 min on the Pi 3B, which delays every auto-deploy).
- ADRs in `docs/adr/` (0001-0006, all Accepted). Write a new ADR for any one-way decision and ask Mike first.
- Planning vault (Obsidian, Mike's PC only): `Coding/Projects/Pi DnD Sandbox/`. Todo list lives in the Overview note.

## Pi
- `pi@192.168.1.96` (key SSH, passwordless sudo). Repo `~/pi-dnd-sandbox`.
- systemd: `pi-dnd-sandbox` (Restart=always, starts at boot), `pi-dnd-update.timer` (every 10 min: ff-only pull, tests, restart, rollback on failure), `cloudflared` (tunnel `pi-dnd`, starts at boot).
- Tunnel config: `/etc/cloudflared/config.yml` (copy in `deploy/cloudflared-config.yml`). Credentials JSON stays on the Pi; never commit it.

## Next (in order)
1. Go public (ADR 0006):
   - Mike: merge PR #3; add Cloudflare Cache Rule (hostname `dnd.mmcclary.dev` → eligible for cache, Edge TTL = use cache-control header).
   - Claude: once the Pi runs #3 (`git log -1` on the Pi), `cloudflared tunnel route dns pi-dnd dnd.mmcclary.dev`; verify page loads, `POST /api/input` → 403 from outside, `cf-cache-status: HIT` on `/api/state`.
   - Not doing (Mike's call): down-alerts, UPS.
2. Sprites by an art model (ChatGPT/Gemini): discussed, not started. Plan: spec sheet → PNG sheets → import script → PNG loader in `sprites.js`.
3. Maybe: a faster Pi test subset so deploys don't take 15 min.
4. P4 breadboard buttons/LEDs (GPIO code exists, untested on hardware). Low priority.
5. P2 long-run stability: months-long runs, eras, schema migration step (ADR 0002).

## Known nits
- 6-hero party: bottom kit line on hero cards clips slightly.
- Long overseas routes can exceed the pathfinder box (80k nodes); those quests abandon with "no way to reach it".
- TV kiosk (`deploy/kiosk.sh`, `/?tv`) is no longer used; the public site replaces it.
