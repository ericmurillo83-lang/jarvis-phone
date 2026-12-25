"""Turn an iCTRL page_source reply into the numbered element list Stardive shows a model.

A Python port of parts of Stardive's ElementList.swift and ActionPrompt.swift
(Copyright 2026 Daniel Ou, Apache License 2.0, see ios/LICENSES), with changes.
"""
import re

LISTED = {"Button", "Key", "Cell", "Link", "Switch", "Toggle", "TextField", "SecureTextField",
          "SearchField", "TextView", "Slider", "Icon", "MenuItem", "MenuButton", "Tab",
          "StaticText", "Image"}
VALUED = {"StaticText", "TextField", "SecureTextField", "SearchField", "TextView", "Slider"}
LINE = re.compile(r"^(\s*)(\w+),?(.*?)\{\{(-?[\d.]+), (-?[\d.]+)\}, \{(-?[\d.]+), (-?[\d.]+)\}\}")


def _field(text, name):
    m = re.search(name + r": '((?:[^'\\]|\\.|'(?!\s*(?:,|$)))*)'", text)
    return " ".join(m.group(1).split()) if m else ""


def _label(kind, label, value):
    if kind in ("Switch", "Toggle") and label and value:
        return f"{label} ({'on' if value == '1' else 'off' if value == '0' else value})"
    if kind in VALUED and value and value != label:
        return f"{label} ({value})" if label else value
    return label


def _clip(f, w, h):
    x0, y0, x1, y1 = max(f[0], 0), max(f[1], 0), min(f[0] + f[2], w), min(f[1] + f[3], h)
    return (x0, y0, x1 - x0, y1 - y0)


def _inside(a, b):
    return b[0] <= a[0] and b[1] <= a[1] and a[0] + a[2] <= b[0] + b[2] and a[1] + a[3] <= b[1] + b[3]


def from_source(source, width, height):
    out, parents = [], []
    for raw in source.splitlines():
        m = LINE.match(raw)
        if not m:
            continue
        depth, kind, meta = len(m.group(1)), m.group(2), m.group(3)
        frame = tuple(float(m.group(i)) for i in range(4, 8))
        while parents and parents[-1]["depth"] >= depth:
            parents.pop()
        label, ident, value = _field(meta, "label"), _field(meta, "id"), _field(meta, "value")
        me = {"depth": depth, "frame": frame, "listed": None, "item": None}
        parents.append(me)
        if kind not in LISTED:
            continue
        vis = _clip(frame, width, height)
        shown = _label(kind, label, value)
        if shown and re.search(r"\bSelected\b", re.sub(r"'(?:[^'\\]|\\.)*'", "", meta + raw[m.end():])):
            shown += " (selected)"
        if vis[2] < 4 or vis[3] < 4 or not (shown or ident):
            continue
        around = [p for p in parents[:-1] if p["listed"] is not None and _inside(frame, p["frame"])]
        if kind == "Image" and around:
            if label == "Selected" or ident.startswith("checkmark"):      # which choice is on
                item = around[-1]["item"]
                if not item["label"].endswith("(selected)"):
                    item["label"] += " (selected)"
            continue
        if kind == "StaticText" and label and any(
                label == p["listed"] or label in p["listed"].split(", ") for p in around):
            continue
        if any(e["label"] == shown and e["frame"] == vis for e in out):
            continue
        out.append({"n": len(out) + 1, "kind": kind, "label": shown, "id": ident, "frame": vis})
        me["listed"], me["item"] = label, out[-1]
    return _add_missing_keys(out)


def _add_missing_keys(out):
    """iOS sometimes leaves one or two keypad keys out of its tree. List the gaps."""
    grids = {}
    for e in out:
        if e["kind"] == "Key":
            grids.setdefault((round(e["frame"][2]), round(e["frame"][3])), []).append(e)
    for (w, h), grid in sorted(grids.items()):
        if len(grid) < 5:
            continue
        cols = sorted({round(e["frame"][0]) for e in grid})
        rows = sorted({round(e["frame"][1]) for e in grid})
        if len(cols) < 2 or len(rows) < 2:
            continue
        gaps = [(x, y) for y in rows for x in cols if not any(
            e["frame"][0] <= x + w / 2 <= e["frame"][0] + e["frame"][2]
            and e["frame"][1] <= y + h / 2 <= e["frame"][1] + e["frame"][3] for e in out)]
        if len(gaps) <= 2:
            for x, y in gaps:
                out.append({"n": len(out) + 1, "kind": "Key", "label": "unlabelled key", "id": "",
                            "frame": (x, y, w, h)})
    return out


def made_up(rows):
    """(kind, label, x, y, w, h) rows for a screen we invented."""
    return [{"n": i, "kind": k, "label": t, "id": "", "frame": (x, y, w, h)}
            for i, (k, t, x, y, w, h) in enumerate(rows, 1)]


def center(e):
    x, y, w, h = e["frame"]
    return round(x + w / 2), round(y + h / 2)


def user_text(instruction, elements, app, unfinished=False, keyboard=False, history=(),
              width=440, height=956):
    head = "Instruction (unfinished, the user is still speaking)" if unfinished else "Instruction"
    lines = [f"{head}: {instruction}"]
    if history:
        lines += ["Steps already taken:"] + list(history)
    else:
        lines.append("Steps already taken: none")
    lines.append(f"Screen: {width}x{height} points, app {app}" + (", keyboard up" if keyboard else ""))
    lines.append("Elements:")
    for e in elements:
        x, y = center(e)
        hint = ""
        if e["kind"] == "Button" and e["label"] and (x < width / 3 or x > width * 2 / 3) \
                and (y < height / 3 or y > height * 2 / 3):
            hint = f" [{'top' if y < height / 2 else 'bottom'} {'left' if x < width / 2 else 'right'}]"
        name = e["label"] or e["id"]
        quoted = ' "' + name.replace('"', '\\"') + '"' if name else ""
        lines.append(f"{e['n']} {e['kind']}{quoted} at {x},{y}{hint}")
    return "\n".join(lines)
