import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from sandbox import config, insights
from sandbox.engine import Engine
from sandbox.gods import KINDS
from sandbox.retention import maintain
from sandbox.store import Store, reader
from sandbox.world import World

CONTENT = config.load()


def engine(seed=1, path=None):
    path = path or Path(tempfile.mkdtemp()) / "t.db"
    return Engine(CONTENT, Store(path), seed=seed), path


class EngineTests(unittest.TestCase):
    def test_same_seed_same_world(self):
        a, _ = engine(5)
        b, _ = engine(5)
        a.simulate(500)
        b.simulate(500)
        self.assertEqual(a.world.ascii(fog=False), b.world.ascii(fog=False))
        self.assertEqual(a.totals, b.totals)
        self.assertEqual([l["name"] for l in a.world.landmasses], [l["name"] for l in b.world.landmasses])

    def test_resume_continues_identically(self):
        a, path = engine(9)
        a.simulate(300)
        a.save()
        a.store.close()
        resumed = Engine(CONTENT, Store(path))
        self.assertEqual(resumed.tick, a.tick)
        self.assertEqual([h.name for h in resumed.party], [h.name for h in a.party])
        resumed.simulate(200)
        self.assertEqual(resumed.tick, 500)

    def test_every_god_input_applies(self):
        e, _ = engine(3)
        e.simulate(50)
        for kind in KINDS:
            e.submit(kind, "test")
            e.step()
        e.simulate(200)
        e.save()
        rows = e.store.db.execute("SELECT kind FROM inputs").fetchall()
        self.assertEqual(len(rows), len(KINDS))

    def test_long_soak_numbers_stay_sane(self):
        e, path = engine(11)
        e.simulate(15000)
        db = sqlite3.connect(path)
        self.assertGreater(e.totals["quests_done"], 20)
        self.assertGreater(e.totals["kills"], 100)
        self.assertTrue(all(h.hp <= h.max_hp for h in e.party))
        self.assertTrue(all(h.gold >= 0 for h in e.party))
        self.assertTrue(3 <= len(e.party) <= CONTENT.cfg["party"]["max_size"] or e.phase == "wiped")
        alive_rows = db.execute("SELECT COUNT(*) FROM heroes WHERE fate IS NULL").fetchone()[0]
        self.assertEqual(alive_rows, len(e.party) + len(e.recruits))
        levels = db.execute("SELECT MAX(final_level) FROM heroes").fetchone()[0]
        self.assertLessEqual(levels, CONTENT.cfg["difficulty"]["level_cap"])

    def test_d20_is_fair(self):
        e, path = engine(2)
        e.simulate(8000)
        db = sqlite3.connect(path)
        counts = dict(db.execute("SELECT natural, COUNT(*) FROM rolls WHERE purpose != 'death save' "
                                 "AND actor_kind='monster' GROUP BY natural"))
        total = sum(counts.values())
        for face in range(1, 21):
            self.assertAlmostEqual(counts.get(face, 0) / total, 0.05, delta=0.015)

    def test_quests_carry_a_story(self):
        e, _ = engine(4)
        for _ in range(3000):
            e.step()
            if e.quest and e.quest.get("story") and e.quest["story"]["beats"]:
                break
        story = e.quest["story"]
        self.assertTrue(story["hook"])
        self.assertTrue(story["why"])
        self.assertTrue(story["beats"])

    def test_nightly_purge_keeps_stats(self):
        e, path = engine(6)
        cfg = {"keep_days": 1, "archive": True, "maintenance_hour": 4}
        e.simulate(2000)
        maintain(e.store, cfg, 0, e.log, now=datetime(2026, 1, 1, 3))
        before = e.store.db.execute("SELECT SUM(n) FROM roll_counts").fetchone()[0]
        e.simulate(500)
        e.store.db.execute("UPDATE tick_marks SET first_tick=? WHERE date='2026-01-01'", (e.tick,))
        self.assertTrue(maintain(e.store, cfg, e.tick, e.log, now=datetime(2026, 1, 3, 5)))
        self.assertEqual(e.store.db.execute("SELECT COUNT(*) FROM rolls WHERE tick < ?", (e.tick,)).fetchone()[0], 0)
        after = e.store.db.execute("SELECT SUM(n) FROM roll_counts").fetchone()[0]
        self.assertGreater(after, before)
        self.assertTrue(list((path.parent / "archive" / path.stem).glob("*.jsonl.gz")))
        self.assertFalse(maintain(e.store, cfg, e.tick, e.log, now=datetime(2026, 1, 3, 6)))

    def test_world_is_infinite_and_deterministic(self):
        w1, w2 = World(77), World(77)
        far = [(5000, -3000), (-12345, 678), (0, 0)]
        self.assertEqual([w1.terrain_at(*c) for c in far], [w2.terrain_at(*c) for c in far])
        self.assertTrue(any(w1.is_water(x, 0) for x in range(-400, 400, 7)))  # there is sea to sail
        self.assertFalse(World(7).is_water(0, 0) and World(99).is_water(0, 0))  # home is land

    def test_seen_map_round_trips(self):
        e, _ = engine(12)
        e.simulate(200)
        d = e.world.to_dict()
        w = World.from_dict(d)
        self.assertEqual(w.seen, e.world.seen)
        self.assertEqual(len(w.locations), len(e.world.locations))
        self.assertNotIn("terrain", d)  # terrain is regenerated from the seed, never saved (ADR 0005)

    def test_home_has_a_port(self):
        for seed in (1, 7, 42):
            e, _ = engine(seed)
            self.assertTrue(any(t["port"] for t in e.world.towns()), seed)

    def test_ship_sails_and_discovers(self):
        e, _ = engine(7)
        h = e.party[0]
        e.give_gold(h, 20000, "test")
        port = next(t for t in e.world.towns() if t["port"])
        e.shipyard(port)
        self.assertIsNotNone(e.ship)
        e.pos = [port["x"], port["y"]]
        target = next(c for c in e.world.frontier((port["x"], port["y"]), e.rng, reach=40) if e.route(c))
        self.assertTrue(e.world.is_water(*target))
        path = e.route(target)
        self.assertTrue(path, "a ship can reach the frontier")
        self.assertTrue(any(e.world.is_water(*p) for p in path))

    def test_no_ship_no_sea(self):
        e, _ = engine(7)
        e.ship = None
        path = e.world.path((0, 0), (300, 0), ship=False)
        self.assertTrue(all(not e.world.is_water(*p) for p in path))

    def test_heroes_have_stories_and_dreams(self):
        e, _ = engine(5)
        for h in e.party:
            self.assertTrue(h.story["background"] and h.story["motive"])
            self.assertTrue(h.goal and h.goal["text"])
            self.assertIsNotNone(e.goal_public(h))

    def test_monster_abilities_and_conditions(self):
        e, _ = engine(3)
        mons = [e.make_monster("giant spider", 5) for _ in range(3)]
        e.start_combat(mons, "test", "travel")
        for _ in range(30):
            if not e.combat:
                break
            e.combat_round()
        self.assertTrue(e.store.db.execute("SELECT COUNT(*) FROM events WHERE text LIKE '%poisoned%' "
                                           "OR text LIKE '%restrained%'").fetchone()[0] > 0)

    def test_old_format_snapshot_is_not_loaded(self):
        path = Path(tempfile.mkdtemp()) / "old.db"
        st = Store(path)
        st.save(10, 1, {"seed": 1, "tick": 10})  # a v1-shaped snapshot
        st.close()
        e = Engine(CONTENT, Store(path), seed=4)
        self.assertEqual(e.tick, 0)  # started fresh instead of crashing on the old shape

    def test_public_visitors_are_read_only(self):
        import json as _json
        import urllib.error
        import urllib.request
        from sandbox.server import serve
        e, path = engine(13)
        e.save()
        httpd = serve(e, path, "127.0.0.1", 0)
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        try:
            post = lambda headers: urllib.request.urlopen(urllib.request.Request(
                base + "/api/input", data=_json.dumps({"kind": "loot"}).encode(),
                headers={"Content-Type": "application/json", **headers}))
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                post({"Cf-Connecting-IP": "203.0.113.9"})
            self.assertEqual(ctx.exception.code, 403)
            self.assertEqual(post({}).status, 200)  # the home network can still play god
            r = urllib.request.urlopen(base + "/api/state")
            self.assertIn("s-maxage=2", r.headers["Cache-Control"])
        finally:
            httpd.shutdown()

    def test_insights_render(self):
        e, path = engine(8)
        e.simulate(12000)
        e.save()
        found = insights.compute(reader(path), e.public)
        self.assertGreaterEqual(len(found), 5)


if __name__ == "__main__":
    unittest.main()
