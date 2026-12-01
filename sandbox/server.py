import json
import mimetypes
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import insights
from .gods import KINDS
from .store import reader

WEB = Path(__file__).resolve().parent.parent / "web"

# Seconds Cloudflare may serve a cached copy (ADR 0006). One Pi answer covers every viewer in that window.
EDGE_TTL = {"/api/state": 2, "/api/world": 10, "/api/chronicle": 15, "/api/bestiary": 30, "/api/roster": 15,
            "/api/stats": 15, "/api/insights": 30, "/api/hero/": 5}
STATIC_TTL = 300

STATS_SQL = {
    "d20": "SELECT natural AS k, SUM(n) AS n FROM roll_counts WHERE actor_kind='hero' GROUP BY natural ORDER BY natural",
    "bands": "SELECT band AS k, SUM(n) AS n FROM roll_counts WHERE actor_kind='hero' GROUP BY band ORDER BY n DESC",
    "kills_by_monster": "SELECT monster_kind AS k, COUNT(*) AS n FROM kills GROUP BY monster_kind ORDER BY n DESC LIMIT 16",
    "deaths_by_class": "SELECT class AS k, COUNT(*) AS n FROM heroes WHERE fate='died' GROUP BY class ORDER BY n DESC",
    "deaths_by_level": "SELECT final_level AS k, COUNT(*) AS n FROM heroes WHERE fate='died' GROUP BY final_level ORDER BY final_level",
    "fates": "SELECT COALESCE(fate, 'adventuring') AS k, COUNT(*) AS n FROM heroes GROUP BY fate ORDER BY n DESC",
    "quest_outcomes": "SELECT status AS k, COUNT(*) AS n FROM quests GROUP BY status ORDER BY n DESC",
    "quest_kinds": "SELECT kind AS k, COUNT(*) AS n FROM quests GROUP BY kind ORDER BY n DESC",
    "quests_by_difficulty": "SELECT difficulty AS k, ROUND(100.0*SUM(status='done')/COUNT(*),1) AS n FROM quests WHERE status!='active' GROUP BY difficulty ORDER BY difficulty",
    "luckiest": """SELECT h.name || ' (' || h.class || ')' AS k, ROUND(1.0*SUM(r.natural*r.n)/SUM(r.n),2) AS n
                   FROM roll_counts r JOIN heroes h ON h.id=r.actor_id WHERE r.actor_kind='hero' GROUP BY r.actor_id
                   HAVING SUM(r.n) >= 50 ORDER BY n DESC LIMIT 8""",
    "top_killers": """SELECT h.name || ' (' || h.class || ')' AS k, COUNT(*) AS n FROM kills k JOIN heroes h ON h.id=k.hero_id
                      GROUP BY k.hero_id ORDER BY n DESC LIMIT 8""",
    "gold_by_reason": """SELECT CASE WHEN reason LIKE 'quest %' THEN 'quest rewards' ELSE reason END AS k, SUM(amount) AS n
                         FROM gold GROUP BY 1 ORDER BY ABS(SUM(amount)) DESC LIMIT 14""",
    "class_survival": """SELECT class AS k, ROUND(AVG(COALESCE(ended_day, (SELECT MAX(day) FROM events)) - joined_day),1) AS n
                         FROM heroes GROUP BY class ORDER BY n DESC""",
    "race_counts": "SELECT race AS k, COUNT(*) AS n FROM heroes GROUP BY race ORDER BY n DESC",
}

HERO_SQL = {
    "kills": "SELECT monster_kind AS k, COUNT(*) AS n, MAX(monster_level) AS lvl, SUM(boss) AS bosses FROM kills WHERE hero_id=? GROUP BY 1 ORDER BY 2 DESC LIMIT 12",
    "d20": "SELECT natural AS k, SUM(n) AS n FROM roll_counts WHERE actor_kind='hero' AND actor_id=? GROUP BY natural ORDER BY natural",
    "bands": "SELECT band AS k, SUM(n) AS n FROM roll_counts WHERE actor_kind='hero' AND actor_id=? GROUP BY band",
    "gold": """SELECT CASE WHEN reason LIKE 'quest %' THEN 'quest rewards' ELSE reason END AS k, SUM(amount) AS n
               FROM gold WHERE hero_id=? GROUP BY 1 ORDER BY ABS(SUM(amount)) DESC LIMIT 8""",
    "events": "SELECT day, kind, importance AS imp, text FROM events WHERE hero_id=? AND importance>=1 ORDER BY id DESC LIMIT 30",
}


