# Help

**It stopped working after I restarted my iPhone.**
Apple switches phone control off at every restart. Plug the iPhone in, double-click **After phone restart**, then unplug it.

**"Can't reach your PC."**
Check that the PC is on and awake, and that Tailscale is on, on both. iPhones sometimes turn Tailscale off when another VPN is used.

**Windows can't see my iPhone.**
Install [Apple Devices](https://apps.microsoft.com/detail/9np83lwlpz9k), open it once, unplug the iPhone, plug it back in, unlock it and tap Trust.

**Apple didn't accept my key.**
It has to be a team key with the Admin role, not an individual key. The Issuer ID is above the list of keys. The Key ID is next to your key.

**The words "Automation Running" are on my screen.**
iOS shows that while phone control is on, and no app can hide it. It goes away when Jarvis is done.

**How do I say "Hey Jarvis"?**
On the iPhone: Settings, Accessibility, Vocal Shortcuts. Add one, pick **Talk to Jarvis**, and record yourself saying it.

**How do I teach it nicknames?**
Make a file called `contacts.json` in the `data` folder. The right side is the contact's exact name in your iPhone.
```json
{"me": {"mom": "Mary Smith", "boss": "Alex Smith"}}
```

**It says the apps expired.**
They're good for a year. Double-click Setup and run steps 4 and 5 again.

**I don't want it anymore.**
Double-click **Remove**, then delete the folder and the two apps on the iPhone.

**Something else?**
Open an issue. The reason is often in `logs\helper.log`. Don't post anything from the `data` folder.
