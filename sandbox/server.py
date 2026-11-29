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

STATS_SQL = {
    "d20": "SELECT natural AS k, SUM(n) AS n FROM roll_counts WHERE actor_kind='hero' GROUP BY natural ORDER BY natural",
    "bands": "SELECT band AS k, SUM(n) AS n FROM roll_counts WHERE actor_kind='hero' GROUP BY band ORDER BY n DESC",
    "kills_by_monster": "SELECT monster_kind AS k, COUNT(*) AS n FROM kills GROUP BY monster_kind ORDER BY n DESC LIMIT 12",
    "deaths_by_class": "SELECT class AS k, COUNT(*) AS n FROM heroes WHERE fate IS NOT NULL GROUP BY class ORDER BY n DESC",
    "deaths_by_level": "SELECT final_level AS k, COUNT(*) AS n FROM heroes WHERE fate IS NOT NULL GROUP BY final_level ORDER BY final_level",
    "quest_outcomes": "SELECT status AS k, COUNT(*) AS n FROM quests GROUP BY status ORDER BY n DESC",
    "quests_by_difficulty": "SELECT difficulty AS k, ROUND(100.0*SUM(status='done')/COUNT(*),1) AS n FROM quests WHERE status!='active' GROUP BY difficulty ORDER BY difficulty",
    "luckiest": """SELECT h.name || ' (' || h.class || ')' AS k, ROUND(1.0*SUM(r.natural*r.n)/SUM(r.n),2) AS n
                   FROM roll_counts r JOIN heroes h ON h.id=r.actor_id WHERE r.actor_kind='hero' GROUP BY r.actor_id
                   HAVING SUM(r.n) >= 50 ORDER BY n DESC LIMIT 8""",
    "top_killers": """SELECT h.name || ' (' || h.class || ')' AS k, COUNT(*) AS n FROM kills k JOIN heroes h ON h.id=k.hero_id
                      GROUP BY k.hero_id ORDER BY n DESC LIMIT 8""",
    "gold_by_reason": "SELECT reason AS k, SUM(amount) AS n FROM gold WHERE reason NOT LIKE 'quest %' GROUP BY reason ORDER BY ABS(SUM(amount)) DESC LIMIT 10",
    "class_survival": """SELECT class AS k, ROUND(AVG(COALESCE(ended_day, (SELECT MAX(day) FROM events)) - joined_day),1) AS n
                         FROM heroes GROUP BY class ORDER BY n DESC""",
}


class Handler(BaseHTTPRequestHandler):
    engine = None
    db_path = None
    _stats_cache = (0, None)

    def log_message(self, *args):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/state":
            return self.send(200, self.engine.public)
        if path == "/api/stats":
            return self.send(200, self.stats())
        if path == "/api/insights":
            return self.send(200, self.insights())
        if path == "/":
            path = "/index.html"
        f = (WEB / path.lstrip("/")).resolve()
        if WEB not in f.parents or not f.is_file():
            return self.send(404, {"error": "not found"})
        self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")

    def do_POST(self):
        if self.path.split("?")[0] != "/api/input":
            return self.send(404, {"error": "not found"})
        try:
            n = min(int(self.headers.get("Content-Length", 0)), 4096)
            body = json.loads(self.rfile.read(n) or b"{}")
            kind = body.get("kind")
            if kind not in KINDS:
                return self.send(400, {"error": f"kind must be one of {KINDS}"})
            self.engine.submit(kind, "web", body.get("target"))
            return self.send(200, {"ok": True})
        except (ValueError, json.JSONDecodeError) as e:
            return self.send(400, {"error": str(e)})

    def stats(self):
        ts, cached = Handler._stats_cache
        if cached and time.monotonic() - ts < 15:
            return cached
        db = reader(self.db_path)
        try:
            out = {k: [dict(r) for r in db.execute(q)] for k, q in STATS_SQL.items()}
        finally:
            db.close()
        Handler._stats_cache = (time.monotonic(), out)
        return out


    _insights_cache = (0, None)

    def insights(self):
        ts, cached = Handler._insights_cache
        if cached is not None and time.monotonic() - ts < 30:
            return cached
        db = reader(self.db_path)
        try:
            out = insights.compute(db, self.engine.public)
        finally:
            db.close()
        Handler._insights_cache = (time.monotonic(), out)
        return out


def serve(engine, db_path, host, port):
    Handler.engine = engine
    Handler.db_path = db_path
    httpd = ThreadingHTTPServer((host, port), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd
