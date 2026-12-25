"""Which AI does the thinking, for each person: the one at home (free), or Claude or ChatGPT with that person's own key.

A paid AI is only ever used because its owner picked it, and stops at their limits. Keys live in Windows' encrypted
Credential Manager, are typed in the Jarvis app and are never sent back to it. Email always stays with the AI at home.
"""
import json, re, sys, time
from pathlib import Path
import config

ROOT = Path(__file__).resolve().parent.parent
DATA = config.DATA
VAULT = "Jarvis Phone"
ROOM = 4000                                     # tokens for one step, thinking included
# name, model, dollars per million tokens in and out (platform.claude.com and developers.openai.com, December 2026)
PAID = {"claude": ("Claude", "claude-opus-5-5", 4.0, 20.0), "chatgpt": ("ChatGPT", "gpt-6.3-astra", 8.0, 40.0)}
FALLBACK = (5.0, 25.0)                          # what Claude's stand-in model costs
FIRST = {"brain": "home", "job_limit": 1.0, "month_limit": 10.0, "texts": "ask"}
money = lambda d: f"${d:.2f}"


class Refused(Exception):
    """Why a setting or a paid step can't go through, in words for the app."""


def _read(name):
    try:
        got = json.loads((DATA / name).read_text("utf-8"))
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(name, value):
    DATA.mkdir(exist_ok=True)
    tmp = DATA / (name + ".tmp")
    tmp.write_text(json.dumps(value), "utf-8")
    tmp.replace(DATA / name)


def choices(who):
    return {**FIRST, **_read("choices.json").get(who, {})}


def key(who, brain):
    import keyring
    return keyring.get_password(VAULT, f"{who}/{brain}")


def set_key(who, brain, value):
    import keyring
    if value:
        keyring.set_password(VAULT, f"{who}/{brain}", value)
    elif key(who, brain):
        keyring.delete_password(VAULT, f"{who}/{brain}")


def spent(who):
    return _read("spent.json").get(who, {}).get(time.strftime("%Y-%m"), 0.0)


def _spend(who, dollars):
    book, month = _read("spent.json"), time.strftime("%Y-%m")
    book.setdefault(who, {})[month] = round(book.get(who, {}).get(month, 0.0) + dollars, 5)
    _write("spent.json", book)


def home_name():
    """What the AI on this PC is called in the app, or None if there is none."""
    model = config.get("model")
    return None if not model else "Gemma at home" if "gemma" in model.lower() else "AI at home"


def limits(brain):
    """How many steps and seconds one job may take. A paid AI is there for the big ones."""
    return (14, 150) if brain == "home" else (40, 480)


def trouble(who):
    """Why the chosen AI can't start a job now, or None."""
    mine = choices(who)
    if mine["brain"] not in PAID:
        return None if home_name() else "There is no AI on your PC yet. Pick Claude or ChatGPT in Settings and add your key."
    name = PAID[mine["brain"]][0]
    if not key(who, mine["brain"]):
        return f"{name} needs your API key first. Add it in Settings, or switch to the AI at home."
    if spent(who) >= mine["month_limit"]:
        return f"You've used your {money(mine['month_limit'])} for this month. Raise it in Settings, or switch to the AI at home."
    return None


# ---- The settings screen in the app, drawn from what is sent here

IDEAS = ["Play some Daft Punk", "Find a cooking video", "What's the weather?", "Turn on dark mode"]
# One tap on a suggestion runs it, so nothing that writes to somebody is ever offered
WRITES = re.compile(r"\b(text|texts|message|messages|send|tell|say|reply|answer|write|draft|compose)\b|\bemail\s+(?!inbox|today|please|now|again)\w", re.I)
_same = lambda text: re.sub(r"[^\w ]", "", text.replace("\u2019", "'")).casefold().strip()


