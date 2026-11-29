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

    def person(self):
        r, n = self.rng, self.n
        return self._unique(lambda: f"{r.choice(n['first_a'])}{r.choice(n['first_b'])} "
                                    f"{r.choice(n['surname_a'])}{r.choice(n['surname_b'])}",
                            lambda name: name.split())

    def town(self):
        r, n = self.rng, self.n
        return self._unique(lambda: f"{r.choice(n['town_a'])}{r.choice(n['town_b'])}", lambda name: [name])

    def site(self, kind):
        r, n = self.rng, self.n
        return self._unique(lambda: f"{r.choice(n['site_adj'])} {r.choice(n['site_noun'][kind])}",
                            lambda name: [name])
