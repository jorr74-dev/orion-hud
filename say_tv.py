"""Orion live orb on the TV.
  python say_tv.py on                    TV mode on: set the flag and open the live orb full screen
  python say_tv.py off                   TV mode off: clear the flag and close the orb
  python say_tv.py start                 open the live orb (no flag change)
  python say_tv.py say <audio> [text]    speak an audio file on the orb; captions from text, else transcribed
  python say_tv.py hook <json>           called by the gateway hook after each reply (needs TV mode on)
  python say_tv.py status
The page (live.html) polls live.js, which this script rewrites for each utterance.
"""
import sys, os, re, json, time, math, struct, shutil, subprocess, glob, ctypes
from ctypes import wintypes

HUD = r"C:\Users\jimmy\orion_hud"
FLAG = os.path.join(HUD, "tv_mode.on")
LAST = os.path.join(HUD, "live_last_src.txt")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
FPS = 30
NOWIN = 0x08000000
u = ctypes.windll.user32


def find(title):
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        n = u.GetWindowTextLengthW(h)
        if n and u.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            if b.value.startswith(title):
                found.append(h)
        return True
    u.EnumWindows(cb, 0)
    return found[0] if found else None


def front(h):
    u.ShowWindow(h, 9); u.ShowWindow(h, 3)
    u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)  # Alt tap unlocks foreground
    u.SetForegroundWindow(h); u.BringWindowToTop(h)
    u.SetCursorPos(u.GetSystemMetrics(0) - 1, u.GetSystemMetrics(1) - 1)  # park the mouse off the picture
    time.sleep(1)
    return u.GetForegroundWindow() == h


def kill(profile):
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
          f"? {{ $_.CommandLine -match 'orion_hud\\\\{profile}\\b' }} | "
          "% { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, creationflags=NOWIN)


def status():
    h = find("ORION LIVE")
    r = wintypes.RECT()
    if h:
        u.GetWindowRect(h, ctypes.byref(r))
    print(json.dumps({"tv_mode": os.path.exists(FLAG), "live_window": bool(h),
                      "in_front": bool(h) and u.GetForegroundWindow() == h,
                      "rect": [r.left, r.top, r.right, r.bottom] if h else None}))
    return bool(h)


def start(restart=False):
    h = find("ORION LIVE")
    if restart and h:
        kill("profile-live"); time.sleep(1.5); h = None
    if not h:
        kill("profile-deck"); kill("profile-live")
        subprocess.Popen([EDGE, "--kiosk", "file:///C:/Users/jimmy/orion_hud/live.html", "--edge-kiosk-type=fullscreen",
                          "--start-maximized", "--autoplay-policy=no-user-gesture-required",
                          f"--user-data-dir={HUD}\\profile-live", "--no-first-run"])
        for _ in range(30):
            time.sleep(.5)
            h = find("ORION LIVE")
            if h:
                break
    if not h:
        sys.exit("FAIL: live orb window did not appear")
    if u.GetForegroundWindow() != h:
        front(h)
    return h


