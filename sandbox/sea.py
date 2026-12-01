"""Ships, voyages, storms, shipwrecks, and discovering new land (ADR 0005)."""
import math

DIRS = ["east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"]


def compass(dx, dy):
    a = math.atan2(-dy, dx)
    return DIRS[round(a / (math.pi / 4)) % 8]


class SeaMixin:

    # ---------- the ship ----------

    def pooled_gold(self):
        return sum(h.gold for h in self.party if h.alive)

    def pay_pooled(self, amount, reason):
        """Everyone chips in, richest first, in proportion to what they have."""
        alive = sorted([h for h in self.party if h.alive], key=lambda h: -h.gold)
        total = max(1, self.pooled_gold())
        left = amount
        for i, h in enumerate(alive):
            share = left if i == len(alive) - 1 else min(h.gold, round(amount * h.gold / total))
            share = min(share, h.gold)
            self.give_gold(h, -share, reason)
            left -= share
        return left <= 0

    def shipyard(self, town):
        if not town.get("port"):
            return
        ships = self.c.items["ships"]
        if self.ship:
            missing = self.ship["max_hull"] - self.ship["hull"]
            if missing > 0:
                cost = missing * self.c.items["repair_cost"]
                if self.pooled_gold() >= cost:
                    self.pay_pooled(cost, "ship repair")
                    self.ship["hull"] = self.ship["max_hull"]
                    self.log(f"Shipwrights patch up {self.ship['name']} ({cost}g).", "town", 0)
            nxt = next((s for s in ships if s["tier"] == self.ship["tier"] + 1), None)
            if nxt and self.pooled_gold() >= nxt["cost"] * 1.4:
                self.pay_pooled(nxt["cost"], f"ship {nxt['kind']}")
                self.ship |= {"tier": nxt["tier"], "kind": nxt["kind"], "max_hull": nxt["hull"], "hull": nxt["hull"],
                              "cannons": nxt["cannons"]}
                self.log(f"⚓ The party trades up: {self.ship['name']} is refitted as a {nxt['kind']}!", "sea", 3)
            return
        first = ships[0]
        if self.pooled_gold() >= first["cost"] + 60 * len(self.party):
            self.pay_pooled(first["cost"], f"ship {first['kind']}")
            self.ship = {"name": self.namer.ship(), "tier": 1, "kind": first["kind"], "hull": first["hull"],
                         "max_hull": first["hull"], "cannons": first["cannons"], "anchor": None,
                         "day": self.day, "leagues": 0, "party_no": self.party_no}
            self.totals["ships"] += 1
            self.log(f"⚓ The party pools their gold and buys a {first['kind']} in {town['name']}. "
                     f"They name her {self.ship['name']}. The horizon is theirs.", "sea", 3)
            for h in self.party:
                h.note(self.day, f"Bought a ship, {self.ship['name']}, with the party.")

    def launch_points(self):
        pts = [(t["x"], t["y"]) for t in self.world.towns() if t.get("port")]
        if self.ship and self.ship.get("anchor"):
            pts.append(tuple(self.ship["anchor"]))
        return pts

    def route(self, goal, start=None):
        w, here, goal = self.world, tuple(start or self.pos), tuple(goal)
        launch = self.launch_points()
        path = w.path(here, goal, ship=bool(self.ship), launch=launch)
        if path or not self.ship:
            return path
        # Overland to a harbor first, then sail.
        ports = sorted((p for p in launch if p != here), key=lambda p: abs(p[0] - here[0]) + abs(p[1] - here[1]))
        for port in ports[:4]:
            leg1 = w.path(here, port)
            if not leg1:
                continue
            leg2 = w.path(port, goal, ship=True, launch=launch, margin=40)
            if leg2:
                return leg1 + leg2
        return []

    # ---------- voyages ----------

    def moved(self, prev, cur):
        """Called after every travel step to track the ship and the sea."""
        w = self.world
        was, now = w.is_water(*prev), w.is_water(*cur)
        if not self.ship:
            return
        if now:
            self.ship["anchor"] = None
            self.ship["leagues"] += 1
            self.totals["leagues"] += 1
            for h in self.party:
                if h.alive:
                    h.count("leagues")
            if not was:
                self.log(f"⛵ {self.ship['name']} puts out to sea.", "sea", 1)
        elif was:
            self.ship["anchor"] = list(cur)
            land = w.landmass(w.landmass_at(*cur))
            self.log(f"The party drops anchor and wades ashore{f' on {land['name']}' if land else ''}.", "sea", 1)

    def sea_event(self):
        """A roll for trouble on every step at sea. Returns True if it started a fight."""
        chance = 0.045 + self.mod("sea_danger") + (0.02 if self.is_night() else 0)
        if self.rng.random() >= chance:
            return False
        roll = self.rng.random()
        level = self.monster_level(self.party_level() + self.region() + int(self.mod("sea_level")))
        t = self.world.terrain_name(*self.pos)
        if roll < 0.45:
            mons = self.spawn_group(level, t)
            self.start_combat(mons, f"Something rises from the {t}", "travel")
            return True
        if roll < 0.57:
            mons = self.spawn_group(level, "cove") if self.rng.random() < 0.3 else [
                self.make_monster("pirate", level) for _ in range(self.rng.randint(2, 4))]
            for i, m in enumerate(mons):
                m["name"] = f"{m['name'].split(' ')[0]} {chr(65 + i)}"
            self.log(f"☠ A black sail on the horizon! Pirates close in on {self.ship['name']}.", "sea", 2)
            self.start_combat(mons, "Boarded by pirates", "travel")
            return True
        if roll < 0.90:
            self.sea_hazard()
            return False
        if roll < 0.95:
            alive = [h for h in self.party if h.alive]
            gold = self.rng.randint(10, 40) * self.party_level()
            for h in alive:
                self.give_gold(h, gold // len(alive), "flotsam")
            self.log(f"The lookout spots a drifting chest. Inside: {gold} gold and a soggy love letter.", "sea", 1)
            return False
        self.world.reveal(self.pos[0], self.pos[1], 9)
        self.log("From the crow's nest, the lookout sees far across the water.", "sea", 1)
        return False

    def sea_hazard(self):
        tpl = self.rng.choice(self.c.quests["sea"])
        if tpl["kind"] == "ice" and self.pos[1] > -40:
            tpl = self.c.quests["sea"][0]
        up = [h for h in self.party if h.standing] or [h for h in self.party if h.alive]
        if not up:
            return
        captain = max(up, key=lambda h: self.rules.skill_bonus(h, tpl["stat"]) + self.rules.effects(h).get("sea_legs", 0))
        dc = 11 + self.party_level() // 2 + self.region() + int(self.mod("sea_danger") * 10)
        bonus = self.rules.skill_bonus(captain, tpl["stat"]) + self.rules.effects(captain).get("sea_legs", 0)
        nat, total, band = self.check(captain, f"{tpl['stat']} check", bonus, dc)
        if tpl["kind"] == "storm":
            self.totals["storms"] += 1
            for h in up:
                h.count("storms")
        what = f"{captain.name} steers through {tpl['text']} ({tpl['stat'].upper()} {total} vs DC {dc})"
        if band in ("crit", "success"):
            self.log(f"🌊 {what}: clean through!", "sea", 1, hero=captain)
            if band == "crit":
                self.gain_xp(captain, 20 * self.party_level())
            return
        half = band == "close"
        hull = self.roll(tpl["hull"]) + self.region() * 2
        hull = max(1, hull // 2) if half else hull
        self.log(f"🌊 {what}: {'battered' if half else 'disaster'}! The hull takes {hull}.", "sea", 1 if half else 2,
                 hero=captain)
        for h in up:
            legs = self.rules.effects(h).get("sea_legs", 0)
            dmg = int((self.roll(tpl["fail"]) + self.party_level() // 3) * max(0.0, 1 - 0.25 * legs))
            if half:
                dmg //= 2
            if dmg > 0:
                self.damage_hero(h, dmg, cause=tpl["text"])
        self.resolve_downed()
        self.hull_damage(hull)

    def hull_damage(self, n):
        if not self.ship or n <= 0:
            return
        self.ship["hull"] -= n
        if self.ship["hull"] <= 0:
            self.shipwreck()

    def shipwreck(self):
        ship = self.ship
        self.totals["wrecks"] += 1
        self.ship = None
        w = self.world
        x, y = self.pos
        best = None
        for r in range(1, 40):
            for dx in range(-r, r + 1):
                for dy in (-r, r):
                    for c in ((x + dx, y + dy), (x + dy, y + dx)):
                        if not w.is_water(*c):
                            best = c
                            break
                    if best:
                        break
                if best:
                    break
            if best:
                break
        self.log(f"💥 SHIPWRECK! {ship['name']} breaks apart and goes down. The party clings to the wreckage...",
                 "sea", 3)
        for h in self.party:
            if not h.alive:
                continue
            h.count("wrecks")
            h.note(self.day, f"Survived the wreck of {ship['name']}.")
            legs = self.rules.effects(h).get("sea_legs", 0)
            self.give_gold(h, -int(h.gold * max(0.1, 0.3 - 0.05 * legs)), "lost at sea")
            if h.standing and self.rng.random() < 0.15 * max(0.0, 1 - 0.25 * legs):
                self.kill_hero(h, f"drowned when {ship['name']} sank")
        self.party = [h for h in self.party if h.alive]
        if best:
            self.pos = list(best)
            land = w.landmass(w.landmass_at(*best))
            where = f" on {land['name']}" if land else ""
            self.log(f"Half-drowned, the survivors wash up{where}.", "sea", 2)
        else:
            town = min(w.towns(), key=lambda t: abs(t["x"] - x) + abs(t["y"] - y))
            self.pos = [town["x"], town["y"]]
            self.log(f"Fishers from {town['name']} haul the survivors out of the sea.", "sea", 2)
        w.reveal(self.pos[0], self.pos[1], self.cfg["sim"]["reveal_radius"])
        if self.quest:
            self.quest["status"] = "failed" if self.quest["status"] == "active" else self.quest["status"]
            self.beat(f"{ship['name']} sank under them.")
        if self.phase == "combat":
            self.combat = None
        self.phase = "travel"
        self.head_to_town()

    def cannon_volley(self):
        if not self.ship or not self.ship.get("cannons") or not self.world.is_water(*self.pos):
            return
        foes = self.foes()
        if not foes:
            return
        shots = []
        for _ in range(self.ship["cannons"]):
            t = self.rng.choice(foes)
            dmg = self.roll("3d10") + self.party_level()
            t["hp"] -= dmg
            shots.append(f"{t['name']} {dmg}")
        self.log(f"💣 {self.ship['name']}'s cannons roar! ({', '.join(shots)})", "combat", 1)

    # ---------- discovery ----------

    def discovered(self, land):
        land["day"] = self.day
        land["by"] = f"Party #{self.party_no}"
        self.totals["discoveries"] += 1
        for h in self.party:
            if h.alive:
                h.count("discoveries")
                h.note(self.day, f"Was there when the party discovered {land['name']}.")
        size = "a vast new continent" if land["kind"] == "continent" else \
            "a tiny island" if land["size"] < 40 else "an island" if land["size"] < 400 else "a great island"
        self.log(f"🏝 LAND HO! Party #{self.party_no} discovers {land['name']}, {size}.", "discovery", 3)
        self.record("discoveries", self.totals["discoveries"], f"Party #{self.party_no}", land["name"])

    # ---------- expeditions ----------

    def make_expedition(self, town):
        cands = self.world.frontier((town["x"], town["y"]), self.rng, reach=18 + 3 * min(10, self.party_level()))
        target = next((c for c in cands[:4] if self.route(c, start=(town["x"], town["y"]))), None)
        if not target:
            return None
        level = self.party_level()
        d = compass(target[0] - town["x"], target[1] - town["y"])
        giver = self.pick_giver(town)
        hooks = [f"{giver.split(' the ')[0]} has charts with nothing on them {d} of {town['name']}. Nothing at all. "
                 f"They'd like that fixed.",
                 f"Sailors who go {d} of {town['name']} come back with strange fruit and stranger stories. "
                 f"{giver.split(' the ')[0]} wants the truth.",
                 f"A bottle washed up in {town['name']} with a map inside, pointing {d}. "
                 f"{giver.split(' the ')[0]} will pay for the voyage."]
        diff = min(5, 2 + self.region(target))
        return {"kind": "expedition", "title": f"Chart the waters {d} of {town['name']}", "difficulty": diff,
                "site_id": None, "target": list(target), "town_id": town["id"], "giver": giver, "steps": ["voyage"],
                "gold": int((30 + 15 * level) * diff * self.rng.uniform(0.9, 1.2)),
                "xp": int((40 + 30 * level) * diff), "idx": 0, "fails": 0, "status": "active", "nemesis": None,
                "story": {"hook": self.rng.choice(hooks), "why": [], "beats": []}}

    def reach_frontier(self):
        q = self.quest
        self.world.reveal(self.pos[0], self.pos[1], 10)
        found = self.totals["discoveries"] - q.get("disc_start", self.totals["discoveries"])
        extra = f", with {found} new land{'s' if found > 1 else ''} on the map" if found else ""
        self.log(f"The party charts the waters from horizon to horizon{extra}.", "sea", 2)
        self.beat(f"Reached the edge of the charts. {found} new lands found." if found else
                  "Reached the edge of the charts and found only open sea.")
        q["status"] = "complete"
        q["gold"] += 200 * self.party_level() * found
        self.head_to_town()
