import ctypes, ctypes.wintypes as w
u = ctypes.windll.user32
h = u.GetForegroundWindow()
n = u.GetWindowTextLengthW(h); b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1)
print("foreground:", b.value, "| minimized:", bool(u.IsIconic(h)))
