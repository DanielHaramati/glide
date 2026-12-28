"""The parachutist: a jointed figure under a canopy. Every joint is a spring, so any pose melts into any other.
Units: the icon is 100 wide. The origin is his chest, y points down."""
import math
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainterPath, QPainterPathStroker, QPen

TAU = 2 * math.pi

class Spring:
    """f: how fast (per second), z: how damped (1 = no overshoot)."""
    __slots__ = ("x", "v", "to", "f", "z")
    def __init__(self, x=0.0, f=3.0, z=0.7): self.x = self.to = float(x); self.v, self.f, self.z = 0.0, f, z
    def step(self, dt):
        w = TAU * self.f; n = max(1, math.ceil(dt * w / 0.35)); h = dt / n
        for _ in range(n): self.v += (w * w * (self.to - self.x) - 2 * self.z * w * self.v) * h; self.x += self.v * h
        return self.x
    def snap(self, x): self.x = self.to = float(x); self.v = 0.0
    @property
    def calm(self): return abs(self.v) < 0.01 and abs(self.to - self.x) < 0.005

def turn_to(s, angle):
    """Aims an angle spring the short way round."""
    s.to = s.x + (angle - s.x + math.pi) % TAU - math.pi

def ease(k): k = max(0.0, min(1.0, k)); return k * k * (3 - 2 * k)
def out(k): k = max(0.0, min(1.0, k)); return 1 - (1 - k) ** 3
def mix(a, b, k): return a + (b - a) * k

# left arm, left forearm, right arm, right forearm, left thigh, left shin, right thigh, right shin, head.
# Degrees: 0 hangs down, 90 points outward, 180 is straight up.
def _both(arm, fore, thigh, shin, head=0): return [arm, fore, arm, fore, thigh, shin, thigh, shin, head]
def pose(name, t):
    s = math.sin
    if name == "hang": return _both(38, -16, 5 + 2 * s(t * 1.3), 1, 3 * s(t * .7))
    if name == "ride": return [150, 176, 150, 176, 9 + 4 * s(t * 1.7), 0, 9 - 4 * s(t * 1.7), 0, 3 * s(t * .9)]
    if name == "fall": return [104 + 7 * s(t * 11), 165 + 9 * s(t * 13), 104 + 7 * s(t * 12 + 1), 165 + 9 * s(t * 14 + 2), 36 + 5 * s(t * 12), 6 + 9 * s(t * 15), 36 + 5 * s(t * 13 + 2), 6 + 9 * s(t * 14 + 1), 5 * s(t * 3)]
    if name == "dive": return [9 + 2 * s(t * 24), 4, 9 + 2 * s(t * 26), 4, 3 + 2 * s(t * 22), 1, 3 + 2 * s(t * 25), 1, 0]
    if name == "listen": return [150, 176, 112, 214, 8, 2, 12, -4, 11 + 2 * s(t * 2)]
    if name == "think": return [40, -24, 44, 168 + 5 * s(t * 5), 6, 0, 10 + 10 * s(t * 3), -6, -9 + 3 * s(t * 1.4)]
    if name == "wave": return [38, -14, 128, 168 + 30 * s(t * 11), 10, 0, 10, 0, 8 * s(t * 5.5)]
    if name == "shrug": return _both(50, 122 + 4 * s(t * 4), 9, -4, 15 * s(t * 2.6))
    if name == "cheer": return _both(156 + 8 * s(t * 14), 168, 30 + 8 * s(t * 14), -16, 5 * s(t * 7))
    if name == "brake": return _both(72, 118, 34, 40, -6)
    if name == "type": return [36, 96 + 34 * s(t * 21), 36, 96 - 34 * s(t * 21), 40, -30, 40, -30, 4 * s(t * 5)]
    if name == "ears": return _both(122, 214, 8, 0, 4 * s(t * .8))
    if name == "limp": return [26 + 2 * s(t * .9), 5, 26 - 2 * s(t * .9), 5, 4, 1, 4, 1, 26 + 3 * s(t * .9)]
    if name == "point": return [92 + 4 * s(t * 6), 92 + 4 * s(t * 6), 40, -16, 14, 0, 8, 0, -10]
    if name == "crouch": return _both(20, -30, 48, -52, 0)
    if name == "scroll": return [150 + 24 * s(t * 9), 176, 150 - 24 * s(t * 9), 176, 20 + 14 * s(t * 9), -10, 20 - 14 * s(t * 9), -10, 0]
    raise KeyError(name)

