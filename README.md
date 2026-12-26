<div align="center">

# Jarvis Phone

**Ask in plain words. Your own PC uses your iPhone for you.**

Made by **Eric Murillo** and **Shanon Hamilton**

Also from Eric: [Aiden Voice Studio](https://apps.apple.com/us/app/aiden-voice-studio/id6841248258) on the App Store

<a href="https://github.com/ericmurillo83-lang/jarvis-phone/releases/download/promo-video/Jarvis-Phone-Promo.mp4"><img src="docs/images/promo.webp" width="720" alt="Clips from the promo video: the robot dives into an iPhone, does math, throws a dance party, and grills a steak"></a>

**[▶ Get the full video, with sound](https://github.com/ericmurillo83-lang/jarvis-phone/releases/download/promo-video/Jarvis-Phone-Promo.mp4)** (1:35, 53 MB)

### The real thing, on a real iPhone

<img src="docs/images/demo.webp" width="300" alt="A screen recording: the robot jumps into the phone, works out 47 times 23 in Calculator, plays a song in Apple Music, opens a YouTube video, and lets go of the phone">

*"What is 47 times 23, then play Self Care by Mac Miller, then find a Guga Foods video on YouTube."*

<sub>A real iPhone. The waits are shortened.</sub>

</div>

Jarvis opens the apps, taps, types, finishes, and lets go. It works out on 5G with no cable. The thinking can happen on your own PC, for free.

**Where your screen goes is up to you:**
- **With the AI at home,** what's on your screen stays between your iPhone and your PC.
- **With Claude or ChatGPT,** your request and the text on the screens Jarvis works through are sent to the company you picked. Your emails are never sent to them.

<div align="center">
<img src="docs/images/ready.png" width="230" alt="The Jarvis app, ready for a request"> <img src="docs/images/typing.png" width="230" alt="The robot types along while you type"> <img src="docs/images/inside.png" width="230" alt="The robot working inside the phone, with a big Stop button">
</div>

> [!NOTE]
> This is a beta. Jarvis works on our own two iPhones, both on iOS 27. The step-by-step setup is brand new: its parts are tested, but nobody has gone through all of it on an iPhone yet. If you try it, please [tell us how it went](../../issues).

## What you need

| | |
|---|---|
| **A Windows 10 or 11 PC** | It stays on and does the work. |
| **An iPhone, set to English** | Tested on iOS 27. Made for iOS 18 and newer, but the older versions haven't been tried yet. |
| **A cable** | For setup, and after each phone restart. |
| **An Apple Developer membership** | $99 a year, from Apple. Apple only lets you install your own apps for a full year this way. |
| **Tailscale** | Free. A private line between your PC and iPhone. |
| **An AI** | Gemma on your PC is free and needs a 16 GB graphics card. Or use your own Claude or ChatGPT API key. |

You don't need a Mac.

## Set it up

1. Press the green **Code** button above, then **Download ZIP**, and unzip it somewhere you'll keep it.
2. Double-click **Setup**.
3. Follow the eight steps in the window that opens.

<img src="docs/images/setup.png" alt="The setup window: the robot on the left, eight steps on the right">

You can close it and come back. Finished steps stay finished. If you get stuck, look in [Help](docs/HELP.md).

## What it can do

- **Music:** "Play Get Lucky by Daft Punk"
- **YouTube:** "Find a cooking video"
- **Texts:** "Text Mom I'm on my way". It asks before it sends.
- **Settings:** "Turn on dark mode", "What iOS version am I on?"
- **Sums, clock and weather:** "What's 58 times 12?"
- **Email:** it reads new mail to you, or writes one and leaves it open for you to send. This part is new and hasn't been tried on many phones.
- **Several things in one sentence**, in order.

Say it or type it. Tap the badge at the top of the screen any time to stop.

## What it won't do

The AI only suggests each step. The helper on your PC checks it against these rules before anything happens, whichever AI you use. Nobody outside this project has tested the rules yet, so if you find a hole, please [tell us](../../issues).

- It only opens the apps on its list. Banking, shopping and everything else is off limits.
- It's blocked from tapping buttons named things like Send, Pay, Buy, Delete or Sign Out. Those names are in English, so keep your iPhone in English.
- A text goes only to the one contact with exactly that name, and you see the words and say yes first. You can let clear ones go by themselves in the app.
- It never sends an email.
- Phone control turns off when it's done. If you turned it on yourself, it turns off after ten quiet minutes.
- It takes no screenshots and saves nothing it reads on your screen.
- It only uses a paid AI if you pick one, and stops at your spending limit.

Still, you are letting a computer use your phone. Please read [Safety](docs/SAFETY.md) first.

## How it works

<img src="docs/images/how.svg" alt="Your iPhone sends your request to your PC. The AI at home decides each step, the PC checks it, and iCTRL on the iPhone does the taps. Claude or ChatGPT is only used if you pick it.">

More in [How it works](docs/HOW_IT_WORKS.md).

## Who made it

Jarvis Phone is by **Eric Murillo** and **Shanon Hamilton**, who kept at it together until an iPhone finally did what they asked. Shanon is also on Eric's Apple developer team.

Eric's iPhone app, [Aiden Voice Studio](https://apps.apple.com/us/app/aiden-voice-studio/id6841248258), is on the App Store. It turns a short recording of your own voice into a voice that reads anything you type, right on the phone, with nothing uploaded.

## Thank you

The part that taps the screen is [iCTRL](https://github.com/OpenMinis/iCTRL) by the OpenMinis authors, in the version made for [Stardive](https://github.com/DanielOu1208/stardive) by Daniel Ou. Setup downloads it from there. Signing without a Mac is thanks to [apple-codesign](https://github.com/indygreg/apple-platform-rs), and talking to the iPhone from Windows is thanks to [pymobiledevice3](https://github.com/doronz88/pymobiledevice3).

Free to use, change and share under the [Apache 2.0 license](LICENSE). Not made by or connected with Apple, Google, Anthropic, OpenAI or Marvel.
