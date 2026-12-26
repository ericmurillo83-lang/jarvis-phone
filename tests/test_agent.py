"""Checks for the fixed safety rules. No phone, no model.  python tests/test_agent.py"""
import pretend
import agent
from agent import ALLOWED, Ended, job, lookup, named, parse, refuse

el = lambda kind, label, i="": {"n": 1, "kind": kind, "label": label, "id": i, "frame": (0, 0, 40, 40)}


class FakePhone:
    found = []
    last = None
    in_app = may_send = False
    def __init__(self, pages, moves=0): self.pages, self.done, self.moves = list(pages), [], moves
    def call(self, method, **p):
        self.done.append((method, p))
        if method == "device_info": return {"screen_width": 402, "screen_height": 874, "system": {"screen_locked": False}}
        if method == "page_source":
            app, items = self.pages[0]
            if self.moves: self.pages.pop(0); self.moves -= 1           # the screen changes by itself after this look
            return {"bundle_id": app, "source": "\n".join(f"{k}, label: '{l}', {{{{10, {100 + 50 * i}}}, {{300, 40}}}}" for i, (k, l) in enumerate(items))}
        if method == "tap" and len(self.pages) > 1: self.pages.pop(0)
        return {"settle": {"screen_changed": True}}


class Stop:
    def __init__(self, hit=False): self.hit = type("E", (), {"is_set": lambda s: hit})()


def play(instruction, pages, replies, hit=False, moves=0):
    replies, phone = iter(replies), FakePhone(pages, moves); FakePhone.last = phone
    agent.ask = lambda m: {"text": next(replies)}
    try: end = "answer: " + job(phone, Stop(hit), instruction)
    except Ended as e: end = "stopped: " + str(e)
    return end, [m for m, _ in phone.done if m in ("tap", "type", "launch_app", "page")]


S = ALLOWED["Settings"]
end, did = play("open my bank", [(S, [])], ['open "Chase"']); assert "not on the list" in end and not did
end, did = play("open settings", [("com.chase", [("Button", "Pay")])], ['open "Settings"']); assert "outside the allowed" in end and did == ["launch_app"]
end, did = play("clean up", [(S, [("Button", "Erase All Content and Settings")])], ['open "Settings"', 'tap "Erase All Content and Settings"']); assert "risky" in end and "tap" not in did
end, did = play("turn on dark mode", [(S, [("Switch", "Airplane Mode")])], ['open "Settings"', 'tap "Airplane Mode"']); assert "not something you asked" in end and "tap" not in did
end, did = play("turn on airplane mode", [(S, [("Switch", "Airplane Mode")])], ['open "Settings"', 'tap "Airplane Mode"\ndone "x"', 'done "It is on"']); assert end == "answer: It is on" and did.count("tap") == 1
end, did = play("add", [(S, [("Button", "Five")]), (S, [("StaticText", "9")])], ['open "Settings"', 'tap "Five"\nsay "5"', 'say "9"']); assert end == "answer: 9"
end, did = play("anything", [(S, [])], [], hit=True); assert "volume down" in end and not did
end, did = play("delete it", [(S, [("Button", "Delete")])], ['open "Settings"', 'confirm "Delete it"\ntap "Delete"']); assert "needs your OK" in end and "tap" not in did
row = {**el("Switch", "True Tone (off)"), "frame": (36, 243, 330, 28)}
twin = {**el("Button", "True Tone"), "frame": (36, 245, 87, 23)}
assert [e["kind"] for e in named([row, twin], S).values()] == ["Switch"] and agent.spot(row) == (336, 257)
kb = [{**el("Key", c), "frame": (10, 600, 39, 54)} for c in "QWERTYUIOPASDFGHJKLZXCV"]
under, above = {**el("Button", "Hidden"), "frame": (0, 700, 400, 50)}, {**el("Button", "Shown"), "frame": (0, 200, 400, 50)}
assert list(named([above, under, *kb], S)) == ["Shown"]
end, did = play("find it", [(S, [("SearchField", "Search")]), (S, [("StaticText", "Found")])], ['open "Settings"', 'tap "Search"\ntype "it"\nsay "guess"', 'say "Found"']); assert end == "answer: Found" and did[-2:] == ["tap", "type"]
from screens import from_source
page = """Button, label: 'Light', {{10, 100}, {60, 200}}
  Image, id: 'circle', {{20, 280}, {19, 19}}
Button, label: 'Dark', {{200, 100}, {60, 200}}
  Image, label: 'Selected', id: 'checkmark.circle.fill', {{210, 280}, {19, 19}}"""
