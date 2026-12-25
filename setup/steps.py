"""The steps of the setup window. Each has look(), which says whether it is done, and do(), which does it. All are safe to repeat."""
import hashlib, json, os, secrets, socket, subprocess, sys, time, urllib.parse, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pc"), str(ROOT / "setup")]
import apple, config, home_ai, vault
from apple import Problem

GET = ROOT / "downloads"
PMD = [sys.executable, "-m", "pymobiledevice3"]
ENV = {**os.environ, "NO_COLOR": "1", "PYTHONIOENCODING": "utf-8"}
QUIET = getattr(subprocess, "CREATE_NO_WINDOW", 0)
STORE = "https://apps.microsoft.com/detail/9np83lwlpz9k"
RUNNER = ("https://github.com/DanielOu1208/stardive/releases/download/v0.1.0-beta.2/iCTRLUITests-Runner.ipa",
          "369b1b62318cd42f0214687c45f5cb8be397e266dfa985cb1246e3ebe5cecd2b")
SIGNER = ("https://github.com/indygreg/apple-platform-rs/releases/download/apple-codesign/0.29.0/apple-codesign-0.29.0-x86_64-pc-windows-msvc.zip",
          "54bb500e2da7a8de02fcae0f331d1cac6e6d7173b4281042ff9c528ba3159aaa")
APP = json.loads((ROOT / "setup/app.json").read_text("utf-8"))          # which release of the Jarvis app, and its fingerprint
say = lambda words: None                                                # the window puts its own in: what is happening now


def pmd(*args, timeout=60):
    try:
        r = subprocess.run(PMD + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           env=ENV, creationflags=QUIET)
    except subprocess.TimeoutExpired:
        raise Problem("The iPhone took too long to answer. Unlock it, keep it plugged in and try again.") from None
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def download(name, url, sha):
    """Fetched once, and only used if it is exactly the file it should be."""
    here = GET / name
    if not here.exists() or hashlib.sha256(here.read_bytes()).hexdigest() != sha:
        say(f"Downloading {name}")
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                data = r.read()
        except OSError:
            raise Problem(f"I couldn't download {name}. Check the internet connection and try again.") from None
        if hashlib.sha256(data).hexdigest() != sha:
            raise Problem(f"{name} isn't the file I expected, so I didn't use it.")
        GET.mkdir(exist_ok=True)
        here.write_bytes(data)
    return here


# ---- 1. The iPhone

def phone():
    code, out, err = pmd("usbmux", "list")
    try:
        found = [d for d in json.loads(out or "[]") if d.get("ConnectionType") == "USB" and str(d.get("ProductType", "iPhone")).startswith("iPhone")]
    except ValueError:
        found = []
    if code and not found:
        raise Problem("Windows can't see iPhones yet. Install Apple Devices from the Microsoft Store, open it once, then plug the iPhone in again.")
    if len(found) > 1:
        raise Problem("More than one iPhone is plugged in. Leave only yours.")
    return found[0] if found else None


def look_phone(_):
    p = phone()
    if not p:
        return False, "Plug your iPhone into this PC with a cable, unlock it and tap Trust."
    version = str(p.get("ProductVersion", ""))
    if version and int(version.split(".")[0]) < 18:
        return False, f"This iPhone is on iOS {version}. Jarvis needs iOS 18 or newer."
    return True, f"{p.get('DeviceName', 'iPhone')}, iOS {version}"


# ---- 2. Developer Mode

def look_developer(_):
    if not phone():
        return False, "Plug the iPhone in first."
    on = pmd("amfi", "developer-mode-status")[1].lower().endswith("true")
    return on, "On" if on else "Off. Press the button, then follow the steps on the iPhone."


def do_developer(_):
    pmd("amfi", "reveal-developer-mode")
    return "Now on the iPhone: Settings, Privacy & Security, Developer Mode, on. It restarts. Unlock it and tap Turn On."


# ---- 3. Apple key

def look_apple(_):
    return (True, "Your key is saved in Windows, encrypted.") if vault.load("apple") else (False, "Fill in the three things from Apple.")


def do_apple(given):
    clean = lambda k: str(given.get(k, "")).strip()
    if not (clean("issuer") and clean("key_id") and clean("p8")):
        raise Problem("I need all three: the Issuer ID, the Key ID and the .p8 file.")
    mine = apple.Apple(clean("issuer"), clean("key_id"), clean("p8") + "\n")
    say("Asking Apple if the key works")
    mine.call("GET", "/v1/bundleIds?limit=1")
    mine.keep()
    return "Apple accepted your key."


# ---- 4. The two apps

def names():
    """App names have to be unique in the whole world, so each PC makes up its own once."""
    if "app" not in config.load():
        base = "phone.jarvis.x" + secrets.token_hex(4)
        config.put(app=base + ".app", runner=base + ".hands")
    return config.get("app"), config.get("runner")


def installed():
    try:
        return json.loads(pmd("apps", "list", timeout=90)[1] or "{}")
    except ValueError:
        return {}


def look_apps(_):
    if "app" not in config.load() or not phone():
        return False, "Signs both apps for your iPhone and puts them on it. About two minutes."
    have = installed()
    ok = all(name in have for name in names())
    return ok, "Both apps are on your iPhone." if ok else "Not on this iPhone yet."


def do_apps(_):
    p = phone()
    if not p:
        raise Problem("Plug the iPhone in first.")
    if not APP["url"]:
        raise Problem("This copy doesn't know where the Jarvis app is. Download the newest version of this project and run Setup again.")
    runner, app = download("hands.ipa", *RUNNER), download("Jarvis.ipa", APP["url"], APP["sha256"])
    tool = GET / "rcodesign.exe"
    with zipfile.ZipFile(download("signer.zip", *SIGNER)) as z:
        tool.write_bytes(z.read(next(n for n in z.namelist() if n.endswith("rcodesign.exe"))))
    app_name, runner_name = names()
    say("Getting your iPhone ready with Apple")
    mine, key = apple.Apple(), apple.signing_key()
    cert, der = apple.certificate(mine, key)                    # first: if Apple refuses, nothing else has been added
    here = apple.device(mine, p.get("Identifier") or p.get("UniqueDeviceID"))
    paper = lambda bundle, name: apple.profile(mine, bundle, name, cert, here)
    say("Signing the apps")
    runner = apple.sign(tool, runner, GET / "signed/hands.ipa", key, der, {
        "": (runner_name, paper(runner_name, "Jarvis Hands")), "PlugIns/iCTRLUITests.xctest": (runner_name + ".tests", None)})
    app = apple.sign(tool, app, GET / "signed/Jarvis.ipa", key, der, {
        "": (app_name, paper(app_name, "Jarvis Phone")),
        "PlugIns/JarvisPhoneWidgets.appex": (app_name + ".widgets", paper(app_name + ".widgets", "Jarvis Phone Badge"))})
    for what, file in (("phone control", runner), ("Jarvis", app)):
        say(f"Installing {what}")
        code, out, err = pmd("apps", "install", str(file), timeout=300)
        if code:
            raise Problem(f"The iPhone didn't take {what}: " + (err or out)[-300:])
    return "Both apps are on your iPhone."


# ---- 5. Phone control

def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Cable:
    """A way to phone control over the cable, for a moment."""

    def __enter__(self):
        self.host = f"127.0.0.1:{port()}"
        self.proc = subprocess.Popen(PMD + ["usbmux", "forward", self.host.split(":")[1], "8200"], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, env=ENV, creationflags=QUIET)
        return self

    def __exit__(self, *_):
        self.proc.terminate()

    def who(self, tries=1):
        for n in range(tries):
            time.sleep(1.5)
            if got := who(self.host):
                return got
        return None


def who(host):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://{host}/whoami", timeout=4) as r:
            return json.loads(r.read())
    except (OSError, ValueError):
        return None


def ictrl():
    import agent                                    # it loads the client that talks to phone control
    return agent.ictrl


