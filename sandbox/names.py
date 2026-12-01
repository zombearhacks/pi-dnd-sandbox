class Namer:
    def __init__(self, rng, names, used=None):
        self.rng = rng
        self.n = names
        self.used = set(used or [])

    def _unique(self, make, keys):
        name = make()
        for _ in range(300):
            if not any(k in self.used for k in keys(name)):
                break
            name = make()
        self.used.update(keys(name))
        return name

    def first(self):
        r, n = self.rng, self.n
        return f"{r.choice(n['first_a'])}{r.choice(n['first_b'])}"

    def person(self):
        r, n = self.rng, self.n
        return self._unique(lambda: f"{self.first()} {r.choice(n['surname_a'])}{r.choice(n['surname_b'])}",
                            lambda name: [name.split()[0]])

    def town(self):
        r, n = self.rng, self.n
        return self._unique(lambda: f"{r.choice(n['town_a'])}{r.choice(n['town_b'])}", lambda name: [name])

    def site(self, kind):
        r, n = self.rng, self.n
        nouns = n["site_noun"].get(kind) or n["site_noun"]["ruin"]
        return self._unique(lambda: f"{r.choice(n['site_adj'])} {r.choice(nouns)}", lambda name: [name])

    def landmass(self, kind):
        r, n = self.rng, self.n
        pats = n["isles"] if kind == "island" else n["continents"]
        make = lambda: r.choice(pats).format(a=r.choice(n["island_a"]), b=r.choice(n["island_b"]),
                                             n=self.first())
        return self._unique(make, lambda name: [name])

    def ship(self):
        r, n = self.rng, self.n
        return self._unique(lambda: f"the {r.choice(n['ship_a'])} {r.choice(n['ship_b'])}", lambda name: [name])
