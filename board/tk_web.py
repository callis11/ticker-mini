# Ticker Mini - the little web page the ticker serves to your phone (same Wi-Fi only).
import asyncio
import json
import time
import tk_net
from tk_gfx import exists


def _args(q):
    out = {}
    for part in q.split("&"):
        k, _, v = part.partition("=")
        out[k] = v
    return out


class Web:
    def __init__(self, app):
        self.app = app
        self.misses = 0
        self.locked = 0
        self.last = 0           # when the last phone request came in (setup mode waits while someone is using it)

    async def _head(self, w, code, ctype, extra=""):
        w.write(("HTTP/1.1 %s\r\nContent-Type: %s\r\nCache-Control: no-store\r\nConnection: close\r\n%s\r\n"
                 % (code, ctype, extra)).encode())
        await w.drain()

    async def _text(self, w, body, ctype="application/json", code="200 OK"):
        await self._head(w, code, ctype)
        w.write(body.encode() if isinstance(body, str) else body)
        await w.drain()

    async def _file(self, w, path, ctype):
        if not exists(path):
            return await self._text(w, "missing " + path, "text/plain", "404 Not Found")
        await self._head(w, "200 OK", ctype)
        with open(path, "rb") as f:
            while True:
                d = f.read(1024)
                if not d:
                    break
                w.write(d)
                await w.drain()

    async def handle(self, r, w):
        app = self.app
        try:
            line = await asyncio.wait_for(r.readline(), 8)
            parts = line.decode().split()
            if len(parts) < 2:
                return
            method = parts[0]
            self.last = time.time()
            if app.link_start and not app.setup:          # the phone page was opened: the start-up address can go
                app.link_start = False
                app.link_until = time.ticks_ms()
            path, _, query = parts[1].partition("?")
            length = 0
            pin = ""
            while True:
                h = await asyncio.wait_for(r.readline(), 8)
                if not h or h == b"\r\n":
                    break
                low = h.lower()
                if low.startswith(b"content-length:"):
                    length = int(h.split(b":")[1])
                elif low.startswith(b"x-pin:"):
                    pin = h.split(b":", 1)[1].strip().decode()[:8]
            body = b""
            if 0 < length <= 4096:
                body = await asyncio.wait_for(r.readexactly(length), 8)
            data = {}
            if body:
                try:
                    data = json.loads(body)
                except ValueError:
                    data = {}
            need = app.cfg.get("pin") and not app.setup and path not in ("/", "/index.html", "/icon.png")
            if need and time.time() < self.locked:
                await self._text(w, "LOCKED", "text/plain", "403 Forbidden")
                return
            if need and pin != app.cfg["pin"]:
                # wrong or missing PIN: slow down, and lock for 5 minutes after 10 misses in a row
                if pin:
                    self.misses += 1
                    if self.misses >= 10:
                        self.locked = time.time() + 300
                        self.misses = 0
                    await asyncio.sleep(1)
                await self._text(w, "PIN", "text/plain", "403 Forbidden")
                return
            if need:
                self.misses = 0
            if path == "/icon.png":                       # the Home Screen icon (no PIN needed)
                await self._file(w, "icon.png", "image/png")
            elif app.setup:
                await self._setup(w, method, path, data)
            elif path == "/" or path == "/index.html":
                await self._file(w, "page.html", "text/html; charset=utf-8")
            elif path == "/s":
                await self._text(w, json.dumps(app.state()))
            elif path == "/set" and method == "POST":
                app.apply(data)
                await self._text(w, json.dumps(app.state()))
            elif path == "/teams":
                lg = _args(query).get("lg", "")
                f = "teams/%s.txt" % lg
                if lg not in app.league_names():
                    await self._text(w, "NO", "text/plain")
                elif exists(f):
                    await self._file(w, f, "text/plain; charset=utf-8")
                else:
                    app.want_list(lg)
                    await self._text(w, "WAIT", "text/plain")
            elif path == "/do" and method == "POST":
                await self._text(w, json.dumps({"ok": app.action(str(data.get("a", "")))}))
            else:
                await self._text(w, "not found", "text/plain", "404 Not Found")
        except Exception as e:
            print("web", repr(e))
        finally:
            try:
                w.close()
                await w.wait_closed()
            except Exception:
                pass

    async def _setup(self, w, method, path, data):
        app = self.app
        if path == "/" or path == "/index.html":
            await self._file(w, "setup.html", "text/html; charset=utf-8")
        elif path == "/scan":
            await self._text(w, json.dumps(app.nets))
        elif path == "/wifi" and method == "POST":
            ok = app.save_wifi(data)
            await self._text(w, json.dumps({"ok": ok}))
        else:
            # phones test for internet with odd addresses; send them all to the setup page so it pops up
            await self._head(w, "302 Found", "text/plain", "Location: http://%s/\r\n" % (app.ip or "192.168.4.1"))
