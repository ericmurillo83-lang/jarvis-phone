"""Checks for hands_server.py. No phone, no model.  python tests/test_server.py"""
import pretend
import json, sys, tempfile, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
import hands_server as h

tmp = Path(tempfile.mkdtemp()); h.KEYS, h.CODE = tmp / "keys.json", tmp / "code.json"
h.brains.DATA = tmp; vault = {}; h.brains.key = lambda who, b: vault.get((who, b)); h.brains.set_key = lambda who, b, v: vault.update({(who, b): v}) if v else vault.pop((who, b), None)
fake = "import json,sys,time\nprint(json.dumps({'kind':'step','text':'Opening Settings'}),flush=True)\nprint('noise',flush=True)\ntime.sleep(1)\nprint(json.dumps({'kind':'done','text':sys.argv[1]}),flush=True)"
jobs = h.Jobs(lambda text, who, hold: [sys.executable, "-c", fake if text != "crash" else "raise SystemExit(1)", text])
srv = ThreadingHTTPServer(("127.0.0.1", 0), h.handler(jobs)); threading.Thread(target=srv.serve_forever, daemon=True).start()


def go(path, body=None, key=None):
    r = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}{path}", data=json.dumps(body).encode() if body is not None else None)
    if key: r.add_header("Authorization", "Bearer " + key)
    try:
        with urllib.request.urlopen(r, timeout=10) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read())


def until(right, seconds=20):
    """Wait for the job to look right, however slow this PC is."""
    end = time.time() + seconds
    while not right(now := go("/job", key=key)[1]) and time.time() < end: time.sleep(0.05)
    return now


def code(value, ttl=60): h.CODE.write_text(json.dumps({"phone": "me", "sha256": h.digest(value), "expires": time.time() + ttl}))


assert go("/job")[0] == 401 and go("/ask", {"text": "hello"})[0] == 401 and go("/job", key="x")[0] == 401
assert go("/link", {"code": ""})[0] == 403 and go("/link", {})[0] == 403
code("abc", -1); assert go("/link", {"code": "abc"})[0] == 403
code("abc"); assert go("/link", {"code": "abd"})[0] == 403
status, got = go("/link", {"code": "abc"}); key = got["key"]; assert status == 200 and len(key) == 64
assert key not in h.KEYS.read_text()                                    # only its fingerprint is kept
assert go("/link", {"code": "abc"})[0] == 403                           # works once
assert go("/ask", {"text": "x"}, key)[0] == 400 and go("/ask", {"text": "y" * 1001}, key)[0] == 400
assert go("/ask", {"text": "--keep-on please"}, key)[1]["state"] == "working"
assert go("/ask", {"text": "another"}, key)[0] == 409
assert until(lambda d: d["step"] == "Opening Settings")["step"] == "Opening Settings"
done = until(lambda d: d["state"] != "working"); assert (done["state"], done["answer"]) == ("done", "--keep-on please")
go("/ask", {"text": "crash"}, key); assert until(lambda d: d["state"] != "working")["state"] == "failed"
assert h.Jobs().command("--keep-on", "me")[-2:] == ["--", "--keep-on"]        # a request can never become an option
offs = []; jobs.was_turned_on("me"); jobs.was_turned_on("alex"); jobs.idle_check(offs.append); assert not offs
jobs.idle_since["me"] -= h.IDLE_OFF_S + 1; jobs.idle_check(offs.append); jobs.idle_check(offs.append); assert offs == ["me"] and list(jobs.idle_since) == ["alex"]     # only the forgotten phone goes off
# a text waits for its yes: once, from the same phone, for a short while, and only if nothing else was asked in between
echo = ("import json,sys\nt=sys.argv[1]\ngot=sys.stdin.readline().strip()\n"
        "print(json.dumps({'kind':'confirm','text':'ok?','to':'Cousin Alex','words':t} if t.startswith('text') else {'kind':'done','text':t+got}),flush=True)")
jobs = h.Jobs(lambda text, who, hold: [sys.executable, "-c", echo, "SEND:" if text is None else text])
def say(text, who="me"):
    jobs.ask(text, who)
    while jobs.now["state"] == "working": time.sleep(0.05)
    return jobs.now["answer"]
