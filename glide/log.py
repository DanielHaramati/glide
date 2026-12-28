"""glide.log: what was heard and what was done with it, for finding out why something was missed. Only on this PC.
glide.log is this session. Older ones are kept in logs/ for `log_days`, and logs/tasks.jsonl has one line for every task."""
import json, sys, threading, time, traceback
from . import config
_lock, _file, on, tap = threading.RLock(), None, False, None; _days = 30        # tap: debug mode listens in here
MAX = 3_000_000     # letters in one file; then it goes to logs/ and a new one begins
def _old():
    """Puts the last glide.log away under the time it ended. Never loses one: if that fails, it is added to instead."""
    f = config.ROOT / "glide.log"; d = config.ROOT / "logs"
    if not f.exists() or not f.stat().st_size: return
    d.mkdir(exist_ok=True); name = time.strftime("glide-%Y%m%d-%H%M%S", time.localtime(f.stat().st_mtime)); to = d / f"{name}.log"; n = 1
    while to.exists(): n += 1; to = d / f"{name}-{n}.log"
    f.rename(to)
def _open(days):
    global _file, _days
    _days = days
    try: _old()
    except OSError as e: print("old log kept in place:", e)
    _file = open(config.ROOT / "glide.log", "a", encoding="utf-8", buffering=1)
    try: _tidy(days)
    except (OSError, ValueError) as e: print("old logs not tidied:", e, file=_file)
def _tidy(days):
    """Drops our own logs, and lines in tasks.jsonl, that are older than that. 0 keeps everything."""
    d = config.ROOT / "logs"; old = time.time() - days * 86400
    if not days or not d.is_dir(): return
    for f in d.glob("glide-????????-??????*.log"):
        if f.stat().st_mtime < old: f.unlink()
    t = d / "tasks.jsonl"
    if not t.exists(): return
    lines = t.read_text("utf-8").splitlines(); since = time.strftime("%Y-%m-%d", time.localtime(old)); keep = [l for l in lines if l[10:20] >= since]       # {"when": "2026-12-27 ...
    if len(keep) < len(lines): n = t.with_suffix(".new"); n.write_text("".join(l + "\n" for l in keep), "utf-8"); n.replace(t)
def start(days=30):
    global on
    try: _open(days); on = True
    except OSError as e: print("no log:", e)
    threading.excepthook = lambda a: a.exc_type is not SystemExit and oops(a.exc_value); sys.excepthook = lambda _t, e, _tb: oops(e)
def oops(e):
    """There is no console, so a mistake in the program itself must end up here: once every 'open Discord' crashed and nobody could see it."""
    t = traceback.extract_tb(e.__traceback__); log("BUG:", type(e).__name__, str(e)[:300], "|", " < ".join(f"{f.name} {f.filename.replace(chr(92), '/').rsplit('/', 1)[-1]}:{f.lineno}" for f in reversed(t[-4:])))
    traceback.print_exception(e) if sys.stderr else None
def show(*a):
    """Only for debug mode, not for the file."""
    if tap: tap([str(x) for x in a])
def log(*a):
    show(*a)
    if not on: return
    with _lock:
        try:
            if _file.tell() > MAX: _file.close(); _open(_days)
            print(time.strftime("%H:%M:%S"), *a, file=_file)
        except (OSError, ValueError): pass         # a log must never break a task
def task(**k):
    """One finished task, on one line."""
    if not on: return
    with _lock:
        try:
            d = config.ROOT / "logs"; d.mkdir(exist_ok=True)
            with open(d / "tasks.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps({"when": time.strftime("%Y-%m-%d %H:%M:%S"), **k}, ensure_ascii=False) + "\n")
        except OSError: pass
