"""Secrets go into the PC's own password store (Windows Credential Manager), never into a file."""
import keyring

NAME, PART = "Jarvis Phone setup", 1000           # Windows takes about 1,280 letters at a time


def load(name):
    parts, n = [], 0
    while (part := keyring.get_password(NAME, f"{name}.{n}")) is not None:
        parts.append(part)
        n += 1
    return "".join(parts) or None


def forget(name):
    n = 0
    while keyring.get_password(NAME, f"{name}.{n}") is not None:
        keyring.delete_password(NAME, f"{name}.{n}")
        n += 1


def save(name, value):
    forget(name)
    for n in range(0, len(value), PART):
        keyring.set_password(NAME, f"{name}.{n // PART}", value[n:n + PART])
