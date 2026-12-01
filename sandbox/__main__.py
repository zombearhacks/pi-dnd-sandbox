import argparse
import signal
import sys
import threading
import time
from pathlib import Path

from . import config
from .engine import Engine
from .inputs import start_gpio, start_keyboard
from .server import serve
from .store import Store

SAVES = config.ROOT / "saves"


def save_path(name):
    return SAVES / f"{name}.db"


def retire_old_save(path):
    """Saves from before ADR 0005 can't be migrated: move them aside and start a fresh world."""
    import sqlite3
    if not path.exists():
        return
    db = sqlite3.connect(path)
    try:
        has_meta = db.execute("SELECT name FROM sqlite_master WHERE name='meta'").fetchone()
        fmt = db.execute("SELECT value FROM meta WHERE key='format'").fetchone() if has_meta else None
        has_state = db.execute("SELECT name FROM sqlite_master WHERE name='snapshots'").fetchone() and \
            db.execute("SELECT 1 FROM snapshots LIMIT 1").fetchone()
    finally:
        db.close()
    if fmt and fmt[0] == "2" or not has_state:
        return
    dest = SAVES / "archive" / f"{path.stem}-v1-{time.strftime('%Y%m%d-%H%M%S')}.db"
    dest.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        src = Path(f"{path}{suffix}")
        if src.exists():
            src.rename(Path(f"{dest}{suffix}"))
    print(f"Old-format save archived to {dest}. Starting a fresh world.", flush=True)


def main():
    ap = argparse.ArgumentParser(prog="sandbox", description="Pi DnD Sandbox")
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="run the live sim + web display")
    run.add_argument("--save", default="main")
    run.add_argument("--new", action="store_true", help="wipe this save and start a new world")
    run.add_argument("--seed", type=int)
    run.add_argument("--tick", type=float, help="override seconds per tick at the default speed")
    run.add_argument("--port", type=int)
    run.add_argument("--quiet", action="store_true")
    sim = sub.add_parser("sim", help="run headless as fast as possible (balance testing)")
    sim.add_argument("--save", default="sim")
    sim.add_argument("--ticks", type=int, default=20000)
    sim.add_argument("--seed", type=int)
    sim.add_argument("--new", action="store_true")
    sim.add_argument("--verbose", action="store_true")
    sub.add_parser("saves", help="list saves")
    a = ap.parse_args()

    content = config.load()
    if a.cmd == "saves":
        for p in sorted(SAVES.glob("*.db")):
            print(f"{p.stem:20} {p.stat().st_size / 1e6:8.1f} MB")
        return

    path = save_path(a.save)
    if a.new:
        for suffix in ("", "-wal", "-shm"):
            Path(f"{path}{suffix}").unlink(missing_ok=True)
    retire_old_save(path)
    store = Store(path)

    if a.cmd == "sim":
        eng = Engine(content, store, seed=a.seed, verbose=a.verbose)
        t0 = time.time()
        eng.simulate(a.ticks)
        dt = time.time() - t0
        print(f"{a.ticks} ticks in {dt:.1f}s ({a.ticks / dt:.0f}/s). Day {eng.day}.")
        for k, v in eng.totals.items():
            print(f"  {k:18} {v}")
        print("records:")
        for k, v in eng.records.items():
            print(f"  {k:16} {v['value']:>6}  {v['who']} ({v['detail']})")
        return

    if a.tick:
        content.cfg["sim"]["speeds"][content.cfg["sim"]["default_speed"]] = a.tick
    eng = Engine(content, store, seed=a.seed, verbose=not a.quiet)
    srv = content.cfg["server"]
    port = a.port or srv["port"]
    serve(eng, path, srv["host"], port)
    print(f"Display: http://localhost:{port}/   God panel: http://localhost:{port}/?panel=1", flush=True)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    if sys.stdin.isatty():
        start_keyboard(eng, stop)
    if content.cfg["gpio"]["enabled"]:
        start_gpio(eng, content.cfg["gpio"])
    eng.run(stop)
    store.close()
    print("Saved. Goodbye.")


if __name__ == "__main__":
    main()
