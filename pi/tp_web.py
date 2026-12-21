"""ScoreBoxTicker (Raspberry Pi) - the page the ticker serves to your phone (same Wi-Fi only)."""
import hmac
import io
import json
import os
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(os.path.dirname(HERE), "board")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass                                         # a phone that hung up half way


class Web:
    def __init__(self, app, port):
        self.app = app
        self.misses = 0
        self.locked = 0
        self.last = 0            # when the last phone request came in (setup waits while someone is using it)
        self.lock = threading.Lock()
        web = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "ScoreBoxTicker"
            sys_version = ""
            timeout = 15

            def log_message(self, *a):
                pass

            def do_GET(self):
                web.handle(self, "GET")

            def do_POST(self):
                web.handle(self, "POST")
        self.srv = Server(("0.0.0.0", port), Handler)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True, name="web").start()

    def send(self, h, body, ctype="application/json", code=200, extra=()):
        if isinstance(body, str):
            body = body.encode()
        h.send_response(code)
        h.send_header("Content-Type", ctype)
        h.send_header("Content-Length", str(len(body)))
        h.send_header("Cache-Control", "no-store")
        h.send_header("X-Content-Type-Options", "nosniff")
        h.send_header("X-Frame-Options", "DENY")
        h.send_header("Connection", "close")
        for k, v in extra:
            h.send_header(k, v)
        h.end_headers()
        h.wfile.write(body)
        h.close_connection = True

    def file(self, h, path, ctype):
        with open(path, "rb") as f:
            self.send(h, f.read(), ctype)

    def pin_ok(self, h, given):
        """Wrong or missing PIN: slow down, and lock for 5 minutes after 10 misses in a row."""
        want = self.app.cfg.get("pin")
        if not want:
            return True
        with self.lock:
            if time.monotonic() < self.locked:
                self.send(h, "LOCKED", "text/plain", 403)
                return False
            if hmac.compare_digest(given.encode(), want.encode()):
                self.misses = 0
                return True
            if given:
                self.misses += 1
                if self.misses >= 10:
                    self.locked = time.monotonic() + 300
                    self.misses = 0
        if given:
            time.sleep(1)
        self.send(h, "PIN", "text/plain", 403)
        return False

    def handle(self, h, method):
        app = self.app
        try:
            path, _, query = h.path.partition("?")
            args = dict(urllib.parse.parse_qsl(query))
            data = {}
            n = int(h.headers.get("Content-Length") or 0)
            if n > 65536:
                return self.send(h, "too big", "text/plain", 413)
            if n > 0:
                try:
                    data = json.loads(h.rfile.read(n))
                except ValueError:
                    pass
            if not isinstance(data, dict):
                data = {}
            self.last = time.monotonic()
            if path == "/icon.png":
                return self.file(h, os.path.join(BOARD, "icon.png"), "image/png")
            if app.setup:
                return self.setup(h, method, path, data)
            if path in ("/", "/index.html"):
                app.page_opened()
                return self.file(h, os.path.join(HERE, "page.html"), "text/html; charset=utf-8")
            if not self.pin_ok(h, str(h.headers.get("X-Pin") or "")[:8]):
                return
            app.page_opened()
            if path == "/s":
                self.send(h, json.dumps(app.state()))
            elif path == "/set" and method == "POST":
                app.apply(data)
                app.save_now()                       # on the card before the phone hears back: the plug can go any time
                self.send(h, json.dumps(app.state()))
            elif path == "/do" and method == "POST":
                self.send(h, json.dumps({"ok": app.action(str(data.get("a", "")))}))
            elif path == "/copy" and method == "POST":
                self.send(h, json.dumps(app.copy_from(str(data.get("ip", "")), str(data.get("pin", "")))))
                app.save_now()
            elif path == "/teams":
                lg = args.get("lg", "")
                t = app.team_list(lg)
                self.send(h, "NO" if t is None else t or "WAIT", "text/plain; charset=utf-8")
            elif path == "/games":
                self.send(h, json.dumps(app.games()))
            elif path == "/frame.png":
                b = io.BytesIO()
                app.panel.last.save(b, "PNG")
                self.send(h, b.getvalue(), "image/png")
            else:
                self.send(h, "not found", "text/plain", 404)
        except (ConnectionError, TimeoutError):
            pass
        except Exception as e:
            print("web", repr(e))
            try:
                self.send(h, "problem", "text/plain", 500)
            except Exception:
                pass

    def setup(self, h, method, path, data):
        app = self.app
        if path in ("/", "/index.html"):
            self.file(h, os.path.join(HERE, "setup.html"), "text/html; charset=utf-8")
        elif path == "/scan":
            self.send(h, json.dumps(app.nets))
        elif path == "/wifi" and method == "POST":
            self.send(h, json.dumps({"ok": app.save_wifi(data)}))
        else:       # phones test for internet with odd addresses; send them all to the setup page so it pops up
            self.send(h, "", "text/plain", 302, (("Location", "http://%s/" % (app.ip or "192.168.4.1")),))