class Man:
    def __init__(self, open_=1.0):
        self.j = [Spring(a, 3.4, 0.6) for a in pose("hang", 0)]; self.name, self.t, self.since = "hang", 0.0, 0.0
        self.open = Spring(open_, 2.1, 0.42)        # canopy: 0 packed away, 1 flying
        self.sway, self.turn = Spring(0, 1.1, 0.28), Spring(0, 3.0, 0.7)       # canopy above him; his own body
        self.wind, self.puff, self.hop = Spring(0, 2.5, 0.9), Spring(0, 7, 0.75), Spring(0, 3.6, 0.45)
    def act(self, name):
        if name != self.name: self.name, self.since = name, self.t
    def kick(self, v=26): self.hop.v -= v * 6
    def step(self, dt):
        self.t += dt
        for s, a in zip(self.j, pose(self.name, self.t)): s.to = a; s.step(dt)
        for s in (self.open, self.sway, self.turn, self.wind, self.puff, self.hop): s.step(dt)

    # -- shape ----------------------------------------------------------------
    def shape(self, bulk=1.0):
        """{canopy: closed outline, seams, cords, limbs: centre lines, head: (point, radius)}"""
        o = max(0.0, self.open.x); wide = min(1.12, o ** 1.35) * (1 + 0.05 * self.puff.x); tall = min(1.0, o * 1.9) * (1 + 0.07 * self.puff.x + 0.12 * max(0.0, 1 - o) * min(1, o * 4)); cs, sn = math.cos(self.sway.x), math.sin(self.sway.x)
        reach = 16.5 * (0.25 + 0.75 * min(1.1, o)); w = self.wind.x; t = self.t
        def sky(x, y): y -= reach; return QPointF(x * cs - y * sn, x * sn + y * cs + self.hop.x * 0.25)
        def rim(i, rx, ry, lift=0.0):
            a = -math.pi / 2 + math.pi * i / 7; f = w * 1.1 * math.sin(t * 17 + i * 1.9)
            return (rx + lift) * wide * math.sin(a), -(ry + lift) * tall * math.cos(a) + f
        canopy, seams, cords = QPainterPath(), QPainterPath(), QPainterPath()
        if o > 0.04:
            v = [rim(i, 24.5, 21.5) for i in range(8)]; canopy.moveTo(sky(*v[0]))
            for i in range(7):          # one bulging cell of cloth after another
                (x0, y0), (x1, y1) = v[i], v[i + 1]; a = -math.pi / 2 + math.pi * (i + 0.5) / 7; b = (6.6 + 1.6 * self.puff.x + 0.5 * math.sin(t * 2.1 + i)) * min(1, o * 1.3)
                nx, ny = math.sin(a) * b * wide ** 0.5, -math.cos(a) * b * tall
                canopy.cubicTo(sky(x0 + nx * 1.05 + (x1 - x0) * .06, y0 + ny * 1.05 + (y1 - y0) * .06), sky(x1 + nx * 1.05 - (x1 - x0) * .06, y1 + ny * 1.05 - (y1 - y0) * .06), sky(x1, y1))
            low = lambda k: (24.5 * wide * math.sin(k), -11.5 * tall * math.cos(k) * (1 + 0.05 * math.sin(t * 1.7)) + w * 0.8 * math.sin(t * 15 + k * 3))
            for n in range(9): canopy.lineTo(sky(*low(math.pi / 2 - math.pi * (n + 1) / 10)))
            canopy.closeSubpath()
            for i in range(1, 7):
                (x, y), (lx, ly) = v[i], low(-math.pi / 2 + math.pi * i / 7); k = 0.42; seams.moveTo(sky(x, y)); seams.lineTo(sky(mix(x, lx, k), mix(y, ly, k)))
        # him
        cm, sm = math.cos(self.turn.x), math.sin(self.turn.x); hop = self.hop.x * 0.25
        def me(x, y): x *= bulk; y *= bulk; return QPointF(x * cm - y * sm, x * sm + y * cm + hop)
        j = [math.radians(s.x) for s in self.j]; limbs = QPainterPath(); hands = []
        def limb(side, x, y, a, b, la, lb):
            ex, ey = x + side * math.sin(a) * la, y + math.cos(a) * la; hx, hy = ex + side * math.sin(b) * lb, ey + math.cos(b) * lb
            limbs.moveTo(me(x, y)); limbs.lineTo(me(ex, ey)); limbs.lineTo(me(hx, hy)); return hx, hy
        hands.append(limb(-1, -3.9, 0.4, j[0], j[1], 6.6, 6.4)); hands.append(limb(1, 3.9, 0.4, j[2], j[3], 6.6, 6.4))
        limb(-1, -2.1, 12.2, j[4], j[5], 7.2, 7.0); limb(1, 2.1, 12.2, j[6], j[7], 7.2, 7.0)
        chest = QPainterPath(); chest.moveTo(me(-2.5, 1)); chest.lineTo(me(2.5, 1)); chest.lineTo(me(1.9, 11.4)); chest.lineTo(me(-1.9, 11.4)); chest.closeSubpath()
        if o > 0.04:
            holds = [h if h[1] < -4 and abs(h[0]) > 3 else (4.2 * s, -0.5) for h, s in zip(hands, (-1, 1))]     # cords run to his hands when he holds them, else to the harness
            for k, s in ((-math.pi / 2, 0), (-0.66, 0), (0.66, 1), (math.pi / 2, 1)):
                cords.moveTo(sky(*low(k))); cords.lineTo(me(*holds[s]))
        tilt = j[8]; head = me(math.sin(tilt) * 3.4, -5.4 - 2.4 * math.cos(tilt))
        return {"canopy": canopy, "seams": seams, "cords": cords, "limbs": limbs, "chest": chest, "head": head, "bulk": bulk, "open": o}

