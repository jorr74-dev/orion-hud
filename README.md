# Orion HUD

A living-room TV front end for a personal AI assistant ("Orion"). When TV mode is on, the assistant's spoken
replies play through an animated orb on the television, with captions and four live status panels around it. It
can also build and play a narrated morning briefing deck.

Windows only. It drives Microsoft Edge in kiosk mode on a second display and uses plain HTML, canvas and Python:
no framework and no build step.

## What is here

| File | What it does |
|---|---|
| `say_tv.py` | Main entry point. Turns TV mode on and off, opens the orb full screen, and speaks an audio file on it with captions. A hook mode is called by the assistant's gateway after each reply. |
| `live.html`, `orb_plasma.js` | The live orb page. The orb reacts to the real loudness of the audio being played. The page polls small `.js` files that the Python side rewrites, so no server is needed. |
| `hud_status.py` | Feeds the four status panels (agents and scheduled jobs, system health, a futures quote, recovery score) every 15 seconds while TV mode is on. |
| `build_deck.py`, `deck_template.html`, `orb.js` | Builds a narrated slide deck from local data files, one audio clip per slide. |
| `play_deck.py`, `morning_show.py`, `show_page.py` | Play the deck or any local HTML page full screen, then hand the screen back to the orb. |
| `index.html` | Boot / greeting screen. |
| `front.py`, `fg.py`, `mon.py`, `_winrect.py`, `_cdp.py` | Small Win32 and Chrome DevTools helpers: find the right monitor, bring a window to the front, inspect the kiosk page. |

## How the orb talks

1. The assistant produces a reply as an audio file.
2. `say_tv.py say <audio> [text]` measures the loudness envelope of the audio, builds caption timing, and writes
   `live.js`.
3. `live.html` picks up the change, plays the audio and animates the orb from the envelope.

## About this repository

This is a code-only export of a personal project.

- Generated output is not included: built decks, briefing pages, audio, screenshots, logs, browser profiles and
  background art. The pages reference `bg.png`, `bg_loop.mp4` and `ack_*.mp3`, which you would supply yourself.
- Paths are hard-coded to the original machine (`C:\Users\jimmy\orion_hud`). Change the `HUD` constants at the top
  of each script to run it elsewhere.
- `build_deck.py` and `hud_status.py` read private local data files (sales, calendar and health exports) that are
  not published. They show how the panels are assembled; they will not run as-is without equivalent inputs.
- Git history was not carried over.
