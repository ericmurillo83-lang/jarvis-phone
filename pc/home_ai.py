"""The free AI on this PC, through Ollama. Nothing it is asked leaves the PC."""
import httpx
import config


def ask(messages, room=160):
    """One answer: {"text"} or {"error"}."""
    model = config.get("model")
    if not model:
        return {"error": "there is no AI on this PC yet"}
    try:
        r = httpx.post(config.get("ollama") + "/api/chat", timeout=httpx.Timeout(120, connect=10), json={
            "model": model, "messages": messages, "stream": False, "think": False, "keep_alive": "30m",
            "options": {"temperature": 0, "num_predict": room, "num_ctx": 8192}})
        return {"text": r.json()["message"]["content"]} if r.status_code == 200 else {"error": f"Ollama answered HTTP {r.status_code}"}
    except (httpx.HTTPError, KeyError, ValueError) as e:
        return {"error": f"Ollama isn't answering ({type(e).__name__})"}


def models():
    """What Ollama has on this PC, or None if it isn't running."""
    try:
        return [m["name"] for m in httpx.get(config.get("ollama") + "/api/tags", timeout=5).json()["models"]]
    except (httpx.HTTPError, KeyError, ValueError):
        return None