ready = 'SEND:{"to": "Cousin Alex", "words": "text a"}'
assert say("text a") == "ok?" and say("yes") == ready and say("yes") == "SEND:null"
say("text a"); assert say("what time is it") == "what time is itnull" and say("yes") == "SEND:null"
say("text a"); assert say("Yes", "alex") == "SEND:null" and say("yes") == "SEND:null"
say("text a"); jobs.waiting["at"] -= h.YES_S + 1; assert say("Send it") == "SEND:null"
say("text a"); assert jobs.seen_by("alex")["answer"] == "" and jobs.seen_by("me")["answer"] == "ok?"
for t in ("ok", "no", "yes but change it", "yes please text mom", "don't send it"): assert not h.YES.fullmatch(t), t
assert h.Jobs().command(None, "me")[-1] == "--send-ready"
# the answer is in, but that job is still switching control off: the next request has to wait, or it would be switched off too
slow = "import json,time\nprint(json.dumps({'kind':'done','text':'696'}),flush=True)\ntime.sleep(1.5)"
jobs = h.Jobs(lambda text, who, hold: [sys.executable, "-c", slow]); jobs.ask("sum", "me"); time.sleep(0.8)
assert jobs.now["state"] == "working" and jobs.ask("again", "me") is None
end = time.time() + 20
while jobs.now["state"] == "working" and time.time() < end: time.sleep(0.05)
assert (jobs.now["state"], jobs.now["answer"]) == ("done", "696") and jobs.ask("again", "me")
# ---- the newer app: decide first, start only once phone control is on
obey = """import json,sys,time
t=sys.argv[1]; first=sys.stdin.readline().strip()
if sys.argv[2]=='hold' and sys.stdin.readline().strip()!='go': sys.exit()
say=lambda **e: print(json.dumps(e),flush=True)
say(kind='step',text='Opening')
if t.startswith('text'): say(kind='confirm',text='old words',to='Cousin Alex',words='hi')
elif t=='wait for stop':
    heard=[]
    for line in sys.stdin:
        heard.append(line.strip())
        if heard[-1]=='stop': say(kind='stopped',text='x'); break
elif t=='hears waited':
    say(kind='done',text=sys.stdin.readline().strip(),title='Heard')
elif t=='hang': time.sleep(60)
elif t=='fail': say(kind='stopped',text='the phone is locked')
else: say(kind='done',text=t+first)"""
offs = []; ran = []
def cmd(text, who, hold): ran.append(text); return [sys.executable, "-c", obey, "SEND" if text is None else text, "hold" if hold else ""]
jobs = h.Jobs(cmd, turn_off=lambda who: offs.append(1))
srv = ThreadingHTTPServer(("127.0.0.1", 0), h.handler(jobs)); threading.Thread(target=srv.serve_forever, daemon=True).start()
new = lambda text: go("/ask", {"text": text, "app": "2"}, key)[1]
def finish(id): return go(f"/wait?id={id}", key=key)[1]
j = new("open settings"); assert (j["state"], j["phone"]) == ("needs_phone", True) and ran == ["open settings"]    # it may think already, but
time.sleep(0.6); assert go("/job", key=key)[1]["state"] == "needs_phone" and jobs.held["proc"].poll() is None       # it does nothing before go
assert go("/go", {"id": str(j["id"] + 1)}, key)[0] == 410 and jobs.held
g = go("/go", {"id": str(j["id"])}, key)[1]; assert (g["state"], g["id"]) == ("working", j["id"])
again = go("/go", {"id": str(j["id"])}, key); assert len(ran) == 1 and again[0] in (200, 410)                     # asked twice, started once
d = finish(j["id"]); assert (d["state"], d["answer"], d["phone"]) == ("done", "open settingsnull", True), d
assert go("/go", {"id": str(j["id"])}, key)[0] == 410                                                           # and never again
# no phone needed: help, a no, a yes with nothing waiting
ran.clear()
for text, state in (("What can you do?", "done"), ("no", "done"), ("yes", "failed")): assert new(text)["state"] == state, text
assert not ran and jobs.held is None
# a held request goes stale, is replaced by the next one, and is dropped by Stop
j = new("a job"); jobs.held["at"] -= h.HOLD_S + 1; r = go("/go", {"id": str(j["id"])}, key); assert r[0] == 410 and "Ask me again" in r[1]["say"]
def left(proc):
    """It went away by itself, without being told to go."""
    return proc.wait(5) == 0 and proc.stdout.read() == ""
