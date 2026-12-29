"""Saved voice shortcuts: one sentence that does several things, with no AI. They are kept in settings.json under voice_shortcuts:
[{"name": what it is called, "say": [the sentences that start it], "steps": [{"open": an app as the Start menu calls it, or a web address}]}]
Only reads and matches them; agent.py runs them. A new kind of step needs a line in STEPS here and one in Agent._step."""
import re
from . import intent as I

STEPS = {"open"}
_ends = re.compile(rf"^{I.POLITE}|(?:\s+(?:please|now|בבקשה|עכשיו))+$")
def key(s): return _ends.sub("", I.plain(s)).strip()
def taken(s): return I.wants_stop(s) or I.is_yes(s) or I.is_no(s) or I.wakes(s) or I.phone_order(s) or I.self_order(s) or I.debug_order(s) is not None or I.share_order(s) is not None

class Shortcuts:
    def __init__(self, raw):
        self.by, self.problems = {}, []         # by: {sentence: shortcut}; problems: what is wrong in settings.json, in words. One bad shortcut does not take the others with it
        if not isinstance(raw, list): self.problems.append("voice_shortcuts must be a list"); raw = []
        for n, s in enumerate(raw, 1):
            try: s = self._read(s)
            except ValueError as e: self.problems.append(f"Voice shortcut {n}: {e}"); continue
            self.by.update((key(p), s) for p in s["say"])

    def _read(self, s):
        if not isinstance(s, dict): raise ValueError("it must look like {\"name\": ..., \"say\": [...], \"steps\": [...]}")
        name, say, steps = s.get("name"), s.get("say"), s.get("steps")
        if not isinstance(name, str) or not name.strip(): raise ValueError("it has no name")
        if not isinstance(say, list) or not say or not all(isinstance(p, str) and key(p) for p in say): raise ValueError(f"{name}: \"say\" must be a list of sentences")
        for p in say:
            if taken(p): raise ValueError(f"{name}: “{p}” already means something else to Glide")
            if key(p) in self.by: raise ValueError(f"{name}: “{p}” already starts {self.by[key(p)]['name']}")
        if not isinstance(steps, list) or not steps: raise ValueError(f"{name}: it has no steps")
        for x in steps:
            if not isinstance(x, dict) or len(x) != 1 or not STEPS & set(x) or not all(isinstance(v, str) and v.strip() for v in x.values()): raise ValueError(f"{name}: a step must look like {{\"open\": \"Notepad\"}}")
        return {"name": name.strip(), "say": say, "steps": [dict(x) for x in steps]}

    def find(self, text):
        """The shortcut this whole sentence starts, or None. The words must be the saved ones: a near miss goes to Claude."""
        return self.by.get(key(text))
    def begins(self, text):
        """Could this still become one of the sentences? Then nothing may start on half of it."""
        k = key(text); return bool(k) and any((p + " ").startswith(k + " ") for p in self.by)
    def complete(self, text):
        """It is one, and no longer one starts with the same words."""
        k = key(text); return k in self.by and not any(p.startswith(k + " ") for p in self.by)
