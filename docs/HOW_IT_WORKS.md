# How it works

1. You ask in the Jarvis app. It sends your words to the helper on your PC (`pc/hands_server.py`).
2. If the iPhone's screen is needed, the app turns on iCTRL and tells the PC to go.
3. `pc/agent.py` reads the names of what is on the screen and shows them to the AI. The AI answers with a simple step, like `tap "Appearance"`.
4. The code checks that step against the rules, does it, and looks again, until it's done.
5. Music, YouTube, texts and email are fixed steps in `pc/skills.py`. The AI only picks which one and with what words. Each checks what the screen shows before it says it worked.
6. Phone control turns off, and the app clears its badge.

## What's in here

| Folder | What |
|---|---|
| `pc/` | The helper, the agent, the AIs |
| `setup/` | The setup window and the signing |
| `ios/` | The iPhone app, in Swift. The robot is drawn in code |
| `tests/` | Checks with a pretend phone |

## Try the checks

No phone or AI needed:
```
uv venv -p 3.12 .venv
uv pip install -p .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python.exe tests\run.py
```

## Build the app yourself

Setup downloads a ready-made app that isn't signed yet, built by GitHub from this code (`.github/workflows/app.yml`). To build it on a Mac: `brew install xcodegen`, then `cd ios && xcodegen` and open the project in Xcode.
