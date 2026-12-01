# ADR 0005: Infinite world, generated on discovery; snapshot format v2; old saves archived

- Status: Accepted (Mike, 2026-11-29: "Infinite, grows on discovery" + "Fresh world"). **One-way**: changes the save format.
- Date: 2026-11-29

## Context
Mike wants heroes to sail across water and find islands and new land masses. The v1 world was a fixed 64x24 grid,
saved whole in every snapshot. Options were (a) a bigger fixed archipelago, or (b) an unbounded world that grows as
it is discovered. Mike chose (b), and a fresh world over migrating the 421-day v1 save.

## Decision
- **Terrain is a pure function of `(seed, x, y)`** (hash-based value noise: continents + detail + archipelago bumps,
  temperate home, frozen north, hot south). It is **never saved**; chunks (32x16 cells) are generated on first look
  and cached in memory (bounded).
- **What is saved** per world: seen-cells bitmask per chunk (hex), which chunks have been populated, locations,
  named landmasses (with sample cells so they can be recognised after a restart), nemeses, modifiers, relics.
- **Chunks are populated deterministically** from `Random(f"{seed}:{cx}:{cy}")` the first time any cell in them is
  seen, so towns and sites "appear" as the fog lifts, independent of the main RNG.
- **Landmasses** are identified by bounded flood-fill (6000 cells; bigger = "continent") and named on first sight,
  which logs a discovery.
- **Snapshot format 2** (`meta.format = 2`, `state.format = 2`). The engine refuses to load other formats.
  `python3 -m sandbox run` moves a v1 save to `saves/archive/<name>-v1-<timestamp>.db` and starts fresh.
- **Ships**: water is impassable without one; ships launch only from ports (towns on open sea, not lakes) or from
  where they last anchored. Party gold is pooled to buy and upgrade them.

## Alternatives considered
- Bigger fixed archipelago: bounded snapshots and simpler, but the world eventually runs out. Rejected by Mike.
- Saving generated terrain: makes snapshots grow with every chunk seen and wears the SD card. Rejected; regenerating
  is cheap (~25 µs/cell on the PC).
- Migrating v1 saves into the new world: possible (embed the old grid at the origin) but a lot of code for one save.
  Rejected; the v1 DB is archived, not deleted, so its history stays queryable.

## Consequences
- Snapshot size grows only with exploration: ~130 bytes of seen-mask per chunk visited plus locations. Months of
  play stay well under 1 MB.
- **Changing the terrain generator changes every world** (same seed, different map). Treat `world.py` noise and
  thresholds like a schema: bump `FORMAT` if they change, or worlds will shift under existing saves.
- Pathfinding over an unbounded grid is box-limited (margin 28-40 cells, 80k node cap). Very long or winding routes
  can fail; quests then abandon with "no way to reach it" and the party moves on. A stranded party builds a raft.
- `tests/test_engine.py` covers determinism, seen-map round-trip, home port, sailing to the frontier, and refusing
  old snapshots.
