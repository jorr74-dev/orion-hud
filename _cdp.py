import json, asyncio, sys, websockets, urllib.request
pages = [p for p in json.load(urllib.request.urlopen("http://localhost:9333/json")) if p["type"] == "page"]
EXPR = sys.argv[1] if len(sys.argv) > 1 else ("JSON.stringify({vis:document.visibilityState,orb:window.__orbMode,"
        "play:getComputedStyle(document.getElementById('play')).display,t:document.getElementById('a').currentTime,"
        "paused:document.getElementById('a').paused,pg:document.getElementById('pg').textContent,w:innerWidth,h:innerHeight})")
async def m():
    async with websockets.connect(pages[0]["webSocketDebuggerUrl"], max_size=None) as w:
        await w.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {"expression": EXPR}}))
        print(await w.recv())
asyncio.run(m())