class Handler(BaseHTTPRequestHandler):
    engine = None
    db_path = None
    _cache = {}

    def log_message(self, *args):
        pass

    def public(self):
        """True when the request came through the Cloudflare Tunnel (the internet), not the home network.
        Cloudflare always sets this header, and visitors can't remove it."""
        return "Cf-Connecting-IP" in self.headers

    def send(self, code, body, ctype="application/json", ttl=0):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", f"public, max-age=1, s-maxage={ttl}" if ttl and code == 200 else "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        ttl = next((t for k, t in EDGE_TTL.items() if path == k or (k.endswith("/") and path.startswith(k))), 0)
        send = lambda code, body: self.send(code, body, ttl=ttl)
        try:
            if path == "/api/state":
                return send(200, self.engine.public)
            if path == "/api/world":
                since = query.split("since=")[-1] if "since=" in query else None
                w = self.engine.world_public
                if since is not None and since == str(w.get("version")):
                    return send(200, {"version": w.get("version"), "same": True})
                return send(200, w)
            if path == "/api/stats":
                return send(200, self.cached("stats", 15, self.stats))
            if path == "/api/insights":
                return send(200, self.cached("insights", 30, self.insights))
            if path == "/api/chronicle":
                return send(200, self.cached("chronicle", 10, self.chronicle))
            if path == "/api/bestiary":
                return send(200, self.cached("bestiary", 30, self.bestiary))
            if path == "/api/roster":
                return send(200, self.cached("roster", 15, self.roster))
            if path.startswith("/api/hero/"):
                hid = int(path.rsplit("/", 1)[1])
                return send(200, self.cached(f"hero{hid}", 5, lambda db: self.hero(db, hid)))
        except ValueError:
            return self.send(400, {"error": "bad request"})
        if path == "/":
            path = "/index.html"
        f = (WEB / path.lstrip("/")).resolve()
        if WEB not in f.parents or not f.is_file():
            return self.send(404, {"error": "not found"})
        self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream", ttl=STATIC_TTL)

    def do_POST(self):
        if self.path.split("?")[0] != "/api/input":
            return self.send(404, {"error": "not found"})
        if self.public():
            return self.send(403, {"error": "The gods only listen on the home network."})
        try:
            n = min(int(self.headers.get("Content-Length", 0)), 4096)
            body = json.loads(self.rfile.read(n) or b"{}")
            kind = body.get("kind")
            if kind not in KINDS:
                return self.send(400, {"error": f"kind must be one of {KINDS}"})
            target = body.get("target")
            self.engine.submit(kind, "web", str(target)[:60] if target is not None else None)
            return self.send(200, {"ok": True})
        except (ValueError, json.JSONDecodeError) as e:
            return self.send(400, {"error": str(e)})

    def cached(self, key, ttl, fn):
        ts, val = Handler._cache.get(key, (0, None))
        if val is not None and time.monotonic() - ts < ttl:
            return val
        db = reader(self.db_path)
        try:
            val = fn(db)
        finally:
            db.close()
        Handler._cache[key] = (time.monotonic(), val)
        return val

    def stats(self, db):
        return {k: [dict(r) for r in db.execute(q)] for k, q in STATS_SQL.items()}

    def insights(self, db):
        return insights.compute(db, self.engine.public)

    def chronicle(self, db):
        rows = db.execute("SELECT day, kind, importance AS imp, text FROM events WHERE importance>=2 "
                          "AND kind NOT IN ('combat') ORDER BY id DESC LIMIT 160").fetchall()
        return {"events": [dict(r) for r in rows], "saga": self.engine.saga[::-1] if hasattr(self.engine, "saga") else []}

    def bestiary(self, db):
        rows = db.execute("SELECT monster_kind AS kind, COUNT(*) AS kills, MAX(monster_level) AS max_level, "
                          "SUM(boss) AS bosses, MIN(day) AS first_day FROM kills GROUP BY 1 ORDER BY 2 DESC").fetchall()
        mons = self.engine.c.monsters
        killers = dict(self.engine.killers)
        out = []
        for r in rows:
            m = mons.get(r["kind"], {})
            out.append(dict(r) | {"heroes_slain": killers.get(r["kind"], 0), "art": m.get("art"), "pal": m.get("pal"),
                                  "abilities": m.get("abilities", []), "terrain": m.get("terrain", []),
                                  "levels": [m.get("min"), m.get("max")]})
        seen = {r["kind"] for r in rows}
        unseen = len([k for k in mons if k not in seen])
        return {"monsters": out, "unseen": unseen, "total": len(mons)}

    def roster(self, db):
        rows = db.execute("SELECT id, name, race, class, trait, party_no, joined_day, ended_day, fate, cause, final_level "
                          "FROM heroes ORDER BY id DESC LIMIT 300").fetchall()
        return [dict(r) for r in rows]

    def hero(self, db, hid):
        e = self.engine
        live = next((h for h in list(e.party) + list(e.recruits) if h.id == hid), None)
        row = db.execute("SELECT final_state, fate, cause, ended_day FROM heroes WHERE id=?", (hid,)).fetchone()
        if not live and not row:
            return {"error": "no such hero"}
        data = live.to_dict() if live else json.loads(row["final_state"])
        out = {"hero": data, "live": bool(live), "fate": row and row["fate"], "cause": row and row["cause"],
               "ended_day": row and row["ended_day"]}
        if live:
            out["public"] = e.hero_public(live)
        for k, q in HERO_SQL.items():
            out[k] = [dict(r) for r in db.execute(q, (hid,))]
        return out


def serve(engine, db_path, host, port):
    Handler.engine = engine
    Handler.db_path = db_path
    httpd = ThreadingHTTPServer((host, port), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd
