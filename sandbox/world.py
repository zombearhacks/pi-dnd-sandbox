"""Infinite, chunked world (ADR 0005).

Terrain is a pure function of (seed, x, y), so it is never saved: only what the heroes have *seen*, the
places that exist, and the landmasses they have named. Chunks are generated lazily the first time anyone
looks at them, which is how new islands and continents appear out of the fog.
"""
import heapq
import math
import random
from collections import deque

CW, CH = 32, 16  # chunk size in cells

# One letter per terrain. Water first.
WATER = {"o", "w"}
NAME = {"o": "deep sea", "w": "sea", "s": "coast", "p": "plains", "f": "forest", "j": "jungle", "x": "swamp",
        "d": "desert", "h": "hills", "m": "mountain", "n": "tundra"}
TAGS = {  # what a monster's `terrain` list can match, per cell letter
    "o": {"sea", "deep sea"}, "w": {"sea"}, "s": {"coast", "plains"}, "p": {"plains"}, "f": {"forest"},
    "j": {"jungle", "forest"}, "x": {"swamp"}, "d": {"desert"}, "h": {"hills"}, "m": {"mountain"},
    "n": {"tundra", "mountain"},
}
STEP_COST = {"s": 1, "p": 1, "f": 2, "j": 3, "x": 3, "d": 2, "h": 2, "m": 4, "n": 3, "w": 1, "o": 1}
LAND_SITES = {"s", "p", "f", "j", "x", "d", "h", "m", "n"}
TOWN_LAND = {"s", "p", "f", "j", "d", "h", "n"}
SITE_GLYPH = {"town": "#", "dungeon": ">", "cave": "o", "ruin": "%", "tower": "|", "crypt": "+", "lair": "&",
              "temple": "T", "wreck": "W", "cove": "C", "pyramid": "A", "barrow": "B"}
BIOME_SITES = {  # site kinds that suit a biome (plus the generic ones)
    "d": ["pyramid", "ruin", "lair"], "j": ["temple", "ruin", "lair"], "x": ["crypt", "barrow", "temple"],
    "n": ["barrow", "cave", "tower"], "s": ["wreck", "cove", "ruin"], "m": ["cave", "lair", "dungeon"],
}
GENERIC_SITES = ["dungeon", "cave", "ruin", "tower", "crypt", "lair"]
LANDMASS_SCAN = 6000  # flood-fill limit; anything bigger is a continent


def _h(seed, x, y):
    n = (x * 374761393 + y * 668265263 + seed * 982451653) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFFFF) / 4294967296


def _vnoise(seed, x, y, cell):
    gx, gy = x / cell, y / cell
    x0, y0 = math.floor(gx), math.floor(gy)
    fx, fy = gx - x0, gy - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _h(seed, x0, y0), _h(seed, x0 + 1, y0)
    c, d = _h(seed, x0, y0 + 1), _h(seed, x0 + 1, y0 + 1)
    top = a + (b - a) * fx
    return top + (c + (d - c) * fx - top) * fy


def _fbm(seed, x, y, cell, octaves):
    total = amp = 0.0
    v = 0.0
    a = 1.0
    for o in range(octaves):
        v += _vnoise(seed + o * 101, x, y, max(2, cell >> o)) * a
        total += a
        a *= 0.5
    return v / total


def chunk_of(x, y):
    return x // CW, y // CH


