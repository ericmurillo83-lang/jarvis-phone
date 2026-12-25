"""Sign the two apps for your own iPhone with your own Apple developer key.

It only ever ADDS to your Apple account: one development certificate, your iPhone, three App IDs and three development
profiles. There is no delete or revoke call in this file, and what it made before is used again.
"""
import base64, json, plistlib, subprocess, tempfile, time, urllib.error, urllib.parse, urllib.request, zipfile
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.x509.oid import NameOID
import config, vault

API = "https://api.appstoreconnect.apple.com"
PEM, PLAIN = serialization.Encoding.PEM, serialization.NoEncryption()
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()


class Problem(Exception):
    """What went wrong, in words for the setup window."""


class Apple:
    def __init__(self, issuer=None, key_id=None, p8=None):
        saved = json.loads(vault.load("apple") or "{}")
        self.issuer, self.key_id, self.p8 = issuer or saved.get("issuer"), key_id or saved.get("key_id"), p8 or saved.get("p8")
        if not (self.issuer and self.key_id and self.p8):
            raise Problem("Add your Apple key first.")

    def keep(self):
        vault.save("apple", json.dumps({"issuer": self.issuer, "key_id": self.key_id, "p8": self.p8}))

    def token(self):
        try:
            key = serialization.load_pem_private_key(self.p8.encode(), None)
            now = int(time.time())
            words = ".".join(b64(json.dumps(part).encode()) for part in (
                {"alg": "ES256", "kid": self.key_id, "typ": "JWT"},
                {"iss": self.issuer, "iat": now - 30, "exp": now + 300, "aud": "appstoreconnect-v1"}))
            r, s = decode_dss_signature(key.sign(words.encode(), ec.ECDSA(hashes.SHA256())))
        except (ValueError, TypeError, AttributeError):
            raise Problem("That isn't an Apple .p8 key file. Choose the file you downloaded, AuthKey_….p8.") from None
        return words + "." + b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))

    def call(self, method, path, body=None):
        r = urllib.request.Request(path if path.startswith(API) else API + path, method=method,
                                   data=json.dumps(body).encode() if body else None)
        r.add_header("Authorization", "Bearer " + self.token())
        r.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(r, timeout=30) as got:
                return json.loads(got.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                why = "; ".join(x.get("detail", "") for x in json.loads(e.read()).get("errors", []))[:300]
            except ValueError:
                why = ""
            if e.code == 401:
                raise Problem("Apple didn't accept that key. Check the Issuer ID and the Key ID, and that the key wasn't revoked.") from None
            if e.code == 403:
                raise Problem("Apple says no: " + (why or "the key needs the Admin role, and any new agreement has to be accepted at developer.apple.com.")) from None
            raise Problem(f"Apple answered {e.code}: {why}") from None
        except OSError:
            raise Problem("I couldn't reach Apple. Check the internet connection and try again.") from None

    def all(self, path):
        found, path = [], path + "?limit=200"
        while path:
            got = self.call("GET", path)
            found += got.get("data", [])
            path = got.get("links", {}).get("next")
        return found

    def add(self, kind, attributes, **links):
        data = {"type": kind, "attributes": attributes}
        if links:
            data["relationships"] = {k: {"data": v} for k, v in links.items()}
        return self.call("POST", "/v1/" + kind, {"data": data})["data"]


def signing_key():
    if saved := vault.load("signing key"):
        return serialization.load_der_private_key(base64.b64decode(saved), None)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    vault.save("signing key", base64.b64encode(key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, PLAIN)).decode())
    return key


def certificate(apple, key):
    mine = key.public_key().public_numbers()
    for c in apple.all("/v1/certificates"):
        if content := c["attributes"].get("certificateContent"):
            der = base64.b64decode(content)
            theirs = x509.load_der_x509_certificate(der).public_key()
            if isinstance(theirs, rsa.RSAPublicKey) and theirs.public_numbers() == mine:
                return c["id"], der
    csr = (x509.CertificateSigningRequestBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Jarvis Phone")]))
           .sign(key, hashes.SHA256()).public_bytes(PEM).decode())
    c = apple.add("certificates", {"certificateType": "DEVELOPMENT", "csrContent": csr})
    return c["id"], base64.b64decode(c["attributes"]["certificateContent"])


