"""Show any local HTML page full-screen on the TV, then return the live orb.
Usage: python show_page.py FILE.html TITLE_PREFIX [hold_s]
Launches through the desktop shell (explorer + .cmd) so Edge and the restore timer live outside any
cron/terminal job object and survive the caller exiting."""
import subprocess, sys, time, os, ctypes
from ctypes import wintypes
HUD = r"C:\Users\jimmy\orion_hud"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
NOWIN = 0x08000000
u = ctypes.windll.user32


def spawn(args, name):
    bat = os.path.join(HUD, f"_launch_{name}.cmd")
    with open(bat, "w") as fh:
        fh.write(f'@echo off\r\ncd /d "{HUD}"\r\nstart "" /min {subprocess.list2cmdline(args)}\r\n')
    subprocess.run(["explorer.exe", bat], creationflags=NOWIN)


def page_pids():
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
          "? { $_.CommandLine -like '*orion_hud\\profile-page*' } | % { $_.ProcessId }")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, creationflags=NOWIN)
    return [int(x) for x in r.stdout.split() if x.isdigit()]


def kill_page():
    for pid in page_pids():
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, creationflags=NOWIN)
    for _ in range(20):
        if not page_pids():
            return True
        time.sleep(0.5)
    return False


def windows(title):
    found = []
    def cb(h, _):
        b = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, b, 256)
        if b.value.startswith(title) and u.IsWindowVisible(h):
            found.append(h)
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(cb), 0)
    return found


if sys.argv[1] == "--restore":
    time.sleep(int(sys.argv[2])); kill_page()
    prior = os.path.join(HUD, "tv_mode.prior_on")
    if os.path.exists(prior):  # restore TV mode only if it was on before the show
        os.remove(prior)
        subprocess.run([sys.executable, "say_tv.py", "on"], cwd=HUD, creationflags=NOWIN)
    sys.exit()

page, title = sys.argv[1], sys.argv[2]
hold = int(sys.argv[3]) if len(sys.argv) > 3 else 600
if os.path.exists(os.path.join(HUD, "tv_mode.on")):
    open(os.path.join(HUD, "tv_mode.prior_on"), "w").close()
subprocess.run([sys.executable, "say_tv.py", "off"], cwd=HUD, capture_output=True)
if not kill_page():
    print("old page window would not close"); sys.exit(1)
spawn([EDGE, "--kiosk", "file:///" + os.path.join(HUD, page).replace("\\", "/"), "--edge-kiosk-type=fullscreen",
       "--start-maximized", rf"--user-data-dir={HUD}\profile-page", "--no-first-run"], "edge")
spawn([sys.executable, os.path.join(HUD, "show_page.py"), "--restore", str(hold)], "restore")
for _ in range(80):
    time.sleep(0.5)
    f = windows(title)
    if f:
        h = f[0]; time.sleep(1.5); u.ShowWindow(h, 6); time.sleep(0.3); u.ShowWindow(h, 9); u.ShowWindow(h, 3)
        u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)
        u.SetForegroundWindow(h); u.BringWindowToTop(h); u.SetCursorPos(1919, 1079)
        print("front:", title, "pids", page_pids()); break
else:
    print("window not found")
