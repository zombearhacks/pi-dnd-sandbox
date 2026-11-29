import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY, tick INTEGER, day INTEGER, saved_at REAL, state TEXT);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, tick INTEGER, day INTEGER, kind TEXT, importance INTEGER,
    text TEXT, hero_id INTEGER, quest_id INTEGER, location_id INTEGER, data TEXT);
CREATE TABLE IF NOT EXISTS rolls(id INTEGER PRIMARY KEY, tick INTEGER, actor_kind TEXT, actor_id INTEGER,
    actor_name TEXT, purpose TEXT, natural INTEGER, modifier INTEGER, total INTEGER, target INTEGER, band TEXT,
    quest_id INTEGER, encounter_id INTEGER);
CREATE TABLE IF NOT EXISTS heroes(id INTEGER PRIMARY KEY, name TEXT, race TEXT, class TEXT, trait TEXT,
    party_no INTEGER, joined_tick INTEGER, joined_day INTEGER, ended_tick INTEGER, ended_day INTEGER,
    fate TEXT, cause TEXT, final_level INTEGER, final_state TEXT);
CREATE TABLE IF NOT EXISTS quests(id INTEGER PRIMARY KEY, title TEXT, kind TEXT, difficulty INTEGER, town_id INTEGER,
    site_id INTEGER, giver TEXT, steps INTEGER, status TEXT, started_tick INTEGER, started_day INTEGER,
    ended_tick INTEGER, ended_day INTEGER, reward_gold INTEGER, reward_xp INTEGER, votes TEXT);
CREATE TABLE IF NOT EXISTS encounters(id INTEGER PRIMARY KEY, quest_id INTEGER, idx INTEGER, kind TEXT, name TEXT,
    level INTEGER, dc INTEGER, outcome TEXT, tick INTEGER);
CREATE TABLE IF NOT EXISTS kills(id INTEGER PRIMARY KEY, tick INTEGER, day INTEGER, hero_id INTEGER, monster TEXT,
    monster_kind TEXT, monster_level INTEGER, boss INTEGER, quest_id INTEGER, encounter_id INTEGER);
CREATE TABLE IF NOT EXISTS locations(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, x INTEGER, y INTEGER,
    created_tick INTEGER);
CREATE TABLE IF NOT EXISTS gold(id INTEGER PRIMARY KEY, tick INTEGER, hero_id INTEGER, amount INTEGER, reason TEXT);
CREATE TABLE IF NOT EXISTS inputs(id INTEGER PRIMARY KEY, received_tick INTEGER, source TEXT, kind TEXT,
    target TEXT, applied_tick INTEGER, result TEXT);
CREATE INDEX IF NOT EXISTS rolls_actor ON rolls(actor_kind, actor_id);
CREATE INDEX IF NOT EXISTS rolls_purpose ON rolls(purpose);
CREATE INDEX IF NOT EXISTS events_tick ON events(tick);
CREATE INDEX IF NOT EXISTS kills_hero ON kills(hero_id);
CREATE INDEX IF NOT EXISTS gold_hero ON gold(hero_id);
"""


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(SCHEMA)
        from .retention import ensure
        ensure(self.db)
        self.db.execute("""CREATE VIEW IF NOT EXISTS roll_counts AS
            SELECT actor_kind, actor_id, actor_name, purpose, natural, band, COUNT(*) AS n FROM rolls
            GROUP BY actor_kind, actor_id, actor_name, purpose, natural, band
            UNION ALL SELECT actor_kind, actor_id, actor_name, purpose, natural, band, n FROM rolls_rollup""")
        self.db.commit()

    def insert(self, table, **row):
        cols = ",".join(row)
        marks = ",".join("?" * len(row))
        cur = self.db.execute(f"INSERT INTO {table}({cols}) VALUES ({marks})", tuple(row.values()))
        return cur.lastrowid

    def update(self, table, row_id, **row):
        sets = ",".join(f"{k}=?" for k in row)
        self.db.execute(f"UPDATE {table} SET {sets} WHERE id=?", (*row.values(), row_id))

    def upsert_hero(self, hero_id, **row):
        cols = ",".join(["id", *row])
        marks = ",".join("?" * (len(row) + 1))
        sets = ",".join(f"{k}=excluded.{k}" for k in row)
        self.db.execute(f"INSERT INTO heroes({cols}) VALUES ({marks}) ON CONFLICT(id) DO UPDATE SET {sets}",
                        (hero_id, *row.values()))

    def meta(self, key, value=None):
        if value is None:
            row = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
            return row[0] if row else None
        self.db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, str(value)))

    def save(self, tick, day, state):
        self.db.execute("INSERT INTO snapshots(tick, day, saved_at, state) VALUES (?,?,?,?)",
                        (tick, day, time.time(), json.dumps(state, separators=(",", ":"))))
        self.db.execute("DELETE FROM snapshots WHERE id NOT IN (SELECT id FROM snapshots ORDER BY id DESC LIMIT 3)")
        self.db.commit()

    def latest(self):
        row = self.db.execute("SELECT state FROM snapshots ORDER BY id DESC LIMIT 1").fetchone()
        return json.loads(row[0]) if row else None

    def close(self):
        self.db.close()


def reader(path):
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
    db.row_factory = sqlite3.Row
    return db