def ffmpeg():
    return shutil.which("ffmpeg") or next(iter(glob.glob(os.path.expandvars(
        r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin\ffmpeg.exe"))), None)


def transcribe(audio, allow_delegate=True):
    try:
        from faster_whisper import WhisperModel
        segs, _ = WhisperModel("base.en", device="cpu", compute_type="int8").transcribe(audio, beam_size=1)
        return " ".join(s.text.strip() for s in segs)
    except ImportError:
        # This interpreter has no faster-whisper: borrow a Hermes venv that does.
        if allow_delegate:
            for py in sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\hermes\installs\*\environments\*\venv\Scripts\python.exe")),
                             key=os.path.getmtime, reverse=True):
                r = subprocess.run([py, os.path.abspath(__file__), "transcribe", audio], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", creationflags=NOWIN, timeout=180)
                if r.returncode == 0 and r.stdout.strip():
                    return r.stdout.strip()
        return ""
    except Exception as e:  # captions are optional; the voice still plays
        log("caption unavailable: " + type(e).__name__ + " " + str(e)[:120])
        return ""


def log(msg):
    try:
        with open(os.path.join(HUD, "hook.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def say(audio, text=None):
    audio = os.path.abspath(audio)
    if not os.path.exists(audio):
        sys.exit(f"FAIL: audio not found: {audio}")
    if os.path.exists(LAST) and os.path.splitext(open(LAST, encoding="utf-8").read().strip())[0] == os.path.splitext(audio)[0]:
        print(json.dumps({"skipped": "already spoken", "audio": audio}))
        return
    open(LAST, "w", encoding="utf-8").write(audio)
    need_caption = text is None
    text = text or ""
    ff = ffmpeg()
    uid = str(int(time.time() * 1000))
    dst = f"live_{uid}{os.path.splitext(audio)[1].lower()}"
    shutil.copyfile(audio, os.path.join(HUD, dst))
    env = []
    if ff:
        raw = subprocess.run([ff, "-v", "error", "-i", audio, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                             capture_output=True, creationflags=NOWIN).stdout
        n = len(raw) // 2
        smp = struct.unpack(f"<{n}h", raw[:n * 2])
        step = 8000 // FPS
        env = [math.sqrt(sum(v * v for v in smp[j:j + step]) / step) for j in range(0, n - step, step)]
        pk = max(env, default=0) or 1
        env = [round(min(1, e / pk) ** .7, 2) for e in env]
    text = " ".join(text.split())
    mood = "alert" if ALERT_WORDS.search(text) else "calm"
    payload = {"id": uid, "ts": time.time(), "audio": dst, "text": text, "env": env, "mood": mood}
    tmp = os.path.join(HUD, "live.js.tmp")
    open(tmp, "w", encoding="utf-8").write("window.onLive&&window.onLive(" + json.dumps(payload) + ");")
    os.replace(tmp, os.path.join(HUD, "live.js"))
    set_state("idle")
    for old in sorted(glob.glob(os.path.join(HUD, "live_1*.*")))[:-3]:
        try:
            os.remove(old)
        except OSError:
            pass
    if need_caption:  # voice is already playing; captions follow when transcription finishes
        payload["text"] = " ".join(transcribe(audio).split())
        if ALERT_WORDS.search(payload["text"]):
            payload["mood"] = "alert"
        open(tmp, "w", encoding="utf-8").write("window.onLive&&window.onLive(" + json.dumps(payload) + ");")
        os.replace(tmp, os.path.join(HUD, "live.js"))
    print(json.dumps({"queued": dst, "seconds": round(len(env) / FPS, 1), "envelope": bool(env), "caption_chars": len(payload["text"])}))


TURN = os.path.join(HUD, "turn_start.txt")
# Amber only when the reply opens with an explicit alert cue; keyword-counting misfired on words like "TradingView alert".
ALERT_WORDS = re.compile(r"^\W*(alert|urgent|warning|heads up|security)\b", re.I)


def set_state(state):
    tmp = os.path.join(HUD, "state.js.tmp")
    open(tmp, "w", encoding="utf-8").write("window.onState&&window.onState(" + json.dumps({"state": state, "ts": time.time()}) + ");")
    os.replace(tmp, os.path.join(HUD, "state.js"))
CACHE = os.path.expandvars(r"%LOCALAPPDATA%\hermes\audio_cache")


def hook(path):
    """Gateway hook entry. agent:start records when the turn began; agent:end speaks the newest
    voice note generated during that turn (the hook's response text is cut to 500 chars, so the
    MEDIA tag cannot be read from it)."""
    if not os.path.exists(FLAG):
        return
    ev = json.load(open(path, encoding="utf-8"))
    if ev.get("event") == "agent:start":
        open(TURN, "w").write(str(ev.get("ts") or time.time()))
        set_state("thinking")
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "watch", str(ev.get("ts") or time.time())],
                         creationflags=NOWIN, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    try:
        since = float(open(TURN).read())
    except (OSError, ValueError):
        since = time.time() - 600
    notes = [p for p in glob.glob(os.path.join(CACHE, "tts_*.ogg")) if os.path.getmtime(p) >= since - 2]
    if not notes:
        log("end: no voice note this turn")
        set_state("idle")
        return
    audio = max(notes, key=os.path.getmtime)
    log("end: speaking " + os.path.basename(audio))
    start()
    say(audio)


def watch(since):
    """Poll for this turn's voice note and speak it as soon as the file is complete (~0.3 s),
    instead of waiting for the agent to finish its text reply."""
    since = float(since); seen = {}
    deadline = time.time() + 900
    while time.time() < deadline and os.path.exists(FLAG):
        try:
            if float(open(TURN).read()) != since:
                return  # a newer turn took over
        except (OSError, ValueError):
            pass
        # Only the finished .ogg: the TTS tool streams an .mp3 first, then converts and deletes it.
        # Grabbing the half-written .mp3 made the orb play a partial copy, then the full .ogg again.
        for p in glob.glob(os.path.join(CACHE, "tts_*.ogg")):
            try:
                st = os.stat(p)
            except OSError:
                continue
            if st.st_mtime < since - 2:
                continue
            if seen.get(p) == st.st_size and st.st_size > 0 and time.time() - st.st_mtime > .6:
                log("watch: speaking " + os.path.basename(p))
                start(); say(p)
                return
            seen[p] = st.st_size
        time.sleep(.25)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "on":
        open(FLAG, "w").write(time.strftime("%Y-%m-%d %H:%M:%S")); start()
        # CREATE_NO_WINDOW only (no DETACHED): a venv launcher's child then inherits the hidden console instead of popping a terminal
        subprocess.Popen([sys.executable, os.path.join(HUD, "hud_status.py"), "loop"], creationflags=NOWIN,
                         close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        status()
    elif cmd == "off":
        if os.path.exists(FLAG):
            os.remove(FLAG)
        kill("profile-live"); status()
    elif cmd == "start":
        start("--restart" in sys.argv); status()
    elif cmd == "say":
        say(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    elif cmd == "watch":
        try:
            watch(sys.argv[2])
        except BaseException as e:
            log("watch error: " + type(e).__name__ + " " + str(e)[:200])
    elif cmd == "hook":
        try:
            hook(sys.argv[2])
        except BaseException as e:
            log("hook error: " + type(e).__name__ + " " + str(e)[:200])
    elif cmd == "transcribe":
        sys.stdout.reconfigure(encoding="utf-8")
        print(transcribe(sys.argv[2], allow_delegate=False))
    else:
        status()
