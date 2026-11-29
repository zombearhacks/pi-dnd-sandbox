# Pi DnD Sandbox

A never-ending, procedurally generated D&D-style world. Heroes vote on quests, roll d20s, die, and get replaced. Everything is logged to SQLite. A live pixel-art tracker (world map that follows the party, animated battles, hero portraits, the current quest's story) runs in any browser and fullscreen on a TV over HDMI. Buttons (web, keyboard, GPIO) let you meddle as a chaotic god.

No dependencies: Python 3.11+ standard library only.

## Run

```bash
python3 -m sandbox run                 # live sim + display at http://localhost:8080
python3 -m sandbox run --new --seed 42 # wipe the "main" save, new world
python3 -m sandbox run --save castle   # a separate save file (saves/castle.db)
python3 -m sandbox sim --ticks 20000   # headless, as fast as possible
python3 -m sandbox saves               # list saves
python3 tools/balance.py 20000 4       # balance report across 4 seeds
python3 -m unittest discover -s tests -t .
```

- Tracker: `/` (TV / kiosk). God panel: `/?panel=1` (phone). Charts: `/stats.html`.
- Keyboard (in the terminal, then Enter): `e` monsters, `l` loot, `b` bless, `r` recruit, `k` smite, `t` twist, `+`/`-` difficulty, `n`/`d` night/day, `m` motion, `s` speed.
- Speed: SLOW / NORMAL / FAST / TURBO (10s, 5s, 2s, 0.4s per step). The ⏩ button cycles it.
- API: `GET /api/state`, `GET /api/stats`, `GET /api/insights`, `POST /api/input {"kind": "loot", "target": "<hero name or id>"}`.

## Tweak

- `config.toml`: pacing, difficulty, economy, party size, GPIO pins.
- `data/*.toml`: classes, races, monsters, items, quests, names, world events. Restart to apply.

## How it works

```
 [sim clock] ─┐
 [keyboard]  ─┤
 [web panel] ─┼─> inbox ─> ENGINE (one step per tick) ─┬─> SQLite: append-only logs + state snapshot
 [GPIO]      ─┘   requests, not commands               └─> public state ─> web tracker / TV / LEDs
```

- Every roll, kill, gold change, quest, encounter, hero and input is a row. See `sandbox/store.py` for the schema.
- Logs and the state snapshot commit **in the same transaction** every `save_every_seconds`, so a power cut loses at most that window and never leaves logs and state out of sync. The RNG state is saved too, so a resumed world continues deterministically.
- Danger scales with level ("doom") so heroes die before level 20. Anyone who reaches the cap makes a fated last stand and goes on the memorial as a legend.
- Monsters that wipe a party become named nemeses; later boards offer "Avenge" quests to hunt them.
- Every quest has a story: a hook (why the giver needs it), each hero's vote and reason, and beats as it unfolds. Finished quests become chapters in the party's saga.
- Nightly upkeep gzips detail older than 14 days to `saves/archive/` and purges it; all-time stats survive via roll-ups (ADR 0004).
- Art is hand-authored 12x12 sprites in `web/sprites.js` (8 hero classes tinted by race, 10 monster bodies palette-swapped over 16 monsters) and procedural 8x8 terrain.

## Docs

- `docs/adr/`: architecture decisions.
- `deploy/`: systemd units, auto-update from GitHub, kiosk script (P3 drafts, untested on the Pi).
- Planning lives in the Obsidian vault: `Coding/Projects/Pi DnD Sandbox/`.