def mine():
    return config.load("phones.json").get("me", {})


def look_hands(_):
    ok = bool(mine().get("device_id"))
    return ok, "This PC may use your iPhone." if ok else "Keep the iPhone unlocked. It will ask you a few things: allow them all."


def wake():
    """Open phone control over the cable. Needed once here, and again whenever the iPhone has been restarted."""
    if not phone():
        raise Problem("Plug the iPhone in first.")
    say("Loading Apple's developer files onto the iPhone")
    for n in range(4):                              # the download sometimes fails, and the phone can mount them without saying so
        code, out, err = pmd("mounter", "auto-mount", timeout=300)
        if not code:
            break
        time.sleep(3)
    else:
        raise Problem("Apple's developer files didn't load. Try again in a few minutes. " + (err or out)[-200:])
    say("Opening phone control. Look at the iPhone and allow what it asks")
    code, out, err = pmd("developer", "dvt", "launch", names()[1], timeout=90)
    if code:
        raise Problem("Phone control didn't open. Unlock the iPhone, then try again. " + (err or out)[-200:])


def do_hands(_):
    wake()
    with Cable() as cable:
        info = cable.who(tries=20)
        if not info:
            raise Problem("Phone control opened but isn't answering. Allow what the iPhone asks, then try again.")
        say("Tap Allow on the iPhone to let this PC in")
        client = ictrl()
        try:
            client.pair(cable.host, "Jarvis on my PC", False, store_key=client.device_store_key(info["device_id"]))
        except (SystemExit, OSError):
            raise Problem("The iPhone didn't say yes in time. Try again and tap Allow.") from None
    config.save("phones.json", {**config.load("phones.json"), "me": {**mine(), "device_id": info["device_id"]}})
    return "Connected. Now touch and hold the iCTRL notification on the iPhone and turn on Remote Access, so it works without the cable."


# ---- 6. Tailscale

