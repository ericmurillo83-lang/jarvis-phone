"""Checks for skills.py with a made-up phone; --live also asks Apple's public music list.  python tests/test_skills.py"""
import pretend
import sys, types
import agent, skills
from skills import Ended, Hands, best_video, find_music, is_body, is_chip, is_person, send_text
from screens import from_source
skills.time = types.SimpleNamespace(sleep=lambda s: None)

row = "{to} , ‎(555) 555-0100, mobile, iMessage"
assert is_person(row.format(to="Cousin Alex"), "Cousin Alex") and is_chip("Cousin Alex , +15555550100", "cousin alex")
for other in ("Alex mom", "Alex's sister", "Cousin Alex mom", "Cousin Alex's sister", "Cousin Alex, Milo", "Cousin Alex & Milo"):
    assert not is_person(row.format(to=other), "Cousin Alex") and not is_chip(other + " , +15555550100", "Cousin Alex"), other
assert is_body("Message (I'm on my way (almost))", "I’m on my way (almost)") and not is_body("Message (Happy birthday x)", "Happy birthday")
assert from_source("Button, label: 'Alex's sister', id: 'a', {{0, 0}, {50, 50}}", 402, 874)[0]["label"] == "Alex's sister"


class Messages:
    """Enough of the new-message screen to try every way it can go wrong."""
    def __init__(self, contacts, chip=None, body=None, stuck=False, keys=False, drops=0):
        self.keys, self.drops, self.to_taps = keys, drops, 0
        self.contacts, self.chip, self.body, self.stuck = contacts, chip, body, stuck
        self.typed, self.picked, self.sent = "", None, 0
    def call(self, method, **p):
        if method == "open_url": self.body = self.body or skills.urllib.parse.unquote(p["url"].split("body=")[1])
        if method == "clear_text": self.typed = ""
        if method == "type": self.typed += p["text"][1:] if self.drops else p["text"]; self.drops = max(0, self.drops - 1)
        if method == "tap" and p["y"] < 200: self.to_taps += 1
        shown = [c for c in self.contacts if self.typed and self.typed.lower() in c.lower()]
        if method == "tap" and p["y"] > 520: self.sent += 1
        elif method == "tap" and p["y"] > 200 and shown: self.picked = shown[int((p["y"] - 200) // 60)]
        if method != "page_source": return {}
        if self.sent and not self.stuck: return {"bundle_id": skills.SMS, "source": "StaticText, label: 'x', {{0, 0}, {50, 50}}"}
        to = self.chip or f"{self.picked} , +15555550100" if self.picked else self.typed
        lines = [f"TextField, label: 'To:', id: 'To:', value: '{to}', {{{{30, 142}}, {{347, 54}}}}",
                 "Button, label: 'Add Contact', id: 'ComposeRecipientAddButton', {{341, 151}, {36, 36}}",
                 f"TextField, label: 'Message', id: 'messageBodyField', value: '{self.body}', {{{{79, 514}}, {{262, 43}}}}",
                 "Button, label: 'Send', id: 'sendButton', {{341, 521}, {38, 28}}"]
        if self.keys: lines += [f"Key, label: '{c}', {{{{{10 + i * 14}, 600}}, {{12, 40}}}}" for i, c in enumerate("qwertyuiopasdfghjklzxcv")]
        if self.picked: lines.append(f"Button, label: '{to}', {{{{54, 155}}, {{121, 26}}}}")
        else: lines += [f"Cell, label: '{row.format(to=c)}', {{{{0, {204 + 60 * i}}}, {{402, 56}}}}" for i, c in enumerate(shown)]
        return {"bundle_id": skills.SMS, "source": "\n".join(lines)}


def text(to, words, **kw):
    phone = Messages(**kw)
    hands = Hands(phone, types.SimpleNamespace(hit=types.SimpleNamespace(is_set=lambda: False)), 402, 874)
    try: return send_text(hands, to, words), phone.sent
    except Ended as e: return str(e), phone.sent


people = ["Alex mom", "Cousin Alex", "Alex's sister"]
assert text("Cousin Alex", "I'm on my way", contacts=people) == ("Sent to Cousin Alex: I'm on my way", 1)
assert text("Alex's sister", "Hi", contacts=people)[1] == 1
for kw in ({"contacts": ["Alex mom", "Alex's sister"]}, {"contacts": ["Cousin Alex"] * 2}, {"contacts": people, "chip": "Alex mom , +15555550100"},
           {"contacts": people, "chip": "Cousin Alex, Milo"}, {"contacts": people, "body": "something else"}):
    said, sent = text("Cousin Alex", "Happy birthday", **kw)
    assert sent == 0 and "sent nothing" in said, (kw, said)
for drops, taps in ((0, 0), (1, 1)):                     # straight in when the keyboard is up; a dropped letter is noticed and typed again
    phone = Messages(people, keys=True, drops=drops)
    hands = Hands(phone, types.SimpleNamespace(hit=types.SimpleNamespace(is_set=lambda: False)), 402, 874)
    assert send_text(hands, "Cousin Alex", "Happy birthday") == "Sent to Cousin Alex: Happy birthday" and (phone.sent, phone.to_taps) == (1, taps), (drops, phone.to_taps)
said, sent = text("Cousin Alex", "Happy birthday", contacts=people, stuck=True); assert sent == 1 and "Check your messages" in said

assert agent.parse('text "my cousin" "Happy birthday"') == [("text", ("my cousin", "Happy birthday"))] and agent.parse("text my cousin hi") == [("text", None)]
assert agent.contact("my cousin") == "Cousin Alex" and agent.contact("Alex") == "Cousin Alex" and agent.contact("Alex mom") == "Alex mom"
say = skills.said_exactly
for request, who, words, sent in [
        ("Text my cousin Happy birthday", "my cousin", "Happy birthday", "Happy birthday"), ("text my cousin Happy birthday.", "cousin", "Happy birthday.", "Happy birthday"),
        ("Tell my cousin I’m on my way", "cousin", "I'm on my way", "I'm on my way"), ("Text Alex's sister happy birthday!", "Alex's sister", "happy birthday!", "happy birthday!"),
        ("text mom look at this", "mom", "look at this", "look at this"), ("tell my cousin that I'll be late", "cousin", "that I'll be late", "I'll be late"),
        ("send Happy birthday to my cousin", "my cousin", "Happy birthday", "Happy birthday"), ("Hey Jarvis, please text my cousin: dinner at 7?", "my cousin", "dinner at 7?", "dinner at 7?"),
        ("Play Daft Punk then text my cousin Happy birthday", "my cousin", "Happy birthday", "Happy birthday"), ("text my cousin happy birthday", "cousin", "Happy birthday", "happy birthday")]:
    assert say(request, who, words) == sent, (request, say(request, who, words))
for request, who, words in [
        ("text my cousin", "my cousin", "Happy birthday"), ("text my cousin Happy birthday and miss you", "my cousin", "Happy birthday"), ("text my cousin something sweet", "cousin", "Happy birthday"),
        ("text Alex mom Happy birthday", "Alex", "mom Happy birthday"), ("text Alex mom Happy birthday", "Alex", "Happy birthday"), ("text my cousin's sister hi", "my cousin", "'s sister hi"),
        ("text my cousin's sister hi", "cousin", "hi"), ("text my mom and cousin hi", "cousin", "hi"), ("text my cousin and mom hi", "cousin", "and mom hi"), ("text Milo Happy birthday", "cousin", "Happy birthday"),
        ("don't text my cousin Happy birthday", "cousin", "Happy birthday"), ("at 8 text my cousin Happy birthday", "cousin", "Happy birthday"), ("text my cousin Happy birthday at 8", "cousin", "Happy birthday"),
        ("tell my cousin I love her", "cousin", "I love her"), ("tell my cousin to call me", "cousin", "call me"), ("text my cousin Happy birthday then play music", "cousin", "Happy birthday")]:
    assert say(request, who, words) is None, (request, who, words, say(request, who, words))
v = lambda t: {"kind": "Cell", "label": t, "id": "", "frame": (0, 0, 9, 9)}
ad, other, his = v("Sponsored - Peter McKinnon preset pack - play video"), v("Camera tips - 9 minutes - Someone - play video"), v("Desk - 17 minutes - Peter McKinnon, Verified - play video")
assert best_video([ad, other, his], "Peter McKinnon video") == (his, True) and best_video([ad, other], "Peter McKinnon")[0] is None
# seen once: the video's row was mostly behind YouTube's bottom bar, and the tap hit + (Upload video) instead
low, clear = {**his, "frame": (0, 765, 402, 109)}, {**his, "frame": (0, 300, 402, 320)}
assert skills.press_point(low, 874) is None and skills.press_point({**his, "frame": (0, 40, 402, 120)}, 874) is None
assert skills.press_point(clear, 874) == (201, 460) and skills.press_point({**his, "frame": (0, 560, 402, 314)}, 874)[1] < 700


class YouTube:
    """A results list that starts with the video under the bar; what a tap opens is up to the test."""
    def __init__(self, opens): self.opens, self.y, self.page, self.taps = opens, 765, "list", []
    def call(self, method, **p):
        if method == "page": self.y = 300
        if method == "tap": self.taps.append(p["y"]); self.page = self.opens
        if method != "page_source" or p.get("bundle_id"): return {}
        row = f"Cell, label: '{his['label']}', {{{{0, {self.y}}}, {{402, 320}}}}"
        shown = {"list": row, "video": "StaticText, label: 'Desk', {{0, 300}, {402, 40}}", "upload": "StaticText, label: 'Upload video', {{0, 60}, {402, 40}}"}[self.page]
        return {"bundle_id": skills.YT, "source": shown}


still = types.SimpleNamespace(hit=types.SimpleNamespace(is_set=lambda: False))
tube = YouTube("video"); assert skills.open_video(Hands(tube, still, 402, 874), "Peter McKinnon") == "Opened Desk" and tube.taps == [460]
shown = []; tube = YouTube("video"); tube.y = 2000                # further down than the first screen, and back from the Jarvis app
assert skills.open_video(Hands(tube, still, 402, 874), "Peter McKinnon", lambda: shown.append(1)) == "Opened Desk" and shown == [1] and tube.taps == [460]
for wrong in ("upload", "list"):
    try: skills.open_video(Hands(YouTube(wrong), still, 402, 874), "Peter McKinnon"); raise SystemExit("called a miss a success")
    except Ended as e: assert "couldn't see the video open" in str(e)
if "--live" in sys.argv:
    for want in ("Daft Punk", "Discovery by Daft Punk", "Get Lucky by Daft Punk", "some Daft Punk", "Bohemian Rhapsody", "the album Homework by Daft Punk", "zzqx nothing here"):
        try: print(want, "->", {k: v for k, v in find_music(want).items()})
        except Ended as e: print(want, "->", e)
print("all skill checks passed")

# when iOS will wake the app at the end, YouTube stays in front: Jarvis doesn't pop up before the video opens
import types
kept = {n: getattr(skills, n) for n in ("find_video", "is_open")}
skills.find_video = lambda h, want: ({"label": "Pasta Tonight? - 22 minutes"}, (1, 2)); skills.is_open = lambda es, t: True
for waits, want in ((True, 0), (False, 1)):
    shown = []
    h = types.SimpleNamespace(go=lambda *a: 0, call=lambda *a, **k: "", until=lambda *a, **k: 0, phone=types.SimpleNamespace(app_waits=waits, call=lambda *a, **k: ""))
    assert skills.open_video(h, "x", before_opening=lambda: shown.append(1)) == "Opened Pasta Tonight?" and len(shown) == want, (waits, shown)
for n, f in kept.items(): setattr(skills, n, f)
print("YouTube stays in front")
