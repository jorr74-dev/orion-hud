"""Feeds the TV orb's four panels with real data (status.js). Runs while TV mode is on; cheap: one pass every 15 s.
  python hud_status.py loop     (started by say_tv.py on; exits when TV mode is turned off)
  python hud_status.py once
"""
import json, os, sys, time, datetime as dt
import psutil

HUD = r"C:\Users\jimmy\orion_hud"
FLAG = os.path.join(HUD, "tv_mode.on")
PID = os.path.join(HUD, "hud_status.pid")
NOISE = ("watchdog", "feed-watch", "national-sort", "heartbeat", "rotate", "color keeper", "snapshot", "maintenance", "verify")
JOBS = os.path.expandvars(r"%LOCALAPPDATA%\hermes\cron\jobs.json")


def jobs():
    try:
        js = json.load(open(JOBS, encoding="utf-8"))["jobs"]
    except Exception:
        return [], 0
    now = dt.datetime.now().astimezone()
    up, bad = [], 0
    for j in js:
        if not j.get("enabled"):
            continue
        if j.get("last_status") == "error":
            bad += 1
        try:
            t = dt.datetime.fromisoformat(j["next_run_at"])
        except Exception:
            continue
        if any(k in j.get("name", "").lower() for k in NOISE):
            continue  # frequent plumbing jobs; not worth screen space
        if t >= now - dt.timedelta(minutes=1):
            up.append((t, j.get("name", "?")))
    up.sort()
    return up, bad


