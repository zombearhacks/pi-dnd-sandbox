# ADR 0002: SQLite, one file per save, append-only logs + state snapshots

- Status: Proposed (needs Mike's sign-off). **One-way-ish**: the schema is what all future analysis joins against.
- Date: 2026-11-28

## Context
Mike wants every roll and outcome kept for analysis, crash-proof resume, easy "new save", data accessible off the Pi, and low SD-card wear.

## Decision
- **One SQLite file per save** in `saves/<name>.db` (WAL mode). New save = new file.
- **Append-only fact tables**: `rolls`, `kills`, `gold`, `events`, `encounters`, `inputs`; plus `heroes`, `quests`, `locations` dimension tables. Keys line up for joins (`rolls.actor_id → heroes.id`, `*.quest_id → quests.id`, `kills.encounter_id → encounters.id`).
- **Live state is a JSON snapshot** (including the RNG state) written to `snapshots` **in the same transaction** as the buffered log rows, every `save_every_seconds` (default 30). Last 3 kept.

## Alternatives considered
- Event sourcing only (rebuild state by replaying events): elegant, but every rules change would break replay. Rejected.
- JSON files: no joins, painful at millions of rows. Rejected.
- Postgres on the Pi: too heavy for 1GB. Rejected.

## Consequences
- A power cut loses ≤30s, and logs and state never disagree.
- Growth (measured): ~24 MB per real day at 2s ticks, ~9 GB/year; `events` (the combat play-by-play) outweighs `rolls`. Fine on 128GB for years. If it matters: slower ticks, or a retention job that prunes importance-0 `events` older than N days (rolls/kills stay).
- Getting data off the Pi: copy the `.db` (safe while running in WAL with `sqlite3 .backup`), or a later sync job (to GitHub/GitLab/mmcclary.dev) exports from it.
- Schema changes need a small migration step once real data exists. Do that before the first long-running Pi deployment.
