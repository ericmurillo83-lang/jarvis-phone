"""After the iPhone was restarted: plug it in once and run this. Then unplug it again."""
import steps

steps.say = lambda words: print("  " + words + "...", flush=True)
try:
    steps.wake()
    print("\n  Done. You can unplug the iPhone.\n")
except steps.Problem as e:
    print("\n  " + str(e) + "\n")
