"""Characters as people: backstories, personal goals, epithets, friendships and rivalries, retirement, relics."""

GOAL_TALLY = {"kills": "kills", "gold": "gold_earned", "discover": "discoveries", "sail": "leagues", "bosses": "bosses"}


class LoreMixin:

    # ---------- backstory ----------

    def give_backstory(self, h):
        L, r = self.c.lore, self.rng
        towns = self.world.towns()
        origin = r.choice(towns)["name"] if towns and r.random() < 0.6 else r.choice(L["far_origins"])
        bg = r.choice(L["backgrounds"])
        h.story = {"origin": origin, "background": bg,
                   "motive": r.choice(L["motives"]).format(relation=r.choice(self.c.quests["relations"])),
                   "flaw": r.choice(L["flaws"]), "quirk": r.choice(L["quirks"]), "secret": r.choice(L["secrets"])}
        h.goal = self.new_goal(h)
        h.note(self.day, f"Joined up in search of adventure, {h.story['motive']}.")

    def new_goal(self, h):
        L, r = self.c.lore, self.rng
        bg = h.story.get("background")
        pool = [g for g in L["goals"] if bg in g.get("bg", [])] or L["goals"]
        if r.random() < 0.35:
            pool = L["goals"]
        g = dict(r.choice(pool))
        goal = {"kind": g["kind"], "start": 0}
        if g["kind"] == "slay":
            fits = [k for k in L["slay_targets"] if self.c.monsters.get(k, {}).get("min", 99) <= h.level + 8]
            goal["target"] = r.choice(fits or L["slay_targets"][:3])
            goal["start"] = h.tally.get(f"k:{goal['target']}", 0)
        elif g["kind"] == "relic":
            pass
        else:
            ns = g.get("n", [1])
            n = ns[min(len(ns) - 1, h.level // 6)]
            if g["kind"] == "level":
                n = max(n, h.level + 3)
            goal["n"] = n
            tally = GOAL_TALLY.get(g["kind"])
            goal["start"] = h.tally.get(tally, 0) if tally else 0
        goal["text"] = g["text"].format(target=goal.get("target", ""), n=f"{goal.get('n', 0):,}")
        return goal

    def goal_progress(self, h):
        g = h.goal
        if not g:
            return 0, 1
        k = g["kind"]
        if k == "slay":
            return h.tally.get(f"k:{g['target']}", 0) - g["start"], 1
        if k == "level":
            return h.level, g["n"]
        if k == "relic":
            return (1 if h.relic else 0), 1
        return h.tally.get(GOAL_TALLY[k], 0) - g["start"], g["n"]

    def goal_public(self, h):
        if not h.goal:
            return None
        have, need = self.goal_progress(h)
        return {"text": h.goal["text"], "have": min(have, need), "need": need}

    def check_goal(self, h):
        if not h.goal or not h.alive:
            return
        have, need = self.goal_progress(h)
        if have < need:
            return
        text = h.goal["text"]
        self.totals["goals"] += 1
        h.count("goals")
        h.note(self.day, f"Fulfilled a lifelong dream: {text}.")
        self.log(f"★ {h.title} has done it: {text}! A lifelong dream, fulfilled.", "legend", 3, hero=h)
        self.gain_xp(h, 60 * h.level)
        if h.alive and h.level >= 10 and self.rng.random() < 0.2 and len([a for a in self.party if a.alive]) > 3:
            h.goal = None
            h.tally["retire"] = 1
            return
        if h.alive:
            h.goal = self.new_goal(h)
            self.log(f"{h.name} has a new dream: {h.goal['text']}.", "party", 1, hero=h)

    # ---------- epithets ----------

    def check_titles(self, h):
        for e in self.c.lore["epithets"]:
            if e["title"] in h.titles:
                continue
            if h.tally.get(e["tally"], 0) >= e["n"]:
                h.titles.append(e["title"])
                h.note(self.day, f"Earned the name '{e['title']}'.")
                self.log(f"✦ From this day, {h.name} is known as {h.name} {e['title']}!", "legend", 2, hero=h)

    def after_combat_lore(self):
        for h in self.party:
            if h.alive:
                self.check_titles(h)
                self.check_goal(h)

    # ---------- bonds ----------

    def bond(self, a, b, n, why=None):
        if a is b or not a.alive or not b.alive:
            return
        for x, y in ((a, b), (b, a)):
            before = x.bonds.get(str(y.id), 0)
            after = max(-10, min(10, before + n))
            x.bonds[str(y.id)] = after
            if x is a and before < 6 <= after:
                self.log(f"♥ {a.name} and {b.name} are sworn friends now{f' ({why})' if why else ''}.", "party", 2, hero=a)
                a.note(self.day, f"Swore friendship with {b.name}.")
                b.note(self.day, f"Swore friendship with {a.name}.")
            if x is a and before > -4 >= after:
                self.log(f"⚡ {a.name} and {b.name} can't stand each other anymore.", "party", 2, hero=a)
                a.note(self.day, f"Fell out with {b.name}.")
                b.note(self.day, f"Fell out with {a.name}.")

    def bonds_public(self, h):
        names = {str(a.id): a.name for a in self.party}
        out = [{"name": names[k], "score": v} for k, v in h.bonds.items() if k in names and abs(v) >= 2]
        return sorted(out, key=lambda b: -abs(b["score"]))[:4]

    def friends_of(self, h):
        return [a for a in self.party if a.alive and a is not h and h.bonds.get(str(a.id), 0) >= 6]

    def mourn(self, dead, killer_kind):
        for a in self.party:
            if not a.alive or a is dead:
                continue
            score = a.bonds.get(str(dead.id), 0)
            if score >= 6:
                a.note(self.day, f"Watched {dead.name} die, and swore revenge.")
                target = killer_kind if killer_kind in self.c.monsters else None
                if target:
                    a.goal = {"kind": "slay", "target": target, "start": a.tally.get(f"k:{target}", 0),
                              "text": f"avenge {dead.name.split()[0]} by slaying a {target}"}
                self.log(f"{a.name} kneels by {dead.name}'s body and swears vengeance.", "party", 2, hero=a)
            elif score <= -4:
                self.log(f"{a.name} doesn't mourn {dead.name}. Not much, anyway.", "party", 1, hero=a)

    def town_social(self):
        alive = [h for h in self.party if h.alive]
        if len(alive) < 2 or self.rng.random() > 0.35:
            return
        a, b = self.rng.sample(alive, 2)
        score = a.bonds.get(str(b.id), 0)
        same = a.trait == b.trait or a.story.get("background") == b.story.get("background")
        clash = {a.trait, b.trait} in ({"cautious", "reckless"}, {"greedy", "pious"}, {"bold", "cautious"})
        if clash or (score < 0 and self.rng.random() < 0.6):
            self.log(self.rng.choice(self.c.lore["bicker"]).format(a=a.name.split()[0], b=b.name.split()[0]), "party", 1)
            self.bond(a, b, -1)
        else:
            self.log(self.rng.choice(self.c.lore["bond_lines"]).format(a=a.name.split()[0], b=b.name.split()[0]), "party", 0)
            self.bond(a, b, 2 if same else 1)

    # ---------- retirement ----------

    def consider_retirement(self, town):
        alive = [h for h in self.party if h.alive]
        for h in list(alive):
            rich = h.level >= 13 and h.gold >= 12000 and h.trait in ("greedy", "cautious", "steady") and self.rng.random() < 0.12
            old = self.day - h.joined_day > 400 and h.level >= 12 and self.rng.random() < 0.08
            if not (h.tally.pop("retire", 0) or rich or old):
                continue
            if len([a for a in self.party if a.alive]) <= 3:
                return
            line = self.rng.choice(self.c.lore["retire_lines"])
            self.totals["retired"] += 1
            self.log(f"🍺 {self.describe(h)} hangs up their {h.weapon['name'].lower()}: {h.name.split()[0]} {line}.",
                     "legend", 3, hero=h)
            town["npcs"] = (town["npcs"] + [{"name": h.name, "role": f"retired {h.cls}"}])[-8:]
            for a in self.party:
                if a.alive and a is not h and a.bonds.get(str(h.id), 0) >= 6:
                    self.log(f"{a.name} hugs {h.name.split()[0]} goodbye and doesn't look back.", "party", 1, hero=a)
            self.kill_hero(h, f"retired in {town['name']}", fate="retired")
            self.party = [a for a in self.party if a.alive]
            return

    # ---------- relics ----------

    def maybe_relic(self, boss):
        if not boss:
            return
        far = self.region() >= 1
        big = boss["kind"] in ("dragon", "frost dragon", "jungle dragon", "lich", "kraken", "elder wyrm", "archdemon",
                               "dragon turtle", "deathknight", "vampire")
        chance = 0.012 + (0.03 if far else 0) + (0.04 if big else 0)
        if self.rng.random() > chance:
            return
        known = {r["name"] for r in self.world.relics}
        pool = [r for r in self.c.items["relics"] if r["name"] not in known]
        if not pool:
            return
        rel = self.rng.choice(pool)
        self.world.relics.append({"name": rel["name"], "lore": rel["lore"], "holder": None, "where": None,
                                  "history": [f"Day {self.day}: torn from the hoard of {boss['name']}."]})
        self.claim_relic(rel["name"], f"from the hoard of {boss['name']}")

    def claim_relic(self, name, how):
        rel = next(r for r in self.world.relics if r["name"] == name)
        data = next(r for r in self.c.items["relics"] if r["name"] == name)
        alive = [h for h in self.party if h.alive]
        if not alive:
            return
        wants = [h for h in alive if h.goal and h.goal["kind"] == "relic" and not h.relic]
        taker = (wants or sorted([h for h in alive if not h.relic] or alive, key=lambda h: -h.level))[0]
        if taker.relic:
            return
        taker.relic = {"name": name, "effects": data["effects"], "lore": data["lore"]}
        self.rules.recalc(taker)
        rel["holder"], rel["where"] = taker.name, None
        rel["history"] = (rel["history"] + [f"Day {self.day}: claimed by {taker.name}."])[-10:]
        self.totals["relics"] += 1
        taker.note(self.day, f"Claimed the relic {name}.")
        self.log(f"✶ RELIC! {taker.title} claims {name} {how}. \"{data['lore']}\"", "loot", 3, hero=taker)
        self.check_goal(taker)

    def drop_relic(self, h, fate):
        if not h.relic:
            return
        rel = next((r for r in self.world.relics if r["name"] == h.relic["name"]), None)
        name = h.relic["name"]
        h.relic = None
        if not rel:
            return
        heir = next((a for a in self.party if a.alive and a is not h and not a.relic), None)
        if fate == "retired" and heir:
            heir.relic = {"name": name, "effects": next(r for r in self.c.items["relics"] if r["name"] == name)["effects"],
                          "lore": rel["lore"]}
            self.rules.recalc(heir)
            rel["holder"] = heir.name
            rel["history"] = (rel["history"] + [f"Day {self.day}: passed from {h.name} to {heir.name}."])[-10:]
            self.log(f"{h.name} presses {name} into {heir.name}'s hands. \"It's yours now.\"", "loot", 2, hero=heir)
            return
        site = self.world.locations.get(self.loc_id) or self.nearest_site()
        rel["holder"] = None
        rel["where"] = site and site["id"]
        rel["history"] = (rel["history"] + [f"Day {self.day}: lost with {h.name} at {site['name'] if site else 'sea'}."])[-10:]
        if site:
            self.log(f"{name} slips from {h.name}'s hand and is lost in {site['name']}.", "loot", 2)

    def nearest_site(self):
        sites = self.world.nearby(self.pos[0], self.pos[1], 25)
        sites = [s for s in sites if s["kind"] != "town"]
        return min(sites, key=lambda s: abs(s["x"] - self.pos[0]) + abs(s["y"] - self.pos[1]), default=None)