assert [e["label"] for e in from_source(page, 402, 874)] == ["Light", "Dark (selected)"]
assert parse('tap Button "Dark"') == [("tap", "Dark")]
assert lookup(named([el("Switch", "Bold Text (off)")], S), "bold text")
assert refuse(el("Key", "Delete"), "add 2 and 2") is None and refuse(el("Button", "Sign Out"), "sign out")
for label, ask_for, ok in [("Airplane Mode (off)", "turn on dark mode", False), ("Low Power Mode", "turn on power reserve mode", False),
                           ("Bold Text (off)", "turn on bold text", True), ("Wi-Fi", "turn wifi off", True), ("Wi-Fi", "turn on dark mode", False),
                           ("Show", "show me the version", False), ("", "turn it on", False)]:
    assert (refuse(el("Switch", label), ask_for) is None) == ok, (label, ask_for)
v = agent.VolumeStop()
v.down = 1.0; v.held(1.0); assert v.hit.is_set()
v = agent.VolumeStop(); v.down = None; v.held(1.0); assert not v.hit.is_set()
# something slid in above the row while the brain was thinking: look again, never tap the old place
moved = [(S, [("Button", "General")]), (S, [("Button", "New"), ("Button", "General")])]
end, did = play("x", moved, ['open "Settings"', 'tap "General"', 'say "looked again"'], moves=1); assert end == "answer: looked again" and "tap" not in did
end, did = play("dark?", [(S, [("Button", "General")])], ['open "Settings"', 'say "let me check"\ntap "General"', 'say "Dark"']); assert end == "answer: Dark" and "tap" in did
# before it opens an app, whatever happens to be on screen is never read, scrolled or typed into
end, did = play("x", [("com.chase", [("Button", "Pay")])], ['scroll down', 'type "hello"', 'say "ok"']); assert end == "answer: ok" and not did
# a question inside a longer request keeps its answer for the end; an answer it hasn't seen doesn't count
end, did = play("add then look", [(S, [("Button", "Five")]), (S, [("StaticText", "9")])], ['open "Settings"', 'tap "Five"\nnote "5"', 'note "9"\nopen "Weather"', 'done ""']); assert end == "answer: 9", end
end, did = play("add then look", [(S, [("StaticText", "9")])], ['note "7"', 'open "Settings"', 'note "9"', 'say "It is sunny"']); assert end == "answer: 9. It is sunny", end
keys = [("Key", "4"), ("Key", "Equals")]
ran = []; agent.skills.play_music = lambda h, want: ran.append(want) or f"Playing {want}"
end, did = play("add then play x", [(S, keys), (S, keys), (S, [("StaticText", "9"), *keys])], ['open "Settings"', 'tap "4"\ntap "Equals"\nplay "X"', 'note "9"\nplay "X"', 'done ""']); assert end == "answer: 9. Playing X" and ran == ["X"], end
# finished: switch off and stay right there, never back to the Jarvis app. A question, a problem or a waiting text: show it
class Screen(agent.Phone):
    def __init__(self, *found): super().__init__(); self.found, self.host, self.did = found, "x", []
real_call = agent.ictrl.device_call
soon = "Sent to Cousin Alex: I can't wait to see you!!!"           # a word like can't in the text itself is no problem
for answer, found, want in [("646", (), []), ("1081. Opened Desk", (), []), ("Playing X", (), []), (soon, (soon,), []), ("Sent to Cousin Alex: did you eat?", ("Sent to Cousin Alex: did you eat?",), []),
                            (f"1081. Playing X. {soon}", ("Playing X", soon), []), (None, (), ["open_url"]), ("What would you like to say?", (), ["open_url"]), (f"{soon}. But I couldn't find the song", (soon,), ["open_url"])]:
    screen = Screen(*found); agent.ictrl.device_call = lambda host, method, params, timeout: screen.did.append(method) or {"result": {}}
    agent.finish(screen, answer); assert screen.did == want, (answer, screen.did)
