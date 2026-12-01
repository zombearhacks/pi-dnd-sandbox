import json
import math
import queue
import random
import time

from .adventure import AdventureMixin
from .combat import CombatMixin
from .gods import GodsMixin
from .lore import LoreMixin
from .names import Namer
from .rules import Hero, Rules, STATS, parse_dice, xp_for_next
from .sea import SeaMixin
from .world import CH, CW, World

FORMAT = 2  # snapshot format (ADR 0005). Older saves are archived, not migrated.
TOTAL_KEYS = ("kills", "bosses", "gold_earned", "gold_spent", "quests_done", "quests_failed", "quests_abandoned",
              "deaths", "wipes", "nat20", "nat1", "rolls", "crits", "potions", "parties", "level_ups",
              "encounters", "world_events", "god_inputs", "legends", "heroes", "retired", "discoveries",
              "leagues", "ships", "wrecks", "storms", "relics", "goals")
VIEWS = ("overview", "map", "heroes", "battle", "saga", "hall")


class Engine(CombatMixin, AdventureMixin, GodsMixin, LoreMixin, SeaMixin):
    def __init__(self, content, store, seed=None, verbose=False):
        self.c = content
        self.cfg = content.cfg
        self.rules = Rules(content)
        self.store = store
        self.verbose = verbose
        self.inbox = queue.Queue()
        self.public = {}
        self.world_public = {"version": -1}
        self.last_save = time.monotonic()
        state = store.latest()
        if state and state.get("format") == FORMAT:
            self.load(state)
            self.log(f"The world stirs again after a long sleep. (resumed at tick {self.tick})", "system", 1)
        else:
            self.new_game(seed)
        self.publish()
        self.world_map()

    # ---------- lifecycle ----------

    def new_game(self, seed=None):
        seed = seed or self.cfg["sim"]["seed"] or random.randrange(1, 2**31)
        self.seed = seed
        self.rng = random.Random(seed)
        self.namer = Namer(self.rng, self.c.names)
        self.world = World(seed)
        self.hook_world()
        self.tick = 0
        self.day = 1
        self.minute = 8 * 60
        self.phase = "town"
        self.stage = "arrive"
        self.party = []
        self.recruits = []
        self.quest = None
        self.combat = None
        self.path = []
        self.dest_id = None
        self.dest_pos = None
        self.loc_id = None
        self.pos = [0, 0]
        self.ship = None
        self.totals = {k: 0 for k in TOTAL_KEYS}
        self.records = {}
        self.killers = {}
        self.memorial = []
        self.ticker = []
        self.highlights = []
        self.pending = []
        self.last_input = None
        self.difficulty = self.cfg["difficulty"]["level"]
        self.next_id = 1
        self.next_mid = 1
        self.party_no = 0
        self.night_override = None
        self.speed = self.cfg["sim"]["default_speed"]
        self.saga = []
        self.display = {"view": None, "seq": 0}
        self.store.meta("seed", seed)
        self.store.meta("format", FORMAT)
        self.store.meta("created", time.strftime("%Y-%m-%d %H:%M:%S"))
        self.log(f"A new world is born. Seed {seed}.", "system", 3)
        self.found_home()
        self.form_party()
        self.save()

    def hook_world(self):
        w = self.world
        w.namer = self.namer
        w.on_discover = self.discovered
        w.on_place = lambda loc: self.store.insert("locations", id=loc["id"], name=loc["name"], kind=loc["kind"],
                                                   x=loc["x"], y=loc["y"], created_tick=getattr(self, "tick", 0))

    def found_home(self):
        """Six towns and a handful of sites on the home landmass, all known from the start."""
        w = self.world
        towns = self.cfg["sim"]["towns"]
        start = min(((x, y) for x in range(-12, 13) for y in range(-6, 7) if not w.is_water(x, y)),
                    key=lambda c: abs(c[0]) + abs(c[1]), default=(0, 0))
        w.identify(start, quiet=True)
        allowed = {"s", "p", "f", "j", "d", "h", "n"}
        home = w.landmass_at(*start)
        coast = [(x, y) for x in range(start[0] - 40, start[0] + 41) for y in range(start[1] - 22, start[1] + 23)
                 if w.terrain_at(x, y) in allowed and w.landmass_at(x, y) == home and w.coastal(x, y)]
        self.rng.shuffle(coast)
        for cell in coast:  # two harbors, so the party can one day buy a ship
            if len([t for t in w.towns() if t["port"]]) >= 2:
                break
            w.place_at("town", cell, self.rng, spacing=12)
        while len(w.towns()) < towns:
            i = len(w.towns())
            if not w.place("town", self.namer.town(), self.rng, allowed, spacing=9, near=start, radius=18 + 3 * i):
                break
        for i in range(self.cfg["sim"]["sites"]):
            kind = ("dungeon", "cave", "ruin", "tower", "crypt", "lair")[i % 6]
            w.place(kind, self.namer.site(kind), self.rng, allowed | {"m", "x"}, spacing=4, near=start, radius=22)
        for t in w.towns():
            w.reveal(t["x"], t["y"], 2)
        for l in w.locations.values():
            w.landmass_at(l["x"], l["y"])

    def state(self):
        v, internal, g = self.rng.getstate()
        return {
            "format": FORMAT, "seed": self.seed, "rng": [v, list(internal), g], "tick": self.tick, "day": self.day,
            "minute": self.minute, "phase": self.phase, "stage": self.stage,
            "party": [h.to_dict() for h in self.party], "recruits": [h.to_dict() for h in self.recruits],
            "quest": self.quest, "combat": self.combat, "path": self.path, "dest_id": self.dest_id,
            "dest_pos": self.dest_pos, "loc_id": self.loc_id, "pos": self.pos, "ship": self.ship,
            "totals": self.totals, "records": self.records,
            "killers": self.killers, "memorial": self.memorial, "ticker": self.ticker,
            "highlights": self.highlights, "pending": self.pending, "last_input": self.last_input,
            "difficulty": self.difficulty, "next_id": self.next_id, "next_mid": self.next_mid,
            "party_no": self.party_no, "night_override": self.night_override,
            "speed": self.speed, "saga": self.saga, "display": self.display,
            "names_used": sorted(self.namer.used), "world": self.world.to_dict(),
        }

    def load(self, s):
        self.seed = s["seed"]
        self.rng = random.Random()
        v, internal, g = s["rng"]
        self.rng.setstate((v, tuple(internal), g))
        self.namer = Namer(self.rng, self.c.names, s["names_used"])
        self.world = World.from_dict(s["world"])
        self.hook_world()
        for k in ("tick", "day", "minute", "phase", "stage", "quest", "combat", "dest_id", "dest_pos", "loc_id",
                  "pos", "ship", "records", "killers", "memorial", "ticker", "highlights", "pending", "last_input",
                  "difficulty", "next_id", "next_mid", "party_no", "night_override", "speed", "saga", "display"):
            setattr(self, k, s[k])
        self.path = [tuple(p) for p in s["path"]]
        self.totals = {k: 0 for k in TOTAL_KEYS} | s["totals"]
        self.party = [Hero(**h) for h in s["party"]]
        self.recruits = [Hero(**h) for h in s["recruits"]]

    def save(self):
        for h in self.party:
            self.store_hero(h)
        self.store.save(self.tick, self.day, self.state())
        self.last_save = time.monotonic()

    # ---------- main loop ----------

    def step(self):
        self.tick += 1
        self.drain_inbox()
        self.maybe_world_event()
        handler = {"town": self.town_step, "travel": self.travel_step, "quest": self.quest_step,
                   "combat": self.combat_round, "wiped": self.wiped_step}[self.phase]
        handler()
        self.party = [h for h in self.party if h.alive] if self.phase != "combat" else self.party
        if self.phase not in ("combat", "wiped") and not any(h.alive for h in self.party):
            self.party_wiped("their wounds")
        self.publish()
        if self.tick % 6 == 0:
            self.world_map()

    def run(self, stop=None):
        save_s = self.cfg["sim"]["save_every_seconds"]
        nxt = time.monotonic()
        while not (stop and stop.is_set()):
            self.step()
            if time.monotonic() - self.last_save >= save_s:
                self.save()
                self.maintain()
            nxt += self.tick_seconds()
            delay = nxt - time.monotonic()
            if delay > 0:
                if stop:
                    stop.wait(delay)
                else:
                    time.sleep(delay)
            else:
                nxt = time.monotonic()
        self.save()

    def tick_seconds(self):
        speeds = self.cfg["sim"]["speeds"]
        return speeds[min(self.speed, len(speeds) - 1)]

    def maintain(self):
        from .retention import maintain
        maintain(self.store, self.cfg["retention"], self.tick, self.log)

    def simulate(self, ticks, save_every=500):
        for i in range(ticks):
            self.step()
            if i % save_every == 0:
                self.save()
        self.save()

    # ---------- time ----------

    def advance(self, minutes):
        self.minute += minutes
        while self.minute >= 24 * 60:
            self.minute -= 24 * 60
            self.new_day()

    def new_day(self):
        self.day += 1
        expired = [m for m in self.world.modifiers if m["until_day"] <= self.day]
        for m in expired:
            self.log(f"{m['name']} has passed.", "world", 2)
        self.world.modifiers = [m for m in self.world.modifiers if m["until_day"] > self.day]

    def is_night(self):
        if self.cfg["night"]["source"] == "sensor" or self.night_override is not None:
            return bool(self.night_override)
        return self.minute >= 20 * 60 or self.minute < 6 * 60

    def mod(self, key, default=0.0):
        total = default
        for m in self.world.modifiers:
            v = m["mods"].get(key)
            if v is None:
                continue
            total = total * v if key.endswith("_mult") else total + v
        return total

    def region(self, pos=None):
        """Far lands are deadlier and richer: +1 danger per ~70 cells from the origin, capped at 5."""
        x, y = pos or self.pos
        return min(5, int(math.hypot(x, y * 1.6) // 70))

    # ---------- dice ----------

    def roll(self, expr, crit=False):
        n, s = parse_dice(expr)
        n *= 2 if crit else 1
        return sum(self.rng.randint(1, s) for _ in range(n))

    def check(self, actor, purpose, bonus, target, ctx=None):
        is_hero = isinstance(actor, Hero)
        eff = self.rules.effects(actor) if is_hero else {}
        nat = self.rng.randint(1, 20)
        if nat == 1 and eff.get("reroll_ones"):
            nat = self.rng.randint(1, 20)
            actor.count("rerolls")
        bonus += eff.get("luck", 0)
        if is_hero and actor.blessed > 0:
            bonus += self.rng.randint(1, 4)
            actor.blessed -= 1
        total = nat + bonus
        if nat == 1:
            band = "fumble"
        elif nat >= eff.get("crit_range", 20):
            band = "crit"
        elif total >= target:
            band = "success"
        elif total >= target - 3:
            band = "close"
        else:
            band = "fail"
        ctx = ctx or {}
        self.store.insert("rolls", tick=self.tick, actor_kind="hero" if is_hero else "monster",
                          actor_id=actor.id, actor_name=actor.name, purpose=purpose, natural=nat, modifier=bonus,
                          total=total, target=target, band=band, quest_id=self.quest and self.quest.get("id"),
                          encounter_id=ctx.get("encounter_id"))
        self.totals["rolls"] += 1
        if is_hero:
            actor.count("rolls")
            actor.count("natsum", nat)
            if nat == 20:
                self.totals["nat20"] += 1
                actor.count("nat20")
            if nat == 1:
                self.totals["nat1"] += 1
                actor.count("nat1")
            if band == "crit":
                self.totals["crits"] += 1
                actor.count("crits")
            self.record("highest_roll", total, actor.name, f"{purpose} (nat {nat}{bonus:+d})")
        return nat, total, band

    # ---------- heroes ----------

    def new_hero(self, level=1):
        races = list(self.c.races)
        race = self.rng.choices(races, [self.c.races[r]["weight"] for r in races])[0]
        cls = self.rng.choice(list(self.c.classes))
        k = self.c.classes[cls]
        rolls = sorted((sum(sorted(self.rng.randint(1, 6) for _ in range(4))[1:]) for _ in STATS), reverse=True)
        order = [k["primary"], k["secondary"]] + [s for s in self.rng.sample(STATS, 6) if s not in (k["primary"], k["secondary"])]
        stats = {s: rolls[i] + self.c.races[race]["bonus"].get(s, 0) for i, s in enumerate(order)}
        h = Hero(id=self.next_id, name=self.namer.person(), race=race, cls=cls,
                 trait=self.rng.choice(self.c.names["traits"]), stats=stats, level=1,
                 weapon={"name": k["weapon"]["name"], "dice": k["weapon"]["dice"], "bonus": 0},
                 armor={"name": "Armor", "bonus": 0}, gold=self.rng.randint(10, 30),
                 joined_tick=self.tick, joined_day=self.day, party_no=self.party_no)
        self.next_id += 1
        self.rules.recalc(h)
        h.hp, h.mana = h.max_hp, h.max_mana
        for _ in range(1, max(1, level)):
            h.xp = xp_for_next(h.level)
            self.level_up(h, quiet=True)
        h.xp = 0
        h.hp, h.mana = h.max_hp, h.max_mana
        self.give_backstory(h)
        self.totals["heroes"] += 1
        self.store_hero(h)
        self.record("biggest_stat", self.rules.biggest_stat(h)[1], h.name, self.rules.biggest_stat(h)[0].upper())
        return h

    def describe(self, h):
        return f"{h.title} the {h.race} {h.cls}"

    def store_hero(self, h, fate=None, cause=None):
        row = dict(name=h.name, race=h.race, **{"class": h.cls}, trait=h.trait, party_no=h.party_no,
                   joined_tick=h.joined_tick, joined_day=h.joined_day, final_level=h.level,
                   final_state=json.dumps(h.to_dict()))
        if fate:
            row |= dict(ended_tick=self.tick, ended_day=self.day, fate=fate, cause=cause)
        self.store.upsert_hero(h.id, **row)

    def form_party(self):
        self.party_no += 1
        self.totals["parties"] += 1
        p = self.cfg["party"]
        home = [t for t in self.world.towns() if self.region((t["x"], t["y"])) <= 1] or self.world.towns()
        town = self.rng.choice(home)
        self.loc_id = town["id"]
        self.pos = [town["x"], town["y"]]
        self.world.reveal(*self.pos, self.cfg["sim"]["reveal_radius"])
        self.party = [self.new_hero(self.rng.randint(p["start_level_min"], p["start_level_max"]))
                      for _ in range(p["start_size"])]
        self.phase, self.stage = "town", "rest"
        self.quest = self.combat = None
        self.path, self.dest_id, self.dest_pos = [], None, None
        names = ", ".join(self.describe(h) for h in self.party)
        self.log(f"Party #{self.party_no} gathers in {town['name']}: {names}.", "party", 3)

    def party_level(self):
        alive = [h for h in self.party if h.alive] or self.party
        return max(1, round(sum(h.level for h in alive) / max(1, len(alive))))

    def gain_xp(self, h, xp):
        h.xp += int(xp)
        while h.alive and h.xp >= xp_for_next(h.level):
            self.level_up(h)

    def level_up(self, h, quiet=False):
        h.xp -= xp_for_next(h.level)
        h.level += 1
        if h.level % 4 == 0:
            k = self.rules.klass(h)
            for s in (k["primary"], k["secondary"]):
                h.stats[s] = min(20 + h.level // 4, h.stats[s] + 1)
        self.rules.recalc(h)
        if quiet:
            return
        self.totals["level_ups"] += 1
        stat, value = self.rules.biggest_stat(h)
        self.record("biggest_stat", value, h.name, stat.upper())
        self.record("highest_level", h.level, h.name, f"{h.race} {h.cls}")
        cap = self.cfg["difficulty"]["level_cap"]
        if h.level >= cap:
            self.log(f"★ {h.title} reaches level {cap}. Fate demands a last stand...", "legend", 3, hero=h)
            h.note(self.day, f"Reached level {cap} and walked out to meet fate.")
            self.totals["legends"] += 1
            self.kill_hero(h, "a fated last stand against the dark", fate="legend")
        else:
            self.log(f"▲ {h.name} reaches level {h.level}!", "level", 2 if h.level % 5 == 0 else 1, hero=h)
            if h.level % 5 == 0:
                h.note(self.day, f"Reached level {h.level}.")
            self.check_goal(h)

    def give_gold(self, h, amount, reason):
        amount = int(amount)
        if amount == 0:
            return
        h.gold += amount
        if amount > 0:
            h.count("gold_earned", amount)
            self.totals["gold_earned"] += amount
            self.record("most_gold", h.tally["gold_earned"], h.name, "earned in a lifetime")
        else:
            h.count("gold_spent", -amount)
            self.totals["gold_spent"] += -amount
        self.store.insert("gold", tick=self.tick, hero_id=h.id, amount=amount, reason=reason)

    def kill_hero(self, h, cause, killer=None, fate="died"):
        if not h.alive:
            return
        h.status = "dead"
        h.hp = 0
        days = self.day - h.joined_day
        if fate == "died":
            self.totals["deaths"] += 1
        h.note(self.day, {"died": f"Died: {cause}.", "legend": "Became a legend.", "retired": f"Retired: {cause}."}[fate])
        self.store_hero(h, fate=fate, cause=cause)
        self.memorial.append({"id": h.id, "name": h.title, "race": h.race, "cls": h.cls, "level": h.level,
                              "day": self.day, "days": days, "cause": cause, "kills": h.tally.get("kills", 0),
                              "fate": fate, "party_no": h.party_no})
        self.memorial = self.memorial[-80:]
        self.record("longest_lived", days, h.name, f"{days} days, {cause}")
        if killer:
            self.killers[killer] = self.killers.get(killer, 0) + 1
        if self.loc_id and fate == "died":
            self.world.locations[self.loc_id]["deaths"] += 1
            self.world.remember(self.loc_id, self.day, f"{h.name} fell to {cause}.")
        if fate == "died":
            self.log(f"☠ {self.describe(h)} (lvl {h.level}) has died: {cause}.", "death", 3, hero=h)
            self.mourn(h, killer)
        self.drop_relic(h, fate)
        self.beat(f"{h.name} {'died' if fate == 'died' else fate} ({cause}).")

    # ---------- records & log ----------

    def record(self, key, value, who, detail):
        cur = self.records.get(key)
        if cur is None or value > cur["value"]:
            self.records[key] = {"value": value, "who": who, "detail": detail, "day": self.day}

    def log(self, text, kind="info", imp=0, hero=None, data=None):
        ev = {"tick": self.tick, "day": self.day, "time": self.clock(), "kind": kind, "imp": imp, "text": text}
        self.store.insert("events", tick=self.tick, day=self.day, kind=kind, importance=imp, text=text,
                          hero_id=hero.id if hero else None, quest_id=self.quest and self.quest.get("id"),
                          location_id=self.loc_id, data=json.dumps(data) if data else None)
        self.ticker = (self.ticker + [ev])[-40:]
        if imp >= 2:
            self.highlights = (self.highlights + [ev])[-10:]
        if self.verbose:
            print(f"[D{self.day} {ev['time']}] {text}", flush=True)

    def clock(self):
        return f"{self.minute // 60:02d}:{self.minute % 60:02d}"

    # ---------- display ----------

    def phase_text(self):
        loc = self.world.locations.get(self.loc_id)
        dest = self.world.locations.get(self.dest_id)
        at_sea = self.world.is_water(*self.pos)
        if self.phase == "combat":
            return f"In battle: {self.combat['label']}"
        if self.phase == "travel":
            where = dest["name"] if dest else "uncharted waters"
            return f"{'Sailing' if at_sea else 'Travelling'} to {where}"
        if self.phase == "quest" and loc:
            return f"Delving into {loc['name']}"
        if self.phase == "town" and loc:
            return f"Resting in {loc['name']}"
        return "The world waits for new heroes"

    def hero_public(self, h):
        r = self.rules
        return {
            "id": h.id, "name": h.name, "title": h.titles[-1] if h.titles else "", "titles": h.titles,
            "race": h.race, "cls": h.cls, "trait": h.trait, "level": h.level,
            "xp": h.xp, "xp_next": xp_for_next(h.level), "hp": max(0, h.hp), "max_hp": h.max_hp,
            "mana": h.mana, "max_mana": h.max_mana, "gold": h.gold, "stats": h.stats, "ac": r.ac(h),
            "weapon": h.weapon, "armor": h.armor, "trinket": h.trinket and h.trinket["name"],
            "relic": h.relic and h.relic["name"], "potions": h.potions, "condition": h.condition(),
            "conds": h.conds, "blessed": h.blessed, "kills": h.tally.get("kills", 0),
            "days": self.day - h.joined_day, "nat20": h.tally.get("nat20", 0), "nat1": h.tally.get("nat1", 0),
            "goal": self.goal_public(h), "bonds": self.bonds_public(h),
        }

    def publish(self):
        loc = self.world.locations.get(self.loc_id)
        w = self.world
        x0, y0, tiles = w.window(self.pos[0], self.pos[1], 48, 28)
        seen_locs = [{"id": l["id"], "name": l["name"], "kind": l["kind"], "x": l["x"], "y": l["y"],
                      "deaths": l["deaths"], "visits": l["visits"], "port": l.get("port"),
                      "history": l["history"][-3:]}
                     for l in w.nearby(self.pos[0], self.pos[1], 30) if w.is_seen(l["x"], l["y"])]
        site = w.locations.get(self.loc_id)
        at_sea = w.is_water(*self.pos)
        scene = site["kind"] if site else ("sea" if at_sea else w.terrain_name(*self.pos))
        names = self.cfg["sim"]["speed_names"]
        q = self.quest
        self.public = {
            "tick": self.tick, "day": self.day, "time": self.clock(), "night": self.is_night(),
            "phase": self.phase, "phase_text": self.phase_text(), "location": loc and loc["name"],
            "pos": self.pos, "party": [self.hero_public(h) for h in self.party], "party_no": self.party_no,
            "recruits": len(self.recruits),
            "quest": q and {k: q.get(k) for k in ("title", "difficulty", "idx", "giver", "status", "kind", "gold", "story")}
                     | {"steps": len(q["steps"]), "plan": q["steps"],
                        "site": w.locations[q["site_id"]]["name"] if q.get("site_id") else "uncharted waters",
                        "town": w.locations.get(q.get("town_id"), {}).get("name")},
            "origin": [x0, y0], "tiles": tiles, "path": self.path[:120], "dest_id": self.dest_id,
            "dest_pos": self.dest_pos, "loc_id": self.loc_id, "at_sea": at_sea, "terrain": w.terrain_name(*self.pos),
            "region": self.region(), "ship": self.ship,
            "scene": scene, "speed": names[min(self.speed, len(names) - 1)], "saga": self.saga[-8:][::-1],
            "combat": self.combat and {"round": self.combat["round"], "label": self.combat["label"],
                                       "fx": self.combat.get("fx", []), "boss_intro": self.combat.get("boss_intro"),
                                       "monsters": [{k: m.get(k) for k in ("id", "name", "kind", "hp", "max_hp", "level",
                                                                            "boss", "abilities", "conds", "art", "pal")}
                                                    for m in self.combat["monsters"]]},
            "locations": seen_locs, "landmasses": [{k: m[k] for k in ("id", "name", "kind", "center", "day")}
                                                   for m in w.landmasses[-12:]],
            "ticker": self.ticker[-14:], "highlights": self.highlights[-6:], "totals": self.totals,
            "records": self.records, "memorial": self.memorial[-14:][::-1], "modifiers": w.modifiers,
            "difficulty": self.difficulty, "pending": [p["kind"] for p in self.pending],
            "last_input": self.last_input, "nemeses": w.nemeses[-6:],
            "relics": [{k: r.get(k) for k in ("name", "holder", "where", "lore")} for r in w.relics],
            "killers": sorted(self.killers.items(), key=lambda kv: -kv[1])[:5], "display": self.display,
            "world_version": w.version,
        }

    def world_map(self):
        """Everything the heroes have ever seen, for the full-screen map view. Cached by world.version."""
        w = self.world
        if self.world_public.get("version") == w.version:
            return self.world_public
        locs = [{"id": l["id"], "name": l["name"], "kind": l["kind"], "x": l["x"], "y": l["y"], "port": l.get("port"),
                 "deaths": l["deaths"]} for l in w.locations.values() if w.is_seen(l["x"], l["y"])]
        self.world_public = {"version": w.version, "cw": CW, "ch": CH, "chunks": w.seen_chunks(), "locations": locs,
                             "relics": [{"name": r["name"], "where": r.get("where")} for r in w.relics],
                             "landmasses": [{k: m[k] for k in ("id", "name", "kind", "center", "size", "day", "by")}
                                            for m in w.landmasses]}
        return self.world_public
