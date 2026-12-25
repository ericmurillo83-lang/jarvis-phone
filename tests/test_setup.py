"""Checks for the setup window: Apple's answers, Windows' password store and the iPhone are all made up."""
import pretend
import base64, datetime, io, json, os, plistlib, sys, threading, types, urllib.error, urllib.request, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "setup"))
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.x509.oid import NameOID
import apple, config, steps, vault

# a long secret is kept in pieces and comes back whole; a shorter one leaves nothing of it behind
box = {}
vault.keyring = types.SimpleNamespace(get_password=lambda s, n: box.get(n), set_password=lambda s, n, v: box.__setitem__(n, v), delete_password=lambda s, n: box.pop(n))
vault.save("k", "a" * 2500); assert vault.load("k") == "a" * 2500 and max(map(len, box.values())) <= 1000
vault.save("k", "b"); assert vault.load("k") == "b" and len(box) == 1; vault.forget("k"); assert vault.load("k") is None and not box

# the token Apple gets is signed with the person's key
key = ec.generate_private_key(ec.SECP256R1())
p8 = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
head, body, sig = apple.Apple("iss", "KEYID", p8).token().split(".")
raw = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)); s = raw(sig)
key.public_key().verify(encode_dss_signature(int.from_bytes(s[:32], "big"), int.from_bytes(s[32:], "big")), f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256()))
assert json.loads(raw(head))["kid"] == "KEYID" and json.loads(raw(body))["iss"] == "iss"
for bad in (lambda: apple.Apple("iss", "KEYID", "not a key").token(), lambda: apple.Apple()):
    try: bad(); assert False
    except apple.Problem: pass


class Pretend(apple.Apple):
    """Apple's side: remembers what was added, and would notice anything else."""
    def __init__(self): self.have, self.calls = {"certificates": [], "devices": [], "bundleIds": [], "profiles": []}, []
    def call(self, method, path, body=None):
        kind = path.split("/")[-1].split("?")[0]; self.calls.append(method); assert method in ("GET", "POST")
        if method == "GET": return {"data": self.have[kind]}
        a = dict(body["data"]["attributes"]); n = f"{kind[:4]}{len(self.have[kind])}"
        if kind == "certificates":
            csr = x509.load_pem_x509_csr(a["csrContent"].encode()); ca = rsa.generate_private_key(public_exponent=65537, key_size=2048); now = datetime.datetime.now(datetime.timezone.utc)
            name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Apple Development: Test")])
            cert = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(csr.public_key()).serial_number(1).not_valid_before(now).not_valid_after(now + datetime.timedelta(1)).sign(ca, hashes.SHA256())
            a["certificateContent"] = base64.b64encode(cert.public_bytes(serialization.Encoding.DER)).decode()
        if kind == "profiles": a.update(profileState="ACTIVE", profileContent=base64.b64encode(b"junk" + plistlib.dumps({"TeamIdentifier": ["TEAM"]}) + b"junk").decode())
        self.have[kind].append({"id": n, "attributes": a}); return {"data": self.have[kind][-1]}


mine, sign_key = Pretend(), apple.signing_key(); assert apple.signing_key().private_numbers() == sign_key.private_numbers()
for again in range(2):
    cert, der = apple.certificate(mine, sign_key); here = apple.device(mine, "0000-ABC"); paper = apple.profile(mine, "x.app", "Jarvis", cert, here)
    assert mine.calls.count("POST") == 4 and apple.read_profile(paper)["TeamIdentifier"] == ["TEAM"]      # the second time adds nothing

# signing: every part gets its own papers, and a part the signer skips without a word is noticed
unsigned = config.DATA / "unsigned.ipa"
with zipfile.ZipFile(unsigned, "w") as z:
    for base, program in (("Payload/J.app", "J"), ("Payload/J.app/PlugIns/W.appex", "W")):
        z.writestr(base + "/Info.plist", plistlib.dumps({"CFBundleExecutable": program, "CFBundleIdentifier": "old"})); z.writestr(base + "/" + program, b"program")
