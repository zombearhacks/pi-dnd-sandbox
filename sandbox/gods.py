import queue

KINDS = ("encounter", "loot", "bless", "recruit", "smite", "twist", "difficulty_up", "difficulty_down",
         "night", "day", "motion", "speed", "view", "storm")

FLASH = {
    "encounter": "⚡ The gods send MONSTERS",
    "loot": "⚡ A shower of gold and healing",
    "bless": "⚡ A hero is BLESSED",
    "recruit": "⚡ A new hero answers the call",
    "smite": "⚡ The gods SMITE a hero",
    "twist": "⚡ PLOT TWIST",
    "difficulty_up": "⚡ The world grows crueler",
    "difficulty_down": "⚡ The world grows kinder",
    "night": "⚡ Darkness falls",
    "day": "⚡ The sun returns",
    "motion": "⚡ The party feels watched...",
    "speed": "⏩ Time shifts",
    "view": "👁 The view shifts",
    "storm": "⚡ The gods stir the seas",
}
VIEWS = ("overview", "map", "heroes", "battle", "saga", "hall")


class GodsMixin:
    """Inputs from any source (keyboard, web panel, GPIO, sensors) arrive here as requests."""

    def submit(self, kind, source="web", target=None):
        if kind not in KINDS:
            raise ValueError(f"unknown input {kind}")
        self.inbox.put({"kind": kind, "source": source, "target": target})

    def drain_inbox(self):
        while True:
            try:
                req = self.inbox.get_nowait()
            except queue.Empty:
                break
            req["input_id"] = self.store.insert("inputs", received_tick=self.tick, source=req["source"],
                                                kind=req["kind"], target=req.get("target"))
            if req["kind"] != "view":
                self.totals["god_inputs"] += 1
                self.last_input = {"text": FLASH[req["kind"]], "tick": self.tick, "source": req["source"]}
            self.apply_input(req)

    def done(self, req, result):
        self.store.update("inputs", req["input_id"], applied_tick=self.tick, result=result)

    def target_hero(self, req, standing=True):
        pool = [h for h in self.party if (h.standing if standing else h.alive)]
        if not pool:
            return None
        t = req.get("target")
        for h in pool:
            if t and (str(h.id) == str(t) or h.name.lower().startswith(str(t).lower())):
                return h
        return self.rng.choice(pool)

    def apply_input(self, req):
        k = req["kind"]
        if k == "encounter":
            self.pending.append(req)
            if self.phase not in ("travel", "quest"):
                self.log("⚡ The gods stir. Monsters will find the party on the road.", "god", 2)
            return
        if k == "loot":
            alive = [h for h in self.party if h.alive]
            for h in alive:
                self.give_gold(h, self.rng.randint(10, 30) * h.level, "divine loot")
                self.heal(h, h.max_hp * 0.3)
            self.log("⚡ Gold rains from the sky and wounds close.", "god", 2)
            return self.done(req, f"{len(alive)} heroes")
        if k == "bless":
            h = self.target_hero(req, standing=False)
            if not h:
                return self.done(req, "no hero")
            h.blessed += 5
            self.heal(h, h.max_hp * 0.25)
            self.log(f"⚡ A golden light settles on {h.name}. (+d4 to the next 5 rolls)", "god", 2, hero=h)
            return self.done(req, h.name)
        if k == "recruit":
            h = self.new_hero(max(1, self.party_level() + self.cfg["party"]["recruit_level_offset"]))
            self.recruits.append(h)
            if self.phase != "combat":
                self.join_waiting_recruits()
            where = "joins the party" if h in self.party else "waits in the queue"
            self.log(f"⚡ {self.describe(h)} answers the gods' call and {where}.", "god", 2, hero=h)
            return self.done(req, h.name)
        if k == "smite":
            h = self.target_hero(req, standing=False)
            if not h:
                return self.done(req, "no hero")
            self.log(f"⚡ Lightning splits the sky and strikes {h.name}!", "god", 3, hero=h)
            self.kill_hero(h, "the wrath of the gods", "the gods")
            return self.done(req, h.name)
        if k == "twist":
            if self.quest and self.quest["status"] == "active":
                q = self.quest
                q["gold"] //= 2
                q["steps"].insert(q["idx"], "combat")
                self.log(f"⚡ TWIST! {q['giver']} betrayed the party. Half the reward, and thugs on the way.", "god", 3)
                self.beat(f"Learned that {q['giver']} betrayed them.")
                return self.done(req, "betrayal")
            self.trigger_world_event(days=2)
            return self.done(req, "world event")
        if k in ("difficulty_up", "difficulty_down"):
            step = 0.25 if k == "difficulty_up" else -0.25
            self.difficulty = round(min(3.0, max(0.25, self.difficulty + step)), 2)
            self.log(f"⚡ Difficulty is now {self.difficulty:.2f}x.", "god", 1)
            return self.done(req, str(self.difficulty))
        if k in ("night", "day"):
            self.night_override = k == "night"
            self.log("⚡ " + ("Night falls. Monsters grow bolder." if k == "night" else "Dawn breaks."), "god", 1)
            return self.done(req, k)
        if k == "speed":
            names = self.cfg["sim"]["speed_names"]
            self.speed = (self.speed + 1) % len(self.cfg["sim"]["speeds"])
            self.last_input["text"] = f"⏩ Speed: {names[self.speed]}"
            return self.done(req, names[self.speed])
        if k == "view":
            t = req.get("target")
            cur = self.display.get("view") or "overview"
            nxt = t if t in VIEWS or t == "auto" else VIEWS[(VIEWS.index(cur) + 1) % len(VIEWS)] if cur in VIEWS else "overview"
            self.display = {"view": None if nxt == "auto" else nxt, "seq": self.display.get("seq", 0) + 1}
            return self.done(req, nxt)
        if k == "storm":
            self.world.modifiers.append({"name": "The Gods' Tempest", "text": "The sea boils at the gods' command.",
                                         "mods": {"sea_danger": 0.3}, "until_day": self.day + 1})
            self.log("⚡ The gods whip the seas into a frenzy.", "god", 2)
            return self.done(req, "tempest")
        if k == "motion":
            up = self.heroes_up()
            if not up:
                return self.done(req, "no hero")
            h = max(up, key=lambda a: self.rules.skill_bonus(a, "wis"))
            nat, total, band = self.check(h, "perception", self.rules.skill_bonus(h, "wis"), 13)
            if band in ("crit", "success"):
                self.give_gold(h, 5 * h.level, "perception")
                self.log(f"{h.name} senses eyes in the dark and spots a dropped purse.", "god", 1, hero=h)
                return self.done(req, "spotted")
            self.pending.append(req | {"kind": "ambush"})
            self.log(f"{h.name} shrugs off the feeling of being watched...", "god", 1, hero=h)
            return self.done(req, "ambush queued")
