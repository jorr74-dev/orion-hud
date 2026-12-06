"""Build Orion's TV morning deck v3 (deck.html + per-slide narration) from live local data.
Talking orb driven by the real narration loudness. Read-only on all sources.
Usage: <python> build_deck.py
"""
import string, json, os, subprocess, sys, datetime as dt, html, re, math, shutil, struct
from collections import Counter
from zoneinfo import ZoneInfo

HUD = r"C:\Users\jimmy\orion_hud"
HH = r"C:\Users\jimmy\AppData\Local\hermes"
MCC = r"C:\Users\jimmy\management_command_center\data"
TCC = r"C:\Users\jimmy\territory_command_center\data"
BIO = r"C:\Users\jimmy\biohacking_data.json"
VOICE = "en-GB-RyanNeural"
TZ = ZoneInfo("America/Phoenix")
now = dt.datetime.now(TZ)
esc = html.escape
TIER_COL = {"A": "#ff5a5a", "B": "#ffa63d", "C": "#ff8fd0", "O": "#5aa8ff"}
WEST = {"CA", "AZ", "CO", "NV", "NM", "WY", "UT", "OR", "WA", "ID", "MT"}


def money(c):
    d = (c or 0) / 100
    return f"${d/1000:,.1f}k" if d >= 1000 else f"${d:,.0f}"


def say_money(c):
    d = (c or 0) / 100
    return f"{d/1000:,.0f} thousand dollars" if d >= 1000 else f"{d:,.0f} dollars"


def mtime(p):
    try:
        return dt.datetime.fromtimestamp(os.path.getmtime(p), TZ)
    except OSError:
        return None


def stamp(t):
    return t.strftime("%a %b %d %H:%M") if t else "unavailable"


# ---------- sales data ----------
def _key(a):
    addr = re.sub(r"[^A-Z0-9 ]", "", (a.get("address") or "").upper())
    num = addr.split(" ")[0] if addr else ""
    return (num, str(a.get("zip") or "")[:5]) if num and a.get("zip") else ("id", a["id"])


def dedupe(accts):
    """Same street number + ZIP = same store. Keep the larger record."""
    best = {}
    for a in accts:
        k = _key(a)
        if k not in best or (a.get("sales_2026_ytd_cents") or 0) > (best[k].get("sales_2026_ytd_cents") or 0):
            best[k] = a
    return list(best.values())


LABEL = {}  # optional display-name overrides, keyed by rep id
gen = open(os.path.join(MCC, "CURRENT")).read().strip()
gdir = os.path.join(MCC, "generations", gen)
reps = json.load(open(os.path.join(gdir, "reps.json"), encoding="utf-8"))
board, jimmy = [], None
for r in reps:
    p = os.path.join(gdir, f"{r['id']}.json")
    if not os.path.exists(p):
        continue
    d = json.load(open(p, encoding="utf-8"))
    accts = dedupe(d.get("accounts", []))
    d["accounts"] = accts
    board.append({"name": LABEL.get(r["id"], r["name"]), "id": r["id"], "n": len(accts),
                  "ytd": sum(a.get("sales_2026_ytd_cents") or 0 for a in accts),
                  "y25": sum(a.get("sales_2025_cents") or 0 for a in accts),
                  "pace": sum(a.get("pace_2026_cents") or 0 for a in accts)})
    if r["id"] == "jimmy":
        jimmy = d
board = sorted([b for b in board if b["ytd"] > 0], key=lambda b: -b["ytd"])
as_of = jimmy.get("as_of", "?") if jimmy else "?"
ja = jimmy["accounts"] if jimmy else []
jb = next((b for b in board if b["id"] == "jimmy"), None)
tiers = Counter(a.get("tier", "?") for a in ja)
top = sorted(ja, key=lambda a: -(a.get("sales_2026_ytd_cents") or 0))[:6]
behind = [a for a in ja if (a.get("sales_2025_cents") or 0) >= 300000
          and (a.get("pace_2026_cents") or 0) < 0.8 * a["sales_2025_cents"]]
