"""Play the morning deck on the TV: orb off, deck kiosk detached, front, orb back on after the show.
Usage: python play_deck.py [seconds_until_orb_returns]  (run build_deck.py first)."""
import subprocess, sys, time, os
HUD = r"C:\Users\jimmy\orion_hud"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
F = 0x01000000 | 0x08000000 | 0x200  # BREAKAWAY_FROM_JOB | NO_WINDOW | NEW_PROCESS_GROUP
if len(sys.argv) > 1 and sys.argv[1] == "--restore":
    time.sleep(int(sys.argv[2]))
    subprocess.run([sys.executable, "say_tv.py", "on"], cwd=HUD, creationflags=0x08000000)
    sys.exit()
hold = int(sys.argv[1]) if len(sys.argv) > 1 else 330
subprocess.run([sys.executable, "say_tv.py", "off"], cwd=HUD, capture_output=True)
subprocess.Popen([EDGE, "--kiosk", "file:///C:/Users/jimmy/orion_hud/deck.html", "--edge-kiosk-type=fullscreen",
                  "--start-maximized", "--autoplay-policy=no-user-gesture-required",
                  rf"--user-data-dir={HUD}\profile-deck", "--no-first-run", "--remote-debugging-port=9333"], creationflags=F)
subprocess.Popen([sys.executable, os.path.join(HUD, "play_deck.py"), "--restore", str(hold)], cwd=HUD, creationflags=F)
time.sleep(8)
subprocess.run([sys.executable, "front.py"], cwd=HUD)
import ctypes; ctypes.windll.user32.SetCursorPos(1919, 1079)
