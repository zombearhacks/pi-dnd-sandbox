import json
import queue
import random
import time

from .adventure import AdventureMixin
from .combat import CombatMixin
from .gods import GodsMixin
from .names import Namer
from .rules import Hero, Rules, STATS, parse_dice, xp_for_next
from .world import World

TOTAL_KEYS = ("kills", "bosses", "gold_earned", "gold_spent", "quests_done", "quests_failed", "quests_abandoned",
              "deaths", "wipes", "nat20", "nat1", "rolls", "crits", "potions", "parties", "level_ups",
              "encounters", "world_events", "god_inputs", "legends", "heroes")


class Engine(CombatMixin, AdventureMixin, GodsMixin):
    def __init__(self, content, store, seed=None, verbose=False):
        self.c = content
        self.cfg = content.cfg
        self.rules = Rules(content)
        self.store = store
        self.verbose = verbose
        self.inbox = queue.Queue()
        self.public = {}
        self.last_save = time.monotonic()
        state = store.latest()
        if state:
            self.load(state)
            self.log(f"The world stirs again after a long sleep. (resumed at tick {self.tick})", "system", 1)
        else:
            self.new_game(seed)
        self.publish()

    # ---------- lifecycle ----------

    def new_game(self, seed=None):
        seed = seed or self.cfg["sim"]["seed"] or random.randrange(1, 2**31)
        self.seed = seed
        self.rng = random.Random(seed)
        self.namer = Namer(self.rng, self.c.names)
        self.world = World.generate(self.rng, self.cfg["sim"], self.namer)
        for loc in self.world.locations.values():
            self.store.insert("locations", id=loc["id"], name=loc["name"], kind=loc["kind"], x=loc["x"], y=loc["y"],
                              created_tick=0)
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
        self.loc_id = None
        self.pos = [0, 0]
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
        self.store.meta("seed", seed)
        self.store.meta("created", time.strftime("%Y-%m-%d %H:%M:%S"))
        self.log(f"A new world is born. Seed {seed}.", "system", 3)
        self.form_party()
        self.save()

    def state(self):
        v, internal, g = self.rng.getstate()
        return {
            "seed": self.seed, "rng": [v, list(internal), g], "tick": self.tick, "day": self.day,
            "minute": self.minute, "phase": self.phase, "stage": self.stage,
            "party": [h.to_dict() for h in self.party], "recruits": [h.to_dict() for h in self.recruits],
            "quest": self.quest, "combat": self.combat, "path": self.path, "dest_id": self.dest_id,
            "loc_id": self.loc_id, "pos": self.pos, "totals": self.totals, "records": self.records,
            "killers": self.killers, "memorial": self.memorial, "ticker": self.ticker,
            "highlights": self.highlights, "pending": self.pending, "last_input": self.last_input,
            "difficulty": self.difficulty, "next_id": self.next_id, "next_mid": self.next_mid,
            "party_no": self.party_no, "night_override": self.night_override,
            "speed": self.speed, "saga": self.saga,
            "names_used": sorted(self.namer.used), "world": self.world.to_dict(),
        }

    def load(self, s):
        self.seed = s["seed"]
        self.rng = random.Random()
        v, internal, g = s["rng"]
        self.rng.setstate((v, tuple(internal), g))
        self.namer = Namer(self.rng, self.c.names, s["names_used"])
        self.world = World.from_dict(s["world"])
        for k in ("tick", "day", "minute", "phase", "stage", "quest", "combat", "dest_id", "loc_id", "pos",
                  "records", "killers", "memorial", "ticker", "highlights", "pending", "last_input",
                  "difficulty", "next_id", "next_mid", "party_no", "night_override"):
            setattr(self, k, s[k])
        self.speed = s.get("speed", self.cfg["sim"]["default_speed"])
        self.saga = s.get("saga", [])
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
                          total=total, target=target, band=band, quest_id=self.quest and self.quest["id"],
                          encounter_id=ctx.get("encounter_id"))
        self.totals["rolls"] += 1
        if is_hero:
            actor.count("rolls")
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
        self.totals["heroes"] += 1
        self.store_hero(h)
        self.record("biggest_stat", self.rules.biggest_stat(h)[1], h.name, self.rules.biggest_stat(h)[0].upper())
        return h

    def describe(self, h):
        return f"{h.name} the {h.race} {h.cls}"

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
        town = self.rng.choice(self.world.towns())
        self.loc_id = town["id"]
        self.pos = [town["x"], town["y"]]
        self.world.reveal(*self.pos, self.cfg["sim"]["reveal_radius"])
        self.party = [self.new_hero(self.rng.randint(p["start_level_min"], p["start_level_max"]))
                      for _ in range(p["start_size"])]
        self.phase, self.stage = "town", "rest"
        self.quest = self.combat = None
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
            self.log(f"★ {h.name} reaches level {cap}. Fate demands a last stand...", "legend", 3, hero=h)
            self.totals["legends"] += 1
            self.kill_hero(h, "a fated last stand against the dark", fate="legend")
        else:
            self.log(f"▲ {h.name} reaches level {h.level}!", "level", 2 if h.level % 5 == 0 else 1, hero=h)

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
        self.totals["deaths"] += 1
        self.store_hero(h, fate=fate, cause=cause)
        self.memorial.append({"name": h.name, "race": h.race, "cls": h.cls, "level": h.level, "day": self.day,
                              "days": days, "cause": cause, "kills": h.tally.get("kills", 0), "fate": fate,
                              "party_no": h.party_no})
        self.memorial = self.memorial[-60:]
        self.record("longest_lived", days, h.name, f"{days} days, fell to {cause}")
        if killer:
            self.killers[killer] = self.killers.get(killer, 0) + 1
        if self.loc_id:
            self.world.locations[self.loc_id]["deaths"] += 1
            self.world.remember(self.loc_id, self.day, f"{h.name} fell to {cause}.")
        if fate != "legend":
            self.log(f"☠ {self.describe(h)} (lvl {h.level}) has died: {cause}.", "death", 3, hero=h)
        self.beat(f"{h.name} died ({cause}).")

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
        if self.phase == "combat":
            return f"In battle: {self.combat['label']}"
        if self.phase == "travel" and dest:
            return f"Travelling to {dest['name']}"
        if self.phase == "quest" and loc:
            return f"Delving into {loc['name']}"
        if self.phase == "town" and loc:
            return f"Resting in {loc['name']}"
        return "The world waits for new heroes"

    def publish(self):
        loc = self.world.locations.get(self.loc_id)
        r = self.rules
        party = []
        for h in self.party:
            party.append({
                "id": h.id, "name": h.name, "race": h.race, "cls": h.cls, "trait": h.trait, "level": h.level,
                "xp": h.xp, "xp_next": xp_for_next(h.level), "hp": max(0, h.hp), "max_hp": h.max_hp,
                "mana": h.mana, "max_mana": h.max_mana, "gold": h.gold, "stats": h.stats, "ac": r.ac(h),
                "weapon": h.weapon, "armor": h.armor, "trinket": h.trinket and h.trinket["name"],
                "potions": h.potions, "condition": h.condition(), "blessed": h.blessed,
                "kills": h.tally.get("kills", 0), "days": self.day - h.joined_day,
                "nat20": h.tally.get("nat20", 0), "nat1": h.tally.get("nat1", 0),
            })
        w = self.world
        seen_locs = [{"id": l["id"], "name": l["name"], "kind": l["kind"], "x": l["x"], "y": l["y"],
                      "deaths": l["deaths"], "visits": l["visits"], "history": l["history"][-3:]}
                     for l in w.locations.values() if w.seen[l["y"]][l["x"]]]
        letter = {"water": "w", "plains": "p", "forest": "f", "hills": "h", "mountain": "m"}
        tiles = ["".join(letter[t] if w.seen[y][x] else " " for x, t in enumerate(row)) for y, row in enumerate(w.terrain)]
        site = w.locations.get(self.loc_id)
        scene = site["kind"] if site else w.terrain_at(*self.pos)
        names = self.cfg["sim"]["speed_names"]
        self.public = {
            "tick": self.tick, "day": self.day, "time": self.clock(), "night": self.is_night(),
            "phase": self.phase, "phase_text": self.phase_text(), "location": loc and loc["name"],
            "pos": self.pos, "party": party, "party_no": self.party_no, "recruits": len(self.recruits),
            "quest": self.quest and {k: self.quest.get(k) for k in ("title", "difficulty", "idx", "giver", "status",
                                                                    "kind", "gold", "story")}
                     | {"steps": len(self.quest["steps"]), "plan": self.quest["steps"],
                        "site": w.locations[self.quest["site_id"]]["name"],
                        "town": w.locations.get(self.quest.get("town_id"), {}).get("name")},
            "tiles": tiles, "path": self.path[:80], "dest_id": self.dest_id, "loc_id": self.loc_id,
            "scene": scene, "speed": names[min(self.speed, len(names) - 1)], "saga": self.saga[-8:][::-1],
            "combat": self.combat and {"round": self.combat["round"], "label": self.combat["label"],
                                       "monsters": [{k: m[k] for k in ("name", "kind", "glyph", "hp", "max_hp", "level", "boss")}
                                                    for m in self.combat["monsters"]]},
            "map": self.world.ascii(self.pos), "locations": seen_locs,
            "ticker": self.ticker[-14:], "highlights": self.highlights[-6:], "totals": self.totals,
            "records": self.records, "memorial": self.memorial[-12:][::-1], "modifiers": self.world.modifiers,
            "difficulty": self.difficulty, "pending": [p["kind"] for p in self.pending],
            "last_input": self.last_input, "nemeses": self.world.nemeses[-5:],
            "killers": sorted(self.killers.items(), key=lambda kv: -kv[1])[:5],
        }
