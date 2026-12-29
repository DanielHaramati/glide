"""What you see: the icon with the parachutist, the pill and card under it, and, while it works, him flying around the screen.
No windows and no clock in here (tick gets the time), so the whole show can be tested off-screen."""
import math
from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainterPath, QPen, QTextLayout, QTextOption
from . import rig
from .gl import Words, font, _rtl
from .rig import CORAL, PINK, PLUM, ROSE, Spring, ease, mix, out, turn_to

W, H, S = 560, 500, 36          # the small window at the top; half the icon's size
MID, EDGE = W / 2, 70           # where the icon sits in it
WHITE = QColor("white")
def white(a): return QColor(255, 255, 255, round(255 * max(0, min(1, a))))
def sunset(r, a=1.0):
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    for k, c in ((0, PINK), (.5, ROSE), (1, CORAL)): c = QColor(c); c.setAlphaF(a); g.setColorAt(k, c)
    return g

def beside(target, w, h, area, taken=(), gap=16):
    """Where a w x h box goes: next to the target, on the screen, not over the target or another box."""
    cx, cy = target.center().x(), target.center().y(); best = None
    spots = [(target.right() + gap, cy - h // 2), (target.left() - gap - w, cy - h // 2), (cx - w // 2, target.bottom() + gap), (cx - w // 2, target.top() - gap - h),
             (target.right() + gap, target.bottom() + gap), (target.left() - gap - w, target.bottom() + gap)]
    for x, y in spots:
        for dy in (0, h + 8, -h - 8, 2 * h + 16, -2 * h - 16):
            r = QRect(max(area.left() + 4, min(x, area.right() - w - 4)), max(area.top() + 4, min(y + dy, area.bottom() - h - 4)), w, h)
            bad = 3 * r.intersects(target) + 2 * sum(r.intersects(o) for o in taken) + abs(r.y() - y) / 1000 + (abs(r.x() - x) + abs(dy)) / 1000
            if best is None or bad < best[0]: best = (bad, r)
    return best[1]

class Trail:
    """Light left behind by something that moves."""
    LIFE = 0.62
    def __init__(self): self.p = []
    def add(self, x, y, now, dt):
        if self.p and math.hypot(x - self.p[-1][0], y - self.p[-1][1]) < 1.5: return
        v = math.hypot(x - self.p[-1][0], y - self.p[-1][1]) / max(dt, .004) if self.p and now - self.p[-1][2] < .1 else 0
        self.p.append((x, y, now, min(1.0, v / 800)))
    def step(self, now): self.p = [q for q in self.p if now - q[2] < self.LIFE]
    def points(self, now):
        if len(self.p) < 2: return []
        q = self.p[::-1]; step = max(1, math.ceil(len(q) / 31)); q = q[::step] + ([q[-1]] if (len(q) - 1) % step else [])
        return [(x, y, (now - t) / self.LIFE, v) for x, y, t, v in q[:32]]

class Note:
    """A comment beside something: a dot lands, grows into a box while the words type themselves, then an arrow and a ring point at the subject."""
    F = None
    def __init__(self, target, text, area, taken, ring, now):
        Note.F = Note.F or font(15, QFont.Weight.Medium); self.target, self.text, self.ring, self.t0, self.dead, self.hover = target, text[:400], ring, now, 0.0, Spring(0, 5, .9)
        self.words = Words(self.text, self.F, 268); w, h = math.ceil(self.words.w) + 30, math.ceil(self.words.h) + 20; self.end = beside(target, max(w, 44), h, area, taken)
        self.w, self.h = Spring(16, 4.2, .72), Spring(16, 4.2, .78); self.speed = max(34, len(self.text) / 1.5); self.life = max(8, min(40, 4 + .09 * len(self.text)))
    def shut(self, now=None): self.dead = self.dead or (now or self.t0) or 1e-9
    def gone(self, now): return bool(self.dead) and now - self.dead > .22
    def step(self, now, dt):
        if not self.dead and now - self.t0 > self.life + len(self.text) / self.speed: self.dead = now
        n = self.n(now); w, h = self.words.extent(int(n)); full = n >= len(self.text)
        if n > 0: self.w.to, self.h.to = (self.end.width(), self.end.height()) if full else (max(40, w + 50), max(36, h + 20))
        self.w.step(dt); self.h.step(dt); self.hover.step(dt)
    def n(self, now): return max(0.0, (now - self.t0 - .2) * self.speed)
    def box(self):
        w, h = min(self.w.x, self.end.width() + 3), min(self.h.x, self.end.height() + 3); return QRectF(self.end.right() + 1 - w if self.words.rtl else self.end.x(), self.end.y(), w, h)
    def perch(self, screen):
        """Where he hovers while the comment is written: off the box's far side, never over the subject."""
        e, t = QRectF(self.end), QRectF(self.target); side = e.right() + 32 if e.center().x() >= t.center().x() else e.left() - 32
        if screen.left() + 26 < side < screen.right() - 26: return side, e.center().y() + 6
        return e.center().x(), (e.bottom() + 46 if e.center().y() >= t.center().y() and e.bottom() + 80 < screen.bottom() else e.top() - 34)
    def alpha(self, now): return 1 - out((now - self.dead) / .2) if self.dead else 1.0
    def glass(self, c, now):
        b = self.box(); k = self.alpha(now); a = ease((now - self.t0 - .13) / .12); s = .94 + .06 * k; m = b.center()
        c.box(m.x() - b.width() * s / 2, m.y() - b.height() * s / 2, b.width() * s, b.height() * s, 15, a * k, .55, .93)
    def paint(self, p, now, px):
        age, k = now - self.t0, self.alpha(now); n = self.n(now); b = self.box(); p.save(); p.setOpacity(k); typed = len(self.text) / self.speed + .2
        if self.ring:           # the ring draws itself around the subject
            q = out((age - .12) / .55)
            if q > 0:
                r = QRectF(self.target).adjusted(-3, -3, 3, 3); path = QPainterPath(); path.addRoundedRect(r, 10, 10); length = path.length()
                for w, col in ((5.4, white(.85)), (3.0, QBrush(sunset(r)))):
                    pen = QPen(col, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                    if q < 1: pen.setDashPattern([max(.01, length * q / w), length / w + 2])
                    p.strokePath(path, pen)
        q = out((age - .3) / .4)
        if q > 0: self.arrow(p, b, q)
        p.setClipPath(_round(b.adjusted(1, 1, -1, -1), 14)); self.words.draw(p, (self.end.right() + 1 - 15 - self.words.w) if self.words.rtl else self.end.x() + 15, self.end.y() + 10, n); p.setClipping(False)
        # the round caret: leads the words, then hops off
        x, y = self.words.tip(int(n)); x += (self.end.right() + 1 - 15 - self.words.w) if self.words.rtl else self.end.x() + 15; d = -1 if self.words.rtl else 1
        x += 9 * d; y += self.end.y() + 10; r = 6.0 * (1.35 - .35 * ease(age / .25)) * ease(age / .1); a = 1.0; late = age - typed
        if n <= 0: x, y = self.end.x() + 18 if d > 0 else self.end.right() - 17, self.end.y() + 18
        if late > 0: hop = out(late / .32); x = mix(x, (b.right() + 13) if d > 0 else b.left() - 13, hop); a = 1 - ease((late - .22) / .2); r *= 1 - .35 * ease((late - .2) / .22)
        if a > 0:
            p.setOpacity(k * a); e = QRectF(x - r, y - r, 2 * r, 2 * r); p.setPen(Qt.NoPen)
            if n <= 0 or late > .1: p.setBrush(white(.9)); p.drawEllipse(e.adjusted(-1.6, -1.6, 1.6, 1.6))
            p.setBrush(sunset(e)); p.drawEllipse(e)
        h = self.hover.x
        if h > .02:             # a small x to close it
            p.setOpacity(k * h); m = QPointF(b.left() + 3, b.top() + 3); r = 9 * (.7 + .3 * h); p.setPen(Qt.NoPen); p.setBrush(WHITE); p.drawEllipse(m, r, r); p.setPen(QPen(PLUM, 1.8, Qt.SolidLine, Qt.RoundCap)); f = r * .36; p.drawLine(m + QPointF(-f, -f), m + QPointF(f, f)); p.drawLine(m + QPointF(-f, f), m + QPointF(f, -f))
        p.restore()
    def arrow(self, p, b, q):
        """A small hand-drawn looking arrow, only when there is room between the box and the subject."""
        t = QRectF(self.target); c, e = b.center(), QRectF(self.end); a = QPointF(max(e.left(), min(t.center().x(), e.right())), max(e.top(), min(t.center().y(), e.bottom())))
        z = QPointF(max(t.left() - 4, min(a.x(), t.right() + 4)), max(t.top() - 4, min(a.y(), t.bottom() + 4))); d = z - a; far = math.hypot(d.x(), d.y())
        if far < 26: return
        u = QPointF(d.x() / far, d.y() / far); a, z = a + u * 5, z - u * 7; v = QPointF(-u.y(), u.x()); mid = (a + z) / 2 + v * min(16, far * .12); path = QPainterPath(a); path.quadTo(mid, z)
        part = QPainterPath(a)
        for i in range(1, 15): part.lineTo(path.pointAtPercent(q * i / 14))
        if q > .8:
            tip = path.pointAtPercent(q); back = path.pointAtPercent(max(0, q - .08)); g = math.atan2(tip.y() - back.y(), tip.x() - back.x()); l = 9 * (q - .8) / .2
            for s in (2.55, -2.55): part.moveTo(tip); part.lineTo(tip + QPointF(math.cos(g + s) * l, math.sin(g + s) * l))
        for w, col in ((6, white(.9)), (3.2, QBrush(sunset(QRectF(a, z).normalized().adjusted(-4, -4, 4, 4))))): p.strokePath(part, QPen(col, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

def _round(r, k): q = QPainterPath(); q.addRoundedRect(r, k, k); return q

_dart = QPainterPath(QPointF(2.6, 2.6)); [_dart.lineTo(QPointF(*q)) for q in ((18.6, 8.6), (11.4, 11.4), (8.6, 18.6))]; _dart.closeSubpath()

class Show:
    def __init__(self, cfg, screen=QRect(0, 0, 1920, 1080), area=None, now=0.0):
        self.cfg, self.agent, self.listener, self.now, self.screen, self.area, self.born, self.ready = cfg, None, None, now, screen, area or screen, now, False
        self.ax, self.ay = Spring(self.area.center().x(), 2.0, .72), Spring(self.area.top() + EDGE - 22, 2.0, .72); self.home = None       # the icon's place; home: where it was before it stepped aside
        self.man = rig.Man(0.0); self.man.act("fall"); self.shade = rig.Man(1.0)            # shade: what stays in the icon while he is out
        self.pop, self.fade, self.glow, self.colour, self.level = Spring(0, 2.4, .5), Spring(0, 3, 1), Spring(.3, 2.2, .9), Spring(1, 2, 1), Spring(0, 8, .8); self.pop.to = self.fade.to = 1
        self.angle, self.pulse, self.shake, self.off = 0.0, -9.0, -9.0, Spring(0, 2.6, .6)
        # the pill or card
        self.bw, self.bh, self.ba, self.warm = Spring(40, 3.4, .74), Spring(30, 3.4, .8), Spring(0, 4.5, 1), Spring(0, 2.5, 1); self.cur, self.old, self.cut = None, None, 0.0; self.hot, self.over, self.down = {}, None, None
        self.text, self.kind, self.panel, self.until = "", None, False, 0.0; self.more, self.fold = False, Spring(0, 3.4, .9); self.flash = None; self.heard, self.voice, self.titles, self.acts, self.said = -9.0, 0.0, {}, set(), None
        self.field = {"text": "", "at": 0, "focus": False, "since": 0.0}
        # him out on the screen
        self.out, self.x, self.y, self.back = False, Spring(0, 2.3, .78), Spring(0, 2.3, .78), 1.0; self.home_k = Spring(1, 5, 1); self.left_at, self.settled = -9.0, -9.0
        self.px, self.py, self.pa, self.ps, self.turn = Spring(0, 11, .95), Spring(0, 11, .95), Spring(0, 5, 1), Spring(1, 6, .45), Spring(0, 6, .8)
        self.mark, self.wake, self.rings, self.notes = Trail(), Trail(), [], []; self.glided, self.rest, self.taken, self.holding, self.kind_at, self.doing = -9.0, None, False, False, -9.0, ""; self.asleep = self.leaving = False; self.point_at = None; self.cheer = -9.0; self.fidget = now + 14
        self.F13, self.F14, self.F15 = font(13, QFont.Weight.DemiBold), font(14), font(15); self.fps = 1

    # -- what happens -----------------------------------------------------------
    @property
    def tasks(self): return self.agent.tasks if self.agent else []
    @property
    def muted(self): return self.ready and (self.listener is None or self.listener.muted)
    def on(self, name, k):
        t = k.get("text") or ""; now = self.now; mine = bool(self.tasks)
        if name == "level": self.voice = k["v"]
        elif name == "glide": self.glided, self.rest, self.taken = now, None, False; self.leap()
        elif name == "press": self.press(k["what"])
        elif name == "note": self.note(**k)
        elif name == "dodge": self.dodge(k["y"])
        elif name == "title": self.titles[k["task"]] = t
        elif name == "ready":
            self.ready = True; self.text = ""; self.man.open.to = 1; self.man.act("cheer"); self.cheer = now; self.pulse = now; self.say("Ready", 1.6, "check")
        elif name == "question": two = len(self.tasks) > 1; self.kind, self.panel = k["kind"], False; self.text = (f"Task {k['task']}: " if two else "") + t; self.pulse = now; self.come_home()
        elif name == "answered": self.kind, self.text = None, ""
        elif name == "phone": self.linked = k["on"]; self.say("Phone connected" if k["on"] else "Phone disconnected", 1.8, "check" if k["on"] else None); self.redo()
        elif name == "paired": self.text = "" if self.text == self.code else self.text; self.code = None
        elif name == "code" and not self.kind: self.code = self.text = f"Open Glide on your phone and type\n{t}\nIt works for 3 minutes."; self.panel, self.until, self.pulse = False, now + 180, now; self.redo()
        elif name == "asleep": self.asleep = True; self.text, self.panel = "", False; self.say("Asleep. Say Claude to wake me", 3.4); self.come_home()
        elif name == "awake": self.asleep = False; self.pulse = now; self.man.kick(34); self.cheer = now; self.say("Listening", 1.4)
        elif name == "bye": self.leaving = self.leaving or now; self.text, self.kind, self.panel = "", None, False; self.say("Bye", 1); self.clear_notes(); self.come_home()
        elif name == "stopped": self.clear_notes(); self.holding = False; self.say("Stopped" if k.get("busy") else "Nothing to stop", 1.3, "stop"); self.man.act("brake"); self.settled = now; self.shake = now; self.come_home(); self.text = "" if not self.kind else self.text
        elif self.kind: return
        elif name == "dictating": self.writing = self.heard = now
        elif name == "heard": self.writing = -9.0
        elif name == "hearing":
            if k["mine"] and not self.asleep:
                if now - self.heard > 1.6: self.man.kick(16)
                self.heard = now
        elif name == "thinking": self.doing = self.doing if now - self.kind_at < .6 else ""
        elif name == "acting":
            self.clear_notes(); self.kind_at, self.doing = now, k.get("kind", ""); self.acts.add(k.get("task"))
            if k.get("task") is not None: self.leap()
            else: self.pulse = now; self.man.kick(30); self.cheer = now; self.said = f"Opening {k['name']}" if k.get("name") else "Scrolling"; self.say(self.said, 1.3)
        elif name in ("answer", "error"):
            self.text = t[:600]; self.panel = False; self.until = now + max(6, min(30, 3.5 + .07 * len(t))); self.pulse = now; self.said = name
            if name == "error": self.shake = now
            self.finish(k.get("task"), False)
        elif name in ("done", "idle"): self.finish(k.get("task"), name == "done")
    linked, code = False, None      # a phone is connected; the code on show for a new one
    writing = -9.0      # when they last dictated something
    def say(self, text, secs, icon=None): self.flash = (text, self.now + secs, icon, self.now)
    def finish(self, task, good):
        did = task in self.acts and task is not None; self.acts.discard(task); self.titles.pop(task, None)
        if [t for t in self.tasks if t.id != task]: return
        if self.point_at is None: self.come_home()
        if good and did: self.said = "done"; self.say("Done", 1.3, "check")
    def leap(self):
        """He jumps out of the icon and dives to wherever the work is."""
        if self.out or self.leaving: self.out = not self.leaving; return
        x, y = self.spot()
        if self.home_k.x > .5: self.x.snap(x); self.y.snap(y); self.x.v, self.y.v = -170, -330; self.left_at = self.now; self.wake.p = []; self.pulse = self.now
        self.out = True; self.home_k.to = 0; self.man.open.to = 0; cx, cy = self.cursor; self.px.snap(cx); self.py.snap(cy); self.mark.p = []
    def come_home(self): self.out = False; self.pa.to = 0; self.point_at = None; self.holding = False
    def spot(self):
        """His place inside the icon, on the screen."""
        return self.ax.x, self.ay.x + 5
    def press(self, what):
        self.kind_at = self.now
        if what == "down": self.holding = True; self.ps.to = .84
        else:
            self.holding = False; self.ps.to = 1; self.ps.v -= 7; self.rings.append((*self.cursor, self.now)); self.glided = self.now; self.man.kick(15); self.taken, self.rest = False, None
    def clear_notes(self): [n.shut(self.now) for n in self.notes]
    def note(self, x, y, w, h, text):
        z = self.z; known = 0 < w * z < self.area.width() * 0.7 and 0 < h * z < self.area.height() * 0.5; tw, th = (w * z + 8, h * z + 8) if known else (34, 34); target = QRect(round(x * z - tw / 2), round(y * z - th / 2), round(tw), round(th))
        live = [n for n in self.notes if not n.dead]
        if len(live) >= 8: live.pop(0).shut(self.now)
        icon = QRect(round(self.ax.to - 60), round(self.ay.to - 50), 120, 130); n = Note(target, text, self.area, [q.end for q in live] + [icon], target, self.now + .16 * sum(self.now - q.t0 < .5 for q in live)); self.notes.append(n)
        self.leap(); self.point_at = (n, self.now + 1.1 + len(text) / n.speed)
    z = 1.5         # logical pixels per screenshot pixel
    def dodge(self, y):
        """The assistant needs the spot the icon is on: he steers it aside until the work is finished."""
        a = self.area; self.clear_notes()
        if not self.home: self.home = (self.ax.to, self.ay.to)
        self.ax.to, self.ay.to = a.right() - 60, (a.bottom() - 64 if y * self.z < a.height() / 2 else a.top() + EDGE)
    @property
    def up(self): return self.ay.to > self.area.top() + self.area.height() * .6         # low on the screen: the card opens upward
    @property
    def cy(self): return H - EDGE if self.up else EDGE

    # -- every frame --------------------------------------------------------------
    cursor = (0, 0)
    def tick(self, now, dt, cursor):
        self.now, self.cursor = now, cursor; m = self.man
        if self.home and not self.tasks and not self.out: (self.ax.to, self.ay.to), self.home = self.home, None
        if self.text and not self.kind and now > self.until and not self.panel and self.over != "box": self.text = ""
        if self.flash and now > self.flash[1]: self.flash = None
        if self.point_at and now > self.point_at[1]: self.point_at = None; self.tasks or self.come_home()
        hearing = (now - self.heard < 1.5 or now_writing(self)) and not self.asleep; busy = bool(self.tasks); lively = 0 if self.asleep or self.muted else min(1, self.voice * 1.5)
        self.level.to = lively if hearing or self.ready and not busy else 0; self.level.step(dt); lv = max(0, self.level.x)
        # mood of the icon
        wave = .5 + .5 * math.sin(now * 2.2)
        self.glow.to = 0 if self.muted or self.asleep else .95 + .3 * wave if self.kind else .62 + .5 * lv if hearing else .5 + .16 * wave if busy else .34 + .2 * wave if not self.ready else .10 + .08 * wave + .55 * lv
        self.colour.to = .12 if self.muted else .34 if self.asleep else 1; self.angle += dt * (4.4 if self.kind else 1.4 + 5 * lv if hearing else 3.4 if busy else 5 if not self.ready else .55)
        for s in (self.glow, self.colour, self.pop, self.fade, self.ax, self.ay, self.off, self.home_k, self.pa, self.ps, self.warm): s.step(dt)
        self.shade.step(dt); self.shade.sway.to = .08 * math.sin(now * .9)
        self._fly(now, dt, cursor, hearing, busy); self._box(now, dt, hearing, busy)
        self.mark.step(now); self.wake.step(now)
        for n in self.notes: n.step(now, dt)
        self.notes = [n for n in self.notes if not n.gone(now)]; self.rings = [r for r in self.rings if now - r[2] < .5]
        if self.leaving and now - self.leaving > .55: self.fade.to = 0; self.pop.to = .55; self.off.to = 0
        still = not (hearing or busy or self.out or self.kind or self.text or self.panel or self.flash or self.notes or self.leaving or not self.ready or self.home_k.x < .99 or lv > .08 or self.ba.x > .02 or now - self.pulse < 1 or now - self.cheer < 1.6 or not self.ax.calm)
        self.fps = 2 if still else 1

    def _fly(self, now, dt, cursor, hearing, busy):
        m = self.man; hx, hy = self.spot(); act = self.doing if now - self.kind_at < .75 else ""
        if self.out or self.home_k.x < .97 or self.home_k.to == 0:
            # where he is heading
            if self.out:
                if self.point_at: gx, gy = self.point_at[0].perch(self.screen); self.pa.to = 0
                else:
                    if self.rest is None and now - self.glided > .3 and not self.holding and self.glided > self.left_at - .1: self.rest = cursor
                    if self.rest and math.hypot(cursor[0] - self.rest[0], cursor[1] - self.rest[1]) > 7: self.taken = True           # the user has the mouse now
                    at = self.rest if self.taken and self.rest else cursor; gx, gy = at[0] + 44, at[1] + 50; self.pa.to = 1 if self.glided > self.left_at - .1 and not self.taken else 0
                    gx = gx if gx < self.screen.right() - 24 else at[0] - 34; gy = min(gy, self.screen.bottom() - 26)
            else: gx, gy = hx, hy
            self.x.to, self.y.to = gx, gy; self.x.f = self.y.f = 2.5 if self.out else 1.9; self.x.z = self.y.z = .74 if self.out else .86
            ox, oy = self.x.x, self.y.x; self.x.step(dt); self.y.step(dt); vx, vy = self.x.v, self.y.v; v = math.hypot(vx, vy); far = math.hypot(gx - self.x.x, gy - self.y.x)
            if not self.out or now - self.left_at < .8: self.wake.add(self.x.x, self.y.x, now, dt)       # only on the way out and back
            if not self.out and far < 14 and v < 420:           # back in
                self.home_k.to = 1
                if now - self.settled > .6: self.settled = now; self.pulse = now; m.kick(24); self.cheer = now if self.said in ("done", "answer") else self.cheer
            if v > 380 or now - self.left_at < .34:
                m.open.to = 0; m.act("crouch" if now - self.left_at < .10 else "dive"); turn_to(m.turn, math.atan2(vx, -vy)); m.wind.to = 1; m.open.f = 3.2
            else:
                m.open.to = 1; m.open.f = 2.4; m.wind.to = min(1, v / 500); turn_to(m.turn, max(-.5, min(.5, vx * .0009)) + .06 * math.sin(now * 1.4)); m.sway.to = max(-.7, min(.7, -vx * .0015)) + .09 * math.sin(now * 1.1)
                m.act("point" if self.point_at else "brake" if now - self.settled < .5 and self.said == "stopped" else "type" if act in ("type", "key") else "scroll" if act == "scroll" else "point" if act in ("open", "switch") else "ride" if v > 60 or now - self.kind_at < 2.2 else "think")
        else:
            m.open.f = 2.1; m.open.to = 1 if self.ready and not (self.leaving and now - self.leaving > .5) else 0; m.wind.to = .0 if self.ready and not self.leaving else 1; s = math.sin(now * .95); m.sway.to = .10 * s + self.ax.v * -.0011; turn_to(m.turn, -.05 * math.sin(now * .95 + .7) + self.ax.v * .0007)
            m.act("wave" if self.leaving and now - self.leaving < .5 else "fall" if self.leaving or not self.ready else "brake" if self.said is not None and now - self.shake < .55 and self.flash and self.flash[2] == "stop" else "shrug" if now - self.shake < 1.6 and self.text else "ears" if self.muted else "limp" if self.asleep
                  else "wave" if self.kind else "cheer" if now - self.cheer < 1.0 else "listen" if hearing else "think" if busy else "point" if self.text else "wave" if self.panel and now - self.cut < 1.3 else "wave" if 0 < self.fidget - now < 1.4 else "hang")
            if now > self.fidget: self.fidget = now + 17 + 9 * math.sin(now)
        m.puff.to = self.level.x; m.step(dt)
        # the pointer itself
        self.px.to, self.py.to = cursor; ox, oy = self.px.x, self.py.x; self.px.step(dt); self.py.step(dt); vx, vy = self.px.v, self.py.v; v = math.hypot(vx, vy)
        if self.pa.to and (self.pa.x > .2 or v > 200): self.mark.add(self.px.x, self.py.x, now, dt)
        lean = min(1, max(0, (v - 260) / 900)); turn_to(self.turn, (math.atan2(vy, vx) + 3 * math.pi / 4) * 1 if lean > .15 else 0); self.turn.step(dt); self.dash = (v, math.atan2(vy, vx) if v > 1 else 0)
    dash = (0, 0)

    # -- the pill, the card and the panel -------------------------------------------
    def want(self, hearing, busy):
        """(kind, words, extras) of what should be open under the icon now, or None."""
        if self.kind: return ("card", self.text, self.kind)
        if self.panel: return ("panel", "", "")
        if self.text: return ("card", self.text, "")
        if self.flash: return ("pill", self.flash[0], self.flash[2] or "")
        if not self.ready: return ("pill", "Getting ready", "") if self.now - self.born > .9 else None
        if self.asleep or self.muted and not busy: return ("pill", "Muted" if self.muted else "Asleep", "") if self.over else None
        if now_writing(self) and not self.muted: return ("pill", "Take your time", "halt")
        if hearing and not self.muted and (not busy or self.now - self.heard < .7): return ("pill", "Listening", "halt")
        if busy: return ("pill", next((self.titles[t.id] for t in reversed(self.tasks) if t.id in self.titles), "Working"), "halt")
        return None
    def _box(self, now, dt, hearing, busy):
        q = self.want(hearing, busy)
        if q != (self.cur and self.cur["key"]):
            if self.cur: self.old = dict(self.cur, end=now)
            self.cut = now; self.cur = None
            if q: self.cur = self.layout(*q); self.cur["t"] = now
            if self.cur and self.ba.x < .05: self.bw.snap(min(self.cur["w"], 56)); self.bh.snap(min(30, self.cur["h"]))
        if not self.panel: self.more = False           # the next time it opens small again
        self.fold.to = 1 if self.more else 0; self.fold.step(dt)
        if self.cur: self.bw.to, self.bh.to = self.cur["w"], self.cur["h"]
        self.ba.to = 1 if self.cur else 0; self.warm.to = 1 if self.kind else .5 if self.cur and self.cur["kind"] != "pill" else .25 if busy else 0
        for s in (self.bw, self.bh, self.ba): s.step(dt)
        if self.old and now - self.old["end"] > .2: self.old = None
        for k in list(self.hot): self.hot[k].to = 1 if k == self.over else 0; self.hot[k].step(dt)
    def layout(self, kind, text, extra):
        """Sizes and buttons. Positions are from the middle of the box's edge that touches the icon."""
        c = {"key": (kind, text, extra), "kind": kind, "text": text, "extra": extra, "buttons": []}
        if kind == "pill":
            from PySide6.QtGui import QFontMetricsF
            while QFontMetricsF(self.F13).horizontalAdvance(text) > 300 and len(text) > 4: text = text[:-2].rstrip() + "…"
            tw = math.ceil(QFontMetricsF(self.F13).horizontalAdvance(text)); c.update(text=text, tw=tw, w=tw + 28 + (24 if extra else 0), h=30)
            if extra == "halt": c["buttons"].append(["halt", "", QRectF(c["w"] / 2 - 27, 4, 22, 22), False, ""])
        elif kind == "card":
            room = H - 90 - (46 if extra else 0) - 34
            for fnt, wide in ((self.F15, 376), (self.F14, 440), (self.F13, 490)):         # long answers get smaller and wider
                q = Words(text, fnt, wide)
                if q.h <= room: break
            while q.h > room and len(text) > 20: text = text[:-20].rstrip() + "…"; q = Words(text, fnt, wide)
            c["words"] = q; w = max(150, min(wide, math.ceil(q.w))) + 40; h = math.ceil(q.h) + 34
            if extra == "yesno": w = max(w, 232); c["buttons"] += [["yes", "Yes", QRectF(-w / 2 + 20, h - 6, (w - 50) / 2, 36), True, ""], ["no", "No", QRectF(5, h - 6, (w - 50) / 2, 36), False, ""]]; h += 46
            if extra == "text": w = 416; c["field"] = QRectF(-w / 2 + 18, h - 8, w - 36, 38); h += 46
            c.update(w=w, h=h)
        else:
            ears, tongue, auto = self.cfg["listen_mode"], self.cfg["language"], self.cfg["auto"]; w = 404; y = 76; c["field"] = QRectF(-w / 2 + 18, 24, w - 36, 40)
            def row(some, high=34):
                nonlocal y; b = (w - 36 - 8 * (len(some) - 1)) / len(some)
                for i, (id_, name, on, hint) in enumerate(some): c["buttons"].append([id_, name, QRectF(-w / 2 + 18 + i * (b + 8), y, b, high), on, hint])
                y += high + 8
            row([("name", "Name only", ears == "name", "Listens only after the name Claude"), ("smart", "Smart", ears == "smart", "Claude decides whether you mean it"), ("all", "Hears all", ears == "all", "Everything you say is for Claude")])
            row([("mic", "Mic off" if self.muted else "Mic on", not self.muted, "Turn the microphone off or on"), ("stop", "Stop", False, "Or say stop, or press Esc twice")])
            row([("more", "Settings", False, "Close the settings" if self.more else "Language, phone, sleep and more")], 30); c["main"] = len(c["buttons"])
            if self.more:
                row([("auto", "Auto detect", tongue == "auto", "Works out the language of every sentence"), ("en", "English", tongue == "en", "I only speak English: nothing to guess"), ("he", "עברית", tongue == "he", "I only speak Hebrew: nothing to guess")])
                row([("mode", "Auto" if auto else "Ask first", auto, "Acts by itself, asks only before risky things" if auto else "Asks before every step"),
                     ("phone", "Phone", self.linked, "A phone is connected. Press to add another" if self.linked else "Control this PC and talk to me from your phone"),
                     ("share", "Share", self.cfg["shared"], "Others see me when you share your whole screen" if self.cfg["shared"] else "Hidden from others when you share your screen")])
                row([("sleep", "Wake up" if self.asleep else "Sleep", False, "Or say: go to sleep. Wake it with its name"), ("debug", "Debug", self.cfg["debug"], "Shows everything I hear and what I do with it"), ("quit", "Close", False, "Or say: close yourself")])
            c.update(w=w, h=y + 32)
        for b in c["buttons"]: self.hot.setdefault(b[0], Spring(0, 6, .9))
        return c
    def redo(self):
        """The panel's labels changed."""
        if self.cur and self.cur["kind"] == "panel": c = self.cur; self.cur = dict(self.layout("panel", "", ""), t=c["t"], **({"t2": c["t2"]} if "t2" in c else {}))
    def settings(self):
        """Opens the settings under the main buttons, or folds them away. The main buttons stay where they are."""
        c = self.cur
        if not c or c["kind"] != "panel": return
        if self.more: self.old = dict(c, buttons=c["buttons"][c["main"]:], main=0, t2=-9.0, end=self.now); self.old.pop("field")
        self.more = not self.more; c["t2"] = self.now; self.redo()
    def top(self, h=None):
        """Where the box starts, in the small window."""
        h = self.bh.x if h is None else h; return self.cy - S + 3 - h if self.up else self.cy + S - 3
    def touch(self):
        """What can be clicked in the small window: [(name, rectangle, corner)], topmost last."""
        r = [("icon", QRectF(MID - S, self.cy - S, 2 * S, 2 * S), 24)]
        if self.cur and not self.leaving:
            c = self.cur; y = self.top(c["h"]); r.append(("box", QRectF(MID - c["w"] / 2, y, c["w"], c["h"]), 15))
            if "field" in c: r.append(("field", c["field"].translated(MID, y), 12))
            r += [(b[0], b[2].translated(MID, y), 12) for b in c["buttons"]]
        return r

    # -- drawing: the small window ----------------------------------------------------
    def paint_stage(self, c, frost=None):
        now = self.now; x, y = MID, self.cy; k = max(0, self.pop.x); a = max(0, min(1, self.fade.x)); shake = 5 * math.sin((now - self.shake) * 42) * math.exp(-(now - self.shake) * 6) if now - self.shake < 1 else 0; x += shake
        ba = max(0, min(1, self.ba.x)) * a; bw, bh = max(24, self.bw.x), max(20, self.bh.x); cur = self.cur; top = self.top() - (1 - ba) * (-12 if self.up else 12); lv = max(0, self.level.x)
        if ba > .01: c.box(MID - bw / 2, top, bw, bh, 15 + 5 * ease((bh - 40) / 60), ba, max(0, self.warm.x), .9, frost)
        s = S * k * (1 + .03 * lv + .012 * math.sin(now * 1.6))
        ring = (now - self.pulse) / .75; c.icon(x, y, s, now, lv, max(0, self.glow.x), self.angle, max(0, self.colour.x), ring if 0 < ring < 1 else 0, a)
        p = c.painter(); self._him(p, x, y, s, a)
        if ba > .02 and bh > 34:
            p.save(); p.setClipPath(_round(QRectF(MID - bw / 2, top, bw, bh), 18))
            for q, al, slide in ((self.old, 1 - out((now - self.old["end"]) / .13) if self.old else 0, -4), (cur, ease((now - cur["t"] - .05) / .2) if cur else 0, 6)):
                if q and q["kind"] != "pill" and al > .01: self._card(p, q, MID, (self.top(q["h"]) if self.up and "t2" not in q else top) + slide * (1 - al), al * ba, now)
            p.restore()
        if cur and cur["kind"] == "pill": self._pill_icon(p, cur, MID, top, ba * ease((now - cur["t"]) / .2), now)
        p.end()
        for q, al, blur in ((self.old, 1 - out((now - self.old["end"]) / .14) if self.old else 0, 5), (cur, ease((now - cur["t"] - .03) / .24) if cur else 0, 6)):
            if q and q["kind"] == "pill" and al > .01:
                run = q["extra"] == "halt" and q["text"] != "Listening" or q["text"] == "Getting ready"; c.text(q["text"], self.F13, MID - (12 if q["extra"] else 0), top + bh / 2 - .5, al * ba * (.95 if q["kind"] else 1), blur * (1 - al), ((now * .62) % 1.5) - .25 if run else -1)
    def _him(self, p, x, y, s, a):
        now, u = self.now, s * 2 / 100 * 1.04; hk = max(0, min(1, self.home_k.x)); p.setPen(Qt.NoPen)
        if not self.ready or self.leaving:          # falling: air rushes past
            p.save(); p.setClipPath(rig.squircle(x, y, s))
            for i in range(9):
                k = (now * (1.5 + .35 * (i % 3)) + i * .37) % 1; h = (.10 + .10 * (i % 4)) * s * 2; lx = x + s * (-.86 + 1.72 * ((i * .381) % 1)); ly = y + s * (1.2 - 2.6 * k); p.strokePath(_line(lx, ly, lx, ly - h), QPen(white(.5 * a * math.sin(math.pi * k)), 1.5, Qt.SolidLine, Qt.RoundCap))
            p.restore()
        def him(m, al, dy=0.0):
            if al < .01: return
            free = max(0, 1 - m.open.x); p.save(); p.translate(x, y + s * (.13 - .20 * free) + dy); p.scale(u * (1 + .32 * free), u * (1 + .32 * free)); p.setBrush(white(al)); p.drawPath(rig.glyph(m.shape(1.04), 2.15, 4.2)); p.restore()
        him(self.shade, (1 - hk) * .30 * a * ease((now - self.left_at) / .3))
        fall = 0
        if self.leaving and now - self.leaving > .5: fall = 900 * (now - self.leaving - .5) ** 2; p.setClipRect(QRectF(0, 0, W, H))
        him(self.man, hk * a * (1 if not fall else max(0, 1 - fall / 150)), fall + (0 if self.ready else 5 + 2 * math.sin(now * 2.3)))
        if self.asleep and hk > .5:
            f = QFont(self.F13)
            for i in range(3):
                k = (now * .32 + i / 3) % 1; f.setPixelSize(round(10 + 8 * k)); p.setFont(f); al = math.sin(math.pi * k) * a; at = QPointF(x + s * (.92 + .45 * k) + 3 * math.sin(k * 7), y - s * (.15 + .75 * k)); p.setPen(QColor(40, 0, 50, round(150 * al))); p.drawText(at + QPointF(.8, 1.2), "z"); p.setPen(QColor(255, 190, 236, round(255 * al))); p.drawText(at, "z")
            p.setPen(Qt.NoPen)
    def _pill_icon(self, p, c, x, top, a, now):
        if not c["extra"]: return
        m = QPointF(x + self.bw.x / 2 - 16, top + self.bh.x / 2); h = self.hot["halt"].x if "halt" in self.hot else 0; k = min(1.15, out((now - c["t"]) / .3)); p.setOpacity(a); p.setPen(Qt.NoPen); r = 10 * (.6 + .4 * k) * (1 + .08 * h)
        if c["extra"] == "check":
            e = QRectF(m.x() - r, m.y() - r, 2 * r, 2 * r); p.setBrush(sunset(e)); p.drawEllipse(e); q = ease((now - c["t"] - .12) / .28); path = QPainterPath(m + QPointF(-4.2, .3)); path.lineTo(m + QPointF(-1.2, 3.3)); path.lineTo(m + QPointF(4.6, -3)); part = QPainterPath(path.pointAtPercent(0)); [part.lineTo(path.pointAtPercent(q * i / 12)) for i in range(1, 13)]
            if q > 0: p.strokePath(part, QPen(WHITE, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        else:
            p.setBrush(WHITE); p.drawEllipse(m, r, r); q = QRectF(m.x() - 3.6, m.y() - 3.6, 7.2, 7.2); p.setBrush(QColor(mix_c(PLUM, CORAL, h if c["extra"] == "halt" else 1))); p.drawRoundedRect(q, 2, 2)
        p.setOpacity(1)
    def _card(self, p, c, x, y, a, now):
        p.setOpacity(a); age = now - c["t"]
        if c["kind"] == "card":
            q = c["words"]; n = max(0, (age - .1) * max(70, len(q.text) / 1.3)); left = x - c["w"] / 2 + 20 if not q.rtl else x + c["w"] / 2 - 20 - q.w; q.draw(p, left, y + 18, n, soft=10)
            if n < len(q.text) + 12: cx, cy = q.tip(int(n)); r = 4.6 * (1 - ease((n - len(q.text)) / 12)); e = QRectF(left + cx + (8 if not q.rtl else -8) - r, y + 18 + cy - r, 2 * r, 2 * r); p.setPen(Qt.NoPen); p.setBrush(sunset(e)); p.drawEllipse(e)
        if "field" in c: self._field(p, c["field"].translated(x, y), now)
        for i, (id_, label, r, on, hint) in enumerate(c["buttons"]):
            h = self.hot[id_].x; k = ease((age - .08 - .025 * i) / .22) if i < c.get("main", 99) else ease((now - c["t2"] - .06 - .025 * (i - c["main"])) / .22); r = r.translated(x, y + 7 * (1 - k)); r = r.adjusted(2, 2, -2, -2) if self.down == id_ else r; p.setOpacity(a * k); p.setPen(Qt.NoPen)
            p.setBrush(sunset(r, .92)) if on else p.setBrush(white(.10 + .10 * h)); p.drawRoundedRect(r, 12, 12)
            if on and h > .01: p.setBrush(white(.16 * h)); p.drawRoundedRect(r, 12, 12)
            if not on: p.setBrush(Qt.NoBrush); p.setPen(QPen(white(.12 + .15 * h), 1)); p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), 12, 12)
            p.setFont(self.F13); p.setPen(WHITE); p.drawText(r, Qt.AlignCenter, label)
            if id_ == "more":           # an arrow that turns over when they are open
                p.save(); p.translate(r.right() - 18, r.center().y()); p.scale(1, 1 - 2 * max(0, min(1, self.fold.x))); v = QPainterPath(QPointF(-4.5, -2.2)); v.lineTo(0, 2.3); v.lineTo(4.5, -2.2); p.strokePath(v, QPen(white(.7 + .3 * h), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.restore()
        if c["kind"] == "panel" and "field" in c:
            t = next((b[4] for b in c["buttons"] if b[0] == self.over), "Say what you need, or type it here"); p.setOpacity(a * .62 * ease((age - .2) / .2)); p.setFont(font(12)); p.setPen(WHITE); p.drawText(QRectF(x - c["w"] / 2, y + (max(24, self.bh.x) if "t2" in c else c["h"]) - 34, c["w"], 24), Qt.AlignCenter, t)
        p.setOpacity(1)
    def _field(self, p, r, now):
        f = self.field; a = p.opacity(); h = 1 if f["focus"] else .4 if self.over == "field" else 0; p.setBrush(QColor(20, 0, 26, 120)); p.setPen(QPen(QBrush(sunset(r)) if f["focus"] else white(.16 + .2 * h), 1.6 if f["focus"] else 1)); p.drawRoundedRect(r, 12, 12); inner = r.adjusted(14, 0, -14, 0)
        if not f["text"] and not f["focus"]: p.setOpacity(a * .55); p.setFont(self.F14); p.setPen(WHITE); p.drawText(inner, Qt.AlignVCenter | Qt.AlignLeft, "Ask or tell me something…"); p.setOpacity(a); return
        t = QTextLayout(f["text"], self.F14); o = QTextOption(); o.setWrapMode(QTextOption.NoWrap); rtl = _rtl(f["text"]); o.setTextDirection(Qt.RightToLeft if rtl else Qt.LeftToRight); t.setTextOption(o); t.beginLayout(); l = t.createLine(); l.setLineWidth(1e5 if not rtl else max(inner.width(), 1)); t.endLayout()
        cx = l.cursorToX(f["at"])[0]; dx = min(0, inner.width() - cx - 2) if not rtl else max(0, 2 - cx); p.save(); p.setClipRect(inner.adjusted(-2, 0, 2, 0)); y = r.center().y() - l.height() / 2; p.setPen(WHITE); t.draw(p, QPointF(inner.left() + dx, y))
        if f["focus"] and (now - f["since"]) % 1.06 < .6: p.setPen(Qt.NoPen); p.setBrush(ROSE); p.drawRoundedRect(QRectF(inner.left() + dx + cx - .5, y, 2, l.height()), 1, 1)
        p.restore()

    # -- drawing: the whole screen ------------------------------------------------------
    @property
    def abroad(self):
        """Is there anything to draw outside the small window?"""
        return bool(self.out or self.home_k.x < .995 or self.notes or self.rings or self.mark.p or self.wake.p) and not (self.leaving and self.fade.x < .05)
    def paint_sky(self, c):
        now = self.now; hk = max(0, min(1, self.home_k.x)); c.trail(self.wake.points(now), 20, .85); c.trail(self.mark.points(now), 24 + 5 * self.holding, .95)
        for n in self.notes: n.glass(c, now)
        p = c.painter()
        for x, y, t in self.rings:
            k = (now - t) / .5; e = 6 + 30 * out(k); w = 3.2 * (1 - k) + .6
            for ww, col in ((w + 1.6, white(.55 * (1 - k))), (w, QBrush(sunset(QRectF(x - e, y - e, 2 * e, 2 * e), 1 - k)))): p.setPen(QPen(col, ww)); p.setBrush(Qt.NoBrush); p.drawEllipse(QPointF(x, y), e, e)
        for n in self.notes: n.paint(p, now, 1)
        a = min(1, (1 - hk) * 1.25)
        if a > .01: p.save(); u = .74; p.translate(self.x.x, self.y.x + (4 if hk > .5 else 0)); p.scale(u, u); rig.sticker(p, self.man.shape(1.08), 1 / u, a); p.restore()
        if self.pa.x > .01: self._pointer(p)
        p.end()
    def _pointer(self, p):
        v, g = self.dash; k = max(.3, self.ps.x) * (.5 + .5 * self.pa.x) * 1.12; p.save(); p.setOpacity(max(0, min(1, self.pa.x))); p.translate(self.px.x, self.py.x); st = min(1.5, max(0, (v - 500) / 2200))
        if st > .02: p.rotate(math.degrees(g)); p.scale(1 + st, 1 / math.sqrt(1 + st)); p.rotate(-math.degrees(g))         # speed stretches it into a needle
        p.rotate(math.degrees(self.turn.x)); p.scale(k, k); pen = lambda b, w: QPen(b, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        for d, w, al in ((2.6, 9.5, 22), (1.4, 8.4, 40)): b = QColor(30, 0, 36, al); p.setPen(pen(b, w)); p.setBrush(b); p.drawPath(_dart.translated(0, d))
        p.setPen(pen(WHITE, 7.6)); p.setBrush(WHITE); p.drawPath(_dart); f = QBrush(sunset(QRectF(0, 0, 19, 19))); p.setPen(pen(f, 3.6)); p.setBrush(f); p.drawPath(_dart); p.restore()

def now_writing(q): return q.now - q.writing < 3.6 and not q.asleep      # a pause while dictating: it is still listening

def _line(x, y, x2, y2): q = QPainterPath(QPointF(x, y)); q.lineTo(x2, y2); return q
def mix_c(a, b, k): return QColor(round(mix(a.red(), b.red(), k)), round(mix(a.green(), b.green(), k)), round(mix(a.blue(), b.blue(), k)))
