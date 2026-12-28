"""Shapes -> lists of points (screenshot pixels) for drawing with the mouse. Pure maths."""
import math, re

def _smooth(p):
    """A soft curve through every point (Catmull-Rom)."""
    if len(p) < 3: return p
    closed = p[0] == p[-1]; q = ([p[-2]] + p + [p[1]]) if closed else ([p[0]] + p + [p[-1]]); out = [p[0]]
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        n = max(2, int(math.dist(b, c) / 4))
        for i in range(1, n + 1):
            t = i / n
            out.append(tuple(0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out

def _arc(x, y, rx, ry, a, b):
    n = max(12, int(max(abs(rx), abs(ry)) * math.radians(abs(b - a)) / 4))
    return [(x + rx * math.cos(math.radians(a + (b - a) * i / n)), y + ry * math.sin(math.radians(a + (b - a) * i / n))) for i in range(n + 1)]

def points(text):
    """'circle 300 200 50' -> [(x, y), ...]. ValueError when it makes no sense."""
    m = re.match(r"\s*([a-z]*)", text.lower()); kind = m[1] or "curve"; v = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", text[m.end():])]
    need = {"circle": 3, "ellipse": 4, "oval": 4, "arc": 6, "sine": 6, "wave": 6, "spiral": 4, "rect": 4, "dot": 2}.get(kind)
    if need and len(v) < need: raise ValueError(f"draw {kind} needs {need} numbers")
    if kind == "circle": p = _arc(v[0], v[1], v[2], v[2], -90, 275)
    elif kind in ("ellipse", "oval"): p = _arc(*v[:4], -90, 275)
    elif kind == "arc": p = _arc(*v[:6])
    elif kind in ("sine", "wave"):
        x1, y1, x2, y2, h, waves = v[:6]; far = math.hypot(x2 - x1, y2 - y1) or 1; nx, ny = (y2 - y1) / far, -(x2 - x1) / far; n = max(24, int((far + 4 * abs(h) * abs(waves)) / 4))
        p = [(x1 + (x2 - x1) * i / n + nx * h * (s := math.sin(2 * math.pi * waves * i / n)), y1 + (y2 - y1) * i / n + ny * h * s) for i in range(n + 1)]
    elif kind == "spiral":
        x, y, r, turns = v[:4]; n = max(40, int(math.pi * r * abs(turns) / 4)); p = [(x + r * i / n * math.cos(2 * math.pi * turns * i / n), y + r * i / n * math.sin(2 * math.pi * turns * i / n)) for i in range(n + 1)]
    elif kind == "rect": x, y, w, h = v[:4]; p = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
    elif kind == "dot": r = v[2] if len(v) > 2 else 5; p = [(v[0] + r * i / 60 * math.cos(i / 3), v[1] + r * i / 60 * math.sin(i / 3)) for i in range(61)]      # filled
    elif kind in ("line", "poly", "curve", "path"):
        if len(v) < 4 or len(v) % 2: raise ValueError("draw needs x y pairs, at least two points")
        p = list(zip(v[::2], v[1::2])); p = _smooth(p) if kind in ("curve", "path") else p
    else: raise ValueError(f"unknown shape {kind!r}")
    if len(p) > 6000: raise ValueError("that shape is too long")
    return p

def dense(p, step):
    """No two neighbours further apart than step, so quick strokes stay unbroken."""
    out = [p[0]]
    for a, b in zip(p, p[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step)); out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
    return out
