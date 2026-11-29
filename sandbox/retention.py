"""Nightly maintenance: archive old detail rows to gzip, roll up rolls, purge. Highlights are kept forever."""
import gzip
import json
import time
from datetime import date, datetime, timedelta

ROLLUP = """CREATE TABLE IF NOT EXISTS rolls_rollup(actor_kind TEXT, actor_id INTEGER, actor_name TEXT, purpose TEXT,
    natural INTEGER, band TEXT, n INTEGER)"""


def ensure(db):
    db.execute(ROLLUP)
    db.execute("CREATE TABLE IF NOT EXISTS tick_marks(date TEXT PRIMARY KEY, first_tick INTEGER)")


def maintain(store, cfg, tick, log, now=None):
    now = now or datetime.now()
    db = store.db
    ensure(db)
    today = now.date().isoformat()
    db.execute("INSERT OR IGNORE INTO tick_marks VALUES (?,?)", (today, tick))
    if now.hour < cfg["maintenance_hour"] or store.meta("maintained") == today:
        db.commit()
        return False
    cutoff_date = (now.date() - timedelta(days=cfg["keep_days"])).isoformat()
    row = db.execute("SELECT MAX(first_tick) FROM tick_marks WHERE date <= ?", (cutoff_date,)).fetchone()
    cutoff = row[0] if row and row[0] is not None else None
    store.meta("maintained", today)
    if cutoff is None:
        db.commit()
        return False
    t0 = time.time()
    if cfg.get("archive", True):
        out = store.path.parent / "archive" / store.path.stem
        out.mkdir(parents=True, exist_ok=True)
        for table, where in (("rolls", "tick < ?"), ("events", "tick < ? AND importance = 0")):
            cur = db.execute(f"SELECT * FROM {table} WHERE {where}", (cutoff,))
            cols = [d[0] for d in cur.description]
            path = out / f"{today}-{table}.jsonl.gz"
            with gzip.open(path, "at") as f:
                for r in cur:
                    f.write(json.dumps(dict(zip(cols, r))) + "\n")
    db.execute("""INSERT INTO rolls_rollup SELECT actor_kind, actor_id, actor_name, purpose, natural, band, COUNT(*)
                  FROM rolls WHERE tick < ? GROUP BY actor_kind, actor_id, actor_name, purpose, natural, band""", (cutoff,))
    rolls = db.execute("DELETE FROM rolls WHERE tick < ?", (cutoff,)).rowcount
    events = db.execute("DELETE FROM events WHERE tick < ? AND importance = 0", (cutoff,)).rowcount
    db.commit()
    log(f"Nightly upkeep: archived and purged {rolls} rolls and {events} minor events ({time.time() - t0:.1f}s).",
        "system", 0)
    return True