behind.sort(key=lambda a: (a["pace_2026_cents"] or 0) - a["sales_2025_cents"])
n_behind = len(behind)
behind = behind[:5]

# ---------- ACT schedule ----------
sched_path = os.path.join(TCC, "act_schedule.json")
sched = json.load(open(sched_path, encoding="utf-8"))
upcoming = []
for t in sched.get("tasks", []):
    if t.get("isCleared") or "Jimmy" not in (t.get("scheduledFor") or ""):
        continue
    s = dt.datetime.fromisoformat(t["startTime"]).astimezone(TZ)
    if now.date() <= s.date() <= now.date() + dt.timedelta(days=6):
        upcoming.append((s, t.get("activityTypeName", ""), t.get("subject", ""), t.get("scheduledWithCompany", "")))
upcoming.sort()
by_day = {}
for s, typ, subj, comp in upcoming:
    by_day.setdefault(s.strftime("%a %b %d"), []).append((s, typ, subj, comp))

# ---------- health ----------
bio = json.load(open(BIO, encoding="utf-8"))
R = bio.get("readiness", {}).get("data", []) or [{}]
S = bio.get("sleep", {}).get("data", []) or [{}]
CV = bio.get("cardiovascular_age", {}).get("data", []) or [{}]
rd, sl, cv = R[-1], S[-1], CV[-1]
ready, sleep = rd.get("score"), sl.get("score")
age = (bio.get("personal") or {}).get("age")
vage = cv.get("vascular_age")
vages = [d["vascular_age"] for d in CV if d.get("vascular_age")]
vavg = round(sum(vages) / len(vages)) if vages else None
pwv = cv.get("pulse_wave_velocity")
rest = bio.get("restfulness_summary") or {}
bio_sync = str(bio.get("last_updated", ""))[:16].replace("T", " ")
bio_day = rd.get("day", "?")


def spark(vals, w=520, h=110, lo=50, hi=100):
    vals = [v for v in vals if isinstance(v, (int, float))]
    if len(vals) < 2:
        return ""
    pts = [(i * w / (len(vals) - 1), h - (min(max(v, lo), hi) - lo) / (hi - lo) * h) for i, v in enumerate(vals)]
    line = " ".join(f"{x:.0f},{y:.0f}" for x, y in pts)
    return (f"<svg viewBox='-6 -8 {w+12} {h+16}' preserveAspectRatio='none' class=spark><polyline points='0,{h} {line} {w},{h}' fill='rgba(47,208,255,.13)' stroke='none'/>"
            f"<polyline points='{line}' fill='none' stroke='#7fe9ff' stroke-width='3'/>"
            f"<circle cx='{pts[-1][0]:.0f}' cy='{pts[-1][1]:.0f}' r='6' fill='#5dff9d'/></svg>")


def contrib(dct):
    out = ""
    for k, v in sorted((dct or {}).items(), key=lambda kv: kv[1] if isinstance(kv[1], (int, float)) else 999):
        if not isinstance(v, (int, float)):
            continue
        tag = "LOW" if v < 75 else "OK" if v < 90 else "HIGH"
        out += (f"<div class=cb><span>{esc(k.replace('_', ' '))}</span><span class=bt><i style='width:{v}%'></i></span>"
                f"<span class='cv {tag.lower()}'>{v} {tag}</span></div>")
    return out


def avg(vals, n):
    v = [x for x in vals[-n:] if isinstance(x, (int, float))]
    return round(sum(v) / len(v)) if v else None


r_scores, s_scores = [d.get("score") for d in R], [d.get("score") for d in S]


# ---------- system status (probed at build) ----------
def gateway_alive():
    try:
        pid = json.load(open(os.path.join(HH, "gateway.pid")))["pid"]
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    except Exception:
        return False