stale = jobs.held["proc"]; jobs.drop_late(j["id"] + 1); assert jobs.held; jobs.drop_late(j["id"]); assert not jobs.held and left(stale)
j = new("one"); one = jobs.held["proc"]; k = new("two"); assert left(one)
assert go("/go", {"id": str(j["id"])}, key)[0] == 410; go("/go", {"id": str(k["id"])}, key); assert finish(k["id"])["answer"] == "twonull"
j = new("three"); three = jobs.held["proc"]; go("/stop", {}, key); assert left(three); assert go("/job", key=key)[1]["state"] == "stopped" and go("/go", {"id": str(j["id"])}, key)[0] == 410
def run(text): j = new(text); go("/go", {"id": str(j["id"])}, key); return finish(j["id"])
# a text that needs a yes comes with buttons; yes sends exactly that one, no forgets it
d = run("text her hi"); assert d["state"] == "asking" and d["answer"] == 'To Cousin Alex: "hi"' and [c["ask"] for c in d["choices"]] == ["Yes, send it", "Don't send it"], d
for c in d["choices"]: assert h.YES.fullmatch(c["ask"]) or h.NO.fullmatch(c["ask"])
j = new("dies early"); jobs.held["proc"].kill(); jobs.held["proc"].wait(); go("/go", {"id": str(j["id"])}, key); assert finish(j["id"])["answer"] == "dies earlynull"     # then it simply starts over
run("text her hi"); ran.clear(); d = run("Yes, send it"); assert ran == [None] and d["answer"] == 'SEND{"to": "Cousin Alex", "words": "hi"}', d
assert new("Yes, send it")["state"] == "failed"
run("text her hi"); assert new("Don't send it")["answer"] == "Okay, I didn't send it." and new("yes")["state"] == "failed"
run("text her hi"); new("something else"); assert new("yes")["state"] == "failed"                               # gone with the next request
# Stop ends it at once and is told apart from a failure; the agent hears that iOS is waiting
j = new("wait for stop"); go("/go", {"id": str(j["id"])}, key); time.sleep(0.4); t = time.time(); go("/stop", {}, key); d = finish(j["id"]); assert (d["state"], d["title"]) == ("stopped", "Stopped") and time.time() - t < 3
d = run("fail"); assert (d["state"], d["answer"]) == ("failed", "The phone is locked")
d = run("hears waited"); assert (d["answer"], d["title"]) == ("waited", "Heard"), d
# cut off for taking too long: phone control is switched off from here
real = h.brains.limits; h.brains.limits = lambda b: (1, -89); d = run("hang"); h.brains.limits = real
assert d["state"] == "failed" and "too long" in d["answer"] and offs == [1], (d, offs)
# someone else's phone sees nothing, starts nothing and stops nothing
j = new("mine"); jobs.stop("alex"); assert jobs.held and jobs.go(j["id"], "alex") is None and jobs.wait(j["id"], "alex", 0)["state"] == "none"
# settings: keys go in and never come out; each person has their own
h.brains.check = lambda b, k: None
st = lambda id, value: go("/settings", {"id": id, "value": value}, key)
secret = "sk-ant-" + "q" * 40
assert go("/settings")[0] == 401 and go("/settings", {"id": "brain", "value": "claude"})[0] == 401
assert st("brain", "claude")[0] == 200 and new("do it")["answer"].startswith("Claude needs your API key first")
code_, got = st("key.claude", secret); assert code_ == 200 and secret not in json.dumps(got) and "saved" in json.dumps(got) and vault == {("me", "claude"): secret}
assert secret not in json.dumps(go("/settings", key=key)[1]) and new("do it")["state"] == "needs_phone"
assert not any(secret in p.read_text("utf-8", "ignore") for p in tmp.iterdir())
assert h.brains.choices("alex")["brain"] == "home" and "saved" not in json.dumps(h.brains.settings("alex"))
assert "--hold" in h.Jobs.agent("--hold on", "me", True)[:6] and "--hold" not in h.Jobs.agent("hello", "me") and h.Jobs.agent("x", "me", True)[-2:] == ["--", "x"]
assert "claude" in h.Jobs.agent("hello", "me") and "home" in h.Jobs.agent(None, "me") and "home" in h.Jobs.agent("hello", "alex")
for id, value in (("job_limit", "nan"), ("job_limit", "0"), ("month_limit", "9999"), ("job_limit", "abc"), ("key.claude", "short"), ("brain", "x"), ("spent", "0"), ("key.other", secret)):
    c, got = st(id, value); assert c == 400 and got["say"], (id, value)
assert st("job_limit", "$2.5")[0] == 200 and h.brains.choices("me")["job_limit"] == 2.5
h.brains._spend("me", 10.0); assert "for this month" in new("do it")["answer"]
assert st("key.claude", "")[0] == 200 and not vault and h.brains.choices("me")["brain"] == "home" and new("do it")["state"] == "needs_phone"
# the app speaks just as the job ends: closing the pipe fails, but the job must still end, or every later request is refused
class Gone:
    def __init__(self, real): self.real = real
    def write(self, line): self.real.write(line)
    def flush(self): self.real.flush()
    def close(self): self.real.close(); raise OSError(22, "Invalid argument")
def popen(*a, **k): p = real(*a, **k); p.stdin = Gone(p.stdin); return p
real, h.subprocess.Popen = h.subprocess.Popen, popen
j = jobs.hear("closing time", "me"); jobs.go(j["id"], "me"); d = jobs.wait(j["id"], "me", 8); h.subprocess.Popen = real
assert d["state"] == "done", d
assert jobs.hear("the next one", "me")
# what is suggested later is what was asked, never what Jarvis answered: "Sent to ..." became a suggestion that one tap would run
for asked in ("find a cooking video", "text my cousin hi there"): run(asked)
kept = [u["text"] for u in h.brains._read("used.json")["me"].values()]
assert "Find a cooking video" in kept and not any("null" in k or "cousin" in k.lower() for k in kept), kept
print("all server checks passed")
assert brains_used if (brains_used := h.brains._read("used.json")) else False, "a finished request should be remembered"; assert "yes" not in str(brains_used).lower(); print("finished requests are remembered:", len(brains_used))
