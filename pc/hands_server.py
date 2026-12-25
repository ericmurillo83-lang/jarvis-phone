"""Takes requests from the Jarvis app on the owner's iPhone and runs them with agent.py, one at a time.

    python pc/hands_server.py        (127.0.0.1:8866 only)

Tailscale Serve is what lets the phone reach it, on your own private network only.
Every request needs the phone's own key; link_phone.py gives the phone a one-time code to fetch it.

/ask only decides: a request that needs the phone is held until /go, so phone control comes on for nothing else.
Meanwhile agent.py already thinks about the first step (--hold), without touching the phone. /wait answers when a job is over,
which wakes the app to clear its badge. /settings is the app's settings screen (brains.py).
An /ask without "app": "2" starts at once; phone control has to be on already.
Requests, steps and answers are kept in memory, only for the latest job. Finished requests are kept in data/used.json for the
suggestions (never texts or emails).
"""
import hashlib, hmac, json, re, secrets, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import brains, config

ROOT = Path(__file__).resolve().parent.parent
DATA = config.DATA
KEYS, CODE = DATA / "phone-keys.json", DATA / "link-code.json"
PORT, MAX_TEXT, IDLE_OFF_S = config.get("port"), 1000, 600
HOLD_S, WAIT_S = 120, 280      # how long a request waits for phone control, and how long /wait is held open
YES_S = 300             # how long a text waits for its yes
YES = re.compile(r"(?:yes|yeah|yep)[,.!]?(?: send(?: it)?)?[.!]?|send it[.!]?", re.I)
NO = re.compile(r"(?:no|nope|cancel|don['’]?t send(?: it)?)[.!]?(?: thanks| thank you)?[.!]?", re.I)
HELP = re.compile(r"(?:help|what (?:can|do) you do|what can i (?:ask|say)(?: you)?)(?: for me)?[?.!]*", re.I)
CAN_DO = ("I can use your phone for you. Try:\n\u2022 Play Get Lucky by Daft Punk\n\u2022 Find a cooking video\n"
          "\u2022 Text Mom I'm on my way\n\u2022 Check my email\n\u2022 Turn on dark mode\n\u2022 What's 58 times 12?\nYou can ask for several at once.")
NOTHING = {"id": 0, "state": "none", "step": "", "answer": ""}
NO_WINDOW = 0x08000000
PYTHON = str(Path(sys.executable).with_name("python.exe"))      # not pythonw: its children would flash windows
digest = lambda text: hashlib.sha256(text.encode()).hexdigest()


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def redeem(code):
    """Swap an unused, unexpired one-time code for this phone's key."""
    want = read(CODE)
    if not want or time.time() > want.get("expires", 0) or not hmac.compare_digest(digest(code), want.get("sha256", "")):
        return None
    CODE.unlink(missing_ok=True)
    key, keys = secrets.token_hex(32), read(KEYS)
    keys[want["phone"]] = digest(key)
    tmp = KEYS.with_suffix(".tmp")
    tmp.write_text(json.dumps(keys), encoding="utf-8")
    tmp.replace(KEYS)
    return key


def allowed(header):
    """Whose phone this is, or None."""
    got = digest(header.removeprefix("Bearer ").strip()) if header.startswith("Bearer ") else ""
    return next((who for who, k in read(KEYS).items() if hmac.compare_digest(got, k)), None)