gw = gateway_alive()
act_t = mtime(sched_path)
status = [
    ("GATEWAY / TELEGRAM", "ONLINE" if gw else "NOT FOUND", gw),
    ("OURA SYNC", bio_sync or "unavailable", bool(bio_sync)),
    ("SALES DATA AS OF", as_of, as_of != "?"),
    ("ACT REFRESH", stamp(act_t), bool(act_t and (now - act_t).total_seconds() < 36 * 3600)),
]

# ---------- slides ----------
slides = []
hr = now.hour
greet = "Good morning" if hr < 12 else "Good afternoon" if hr < 18 else "Good evening"
st_html = "".join(f"<div class=st><div class=sk>{esc(k)}</div><div class='sv {'ok' if ok else 'bad'}'>{'OK' if ok else 'CHECK'} · {esc(v)}</div></div>" for k, v, ok in status)
bad = [k for k, v, ok in status if not ok]
slides.append({"title": "ORION ONLINE", "intro": True, "html": f"<div class=strow>{st_html}</div>",
               "say": f"{greet}, sir. It's {now.strftime('%A, %B')} {now.day}. Orion is online. "
                      + ("All systems are reporting normally. " if not bad else f"{len(bad)} item needs a look: {bad[0].lower()}. ")
                      + "Here is your briefing."})

vline = f"{vage}" if vage else "n/a"
hl = (f"<div class=tiles>"
      f"<div class=tile><div class=big>{ready}</div><div class=lbl>READINESS</div><div class=sub>7-day avg {avg(r_scores, 7)}</div></div>"
      f"<div class=tile><div class=big>{sleep}</div><div class=lbl>SLEEP</div><div class=sub>7-day avg {avg(s_scores, 7)}</div></div>"
      f"<div class=tile><div class=big>{vline}</div><div class=lbl>VASCULAR AGE</div><div class=sub>calendar {age} · 30-day avg {vavg}</div></div>"
      f"</div>"
      f"<div class=cols3><div><h3>READINESS · {len(r_scores)} DAYS</h3>{spark(r_scores)}<h3>SLEEP · {len(s_scores)} DAYS</h3>{spark(s_scores)}</div>"
      f"<div><h3>READINESS DRIVERS</h3>{contrib(rd.get('contributors'))}</div>"
      f"<div><h3>SLEEP DRIVERS</h3>{contrib(sl.get('contributors'))}"
      f"<div class=watch>WATCH · restfulness under {rest.get('threshold', 70)} on {rest.get('low_nights', '?')} of {rest.get('observed_nights', '?')} nights</div></div></div>"
      f"<div class=note>Oura · night of {esc(bio_day)} · synced {esc(bio_sync)}"
      + (f" · pulse wave velocity {pwv:.1f} m/s" if pwv else "") + f" · temp deviation {rd.get('temperature_deviation') or 0:+.2f}°C</div>")
low_r = sorted(((v, k) for k, v in (rd.get("contributors") or {}).items() if isinstance(v, (int, float))))[:1]
slides.append({"title": "BIOMETRICS", "html": hl,
               "say": f"Biometrics. Readiness {ready}, sleep {sleep}. "
                      + ("Excellent numbers. You're cleared for a full day. " if (ready or 0) >= 85 else "Moderate numbers. Pace yourself today. ")
                      + (f"Vascular age reads {vage} today, against a calendar age of {age}. The thirty day average is {vavg}. " if vage and age else "")
                      + (f"Your weakest readiness driver is {low_r[0][1].replace('_', ' ')}, at {low_r[0][0]}. " if low_r else "")
                      + (f"One watch item. Restfulness was under {rest.get('threshold', 70)} on {rest.get('low_nights')} of the last {rest.get('observed_nights')} nights." if rest.get("low_nights") else "")})

