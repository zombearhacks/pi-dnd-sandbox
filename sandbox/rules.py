from dataclasses import dataclass, field, asdict

STATS = ("str", "dex", "con", "int", "wis", "cha")
CONDITIONS = ("fine", "hurt", "badly hurt", "down", "dead")


def mod(score):
    return (score - 10) // 2


def prof(level):
    return 2 + (level - 1) // 4


def parse_dice(expr):
    n, s = expr.lower().split("d")
    return int(n or 1), int(s)


def xp_for_next(level):
    return int(100 * level ** 1.6)


@dataclass
class Hero:
    id: int
    name: str
    race: str
    cls: str
    trait: str
    stats: dict
    level: int = 1
    xp: int = 0
    max_hp: int = 1
    hp: int = 1
    max_mana: int = 0
    mana: int = 0
    gold: int = 0
    weapon: dict = field(default_factory=dict)
    armor: dict = field(default_factory=dict)
    trinket: dict | None = None
    potions: int = 1
    status: str = "fine"
    death_fails: int = 0
    death_saves: int = 0
    blessed: int = 0
    ward_used: int = 0
    uses: dict = field(default_factory=dict)
    joined_tick: int = 0
    joined_day: int = 0
    party_no: int = 1
    tally: dict = field(default_factory=dict)

    @property
    def alive(self):
        return self.status != "dead"

    @property
    def standing(self):
        return self.status not in ("down", "dead")

    def condition(self):
        if self.status in ("down", "dead"):
            return self.status
        r = self.hp / max(1, self.max_hp)
        return "fine" if r > 0.66 else "hurt" if r > 0.33 else "badly hurt"

    def count(self, key, n=1):
        self.tally[key] = self.tally.get(key, 0) + n

    def to_dict(self):
        return asdict(self)


@dataclass
class Monster:
    id: int
    name: str
    kind: str
    glyph: str
    level: int
    max_hp: int
    hp: int
    ac: int
    atk: int
    dice: str
    boss: bool = False
    nemesis: int | None = None

    @property
    def standing(self):
        return self.hp > 0

    def to_dict(self):
        return asdict(self)


class Rules:
    def __init__(self, content):
        self.c = content

    def klass(self, hero):
        return self.c.classes[hero.cls]

    def effects(self, hero):
        out = {}
        sources = [self.c.races[hero.race].get("effects", {})]
        if hero.trinket:
            sources.append(hero.trinket.get("effects", {}))
        for src in sources:
            for k, v in src.items():
                out[k] = min(out.get(k, 20), v) if k == "crit_range" else out.get(k, 0) + v
        return out

    def ac(self, hero):
        k = self.klass(hero)
        return k["armor"] + min(mod(hero.stats["dex"]), k["dex_cap"]) + hero.armor.get("bonus", 0)

    def attack_bonus(self, hero, stat=None):
        stat = stat or self.klass(hero)["primary"]
        return prof(hero.level) + mod(hero.stats[stat]) + hero.weapon.get("bonus", 0)

    def damage_bonus(self, hero, stat=None):
        stat = stat or self.klass(hero)["primary"]
        return max(0, mod(hero.stats[stat])) + hero.weapon.get("bonus", 0)

    def skill_bonus(self, hero, stat):
        return mod(hero.stats[stat]) + hero.level // 2 + self.effects(hero).get("keen", 0)

    def initiative_bonus(self, hero):
        return mod(hero.stats["dex"]) + self.effects(hero).get("first_strike", 0)

    def recalc(self, hero):
        k = self.klass(hero)
        hd = k["hit_die"]
        con = mod(hero.stats["con"])
        tough = self.effects(hero).get("tough", 0)
        hp = hd + con + (hero.level - 1) * (hd // 2 + 1 + con) + tough * hero.level
        old_max = hero.max_hp
        hero.max_hp = max(hero.level, hp)
        if hero.standing:
            hero.hp = min(hero.max_hp, hero.hp + max(0, hero.max_hp - old_max))
        mstat = k.get("mana_stat")
        hero.max_mana = 0 if not mstat else k["mana_per_level"] * hero.level + max(0, mod(hero.stats[mstat]))
        hero.mana = min(hero.mana, hero.max_mana)

    def abilities(self, hero):
        return [a for a in self.klass(hero).get("abilities", []) if a.get("min_level", 1) <= hero.level]

    def biggest_stat(self, hero):
        stat = max(STATS, key=lambda s: hero.stats[s])
        return stat, hero.stats[stat]
