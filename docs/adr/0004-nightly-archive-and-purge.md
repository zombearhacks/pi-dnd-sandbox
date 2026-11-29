# ADR 0004: Nightly archive + purge of detail rows

- Status: Accepted (Mike, 2026-11-28: "zipped nightly... auto purges to older stuff")
- Date: 2026-11-28
- **One-way**: purged rows only survive in the gzip archive.

## Context
~24 MB per real day at fast speeds. Mike wants old data zipped and purged automatically.

## Decision
Once a day (after `retention.maintenance_hour`, default 4am), the engine:
1. Writes `rolls` and importance-0 `events` older than `retention.keep_days` (default 14 real days) to `saves/archive/<save>/<date>-<table>.jsonl.gz`.
2. Rolls `rolls` up into `rolls_rollup` (counts per hero/purpose/natural/band), so all-time dice stats stay exact via the `roll_counts` view.
3. Deletes those rows. Highlights (importance ≥ 1), kills, gold, quests, heroes, encounters, inputs are **never** purged.

Real days are tracked in `tick_marks` (first tick seen each calendar day), so speed changes don't affect retention.

## Consequences
- Live DB stops growing in the big tables; free pages get reused, so no VACUUM (avoids rewriting the whole file on the SD card).
- Per-roll detail older than 14 days lives only in the archive. Restoring means loading the `.jsonl.gz` back in.
- Archives still grow (~5–10x smaller than raw). Offloading them to GitHub/NAS is a later job.
