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
# iOS fills in whoever's conversation was open last: the right person needs no typing, anybody else is never sent to
class Filled(Messages):
    """The To box already has a name; the words turn up a moment later."""
    def __init__(self, who, late=0, extra=""): super().__init__(people); self.who, self.late, self.extra, self.steps = who, late, extra, []
    def call(self, method, **p):
        self.steps.append(method)
        if method == "clear_text": self.who = None
        if self.who is None: return super().call(method, **p)
        if method == "open_url": self.words = self.body = skills.urllib.parse.unquote(p["url"].split("body=")[1])
        if method == "tap" and p["y"] > 520: self.sent += 1
        if method != "page_source": return {}
        if self.sent: return {"bundle_id": skills.SMS, "source": "StaticText, label: 'x', {{0, 0}, {50, 50}}"}
        self.late -= 1
        return {"bundle_id": skills.SMS, "source": "\n".join([
            f"TextField, label: 'To:', id: 'To:', value: '{self.who}{self.extra}', {{{{30, 142}}, {{347, 54}}}}", f"Button, label: '{self.who}', {{{{54, 155}}, {{121, 26}}}}",
            *([f"Button, label: '{self.extra[2:]}', {{{{180, 155}}, {{121, 26}}}}"] if self.extra else []),
            f"TextField, label: 'iMessage', id: 'messageBodyField', value: '{self.words if self.late < 0 else ''}', {{{{79, 514}}, {{262, 43}}}}", "Button, label: 'Send', id: 'sendButton', {{341, 521}, {38, 28}}"])}
for who, late, extra, typed in (("Cousin Alex", 0, "", False), ("Cousin Alex , +15555550100", 3, "", False), ("Alex mom", 0, "", True), ("Cousin Alex", 0, ", Loki", True)):
    phone = Filled(who, late, extra)
    done = send_text(Hands(phone, types.SimpleNamespace(hit=types.SimpleNamespace(is_set=lambda: False)), 402, 874), "Cousin Alex", "Happy birthday")
    assert done == "Sent to Cousin Alex: Happy birthday" and phone.sent == 1 and ("type" in phone.steps) == typed, (who, extra, phone.steps)
phone = Filled("Cousin Alex", 99)
try: send_text(Hands(phone, types.SimpleNamespace(hit=types.SimpleNamespace(is_set=lambda: False)), 402, 874), "Cousin Alex", "Happy birthday"); raise SystemExit("sent without its words")
except Ended as e: assert "sent nothing" in str(e) and not phone.sent
said, sent = text("Cousin Alex", "Happy birthday", contacts=people, stuck=True); assert sent == 1 and "Check your messages" in said

