"""The setup window: a page on this PC only, with one card per step.   python setup/window.py [--demo]"""
import json, secrets, sys, threading, traceback, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import steps

DEMO = "--demo" in sys.argv                     # made-up answers, for pictures and for trying the page
PASS = secrets.token_urlsafe(24)                # in the page's address, so no other website can press its buttons
NAMES = [name for name, _, _ in steps.STEPS]
state = {name: {"done": False, "note": "", "busy": False, "trouble": False} for name in NAMES}
working = threading.Lock()


def look(name):
    try:
        done, note = steps.STEPS[NAMES.index(name)][1](None) if not DEMO else (False, "")
        state[name].update(done=done, note=note, trouble=False)
    except steps.Problem as e:
        state[name].update(done=False, note=str(e), trouble=True)
    except Exception as e:
        traceback.print_exc()
        state[name].update(done=False, note=f"Something unexpected happened ({type(e).__name__}). The black window says more.", trouble=True)


def run(name, given):
    try:
        steps.say = lambda words: state[name].update(note=words + "…")
        note = steps.STEPS[NAMES.index(name)][2](given) if not DEMO else "Done"
        if not DEMO:
            look(name)
        if DEMO or not state[name]["trouble"]:
            state[name].update(note=note, done=DEMO or state[name]["done"])
    except steps.Problem as e:
        state[name].update(note=str(e), trouble=True)
    except Exception as e:
        traceback.print_exc()
        state[name].update(note=f"Something unexpected happened ({type(e).__name__}). The black window says more.", trouble=True)
    finally:
        state[name]["busy"] = False
        working.release()


class Page(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"),
                     ("X-Frame-Options", "DENY"), ("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        here = self.headers.get("Host", "") == f"127.0.0.1:{self.server.server_port}"
        return here and secrets.compare_digest(self.headers.get("X-Pass", ""), PASS)

    def do_GET(self):
        if self.path == "/state":
            return self.reply(200, state) if self.allowed() else self.reply(403, {})
        files = {"/": ("index.html", "text/html; charset=utf-8"), "/robot.png": ("robot.png", "image/png")}
        if self.path in files:
            name, kind = files[self.path]
            return self.reply(200, (HERE / name).read_bytes(), kind)
        self.reply(404, {})

    def do_POST(self):
        if not self.allowed():
            return self.reply(403, {})
        size = int(self.headers.get("Content-Length") or 0)
        try:
            given = json.loads(self.rfile.read(min(size, 20000)) or b"{}")
        except ValueError:
            given = {}
        verb, _, name = self.path.strip("/").partition("/")
        if name not in NAMES or verb not in ("look", "do") or not isinstance(given, dict):
            return self.reply(404, {})
        if verb == "do" and steps.STEPS[NAMES.index(name)][2]:
            if not working.acquire(blocking=False):
                return self.reply(409, {})
            state[name].update(busy=True, trouble=False, note="Starting…")
            threading.Thread(target=run, args=(name, given), daemon=True).start()
        elif not state[name]["busy"]:
            look(name)
        self.reply(200, state)


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Page)
    address = f"http://127.0.0.1:{server.server_port}/#{PASS}"
    print("\n  Jarvis Phone setup is open in your browser.\n  If you don't see it, open this address:\n\n  " + address
          + "\n\n  Keep this black window open until you're done.\n", flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
