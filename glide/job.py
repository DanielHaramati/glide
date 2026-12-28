"""What a task has to remember to finish a long job: its checklist, facts it noted, and whether it is still getting anywhere.
Pure bookkeeping, no I/O."""
import base64, io
from collections import deque

PATIENCE = 8        # this many rounds without any progress and it gives up
NUDGE = 3           # every this many, it is told to try another way

def tidy(steps):
    """['press down', 'press down', 'type x'] -> ['press down x2', 'type x']"""
    out = []
    for s in steps:
        if out and out[-1][0] == s: out[-1][1] += 1
        else: out.append([s, 1])
    return [s + (f" x{n}" if n > 1 else "") for s, n in out]

def look(img):
    """A small grey copy of a screenshot, to tell whether anything on it changed."""
    try:
        import numpy as np
        from PIL import Image
        return np.asarray(Image.open(io.BytesIO(base64.b64decode(img))).convert("L").resize((320, 180)), dtype=np.int16)
    except Exception: return img
def alike(a, b):
    if type(a) is str or type(b) is str: return type(a) is type(b) and a == b
    return int((abs(a - b) > 20).sum()) <= 6         # a blinking text cursor is not progress

class Job:
    def __init__(self):
        self.todo, self.memos, self.stall, self.ticked = [], [], 0.0, False       # todo: [[words, done]]
        self.seen = deque(maxlen=12)            # the last rounds: (how it looked, what was done)

    def plan(self, items):
        old = {w: d for w, d in self.todo}
        self.todo = [[w, old.get(w, False)] for w in dict.fromkeys(items)][:20]
    def tick(self, nums):
        bad = [n for n in nums if not 0 < n <= len(self.todo)]
        for n in nums:
            if n not in bad and not self.todo[n - 1][1]: self.todo[n - 1][1] = self.ticked = True
        return bad
    def left(self): return [w for w, d in self.todo if not d]
    def lines(self): return "Checklist: " + "  ".join(f"{i}.[{'x' if d else ' '}] {w}" for i, (w, d) in enumerate(self.todo, 1)) if self.todo else ""

    def round(self, before, acts, waited=False):
        """After each round. before: `look` of the screen it started from; acts: what was done, in words. Returns how long it has been stuck."""
        acts = tuple(acts); same = [s for s in self.seen if s[1] == acts]
        # the same thing on the same screen as a moment ago, or the very same thing a dozen times running (a video hides that nothing changes)
        again = any(alike(before, s[0]) for s in same) or bool(acts) and len(same) == self.seen.maxlen
        self.stall = 0.0 if self.ticked or not again else self.stall + (0.25 if waited and not acts else 1)
        self.ticked = False; self.seen.append((before, acts))
        return self.stall
    def nudge(self): return self.stall >= NUDGE and self.stall % NUDGE == 0

def unfinished(steps, job, why):
    """How a job that ended early is remembered, so 'continue' can pick it up."""
    return "NOT FINISHED (" + why + "). Done: " + ("; ".join(tidy(steps)[-15:]) or "nothing") + (". Still to do: " + "; ".join(job.left()) if job.left() else "") + (". Notes: " + " | ".join(job.memos) if job.memos else "")