def signer(slash):
    """Like the real one: it only knows a part by this PC's kind of path, and doesn't say so."""
    def run(args, cwd, **k):
        assert (cwd / "key.pem").exists()
        for given in (args[i + 1] for i, a in enumerate(args) if a == "--entitlements-xml-file"):
            inside, _, file = given.rpartition(":"); program = Path(args[-1]) / inside / ("W" if inside else "J")
            if slash in inside or not inside: program.write_bytes(program.read_bytes() + (cwd / file).read_bytes())
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    return types.SimpleNamespace(run=run)
parts = {"": ("x.app", paper), "PlugIns/W.appex": ("x.app.w", paper)}
real, apple.subprocess = apple.subprocess, signer(os.sep)
with zipfile.ZipFile(apple.sign("signer", unsigned, config.DATA / "signed.ipa", sign_key, der, parts)) as z:
    assert b"<string>TEAM.x.app</string>" in z.read("Payload/J.app/J") and b"<string>TEAM.x.app.w</string>" in z.read("Payload/J.app/PlugIns/W.appex/W")
    assert plistlib.loads(z.read("Payload/J.app/PlugIns/W.appex/Info.plist"))["CFBundleIdentifier"] == "x.app.w" and not any(n.endswith(".pem") for n in z.namelist())
apple.subprocess = signer("?")
try: apple.sign("signer", unsigned, config.DATA / "bad.ipa", sign_key, der, parts); assert False
except apple.Problem as e: assert "W was left out" in str(e) and not (config.DATA / "bad.ipa").exists()
apple.subprocess = real

# every PC makes up its own app names, once
one = steps.names(); assert one == steps.names() and one[0].startswith("phone.jarvis.x") and one[0] != one[1]

# a download that isn't exactly the right file is never used
steps.GET = config.DATA / "downloads"; steps.urllib = types.SimpleNamespace(request=types.SimpleNamespace(urlopen=lambda u, timeout: io.BytesIO(b"evil")))
try: steps.download("x", "https://x", "00"); assert False
except apple.Problem: assert not (steps.GET / "x").exists()
steps.urllib = urllib

# the iPhone step
said = {}; steps.pmd = lambda *a, timeout=60: said.get(a[0], (0, "", ""))
said["usbmux"] = (1, "", "refused")
try: steps.look_phone(None); assert False
except apple.Problem as e: assert "Apple Devices" in str(e)
said["usbmux"] = (0, "[]", ""); assert not steps.look_phone(None)[0]
said["usbmux"] = (0, json.dumps([{"ConnectionType": "USB", "ProductType": "iPhone17,1", "ProductVersion": "17.6", "DeviceName": "P"}]), ""); assert "iOS 18" in steps.look_phone(None)[1]
said["usbmux"] = (0, said["usbmux"][1].replace("17.6", "27.3")  , ""); assert steps.look_phone(None) == (True, "P, iOS 27.3")
said["amfi"] = (0, "false", ""); assert not steps.look_developer(None)[0]
said["amfi"] = (0, "true", ""); assert steps.look_developer(None)[0]

# steps can't be done out of order, and the page answers only to its own address with its own pass
for step in (steps.do_away, steps.do_link):
    try: step(None); assert False
    except apple.Problem: pass
import window
server = window.ThreadingHTTPServer(("127.0.0.1", 0), window.Page); threading.Thread(target=server.serve_forever, daemon=True).start()
def go(path, headers, data=None):
    try: return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", data=data, headers=headers)).status
    except urllib.error.HTTPError as e: return e.code
ok = {"X-Pass": window.PASS}
assert go("/", {}) == 200 and go("/state", {}) == 403 and go("/state", ok) == 200 and go("/state", {**ok, "Host": "evil.example"}) == 403
assert go("/do/apps", {}, b"{}") == 403 and go("/do/nothing", ok, b"{}") == 404 and go("/../data/config.json", ok) == 404
server.shutdown()
print("all setup checks passed")