assert agent.parse('text "my cousin" "Happy birthday"') == [("text", ("my cousin", "Happy birthday"))] and agent.parse("text my cousin hi") == [("text", None)]
assert agent.contact("my cousin") == "Cousin Alex" and agent.contact("Alex") == "Cousin Alex" and agent.contact("Alex mom") == "Alex mom"
say = skills.said_exactly
for request, who, words, sent in [
        ("Text my cousin Happy birthday", "my cousin", "Happy birthday", "Happy birthday"), ("text my cousin Happy birthday.", "cousin", "Happy birthday.", "Happy birthday"),
        ("Tell my cousin I’m on my way", "cousin", "I'm on my way", "I'm on my way"), ("Text Alex's sister happy birthday!", "Alex's sister", "happy birthday!", "happy birthday!"),
        ("text mom look at this", "mom", "look at this", "look at this"), ("tell my cousin that I'll be late", "cousin", "that I'll be late", "I'll be late"),
        ("send Happy birthday to my cousin", "my cousin", "Happy birthday", "Happy birthday"), ("Hey Jarvis, please text my cousin: dinner at 7?", "my cousin", "dinner at 7?", "dinner at 7?"),
        ("Play Daft Punk then text my cousin Happy birthday", "my cousin", "Happy birthday", "Happy birthday"), ("text my cousin happy birthday", "cousin", "Happy birthday", "happy birthday"),
        # the many ways people really say it: everything here goes by itself, if the owner allows that
        ("Can you text my wife and tell her I love you and can’t wait to see you it feels like it’s been forever!!!....", "my wife",
         "I love you and can't wait to see you it feels like it's been forever!!!", "I love you and can't wait to see you it feels like it's been forever!!!...."),
        ("Text my wife and let her know I'm on my way ❤️", "wife", "I'm on my way", "I'm on my way ❤️"), ("let my wife know that dinner is ready", "my wife", "Dinner is ready.", "dinner is ready"),
        ("send my wife a text saying I miss you...", "wife", "I miss you", "I miss you..."), ("shoot my wife a quick text and say happy birthday baby", "my wife", "Happy birthday, baby!", "happy birthday baby"),
        ("send a message to my wife: did you eat?", "wife", "Did you eat?", "did you eat?"), ('text my wife "running late."', "wife", "running late", "running late"),
        ("text my wife back sounds good", "wife", "sounds good", "sounds good"), ("text my wife that looks great", "wife", "that looks great", "that looks great"),
        ("tell my wife Milo finished his homework", "wife", "Milo finished his homework", "Milo finished his homework"), ("text my wife: work is crazy today", "wife", "work is crazy today", "work is crazy today"),
        ("text my wife I love you then play Mac Miller", "wife", "I love you", "I love you"), ("text my wife I'm gonna eat then watch a movie", "wife", "I'm gonna eat then watch a movie", "I'm gonna eat then watch a movie"),
        ("text my wife I'm home, and then find a Guga Foods video", "wife", "I'm home", "I'm home"), ("text my wife hi and text my mom merry Christmas", "wife", "hi", "hi"),
        ("text my wife hi and text my mom merry Christmas", "mom", "Merry Christmas", "merry Christmas"), ("text my wife it's $20", "wife", "it's $20", "it's $20"),
        # said about her, turned around to her
        ("tell my wife I love her", "wife", "I love you", "I love you"), ("text my wife and tell her I love her so much", "wife", "I love you so much", "I love you so much"),
        ("tell my wife to call me", "wife", "Call me", "call me"), ("text my wife and tell her not to forget the drive", "wife", "Don't forget the drive", "don't forget the drive"),
        ("tell my wife not to forget the drive lol", "wife", "not to forget the drive lol", "don't forget the drive lol"),
        ("ask my wife to grab the mail", "wife", "Can you grab the mail?", "Can you grab the mail?"), ("text my wife and ask her to call me", "wife", "call me", "call me"),
        ("can you tell Alex I said merry Christmas", "Alex", "merry Christmas", "merry Christmas"), ("tell my wife hi for me", "wife", "hi", "hi"),
        ("text my wife something came up so I'll be late", "wife", "something came up so I'll be late", "something came up so I'll be late"), ("text my wife the kids are asleep", "wife", "the kids are asleep", "the kids are asleep"),
        ("ask my wife if she wants pizza", "wife", "Do you want pizza?", "Do you want pizza?"), ("text my wife and ask her if she can pick up milk", "wife", "Can you pick up milk?", "Can you pick up milk?"),
        ("text my wife and ask if she's coming home", "wife", "Are you coming home?", "Are you coming home?"), ("tell my wife she's beautiful", "wife", "You're beautiful", "You're beautiful"), ("text my wife ❤️❤️", "wife", "❤️❤️", "❤️❤️")]:
    assert say(request, who, words) == sent, (request, say(request, who, words))
