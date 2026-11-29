import heapq

GLYPH = {"water": "~", "plains": ".", "forest": '"', "hills": "n", "mountain": "^"}
SITE_GLYPH = {"town": "#", "dungeon": ">", "cave": "o", "ruin": "%", "tower": "|", "crypt": "+", "lair": "&"}
STEP_COST = {"plains": 1, "forest": 2, "hills": 2, "mountain": 4}


def _smooth(t):
    return t * t * (3 - 2 * t)


def _noise(rng, w, h, octaves=4, base_cell=16):
    out = [[0.0] * w for _ in range(h)]
    amp, total = 1.0, 0.0
    for o in range(octaves):
        cell = max(2, base_cell >> o)
        grid = [[rng.random() for _ in range(w // cell + 2)] for _ in range(h // cell + 2)]
        for y in range(h):
            for x in range(w):
                gx, gy = x / cell, y / cell
                x0, y0 = int(gx), int(gy)
                fx, fy = _smooth(gx - x0), _smooth(gy - y0)
                top = grid[y0][x0] + (grid[y0][x0 + 1] - grid[y0][x0]) * fx
                bot = grid[y0 + 1][x0] + (grid[y0 + 1][x0 + 1] - grid[y0 + 1][x0]) * fx
                out[y][x] += (top + (bot - top) * fy) * amp
        total += amp
        amp *= 0.5
    lo = min(min(r) for r in out)
    hi = max(max(r) for r in out)
    return [[(v - lo) / (hi - lo) for v in row] for row in out]


class World:
    def __init__(self, width, height, terrain, locations, seen, nemeses=None, modifiers=None, next_loc=1):
        self.width = width
        self.height = height
        self.terrain = terrain
        self.locations = locations
        self.seen = seen
        self.nemeses = nemeses or []
        self.modifiers = modifiers or []
        self.next_loc = next_loc

    @classmethod
    def generate(cls, rng, cfg, namer):
        w, h = cfg["map_width"], cfg["map_height"]
        elev = _noise(rng, w, h)
        moist = _noise(rng, w, h, octaves=3, base_cell=8)
        terrain = []
        for y in range(h):
            row = []
            for x in range(w):
                dx, dy = (x - w / 2) / (w / 2), (y - h / 2) / (h / 2)
                e = elev[y][x] * 0.85 + 0.25 - (dx * dx + dy * dy) * 0.45
                if e < 0.30:
                    t = "water"
                elif e > 0.74:
                    t = "mountain"
                elif e > 0.62:
                    t = "hills"
                elif moist[y][x] > 0.55:
                    t = "forest"
                else:
                    t = "plains"
                row.append(t)
            terrain.append(row)
        world = cls(w, h, terrain, {}, [[False] * w for _ in range(h)])
        for _ in range(cfg["towns"]):
            world.place("town", namer.town(), rng, {"plains", "forest"}, spacing=8)
        for t in world.towns():
            world.seen[t["y"]][t["x"]] = True
        kinds = list(SITE_GLYPH)[1:]
        for i in range(cfg["sites"]):
            kind = kinds[i % len(kinds)]
            world.place(kind, namer.site(kind), rng, {"plains", "forest", "hills", "mountain"}, spacing=4)
        return world

    def place(self, kind, name, rng, allowed, spacing=4, near=None, tick=0):
        for attempt in range(400):
            if near and attempt < 300:
                x = max(1, min(self.width - 2, near[0] + rng.randint(-10, 10)))
                y = max(1, min(self.height - 2, near[1] + rng.randint(-5, 5)))
            else:
                x, y = rng.randrange(1, self.width - 1), rng.randrange(1, self.height - 1)
            if self.terrain[y][x] not in allowed:
                continue
            gap = spacing if attempt < 200 else 1
            if any(abs(l["x"] - x) + abs(l["y"] - y) < gap for l in self.locations.values()):
                continue
            loc = {"id": self.next_loc, "name": name, "kind": kind, "x": x, "y": y, "created_tick": tick,
                   "history": [], "deaths": 0, "visits": 0, "reputation": 0, "npcs": []}
            self.locations[loc["id"]] = loc
            self.next_loc += 1
            return loc
        return None

    def towns(self):
        return [l for l in self.locations.values() if l["kind"] == "town"]

    def sites(self):
        return [l for l in self.locations.values() if l["kind"] != "town"]

    def terrain_at(self, x, y):
        return self.terrain[y][x]

    def reveal(self, x, y, r):
        for yy in range(max(0, y - r), min(self.height, y + r + 1)):
            for xx in range(max(0, x - 2 * r), min(self.width, x + 2 * r + 1)):
                if ((xx - x) / 2) ** 2 + (yy - y) ** 2 <= r * r:
                    self.seen[yy][xx] = True

    def path(self, start, goal):
        dist = {start: 0}
        prev = {}
        pq = [(0, start)]
        while pq:
            d, cur = heapq.heappop(pq)
            if cur == goal:
                break
            if d > dist[cur]:
                continue
            x, y = cur
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if not (0 <= nx < self.width and 0 <= ny < self.height):
                    continue
                t = self.terrain[ny][nx]
                if t == "water" and (nx, ny) != goal:
                    continue
                nd = d + STEP_COST.get(t, 1)
                if nd < dist.get((nx, ny), 1e9):
                    dist[(nx, ny)] = nd
                    prev[(nx, ny)] = cur
                    heapq.heappush(pq, (nd, (nx, ny)))
        if goal not in prev and goal != start:
            return []
        out, cur = [], goal
        while cur != start:
            out.append(cur)
            cur = prev[cur]
        return out[::-1]

    def remember(self, loc_id, day, text, limit=8):
        loc = self.locations.get(loc_id)
        if loc:
            loc["history"] = (loc["history"] + [f"Day {day}: {text}"])[-limit:]

    def ascii(self, party_pos=None, fog=True):
        rows = []
        marks = {(l["x"], l["y"]): SITE_GLYPH[l["kind"]] for l in self.locations.values()}
        for y in range(self.height):
            row = []
            for x in range(self.width):
                if fog and not self.seen[y][x]:
                    row.append(" ")
                elif party_pos and (x, y) == tuple(party_pos):
                    row.append("@")
                else:
                    row.append(marks.get((x, y), GLYPH[self.terrain[y][x]]))
            rows.append("".join(row))
        return rows

    def to_dict(self):
        return {"width": self.width, "height": self.height, "terrain": self.terrain,
                "locations": list(self.locations.values()),
                "seen": ["".join("1" if s else "0" for s in row) for row in self.seen],
                "nemeses": self.nemeses, "modifiers": self.modifiers, "next_loc": self.next_loc}

    @classmethod
    def from_dict(cls, d):
        return cls(d["width"], d["height"], d["terrain"], {l["id"]: l for l in d["locations"]},
                   [[c == "1" for c in row] for row in d["seen"]], d["nemeses"], d["modifiers"], d["next_loc"])