def fmt_in(t):
    m = int((t - dt.datetime.now().astimezone()).total_seconds() // 60)
    return "now" if m <= 0 else f"in {m} min" if m < 60 else f"in {m // 60}h {m % 60:02d}m"


import urllib.request
BIO = r"C:\Users\jimmy\biohacking_data.json"
_nq = {"t": 0, "v": None}


def nq():
    """NQ futures intraday (5-min closes) from Yahoo; cached 60 s. Provider quote, may be delayed."""
    if time.time() - _nq["t"] < 60 and _nq["v"]:
        return _nq["v"]
    try:
        req = urllib.request.Request("https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval=5m&range=1d",
                                     headers={"User-Agent": "Mozilla/5.0"})
        r = json.load(urllib.request.urlopen(req, timeout=8))["chart"]["result"][0]
        closes = [c for c in r["indicators"]["quote"][0]["close"] if c]
        m = r["meta"]; last = m.get("regularMarketPrice") or closes[-1]; prev = m.get("chartPreviousClose") or closes[0]
        asof = dt.datetime.fromtimestamp(m["regularMarketTime"]).strftime("%I:%M %p").lstrip("0")
        _nq.update(t=time.time(), v={"closes": [round(c, 2) for c in closes[-78:]], "last": last, "chg": last - prev,
                                     "pct": (last - prev) / prev * 100, "asof": asof})
    except Exception:
        _nq["t"] = time.time()
    return _nq["v"]


def bio():
    try:
        d = json.load(open(BIO, encoding="utf-8"))
        rd = {x["day"]: x.get("score") for x in d["readiness"]["data"] if x.get("score")}
        sl = {x["day"]: x.get("score") for x in d["sleep"]["data"] if x.get("score")}
        days = sorted(rd)[-14:]
        return [rd[k] for k in days], [sl.get(k) or 0 for k in days], d.get("last_updated", "")[:10]
    except Exception:
        return None


TV_EVENTS = r"C:\Users\jimmy\trading_engine\results\tradingview_live\events.jsonl"


def tv_bars():
    """Live 5-min NQ bars from Jimmy's TradingView chart (dxFeed) via the existing webhook receiver. Read-only tail."""
    try:
        with open(TV_EVENTS, "rb") as fh:
            fh.seek(0, 2); size = fh.tell(); fh.seek(max(0, size - 600_000))
            lines = fh.read().decode("utf-8", "replace").splitlines()[1:]
        bars = []
        for ln in lines:
            try:
                st = json.loads(ln)["state"]
                b = st["nqstats_hour"]["excursion"]["last_bar"]
                bars.append((st["received_at"], float(b["close"])))
            except Exception:
                continue
        if not bars:
            return None
        bars.sort(); last_t = dt.datetime.fromisoformat(bars[-1][0])
        age = (dt.datetime.now(dt.timezone.utc) - last_t).total_seconds()
        closes = [c for _, c in bars[-78:]]
        return {"closes": closes, "last": closes[-1], "age": age, "asof": last_t.astimezone().strftime("%I:%M %p").lstrip("0")}
    except Exception:
        return None


def nq_panel():
    t = tv_bars()
    if t and t["age"] < 12 * 60:
        y = nq()  # only for the prior-session reference close, to show the day's change
        ref = (y["last"] - y["chg"]) if y else t["closes"][0]
        chg = t["last"] - ref
        return {"title": "NQ FUTURES  LIVE", "lines": [f"{t['last']:,.2f}   {chg:+,.2f} ({chg / ref * 100:+.2f}%)",
                                                        f"TradingView 5-min bar close {t['asof']}"],
                "spark": t["closes"], "spark_scale": "auto", "spark_label": "UP on day" if chg >= 0 else "DOWN on day"}
    n = nq()
    if not n:
        return {"title": "NQ FUTURES", "lines": ["quote unavailable"]}
    return {"title": "NQ FUTURES", "lines": [f"{n['last']:,.2f}   {n['chg']:+,.2f} ({n['pct']:+.2f}%)", f"DELAYED ~10 min (Yahoo) as of {n['asof']}"],
            "spark": n["closes"], "spark_scale": "auto", "spark_label": "UP on day" if n["chg"] >= 0 else "DOWN on day"}


def bio_panel():
    b = bio()
    if not b or not b[0]:
        return {"title": "RECOVERY (OURA)", "lines": ["no synced data"]}
    r, sl, day = b
    return {"title": "RECOVERY (OURA)", "lines": [f"readiness {r[-1]}   sleep {sl[-1]}", f"last 14 days, synced {day}"],
            "bars": r, "bars2": sl, "spark_label": "bars = readiness, line = sleep"}


DELEG = os.path.expandvars(r"%LOCALAPPDATA%\hermes\cache\delegation\live")


def subagents():
    """Orion's in-process delegate_task workers: they are not OS processes, so count manifest tasks still 'running'.
    A task whose log has been silent for 20 min is treated as dead (gateway restart leaves 'running' behind)."""
    n = 0
    try:
        for d in os.listdir(DELEG):
            mf = os.path.join(DELEG, d, "manifest.json")
            if not os.path.isfile(mf) or time.time() - os.path.getmtime(os.path.join(DELEG, d)) > 86400:
                continue
            for t in json.load(open(mf, encoding="utf-8")).get("tasks", []):
                if t.get("status") == "running":
                    try:
                        fresh = time.time() - os.path.getmtime(t["log"]) < 1200
                    except (OSError, KeyError):
                        fresh = False
                    n += fresh
    except Exception:
        pass
    return n


HIST = []  # CPU history for the SYSTEM sparkline (one sample per 15 s pass)


def build():
    up, bad = jobs()
    today = dt.date.today()
    loc = lambda t: ("" if t.astimezone().date() == today else "tmrw ") + t.astimezone().strftime("%I:%M %p").lstrip("0")
    # AGENTS: Orion's own state + live worker processes
    try:
        st = open(os.path.join(HUD, "state.js"), encoding="utf-8").read()
        thinking = '"thinking"' in st and time.time() - os.path.getmtime(os.path.join(HUD, "state.js")) < 600
    except OSError:
        thinking = False
    workers = {}
    for p in psutil.process_iter(["name", "exe"]):
        n = (p.info["name"] or "").lower()
        if "windowsapps" in (p.info["exe"] or "").lower() or "sandbox" in n or "computer-use" in n:
            continue  # desktop-app helper services, not agent workers
        for k in ("claude", "codex", "grok", "opencode"):
            if n.startswith(k):
                workers[k] = workers.get(k, 0) + 1
    sub = subagents()
    if sub:
        workers["Orion sub-agent"] = sub
    agents = ["ORION  " + ("THINKING" if thinking else "WORKERS RUNNING" if sub else "STANDING BY")]
    agents += [f"{k} worker  x{v}" for k, v in workers.items()] or ["no workers running"]
    # SYSTEM
    vm = psutil.virtual_memory()
    gw = any("gateway" in " ".join(p.info["cmdline"] or []).lower()
             for p in psutil.process_iter(["name", "cmdline"]) if (p.info["name"] or "").lower().startswith(("python", "hermes")))
    cpu = psutil.cpu_percent(interval=1)
    HIST.append(round(cpu)); del HIST[:-40]
    try:
        free = psutil.disk_usage("D:/").free / 2**30
        dfree = f"backup drive D:  {free:.0f} GB free"
    except Exception:
        dfree = "backup drive D:  OFFLINE"
    system = [f"CPU  {cpu:.0f}%", f"RAM  {vm.used / 2**30:.1f} / {vm.total / 2**30:.1f} GB", "gateway  " + ("ONLINE" if gw else "DOWN"), dfree]
    sched = [f"{loc(t)}  {n}" for t, n in up[1:5]] + ([f"failing jobs: {bad}"] if bad else [])
    nxt = [f"{up[0][1]}", f"{loc(up[0][0])}  ({fmt_in(up[0][0])})"] if up else ["nothing scheduled"]
    soon = bool(up) and (up[0][0] - dt.datetime.now().astimezone()).total_seconds() < 900
    return {"ts": time.time(), "panels": [
        {"title": "AGENTS", "lines": agents + ["next: " + (f"{loc(up[0][0])} {up[0][1]}" if up else "nothing scheduled")], "active": thinking or bool(workers)},
        nq_panel(),
        {"title": "SYSTEM", "lines": system, "spark": HIST, "spark_label": "CPU last 10 min", "active": cpu > 85 or not gw},
        bio_panel()]}


def write():
    tmp = os.path.join(HUD, "status.js.tmp")
    open(tmp, "w", encoding="utf-8").write("window.onStatus&&window.onStatus(" + json.dumps(build()) + ");")
    os.replace(tmp, os.path.join(HUD, "status.js"))


if __name__ == "__main__":
    if sys.argv[1:2] == ["loop"]:
        try:
            old = int(open(PID).read())
            if psutil.pid_exists(old) and "hud_status" in " ".join(psutil.Process(old).cmdline()):
                sys.exit(0)  # already running
        except Exception:
            pass
        open(PID, "w").write(str(os.getpid()))
        while os.path.exists(FLAG):
            try:
                write()
            except Exception:
                pass
            time.sleep(15)
    else:
        write(); print(open(os.path.join(HUD, "status.js"), encoding="utf-8").read())
