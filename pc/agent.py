"""Let the AI at home, or the paid AI its owner picked, do one job on an iPhone.

    python pc/agent.py "What iOS version am I on?" [--keep-on]

Fixed in code, whatever the model says:
- It can only open and touch the apps in ALLOWED. Anything else in front ends the job.
- Music, YouTube, texting and email are fixed steps in skills.py. An email is never sent, only left open for its owner.
  A text waits for a yes. If the owner chose "Just send" in the app, one goes out by itself only when the request plainly
  says both the person and the words (skills.said_exactly) and the phone shows exactly that contact and those words.
- A risky button, or a switch the request did not name, is never pressed; the job stops.
- Holding volume-down for about a second, or Stop in the app, ends the job and turns phone control off.
- Phone control is turned off when the job ends.
Screens go only to the AI at home, unless Claude or ChatGPT was picked in the app (brains.py). Email goes only to the AI at
home, always. No screenshots; no screen text is saved.
"""
import argparse, importlib.util, json, os, re, socket, subprocess, sys, threading, time, types, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pc"))
sys.stdout.reconfigure(encoding="utf-8")
if not hasattr(os, "uname"):
    os.uname = lambda: types.SimpleNamespace(nodename=os.environ.get("COMPUTERNAME", "PC"), sysname="Windows")

import httpx
import config, home_ai
from screens import center, from_source
import brains, skills
from skills import Ended, Stopped

PMD = [sys.executable, "-m", "pymobiledevice3"]
ENV = {**os.environ, "NO_COLOR": "1", "PYTHONIOENCODING": "utf-8"}
RUNNER = config.get("runner")
PHONES = config.load("phones.json")        # whose phone is where: {"me": {...}}
HOSTS = PHONES.get("me", {})             # the phone this job is for: the owner's when run by hand, else use_phone()
HOME, JARVIS = "com.apple.springboard", config.get("app")
ALLOWED = {"Settings": "com.apple.Preferences", "Calculator": "com.apple.calculator",
           "Clock": "com.apple.mobiletimer", "Weather": "com.apple.weather"}
FIXED = {"youtube": 'watch "<what to find>"', "music": 'play "<artist, album or song>"', "apple music": 'play "<artist, album or song>"',
         "messages": 'text "<who>" "<words>"', "mail": 'email "unread"', "email": 'email "unread"'}
RISKY = re.compile(r"\b(send|resend|post|repost|reply|publish|submit|pay|buy|purchase|subscribe|donate|checkout|transfer|"
                   r"confirm|place order|order now|delete|remove|erase|trash|reset|sign out|log out|shut down|restart|"
                   r"update now|install|call|emergency|sos|passcode|password|passwords|forget|unpair|turn off find)\b", re.I)
GENERIC = {"mode", "on", "off", "turn", "switch", "use", "show", "allow", "enable", "enabled", "disable", "set", "the", "my",
           "a", "an", "and", "or", "to", "for", "in", "of", "with", "when", "is", "it"}
LOOKS = {"page_source", "device_info", "find_element"}      # only reading, so safe to try again after a dropped connection
HOLD_S = 0.9
BRAIN, WHO, JOB = "home", "", {}          # who thinks, for whom, and what this job has cost so far
OPENED = "Jarvis was opened, so I stopped."

spec = importlib.util.spec_from_file_location("ictrl_rpc", ROOT / "pc/vendor/ictrl_rpc.py")
ictrl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ictrl)


EVENTS = False          # --events: one JSON line per step, for hands_server.py


def tell(kind, text, **more):
    if EVENTS:
        print(json.dumps({"kind": kind, "text": text, **more}), flush=True)


class NeedsYes(Exception):
    """A text is ready; nothing has been sent. the owner has to answer yes first."""

    def __init__(self, to, words):
        self.to, self.words = to, words
        super().__init__(f'NOT SENT YET\nTo {to}: "{words}"\nTo send it, type yes in the box above and tap the arrow.')


def use_phone(who):
    """This job is for who's phone and no other. Not set up means no phone at all, never somebody else's."""
    global HOSTS
    HOSTS = PHONES.get(who, {})


def contact(who):
    """The exact contact name for what the owner of this phone calls someone, from data/contacts.json: {"me": {"mom": "Mary Smith"}}."""
    try:
        book = json.loads((config.DATA / "contacts.json").read_text("utf-8"))
    except (OSError, ValueError):
        book = {}
    book = book.get(WHO or "me", {})                      # everybody has their own "wife" and "mom"
    key = re.sub(r"^my\s+", "", " ".join(who.split()), flags=re.I)
    return book.get(key.lower(), key)