def remember(who, text):
    """A finished request, so it can be suggested again."""
    text = " ".join(text.split()).rstrip(". ")
    if not _same(text) or len(text) > 60 or WRITES.search(text):
        return
    used = _read("used.json")
    mine = used.setdefault(str(who), {})
    was = mine.get(_same(text), {"n": 0})
    mine[_same(text)] = {"text": text[0].upper() + text[1:], "n": was["n"] + 1, "last": time.time()}
    used[str(who)] = dict(sorted(mine.items(), key=lambda kv: -kv[1]["last"])[:40])
    _write("used.json", used)


def suggestions(who):
    """The last thing first, then what is asked the most; the starter ideas only fill what is left."""
    mine = sorted(_read("used.json").get(str(who), {}).values(), key=lambda u: -u["last"])
    mine = mine[:1] + sorted(mine[1:], key=lambda u: (-u["n"], -u["last"]))
    ideas = {}
    for text in [*(u["text"] for u in mine), *IDEAS]:
        ideas.setdefault(_same(text), text)
    return list(ideas.values())[:6]


def book_names(who):
    """The nicknames and contacts this person set up, so the talk button spells them right."""
    book = config.load("contacts.json").get(who, {})
    return sorted({*book, *book.values()})[:40] if isinstance(book, dict) else []


def settings(who):
    mine = choices(who)
    options = [{"id": "home", "title": home_name() or "AI at home (not set up)"}] + [{"id": b, "title": PAID[b][0]} for b in PAID]
    sites = {"claude": "platform.claude.com", "chatgpt": "platform.openai.com"}
    keys = [{"id": f"key.{b}", "kind": "secret", "title": f"{PAID[b][0]} API key", "value": "saved" if key(who, b) else None,
             "detail": f"Saved. {PAID[b][0]} is ready to use." if key(who, b) else f"Make one at {sites[b]}"} for b in PAID]
    return {"sections": [
        {"title": "Who does the work", "rows": [{"id": "brain", "kind": "choice", "title": "AI", "value": mine["brain"], "quick": True, "options": options}],
         "footer": "The AI at home runs on your PC and is free. Claude and ChatGPT can take on longer jobs. They are sent your request and "
                   "the text on the screens Jarvis works through. The emails it reads always stay with the AI at home."},
        {"title": "Text messages", "rows": [{"id": "texts", "kind": "choice", "title": "When a text is ready", "value": mine["texts"], "options": [
            {"id": "ask", "title": "Ask me first"}, {"id": "send", "title": "Just send clear ones"}]}],
         "footer": "A clear one names a contact and the exact words, and both are checked on the screen right before Send."},
        {"title": "Your keys", "rows": keys,
         "footer": "Kept encrypted on your PC and never sent back here. API use is billed by the company, apart from your Claude or ChatGPT plan."},
        {"title": "Spending limits, in dollars", "rows": [
            {"id": "job_limit", "kind": "number", "title": "One job", "value": f"{mine['job_limit']:.2f}"},
            {"id": "month_limit", "kind": "number", "title": "Each month", "value": f"{mine['month_limit']:.2f}"},
            {"id": "spent", "kind": "info", "title": "Used this month", "value": money(spent(who))}],
         "footer": "Jarvis stops at either limit. The last step can go a few cents over."}],
        "suggestions": suggestions(who),
        "hints": ["Jarvis", "YouTube", "Apple Music", *book_names(who)]}


def change(who, id, value):
    value = str(value).strip()
    if id == "brain":
        if value != "home" and value not in PAID:
            raise Refused("I don't know that one.")
        new = value
    elif id == "texts":
        if value not in ("ask", "send"):
            raise Refused("Pick one of the two.")
        new = value
    elif id in ("job_limit", "month_limit"):
        try:
            new = round(float(value.lstrip("$").replace(",", ".")), 2)
        except ValueError:
            raise Refused("Type an amount in dollars, like 2.50.")
        if not 0.05 <= new <= 200:                      # also refuses "nan"
            raise Refused("Pick an amount between $0.05 and $200.")
    elif id.removeprefix("key.") in PAID and id.startswith("key."):
        brain = id.removeprefix("key.")
        if value:
            if not re.fullmatch(r"[\x21-\x7e]{20,400}", value):
                raise Refused("That doesn't look like an API key. Copy it again, all of it.")
            check(brain, value)
        set_key(who, brain, value)
        if not value and choices(who)["brain"] == brain:
            return change(who, "brain", "home")
        return settings(who)
    else:
        raise Refused("That can't be changed.")
    book = _read("choices.json")
    book.setdefault(who, {})[id] = new
    _write("choices.json", book)
    return settings(who)


