import sys, importlib.util, time, urllib.request
which, root = sys.argv[1], sys.argv[2]
sys.path.insert(0, root)
spec = importlib.util.spec_from_file_location("lx_" + which, root + "/launcher.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
try:
    r = m.launch(open_browser=lambda u: None)
except TypeError as e:
    print("sig", e); raise
print(which, "launch ->", r)