def device(apple, udid):
    for d in apple.all("/v1/devices"):
        if d["attributes"]["udid"].replace("-", "").lower() == udid.replace("-", "").lower():
            if d["attributes"].get("status") == "DISABLED":
                raise Problem("This iPhone is turned off in your Apple account. Enable it at developer.apple.com under Devices.")
            return d["id"]
    return apple.add("devices", {"name": "Jarvis iPhone", "platform": "IOS", "udid": udid})["id"]


def app_id(apple, bundle, name):
    for b in apple.all("/v1/bundleIds"):
        if b["attributes"]["identifier"] == bundle:
            return b["id"]
    return apple.add("bundleIds", {"identifier": bundle, "name": name, "platform": "IOS"})["id"]


def profile(apple, bundle, name, cert, phone):
    """The paper that lets one app run on this one iPhone. Good for a year."""
    made, want = config.load("apple.json"), [cert, phone]
    if made.get(bundle, {}).get("for") == want:
        for p in apple.all("/v1/profiles"):
            if p["id"] == made[bundle]["id"] and p["attributes"]["profileState"] == "ACTIVE":
                return base64.b64decode(p["attributes"]["profileContent"])
    ref = lambda kind, i: {"type": kind, "id": i}
    p = apple.add("profiles", {"name": f"{name} {phone[:4]} {int(time.time()) % 100000}", "profileType": "IOS_APP_DEVELOPMENT"},
                  bundleId=ref("bundleIds", app_id(apple, bundle, name)), certificates=[ref("certificates", cert)], devices=[ref("devices", phone)])
    config.save("apple.json", {**made, bundle: {"for": want, "id": p["id"]}})
    return base64.b64decode(p["attributes"]["profileContent"])


def read_profile(raw):
    return plistlib.loads(raw[raw.index(b"<?xml"):raw.index(b"</plist>") + 8])


def sign(tool, ipa, out, key, cert, parts):
    """parts: {"" or a path inside the app: (bundle id, its profile, or None for a part that needs none)}. "" is the app itself."""
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        with zipfile.ZipFile(ipa) as z:
            modes = {i.filename.rstrip("/"): i.external_attr for i in z.infolist()}
            z.extractall(t / "x")
        app, args, must = next((t / "x/Payload").glob("*.app")), [], []
        for n, (inside, (bundle, paper)) in enumerate(parts.items()):
            here = app / inside if inside else app
            info = plistlib.loads((here / "Info.plist").read_bytes())
            info["CFBundleIdentifier"] = bundle
            (here / "Info.plist").write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
            if paper:
                team = read_profile(paper)["TeamIdentifier"][0]
                (here / "embedded.mobileprovision").write_bytes(paper)
                (t / f"{n}.plist").write_bytes(plistlib.dumps({
                    "application-identifier": f"{team}.{bundle}", "com.apple.developer.team-identifier": team,
                    "get-task-allow": True, "keychain-access-groups": [f"{team}.{bundle}"]}))
                must.append((here / info["CFBundleExecutable"], f"<string>{team}.{bundle}</string>".encode()))
                # the signer knows a part by this PC's kind of path, and says nothing when it doesn't recognise one
                args += ["--entitlements-xml-file", f"{Path(inside)}:{n}.plist" if inside else f"{n}.plist"]
        (t / "cert.der").write_bytes(cert)
        pem = t / "key.pem"
        try:
            pem.write_bytes(key.private_bytes(PEM, serialization.PrivateFormat.PKCS8, PLAIN))
            r = subprocess.run([str(tool), "sign", "--pem-file", "key.pem", "--certificate-der-file", "cert.der", "--timestamp-url", "none",
                                *args, str(app)], cwd=t, capture_output=True, text=True, encoding="utf-8", errors="replace")
        finally:
            pem.unlink(missing_ok=True)
        if r.returncode:
            raise Problem("Signing didn't work: " + (r.stderr or r.stdout).strip()[-400:])
        for program, words in must:                         # an iPhone refuses a part that doesn't say whose it is
            if words not in program.read_bytes():
                raise Problem(f"Signing didn't work: {program.name} was left out.")
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(p for p in (t / "x").rglob("*") if p.is_file()):
                name = f.relative_to(t / "x").as_posix()
                entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                entry.create_system, entry.compress_type = 3, zipfile.ZIP_DEFLATED
                entry.external_attr = modes.get(name) or 0o100644 << 16
                z.writestr(entry, f.read_bytes())
    return out