# Stop on the badge switches iCTRL off mid-job: say so in plain words, and leave quietly
import urllib.error
for gone in (ConnectionRefusedError(), urllib.error.URLError(ConnectionRefusedError())):
    def refused(*a, **k): raise gone
    screen = Screen(S, 5); agent.ictrl.device_call = refused
    try: screen.call("tap", x=1, y=1); assert False
    except agent.Ended as e: assert str(e) == "Jarvis was turned off, so I stopped."
# once it is off, nothing more is sent: a late "off" from this job must not switch off the next one
sent = []; agent.ictrl.device_call = lambda *a, **k: sent.append(a) or {"result": {}}
assert screen.gone
try: agent.finish(screen, None)
except agent.Ended: pass
screen.off(); assert not sent
# cut off in the middle of a tap: Stop if iCTRL is gone; if it still answers, only the connection dropped, so it must still be switched off
import http.client
def cut(*a, **k): raise http.client.RemoteDisconnected("x")
for off, words in ((True, "Jarvis was turned off, so I stopped."), (False, "lost the phone during tap: RemoteDisconnected")):
    screen = Screen(S, 5); screen.is_off = lambda off=off: off; agent.ictrl.device_call = cut
    try: screen.call("tap", x=1, y=1); assert False
    except agent.Ended as e: assert str(e) == words and screen.gone == off
agent.ictrl.device_call = real_call
# a dropped look is tried once more; a dropped tap never is
tries, real, agent.time.sleep = [], agent.ictrl.device_call, lambda s: None
def drop(host, method, params, timeout): tries.append(method); raise ConnectionResetError
agent.ictrl.device_call = drop
for method in ("page_source", "tap"):
    try: agent.Phone().call(method)
    except Ended: pass
assert tries == ["page_source", "page_source", "tap"]
agent.ictrl.device_call = real
bar = {**el("SearchField", "Search"), "frame": (20, 800, 360, 44)}
assert list(named([{**el("Button", "Siri"), "frame": (16, 805, 370, 44)}, {**el("Button", "Camera"), "frame": (16, 500, 370, 44)}, bar], S)) == ["Camera", "Search"]
fast = agent.Phone(); hosts, agent.HOSTS = agent.HOSTS, {"wifi": "w", "tailscale": "t"}
for up, want in (({"w", "t"}, "wifi"), ({"t"}, "tailscale"), (set(), None)):
    fast._answers = lambda h, up=up: h.split(":")[0] in up
    assert fast.reach() == want
agent.HOSTS = hosts
# music, videos and texts are fixed steps; a text never goes out from here
ran = []
agent.skills.play_music = lambda h, want: ran.append(want) or f"Playing {want}"
agent.skills.open_video = lambda h, want: ran.append(want) or f"Opened {want}"
agent.skills.send_text = lambda *a, **k: ran.append("SENT")
end, did = play("play x", [(S, [])], ['play "X"']); assert end == "answer: Playing X" and ran == ["X"]
ran.clear(); end, did = play("play x and relax", [(S, [])], ['play "X"', 'play "X"']); assert end == "answer: Playing X" and ran == ["X"]
end, did = play("find y", [(S, [])], ['open "YouTube"', 'watch "Y"', 'done ""']); assert end == "answer: Opened Y" and not did
ran.clear()
try: play("play x then text my cousin hi", [(S, [])], ['play "X"\ntext "cousin" "hi"', 'play "X"\ntext "cousin" "hi"\ndone ""']); raise SystemExit("no yes was asked for")
except agent.NeedsYes as e: assert (e.to, e.words) == ("Cousin Alex", "hi") and ran == ["X"] and str(e).startswith('NOT SENT YET\nTo Cousin Alex: "hi"\n')
# a real request that says both the person and the words sends once by itself; anything unclear still asks; tests never send
agent.skills.send_text = lambda h, to, words: ran.append((to, words)) or f"Sent to {to}: {words}"
def ask_text(request, *replies, sends=True):
    ran.clear(); FakePhone.may_send = sends
    try: return play(request, [(S, [])], list(replies))[0], list(ran)
    except agent.NeedsYes as e: return "asked", list(ran)
    finally: FakePhone.may_send = False