def tailscale(*args, timeout=30):
    exe = next((p for p in (Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tailscale/tailscale.exe",) if p.exists()), "tailscale")
    try:
        r = subprocess.run([str(exe), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           creationflags=QUIET, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr
    except FileNotFoundError:
        raise Problem("Install Tailscale on this PC and sign in, then try again.") from None
    except subprocess.TimeoutExpired as e:
        return 1, str(e.stdout or "") + str(e.stderr or "")


def network():
    code, out = tailscale("status", "--json")
    try:
        got = json.loads(out)
    except ValueError:
        got = {}
    if got.get("BackendState") != "Running":
        raise Problem("Open Tailscale on this PC and sign in, then try again.")
    return got


def look_away(_):
    ok = bool(mine().get("tailscale") and config.load().get("address"))
    return ok, f"Your iPhone can reach this PC at {config.get('address')}" if ok else "Install Tailscale on this PC and on the iPhone, with the same account."


def do_away(_):
    if not mine().get("device_id"):
        raise Problem("Finish the step before this one first.")
    net = network()
    say("Looking for your iPhone on Tailscale")
    for n in range(8):
        for peer in net.get("Peer", {}).values() if net.get("Peer") else ():
            ip = next((i for i in peer.get("TailscaleIPs") or [] if "." in i), None)
            if peer.get("OS") == "iOS" and ip and (who(ip + ":8200") or {}).get("device_id") == mine()["device_id"]:
                break
        else:
            time.sleep(2)
            net = network()
            continue
        break
    else:
        raise Problem("I can't see your iPhone on Tailscale. On the iPhone: Tailscale is on, iCTRL is open, and Remote Access is on in its notification.")
    say("Giving this PC a private address")
    host, spot = net["Self"]["DNSName"].rstrip("."), config.get("port")
    code, out = tailscale("serve", "--bg", f"--https={spot}", f"http://127.0.0.1:{spot}")
    if code:
        link = next((w for w in out.split() if w.startswith("https://login.tailscale.com/")), None)
        raise Problem(f"Tailscale wants you to turn on HTTPS first. Open {link}, allow it, then try again." if link else "Tailscale said no: " + out.strip()[-300:])
    config.save("phones.json", {**config.load("phones.json"), "me": {**mine(), "tailscale": ip}})
    config.put(address=f"https://{host}:{spot}")
    return "Your iPhone and this PC can find each other anywhere."


# ---- 7. The AI

TESTED = "gemma4:26b-a4b-it-qat"


def look_brain(_):
    if config.load().get("model"):
        return True, f"{config.get('model')} on this PC. Free, and nothing leaves it."
    return (True, "Claude or ChatGPT. Add your key in the Jarvis app, under the gear.") if config.load().get("paid_only") else (
        False, "Pick who does the thinking. You can change it later in the app.")


def do_brain(given):
    if given.get("model") == "paid":
        config.put(model=None, paid_only=True)
        return "Okay. Add your key in the Jarvis app, under the gear."
    model, have = str(given.get("model") or TESTED).strip(), home_ai.models()
    if have is None:
        raise Problem("Ollama isn't running on this PC. Install it from ollama.com, open it, then try again.")
    if model not in have:
        raise Problem(f"Ollama doesn't have {model} yet. Open a terminal, run:  ollama pull {model}  and try again when it's done.")
    config.put(model=model, paid_only=False)
    say("Trying it out. The first time takes a minute")
    got = home_ai.ask([{"role": "user", "content": "Reply with the word ready."}], room=20)
    if "error" in got:
        config.put(model=None)
        raise Problem(f"{model} didn't answer: {got['error']}")
    return f"{model} is ready."


# ---- 8. Link

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def helper_answers():
    try:
        socket.create_connection(("127.0.0.1", config.get("port")), 2).close()
        return True
    except OSError:
        return False


def start_helper():
    """Starts with Windows from now on, with no window. Remove.cmd undoes it."""
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    line = [str(pythonw), str(ROOT / "pc/run_hidden.pyw")]
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as k:
        winreg.SetValueEx(k, "Jarvis Phone", 0, winreg.REG_SZ, subprocess.list2cmdline(line))
    if not helper_answers():
        subprocess.Popen(line, cwd=ROOT, creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP, close_fds=True)
        for _ in range(20):
            time.sleep(0.5)
            if helper_answers():
                return
        raise Problem("The helper on this PC didn't start. The reason is in logs/helper.log.")


def look_link(_):
    return (True, "Linked. Ask Jarvis for something!") if "me" in config.load("phone-keys.json") else (
        False, f"Your iPhone will ask if it may link to {config.get('address') if config.load().get('address') else 'this PC'}. Tap Link.")


def do_link(_):
    if not config.load().get("address"):
        raise Problem("Finish the steps before this one first.")
    say("Starting the helper on this PC")
    start_helper()
    import agent, hands_server
    agent.PHONES = config.load("phones.json")
    agent.use_phone("me")
    code, one = secrets.token_hex(16), agent.Phone()
    if not one.find():
        raise Problem("Phone control is off. Open Jarvis on the iPhone, tap Turn on phone control, then try again.")
    before = config.load("phone-keys.json").get("me")
    config.save("link-code.json", {"phone": "me", "sha256": hands_server.digest(code), "expires": time.time() + 120})
    say("Look at the iPhone and tap Link")
    one.badge("link?" + urllib.parse.urlencode({"code": code, "pc": config.get("address")}))
    for _ in range(110):
        time.sleep(1)
        if config.load("phone-keys.json").get("me") not in (None, before):
            one.off()
            return "Linked! Unplug the iPhone and ask Jarvis for something."
    raise Problem("The iPhone didn't link in time. Try again and tap Link when it asks.")


STEPS = [("phone", look_phone, None), ("developer", look_developer, do_developer), ("apple", look_apple, do_apple), ("apps", look_apps, do_apps),
         ("hands", look_hands, do_hands), ("away", look_away, do_away), ("brain", look_brain, do_brain), ("link", look_link, do_link)]