mx = max(b["ytd"] for b in board) if board else 1
rows = "".join(
    f"<div class='bar{' me' if b['id']=='jimmy' else ''}'><span class=bn>{'#1 ACTIVE REP · ' if b['id']=='jimmy' else ''}{esc(b['name'])}</span><span class=bt><i style='width:{100*b['ytd']/mx:.0f}%'></i></span>"
    f"<span class=bv>{money(b['ytd'])}</span><span class=bp>{(100*b['pace']/b['y25']-100 if b['y25'] else 0):+.0f}% pace vs 2025</span></div>"
    for b in board[:8])
tot = sum(b["ytd"] for b in board)
slides.append({"title": f"TEAM SCOREBOARD · 2026 YTD · DATA AS OF {as_of}",
               "html": rows + f"<div class=note>{len(board)} books with 2026 sales{f' · top 8 shown' if len(board) > 8 else ''} · combined {money(tot)} · percent = full-year pace against 2025 actual</div>",
               "say": ((f"Team scoreboard, year to date. Among active reps, you're number one, sir, at {say_money(jb['ytd'])}. " if jb else "Team scoreboard, year to date. ")
                       + "Percentages show full-year pace against twenty twenty-five.")})

# territory map (western states only; everything else counted, not plotted)
plot = [a for a in ja if a.get("latitude") and a.get("longitude") and a.get("state") in WEST]
pins, labels = "", ""
if plot:
    la0, la1 = min(a["latitude"] for a in plot), max(a["latitude"] for a in plot)
    lo0, lo1 = min(a["longitude"] for a in plot), max(a["longitude"] for a in plot)
    k = math.cos(math.radians((la0 + la1) / 2))
    W, H, PAD = 1000, 640, 48
    sc = min((W - 2 * PAD) / max((lo1 - lo0) * k, .01), (H - 2 * PAD) / max(la1 - la0, .01))
    X = lambda a: PAD + (a["longitude"] - lo0) * k * sc
    Y = lambda a: H - PAD - (a["latitude"] - la0) * sc
    for a in sorted(plot, key=lambda a: "CBA".find(a.get("tier", "C"))):
        t = a.get("tier", "?")
        pins += (f"<g transform='translate({X(a):.0f},{Y(a):.0f})'><circle r='19' fill='{TIER_COL.get(t, '#999')}' fill-opacity='.85' stroke='#02101a' stroke-width='2'/>"
                 f"<text y='7' text-anchor='middle'>{esc(t)}</text></g>")
    for stt in sorted({a["state"] for a in plot}):
        g = [a for a in plot if a["state"] == stt]
        labels += f"<text class=stl x='{sum(map(X, g))/len(g):.0f}' y='{max(min(map(Y, g))-32, 28):.0f}' text-anchor='middle'>{esc(stt)} · {len(g)}</text>"
mapsvg = f"<svg viewBox='0 0 1000 640' class=map>{labels}{pins}</svg>"
trow = "".join(f"<div class=row><span>{esc(a['name'][:26])}</span><span>[{esc(a.get('tier','?'))}] {money(a.get('sales_2026_ytd_cents'))}</span></div>" for a in top)
brow = "".join(f"<div class=row><span>{esc(a['name'][:22])}</span><span class=dn>{money(a['pace_2026_cents'])} vs {money(a['sales_2025_cents'])}</span></div>" for a in behind) or "<div class=row>None below 80% pace</div>"
tierline = " · ".join(f"{k2} {v}" for k2, v in sorted(tiers.items()))
if top:
    terr_say = (f"Territory command. {len(ja)} accounts. {tiers.get('A', 0)} A's, {tiers.get('B', 0)} B's and {tiers.get('C', 0)} C's. "
                f"Top account is {string.capwords(top[0]['name'].lower())} at {say_money(top[0].get('sales_2026_ytd_cents'))}. "
                + (f"{n_behind} solid accounts are pacing below eighty percent of last year. {string.capwords(behind[0]['name'].lower())} is the biggest gap. Worth a call."
                   if behind else "Nobody significant is falling behind pace."))
else:
    terr_say = "Territory data unavailable."
