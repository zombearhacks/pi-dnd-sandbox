"""Plain-English findings computed from the save's data. Each returns (title, text) or None when there's too little data."""


def _one(db, sql, *args):
    return db.execute(sql, args).fetchone()


def class_danger(db, pub):
    rows = db.execute("""SELECT class, COUNT(*) n, SUM(fate IS NOT NULL) d FROM heroes GROUP BY class
                         HAVING n >= 5""").fetchall()
    if len(rows) < 3:
        return None
    rates = sorted(((d / n, c, n) for c, n, d in rows), reverse=True)
    (hi, worst, _), (lo, best, _) = rates[0], rates[-1]
    return ("Deadliest calling", f"{worst.title()}s have died at {hi:.0%} of those who took up the path; "
                                 f"{best}s only {lo:.0%}.")


def career_length(db, pub):
    r = _one(db, "SELECT COUNT(*), AVG(final_level), SUM(final_level >= 10) FROM heroes WHERE fate IS NOT NULL")
    if not r or r[0] < 5:
        return None
    return ("Careers", f"Of {r[0]} fallen heroes, the average died at level {r[1]:.1f}. "
                       f"Only {r[2]} ({r[2] / r[0]:.0%}) ever reached level 10.")


def dice_fairness(db, pub):
    r = _one(db, "SELECT SUM(n), SUM(CASE WHEN natural=20 THEN n END), SUM(CASE WHEN natural=1 THEN n END) "
                 "FROM roll_counts WHERE actor_kind='hero'")
    if not r or not r[0] or r[0] < 200:
        return None
    total, n20, n1 = r[0], r[1] or 0, r[2] or 0
    mood = "the dice favor the heroes" if n20 > n1 * 1.05 else "the dice are cruel" if n1 > n20 * 1.05 else "the dice are honest"
    return ("The dice", f"{total:,} hero rolls: {n20 / total:.2%} natural 20s, {n1 / total:.2%} natural 1s "
                        f"(5% expected). So far {mood}.")


def killer(db, pub):
    k = pub.get("killers") or []
    if not k:
        return None
    kind, n = k[0]
    return ("Most feared", f"{kind.title()}s have killed {n} heroes, more than anything else in the world.")


def quest_odds(db, pub):
    rows = db.execute("""SELECT difficulty, COUNT(*), AVG(status='done') FROM quests
                         WHERE status NOT IN ('active') GROUP BY difficulty HAVING COUNT(*) >= 3""").fetchall()
    if len(rows) < 3:
        return None
    best = max(rows, key=lambda r: r[2])
    worst = min(rows, key=lambda r: r[2])
    return ("Quest odds", f"Difficulty-{best[0]} quests succeed {best[2]:.0%} of the time; "
                          f"difficulty-{worst[0]} only {worst[2]:.0%}.")


def deadly_place(db, pub):
    locs = [l for l in pub.get("locations", []) if l["deaths"]]
    if not locs:
        return None
    l = max(locs, key=lambda l: l["deaths"])
    return ("Cursed ground", f"{l['name']} has claimed {l['deaths']} heroes. The locals won't go near it.")


def lifespan(db, pub):
    r = _one(db, "SELECT AVG(ended_day - joined_day) FROM heroes WHERE fate IS NOT NULL")
    if not r or r[0] is None or not pub.get("party"):
        return None
    oldest = max(pub["party"], key=lambda h: h["days"])
    verdict = "is already beating the odds" if oldest["days"] > r[0] else "has a way to go to beat the average"
    return ("Living on borrowed time", f"The average hero lasts {r[0]:.0f} days. {oldest['name']} has survived "
                                       f"{oldest['days']} and {verdict}.")


def spending(db, pub):
    rows = dict(db.execute("""SELECT CASE WHEN reason LIKE '%tier%' THEN 'gear' WHEN reason='potion' THEN 'potions'
                              WHEN reason='inn' THEN 'inns' WHEN reason='skill fail' THEN 'bribes and losses'
                              ELSE 'other' END, -SUM(amount) FROM gold
                              WHERE amount < 0 GROUP BY 1""").fetchall())
    total = sum(v for v in rows.values() if v)
    if total < 200:
        return None
    top = max(rows, key=rows.get)
    return ("Where the gold goes", f"Heroes have spent {total:,} gold; {rows[top] / total:.0%} of it on {top}.")


def retreats(db, pub):
    r = _one(db, "SELECT COUNT(*), SUM(outcome='fled'), SUM(outcome='lost') FROM encounters WHERE kind='boss'")
    if not r or r[0] < 5:
        return None
    return ("Boss fights", f"{r[0]} boss fights: {r[0] - (r[1] or 0) - (r[2] or 0)} won, {r[1] or 0} fled, "
                           f"{r[2] or 0} ended in a massacre.")


FINDINGS = (class_danger, career_length, dice_fairness, killer, quest_odds, deadly_place, lifespan, spending, retreats)


def compute(db, pub):
    out = []
    for f in FINDINGS:
        try:
            r = f(db, pub)
        except Exception:
            r = None
        if r:
            out.append({"title": r[0], "text": r[1]})
    return out
