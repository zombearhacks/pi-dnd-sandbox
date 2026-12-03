# ADR 0006: Public at dnd.mmcclary.dev via Cloudflare Tunnel; read-only from the internet; edge-cached

- Status: Accepted (Mike, 2026-12-01: keep the Pi as the 24/7 host, publish it, cache it, no down-alerts, no UPS).
- Date: 2026-12-01
- **One-way-ish**: once the URL is shared, taking it down or moving it breaks links. The hosting itself is reversible.

## Context
Mike wants the sim running 24/7 for anyone to watch, instead of only on a TV at home. Cloudflare Workers can't run a
long-lived Python loop with a SQLite file, so moving the engine to Cloudflare means a rewrite (Durable Objects).
The Pi already runs it 24/7 under systemd and resumes after power loss.

## Decision
- **Host stays on the Pi.** `cloudflared` (systemd service, starts at boot) runs tunnel `pi-dnd`
  (`9e403738-...`) and maps `dnd.mmcclary.dev` → `http://localhost:8080`. No inbound ports; the home IP isn't exposed.
  Config: `/etc/cloudflared/config.yml` on the Pi (copy in `deploy/cloudflared-config.yml`).
- **Read-only from the internet.** Requests that arrive through Cloudflare carry `Cf-Connecting-IP`; the server
  returns 403 to `POST /api/input` for those. The home network (no header) can still use the god panel and buttons.
- **Edge caching.** API responses send `Cache-Control: public, max-age=1, s-maxage=N` (state 2s, world 10s,
  hero 5s, lists 15-30s, static files 300s). A Cloudflare Cache Rule makes `dnd.mmcclary.dev` responses
  "eligible for cache" and respects those headers, so the Pi answers each URL at most once per window,
  however many people are watching.

## Alternatives considered
- Rewrite for Cloudflare Durable Objects: always-on and free-tier friendly, but a full port of the engine. Rejected for now.
- Small VPS ($4-6/mo): more reliable than a home Pi, runs the code unchanged. Deferred: the move to take if the
  project gets traffic or uptime starts to matter.
- Port-forwarding the Pi: exposes the home IP and needs router changes. Rejected.
- Cloudflare Access on the god panel: not needed while inputs are blocked by origin, and it adds a login flow.

## Consequences
- Uptime = the Pi's power and home internet. Mike accepted: no down-alerts, no UPS. After a power cut, the game and
  the tunnel both come back on their own at boot.
- Viewers see data up to ~2s stale. Fine for a 5s tick.
- If the header check is ever removed, anyone on the internet can smite heroes. `test_public_visitors_are_read_only` guards it.
- The Pi's update script runs the full test suite (~15 min on a Pi 3B) before restarting.