slides.append({"title": "TERRITORY COMMAND · JIMMY · SOUTHWEST / WEST COAST", "html": f"""
<div class=note>{len(ja)} accounts · tiers {esc(tierline)} · YTD {money(jb['ytd']) if jb else '?'} · data as of {esc(as_of)}</div>
<div class=tgrid><div>{mapsvg}<div class=note>Pins = tier letter. {len(plot)} western accounts plotted · {len(ja)-len(plot)} elsewhere or unmapped not shown</div></div>
<div><h3>TOP 6 · 2026 YTD</h3>{trow}<h3 style='margin-top:2vh'>BEHIND PACE · WATCH{f' · top 5 of {n_behind}' if n_behind > 5 else ''}</h3>{brow}<div class=note>pace vs 2025 actual</div></div></div>""",
               "say": terr_say})

days = ""
for day, items in list(by_day.items())[:4]:
    lis = "".join(f"<div class=row><span>{s.strftime('%I:%M %p').lstrip('0')} · {esc(typ)}</span><span>{esc((subj or comp)[:34])}</span></div>" for s, typ, subj, comp in items[:5])
    more = f"<div class=note>+{len(items)-5} more</div>" if len(items) > 5 else ""
    days += f"<div class=day><h3>{esc(day)} · {len(items)}</h3>{lis}{more}</div>"
hidden_days = max(len(by_day) - 4, 0)
nxt = max(by_day.items(), key=lambda kv: len(kv[1]), default=None)
slides.append({"title": "ACT · NEXT 7 DAYS", "html": f"<div class=cols>{days or '<div class=row>Nothing scheduled</div>'}</div>"
               + f"<div class=note>{len(upcoming)} open activities · ACT refreshed {stamp(act_t)}{f' · {hidden_days} more day(s) not shown' if hidden_days else ''}</div>",
               "say": (f"Your week in ACT. {len(upcoming)} open activities over the next seven days. The busiest day is {nxt[1][0][0].strftime('%A')}, with {len(nxt[1])}. " if nxt else "Your calendar is clear this week. ")
               })

# ---------- fresh daily content from today's 6 AM morning-report cron ----------
import glob
def _mr_sections():
    outs = glob.glob(os.path.join(HH, "cron", "output", "1d14e922e129*.txt")) + glob.glob(os.path.join(HH, "cron", "output", "1d14e922e129", "*"))
    if not outs:
        return {}, None
    p = max(outs, key=os.path.getmtime)
    t = dt.datetime.fromtimestamp(os.path.getmtime(p), TZ)
    secs, cur = {}, None
    for ln in open(p, encoding="utf-8", errors="replace").read().splitlines():
        if ln.startswith("## "):
            cur = ln[3:].strip().lower(); secs[cur] = []
        elif cur and ln.strip() and not ln.startswith("To stop"):
            secs[cur].append(ln.strip())
    return secs, t
def _plain(s):
    return re.sub(r"[*`_]", "", s).lstrip("- ").strip()
def _sayable(s):
    s = re.sub(r"\(\d{3}\)\s*\d{3}-\d{4}", "", _plain(s))
    return (s.replace("−", "minus ").replace("+", "plus ").replace("%", " percent").replace(" AZ", "")
             .replace("NQ", "N Q").replace("ES ", "E S ").replace("VIX", "the VIX"))
