"""Orion morning show: brief -> MCC -> TCC on the mirrored display."""
import subprocess, time, os
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
BASE = r"C:\Users\jimmy\orion_hud"
STEPS = [("deck", "file:///C:/Users/jimmy/orion_hud/deck.html", 0)]

def kill_profile(name):
    # only Edge processes using this HUD's private profile dir
    pat = r"orion_hud\\profile(?!-)" if name == "none" else rf"orion_hud\\profile-{name}\b"
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
          f"? {{ $_.CommandLine -match '{pat}' }} | "
          "% { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)

def tv_rect():
    """Rect of the non-primary monitor (the mirrored/extended TV), else None."""
    import ctypes, ctypes.wintypes as w
    u = ctypes.windll.user32
    mons = []
    CB = ctypes.WINFUNCTYPE(ctypes.c_bool, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)
    def cb(h, dc, r, l):
        mons.append((r.contents.left, r.contents.top, r.contents.right, r.contents.bottom)); return True
    u.EnumDisplayMonitors(0, 0, CB(cb), 0)
    others = [m for m in mons if not (m[0] == 0 and m[1] == 0)]
    return others[0] if others else None

def bring_front(title_part, tries=20):
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    found = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        n = u.GetWindowTextLengthW(h)
        if n:
            b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1)
            if title_part.lower() in b.value.lower() and "InPrivate" in b.value:
                found.append(h)
        return True
    for _ in range(tries):
        found.clear(); u.EnumWindows(cb, 0)
        if found:
            h = found[0]
            tv = tv_rect()
            if not tv:                # mirrored: just restore + maximize
                u.ShowWindow(h, 9); u.ShowWindow(h, 3)
            # extended: the kiosk was launched at the TV's position; moving a fullscreen window breaks its size
            u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)  # Alt tap unlocks foreground
            u.SetForegroundWindow(h); u.BringWindowToTop(h)
            return True
        time.sleep(0.5)
    return False

def open_kiosk(name, url):
    si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW; si.wShowWindow = 3
    tv = tv_rect()
    pos = [f"--window-position={tv[0]},{tv[1]}", f"--window-size={tv[2]-tv[0]},{tv[3]-tv[1]}"] if tv else []
    return subprocess.Popen([EDGE, "--kiosk", url, *pos, "--edge-kiosk-type=fullscreen", "--start-maximized",
                             "--autoplay-policy=no-user-gesture-required",
                             f"--user-data-dir={BASE}\\profile-{name}", "--no-first-run"], startupinfo=si)

TITLES = {"deck": "ORION DECK", "brief": "ORION MORNING", "mcc": "Management Command Center", "tcc": "Territory Command Center"}
prev = None
for n in ("none", "brief", "mcc", "tcc", "deck"):
    kill_profile(n)  # clean slate
for name, url, hold in STEPS:
    open_kiosk(name, url)
    time.sleep(4)
    bring_front(TITLES[name])
    if prev:
        kill_profile(prev)
    prev = name
    time.sleep(hold)