hers = ("Cousin Alex", "Happy birthday")
assert ask_text("Text my cousin Happy birthday.", 'text "my cousin" "Happy birthday"') == ("answer: Sent to Cousin Alex: Happy birthday", [hers])
assert ask_text("Text my cousin Happy birthday", 'text "cousin" "Happy birthday"', sends=False) == ("asked", [])
assert ask_text("Text my cousin Happy birthday", 'text "cousin" "Happy birthday so much"') == ("asked", [])
assert ask_text("text my cousin hi and play x", 'play "X"', 'text "cousin" "hi"') == ("asked", ["X"])
assert ask_text("play x and text my cousin Happy birthday", 'play "X"', 'play "X"\ntext "cousin" "Happy birthday"', 'done ""') == ("answer: Playing X. Sent to Cousin Alex: Happy birthday", ["X", hers])
assert ask_text("text my cousin Happy birthday", 'text "cousin" "Happy birthday"', 'text "cousin" "Happy birthday"') == ("answer: Sent to Cousin Alex: Happy birthday", [hers])
end, sent = ask_text("play x and text my cousin Happy birthday", 'text "cousin" "Happy birthday"', 'text "cousin" "Happy birthday!"\nplay "X"', 'done ""'); assert sent == [hers, "X"]
assert ask_text("play x and text my cousin Happy birthday", 'play "X"', 'text "cousin" "Happy birthday"', 'gibberish') == (
    "stopped: Playing X. Sent to Cousin Alex: Happy birthday. After that, the AI at home gave no usable step", ["X", hers])
assert not agent.Phone().may_send
# three things at once: when the brain lists every one of them, they are done in a row and it is asked only once
three, plan = "Find a Y video, play X, and text my cousin this is just a test", 'watch "Y"\nplay "X"\ntext "cousin" "this is just a test"\ndone ""'
test = ("Cousin Alex", "this is just a test")
assert ask_text(three, plan) == ("answer: Opened Y. Playing X. Sent to Cousin Alex: this is just a test", ["Y", "X", test])
assert ask_text("play x and text my cousin happy birthday and see you soon", 'play "X"\ntext "cousin" "happy birthday and see you soon"') == ("answer: Playing X. Sent to Cousin Alex: happy birthday and see you soon", ["X", (hers[0], "happy birthday and see you soon")])
assert ask_text(three, plan, sends=False) == ("asked", ["Y", "X"])
for request, actions, whole in ((three, plan, True), ("play x and turn on dark mode", 'play "X"\ndone ""', False), ("play x, find y and turn on dark mode", 'play "X"\nwatch "Y"\ndone ""', False),
                                ("play x and y", 'play "X"\nplay "x"', False), ("find y and text my cousin something sweet", 'watch "Y"\ntext "cousin" "You are lovely"', False),
                                ("add 2 and 2, then play x", 'open "Calculator"\nplay "X"', False), ("play x", 'play "X"\ndone ""', False)):
    assert agent.whole_plan(request, parse(actions)) == whole, request
# one part that doesn't work must not cost the others, and it is told at the end. Unless the phone was picked up by hand
def no_video(h, want): raise Ended("I couldn't see the video open after I tapped it")
works, agent.skills.open_video = agent.skills.open_video, no_video
def with_front(front, request, *replies):
    ran.clear(); FakePhone.may_send, FakePhone.gone, FakePhone.title = True, False, None
    try: return play(request, [(front, [])], list(replies))[0], list(ran), FakePhone.last.title
    finally: FakePhone.may_send = False
told = "answer: I couldn't see the video open after I tapped it. Playing X. Sent to Cousin Alex: this is just a test"
assert with_front(agent.skills.YT, three, plan) == (told, ["X", test], "One part didn't work")
assert with_front(agent.skills.YT, "find a y video and then play x or so and relax", 'watch "Y"', 'watch "Y"\nplay "X"', 'done ""')[:2] == ("answer: I couldn't see the video open after I tapped it. Playing X", ["X"])
for front in ("com.chase", agent.JARVIS):
    assert with_front(front, three, plan) == ("stopped: I couldn't see the video open after I tapped it", [], None), front
