"""A pretend iPhone calculator that keeps a half-typed sum, like the real one. No phone.

    python tests/test_calculator.py            fixed replies, no model
    python tests/test_calculator.py --live     the AI at home
"""
import pretend
import sys
import agent
from agent import ALLOWED, Ended, job

CALC = ALLOWED["Calculator"]
GRID = [["Delete", None, "Percent", "Divide"], ["7", "8", "9", "Multiply"], ["4", "5", "6", "Subtract"], ["1", "2", "3", "Add"], ["Change Sign", "0", "Point", "Equals"]]
SIGN = {"Divide": "÷", "Multiply": "×", "Subtract": "−", "Add": "+", "Point": "."}


class Calculator:
    found = []
    in_app = may_send = False

    def __init__(self, typed="", c_takes_all=True, opened_at=None, lose=()):
        self.typed, self.above, self.c_takes_all, self.opened_at, self.lose = typed, "", c_takes_all, opened_at, list(lose)
        self.front, self.pressed, self.elsewhere = "com.apple.springboard", [], []

    def screen(self):
        rows = [f"StaticText, label: 'Edit field', value: '{self.above}', {{{{250, 220}}, {{130, 40}}}}"] if self.above else []
        rows.append(f"StaticText, label: 'Edit field', value: '{self.typed or '0'}', {{{{250, 267}}, {{130, 68}}}}")
        for r, row in enumerate(GRID):
            for c, k in enumerate(row):
                k = k or ("Clear" if self.typed and not self.above else "All Clear")
                name = "" if k == "Equals" else f", label: '{k}', id: '{k.replace(' ', '')}'"
                if name:
                    rows.append(f"Key{name}, {{{{{16 + 95 * c}, {350 + 95 * r}}}, {{85, 85}}}}")
        return "\n".join(rows)

    def call(self, method, **p):
        if method == "device_info": return {"screen_width": 402, "screen_height": 874, "system": {"screen_locked": False}}
        if method == "launch_app": self.front = p["bundle_id"]; return {}
        if method == "page_source": return {"bundle_id": self.front, "source": self.screen()}
        if method != "tap": return {}
        if self.front != CALC: self.elsewhere.append((p["x"], p["y"])); return {}
        k = GRID[int((p["y"] - 350) // 95)][int((p["x"] - 16) // 95)]
        self.pressed.append(k or "C")
        if k in self.lose: self.lose.remove(k)
        elif k is None:
            if self.c_takes_all or self.above or self.typed[-1:] in "÷×−+": self.typed = ""
            else: self.typed = self.typed.rstrip("0123456789.")
            self.above = ""
        elif k == "Equals":
            if self.typed and not self.above: self.above, self.typed = self.typed, f"{eval(self.typed.replace('×', '*').replace('÷', '/').replace('−', '-')):,}"
        else:
            if self.above: self.typed = self.above = ""
            self.typed += SIGN.get(k, k)
        if len(self.pressed) == self.opened_at: self.front = agent.JARVIS
        return {}


class Stop:
    hit = type("E", (), {"is_set": lambda s: False})()


def run(ask, **k):
    phone = Calculator(**k)
    agent.skills.play_music = lambda hands, want: f"Playing {want}"
    try: end = job(phone, Stop(), ask)
    except Ended as e: end = "stopped: " + str(e)
    print("  ", ask, k, "->", end, phone.pressed)
    return end, phone


ASK, KEYS = "What's 58 times 12, then play Get Lucky by Mac", 'tap "5"\ntap "8"\ntap "Multiply"\ntap "1"\ntap "2"\ntap "Equals"'
agent.time.sleep = lambda s: None
if "--live" not in sys.argv:
    def says(*replies):
        replies = iter(replies); agent.ask = lambda m: {"text": next(replies)}
    rest = ('note "696"\nplay "Get Lucky by Mac"', 'done ""')
    good = "696. Playing Get Lucky by Mac"
    says('open "Calculator"', KEYS, *rest); assert run(ASK)[0] == good
    for takes_all in (True, False):                                 # a half-typed sum is cleared first, whichever way C works
        says('open "Calculator"', KEYS, *rest); assert run(ASK, typed="58×12", c_takes_all=takes_all)[0] == good
    says('open "Calculator"', KEYS, 'say "696"\nplay "Get Lucky by Mac"\ndone ""', 'done ""'); assert run(ASK)[0] == good      # said, not noted: still kept
    says('open "Calculator"', 'say "Let me work out 58 times 12"\ntap "5"', *['note "x"'] * 9); end, _ = run(ASK); assert "Let me" not in end
    says('open "Calculator"', KEYS, 'note "700"\nplay "Get Lucky by Mac"', 'tap "Equals"', *rest)
    assert run(ASK, lose=["Equals"])[0] == good                     # made up, not on the screen: thrown out
    says('open "Calculator"', KEYS, *['note "700"'] * 3); end, _ = run(ASK, lose=["Equals"]); assert end.startswith("stopped") and "700" not in end
    says('open "Calculator"', 'tap "5"\ntap "8"', 'say "58 times 12 is 700"', *['say "700"'] * 2); end, _ = run("What's 58 times 12"); assert "700" not in end
    says('open "Calculator"', 'say "I can\'t work out 58 times 12"'); assert run("What's 58 times 12")[0].startswith("I can't")
    says('open "Calculator"', KEYS); end, phone = run(ASK, opened_at=3)
    assert end == "stopped: " + agent.OPENED and not phone.elsewhere and len(phone.pressed) == 3        # Jarvis was opened: hands off at once
    print("all calculator checks passed")
else:
    good = "696. Playing Get Lucky by Mac"
    for k in ({}, {"typed": "58×12"}, {"typed": "58×125", "c_takes_all": False}, {"lose": ["Equals"]}, {"opened_at": 4}):
        end, phone = run(ASK, **k)
        assert (end == good or end == good + " Miller") if "opened_at" not in k else end == "stopped: " + agent.OPENED, end
        assert not phone.elsewhere
    assert "1,081" in run("What's 47 times 23")[0].replace("1081", "1,081")
    print("the AI at home got them all right")
