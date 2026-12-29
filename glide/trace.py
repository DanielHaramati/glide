"""Debug mode: a see-through panel with everything Glide hears, in which language, whether it took it as meant for it, and what Claude answered.
`Trace` turns the lines of the log into rows and draws them. No windows and no clock in here, like show.py."""
from collections import deque
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainterPath
from .gl import Words, font
from .rig import Spring, ease

W, H, PAD = 500, 470, 24           # the window; the glass leaves room for its shadow
ROOM = W - 2 * PAD - 36
LOOK = {"said": (14, "#ffffff", 1), "or": (12, "#ffffff", .5), "haiku": (12, "#ffb3e2", .95), "problem": (12, "#ffc56b", 1), "info": (12, "#ffffff", .55)}
GOOD, BAD, WAIT = QColor("#7ff0b2"), QColor("#ff8a7a"), QColor(255, 255, 255, 130)
NAMES = {"he": "Hebrew", "en": "English"}

class Row:
    def __init__(self, kind, text, now):
        px, colour, self.al = LOOK[kind]; self.kind, self.text, self.t, self.state, self.lang = kind, text[:400], now, "", ""; self.colour = QColor(colour)
        self.words = Words(self.text, font(px, QFont.Weight.Medium if kind == "said" else QFont.Weight.Normal), ROOM - (0 if kind == "said" else 14)); self.h = self.words.h + (26 if kind == "said" else 5)

class Trace:
    def __init__(self): self.rows, self.live, self.lang, self.changed, self.words, self.shift, self.dim = deque(maxlen=40), "", "", -9.0, None, Spring(0, 3.2, 1), Spring(1, 4, 1)
    def last(self): return next((r for r in reversed(self.rows) if r.kind == "said"), None)
    def add(self, kind, text, now):
        if not text.strip(): return None
        r = Row(kind, text, now); self.rows.append(r); self.shift.x += r.h; self.changed = now; return r
    def feed(self, a, now):
        """a: the parts of one line of the log, as words."""
        k, rest = a[0], " ".join(a[1:]).strip()
        if k == "live:":
            if rest != self.live: self.live, self.changed = rest, now; self.words = Words(rest[-160:], font(14), ROOM - 18) if rest else None
        elif k == "language:": self.lang = rest
        elif k == "heard:":
            said, _, other = rest.partition(" | or: "); self.live, self.words = "", None; r = self.add("said", said, now) or self.add("said", other, now)
            if r: r.lang = self.lang
            if r and said and other: self.add("or", "or: " + other, now)
            self.changed = now
        elif k == "for me?":
            if not rest.endswith("..."): self.mark("for Claude" if rest.startswith("yes") else "ignored: did not sound meant for Claude", now)
        elif k == "ignored:": self.mark("ignored: " + rest, now)
        elif k == "command:" or k == "added to task": self.mark("for Claude", now)
        elif k.endswith(("claude:", "strong:", "haiku:")): self.add("haiku", rest, now)
        elif k.endswith("problem:") or k in ("error:", "judge failed:"): self.add("problem", rest, now)
        elif k in ("asleep", "awake"): self.add("info", k, now)
    def mark(self, what, now):
        r = self.last()
        if r and now - r.t < 20: r.state = what; self.changed = now
    @staticmethod
    def tongue(lang):
        """'he (he 0.97 en 0.01)' -> 'Hebrew 97%'"""
        p = lang.replace("(", " ").replace(")", " ").split()
        if p[1:] == ["chosen"]: return NAMES.get(p[0], p[0])
        try: return f"{NAMES.get(p[0], p[0])} {round(100 * float(p[p.index(p[0], 1) + 1]))}%"
        except (ValueError, IndexError): return ""
    def moving(self, now): return now - self.changed < 1 or bool(self.live) or not self.shift.calm or not self.dim.calm
    def step(self, dt, under): self.dim.to = .22 if under else 1; self.shift.to = 0; self.shift.step(dt); self.dim.step(dt)     # under: the pointer is over it, so let the user see what is below
    def paint(self, c, now, mode=""):
        a = max(0, min(1, self.dim.x)); g = QRectF(PAD, PAD, W - 2 * PAD, H - 2 * PAD); c.box(g.x(), g.y(), g.width(), g.height(), 18, a, .12, .93); p = c.painter(); white = lambda k: QColor(255, 255, 255, round(255 * k))
        p.setOpacity(a); p.setFont(font(13, QFont.Weight.DemiBold)); p.setPen(white(1)); top = QRectF(g.x() + 18, g.y() + 10, g.width() - 36, 22); p.drawText(top, Qt.AlignLeft | Qt.AlignVCenter, "Debug"); p.setFont(font(12)); p.setPen(white(.6)); p.drawText(top, Qt.AlignRight | Qt.AlignVCenter, mode)
        clip = QPainterPath(); clip.addRect(QRectF(g.x(), g.y() + 38, g.width(), g.height() - 50)); p.setClipPath(clip); x, y = g.x() + 18, g.bottom() - 14
        place = lambda w, left, room: left + room - w.w if w.rtl else left
        if self.words:
            y -= self.words.h; p.setOpacity(a * .75); self.words.draw(p, place(self.words, x + 18, ROOM - 18), y, 1e9); p.setPen(Qt.NoPen); p.setBrush(QColor("#ff5cb8")); p.setOpacity(a * (.55 + .45 * abs((now * 1.4) % 2 - 1))); p.drawEllipse(QRectF(x, y + 6, 8, 8)); y -= 12
        elif not self.rows: p.setOpacity(a * .6); p.setFont(font(13)); p.setPen(white(1)); p.drawText(QRectF(x, y - 30, ROOM, 24), Qt.AlignLeft, "Say something. What I hear shows up here.")
        y += max(0, self.shift.x)
        for r in reversed(self.rows):
            y -= r.h
            if y + r.h < g.y() + 30: break
            k = ease((now - r.t) / .25) * a; said = r.kind == "said"; p.setOpacity(k * r.al)
            if said:
                r.words.draw(p, place(r.words, x, ROOM), y + 6, 1e9, r.colour); p.setFont(font(11, QFont.Weight.DemiBold)); p.setOpacity(k); line = QRectF(x, y + 6 + r.words.h, ROOM, 16); right = Qt.AlignRight if r.words.rtl else Qt.AlignLeft
                bits = [(self.tongue(r.lang), WAIT), (r.state, GOOD if r.state.startswith("for") else BAD)]; bits = [b for b in bits if b[0]]; m = p.fontMetrics(); full = sum(m.horizontalAdvance(t) + 12 for t, _ in bits) - 12; bx = line.right() - full if right == Qt.AlignRight else line.x()
                for t, col in bits: p.setPen(col); p.drawText(QRectF(bx, line.y(), ROOM, 16), Qt.AlignLeft | Qt.AlignVCenter, t); bx += m.horizontalAdvance(t) + 12
            else: r.words.draw(p, place(r.words, x + 14, ROOM - 14), y + 2, 1e9, r.colour)
        p.end()
