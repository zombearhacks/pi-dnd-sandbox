# Pi DnD Sandbox

A never-ending, procedurally generated D&D-style world. Heroes vote on quests, roll d20s, buy ships, sail off the edge of the map to find new islands, die, and get replaced. Everything is logged to SQLite. A live pixel-art tracker runs in any browser and fullscreen on a TV over HDMI, with six switchable views (overview, world map, hero spotlight, battle, saga, hall). Buttons (web, keyboard, GPIO) let you meddle as a chaotic god.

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

- Public (read-only, edge-cached): https://dnd.mmcclary.dev via a Cloudflare Tunnel from the Pi (ADR 0006). God buttons only work from the home network.
- Tracker: `/` (TV / kiosk: `/?tv` auto-cycles views). God panel: `/?panel=1` (phone). Charts: `/stats.html`.
- Views: tabs in the header, keys `1`-`6` / `←` `→`, `A` toggles auto-cycle, `↑` `↓` flip heroes. Click any hero to open their spotlight. A `view` input (god panel "📺 TV view", key `v`, or a GPIO button) switches every screen at once.
- Keyboard (in the terminal, then Enter): `e` monsters, `l` loot, `b` bless, `r` recruit, `k` smite, `t` twist, `w` storm, `+`/`-` difficulty, `n`/`d` night/day, `m` motion, `s` speed, `v` view.
- Speed: SLOW / NORMAL / FAST / TURBO (10s, 5s, 2s, 0.4s per step). The ⏩ button cycles it.
- API: `GET /api/state`, `/api/world`, `/api/hero/<id>`, `/api/chronicle`, `/api/bestiary`, `/api/roster`, `/api/stats`, `/api/insights`; `POST /api/input {"kind": "loot", "target": "<hero name or id>"}`.

## Tweak

- `config.toml`: pacing, difficulty, economy, party size, GPIO pins.
- `data/*.toml`: classes (12), races (14), monsters (47, with abilities and their own sprite palette), items (gear tiers, ships, trinkets, relics), quests (incl. sea quests and sea hazards), names, lore (backstories, dreams, epithets), world events. Restart to apply.

## How it works

```
 [sim clock] ─┐
 [keyboard]  ─┤
 [web panel] ─┼─> inbox ─> ENGINE (one step per tick) ─┬─> SQLite: append-only logs + state snapshot
 [GPIO]      ─┘   requests, not commands               └─> public state ─> web tracker / TV / LEDs
```

- Every roll, kill, gold change, quest, encounter, hero and input is a row. See `sandbox/store.py` for the schema.
- Logs and the state snapshot commit **in the same transaction** every `save_every_seconds`, so a power cut loses at most that window and never leaves logs and state out of sync. The RNG state is saved too, so a resumed world continues deterministically.
- The world is infinite and generated as it's discovered (ADR 0005): temperate home continent, frozen north, hot south, archipelagos everywhere. Danger and loot rise with distance from home.
- Ships: the party pools gold for a sloop, refits it up to a man-o'-war, sails to islands, weathers storms, fights pirates and krakens, and sometimes gets shipwrecked. Expeditions sail past the edge of the charts; every new landmass is named and logged.
- Heroes are people: backstory (origin, background, motive, flaw, quirk, a secret revealed after they're gone), a personal dream that steers their votes, earned epithets ("the Dragonslayer"), friendships and rivalries, a journal, and sometimes a retirement.
- Monsters have abilities (poison, burn, stun, petrify, fear, breath, summon, regen, multiattack, web, hull-smashing); heroes have conditions and ability riders.
- Relics are one of a kind. When a holder dies the relic is lost where they fell, and quest boards start offering to recover it.
- Danger scales with level ("doom") so heroes die before level 20. Anyone who reaches the cap makes a fated last stand and goes on the memorial as a legend.
- Monsters that wipe a party become named nemeses; later boards offer "Avenge" quests to hunt them.
- Every quest has a story: a hook (why the giver needs it), each hero's vote and reason, and beats as it unfolds. Finished quests become chapters in the party's saga.
- Nightly upkeep gzips detail older than 14 days to `saves/archive/` and purges it; all-time stats survive via roll-ups (ADR 0004).
- Art is hand-authored 12x12 sprites in `web/sprites.js` (12 hero classes tinted by race, 22 monster bodies palette-swapped from `data/monsters.toml`), procedural 8x8 terrain for 11 biomes with shoreline foam, weather, night lighting, and animated battle effects.

## Docs

- `docs/adr/`: architecture decisions.
- `deploy/`: systemd units (sim + 10-min auto-update from GitHub, both live on the Pi), cloudflared tunnel config, kiosk script (unused).
- `HANDOFF.md`: current state and next steps for a new session.
- Planning lives in the Obsidian vault: `Coding/Projects/Pi DnD Sandbox/`.