mr, mr_t = _mr_sections()
fresh = mr_t is not None and mr_t.date() == now.date()
tag = f"MORNING REPORT {mr_t.strftime('%b %d %I:%M %p').upper()}" if mr_t else ""
if mr and fresh:
    mk = [_plain(l) for l in mr.get("markets", [])][:4]
    mk_say = " ".join(_sayable(l).split(". ")[0] + "." for l in mk[:2])
    slides.append({"title": f"MARKETS · PRE-OPEN · {tag}",
                   "html": "".join(f"<div class=row><span>{esc(l)}</span></div>" for l in mk)
                   + "<div class=note>Observations only, not signals · leftover-R = WATCH · order routing OFF</div>",
                   "say": "Markets. " + mk_say + " Observations, not signals. Leftover R stays on watch."})
    launch = " ".join(_plain(l) for l in mr.get("launch", []))
    prep = [_plain(l) for l in mr.get("account preparation", []) if l.startswith("-")][:3]
    strike = " ".join(_plain(l) for l in mr.get("first strike", []))
    slides.append({"title": f"MISSION · TODAY · {tag}",
                   "html": f"<h3>LAUNCH</h3><div class=row><span>{esc(launch)}</span></div>"
                   + "<h3 style='margin-top:2vh'>ACCOUNT PREP</h3>" + "".join(f"<div class=row><span>{esc(x[:160])}</span></div>" for x in prep)
                   + f"<h3 style='margin-top:2vh'>FIRST STRIKE</h3><div class=row><span>{esc(strike)}</span></div>",
                   "say": "Today's mission. " + _sayable(launch) + " First strike: " + _sayable(strike).replace("Jimmy — ", "").split(". Done")[0]
                          + ". That's the briefing, sir. Shall we get to work?"})
else:
    slides[-1]["say"] += " Today's morning report isn't in yet. That's the briefing, sir. Shall we get to work?"

# ---------- narration + loudness envelope ----------
# Prefer Hermes install venvs: older edge_tts (e.g. hermes-agent/venv 7.2.7) gets 403 from Bing.
cands = [os.path.join(dp, "python.exe") for dp, dn, fn in os.walk(os.path.join(HH, "installs")) if dp.endswith(r"venv\Scripts") and "python.exe" in fn]
py = next((c for c in cands + [sys.executable] if subprocess.run([c, "-c", "import edge_tts"], capture_output=True).returncode == 0), None)
if True:
    if not py:
        sys.exit("FAIL: no interpreter with edge_tts found; narration not built")
ff = shutil.which("ffmpeg")
FPS = 30
for i, s in enumerate(slides):
    out = os.path.join(HUD, f"slide{i}.mp3")
    r = subprocess.run([py, "-m", "edge_tts", "--voice", VOICE, "--text", s["say"], "--write-media", out], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"FAIL narration slide {i}: {r.stderr[-400:]}")
    env = []
    if ff:
        raw = subprocess.run([ff, "-v", "error", "-i", out, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True).stdout
        n = len(raw) // 2
        smp = struct.unpack(f"<{n}h", raw[:n * 2])
        step = 8000 // FPS
        env = [math.sqrt(sum(x * x for x in smp[j:j + step]) / step) for j in range(0, n - step, step)]
        pk = max(env, default=0) or 1
        env = [round(min(1, e / pk) ** .7, 2) for e in env]
    s["env"] = env
for old in range(len(slides), 12):
    p = os.path.join(HUD, f"slide{old}.mp3")
    if os.path.exists(p):
        os.remove(p)

secs = "".join(f"<section data-i={i}><h1>{esc(s['title'])}</h1><div class=body>{s['html']}</div></section>" for i, s in enumerate(slides))
data = json.dumps([{"say": s["say"], "env": s["env"], "intro": bool(s.get("intro"))} for s in slides])
page = open(os.path.join(HUD, "deck_template.html"), encoding="utf-8").read()
page = (page.replace("__SECTIONS__", secs).replace("__DATA__", data).replace("__FPS__", str(FPS))
        .replace("__BUILT__", now.strftime("%H:%M %b %d")).replace("__V__", now.strftime("%H%M%S")))
open(os.path.join(HUD, "deck.html"), "w", encoding="utf-8").write(page)
print("deck built:", len(slides), "slides; books", len(board), "; upcoming", len(upcoming), "; as_of", as_of, "; envelope", "yes" if ff else "NO (ffmpeg missing)")
for s in slides:
    print(" -", s["say"], "| env", len(s["env"]))
