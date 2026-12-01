import json

from .world import STEP_COST

REASONS = {"bold": "for the glory", "reckless": "for the thrill of it", "cautious": "because it looked survivable",
           "greedy": "for the gold", "pious": "because it was the right thing to do", "steady": "because it was the sensible job",
           "curious": "to see what's out there", "loyal": "because the others needed them"}
TRAIT_RISK = {"bold": 0.6, "reckless": 0.2, "cautious": 1.6, "greedy": 0.9, "pious": 1.0, "steady": 1.0,
              "curious": 0.8, "loyal": 1.0}


class AdventureMixin:

    # ---------- town ----------

    def town_step(self):
        self.advance(self.cfg["pacing"]["minutes_per_town_step"])
        stage = self.stage
        town = self.world.locations[self.loc_id]
        if stage == "arrive":
            town["visits"] += 1
            self.log(f"The party arrives in {town['name']}.", "town", 1)
            if self.ship and town.get("port"):
                self.ship["anchor"] = None
            self.turn_in(town)
            self.stage = "rest"
        elif stage == "rest":
            self.rest(town)
            self.town_social()
            self.stage = "shop"
        elif stage == "shop":
            self.shop(town)
            self.stage = "recruit"
        elif stage == "recruit":
            self.consider_retirement(town)
            self.recruit(town)
            self.stage = "board"
        else:
            self.quest_board(town)

    def turn_in(self, town):
        q = self.quest
        if not q or q["status"] != "complete":
            return
        alive = [h for h in self.party if h.alive]
        for h in alive:
            self.give_gold(h, q["gold"] // max(1, len(alive)), f"quest {q['id']}")
            h.count("quests")
            self.gain_xp(h, q["xp"] / max(1, len(alive)))
        giver_town = self.world.locations.get(q["town_id"], town)
        giver_town["reputation"] += 1
        self.totals["quests_done"] += 1
        self.store.update("quests", q["id"], status="done", ended_tick=self.tick, ended_day=self.day)
        self.log(f"✔ Quest complete: {q['title']}. {q['giver']} pays {q['gold']} gold.", "quest", 2)
        self.beat(f"{q['giver']} paid {q['gold']} gold. Done.")
        self.chapter("triumph")
        self.world.remember(town["id"], self.day, f"Party #{self.party_no} finished '{q['title']}'.")
        if q.get("relic"):
            rel = next((r for r in self.world.relics if r["name"] == q["relic"]), None)
            if rel and rel["holder"] is None:
                self.claim_relic(q["relic"], "recovered at last")
        self.quest = None
        self.after_combat_lore()

    def rest(self, town):
        needs = any(h.hp < h.max_hp or h.mana < h.max_mana or h.conds for h in self.party)
        if not needs:
            return
        free = town["reputation"] >= 3
        cost = self.cfg["economy"]["rest_cost"] + self.party_level()
        for h in self.party:
            if not free:
                self.give_gold(h, -min(h.gold, cost), "inn")
            h.hp, h.mana, h.uses, h.ward_used, h.conds = h.max_hp, h.max_mana, {}, 0, {}
            h.status = "fine"
        hours = (24 * 60 - self.minute + 7 * 60) % (24 * 60)
        self.advance(hours)
        self.log(f"The party rests at the inn{' (on the house)' if free else ''}.", "town", 0)

    def shop(self, town):
        eco = self.cfg["economy"]
        tiers = self.c.items["gear_tiers"]
        self.shipyard(town)
        saving = self.saving_for_ship()
        for h in self.party:
            for slot in ("weapon", "armor"):
                gear = getattr(h, slot)
                nxt = next((t for t in tiers if t["tier"] == gear.get("tier", 0) + 1), None)
                if nxt and saving and nxt["tier"] >= 3:
                    continue
                if nxt and h.gold >= nxt["cost"] + eco["potion_cost"] * 2:
                    self.give_gold(h, -nxt["cost"], f"{slot} tier {nxt['tier']}")
                    base = self.rules.klass(h)["weapon"]["name"] if slot == "weapon" else "Armor"
                    gear |= {"tier": nxt["tier"], "bonus": nxt["bonus"], "name": f"{nxt['prefix']} {base}"}
                    self.log(f"{h.name} buys {gear['name']}.", "town", 2 if nxt["tier"] >= 4 else 1, hero=h)
            while h.potions < eco["max_potions"] and h.gold >= eco["potion_cost"]:
                self.give_gold(h, -eco["potion_cost"], "potion")
                h.potions += 1
            if h.trait == "pious" and h.gold > 2500 and self.rng.random() < 0.3:
                gift = h.gold // 10
                self.give_gold(h, -gift, "temple tithe")
                town["reputation"] += 1
                h.blessed += 5
                self.log(f"{h.name} gives {gift} gold to the temple of {town['name']}. The priests bless them.", "town", 1, hero=h)
            elif h.trait in ("greedy", "reckless") and h.gold > 1500 and self.rng.random() < 0.15:
                bet = h.gold // 8
                won = self.rng.random() < 0.45
                self.give_gold(h, bet if won else -bet, "gambling")
                self.log(f"{h.name} {'wins' if won else 'loses'} {bet} gold at dice in {town['name']}.", "town", 1, hero=h)

    def saving_for_ship(self):
        return not self.ship and self.party_level() >= 4

    def port_journey(self, town):
        """Once they can afford a ship, the party wants to go where ships are sold."""
        if not self.saving_for_ship() or town.get("port"):
            return None
        if self.pooled_gold() < self.c.items["ships"][0]["cost"] + 60 * len(self.party):
            return None
        ports = [t for t in self.world.towns() if t.get("port") and self.reachable(t, town)]
        if not ports:
            return None
        dest = min(ports, key=lambda t: abs(t["x"] - town["x"]) + abs(t["y"] - town["y"]))
        return {"kind": "journey", "title": f"Journey to {dest['name']} to buy a ship", "difficulty": 1,
                "gold": 400, "xp": 0, "site_id": dest["id"]}

    def recruit(self, town):
        p = self.cfg["party"]
        joined = self.join_waiting_recruits()
        while len(self.party) < p["start_size"]:
            h = self.new_hero(max(1, self.party_level() + p["recruit_level_offset"]))
            self.party.append(h)
            joined.append(h)
        for h in joined:
            self.log(f"✚ {self.describe(h)} (lvl {h.level}, {h.trait}) joins the party in {town['name']}. "
                     f"A former {h.story['background']} from {h.story['origin']}, {h.story['motive']}.", "party", 2, hero=h)

    def join_waiting_recruits(self):
        joined = []
        while self.recruits and len(self.party) < self.cfg["party"]["max_size"]:
            h = self.recruits.pop(0)
            h.joined_tick, h.joined_day, h.party_no = self.tick, self.day, self.party_no
            self.party.append(h)
            joined.append(h)
        return joined

    # ---------- quests ----------

    def quest_board(self, town):
        n = 3 + (1 if town["reputation"] >= 3 else 0)
        options = [o for o in (self.make_quest(town) for _ in range(n)) if o]
        extra = [self.nemesis_quest(town), self.relic_quest(town)]
        if self.ship and town.get("port") and self.rng.random() < 0.5:
            extra.append(self.make_expedition(town))
        for e in extra:
            if e:
                options.append(e)
        journey = None
        others = [t for t in self.world.towns() if t["id"] != town["id"] and self.reachable(t, town)
                  and abs(t["x"] - town["x"]) + abs(t["y"] - town["y"]) < 90]
        journey = self.port_journey(town)
        if journey:
            options.append(journey)
        elif others and self.rng.random() < 0.2:
            dest = self.rng.choice(others)
            journey = {"kind": "journey", "title": f"Journey to {dest['name']}", "difficulty": 1,
                       "gold": 0, "xp": 0, "site_id": dest["id"]}
            options.append(journey)
        if not options:
            self.log("The quest board is empty today.", "quest", 0)
            return
        votes = {h.name: self.vote(h, options) for h in self.party}
        tally = {}
        for i in votes.values():
            tally[i] = tally.get(i, 0) + 1
        top = max(tally.values())
        tied = [i for i, c in tally.items() if c == top]
        speaker = max(self.party, key=lambda h: h.stats["cha"])
        choice = votes[speaker.name] if votes[speaker.name] in tied else tied[0]
        pick = options[choice]
        split = "-".join(str(c) for c in sorted(tally.values(), reverse=True))
        board = " | ".join(f"{o['title']} (D{o['difficulty']})" for o in options)
        self.log(f"Quest board: {board}", "quest", 0)
        for h in self.party:
            if votes[h.name] != choice and h is not speaker and self.rng.random() < 0.25:
                self.bond(h, speaker, -1)
        if pick is journey:
            self.log(f"The party votes {split} to {pick['title'].lower()}.", "quest", 1)
            self.set_course(pick["site_id"])
            return
        pick["votes"] = {name: options[i]["title"] for name, i in votes.items()}
        by_name = {h.name: h for h in self.party}
        pick["story"]["why"] = [
            f"{name} voted for it {REASONS.get(by_name[name].trait, '')}." if i == choice else
            f"{name} wanted \"{options[i]['title']}\" but was outvoted."
            for name, i in votes.items()]
        self.accept_quest(pick, town, split)

    def reachable(self, loc, town):
        if self.ship:
            return True
        w = self.world
        return w.landmass_at(loc["x"], loc["y"]) == w.landmass_at(town["x"], town["y"])

    def make_quest(self, town):
        sea_ok = bool(self.ship)
        tpls = [t for t in self.c.quests["quests"] if sea_ok or not t.get("sea")]
        tpl = self.rng.choice(tpls)
        diff = self.rng.randint(1, 5)
        level = self.party_level()
        site = self.pick_site(town, far=tpl.get("sea", False))
        if not site:
            return None
        region = self.region((site["x"], site["y"]))
        kind = self.pick_kind(level + diff - 2 + region, self.site_terrain(site))
        giver = self.pick_giver(town)
        npc = self.namer.person()
        fill = dict(monster=kind, site=site["name"], npc=npc, town=town["name"], giver=giver.split(" the ")[0],
                    item=self.rng.choice(self.c.quests["artifacts"]), relation=self.rng.choice(self.c.quests["relations"]))
        title = tpl["title"].format(**fill)
        hook = self.rng.choice(tpl["hooks"]).format(**fill)
        steps = 2 + diff // 2 + self.rng.randint(0, 1)
        eco = self.cfg["economy"]
        overseas = not self.same_land(site, town)
        mult = (1 + 0.35 * region) * (1.4 if overseas else 1.0)
        gold = int((15 + 12 * level) * diff * self.rng.uniform(0.8, 1.2) * eco["loot_mult"] * mult)
        xp = int((30 + 25 * level) * diff * eco["xp_mult"] * mult)
        return {"kind": tpl["kind"], "title": title, "difficulty": min(5, diff + region), "site_id": site["id"],
                "town_id": town["id"], "giver": giver, "steps": self.plan_steps(tpl, steps), "gold": gold,
                "xp": xp, "idx": 0, "fails": 0, "status": "active", "nemesis": None, "region": region,
                "story": {"hook": hook, "why": [], "beats": []}}

    def same_land(self, a, b):
        w = self.world
        return w.landmass_at(a["x"], a["y"]) == w.landmass_at(b["x"], b["y"])

    def site_terrain(self, site):
        return site["kind"] if site["kind"] in ("dungeon", "cave", "ruin", "tower", "crypt", "lair", "temple", "wreck",
                                                "cove", "pyramid", "barrow") else self.world.terrain_name(site["x"], site["y"])

    def nemesis_quest(self, town):
        level = self.party_level()
        able = [n for n in self.world.nemeses if n["level"] <= level + 2
                and self.c.monsters[n["kind"]]["min"] <= level + 3]
        if not able or self.rng.random() > 0.3:
            return None
        nem = self.rng.choice(able)
        site = self.world.locations.get(nem["location_id"]) or self.pick_site(town)
        if not site or site["kind"] == "town" or not self.reachable(site, town):
            site = self.pick_site(town)
        if not site:
            return None
        tpl = {"mix": {"combat": 2, "obstacle": 1}, "final": "boss"}
        giver = self.pick_giver(town)
        hook = (f"{nem['name']} slew {', '.join(nem['victims'][-3:])}. {giver.split(' the ')[0]} is offering coin "
                f"to whoever finally ends it, and the dead deserve better.")
        return {"story": {"hook": hook, "why": [], "beats": []}, "kind": "avenge",
                "title": f"Avenge {nem['victims'][-1]}: hunt {nem['name']}", "difficulty": 3,
                "site_id": site["id"], "town_id": town["id"], "giver": giver,
                "steps": self.plan_steps(tpl, 3), "gold": int((40 + 20 * level) * 4), "xp": int((50 + 35 * level) * 4),
                "idx": 0, "fails": 0, "status": "active", "nemesis": nem["id"]}

    def relic_quest(self, town):
        lost = [r for r in self.world.relics if r["holder"] is None and r.get("where")]
        if not lost or self.rng.random() > 0.3:
            return None
        rel = self.rng.choice(lost)
        site = self.world.locations.get(rel["where"])
        if not site or not self.reachable(site, town):
            return None
        level = self.party_level()
        giver = self.pick_giver(town)
        fallen = rel["history"][-1].split(" with ")[-1].split(" at ")[0] if " with " in rel["history"][-1] else "a hero"
        hook = f"{rel['name']} was lost in {site['name']} with {fallen}. \"{rel['lore']}\" It should not lie in the dark."
        tpl = {"mix": {"combat": 2, "trap": 1, "puzzle": 1}, "final": "boss"}
        return {"story": {"hook": hook, "why": [], "beats": []}, "kind": "relic", "title": f"Recover {rel['name']}",
                "difficulty": 4, "site_id": site["id"], "town_id": town["id"], "giver": giver,
                "steps": self.plan_steps(tpl, 4), "gold": int((30 + 15 * level) * 3), "xp": int((50 + 35 * level) * 4),
                "idx": 0, "fails": 0, "status": "active", "nemesis": None, "relic": rel["name"]}

    def plan_steps(self, tpl, n):
        kinds, weights = zip(*tpl["mix"].items())
        return [self.rng.choices(kinds, weights)[0] for _ in range(n - 1)] + [tpl["final"]]

    def pick_site(self, town, far=False):
        w = self.world
        tx, ty = town["x"], town["y"]
        radius = 60 if (far or self.ship) else 40
        pool = [s for s in w.nearby(tx, ty, radius) if s["kind"] != "town" and self.reachable(s, town)]
        if far:
            pool = [s for s in pool if not self.same_land(s, town)] or pool
        pool.sort(key=lambda s: abs(s["x"] - tx) + abs(s["y"] - ty))
        if pool and (self.rng.random() < 0.75 or far):
            site = self.rng.choice(pool[:8])
            if self.ship and not self.same_land(site, town):  # overseas: make sure a ship can actually get there
                opts = self.rng.sample(pool[:8], min(3, len(pool[:8])))
                site = next((s for s in opts if self.same_land(s, town) or self.route((s["x"], s["y"]), start=(tx, ty))), None)
                if not site:
                    return None
            if not w.is_seen(site["x"], site["y"]):
                w.reveal(site["x"], site["y"], 1)
                self.log(f"Rumors in {town['name']} speak of {site['name']}.", "world", 1)
            return site
        kind = self.rng.choice(["dungeon", "cave", "ruin", "tower", "crypt", "lair"])
        loc = w.place(kind, self.namer.site(kind), self.rng, {"p", "f", "h", "m", "j", "x", "d", "n", "s"},
                      spacing=3, near=(tx, ty), radius=14, tick=self.tick)
        if not loc:
            return pool[0] if pool else None
        w.reveal(loc["x"], loc["y"], 1)
        self.log(f"Rumors speak of a new place: {loc['name']}.", "world", 1)
        return loc

    def pick_giver(self, town):
        if town["npcs"] and self.rng.random() < 0.6:
            npc = self.rng.choice(town["npcs"])
        else:
            npc = {"name": self.namer.person(), "role": self.rng.choice(self.c.names["npc_roles"])}
            town["npcs"] = (town["npcs"] + [npc])[-8:]
        return f"{npc['name']} the {npc['role']}"

    def vote(self, h, options):
        health = sum(a.hp for a in self.party) / max(1, sum(a.max_hp for a in self.party))
        risk_w = TRAIT_RISK.get(h.trait, 1.0)
        g = h.goal or {}
        best, best_score = 0, -1e9
        for i, o in enumerate(options):
            reward = (o["gold"] * (1.6 if h.trait == "greedy" else 1.0) + o["xp"]) / (100 + 60 * h.level)
            risk = o["difficulty"] * risk_w * (1.5 - health)
            bonus = 1.5 if (h.trait == "pious" and o["kind"] in ("avenge", "investigate", "rescue")) else 0
            bonus += 0.6 if o["kind"] in ("avenge", "relic") else 0
            bonus += 0.8 if o["kind"] == "journey" and h.trait in ("bold", "reckless") else 0
            bonus += 1.2 if o["kind"] == "expedition" and (h.trait == "curious" or g.get("kind") in ("discover", "sail")) else 0
            bonus += 1.0 if o["kind"] in ("plunder", "salvage") and g.get("kind") in ("gold", "relic") else 0
            bonus += 1.0 if o["kind"] == "relic" and g.get("kind") == "relic" else 0
            bonus += 0.8 if g.get("kind") == "slay" and g.get("target", "~") in o["title"].lower() else 0
            score = reward - risk + bonus + self.rng.uniform(-1, 1)
            if score > best_score:
                best, best_score = i, score
        return best

    def accept_quest(self, q, town, split):
        q["id"] = self.store.insert("quests", title=q["title"], kind=q["kind"], difficulty=q["difficulty"],
                                    town_id=town["id"], site_id=q["site_id"], giver=q["giver"],
                                    steps=len(q["steps"]), status="active", started_tick=self.tick,
                                    started_day=self.day, reward_gold=q["gold"], reward_xp=q["xp"],
                                    votes=json.dumps(q.get("votes", {})))
        q["disc_start"] = self.totals["discoveries"]
        self.quest = q
        self.log(f"The party votes {split}: \"{q['title']}\" (difficulty {q['difficulty']}, "
                 f"{q['gold']}g) from {q['giver']}.", "quest", 2)
        if q.get("target"):
            self.beat(f"Set sail from {town['name']} for the edge of the charts.")
            if not self.set_course_pos(q["target"]):
                self.abandon_quest("no route")
            return
        self.beat(f"Set out from {town['name']} for {self.world.locations[q['site_id']]['name']}.")
        if not self.set_course(q["site_id"]):
            self.abandon_quest("no route")

    def beat(self, text):
        if self.quest and "story" in self.quest:
            self.quest["story"]["beats"] = (self.quest["story"]["beats"] + [f"D{self.day}: {text}"])[-14:]

    def chapter(self, outcome):
        q = self.quest
        if not q or "story" not in q:
            return
        names = ", ".join(h.name.split()[0] for h in self.party if h.alive) or "no one"
        self.saga = (self.saga + [{"day": self.day, "party_no": self.party_no, "title": q["title"], "outcome": outcome,
                                   "hook": q["story"]["hook"], "survivors": names, "kind": q["kind"],
                                   "beats": q["story"]["beats"][-6:]}])[-40:]

    def set_course(self, loc_id):
        dest = self.world.locations[loc_id]
        ok = self.set_course_pos((dest["x"], dest["y"]))
        self.dest_id = loc_id
        return ok

    def set_course_pos(self, pos):
        self.path = self.route(pos)
        self.dest_id = None
        self.dest_pos = list(pos)
        self.phase = "travel"
        self.stage = "arrive"
        self.loc_id = None
        return bool(self.path) or tuple(pos) == tuple(self.pos)

    # ---------- travel ----------

    def travel_step(self):
        if self.pending_encounter():
            return
        if not self.path:
            return self.arrive()
        prev = tuple(self.pos)
        x, y = self.path.pop(0)
        self.pos = [x, y]
        t = self.world.terrain_at(x, y)
        self.advance(self.cfg["pacing"]["minutes_per_travel_step"] * STEP_COST.get(t, 1))
        self.world.reveal(x, y, self.cfg["sim"]["reveal_radius"] + (2 if self.world.is_water(x, y) else 0))
        self.moved(prev, (x, y))
        if self.phase != "travel":
            return
        if self.world.is_water(x, y):
            if self.path:
                self.sea_event()
            return
        chance = self.cfg["pacing"]["travel_encounter_chance"] + self.mod("travel_encounter")
        chance += 0.05 if self.is_night() else 0
        if self.path and self.rng.random() < chance:
            mons = self.spawn_group(self.monster_level(self.party_level() + self.region()), self.world.terrain_name(x, y))
            self.start_combat(mons, f"Ambushed on the road ({self.world.terrain_name(x, y)})", "travel")

    def arrive(self):
        dest = self.world.locations.get(self.dest_id) if self.dest_id else None
        if dest and tuple(self.pos) != (dest["x"], dest["y"]):
            if not self.set_course(dest["id"]):
                return self.stranded()
            return
        if dest is None:
            if self.quest and self.quest.get("target") and self.quest["status"] == "active":
                if tuple(self.pos) == tuple(self.quest["target"]):
                    return self.reach_frontier()
                if self.set_course_pos(self.quest["target"]):
                    return
            return self.head_to_town()
        self.loc_id = dest["id"]
        if dest["kind"] == "town":
            self.phase, self.stage = "town", "arrive"
        elif self.quest and self.quest.get("site_id") == dest["id"] and self.quest["status"] == "active":
            dest["visits"] += 1
            self.phase = "quest"
            self.log(f"The party reaches {dest['name']}.", "quest", 1)
            self.beat(f"Reached {dest['name']}.")
        else:
            self.head_to_town()

    def head_to_town(self):
        w = self.world
        here = self.pos
        if self.quest and self.quest["status"] == "complete":
            target = w.locations[self.quest["town_id"]]
            if self.set_course(target["id"]):
                return
        towns = sorted(w.towns(), key=lambda t: abs(t["x"] - here[0]) + abs(t["y"] - here[1]))
        for t in towns[:6]:
            if self.set_course(t["id"]) or (t["x"], t["y"]) == tuple(here):
                return
        self.stranded()

    def stranded(self):
        """No way home: the party lashes together a raft."""
        w = self.world
        land = w.landmass(w.landmass_at(*self.pos)) if not w.is_water(*self.pos) else None
        self.log(f"The party is stranded{' on ' + land['name'] if land else ''}. They spend days lashing together a raft.",
                 "sea", 2)
        self.advance(3 * 24 * 60)
        self.ship = {"name": "a ramshackle raft", "tier": 0, "kind": "raft", "hull": 14, "max_hull": 14, "cannons": 0,
                     "anchor": list(self.pos), "day": self.day, "leagues": 0, "party_no": self.party_no}
        here = self.pos
        for t in sorted(w.towns(), key=lambda t: abs(t["x"] - here[0]) + abs(t["y"] - here[1]))[:6]:
            if self.set_course(t["id"]):
                return
        town = min(w.towns(), key=lambda t: abs(t["x"] - here[0]) + abs(t["y"] - here[1]))
        self.log(f"A passing trader takes pity and carries the party to {town['name']}.", "sea", 2)
        self.pos = [town["x"], town["y"]]
        self.ship = None
        self.loc_id = town["id"]
        self.phase, self.stage = "town", "arrive"

    def pending_encounter(self):
        for p in self.pending:
            if p["kind"] in ("encounter", "ambush"):
                self.pending.remove(p)
                t = self.world.terrain_name(*self.pos)
                level = self.monster_level(self.party_level() + (1 if p["kind"] == "encounter" else 0))
                self.start_combat(self.spawn_group(level, t), "⚡ The gods send monsters", self.phase)
                self.store.update("inputs", p["input_id"], applied_tick=self.tick, result="spawned")
                return True
        return False

    # ---------- quest steps ----------

    def quest_step(self):
        q = self.quest
        if self.pending_encounter():
            return
        if q["idx"] >= len(q["steps"]):
            return self.complete_quest()
        if q["idx"] > 0 and self.should_abandon():
            return self.abandon_quest()
        self.advance(30)
        kind = q["steps"][q["idx"]]
        site = self.world.locations[q["site_id"]]
        region = q.get("region", 0)
        level = self.monster_level(self.party_level() + q["difficulty"] - 3 + q["idx"] // 2 + region // 2)
        final = q["idx"] == len(q["steps"]) - 1
        enc_id = self.store.insert("encounters", quest_id=q["id"], idx=q["idx"], kind=kind, level=level,
                                   tick=self.tick)
        terrain = self.site_terrain(site)
        if kind == "combat":
            self.start_combat(self.spawn_group(level, terrain), f"{site['name']}, step {q['idx'] + 1}",
                              "quest", enc_id)
        elif kind == "boss":
            nem = next((n for n in self.world.nemeses if n["id"] == q.get("nemesis")), None)
            boss_level = self.monster_level(self.party_level() + q["difficulty"] - 2 + region // 2)
            mons = self.spawn_boss(boss_level, terrain, nem)
            self.start_combat(mons, f"The heart of {site['name']}", "quest", enc_id, final=True)
        else:
            self.skill_encounter(kind, enc_id, final)

    def skill_encounter(self, kind, enc_id, final):
        q = self.quest
        tpl = self.rng.choice([s for s in self.c.quests["skills"] if s["kind"] == kind])
        dc = 10 + q["difficulty"] + q["idx"] + self.party_level() // 2 + int(self.mod("skill_dc"))
        if final:
            dc -= 2
        up = self.heroes_up()
        roller = max(up, key=lambda h: self.rules.skill_bonus(h, tpl["stat"]))
        nat, total, band = self.check(roller, f"{tpl['stat']} check", self.rules.skill_bonus(roller, tpl["stat"]), dc,
                                      {"encounter_id": enc_id})
        self.store.update("encounters", enc_id, name=tpl["text"], dc=dc, outcome=band)
        self.totals["encounters"] += 1
        what = f"{roller.name} faces {tpl['text']} ({tpl['stat'].upper()} {total} vs DC {dc})"
        self.beat({"crit": f"{roller.name} made short work of {tpl['text']}.",
                   "success": f"{roller.name} got the party past {tpl['text']}.",
                   "close": f"{roller.name} barely got past {tpl['text']}, at a cost.",
                   "fail": f"{tpl['text'].capitalize()} got the better of {roller.name}.",
                   "fumble": f"{roller.name} made a disaster of {tpl['text']}."}[band])
        if band == "crit":
            bonus = 10 * q["difficulty"] * self.party_level()
            for h in up:
                self.give_gold(h, bonus // len(up), "skill crit")
            self.log(f"★ {what}: flawless! +{bonus} gold.", "skill", 1, hero=roller)
        elif band == "success":
            self.log(f"{what}: success.", "skill", 0, hero=roller)
        elif band == "close":
            self.log(f"{what}: made it, barely.", "skill", 0, hero=roller)
            self.skill_fail(tpl, roller, half=True)
        else:
            self.log(f"{what}: {'disaster' if band == 'fumble' else 'failure'}!", "skill", 1, hero=roller)
            self.skill_fail(tpl, roller)
            q["fails"] += 1
            if final:
                if kind == "social" and self.rng.random() < 0.8:
                    # Talks broke down: fight for it instead of failing outright.
                    q["steps"].append("boss")
                    self.log("⚔ Talks break down! Hired muscle steps out of the shadows.", "quest", 2)
                    self.beat("Talks broke down. It came to blades.")
                else:
                    q["status"] = "failed"
        self.resolve_downed()
        q["idx"] += 1

    def skill_fail(self, tpl, roller, half=False):
        if tpl["fail"] == "gold":
            for h in self.party:
                loss = min(int(h.gold * (0.04 if half else 0.10)), (5 if half else 12) * h.level)
                self.give_gold(h, -loss, "skill fail")
            return
        victims = [h for h in self.party if h.standing] if tpl["target"] == "party" else [roller]
        for h in victims:
            dmg = self.roll(tpl["fail"]) + self.party_level() // 2
            self.damage_hero(h, max(1, dmg // 2) if half else dmg, cause=tpl["text"])

    def resolve_downed(self):
        for h in self.party:
            while h.status == "down" and h.death_saves < 3 and h.death_fails < 3:
                self.death_save(h)
            if h.status == "down":
                h.status, h.hp = "fine", 1

    def should_abandon(self):
        alive = [h for h in self.party if h.alive]
        hp = sum(max(0, h.hp) for h in alive) / max(1, sum(h.max_hp for h in alive))
        if hp >= self.cfg["pacing"]["abandon_hp_ratio"] and len(alive) >= self.cfg["party"]["min_size"] - 1:
            return False
        if any(h.potions for h in alive) and hp > 0.2:
            for h in alive:
                while h.potions and h.hp < h.max_hp * 0.6:
                    h.potions -= 1
                    self.totals["potions"] += 1
                    self.heal(h, self.roll("2d4") + 2 + h.level * 2, quiet=True)
            self.log("The party pauses to drink potions.", "quest", 0)
            return False
        flee = sum(1 for h in alive if h.trait not in ("reckless", "bold"))
        return flee * 2 >= len(alive)

    def abandon_quest(self, why=None):
        q = self.quest
        q["status"] = "abandoned"
        self.totals["quests_abandoned"] += 1
        self.store.update("quests", q["id"], status="abandoned", ended_tick=self.tick, ended_day=self.day)
        if why == "no route":
            self.log(f"⚑ No way to reach it: the party gives up on \"{q['title']}\".", "quest", 1)
        else:
            self.log(f"⚑ The party abandons \"{q['title']}\" and limps away with their loot.", "quest", 2)
        self.beat("Abandoned the quest." if why else "Abandoned the quest and limped away.")
        self.chapter("fled")
        if q.get("site_id"):
            self.world.remember(q["site_id"], self.day, f"Party #{self.party_no} fled from here.")
        self.quest = None
        self.head_to_town()

    def complete_quest(self):
        q = self.quest
        if q["status"] == "failed":
            self.totals["quests_failed"] += 1
            self.store.update("quests", q["id"], status="failed", ended_tick=self.tick, ended_day=self.day)
            self.log(f"✘ Quest failed: {q['title']}.", "quest", 2)
            self.chapter("failed")
            self.world.remember(q["site_id"], self.day, f"Party #{self.party_no} failed '{q['title']}'.")
            self.quest = None
        else:
            q["status"] = "complete"
            self.log(f"The deed is done at {self.world.locations[q['site_id']]['name']}. Back to collect the reward.", "quest", 1)
            self.world.remember(q["site_id"], self.day, f"Party #{self.party_no} conquered it.")
        self.head_to_town()

    # ---------- wipes & world ----------

    def party_wiped(self, where):
        self.totals["wipes"] += 1
        if self.quest and self.quest.get("id"):
            self.totals["quests_failed"] += 1
            self.store.update("quests", self.quest["id"], status="wiped", ended_tick=self.tick, ended_day=self.day)
        self.log(f"☠☠ Party #{self.party_no} has fallen ({where}). The world forgets nothing.", "wipe", 3)
        if self.quest:
            self.beat("The whole party fell.")
            self.chapter("wiped out")
        if self.ship:
            self.log(f"{self.ship['name']} drifts away with no one at the wheel.", "sea", 2)
            self.ship = None
        self.quest = None
        self.combat = None
        self.party = []
        self.phase = "wiped"

    def wiped_step(self):
        self.advance(12 * 60)
        self.form_party()
        self.join_waiting_recruits()

    def maybe_world_event(self):
        if self.rng.random() >= self.cfg["random_events"]["chance_per_tick"]:
            return
        self.trigger_world_event()

    def trigger_world_event(self, days=None):
        active = {m["name"] for m in self.world.modifiers}
        pool = [e for e in self.c.events if e["name"] not in active] or self.c.events
        ev = self.rng.choice(pool)
        self.world.modifiers.append({"name": ev["name"], "text": ev["text"], "mods": ev["mods"],
                                     "until_day": self.day + (days or ev["days"])})
        self.totals["world_events"] += 1
        self.log(f"🌍 {ev['name'].upper()}! {ev['text']}", "world", 3)