# ---- Asking them

def client(brain, secret, **more):
    if brain == "claude":
        import anthropic
        return anthropic, anthropic.Anthropic(api_key=secret, **more)
    import openai
    return openai, openai.OpenAI(api_key=secret, **more)


def check(brain, secret):
    """Try a new key on something free, before it is kept."""
    name = PAID[brain][0]
    lib, it = client(brain, secret, timeout=15, max_retries=1)
    try:
        it.models.retrieve(PAID[brain][1])
    except (lib.AuthenticationError, lib.PermissionDeniedError):
        raise Refused(f"{name} didn't accept that key. Copy it again, all of it.")
    except lib.NotFoundError:
        raise Refused(f"That key works, but it can't use {PAID[brain][1]} yet. Check the account's billing.")
    except lib.APIError:
        raise Refused(f"I couldn't reach {name} to check the key. Try again in a minute.")


def _claude(it, model, system, words):
    r = it.beta.messages.create(model=model, max_tokens=ROOM, system=system, messages=[{"role": "user", "content": words}],
                                output_config={"effort": "low"}, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    text = "\n".join(b.text for b in r.content if b.type == "text")
    price = None if r.model.startswith(model) else FALLBACK
    return text, r.usage.input_tokens, r.usage.output_tokens, price, "it declined" if r.stop_reason == "refusal" else None


def _chatgpt(it, model, system, words):
    r = it.responses.create(model=model, instructions=system, input=words, reasoning={"effort": "low"}, max_output_tokens=ROOM, store=False)
    return r.output_text, r.usage.input_tokens, r.usage.output_tokens, None, None


def ask(who, brain, messages, job):
    """One step. job["spent"] adds up across a job. The same answer shape as home_ai.ask: {"text"} or {"error"}."""
    name, model, cost_in, cost_out = PAID[brain]
    mine = choices(who)
    if job.get("spent", 0) >= mine["job_limit"]:
        return {"error": f"this job reached your {money(mine['job_limit'])} limit"}
    if stuck := (f"no {name} key" if not key(who, brain) else
                 f"you reached your {money(mine['month_limit'])} for this month" if spent(who) >= mine["month_limit"] else None):
        return {"error": stuck}
    lib, it = client(brain, key(who, brain), timeout=90, max_retries=2)
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    words = "\n\n".join(m["content"] for m in messages if m["role"] != "system")
    try:
        text, used_in, used_out, price, declined = (_claude if brain == "claude" else _chatgpt)(it, model, system, words)
    except lib.AuthenticationError:
        return {"error": f"{name} didn't accept your key. Check it in Settings"}
    except lib.RateLimitError as e:
        broke = "quota" in str(e).lower() or "credit" in str(e).lower()
        return {"error": f"your {name} account is out of credit" if broke else f"{name} is busy"}
    except lib.APIStatusError as e:
        return {"error": f"your {name} account is out of credit" if "credit" in str(e).lower() else f"{name} answered HTTP {e.status_code}"}
    except lib.APIError as e:
        return {"error": f"I couldn't reach {name} ({type(e).__name__})"}
    cost_in, cost_out = price or (cost_in, cost_out)
    dollars = (used_in * cost_in + used_out * cost_out) / 1e6
    job["spent"] = job.get("spent", 0) + dollars
    _spend(who, dollars)
    return {"error": f"{name}: {declined}"} if declined else {"text": text} if text.strip() else {"error": f"{name} gave an empty answer"}