def called(to):
    """What the owner of this phone calls that contact, so "my husband Sam" is one person. The contact's full name is only used
    when there are no nicknames: it can hold everyday words ("my", "forever") that could just as well start the message."""
    try:
        book = json.loads((config.DATA / "contacts.json").read_text("utf-8")).get(WHO or "me", {})
    except (OSError, ValueError):
        book = {}
    return " ".join(k for k, name in book.items() if name == to and k != to.lower()) or to


def whole_names(instruction, actions):
    """The brain likes to shorten a long contact name. If the request has the full name, that is who it is for."""
    try:
        book = json.loads((config.DATA / "contacts.json").read_text("utf-8")).get(WHO or "me", {})
    except (OSError, ValueError):
        return actions
    parts = lambda name: {t for t, *_ in skills.cut_up(name)}
    asked = " ".join(t for t, *_ in skills.cut_up(instruction))
    full = lambda who: next((n for n in set(book.values()) if parts(who) <= parts(n) and f' {" ".join(t for t, *_ in skills.cut_up(n))} ' in f" {asked} "), who)
    return [(v, (full(a[0]), a[1])) if v == "text" and a else (v, a) for v, a in actions]


class Phone:
    def __init__(self):
        self.host, self.fwd, self.route = None, None, None
        self.may_send = False       # only a real request may send a text; tests stop and ask
        self.in_app = False         # asked from the Jarvis app, which wants to hear before a video takes over the screen
        self.gone = False           # iCTRL is off: nothing more to do or to switch off (each try would take 2.6 s)
        self.found = []             # what it played or opened: a song or video title is never a question
        self.title = None           # the answer is something to read in the Jarvis app, under this heading
        self.ahead = None           # the first step, if the AI at home could already think about it

    def _answers(self, host):
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(f"http://{host}/whoami", timeout=4) as r:
                return json.loads(r.read()).get("device_id") == HOSTS.get("device_id")
        except (OSError, ValueError):
            return False

    def reach(self):
        """Knock on Wi-Fi and Tailscale at the same time, so being away from home costs nothing. Wi-Fi wins if both answer."""
        got, done = {}, {r: threading.Event() for r in ("wifi", "tailscale")}

        def knock(route):
            got[route] = bool(HOSTS.get(route)) and self._answers(HOSTS[route] + ":8200")
            done[route].set()
        for route in done:
            threading.Thread(target=knock, args=(route,), daemon=True).start()
        done["wifi"].wait(1.5)
        if got.get("wifi"):
            return "wifi"
        done["tailscale"].wait(6)
        if got.get("tailscale"):
            return "tailscale"
        done["wifi"].wait(6)
        return "wifi" if got.get("wifi") else None

    @staticmethod
    def cable():
        """How to pick this phone on the cable; None if it could be somebody else's that is plugged in."""
        return ["--udid", HOSTS["udid"]] if HOSTS.get("udid") else [] if len(PHONES) == 1 else None

    def find(self):
        if not HOSTS:
            return False
        route = self.reach() or self.reach()                # twice: the first knock may only wake its Wi-Fi
        if route:
            self.host, self.route = HOSTS[route] + ":8200", route
            return True
        if (cable := self.cable()) is None:
            return False
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.fwd = subprocess.Popen(PMD + ["usbmux", "forward", *cable, str(port), "8200"], stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, env=ENV)
        for _ in range(8):
            time.sleep(0.6)
            if self._answers(f"127.0.0.1:{port}"):
                self.host, self.route = f"127.0.0.1:{port}", "cable"
                return True
        self.fwd.terminate()
        self.fwd = None
        return False

    def start(self):
        """Find iCTRL, or open it over the cable. Unplugged, the Jarvis app on the phone turns it on instead."""
        if not HOSTS:
            raise Ended("this phone isn't set up with your PC yet")
        if self.find():
            return
        if (cable := self.cable()) is None:
            raise Ended("I can't reach the phone. Open Jarvis on it and tap Turn on.")
        try:
            r = subprocess.run(PMD + ["developer", "dvt", "launch", *cable, RUNNER], capture_output=True, timeout=60, env=ENV)
        except subprocess.TimeoutExpired:
            r = None
        if r and r.returncode == 0:
            for _ in range(8):
                time.sleep(1.5)
                if self.find():
                    return
        raise Ended("I can't reach the phone. Open Jarvis on it and tap Turn on.")

    def badge(self, word):
        """Tell the Jarvis app on the phone what to show. It checks for itself whether iCTRL is on."""
        try:
            if "failed" not in self.call("open_url", url=f"jarvis-phone://{word}"):
                return True
            time.sleep(1)                       # a first launch can be slow and still work: look at what is in front
            return self.call("page_source", visible_only=True, max_children=5).get("bundle_id") == JARVIS
        except Ended:
            return False

    def is_off(self):
        """The phone answers but iCTRL doesn't. A phone that can't be reached is not the same thing."""
        host, _, port = (self.host or "").partition(":")
        try:
            socket.create_connection((host, int(port or 0)), 6).close()
        except ConnectionRefusedError:
            return True
        except OSError:
            pass
        return False

    def call(self, method, **params):
        if self.gone:
            raise Ended("Jarvis was turned off, so I stopped.")
        try:
            try:
                r = ictrl.device_call(self.host, method, params, timeout=30)
            except OSError:
                if method not in LOOKS:                     # it may have happened already: never tap or type twice
                    raise
                time.sleep(1.5)
                r = ictrl.device_call(self.host, method, params, timeout=30)
        except SystemExit as e:
            raise Ended(f"the phone refused {method}: {str(e)[:160]}")
        except OSError as e:
            why = getattr(e, "reason", e)
            if isinstance(why, ConnectionResetError):       # cut off in the middle of this: Stop, or only a bad connection?
                time.sleep(0.5)
            if isinstance(why, ConnectionRefusedError) or (isinstance(why, ConnectionResetError) and self.is_off()):
                self.gone = True
                raise Ended("Jarvis was turned off, so I stopped.")
            raise Ended(f"lost the phone during {method}: {type(e).__name__}")
        if "error" in r:
            return {"failed": r["error"].get("message", "")[:200]}
        return r.get("result", {})

    def off(self):
        try:
            self.call("config", stop_server=True)
        except Ended:
            pass
        if self.fwd:
            self.fwd.terminate()