for request, who, words in [
        ("text my cousin", "my cousin", "Happy birthday"), ("text my cousin Happy birthday and miss you", "my cousin", "Happy birthday"), ("text my cousin something sweet", "cousin", "Happy birthday"),
        ("text Alex mom Happy birthday", "Alex", "mom Happy birthday"), ("text Alex mom Happy birthday", "Alex", "Happy birthday"), ("text my cousin's sister hi", "my cousin", "'s sister hi"),
        ("text my cousin's sister hi", "cousin", "hi"), ("text my mom and cousin hi", "cousin", "hi"), ("text my cousin and mom hi", "cousin", "and mom hi"), ("text Milo Happy birthday", "cousin", "Happy birthday"),
        ("don't text my cousin Happy birthday", "cousin", "Happy birthday"), ("at 8 text my cousin Happy birthday", "cousin", "Happy birthday"), ("text my cousin Happy birthday at 8", "cousin", "Happy birthday"),
        ("tell my cousin I love her", "cousin", "I love her"), ("text my cousin I'm going out to eat and play games", "cousin", "I'm going out to eat"),
        # the AI got it wrong, added something, left something out or swapped who is who
        ("tell my wife she forgot the drive", "wife", "I forgot the drive"), ("tell my wife dinner is at 7 not 8", "wife", "dinner is at 8"), ("tell my wife I love her", "wife", "I love you so much"),
        ("tell my wife not to come", "wife", "Come"), ("ask my wife if mom called", "wife", "mom called"), ("text my wife I'll be there at 7", "wife", "I'll be there at 9"),
        ("text my wife it's $20", "wife", "it's €20"), ("text my wife and tell mom hi", "wife", "hi"), ("text my wife and mom I love you", "wife", "I love you"), ("text my wife and tell Milo I love you", "wife", "I love you"),
        ("read my email then text my wife what it says", "wife", "The bank says hello"), ("don't tell my wife I love her", "wife", "I love you"), ("when I get home text my wife hi", "wife", "hi"),
        ("tell my wife Alex hi", "wife", "hi"), ("text my wife the name of that song", "wife", "Self Care"), ("let my wife sleep", "wife", "sleep"), ("text my wife something sweet", "wife", "something sweet"), ("text my wife a funny joke", "wife", "a funny joke"), ("send my wife the link", "wife", "the link"),
        ("ask my wife to grab the mail", "wife", "Can you grab the kids?"), ("text my wife what it says", "wife", "what it says")]:
    assert say(request, who, words) is None, (request, who, words, say(request, who, words))
# typed in a hurry: the words still go out exactly as they were typed
hurried = [("Text me wife this is a test text", "wife", "this is a test text"), ("send my wife a text sayin goodnight", "wife", "goodnight"), ("text my wife Alexa and ask if she needs anything", "Alexa", "do you need anything?"), ("teext my wife hi", "wife", "hi"), ("text my wfie I love you", "wife", "I love you"), ("txt wife omw", "wife", "omw"), ("Text wife this is a test", "wife", "this is a test"),
           ("text my wife an tell her Im almost there", "wife", "I'm almost there"), ("text my wife adn tell her I lvoe you", "wife", "I love you"), ("Text my wife Alexa I love you", "wife", "I love you"), ("text Allexa hi babe", "Alexa", "hi babe"),
           ("text alexe hi babe", "Alexa", "hi babe"), ("send a text to wife this is a test", "wife", "this is a test"), ("send my wife a message that says I miss you", "wife", "I miss you"), ("Hey can you please text my wife and just tell her thank you", "wife", "thank you"),
           ("Text my wife I will be their soon", "wife", "I will be there soon"), ("text my wife we need milk eggs bread cheese and butter", "wife", "we need milk, eggs, bread, cheese and butter"), ("can u text my wife im outside", "wife", "im outside"),
           ("text my wife I'm gonna head out in like 5 min k", "wife", "I'm gonna head out in like 5 min k"), ("text my wife can you call me", "wife", "can you call me"), ("text my wife let me know when you're home", "wife", "let me know when you're home"),
           ("text my wife say hi to the kids", "wife", "say hi to the kids"), ("Text my wife. I love you.", "wife", "I love you."), ("Text my wife, are you up?", "wife", "are you up?"), ("tell my wife i said i love her", "wife", "I love you"), ("message alexa happy new year!!! 🎉🎉", "alexa", "happy new year!!!")]