class Jobs:
    def __init__(self, command=None, turn_off=None):
        self.command, self.turn_off = command or self.agent, turn_off or turn_off_phone
        self.who, self.waiting = None, None         # waiting: a text that needs its yes (whose, when, to, words)
        self.held = None                            # a request waiting for phone control to come on
        self.lock, self.proc, self.idle_since = threading.Lock(), None, {}      # idle_since: per person, turned on by hand
        self.over = threading.Condition()           # told each time a job ends
        self.stopping, self.now = False, dict(NOTHING)

    @staticmethod
    def agent(text, who, hold=False):
        """How to start agent.py. No text: send the one that just got its yes."""
        brain = "home" if text is None else brains.choices(who)["brain"]
        return [PYTHON, "-B", str(ROOT / "pc/agent.py"), "--events", "--from-app", *(["--hold"] if hold else []), "--who", str(who), "--brain", brain,
                *(["--send-ready"] if text is None else ["--", text])]

    def seen_by(self, who):
        """Each phone sees only its own requests."""
        return dict(self.now) if who == self.who else dict(NOTHING)

    def fresh(self, who, state, **more):
        self.who = who
        self.now = {"id": self.now["id"] + 1, "state": state, "step": "", "answer": "", "title": None, "choices": None, "phone": False, **more}
        return dict(self.now)

    def ask(self, text, who=None):
        """The first app: phone control is on, so start."""
        with self.lock:
            if self.now["state"] == "working":
                return None
            self.drop()
            self.fresh(who, "working", step="Starting", phone=True)
            return self.start(text, who, plain=True)

    def hear(self, text, who):
        """The newer app: answer what needs no phone, and hold the rest until phone control is on."""
        with self.lock:
            if self.now["state"] == "working":
                return None
            self.drop()
            ready = self.ready_for(who)
            yes = bool(YES.fullmatch(text))
            if not yes:
                self.waiting = None                         # yes, or gone with the next request
            if NO.fullmatch(text):
                return self.fresh(who, "done", answer="Okay, I didn't send it." if ready else "Okay.")
            if HELP.fullmatch(text):
                return self.fresh(who, "done", answer=CAN_DO, title="What I can do")
            if yes and not ready:
                return self.fresh(who, "failed", title="Nothing to send", answer="Nothing is waiting for your yes. Ask me again.")
            if not yes and (stuck := brains.trouble(who)):
                return self.fresh(who, "failed", title="Not yet", answer=stuck)
            job = self.fresh(who, "needs_phone", phone=True)
            # a yes needs no thinking; anything else gets a head start while phone control comes on
            self.held = {"id": job["id"], "text": text, "who": who, "at": time.time(), "proc": None if yes else self.launch(text, who, hold=True)}
            late = threading.Timer(HOLD_S, self.drop_late, [job["id"]])
            late.daemon = True
            late.start()
            return job

    def go(self, id, who):
        """Phone control is on: start what was held. Asking twice starts it once."""
        with self.lock:
            held = self.held
            if self.now["id"] == id and self.who == who and self.now["state"] == "working":
                return dict(self.now)
            if not held or held["id"] != id or held["who"] != who or time.time() - held["at"] > HOLD_S:
                return None
            self.held = None
            self.now.update(state="working", step="Getting ready")
            return self.start(held["text"], who, proc=held["proc"])

    def drop(self):
        """Forget the held request. The one thinking about it leaves without touching the phone."""
        held, self.held = self.held, None
        if held and held["proc"]:
            self.say("stop", held["proc"])
            sure = threading.Timer(30, held["proc"].kill)   # it leaves by itself; this is only in case it can't
            sure.daemon = True
            sure.start()

    def drop_late(self, id):
        with self.lock:
            if self.held and self.held["id"] == id:
                self.drop()

    def ready_for(self, who):
        w = self.waiting
        return w if w and w["who"] == who and time.time() - w["at"] < YES_S else None

    def launch(self, text, who, ready=None, hold=False):
        proc = subprocess.Popen(self.command(text, who, hold), cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, encoding="utf-8", creationflags=NO_WINDOW)
        self.say(json.dumps(ready), proc)
        return proc

    def start(self, text, who, plain=False, proc=None):
        self.stopping = False
        self.idle_since.pop(who, None)
        ready, self.waiting = self.ready_for(who), None     # one use
        yes = bool(YES.fullmatch(text))
        if proc and proc.poll() is None:                    # it has been thinking since /ask
            self.proc = proc
            self.say("go")
        else:
            self.proc = self.launch(None if yes else text, who, {"to": ready["to"], "words": ready["words"]} if yes and ready else None)
        seconds = 90 if yes else brains.limits(brains.choices(who)["brain"])[1]
        threading.Thread(target=self.follow, args=(self.proc, self.now, seconds + 90, plain, None if yes else text), daemon=True).start()
        return dict(self.now)

    def say(self, line, proc=None):
        """One line to agent.py while it works."""
        try:
            proc = proc or self.proc
            proc.stdin.write(line + "\n")
            proc.stdin.flush()
        except (OSError, ValueError, AttributeError):       # it has already ended
            pass

    def stop(self, who):
        """Stop was pressed. The app has switched phone control off itself; this ends the job at once and drops a held one."""
        with self.lock:
            if self.who != who:
                return
            self.drop()
            self.idle_since.pop(who, None)
            if self.now["state"] == "working":
                self.stopping = True
                self.say("stop")
            elif self.now["state"] == "needs_phone":
                self.now.update(state="stopped", answer="Nothing was done.")

    def wait(self, id, who, seconds=None):
        """Answer when this job is over and phone control is off again."""
        end = time.time() + (WAIT_S if seconds is None else seconds)
        mine = lambda: self.who == who and self.now["id"] == id and self.now["state"] == "working"
        if mine():
            self.say("waited")
        with self.over:
            while mine() and (left := end - time.time()) > 0:
                self.over.wait(min(left, 2))
        return self.seen_by(who)

    def follow(self, proc, job, limit, plain, text=None):
        """The job counts as working until agent.py has really ended. It switches control off last; if the next request
        could start before that, the old job would switch off the new one."""
        late = threading.Event()
        timer = threading.Timer(limit, lambda: (late.set(), proc.kill()))
        end = {"state": "failed", "answer": "It ended without an answer"}
        timer.start()
        for line in proc.stdout:
            try:
                event = json.loads(line)
                kind, says = event["kind"], event["text"]       # not "text": that is the request, remembered below
            except (ValueError, KeyError, TypeError):
                continue
            if kind == "step":
                job["step"] = says
            elif kind == "confirm" and event.get("to") and event.get("words"):
                self.waiting = {"who": self.who, "at": time.time(), "to": event["to"], "words": event["words"]}
                end = {"state": "done", "answer": says} if plain else {
                    "state": "asking", "title": "Send this text?", "answer": f'To {event["to"]}: "{event["words"]}"',
                    "choices": [{"title": "Send it", "ask": "Yes, send it"}, {"title": "Don't send", "ask": "Don't send it"}]}
            elif kind == "done":
                end = {"state": "done", "answer": says, "title": event.get("title")}
            elif kind == "stopped":
                end = {"state": "failed", "title": "I couldn't finish", "answer": says[:1].upper() + says[1:]}
        proc.wait()
        timer.cancel()
        try:
            proc.stdin.close()
        except OSError:                                     # a last word to it was still on its way
            pass
        if late.is_set():                                   # it was cut off before it could switch phone control off
            end = {"state": "failed", "title": "I couldn't finish", "answer": "It took too long, so I stopped."}
            try:
                self.turn_off(self.who)
            except Exception:
                pass
        if self.stopping and end["state"] == "failed":
            end = {"state": "stopped", "title": "Stopped", "answer": "You stopped it."}
        job.update({k: v for k, v in end.items() if k != "state"})
        if text and end["state"] == "done":
            try:
                brains.remember(self.who, text)
            except Exception:                               # a suggestion is never worth losing the answer for
                pass
        job["state"] = end["state"]
        with self.over:
            self.over.notify_all()

    def was_turned_on(self, who):
        self.idle_since[who] = time.time()

    def idle_check(self, turn_off):
        """Turned on by hand and then forgotten: switch it off after ten quiet minutes."""
        for who, since in list(self.idle_since.items()):
            if not (who == self.who and self.now["state"] == "working") and time.time() - since > IDLE_OFF_S:
                self.idle_since.pop(who, None)
                turn_off(who)