class VolumeStop(threading.Thread):
    """Watch the phone's log for a held volume-down button."""

    def __init__(self):
        super().__init__(daemon=True)
        self.hit, self.ready, self.proc, self.down = threading.Event(), threading.Event(), None, None
        self.why = "you held volume down, so I stopped"

    def run(self):
        for via in (Phone.cable(), ["--mobdev2-host", HOSTS.get("wifi", "")]):     # this phone's button, not another one's on the cable
            if via is None or (via and not via[1]):
                continue
            self.proc = subprocess.Popen(PMD + ["syslog", "live", "-pn", "backboardd"] + via, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", env=ENV)
            for line in self.proc.stdout:
                self.ready.set()
                if "VolumeDecrement" in line and "downEvent:" in line:
                    if "downEvent:1" in line:
                        self.down = time.monotonic()
                        threading.Timer(HOLD_S, self.held, [self.down]).start()
                    else:
                        self.down = None
            self.ready.clear()

    def held(self, since):
        if self.down == since:
            self.hit.set()

    def close(self):
        if self.proc:
            self.proc.terminate()


house = home_ai.ask


def ask(messages):
    """The next step, from whichever AI was picked."""
    return house(messages) if BRAIN == "home" else brains.ask(WHO, BRAIN, messages, JOB)


NOTHING_YET = ["(nothing listed on the Home Screen; use open)"]


def picture(instruction, history=(), front="Home Screen", listed=NOTHING_YET):
    """What the brain gets to see before it picks the next step."""
    return [{"role": "system", "content": (ROOT / "pc/prompt.txt").read_text("utf-8")}, {"role": "user", "content": "\n".join(
        [f"Instruction: {instruction}", "Steps already taken:" if history else "Steps already taken: none", *history,
         f"Apps you may open: {', '.join(ALLOWED)}", f"App now: {front}", "On the screen, top to bottom:", *listed])}]


def home_is_ready():
    return config.get("model") in (home_ai.models() or [])


class Ahead(threading.Thread):
    """The first step, worked out while phone control is still coming on. The first picture never shows the phone, so it can't
    be out of date. Only for the AI at home: a paid one would cost money for a request that may still be dropped."""

    def __init__(self, instruction):
        super().__init__(daemon=True)
        self.instruction, self.got = instruction, None
        self.start()

    def run(self):
        try:
            if home_is_ready():
                self.got = house(picture(self.instruction))
        except Exception:                                   # then it is simply asked again, and any trouble is told there
            pass

    def take(self):
        self.join()
        return self.got if self.got and self.got.get("text") else None


def sum_up(how, words):
    """The email in plain words. Always the AI at home, whoever does the rest."""
    got = house([{"role": "system", "content": how}, {"role": "user", "content": words}], room=600)
    if not got.get("text", "").strip():
        raise Ended(f"the AI on your PC couldn't sum up the email ({got.get('error', 'no answer')})")
    return re.sub(r"\*\*|^#+ ", "", got["text"], flags=re.M)


def parse(text):
    out = []
    for raw in text.splitlines():
        m = re.match(r'\s*(tap|type|scroll|open|back|confirm|say|done|play|watch|text|email|draft|note)\b:?\s*(.*?)\s*$', raw.strip("`*- "), re.I)
        if m:
            verb, arg = m[1].lower(), m[2]
            if verb == "tap":
                arg = re.sub(r'^[A-Z][A-Za-z]+\s+(?=")', "", arg)
            if verb == "text":
                two = re.fullmatch(r'"([^"]+)"[\s,:]+"(.+)"', arg)
                out.append((verb, (two[1].strip(), two[2].strip()) if two else None))
                continue
            if verb == "draft":
                three = re.fullmatch(r'"([^"]*)"[\s,:]+"([^"]*)"[\s,:]+"(.+)"', arg)
                out.append((verb, tuple(g.strip() for g in three.groups()) if three else None))
                continue
            q = re.search(r'"(.*)"', arg)
            out.append((verb, q[1] if q else arg.strip()))
    return out


def named(elements, app):
    keys = [e for e in elements if e["label"] == "unlabelled key"]
    if app == ALLOWED["Calculator"] and keys:
        max(keys, key=lambda e: center(e)[1] * 10 + center(e)[0])["label"] = "Equals"
    # A switch row also lists its own title as a plain button. Keep only the switch, so its rule can't be sidestepped.
    rows = [e["frame"] for e in elements if e["kind"] in ("Switch", "Toggle")]
    inside = lambda e, f: f[0] <= center(e)[0] <= f[0] + f[2] and f[1] <= center(e)[1] <= f[1] + f[3]
    elements = [e for e in elements if e["kind"] in ("Switch", "Toggle") or not any(inside(e, f) for f in rows)]
    letters = [e for e in elements if e["kind"] == "Key" and re.fullmatch(r"[A-Za-z]", e["label"])]
    if len(letters) >= 20:                              # typing keyboard: hide it and whatever it covers
        top = min(e["frame"][1] for e in letters)
        elements = [e for e in elements if center(e)[1] < top]
    bars = [e for e in elements if e["kind"] == "SearchField" and e["frame"][1] > 600]
    elements = [e for e in elements if e in bars or not any(inside(e, b["frame"]) for b in bars)]   # hidden behind a floating search bar
    names, seen = {}, {}
    for e in elements:
        name = e["label"] or e["id"]
        if any(name == (o["label"] or o["id"]) and inside(e, o["frame"]) for o in names.values()):
            continue                                    # the same row listed twice
        seen[name] = seen.get(name, 0) + 1
        names[name if seen[name] == 1 else f"{name} #{seen[name]}"] = e
    return names


def lookup(names, want):
    low = {k.lower(): e for k, e in names.items()}
    w = want.lower()
    near = [e for k, e in low.items() if k.startswith(w + " (") or k.startswith(w + ", ")]
    return low.get(w) or (near[0] if len(near) == 1 else None)


def meaning(text):
    """The words that say which switch it is, without its state or filler words."""
    text = re.sub(r"\((?:on|off)\)", " ", text.lower()).replace("wi-fi", "wifi")
    return set(re.findall(r"[a-z0-9]+", text)) - GENERIC


def spot(e):
    """Where to press: the toggle itself sits at the right end of a switch row."""
    x, y = center(e)
    if e["kind"] in ("Switch", "Toggle") and e["frame"][2] > 100:
        x = e["frame"][0] + e["frame"][2] - 30
    return x, y


def single(instruction):
    return not re.search(r"\b(and|then|also|after)\b|[,;&]", instruction, re.I)


def whole_plan(instruction, actions):
    """Only songs, videos and texts were asked for, and the brain listed every one: do them in a row, without asking it in between."""
    steps = [(v, str(a).lower()) for v, a in actions if v != "done"]
    if len(steps) < 2 or len(set(steps)) != len(steps) or not {v for v, _ in steps} <= {"play", "watch", "text"}:
        return False
    rest = instruction
    for verb, arg in actions:                               # an "and" inside the message is not another thing to do
        if verb == "text":
            words = arg and skills.said_exactly(instruction, *arg, called(contact(arg[0])))
            if not words:
                return False
            rest = rest.replace(words, " it ")
    return len([p for p in re.split(r"[,;&]|\b(?:and|then|also|after that)\b", rest, flags=re.I) if p.strip(" .!?")]) == len(steps)


def taken_over(phone, unopened):
    """Something is in front that this job didn't open: the phone is being used by hand. A song that isn't on Apple's list fails
    before anything is opened, so then the Jarvis app is still there."""
    front = phone.call("page_source", visible_only=True, max_children=5).get("bundle_id")
    return front not in (skills.YT, skills.MUSIC, skills.SMS, HOME) and not (unopened and front == JARVIS)


def still_there(phone, app, name, e, width, height):
    """The brain takes seconds to answer. Is the same thing still in the same place just before the tap?"""
    page = phone.call("page_source", visible_only=True, max_children=50)
    if page.get("bundle_id") != app or "source" not in page:
        return False
    now = lookup(named(from_source(page["source"], width, height), app), name)
    return bool(now) and now["kind"] == e["kind"] and all(abs(a - b) <= 6 for a, b in zip(center(now), center(e)))


def still_in(phone, app):
    """Is this app still in front? Keys are pressed by position, so they must never land in something the owner just opened."""
    for _ in range(4):
        now = phone.call("page_source", visible_only=True, max_children=5).get("bundle_id")
        if now == app:
            return True
        if now == JARVIS:
            raise Ended(OPENED)
        time.sleep(0.7)
    return False


def clear_sum(phone, names, width, height):
    """The calculator keeps a half-typed sum, even after it is closed. New keys would be added to the end of it.

    The key between Delete and Percent says All Clear when nothing is half typed.
    """
    for turn in range(4):
        left, right = lookup(names, "Delete"), lookup(names, "Percent")
        key = left and right and next((e for e in names.values() if e["kind"] == "Key" and abs(center(e)[1] - center(left)[1]) < 10
                                       and center(left)[0] < center(e)[0] < center(right)[0]), None)
        if not key or "AllClear" in (key["id"], key["label"].replace(" ", "")):
            return bool(turn)
        if turn == 3 or not still_in(phone, ALLOWED["Calculator"]):
            break
        for _ in range(2):                                  # C may only take off the last number; the second press takes the rest
            phone.call("tap", x=center(key)[0], y=center(key)[1], settle=False)
        page = phone.call("page_source", visible_only=True, max_children=50)
        names = named(from_source(page.get("source", ""), width, height), page.get("bundle_id"))
    raise Ended("the calculator had a half-typed sum I couldn't clear, so I stopped")


numbers = lambda text: set(re.findall(r"\d+(?:[.:]\d+)*", re.sub(r"(?<=\d)[,\u202f\u00a0](?=\d{3}(?!\d))", "", text)))


def refuse(e, instruction):
    """Why this may not be tapped without the owner's OK, or None."""
    label = e["label"] or e["id"]
    if e["kind"] != "Key" and len(label.split()) <= 8 and RISKY.search(label):
        return f'"{label}" is a risky button'
    want = meaning(label)
    if e["kind"] in ("Switch", "Toggle") and not (want and want <= meaning(instruction)):
        return f'the switch "{label}" is not something you asked about'
    return None


def job(phone, stop, instruction):
    did = {}
    try:
        return steps(phone, stop, instruction, did)
    except Ended as e:
        if did:                     # never lose the news that a text went out
            raise type(e)(". ".join(did.values()) + f". After that, {e}")
        raise


def steps(phone, stop, instruction, did):
    history, still, began = [], 0, time.time()
    most_steps, most_seconds = brains.limits(BRAIN)
    thinker = "the AI at home" if BRAIN == "home" else brains.PAID[BRAIN][0]

    def check():
        if stop.hit.is_set():
            raise Ended(getattr(stop, "why", "you held volume down, so I stopped"))
        if time.time() - began > most_seconds:
            raise Ended("it was taking too long, so I stopped")

    info = phone.call("device_info")
    if info.get("system", {}).get("screen_locked"):
        raise Ended("the phone is locked. Unlock it and try again")
    width, height = info["screen_width"], info["screen_height"]
    hands, texted = skills.Hands(phone, stop, width, height), set()
    fresh = True                            # no key pressed yet since the app was opened
    app, front = HOME, "Home Screen"        # until it opens an app itself, whatever is on screen is not read or touched
    for step in range(1, most_steps + 1):
        check()
        names, lines = {}, NOTHING_YET
        if app != HOME:
            page = phone.call("page_source", visible_only=True, max_children=50)
            app = page.get("bundle_id") or app
            if app == JARVIS:
                raise Ended(OPENED)
            if app not in ALLOWED.values() and app != HOME:
                raise Ended(f"an app outside the allowed list came up ({app}), so I stopped")
            if "source" in page and app != HOME:
                names = named(from_source(page["source"], width, height), app)
                lines = [f'{e["kind"]} "{n}"' for n, e in names.items()]
            front = next((k for k, v in ALLOWED.items() if v == app), "Home Screen")
        check()
        t = time.time()
        ahead = phone.ahead.take() if step == 1 and getattr(phone, "ahead", None) else None
        got = ahead or ask(picture(instruction, history, front, lines))
        if "error" in got:
            raise Ended(f"{thinker} didn't answer ({got['error']})" if BRAIN == "home" else got["error"])
        actions = whole_names(instruction, parse(got["text"]))
        print(f"step {step} [{front}, {len(names)} items, brain {time.time() - t:.1f}s]: "
              + " | ".join(v if v in ("text", "draft") else f"{v} {a}".strip() for v, a in actions), flush=True) if not EVENTS else None
        if not actions:
            raise Ended(f"{thinker} gave no usable step")
        acted = changed = noted = False
        planned = whole_plan(instruction, actions)
        for i, (verb, arg) in enumerate(actions):
            check()
            if app == HOME and verb in ("tap", "type", "scroll", "back"):
                history.append(f"- no app is open yet, so {verb} did nothing. Use open first")
                break
            if verb == "confirm":
                raise Ended(f"this needs your OK first: {arg}")
            if planned and verb == "done":
                break
            if acted and not planned and verb in ("open", "play", "watch", "text", "email", "draft"):
                break                                       # look at what the taps did before leaving this app
            if verb in ("note", "say") and not acted:       # it has made up answers it couldn't see yet (58 x 12 = "700")
                shown = numbers(" ".join([*(n for n, e in names.items() if e["kind"] != "Key"), *did.values()]))
                made_up = {n for n in numbers(arg) - shown if not ("." in n and any(s.startswith(n) for s in shown))}
                if made_up != numbers(arg) or needs_him(arg):       # it may repeat the request's own numbers next to what it saw, or to say it can't
                    made_up -= numbers(instruction)
                if made_up:
                    noted = True
                    history.append(f'- "{arg}" was not accepted: {", ".join(sorted(made_up))} is not on the screen. '
                                   + ('The calculator shows no result yet. The next step is tap "Equals"' if app == ALLOWED["Calculator"] else 'Only answer with what the screen shows'))
                    break
            if verb == "say" and not acted and app != HOME and numbers(arg) - numbers(instruction) and any(
                    v not in ("say", "done") for v, _ in actions[i + 1:]):
                verb = "note"                               # an answer from the screen, and it goes straight on to the next part
            if verb == "note":                              # part of a longer request answered; keep it for the end
                if not acted and arg and ("note", arg.lower()) not in did and app != HOME:
                    did["note", arg.lower()] = arg
                    history.append(f"- finished: found the answer, {arg}")
                    changed = noted = True
                continue
            if verb == "say" and any(v not in ("say", "done") for v, _ in actions[i + 1:]):
                continue                                    # thinking out loud, with more to do
            if verb in ("say", "done"):
                if not acted:
                    if verb == "say":
                        return ". ".join([v for v in did.values() if v.lower() not in arg.lower()] + [arg])
                    return ". ".join(did.values()) or arg or "Done"
                break                                   # it hasn't seen the result yet; look first
            if verb in ("play", "watch", "email") and (verb, arg.lower()) in did or verb == "draft" and (verb, arg) in did:
                continue                                    # it likes to list finished parts again; go on to the next
            if verb == "text" and arg and contact(arg[0]).lower() in texted:
                continue                                    # and never a second text to the same person
            acted = True
            if verb == "text":
                if not arg or len(arg[1]) > 280:
                    raise Ended("I need to know who to text and what to say")
                to = contact(arg[0])
                words = skills.said_exactly(instruction, *arg, called(to))
                if not (phone.may_send and words):
                    raise NeedsYes(to, arg[1])
                texted.add(to.lower())
                tell("step", f"Texting {to}")
                did[verb, to.lower()] = result = skills.send_text(hands, to, words)
                phone.found.append(result)
                if single(instruction) or skills.nothing_else(instruction, *arg, called(to)):
                    return result
                history.append(f"- finished: {result}")
                app, front, changed = HOME, "Home Screen", True
                if planned:
                    continue
                break
            if verb in ("email", "draft"):
                if not arg:
                    raise Ended("I need to know what the email should say")
                if verb == "email":
                    new = bool(re.fullmatch(r"(?:(?:my|all|the|new|unread|latest|recent)\s*)*(?:e-?mails?|inbox|mail)?", arg.strip(), re.I))
                    tell("step", "Reading your email" if new else f"Looking for {arg}")
                    result = skills.check_mail(hands, sum_up) if new else skills.read_mail(hands, arg, sum_up)
                    phone.title = "Your email"              # reading it out is the point, so the Jarvis app comes up with it
                    did[verb, arg.lower()] = result
                    history.append("- finished: read the email. The user will see what it says at the end")   # a paid AI never sees it
                else:
                    tell("step", "Writing your email")
                    did[verb, arg] = result = skills.write_mail(hands, *arg)
                    history.append("- finished: the email is written and left open for the user to send")
                if single(instruction) or verb == "draft":  # an open draft has to stay in front, so it always comes last
                    return ". ".join(did.values()) if verb == "draft" else result
                app, front, changed = HOME, "Home Screen", True
                break
            if verb in ("play", "watch"):
                tell("step", f"Finding {arg}")
                try:
                    result = skills.play_music(hands, arg) if verb == "play" else skills.open_video(hands, arg)
                    phone.found.append(result)
                    history.append(f"- finished: {result}")
                except Stopped:
                    raise
                except Ended as e:                          # the other things can still be done, and this one is told at the end
                    if single(instruction) or phone.gone or taken_over(phone, verb == "play" and not did):
                        raise
                    result, phone.title = str(e)[:1].upper() + str(e)[1:], "One part didn't work"
                    history.append(f'- {verb} "{arg}" did not work. Leave it and go on with the next part')
                did[verb, arg.lower()] = result
                if single(instruction):
                    return result                           # one thing was asked and it is done; no need to ask the brain
                app, front, changed = HOME, "Home Screen", True
                if planned:
                    continue
                break
            if verb == "open" and (use := FIXED.get(arg.lower())):
                history.append(f"- {arg} can't be opened with open. Use: {use}")
                break
            if verb == "open":
                bundle = next((b for k, b in ALLOWED.items() if k.lower() == arg.lower()), None)
                if not bundle:
                    raise Ended(f"{arg} is not on the list of apps I may open")
                phone.call("terminate_app", bundle_id=bundle)       # always start from its first screen
                tell("step", f"Opening {arg}")
                r, app, changed, fresh = phone.call("launch_app", bundle_id=bundle), bundle, True, True
                history.append(f"- opened {arg}")
                break
            if verb == "tap":
                e = lookup(names, arg)
                if not e:
                    history.append(f'- "{arg}" is not on the screen')
                    break
                if why := refuse(e, instruction):
                    raise Ended(f"I didn't press it: {why}")
                if e["kind"] == "Key":
                    if fresh and app == ALLOWED["Calculator"]:
                        clear_sum(phone, names, width, height)
                    fresh = False
                    if not still_in(phone, app):
                        history.append(f'- something else came to the front, so "{arg}" was not tapped')
                        break
                x, y = spot(e)
                if e["kind"] != "Key" and not still_there(phone, app, arg, e, width, height):
                    history.append(f'- the screen moved before "{arg}" was tapped, so it was not tapped')
                    break
                if e["kind"] != "Key":
                    tell("step", f"Tapping {arg}")
                r = phone.call("tap", x=x, y=y, settle=e["kind"] != "Key")
                moved = e["kind"] == "Key" or r.get("settle", {}).get("screen_changed", True)
                history.append(f'- tapped "{arg}"' + (f" but it failed: {r['failed']}" if "failed" in r else
                                                      "" if moved else ", but nothing changed. Try something else"))
                changed |= moved
                if e["kind"] != "Key" and not (moved and actions[i + 1:] and actions[i + 1][0] == "type"):
                    break
                continue
            if verb == "scroll":
                tell("step", "Looking further " + ("up" if "up" in arg.lower() else "down"))
                r = phone.call("page", direction="up" if "up" in arg.lower() else "down")
                changed = r.get("moved", True)
                history.append(f"- scrolled {arg}" + ("" if changed else ", but that is the end of the list"))
            elif verb == "back":
                e = next((e for e in names.values() if e["id"] == "BackButton"), None)
                r = phone.call("tap", x=center(e)[0], y=center(e)[1]) if e else {}
                changed = bool(e)
                history.append("- went back" if e else "- there is no way back from here")
            elif verb == "type":
                phone.call("type", text=arg, clear=True)
                changed = True
                history.append(f'- typed "{arg}"')
            break
        if planned or not acted and did and not noted:
            return ". ".join(did.values())
        still = 0 if changed else still + 1
        if still >= 3:
            raise Ended("nothing was changing on the screen, so I stopped")
    raise Ended("it took too many steps, so I stopped")


def own_words(answer, found):
    """The answer without the titles and texts in it: "Opened Which Country Makes the #1 Pasta Tonight?" asks nothing, and
    "Sent to Alex: I can't wait to see you" is no problem."""
    for result in found:
        for title in (result, result.partition(" ")[2]):
            answer = answer.replace(title, "") if title else answer
    return answer


def needs_him(answer):
    """It ended with a question or a problem, not with something finished."""
    return bool(re.search(r"\?\s*$|\b(can['’]?t|cannot|couldn['’]?t|could not|unable|not sure|unsure|didn['’]?t|nothing is waiting|sorry)\b", answer, re.I))


def finish(phone, answer):
    """How a job leaves the screen. The rule: finished means switch off and stay right there, never back to the app.

    The Jarvis app only comes up when it has to tell something: answer is None when it stopped or waits for a yes, and
    otherwise it is a question, a problem, or something to read, like the email. It clears its own badge: iOS holds its
    request to the PC (/wait) and wakes it, off screen, when the job ends.
    """
    if answer is None or phone.title or needs_him(own_words(answer, getattr(phone, "found", ()))):
        if not phone.badge("done"):
            phone.call("home")


def send_ready(phone, stop, ready):
    if not ready:
        return "Nothing is waiting for your yes. Ask me again."
    info = phone.call("device_info")
    if info.get("system", {}).get("screen_locked"):
        raise Ended("the phone is locked, so I sent nothing")
    tell("step", f"Texting {ready['to']}")
    result = skills.send_text(skills.Hands(phone, stop, info["screen_width"], info["screen_height"]), ready["to"], ready["words"])
    phone.found.append(result)
    return result


def lines():
    """What hands_server.py says, line by line. Read straight from the pipe: Python can't close down while a thread holds sys.stdin."""
    rest = b""
    while got := os.read(0, 4096):
        *ready, rest = (rest + got).split(b"\n")
        yield from (r.decode("utf-8", "replace").strip() for r in ready)


def listen(said, phone, stop):
    for line in said:
        if line == "stop":
            stop.why = "you stopped it"
            stop.hit.set()


def told_to_go(said):
    """Wait until phone control is on. False if the request was dropped, or if hands_server.py is gone."""
    return next((line == "go" for line in said if line in ("go", "stop")), False)


def main():
    global EVENTS, BRAIN, WHO
    ap = argparse.ArgumentParser()
    ap.add_argument("instruction", nargs="?", default="")
    ap.add_argument("--send-ready", action="store_true", help="the owner said yes: send the text given as JSON on stdin")
    ap.add_argument("--keep-on", action="store_true", help="leave iCTRL running afterwards")
    ap.add_argument("--from-app", action="store_true", help="asked from the Jarvis app, which shows the answer")
    ap.add_argument("--hold", action="store_true", help="think about the first step, but leave the phone alone until a line on stdin says go")
    ap.add_argument("--events", action="store_true", help="print one JSON line per step")
    ap.add_argument("--who", default="me", help="whose choices and keys to use")
    ap.add_argument("--brain", default="home", choices=["home", *brains.PAID])
    a = ap.parse_args()
    EVENTS, BRAIN, WHO = a.events, a.brain, a.who
    use_phone(WHO)
    if not a.instruction and not a.send_ready:
        ap.error("say what to do")
    said = lines()                                          # from the app: its first line is the text waiting for a yes, or null
    ready_text = json.loads(next(said, "") or "null") if a.from_app or a.send_ready else None
    ahead = None
    if a.hold:
        ahead = Ahead(a.instruction) if BRAIN == "home" else None
        if not told_to_go(said):
            if ahead:
                ahead.join(15)
            return
    phone, stop, began, ok = Phone(), VolumeStop(), time.time(), False
    phone.in_app, phone.may_send = a.from_app, brains.choices(WHO)["texts"] == "send"
    phone.ahead = ahead
    answer = None
    if a.from_app:
        threading.Thread(target=listen, args=(said, phone, stop), daemon=True).start()
    try:
        phone.start()
        stop.start()
        if BRAIN == "home" and not a.send_ready and not home_is_ready():    # with the phone in hand, so that it is still switched off
            raise Ended("the AI on your PC isn't ready. Check that Ollama is running")
        # the button watch gets ready while the brain thinks about its first step (Wi-Fi or cable only)
        ready = stop.ready.wait(0.1 if a.from_app or phone.route == "tailscale" else 12)
        if not EVENTS:
            print(f"connected over {phone.route}; volume-down stop {'ready' if ready else 'NOT available'}", flush=True)
        if not a.from_app:
            phone.badge("working")
        answer = send_ready(phone, stop, ready_text) if a.send_ready else job(phone, stop, a.instruction)
        tell("done", answer, title=phone.title) if EVENTS else print("ANSWER:", answer)
        ok = True
    except NeedsYes as e:
        print(json.dumps({"kind": "confirm", "text": str(e), "to": e.to, "words": e.words}), flush=True) if EVENTS else print("NEEDS YES:", e)
        ok = True
    except Ended as e:
        tell("stopped", str(e)) if EVENTS else print("STOPPED:", e)
    except httpx.HTTPError:
        tell("stopped", "The PC's AI model isn't ready right now")
    finally:
        if phone.host:
            try:
                phone.call("home") if a.keep_on else finish(phone, answer)
            except Ended:
                pass
        if a.keep_on and not stop.hit.is_set():
            if phone.fwd:
                phone.fwd.terminate()
        else:
            phone.off()
        stop.close()
        if not EVENTS:
            print(f"({time.time() - began:.0f}s)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