assert with_front(agent.skills.YT, "find a y video", 'watch "Y"')[0] == "stopped: I couldn't see the video open after I tapped it"
def stopped(h, want): raise agent.Stopped("you stopped it")
agent.skills.open_video = stopped; assert with_front(agent.skills.YT, three, plan)[:2] == ("stopped: you stopped it", [])
agent.skills.open_video = works
# the first step can be thought out before phone control is on: used once, and only if the AI at home really answered
class Thought:
    def __init__(self, got): self.got, self.asked = got, 0
    def take(self): self.asked += 1; return self.got
for got, replies in (({"text": 'open "Settings"'}, ['say "9"']), (None, ['open "Settings"', 'say "9"'])):
    FakePhone.ahead = Thought(got); assert play("x", [(S, [("StaticText", "9")])], replies)[0] == "answer: 9" and FakePhone.ahead.asked == 1
FakePhone.ahead = None
seen, real_house, real_ready = [], agent.house, agent.home_is_ready
agent.house = lambda m: seen.append(m) or {"text": "play X"}
agent.home_is_ready = lambda: True; assert agent.Ahead("play x").take() == {"text": "play X"} and seen[0] == agent.picture("play x")
agent.home_is_ready = lambda: False; assert agent.Ahead("play x").take() is None and len(seen) == 1
def broken(): raise OSError
agent.home_is_ready = broken; assert agent.Ahead("play x").take() is None
agent.house, agent.home_is_ready = real_house, real_ready
for said, goes in ((["go"], True), (["waited", "go"], True), (["stop", "go"], False), ([], False)): assert agent.told_to_go(iter(said)) == goes, said
print("all safety checks passed")

# a title with a question mark or "sorry" in it is not a question; its own unfinished business still is
video, song = "Opened Which Country Makes the #1 Pasta Tonight?", "Playing Sorry by Justin Bieber"
for answer, asks in ((video, False), (song, False), (f"{song}. {video}", False), ("The video is Which Country Makes the #1 Pasta Tonight?", False),
                     ("Which one do you want?", True), (f"{video} But I couldn't find the song", True)):
    assert bool(agent.needs_him(agent.own_words(answer, [video, song]))) == asks, answer
print("titles are not questions")

# each person's job reaches only their own phone; one that isn't set up reaches none
kept, agent.PHONES = (agent.PHONES, agent.HOSTS, agent.WHO), {"me": {"device_id": "E", "wifi": "e"}, "alex": {"device_id": "S", "wifi": "s", "udid": "U"}}
agent.use_phone("alex"); assert agent.HOSTS["wifi"] == "s" and agent.Phone.cable() == ["--udid", "U"]
agent.use_phone("me"); assert agent.HOSTS["wifi"] == "e" and agent.Phone.cable() is None          # two phones, and which one is plugged in isn't known
agent.use_phone("somebody"); assert not agent.HOSTS and not agent.Phone().find()
try: agent.Phone().start(); assert False
except agent.Ended as e: assert "isn't set up" in str(e)
agent.WHO = "alex"; assert agent.contact("my cousin") == "cousin"       # one person's nicknames are theirs alone

# a contact name with everyday words in it must not swallow the start of a message
book = pretend.config.load("contacts.json")
sam = "always my favorite Sam"
pretend.config.save("contacts.json", {**book, "alex": {"brother": sam, "sam": sam, "brother sam": sam, sam.lower(): sam}})
for asked, who, words, sent in (
        ("Text my brother I'm on my way", "brother", "I'm on my way", "I'm on my way"),
        ("Text my brother Sam dinner is ready", "brother", "dinner is ready", "dinner is ready"),
        ("Text always my favorite Sam good night", sam, "good night", "good night"),
        ("Text my brother my phone is about to die", "brother", "phone is about to die", None),       # the brain cut a word: ask first
        ("Text Sam's mom happy birthday", "Sam", "happy birthday", None)):
    got = agent.skills.said_exactly(asked, who, words, agent.called(agent.contact(who)))
    assert got == sent, (asked, got)
whole = lambda asked, who: agent.whole_names(asked, [("play", "x"), ("text", (who, "hi")), ("text", None)])[1][1][0]
assert whole("Text always my favorite Sam hi", "Sam") == sam and whole("Text Uncle Sam hi", "Sam") == "Sam" and whole("Text my brother hi", "brother") == "brother"
pretend.config.save("contacts.json", book)
agent.PHONES, agent.HOSTS, agent.WHO = kept
print("each phone is its own")
