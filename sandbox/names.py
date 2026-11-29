class Namer:
    def __init__(self, rng, names, used=None):
        self.rng = rng
        self.n = names
        self.used = set(used or [])

    def _unique(self, make):
        for _ in range(200):
            name = make()
            key = name.split()[0]
            if key not in self.used:
                self.used.add(key)
                return name
        return make()

    def person(self):
        r, n = self.rng, self.n
        return self._unique(lambda: f"{r.choice(n['first_a'])}{r.choice(n['first_b'])} "
                                    f"{r.choice(n['surname_a'])}{r.choice(n['surname_b'])}")

    def town(self):
        r, n = self.rng, self.n
        return self._unique(lambda: f"{r.choice(n['town_a'])}{r.choice(n['town_b'])}")

    def site(self, kind):
        r, n = self.rng, self.n
        return self._unique(lambda: f"{r.choice(n['site_adj'])} {r.choice(n['site_noun'][kind])}")