careful = [("Should I text my wife I love you", "wife", "I love you"), ("remind me to text my wife happy birthday", "wife", "happy birthday"), ("text my wifes sister hi", "wife", "hi"), ("text Alexas mom hi", "Alexa", "hi"), ("text my wife happy birthday my beautiful amazing lovely wife tomorrow", "wife", "happy birthday my beautiful amazing lovely wife"),
           ("text my wife I can go", "wife", "I can't go to it"), ("tell my wife she can't come", "wife", "You can come"), ("tell my wife she owes me 20", "wife", "You owe me 200"), ("call my wife and mom hi", "wife", "hi"), ("text my life coach hi", "wife", "hi"),
           ("what did my wife text me", "wife", "me"), ("read the text my wife sent me", "wife", "sent me"), ("text Milo my wife is home", "wife", "is home"), ("text Milo my wife says hi", "wife", "hi"), ("text my mom my wife loves you", "wife", "loves you"), ("text my wife", "wife", "my wife"), ("text", "wife", "text")]
names = {"wife": "Wife Alexa", "alexa": "Wife Alexa"}
for request, who, words in hurried:
    assert say(request, who, words, names.get(who.lower(), who)), request
assert say("Text me wife this is a test text", "wife", "this is a test text") == "this is a test text" and say("text my wfie I lvoe you", "wife", "I love you") == "I lvoe you"
for request, who, words in careful:
    assert say(request, who, words, names.get(who.lower(), who)) is None, (request, say(request, who, words, names.get(who.lower(), who)))
only = skills.nothing_else
assert only("Can you text my wife and tell her I love you!!!", "wife", "I love you") and only("tell my wife hi please", "my wife", "hi") and only("Hey Jarvis, text my wife hi", "wife", "hi")
assert not only("play Mac Miller then text my wife hi", "wife", "hi") and not only("text my wife hi then play Mac Miller", "wife", "hi") and not only("text my wife something sweet", "wife", "I love you")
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
        shown = {"list": row, "video": "StaticText, label: 'Desk', {{0, 300}, {402, 40}}", "upload": "StaticText, label: 'Upload video', {{0, 60}, {402, 40}}",
                 "ad": "Button, label: 'Visit advertiser', {{270, 60}, {110, 40}}\nStaticText, label: 'Kalshi', {{0, 300}, {402, 40}}", "panel": "StaticText, label: 'Sponsored', {{0, 260}, {90, 20}}\nButton, label: 'Install', {{200, 380}, {180, 40}}",
                 "ads in the list": row + "\nStaticText, label: 'Sponsored', {{0, 60}, {90, 20}}\nButton, label: 'Learn more', {{200, 80}, {180, 40}}"}[self.page]
        return {"bundle_id": skills.YT, "source": shown}


still = types.SimpleNamespace(hit=types.SimpleNamespace(is_set=lambda: False))
tube = YouTube("video"); assert skills.open_video(Hands(tube, still, 402, 874), "Peter McKinnon") == "Opened Desk" and tube.taps == [460]
tube = YouTube("video"); tube.y = 2000                            # further down than the first screen
assert skills.open_video(Hands(tube, still, 402, 874), "Peter McKinnon") == "Opened Desk" and tube.taps == [460]
for covered in ("ad", "panel"):                          # an ad's own panel can cover the title of a video that is playing
    assert skills.open_video(Hands(YouTube(covered), still, 402, 874), "Peter McKinnon") == "Opened Desk", covered
for wrong in ("upload", "list", "ads in the list"):
    try: skills.open_video(Hands(YouTube(wrong), still, 402, 874), "Peter McKinnon"); raise SystemExit("called a miss a success")
    except Ended as e: assert "couldn't see the video open" in str(e)
if "--live" in sys.argv:
    for want in ("Daft Punk", "Discovery by Daft Punk", "Get Lucky by Daft Punk", "some Daft Punk", "Bohemian Rhapsody", "the album Homework by Daft Punk", "zzqx nothing here"):
        try: print(want, "->", {k: v for k, v in find_music(want).items()})
        except Ended as e: print(want, "->", e)
print("all skill checks passed")
