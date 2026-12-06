"""Read-only: report rect/style of visible windows whose title starts with a prefix, plus the taskbar rect."""
import ctypes, sys
from ctypes import wintypes
u = ctypes.windll.user32
pref = sys.argv[1]
def rect(h):
    r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r)); return (r.left, r.top, r.right, r.bottom)
def cb(h, _):
    b = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, b, 256)
    if b.value.startswith(pref) and u.IsWindowVisible(h):
        st = u.GetWindowLongW(h, -16)
        print("win", repr(b.value[:50]), rect(h), "zoomed", bool(u.IsZoomed(h)), "caption", bool(st & 0x00C00000), "topmost", bool(u.GetWindowLongW(h, -20) & 8), "fg", u.GetForegroundWindow() == h)
    return True
u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(cb), 0)
tb = u.FindWindowW("Shell_TrayWnd", None)
print("taskbar", rect(tb), "visible", bool(u.IsWindowVisible(tb)))
print("screen", u.GetSystemMetrics(0), u.GetSystemMetrics(1))
