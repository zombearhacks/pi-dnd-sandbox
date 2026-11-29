import sqlite3
import tempfile
import unittest
from pathlib import Path

from sandbox import config
from sandbox.engine import Engine
from sandbox.gods import KINDS
from sandbox.store import Store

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


if __name__ == "__main__":
    unittest.main()
