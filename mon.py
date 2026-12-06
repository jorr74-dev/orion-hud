import ctypes, ctypes.wintypes as w
u = ctypes.windll.user32
mons = []
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)
def cb(h, dc, r, l):
    mons.append((r.contents.left, r.contents.top, r.contents.right, r.contents.bottom)); return True
u.EnumDisplayMonitors(0, 0, CB(cb), 0)
print("monitors:", mons)
h = u.GetForegroundWindow(); r = w.RECT(); u.GetWindowRect(h, ctypes.byref(r))
n = u.GetWindowTextLengthW(h); b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1)
print("fg:", b.value, (r.left, r.top, r.right, r.bottom))