def _wide(path, w):
    s = QPainterPathStroker(); s.setWidth(w); s.setCapStyle(Qt.RoundCap); s.setJoinStyle(Qt.RoundJoin); return s.createStroke(path)

def glyph(g, line=2.1, limb=3.9):
    """Him as one flat shape, for the white drawing on the icon (one shape, so it can fade without seams showing)."""
    r = 3.7 * g["bulk"]; out_ = QPainterPath(); out_.setFillRule(Qt.WindingFill)
    thin = QPainterPath(); thin.addPath(g["canopy"]); thin.addPath(g["seams"]); out_.addPath(_wide(thin, line)); out_.addPath(_wide(g["cords"], line * 0.72))
    out_.addPath(_wide(g["limbs"], limb * g["bulk"])); out_.addPath(_wide(g["chest"], limb * 0.95 * g["bulk"])); out_.addPath(g["chest"]); out_.addEllipse(g["head"], r, r * 1.1)
    return out_

def line_art(p, g, line, inside, limb=4.6):
    """The hollow line drawing of the big icon: limbs are outlines, filled with what is behind them."""
    white = QColor("white"); pen = QPen(white, line, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin); p.setBrush(Qt.NoBrush); p.setPen(pen)
    for k in ("canopy", "seams", "cords"): p.drawPath(g[k])
    body = limb * g["bulk"]
    for w, b in ((body + line, QBrush(white)), (body - line, inside)):
        p.setPen(QPen(b, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(b); p.strokePath(g["limbs"], p.pen()); p.drawPath(g["chest"])
    r = 4.1 * g["bulk"]; p.setPen(pen); p.setBrush(inside); p.drawEllipse(g["head"], r, r * 1.12)

PINK, ROSE, CORAL, PLUM = QColor(255, 92, 240), QColor(255, 84, 176), QColor(255, 88, 92), QColor(38, 9, 46)
def sticker(p, g, px, alpha=1.0):
    """Him in full colour with a white edge, readable over anything. px: how many units one screen pixel is."""
    p.save(); p.setOpacity(p.opacity() * alpha); bulk = g["bulk"]; body = 4.1 * bulk; r = 3.8 * bulk
    def pen(c, w): return QPen(c, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    all_ = QPainterPath(); all_.setFillRule(Qt.WindingFill); edge = 3.4 * px
    if g["open"] > 0.04: all_.addPath(_wide(g["canopy"], edge)); all_.addPath(g["canopy"]); all_.addPath(_wide(g["cords"], 2.6 * px))
    all_.addPath(_wide(g["limbs"], body + edge)); all_.addPath(_wide(g["chest"], body + edge)); all_.addPath(g["chest"]); all_.addEllipse(g["head"], r + edge / 2, r * 1.1 + edge / 2)
    p.setPen(Qt.NoPen)
    for d, a in ((2.6, 26), (1.4, 40)): p.setBrush(QColor(30, 0, 36, a)); p.drawPath(all_.translated(0, d * px))
    p.setBrush(QColor("white")); p.drawPath(all_)
    if g["open"] > 0.04:
        q = g["canopy"].boundingRect(); f = QLinearGradient(q.topLeft(), q.bottomRight()); f.setColorAt(0, PINK); f.setColorAt(.5, ROSE); f.setColorAt(1, CORAL)
        p.setBrush(f); p.drawPath(g["canopy"]); p.setBrush(Qt.NoBrush); p.strokePath(g["seams"], pen(QColor(255, 255, 255, 225), 1.3 * px)); p.strokePath(g["cords"], pen(QColor(196, 60, 150), 1.1 * px))
    c = g["chest"].boundingRect().center(); f = QLinearGradient(c + QPointF(0, -14 * bulk), c + QPointF(0, 16 * bulk)); f.setColorAt(0, QColor(150, 40, 160)); f.setColorAt(1, PLUM); b = QBrush(f)
    p.strokePath(g["limbs"], pen(b, body)); p.setPen(pen(b, body)); p.setBrush(b); p.drawPath(g["chest"]); p.setPen(Qt.NoPen); p.setBrush(ROSE); p.drawEllipse(g["head"], r, r * 1.1)
    p.restore()

def app_icon(size=256):
    """The app's icon as an image, drawn like the reference: thin white lines on pink to coral."""
    from PySide6.QtGui import QImage, QPainter
    im = QImage(size, size, QImage.Format_ARGB32_Premultiplied); im.fill(0); p = QPainter(im); p.setRenderHint(QPainter.Antialiasing); p.scale(size / 100, size / 100)
    q = squircle(50, 50, 47); f = QLinearGradient(0, 3, 0, 97); f.setColorAt(0, PINK); f.setColorAt(.5, ROSE); f.setColorAt(1, CORAL); p.setPen(Qt.NoPen); p.setBrush(f); p.drawPath(q)
    small = size < 100; m = Man(); p.translate(50, 57 if small else 56.5); k = 1.1 if small else 1.02; p.scale(k, k); f2 = QLinearGradient(0, -53 / k, 0, 40 / k); f2.setColorAt(0, PINK); f2.setColorAt(.5, ROSE); f2.setColorAt(1, CORAL)
    if small: p.setBrush(QColor("white")); p.drawPath(glyph(m.shape(1.05), 2.6 if size > 40 else 3.4, 4.4))
    else: line_art(p, m.shape(1.06), 1.45, QBrush(f2), 4.4)
    p.end(); return im

def squircle(x, y, r, n=4.6):
    q = QPainterPath()
    for i in range(240):
        a = TAU * i / 240; c, s = math.cos(a), math.sin(a); k = (abs(c) ** n + abs(s) ** n) ** (-1 / n); pt = QPointF(x + r * k * c, y + r * k * s); q.moveTo(pt) if i == 0 else q.lineTo(pt)
    q.closeSubpath(); return q
