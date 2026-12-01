from .rules import Monster, mod, parse_dice, prof
from .world import NAME, TAGS

TAGS_BY_NAME = {NAME[k]: TAGS[k] | {NAME[k]} for k in NAME}
SEA = {"sea", "deep sea"}
DOT = {"poisoned": "1d6", "burning": "1d8"}            # damage-over-time conditions
SKIP = ("stunned", "petrified")                        # lose the turn
COND_ROUNDS = {"poisoned": 3, "burning": 2, "stunned": 1, "petrified": 2, "frightened": 2, "restrained": 2, "fury": 3}
ON_HIT = {"poison": ("poisoned", 0.3), "burn": ("burning", 0.25), "stun": ("stunned", 0.12),
          "petrify": ("petrified", 0.1), "web": ("restrained", 0.2)}


def avg_dice(expr):
    n, s = parse_dice(expr)
    return n * (s + 1) / 2


class CombatMixin:

    # ---------- spawning ----------

    def power(self):
        d = self.cfg["difficulty"]
        doom = max(0, self.party_level() - d["doom_start"]) * d["doom_per_level"]
        return self.difficulty * (1 + doom)

    def make_monster(self, kind, level, boss=False, name=None, nemesis=None):
        t = self.c.monsters[kind]
        p = self.power()
        hp = (6 + 5 * level) * t["hp"] * p
        ac = 10 + level // 2 + t["ac"]
        atk = 2 + level // 2 + t["atk"] + round((p - 1) * 3)
        if boss:
            b = self.c.boss
            hp *= b["hp"]
            ac += b["ac"]
            atk += b["atk"]
        m = Monster(id=self.next_mid, name=name or kind.title(), kind=kind, glyph=kind[:1], level=level,
                    max_hp=max(1, int(hp)), hp=max(1, int(hp)), ac=ac, atk=atk, dice=t["dice"], boss=boss,
                    nemesis=nemesis, abilities=list(t.get("abilities", [])),
                    art=t.get("art", "humanoid"), pal=t.get("pal", {}))
        self.next_mid += 1
        return m.to_dict()

    def pick_kind(self, level, terrain, boss=False):
        tags = TAGS_BY_NAME.get(terrain, {terrain})
        at_sea = terrain in SEA
        mons = self.c.monsters
        fits = [k for k, t in mons.items() if t["min"] <= level <= t["max"]
                and (bool(tags & set(t["terrain"])) or ("any" in t["terrain"] and not at_sea))]
        if not fits and at_sea:
            sea = [k for k, t in mons.items() if tags & set(t["terrain"])]
            fits = sorted(sea, key=lambda k: abs((mons[k]["min"] + mons[k]["max"]) / 2 - level))[:2]
        if not fits:
            fits = [k for k, t in mons.items() if t["min"] <= level <= t["max"] and not SEA & set(t["terrain"])] or ["goblin"]
        if boss:
            fits = sorted(fits, key=lambda k: -mons[k]["hp"])[:4]
        return self.rng.choice(fits)

    def monster_level(self, base):
        lvl = base + int(self.mod("monster_level"))
        if self.is_night():
            lvl += self.cfg["night"]["monster_level_bonus"]
        return max(1, lvl)

    def spawn_group(self, level, terrain):
        kind = self.pick_kind(level, terrain)
        lo, hi = self.c.monsters[kind]["group"]
        n = self.rng.randint(lo, hi) + (1 if len([h for h in self.party if h.alive]) >= 5 else 0)
        mons = [self.make_monster(kind, level) for _ in range(n)]
        if n > 1:
            for i, m in enumerate(mons):
                m["name"] = f"{m['name']} {chr(65 + i)}"
        return mons

    def spawn_boss(self, level, terrain, nemesis=None):
        if nemesis:
            boss = self.make_monster(nemesis["kind"], min(max(level, nemesis["level"]), level + 2), boss=True,
                                     name=nemesis["name"], nemesis=nemesis["id"])
        else:
            kind = self.pick_kind(level, terrain, boss=True)
            title = self.rng.choice(self.c.boss["titles"])
            boss = self.make_monster(kind, level, boss=True, name=f"{self.namer.first()} {title}, {kind}")
        minions = []
        if self.rng.random() < 0.6:
            kind = self.pick_kind(max(1, level - 2), terrain)
            minions = [self.make_monster(kind, max(1, level - 2)) for _ in range(self.rng.randint(1, 2))]
        return [boss] + minions

    # ---------- flow ----------

    def start_combat(self, monsters, label, return_phase, encounter_id=None, final=False):
        for h in self.party:
            h.uses = {}
            h.death_fails = h.death_saves = 0
            for c in ("stunned", "petrified", "frightened", "restrained", "fury"):
                h.conds.pop(c, None)
        boss = next((m for m in monsters if m["boss"]), None)
        self.combat = {"monsters": monsters, "round": 0, "label": label, "return_phase": return_phase,
                       "encounter_id": encounter_id, "final": final, "last_hit": {}, "killed_by": {}, "fx": [],
                       "boss_intro": boss and {"name": boss["name"], "kind": boss["kind"], "level": boss["level"]}}
        self.phase = "combat"
        self.totals["encounters"] += 1
        names = ", ".join(f"{m['name']} (L{m['level']})" for m in monsters)
        self.log(f"⚔ {label}: {names}", "combat", 2 if final else 1)
        self.cannon_volley()
        for m in monsters:
            if "fear" in m["abilities"]:
                self.monster_fear(m)

    def foes(self):
        return [m for m in self.combat["monsters"] if m["hp"] > 0]

    def heroes_up(self):
        return [h for h in self.party if h.standing]

    def fx(self, kind, actor, target=None, amount=None):
        if self.combat is not None:
            self.combat["fx"].append({"k": kind, "a": actor, "t": target, "n": amount})

    def combat_round(self):
        c = self.combat
        c["round"] += 1
        c["fx"] = []
        self.advance(self.cfg["pacing"]["minutes_per_round"])
        for h in self.heroes_up():
            eff = self.rules.effects(h)
            if eff.get("regen"):
                self.heal(h, eff["regen"], quiet=True)
            if eff.get("mana_regen"):
                h.mana = min(h.max_mana, h.mana + eff["mana_regen"])
        order = [(self.rng.randint(1, 20) + self.rules.initiative_bonus(h), 0, h) for h in self.party if h.alive]
        order += [(self.rng.randint(1, 20) + m["level"] // 3, 1, m) for m in self.foes()]
        order.sort(key=lambda o: (-o[0], o[1]))
        for _, is_monster, actor in order:
            if not self.combat or not self.foes() or not self.heroes_up():
                break
            if is_monster:
                if actor["hp"] > 0 and self.monster_turn_start(actor):
                    self.monster_act(actor)
            elif actor.status == "down":
                self.death_save(actor)
            elif actor.standing and self.hero_turn_start(actor):
                self.hero_act(actor)
        if not self.combat:
            return  # a shipwreck ended it
        if self.foes() and self.heroes_up() and self.try_retreat():
            return
        if not self.foes():
            self.end_combat(True)
        elif not self.heroes_up():
            self.end_combat(False)
        elif c["round"] >= 30:
            self.log("The foes melt away into the dark. Neither side wins.", "combat", 1)
            self.end_combat(True, stalemate=True)

    def tick_conds(self, conds):
        for k in list(conds):
            conds[k] -= 1
            if conds[k] <= 0:
                del conds[k]

    def hero_turn_start(self, h):
        """Conditions bite at the start of the hero's turn. Returns False if the hero loses the turn."""
        for c, dice in DOT.items():
            if h.conds.get(c):
                dmg = self.roll(dice) + h.level // 4
                self.log(f"{h.name} takes {dmg} from being {c}.", "combat", 0, hero=h)
                self.fx("dot", h.name, h.name, dmg)
                self.damage_hero(h, dmg, cause=c)
        skip = next((c for c in SKIP if h.conds.get(c)), None)
        self.tick_conds(h.conds)
        if not h.standing:
            return False
        if skip:
            self.log(f"{h.name} is {skip} and can't act!", "combat", 0, hero=h)
            return False
        return True

    def monster_turn_start(self, m):
        conds = m.setdefault("conds", {})
        if "regen" in m["abilities"] and not conds.get("burning") and m["hp"] < m["max_hp"]:
            amt = max(1, m["max_hp"] // 20)
            m["hp"] = min(m["max_hp"], m["hp"] + amt)
        for c, dice in DOT.items():
            if conds.get(c):
                dmg = self.roll(dice) + self.party_level() // 3
                m["hp"] -= dmg
                self.fx("dot", m["name"], m["name"], dmg)
                if m["hp"] <= 0:
                    self.log(f"{m['name']} succumbs to the {c}.", "kill", 1)
                    self.totals["kills"] += 1
                    return False
        skip = next((c for c in SKIP if conds.get(c)), None)
        self.tick_conds(conds)
        if skip:
            self.log(f"{m['name']} is {skip}!", "combat", 0)
            return False
        used = m.setdefault("used", {})
        if "summon" in m["abilities"] and not used.get("summon") and m["hp"] < m["max_hp"] * 0.6:
            used["summon"] = 1
            kind = self.c.monsters[m["kind"]].get("summons", "skeleton")
            adds = [self.make_monster(kind, max(1, m["level"] - 3)) for _ in range(self.rng.randint(1, 2))]
            for i, a in enumerate(adds):
                a["name"] = f"{a['name']} {chr(88 + i)}"
            self.combat["monsters"] += adds
            self.log(f"{m['name']} calls for aid: {', '.join(a['name'] for a in adds)} answer!", "combat", 1)
            self.fx("summon", m["name"])
            return False
        if "breath" in m["abilities"] and not used.get("breath") and self.rng.random() < 0.5:
            used["breath"] = 1
            self.monster_breath(m)
            return False
        return True

    def end_combat(self, victory, stalemate=False):
        c = self.combat
        dead_monsters = [m for m in c["monsters"] if m["hp"] <= 0]
        boss = next((m for m in dead_monsters if m["boss"]), None)
        if victory:
            alive = [h for h in self.party if h.alive]
            for h in alive:
                if h.status == "down":
                    h.status = "fine"
                    h.hp = 1
                    self.log(f"{h.name} is hauled back to their feet.", "combat", 0, hero=h)
                for k in ("stunned", "petrified", "frightened", "restrained", "fury"):
                    h.conds.pop(k, None)
            xp = sum(m["level"] * (75 if m["boss"] else 25) for m in dead_monsters) * self.cfg["economy"]["xp_mult"] * self.mod("xp_mult", 1.0)
            gold = sum(m["level"] * self.rng.randint(2, 6) * (4 if m["boss"] else 1) for m in dead_monsters)
            gold = int(gold * self.cfg["economy"]["loot_mult"] * self.mod("loot_mult", 1.0) * (1 + 0.25 * self.region()))
            for h in alive:
                find = 1 + self.rules.effects(h).get("gold_find", 0) / 100
                self.give_gold(h, int(gold // max(1, len(alive)) * find), "combat loot")
            if dead_monsters and not stalemate:
                self.log(f"Victory! +{int(xp)} XP, +{gold} gold.", "combat", 1)
                kinds = sorted({m["kind"] for m in dead_monsters})
                many = f"Cut down {len(dead_monsters)} foes ({', '.join(kinds)})." if len(dead_monsters) > 1 else \
                    f"Cut down a {dead_monsters[0]['kind']}."
                self.beat(f"Slew {boss['name']}." if boss else many)
            for h in alive:
                self.gain_xp(h, xp / max(1, len(alive)))
            for m in dead_monsters:
                if m["nemesis"]:
                    self.nemesis_slain(m)
            if boss:
                survivors = [h for h in self.party if h.alive]
                for i, a in enumerate(survivors):
                    for b in survivors[i + 1:]:
                        if self.rng.random() < 0.5:
                            self.bond(a, b, 1, f"after felling {boss['name'].split(',')[0]}")
                    a.note(self.day, f"Helped bring down {boss['name']}.")
            self.roll_loot(boss=bool(boss))
            self.maybe_relic(boss)
        else:
            for h in self.party:
                if h.status == "down":
                    killer = c["last_hit"].get(str(h.id))
                    self.kill_hero(h, f"slain by {killer}" if killer else "slain", self.kind_of(killer))
                    self.credit(killer, h.name)
            survivors = [m for m in c["monsters"] if m["hp"] > 0]
            for m in survivors:
                victims = c["killed_by"].get(str(m["id"]), [])
                if victims:
                    self.make_nemesis(m, victims)
        enc = c["encounter_id"]
        if enc:
            self.store.update("encounters", enc, outcome="won" if victory else "lost", tick=self.tick)
        ret = c["return_phase"]
        self.combat = None
        self.party = [h for h in self.party if h.alive]
        if not victory or not self.party:
            self.party_wiped(c["label"])
            return
        self.phase = ret
        if ret == "quest" and self.quest:
            self.quest["idx"] += 1
            self.short_rest()
        elif ret == "quest":
            self.phase = "travel"
            self.head_to_town()
        self.join_waiting_recruits()
        self.after_combat_lore()

    def credit(self, monster_name, hero_name):
        for m in self.combat["monsters"] if self.combat and monster_name else []:
            if m["name"] == monster_name:
                self.combat["killed_by"].setdefault(str(m["id"]), []).append(hero_name)

    def try_retreat(self):
        alive = [h for h in self.party if h.alive]
        up = self.heroes_up()
        hp = sum(max(0, h.hp) for h in alive) / max(1, sum(h.max_hp for h in alive))
        if len(up) * 2 > len(alive) and hp > 0.3:
            return False
        if self.combat["round"] - self.combat.get("retreat_round", -9) < 2:
            return False
        if any(h.trait == "reckless" for h in up) and self.rng.random() < 0.5:
            return False
        self.combat["retreat_round"] = self.combat["round"]
        runner = max(up, key=lambda h: self.rules.skill_bonus(h, "dex"))
        dc = 10 + max(m["level"] for m in self.foes()) // 2
        nat, total, band = self.check(runner, "retreat", self.rules.skill_bonus(runner, "dex"), dc)
        if band in ("fail", "fumble"):
            self.log(f"{runner.name} tries to lead a retreat, but the way is blocked!", "combat", 1, hero=runner)
            return False
        c = self.combat
        for h in alive:
            if h.status == "down":
                h.status, h.hp = "fine", 1
                self.bond(runner, h, 2, "dragged out of a lost fight")
        if c["encounter_id"]:
            self.store.update("encounters", c["encounter_id"], outcome="fled", tick=self.tick)
        self.log(f"⚑ {runner.name} leads a desperate retreat, dragging the fallen to safety!", "combat", 2, hero=runner)
        self.beat(f"{runner.name} led a desperate retreat.")
        self.combat = None
        self.party = [h for h in self.party if h.alive]
        if c["return_phase"] == "quest" and self.quest:
            self.phase = "quest"
            self.abandon_quest()
        else:
            self.phase = c["return_phase"] if c["return_phase"] != "quest" else "travel"
            if self.phase == "travel" and not self.path:
                self.head_to_town()
        return True

    def short_rest(self):
        for h in self.party:
            if h.alive:
                h.hp = min(h.max_hp, h.hp + h.max_hp * 3 // 10)
                h.mana = min(h.max_mana, h.mana + max(1, h.max_mana * 3 // 10))
                for k in ("poisoned", "burning"):
                    h.conds.pop(k, None)
        self.advance(60)

    def kind_of(self, name):
        if not self.combat or not name:
            return None
        for m in self.combat["monsters"]:
            if m["name"] == name:
                return m["kind"]
        return None

    # ---------- hero actions ----------

    def usable(self, h, ability):
        if ability.get("cost", 0) > h.mana:
            return False
        uses = ability.get("uses", 0)
        return not uses or h.uses.get(ability["name"], 0) < uses

    def spend(self, h, ability):
        h.mana -= ability.get("cost", 0)
        if ability.get("uses"):
            h.uses[ability["name"]] = h.uses.get(ability["name"], 0) + 1

    def hero_act(self, h):
        foes = self.foes()
        allies = [a for a in self.party if a.alive]
        abil = [a for a in self.rules.abilities(h) if self.usable(h, a)]
        by_kind = lambda kind: [a for a in abil if a["kind"] == kind]
        hurt = sorted([a for a in allies if a.status == "down" or a.hp < a.max_hp * 0.35],
                      key=lambda a: (a.status != "down", a.hp / a.max_hp))
        if by_kind("heal_all") and len([a for a in allies if a.hp < a.max_hp * 0.5]) >= 2:
            return self.cast_heal(h, by_kind("heal_all")[0], allies)
        if hurt and by_kind("heal"):
            return self.cast_heal(h, by_kind("heal")[0], [hurt[0]])
        if h.hp < h.max_hp * 0.3 and by_kind("heal_self"):
            return self.cast_heal(h, by_kind("heal_self")[0], [h])
        if h.hp < h.max_hp * 0.25 and h.potions > 0:
            h.potions -= 1
            h.count("potions")
            self.totals["potions"] += 1
            amt = self.heal(h, self.roll("2d4") + 2 + h.level * 2)
            self.log(f"{h.name} gulps a potion (+{amt} HP).", "combat", 0, hero=h)
            self.fx("heal", h.name, h.name, amt)
            return
        eff = self.rules.effects(h)
        if len(foes) >= 2 and eff.get("breath") and h.uses.get("breath", 0) < eff["breath"]:
            h.uses["breath"] = h.uses.get("breath", 0) + 1
            breath = {"name": "Dragon Breath", "kind": "aoe", "dice": f"{max(2, h.level // 2 + 1)}d6",
                      "stat": "con", "targets": 3, "rider": "burning", "rider_chance": 0.3}
            return self.hero_attack(h, breath, foes)
        if len(foes) >= 2 and by_kind("aoe"):
            return self.hero_attack(h, by_kind("aoe")[0], foes)
        if by_kind("bless") and self.rng.random() < 0.25:
            target = max([a for a in allies if a.standing and not a.blessed] or [h], key=lambda a: a.level)
            self.spend(h, by_kind("bless")[0])
            target.blessed += 3
            self.log(f"{h.name} casts {by_kind('bless')[0]['name']} on {target.name}.", "combat", 0, hero=h)
            self.fx("buff", h.name, target.name)
            return
        attacks = by_kind("attack") + by_kind("spell") + by_kind("drain")
        if foes and any(f["boss"] for f in foes):
            foes = sorted(foes, key=lambda f: (not f["boss"], f["hp"]))
        if attacks:
            riders = [a for a in attacks if a.get("rider") and not any(f.get("conds", {}).get(a["rider"]) for f in foes[:1])]
            if riders and self.rng.random() < 0.5:
                return self.hero_attack(h, riders[0], foes)
            best = max(attacks, key=lambda a: avg_dice(a["dice"]) + (2 if a.get("cost") == 0 else 0))
            if best.get("cost", 0) == 0 or h.mana >= h.max_mana * 0.4 or any(f["boss"] for f in foes):
                return self.hero_attack(h, best, foes)
        return self.hero_attack(h, None, foes)

    def apply_rider(self, h, ability, target):
        rider = ability and ability.get("rider")
        if not rider or target["hp"] <= 0 or self.rng.random() > ability.get("rider_chance", 0.35):
            return
        if target["boss"] and rider in SKIP and self.rng.random() < 0.5:
            return
        target.setdefault("conds", {})[rider] = COND_ROUNDS[rider]
        self.log(f"{target['name']} is {rider}!", "combat", 0)

    def hero_attack(self, h, ability, foes):
        if not foes:
            return
        enc = {"encounter_id": self.combat["encounter_id"]}
        if ability:
            self.spend(h, ability)
        kind = ability["kind"] if ability else "attack"
        eff = self.rules.effects(h)
        fury = 2 if h.conds.get("fury") else 0
        if kind == "aoe":
            targets = sorted(foes, key=lambda f: f["hp"])[: ability.get("targets", 2)]
            dmg_roll = self.roll(ability["dice"]) + eff.get("spell_power", 0)
            stat = ability["stat"]
            bonus = prof(h.level) + mod(h.stats[stat]) - self.rules.fear(h)
            parts = []
            for t in targets:
                nat, total, band = self.check(h, ability["name"], bonus, t["ac"], enc)
                if band in ("fail", "fumble"):
                    dmg = dmg_roll // 2
                else:
                    dmg = dmg_roll + max(0, mod(h.stats[stat])) + (self.roll(ability["dice"]) if band == "crit" else 0)
                    self.apply_rider(h, ability, t)
                parts.append(f"{t['name']} {dmg}")
                self.fx("aoe", h.name, t["name"], dmg)
                self.damage_monster(h, t, dmg, ability["name"])
            self.log(f"{h.name} unleashes {ability['name']}! ({', '.join(parts)})", "combat", 0, hero=h)
            return
        target = foes[0] if any(f["boss"] for f in foes[:1]) else min(foes, key=lambda f: f["hp"])
        if kind in ("spell", "drain"):
            stat = ability["stat"]
            bonus = prof(h.level) + mod(h.stats[stat]) - self.rules.fear(h)
            dice, dbonus, label = ability["dice"], max(0, mod(h.stats[stat])) + eff.get("spell_power", 0), ability["name"]
            scale = 1 + h.level // 5
        else:
            stat = ability["stat"] if ability else None
            bonus = self.rules.attack_bonus(h, stat)
            dice, dbonus = h.weapon["dice"], self.rules.damage_bonus(h, stat)
            label = ability["name"] if ability else h.weapon["name"]
            scale = 1 + h.level // 6
        nat, total, band = self.check(h, label, bonus, target["ac"], enc)
        if band in ("fail", "fumble"):
            text = f"{h.name} misses {target['name']} with {label}." if band == "fail" else f"{h.name} fumbles {label}! (nat 1)"
            self.log(text, "combat", 0, hero=h)
            self.fx("miss", h.name, target["name"])
            return
        crit = band == "crit"
        dmg = sum(self.roll(dice, crit) for _ in range(scale)) + dbonus + fury
        if ability and kind == "attack":
            dmg += self.roll(ability["dice"], crit)
        if band == "close":
            dmg = max(1, dmg // 2)
        verb = "CRITS" if crit else "grazes" if band == "close" else "hits"
        self.log(f"{h.name} {verb} {target['name']} with {label} for {dmg}.", "combat", 1 if crit and dmg >= 20 else 0, hero=h)
        self.fx("crit" if crit else ("spell" if kind in ("spell", "drain") else "hit"), h.name, target["name"], dmg)
        self.damage_monster(h, target, dmg, label)
        self.apply_rider(h, ability, target)
        if kind == "drain":
            self.heal(h, dmg // 2, quiet=True)

    def cast_heal(self, h, ability, targets):
        self.spend(h, ability)
        amts = []
        for t in targets:
            was_down = t.status == "down"
            amt = self.heal(t, self.roll(ability["dice"]) + mod(h.stats[ability["stat"]]) + h.level // 2)
            amts.append(f"{t.name} +{amt}")
            self.fx("heal", h.name, t.name, amt)
            if was_down and t is not h:
                self.bond(h, t, 3, "a life saved")
        h.count("healing", 1)
        self.log(f"{h.name} casts {ability['name']} ({', '.join(amts)}).", "combat", 0, hero=h)

    def heal(self, h, amount, quiet=False):
        if not h.alive:
            return 0
        amount = max(1, int(amount * self.mod("heal_mult", 1.0)))
        before = max(0, h.hp)
        h.hp = min(h.max_hp, before + amount)
        if h.status == "down" and h.hp > 0:
            h.status = "fine"
            h.death_fails = h.death_saves = 0
            if not quiet:
                self.log(f"{h.name} is pulled back from the brink!", "combat", 1, hero=h)
        return h.hp - before

    def damage_monster(self, h, m, dmg, label):
        if m["hp"] <= 0:
            return
        m["hp"] -= dmg
        h.count("damage", dmg)
        self.record("biggest_hit", dmg, h.name, f"{label} vs {m['name']}")
        eff = self.rules.effects(h)
        if eff.get("lifesteal"):
            self.heal(h, dmg * eff["lifesteal"] // 100, quiet=True)
        if m["hp"] <= 0:
            self.totals["kills"] += 1
            h.count("kills")
            h.count(f"k:{m['kind']}")
            self.record("most_kills", h.tally["kills"], h.name, f"{h.race} {h.cls}")
            self.store.insert("kills", tick=self.tick, day=self.day, hero_id=h.id, monster=m["name"],
                              monster_kind=m["kind"], monster_level=m["level"], boss=int(m["boss"]),
                              quest_id=self.quest and self.quest.get("id"), encounter_id=self.combat["encounter_id"])
            self.fx("kill", h.name, m["name"])
            if m["boss"]:
                self.totals["bosses"] += 1
                h.count("bosses")
                self.log(f"✦ {h.name} slays {m['name']}!", "kill", 2, hero=h)
            else:
                self.log(f"{h.name} kills {m['name']}.", "kill", 0, hero=h)

    def death_save(self, h):
        if h.death_saves >= 3:
            return
        nat, total, band = self.check(h, "death save", 0, 10)
        if nat == 20:
            h.status = "fine"
            h.hp = 1
            h.death_fails = h.death_saves = 0
            h.count("risen")
            self.log(f"{h.name} rolls a natural 20 and rises from the dirt!", "combat", 2, hero=h)
            self.fx("rise", h.name, h.name)
            return
        if nat == 1:
            h.death_fails += 2
        elif total >= 10:
            h.death_saves += 1
        else:
            h.death_fails += 1
        if h.death_fails >= 3:
            killer = self.combat and self.combat["last_hit"].get(str(h.id))
            self.kill_hero(h, f"wounds from {killer}" if killer else "their wounds", self.kind_of(killer))
            self.credit(killer, h.name)
        elif h.death_saves >= 3:
            self.log(f"{h.name} stabilizes, unconscious.", "combat", 0, hero=h)

    # ---------- monster actions ----------

    def monster_fear(self, m):
        dc = 10 + m["level"] // 2
        for h in self.heroes_up():
            if self.warded(h):
                continue
            nat, total, band = self.check(h, "wis save", self.rules.skill_bonus(h, "wis"), dc)
            if band in ("fail", "fumble"):
                h.conds["frightened"] = COND_ROUNDS["frightened"]
        scared = [h.name.split()[0] for h in self.party if h.conds.get("frightened")]
        if scared:
            self.log(f"{m['name']} lets out a terrible cry. {', '.join(scared)} {'is' if len(scared) == 1 else 'are'} frightened!", "combat", 1)
            self.fx("fear", m["name"])

    def monster_breath(self, m):
        t = self.c.monsters[m["kind"]]
        n, s = parse_dice(t["dice"])
        cond = "burning" if m["kind"] not in ("frost dragon",) else "stunned"
        hit = []
        for h in self.heroes_up():
            dmg = self.roll(f"{n * 2}d{s}") + m["level"]
            nat, total, band = self.check(h, "dex save", self.rules.skill_bonus(h, "dex"), 10 + m["level"] // 2)
            if band in ("success", "crit"):
                dmg //= 2
            elif not self.warded(h) and self.rng.random() < 0.3:
                h.conds[cond] = COND_ROUNDS[cond]
            hit.append(f"{h.name.split()[0]} {dmg}")
            self.fx("breath", m["name"], h.name, dmg)
            self.damage_hero(h, dmg, m)
        self.log(f"🔥 {m['name']} breathes! ({', '.join(hit)})", "combat", 2)

    def warded(self, h):
        ward = self.rules.effects(h).get("ward", 0)
        if ward and h.uses.get("ward", 0) < ward:
            h.uses["ward"] = h.uses.get("ward", 0) + 1
            return True
        return False

    def monster_act(self, m):
        attacks = 2 if "multiattack" in m["abilities"] else 1
        for _ in range(attacks):
            if not self.combat or not self.heroes_up() or m["hp"] <= 0:
                return
            self.monster_attack(m)

    def monster_attack(self, m):
        targets = self.heroes_up()
        weights = [self.rules.klass(t)["threat"] for t in targets]
        t = self.rng.choices(targets, weights)[0]
        actor = Monster(**{k: m[k] for k in ("id", "name", "kind", "glyph", "level", "max_hp", "hp", "ac", "atk", "dice")})
        atk = m["atk"] - (3 if m.get("conds", {}).get("frightened") else 0)
        nat, total, band = self.check(actor, "attack", atk, self.rules.ac(t), {"encounter_id": self.combat["encounter_id"]})
        if band in ("fail", "fumble"):
            self.fx("miss", m["name"], t.name)
            return
        crit = band == "crit"
        p = self.power()
        dmg = self.roll(m["dice"], crit) + m["level"] // 2 + round((p - 1) * 4)
        if m["boss"]:
            dmg += m["level"] // 4
        if "rage" in m["abilities"] and m["hp"] < m["max_hp"] * 0.4:
            dmg = int(dmg * 1.5)
        if band == "close":
            dmg = max(1, dmg // 2)
        verb = "CRITS" if crit else "grazes" if band == "close" else "hits"
        self.log(f"{m['name']} {verb} {t.name} for {dmg}.", "combat", 0)
        self.fx("crit" if crit else "hit", m["name"], t.name, dmg)
        self.damage_hero(t, dmg, m)
        if "drain" in m["abilities"]:
            m["hp"] = min(m["max_hp"], m["hp"] + dmg // 2)
        for ab, (cond, chance) in ON_HIT.items():
            if ab in m["abilities"] and t.standing and self.rng.random() < chance and not self.warded(t):
                t.conds[cond] = COND_ROUNDS[cond]
                self.log(f"{t.name} is {cond}!", "combat", 1 if cond in SKIP else 0, hero=t)
        if "hull" in m["abilities"] and self.ship and self.world.is_water(*self.pos) and self.rng.random() < 0.2:
            n = self.roll("1d6") + m["level"] // 4
            self.log(f"{m['name']} smashes into {self.ship['name']}'s hull ({n}).", "combat", 1)
            self.hull_damage(n)
            if not self.combat:
                return
        thorns = self.rules.effects(t).get("thorns")
        if thorns:
            m["hp"] -= thorns

    def damage_hero(self, h, dmg, monster=None, cause=None):
        if not h.alive:
            return
        h.count("damage_taken", dmg)
        name = monster["name"] if monster else cause
        if self.combat and monster:
            self.combat["last_hit"][str(h.id)] = name
        if h.status == "down":
            h.death_fails += 2 if dmg >= 10 else 1
            if h.death_fails >= 3:
                self.kill_hero(h, f"slain by {name}", monster and monster["kind"])
                self.credit(name, h.name)
            return
        h.hp -= dmg
        if h.hp > 0:
            return
        overflow = -h.hp
        eff = self.rules.effects(h)
        if eff.get("death_ward", 0) > h.ward_used:
            h.ward_used += 1
            h.hp = 1
            ward = h.relic["name"] if h.relic and h.relic["effects"].get("death_ward") else (h.trinket["name"] if h.trinket else "ward")
            self.log(f"✧ {h.name}'s {ward} flares. Death is denied!", "combat", 2, hero=h)
            return
        if eff.get("relentless") and h.uses.get("relentless", 0) < eff["relentless"] and overflow < h.max_hp:
            h.uses["relentless"] = h.uses.get("relentless", 0) + 1
            h.hp = 1
            self.log(f"{h.name} refuses to fall!", "combat", 1, hero=h)
            return
        if overflow >= h.max_hp:
            self.kill_hero(h, f"obliterated by {name}", monster and monster["kind"])
            self.credit(name, h.name)
            return
        h.hp = 0
        h.status = "down"
        h.death_fails = h.death_saves = 0
        h.count("downs")
        self.log(f"✖ {h.name} goes down!", "combat", 1, hero=h)
        self.fx("down", name, h.name)
        if self.combat:
            for f in self.friends_of(h):
                if f.standing and not f.conds.get("fury"):
                    f.conds["fury"] = COND_ROUNDS["fury"]
                    self.log(f"{f.name} sees {h.name.split()[0]} fall and flies into a fury!", "combat", 1, hero=f)

    # ---------- nemeses & loot ----------

    def make_nemesis(self, m, victims):
        nem = next((n for n in self.world.nemeses if n["id"] == m["nemesis"]), None) if m["nemesis"] else None
        if nem:
            nem["kills"] += len(victims)
            nem["victims"] += victims
            nem["level"] += 1
        else:
            epithet = self.rng.choice(["the Hero-Eater", "Widowmaker", "the Party-Killer", "Bane of Heroes", "the Grave-Filler",
                                       "Who Walks Away", "the Unfed", "Last Thing They Saw"])
            nem = {"id": m["id"], "name": m["name"] if m["boss"] else f"{self.namer.first()} {epithet}, {m['kind']}",
                   "kind": m["kind"], "level": m["level"] + 1, "kills": len(victims), "victims": victims,
                   "location_id": self.loc_id, "day": self.day}
            self.world.nemeses.append(nem)
        self.record("deadliest", nem["kills"], nem["name"], f"{nem['kind']}, {nem['kills']} heroes")
        self.log(f"☗ {nem['name']} becomes a nemesis, having slain {', '.join(victims)}.", "nemesis", 3)

    def nemesis_slain(self, m):
        nem = next((n for n in self.world.nemeses if n["id"] == m["nemesis"]), None)
        if not nem:
            return
        self.world.nemeses.remove(nem)
        self.log(f"✦ AVENGED! {nem['name']} is dead. {', '.join(nem['victims'])} can rest.", "nemesis", 3)
        if self.loc_id:
            self.world.remember(self.loc_id, self.day, f"{nem['name']} was finally slain.")

    def roll_loot(self, boss=False):
        alive = [h for h in self.party if h.alive]
        if not alive:
            return
        chance = (0.35 if boss else 0.05) * self.mod("loot_mult", 1.0)
        if self.rng.random() < chance:
            level = self.party_level()
            cap = 1 + level // 4 + (1 if boss else 0) + (1 if self.region() >= 2 else 0)
            pool = [t for t in self.c.items["trinkets"] if t["rarity"] <= cap]
            item = self.rng.choices(pool, [1 / t["rarity"] for t in pool])[0]
            taker = min(alive, key=lambda h: h.trinket["rarity"] if h.trinket else 0)
            if not taker.trinket or taker.trinket["rarity"] < item["rarity"]:
                taker.trinket = {"name": item["name"], "rarity": item["rarity"], "effects": item["effects"]}
                self.rules.recalc(taker)
                taker.note(self.day, f"Found the {item['name']}.")
                self.log(f"✧ {taker.name} claims the {item['name']}!", "loot", 2, hero=taker)
            else:
                self.give_gold(taker, 50 * item["rarity"], "sold trinket")
                self.log(f"The party finds a {item['name']} and sells it.", "loot", 1)
        if self.rng.random() < (0.5 if boss else 0.15):
            h = min(alive, key=lambda a: a.potions)
            h.potions += 1
            self.log(f"{h.name} finds a healing potion.", "loot", 0, hero=h)
