"""Take Jarvis off this PC: it stops starting with Windows, its private address is closed and its keys are forgotten."""
import shutil, subprocess, sys
import keyring
import steps, vault, config

if input("  Remove Jarvis from this PC? Type yes: ").strip().lower() != "yes":
    sys.exit("  Nothing was changed.")
import winreg
try:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, steps.RUN, 0, winreg.KEY_SET_VALUE) as k:
        winreg.DeleteValue(k, "Jarvis Phone")
except FileNotFoundError:
    pass
try:
    steps.tailscale("serve", f"--https={config.get('port')}", "off")
except steps.Problem:
    pass
for name in ("apple", "signing key"):
    vault.forget(name)
for who in {"me", *config.load("phones.json")}:
    for brain in ("claude", "chatgpt"):
        try:
            keyring.delete_password("Jarvis Phone", f"{who}/{brain}")
        except keyring.errors.PasswordDeleteError:
            pass
shutil.rmtree(config.DATA, ignore_errors=True)
print("""
  Done. Restart the PC to stop the helper that is still running, then delete this folder.
  On the iPhone, delete Jarvis and iCTRL like any other app.
  In your Apple account, the certificate, App IDs and profiles named Jarvis can stay or be deleted by you.
""")