def turn_off_phone(who):
    subprocess.run([PYTHON, "-B", "-c", "import agent, sys\nagent.use_phone(sys.argv[1])\np = agent.Phone()\nif p.find(): p.off()", str(who)], cwd=ROOT / "pc",
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
                   creationflags=NO_WINDOW)


def number(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        return -1


def handler(jobs):
    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "Jarvis", ""

        def log_message(self, *_):
            pass

        def reply(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def body(self):
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= 4096:
                return {}
            try:
                got = json.loads(self.rfile.read(size))
            except ValueError:
                return {}
            return got if isinstance(got, dict) else {}

        def refused(self):
            self.who = allowed(self.headers.get("Authorization") or "")
            if self.who:
                return False
            time.sleep(0.5)
            self.reply(401, {"error": "not linked"})
            return True

        def do_GET(self):
            if self.refused():
                return
            place = urlsplit(self.path)
            if place.path == "/job":
                return self.reply(200, jobs.seen_by(self.who))
            if place.path == "/settings":
                return self.reply(200, brains.settings(self.who))
            if place.path == "/wait":
                try:
                    return self.reply(200, jobs.wait(number(parse_qs(place.query).get("id", [""])[0]), self.who))
                except OSError:
                    return                                  # the phone hung up first
            self.reply(404, {"error": "not found"})

        def do_POST(self):
            body = self.body()
            if self.path == "/link":
                key = redeem(str(body.get("code", "")))
                if not key:
                    time.sleep(0.5)
                return self.reply(200, {"key": key}) if key else self.reply(403, {"error": "that code is used or expired"})
            if self.refused():
                return
            if self.path == "/ask":
                text = " ".join(str(body.get("text", "")).split())
                if not 2 <= len(text) <= MAX_TEXT:
                    return self.reply(400, {"error": "length", "say": f"Say it in 2 to {MAX_TEXT} letters."})
                job = jobs.hear(text, self.who) if body.get("app") == "2" else jobs.ask(text, self.who)
                return self.reply(200, job) if job else self.reply(409, {"error": "still working on the last one"})
            if self.path == "/go":
                job = jobs.go(number(body.get("id")), self.who)
                return self.reply(200, job) if job else self.reply(410, {"error": "gone", "say": "That took too long to start. Ask me again."})
            if self.path == "/stop":
                jobs.stop(self.who)
                return self.reply(200, {})
            if self.path == "/settings":
                try:
                    return self.reply(200, brains.change(self.who, str(body.get("id", "")), body.get("value", "")))
                except brains.Refused as e:
                    return self.reply(400, {"error": "refused", "say": str(e)})
            if self.path == "/on":
                jobs.was_turned_on(self.who)
                return self.reply(200, {"off_after": IDLE_OFF_S})
            self.reply(404, {"error": "not found"})

    return Handler


def main():
    DATA.mkdir(exist_ok=True)
    jobs = Jobs()

    def tick():
        while True:
            time.sleep(30)
            try:
                jobs.idle_check(turn_off_phone)
            except Exception:
                pass
    threading.Thread(target=tick, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), handler(jobs)).serve_forever()


if __name__ == "__main__":
    main()