class World:
    SEA = 0.50

    def __init__(self, seed, locations=None, seen=None, populated=None, landmasses=None, nemeses=None,
                 modifiers=None, relics=None, next_loc=1):
        self.seed = seed
        self.locations = locations or {}
        self.seen = seen or {}            # (cx, cy) -> int bitmask of seen cells
        self.populated = populated or set()
        self.landmasses = landmasses or []
        self.nemeses = nemeses or []
        self.modifiers = modifiers or []
        self.relics = relics or []
        self.next_loc = next_loc
        self._chunks = {}
        self._mass_of = {}                # cell -> landmass id (memory only)
        self._by_cell = {(l["x"], l["y"]): l for l in self.locations.values()}
        self.version = 0                  # bumps when the seen map changes (for /api/world)
        self.namer = None
        self.on_discover = None           # callback(landmass) set by the engine
        self.on_place = None              # callback(location) set by the engine

    # ---------- terrain ----------

    def elevation(self, x, y):
        s = self.seed
        cont = (_fbm(s, x, y, 128, 3) - 0.5) * 1.9 + 0.5
        detail = _fbm(s + 7, x, y, 20, 3)
        e = cont * 0.6 + detail * 0.4 - 0.02
        isl = _fbm(s + 97, x, y, 12, 2)  # archipelagos: sparse bumps that poke out of the sea
        if isl > 0.68:
            e += (isl - 0.68) * 1.5
        d = math.hypot(x / 34, y / 19)
        if d < 1:  # a guaranteed, mostly lowland home continent around the origin
            w = min(1.0, (1 - d) / 0.4)
            floor = self.SEA + 0.025 + (detail - 0.5) * 0.12 + 0.05 * (1 - d) + max(0, detail - 0.6) * 0.5
            e = e * (1 - w) + max(e, floor) * w
        return e

    def _cell(self, x, y):
        s = self.seed
        e = self.elevation(x, y)
        sea = self.SEA
        if e < sea - 0.05:
            return "o"
        if e < sea:
            return "w"
        # temperate at home, colder to the north (negative y), hotter to the south
        temp = 0.5 + y / 160 + (_fbm(s + 31, x, y, 48, 2) - 0.5) * 0.45 - max(0, e - sea - 0.1) * 0.9
        if e < sea + 0.012:
            return "n" if temp < 0.12 else "s"
        if e > sea + 0.15:
            return "n" if temp < 0.3 else "m"
        if e > sea + 0.09:
            return "n" if temp < 0.15 else "h"
        if temp < 0.15:
            return "n"
        moist = _fbm(s + 53, x, y, 24, 2)
        if temp > 0.78 and moist < 0.48:
            return "d"
        if temp > 0.68 and moist > 0.52:
            return "j"
        if moist > 0.66 and e < sea + 0.05:
            return "x"
        if moist > 0.5:
            return "f"
        return "p"

    def chunk(self, cx, cy):
        key = (cx, cy)
        rows = self._chunks.get(key)
        if rows is None:
            x0, y0 = cx * CW, cy * CH
            rows = ["".join(self._cell(x0 + i, y0 + j) for i in range(CW)) for j in range(CH)]
            self._chunks[key] = rows
            if len(self._chunks) > 4000:  # keep memory flat on the Pi
                for k in list(self._chunks)[:1000]:
                    del self._chunks[k]
        return rows

    def terrain_at(self, x, y):
        cx, cy = chunk_of(x, y)
        return self.chunk(cx, cy)[y - cy * CH][x - cx * CW]

    def terrain_name(self, x, y):
        return NAME[self.terrain_at(x, y)]

    def is_water(self, x, y):
        return self.terrain_at(x, y) in WATER

    # ---------- fog ----------

    def is_seen(self, x, y):
        cx, cy = chunk_of(x, y)
        m = self.seen.get((cx, cy), 0)
        return bool(m >> ((y - cy * CH) * CW + (x - cx * CW)) & 1)

    def reveal(self, x, y, r):
        new_land = []
        r2 = r * r
        for yy in range(y - r, y + r + 1):
            for xx in range(x - r, x + r + 1):
                if (xx - x) ** 2 + (yy - y) ** 2 > r2:
                    continue
                cx, cy = chunk_of(xx, yy)
                bit = 1 << ((yy - cy * CH) * CW + (xx - cx * CW))
                m = self.seen.get((cx, cy), 0)
                if m & bit:
                    continue
                self.seen[(cx, cy)] = m | bit
                self.version += 1
                if (cx, cy) not in self.populated:
                    self.populate(cx, cy)
                if self.terrain_at(xx, yy) not in WATER:
                    new_land.append((xx, yy))
        for cell in new_land:
            if not isinstance(self._mass_of.get(cell), int):
                self.identify(cell)

    # ---------- landmasses ----------

    def identify(self, cell, quiet=False, register=True):
        """Flood-fill the land around `cell` and return its landmass id. With register=False an unknown
        landmass gets a temporary tuple id and is not named (used for reachability checks on unseen land)."""
        cached = self._mass_of.get(cell)
        if cached is not None and (isinstance(cached, int) or not register):
            return cached
        seen, q = {cell}, deque([cell])
        while q and len(seen) < LANDMASS_SCAN:
            x, y = q.popleft()
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n not in seen and self.terrain_at(*n) not in WATER:
                    seen.add(n)
                    q.append(n)
        complete = not q
        known = None
        for c in seen:  # already identified this session?
            mid = self._mass_of.get(c)
            if isinstance(mid, int):
                known = self.landmass(mid)
                break
        if known is None:
            known = next((m for m in self.landmasses if any(tuple(c) in seen for c in m["samples"])), None)
        if known is None and not register:
            tmp = ("u", min(seen))
            for c in seen:
                self._mass_of[c] = tmp
            return tmp
        if known is None:
            xs = [c[0] for c in seen]
            ys = [c[1] for c in seen]
            kind = "island" if complete else "continent"
            name = self.namer.landmass(kind) if self.namer else f"Land {len(self.landmasses) + 1}"
            known = {"id": len(self.landmasses) + 1, "name": name, "kind": kind, "size": len(seen),
                     "center": [round(sum(xs) / len(xs)), round(sum(ys) / len(ys))], "samples": [],
                     "day": None, "by": None}
            self.landmasses.append(known)
            if self.on_discover and not quiet:
                self.on_discover(known)
        if len(known["samples"]) < 120:
            cells = sorted(seen)
            step = max(1, len(cells) // 6)
            known["samples"] += [list(c) for c in cells[::step][:6]]
        for c in seen:
            self._mass_of[c] = known["id"]
        if len(self._mass_of) > 60000:
            self._mass_of.clear()
        return known["id"]

    def landmass_at(self, x, y):
        if self.terrain_at(x, y) in WATER:
            return None
        return self.identify((x, y), register=False)

    def landmass(self, mid):
        return next((m for m in self.landmasses if m["id"] == mid), None)

    # ---------- places ----------

    def populate(self, cx, cy):
        """Deterministically seed a fresh chunk with towns and sites."""
        self.populated.add((cx, cy))
        rng = random.Random(f"{self.seed}:{cx}:{cy}")
        rows = self.chunk(cx, cy)
        land = [(cx * CW + i, cy * CH + j) for j, row in enumerate(rows) for i, t in enumerate(row) if t in LAND_SITES]
        if len(land) < 12 or abs(cx) + abs(cy) <= 2:
            return
        if len(land) > 60 and rng.random() < 0.30:
            spots = [c for c in land if self.terrain_at(*c) in TOWN_LAND]
            if spots:
                self.place_at("town", rng.choice(spots), rng, spacing=10)
        for _ in range(rng.choice((0, 1, 1, 2))):
            x, y = rng.choice(land)
            t = self.terrain_at(x, y)
            kind = rng.choice(BIOME_SITES.get(t, []) + GENERIC_SITES) if t in BIOME_SITES else rng.choice(GENERIC_SITES)
            self.place_at(kind, (x, y), rng, spacing=5)

    def place_at(self, kind, cell, rng, spacing=4):
        x, y = cell
        if any(abs(l["x"] - x) + abs(l["y"] - y) < spacing for l in self.nearby(x, y, spacing)):
            return None
        name = self.namer.town() if kind == "town" else self.namer.site(kind)
        return self.add_location(kind, name, x, y)

    def nearby(self, x, y, r):
        return [l for l in self.locations.values() if abs(l["x"] - x) <= r and abs(l["y"] - y) <= r]

    def add_location(self, kind, name, x, y, tick=0):
        loc = {"id": self.next_loc, "name": name, "kind": kind, "x": x, "y": y, "created_tick": tick,
               "history": [], "deaths": 0, "visits": 0, "reputation": 0, "npcs": [],
               "port": kind == "town" and self.coastal(x, y)}
        self.locations[loc["id"]] = loc
        self._by_cell[(x, y)] = loc
        self.next_loc += 1
        if self.on_place:
            self.on_place(loc)
        return loc

    def coastal(self, x, y):
        """Directly (not diagonally: movement is 4-way) next to water that reaches the open sea, not a lake."""
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if self.terrain_at(x + dx, y + dy) in WATER and self.open_water(x + dx, y + dy):
                return True
        return False

    def open_water(self, x, y, need=1500):
        seen, q = {(x, y)}, deque([(x, y)])
        while q:
            cx, cy = q.popleft()
            for n in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if n not in seen and self.terrain_at(*n) in WATER:
                    seen.add(n)
                    if len(seen) >= need:
                        return True
                    q.append(n)
        return False

    def place(self, kind, name, rng, allowed, spacing=4, near=(0, 0), radius=12, tick=0, same_land=True):
        home = self.landmass_at(*near) if same_land and not self.is_water(*near) else None
        for attempt in range(300):
            r = radius if attempt < 200 else radius * 2
            x, y = near[0] + rng.randint(-r, r), near[1] + rng.randint(-r // 2 - 1, r // 2 + 1)
            if self.terrain_at(x, y) not in allowed:
                continue
            gap = spacing if attempt < 150 else 1
            if any(abs(l["x"] - x) + abs(l["y"] - y) < gap for l in self.nearby(x, y, gap)):
                continue
            if home is not None and self.landmass_at(x, y) != home:
                continue
            return self.add_location(kind, name, x, y, tick)
        return None

    def at(self, x, y):
        return self._by_cell.get((x, y))

    def towns(self):
        return [l for l in self.locations.values() if l["kind"] == "town"]

    def sites(self):
        return [l for l in self.locations.values() if l["kind"] != "town"]

    def remember(self, loc_id, day, text, limit=8):
        loc = self.locations.get(loc_id)
        if loc:
            loc["history"] = (loc["history"] + [f"Day {day}: {text}"])[-limit:]

    # ---------- movement ----------

    def path(self, start, goal, ship=False, launch=(), margin=28, max_nodes=80000):
        """Cheapest route. Without a ship, water is off limits. With one, the party may only put to sea from a
        port or from wherever the ship is anchored, but can land anywhere."""
        start, goal = tuple(start), tuple(goal)
        if start == goal:
            return []
        launch = {tuple(p) for p in launch}
        x0, x1 = min(start[0], goal[0]) - margin, max(start[0], goal[0]) + margin
        y0, y1 = min(start[1], goal[1]) - margin, max(start[1], goal[1]) + margin
        dist = {start: 0}
        prev = {}
        pq = [(0, start)]
        n = 0
        while pq:
            d, cur = heapq.heappop(pq)
            if cur == goal:
                break
            if d > dist[cur]:
                continue
            n += 1
            if n > max_nodes:
                return []
            x, y = cur
            here_water = self.is_water(x, y)
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if not (x0 <= nx <= x1 and y0 <= ny <= y1):
                    continue
                t = self.terrain_at(nx, ny)
                if t in WATER:
                    if not ship:
                        continue
                    if not here_water and cur not in launch:
                        continue
                nd = d + STEP_COST.get(t, 1)
                if nd < dist.get((nx, ny), 1e18):
                    dist[(nx, ny)] = nd
                    prev[(nx, ny)] = cur
                    heapq.heappush(pq, (nd, (nx, ny)))
        if goal not in prev:
            return []
        out, cur = [], goal
        while cur != start:
            out.append(cur)
            cur = prev[cur]
        return out[::-1]

    def frontier(self, near, rng, reach=40):
        """Water cells past the edge of the known world, best first, for expeditions: sail out in a random
        direction until the charts run out, then keep going."""
        found = []
        for _ in range(16):
            a = rng.random() * math.tau
            dx, dy = math.cos(a), math.sin(a) * 0.7
            edge = None
            for r in range(4, 400, 3):
                x, y = round(near[0] + dx * r), round(near[1] + dy * r)
                if not self.is_seen(x, y):
                    edge = r
                    break
            if edge is None:
                continue
            for extra in range(reach // 2, reach + 1, 3):
                r = edge + extra
                x, y = round(near[0] + dx * r), round(near[1] + dy * r)
                if self.is_water(x, y):
                    found.append((-abs(extra - reach * 0.75) + rng.random() * 4, (x, y)))
                    break
        return [c for _, c in sorted(found, reverse=True)]

    # ---------- display ----------

    def window(self, cx, cy, w, h, fog=True):
        """Terrain letters for a w*h box centred on (cx, cy); unseen cells are spaces."""
        x0, y0 = cx - w // 2, cy - h // 2
        rows = []
        for y in range(y0, y0 + h):
            rows.append("".join(self.terrain_at(x, y) if not fog or self.is_seen(x, y) else " "
                                for x in range(x0, x0 + w)))
        return x0, y0, rows

    def seen_chunks(self):
        """{"cx,cy": rows} of every chunk with anything seen, unseen cells as spaces."""
        out = {}
        for (cx, cy), m in self.seen.items():
            if not m:
                continue
            rows = self.chunk(cx, cy)
            out[f"{cx},{cy}"] = ["".join(ch if m >> (j * CW + i) & 1 else " " for i, ch in enumerate(row))
                                 for j, row in enumerate(rows)]
        return out

    def ascii(self, cx=0, cy=0, w=64, h=24, fog=False):
        return self.window(cx, cy, w, h, fog)[2]

    # ---------- save ----------

    def to_dict(self):
        return {"seed": self.seed, "locations": list(self.locations.values()),
                "seen": {f"{cx},{cy}": format(m, "x") for (cx, cy), m in self.seen.items()},
                "populated": [f"{cx},{cy}" for cx, cy in sorted(self.populated)],
                "landmasses": self.landmasses, "nemeses": self.nemeses, "modifiers": self.modifiers,
                "relics": self.relics, "next_loc": self.next_loc}

    @classmethod
    def from_dict(cls, d):
        key = lambda k: tuple(int(v) for v in k.split(","))
        w = cls(d["seed"], {l["id"]: l for l in d["locations"]},
                {key(k): int(v, 16) for k, v in d["seen"].items()}, {key(k) for k in d["populated"]},
                d["landmasses"], d["nemeses"], d["modifiers"], d.get("relics", []), d["next_loc"])
        return w
