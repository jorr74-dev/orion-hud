"""Bring the running Orion deck window to the front without restarting the show."""
import ctypes, time
from ctypes import wintypes
u = ctypes.windll.user32
found = []


@ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
def cb(h, _):
    n = u.GetWindowTextLengthW(h)
    if n and u.IsWindowVisible(h):
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, b, n + 1)
        if b.value.startswith("ORION DECK"):
            found.append(h)
    return True


u.EnumWindows(cb, 0)
if not found:
    raise SystemExit("deck window not found")
h = found[0]
u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)  # Alt tap unlocks foreground
u.ShowWindow(h, 9); u.ShowWindow(h, 3); u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)  # restore: kiosk can launch occluded (visibilityState hidden, gray)
u.SetForegroundWindow(h); u.BringWindowToTop(h)
time.sleep(1)
f = u.GetForegroundWindow()
r = wintypes.RECT(); u.GetWindowRect(f, ctypes.byref(r))
print("front:", f == h, (r.left, r.top, r.right, r.bottom))
