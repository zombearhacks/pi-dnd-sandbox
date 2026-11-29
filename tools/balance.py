"""Run several seeds headless and print balance numbers. Usage: python3 tools/balance.py [ticks] [seeds]"""
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sandbox import config
from sandbox.engine import Engine
from sandbox.store import Store

ticks = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
seeds = int(sys.argv[2]) if len(sys.argv) > 2 else 4
content = config.load()
tmp = Path(tempfile.mkdtemp())
for seed in range(1, seeds + 1):
    path = tmp / f"b{seed}.db"
    eng = Engine(content, Store(path), seed=seed)
    eng.simulate(ticks)
    db = sqlite3.connect(path)
    q = lambda s: db.execute(s).fetchall()
    t = eng.totals
    lvl = q("SELECT AVG(final_level), MAX(final_level) FROM heroes WHERE fate IS NOT NULL")[0]
    life = q("SELECT AVG(ended_day-joined_day) FROM heroes WHERE fate IS NOT NULL")[0][0] or 0
    byd = q("SELECT difficulty, ROUND(100.0*SUM(status='done')/COUNT(*)), COUNT(*) FROM quests WHERE status!='active' GROUP BY difficulty")
    causes = q("SELECT e.kind, COUNT(*) FROM heroes h JOIN encounters e ON 0 GROUP BY 1 LIMIT 0")
    print(f"seed {seed}: day {eng.day:4} | deaths {t['deaths']:3} wipes {t['wipes']:2} legends {t['legends']} | "
          f"death lvl avg {lvl[0] or 0:.1f} max {lvl[1]} | life {life:.1f}d | quests ok {t['quests_done']} "
          f"fail {t['quests_failed']} flee {t['quests_abandoned']} | top lvl {eng.records.get('highest_level', {}).get('value')}")
    print("   success% by difficulty:", " ".join(f"D{d}:{p:.0f}%({n})" for d, p, n in byd))
