# Safety

Jarvis can use your iPhone. That is the point, and also the risk. Here is what protects you and what doesn't.

## What protects you

- **Three locks.** Only a device on your own Tailscale network can reach your PC. Your PC only listens to an iPhone you linked. Your iPhone only lets in a PC you allowed.
- **A short list of apps.** Settings, Calculator, Clock, Weather, and fixed steps for Music, YouTube, Messages and Mail. The list is in `pc/agent.py`.
- **Risky buttons are blocked by name,** like Send, Pay and Delete. The names are in English, so this doesn't protect an iPhone set to another language.
- **You can stop it any time.** Tap the badge, press Stop in the app, or hold the volume-down button (that last one needs home Wi-Fi or the cable).
- **It lets go.** Phone control turns off after every job, and after ten quiet minutes if you turned it on yourself.

## What to know

- **Someone holding your unlocked iPhone** can ask Jarvis for things, just like they could do them by hand.
- **Your PC matters.** Anyone who can use your Windows account can use Jarvis. Lock your PC.
- **"Just send clear ones"** in the app lets clear texts go out without asking you. It's off until you turn it on.
- **The AI at home** runs on your PC. What it reads stays there.
- **Claude or ChatGPT**, if you pick one, is sent three things: what you asked (with the words of any text or email you dictate), the text and button names on the Settings, Calculator, Clock and Weather screens it works through, and what Jarvis has done so far, like the song it found. Settings can show your name. The emails Jarvis reads are never sent to them, and no pictures of your screen are.
- **Your voice** is turned into words on the iPhone if it can do that itself. If not, Apple does it.
- **Songs** are looked up in Apple's public music list, whichever AI you use.
- **Suggestions:** your last 40 short requests are kept on your PC so the app can suggest them. Texts and written emails are never kept.
- **These rules are new.** They have their own checks in `tests/`, but nobody outside this project has tested them yet.
- **An AI can be wrong.** It can misread a screen or stop halfway. Check anything that matters.

## Where your secrets are

| What | Where |
|---|---|
| Your Apple key and signing key | Windows Credential Manager |
| Claude and ChatGPT keys | Windows Credential Manager |
| The key that lets your PC use your iPhone | `.ictrl\token.json` in your Windows user folder |
| The iPhone's key to your PC | The iPhone's Keychain. The PC keeps only a fingerprint of it |

None of them are in this folder. The `data` folder does hold things like contact nicknames, so don't share it.

Setup only adds to your Apple account. It never deletes or revokes anything there.

## Found a hole?

Please use **Report a vulnerability** under the Security tab, not a public issue.
