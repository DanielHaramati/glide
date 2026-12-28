"""Drawing on the graphics card: see-through windows that never show up in screenshots, the shaders, and text that can blur."""
import ctypes, threading, time
from ctypes import wintypes as W
from PySide6.QtCore import QObject, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QOpenGLContext, QPainter, QPainterPath, QSurface, QSurfaceFormat, QTextLayout, QTextOption, QVector2D, QVector4D, QWindow
from PySide6.QtOpenGL import QOpenGLPaintDevice, QOpenGLShader, QOpenGLShaderProgram, QOpenGLTexture

FLAGS = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus

VERT = """#version 330 compatibility
uniform vec4 uQ; uniform vec2 uV; out vec2 v;
void main(){ vec2 c = vec2(gl_VertexID & 1, gl_VertexID >> 1); v = uQ.xy + c * uQ.zw; gl_Position = vec4((2. * v / uV - 1.) * vec2(1, -1), 0, 1); }"""
HEAD = "#version 330 compatibility\nin vec2 v; out vec4 o; uniform float uT, uA;\n"

ICON = HEAD + """
uniform vec4 uC;        // centre x, y, half size, how lively (voice)
uniform vec4 uL;        // glow, angle of the light, colour left 0..1, ring 0..1
float soft;      // the voice makes it rounder and rocks it a little, like a drop of water
float sq(vec2 p, float s){ p = abs(p) / s; return (pow(pow(p.x, soft) + pow(p.y, soft), 1. / soft) - 1.) * s; }
void main(){
  vec2 q = v - uC.xy; float s = uC.z, ang = atan(q.y, q.x), lv = uC.w; soft = 4.4 - 1.35 * min(lv, 1.);
  float d = sq(q, s + lv * (.9 * sin(ang * 2. + uT * 5.) + .5 * sin(ang * 3. - uT * 3.7)));
  vec2 n = q / s; float y = n.y * .5 + .5 + .10 * sin(n.x * 2.2 + uT * .7) + .05 * sin(n.x * 4. - uT * 1.1);
  vec3 a = vec3(1., .36, .95), b = vec3(1., .33, .69), c = vec3(1., .34, .36), col = y < .5 ? mix(a, b, y * 2.) : mix(b, c, min(1., y * 2. - 1.));
  vec2 r1 = n - vec2(.62 * cos(uT * .55), -.45 + .4 * sin(uT * .43)), r2 = n - vec2(.6 * cos(uT * .5 + 3.), .5 + .35 * sin(uT * .61));
  col = mix(col, vec3(.70, .30, 1.), .62 * exp(-dot(r1, r1) * 2.6)); col = mix(col, vec3(1., .60, .30), .50 * exp(-dot(r2, r2) * 3.0));
  float side = .5 + .5 * cos(ang - uL.y), rim = exp(min(d, 0.) / (s * (.13 + .05 * uL.x))) * (.22 + .78 * side * side) * (.42 + .75 * uL.x);
  col = mix(col, vec3(1., .95, .99), clamp(rim, 0., .95));
  col += .10 * exp(-dot(n - vec2(-.35, -.75), n - vec2(-.35, -.75)) * 3.);
  float g = dot(col, vec3(.35, .45, .2)); col = mix(mix(vec3(.30, .20, .34), vec3(.62, .50, .66), g), col, uL.z);
  float in_ = smoothstep(.7, -.7, d), sh = .42 * exp(-max(sq(q - vec2(0., 4.), s), 0.) / 7.);
  float gl = exp(-max(d, 0.) / (5. + 11. * uL.x)) * (.10 + .62 * uL.x) * uL.z;
  vec4 back = vec4(vec3(.10, 0., .12) * sh, sh); vec3 gc = mix(vec3(1., .30, .72), vec3(.80, .35, 1.), .5 + .5 * sin(ang + uT));
  back = back * (1. - gl) + vec4(gc * gl, gl);
  float k = uL.w; if (k > 0. && k < 1.) { float e = 1. - pow(1. - k, 3.), rr = abs(d - e * s * .85); float w = .5 + .9 * (1. - k), ra = smoothstep(w + .8, w - .8, rr) * (1. - k) * step(0., d); back = back * (1. - ra) + vec4(vec3(1., .72, .92) * ra, ra); }
  col = clamp(col, 0., 1.); back.rgb = min(back.rgb, back.a); o = (back * (1. - in_) + vec4(col * in_, in_)) * uA;
}"""

BOX = HEAD + """
uniform vec4 uR;        // x, y, width, height
uniform vec4 uP;        // corner, frosted 0..1, warmth 0..1, darkness
uniform vec4 uG;        // where the frosted picture lies
uniform sampler2D uTex;
float rr(vec2 p, vec2 h, float r){ vec2 q = abs(p) - h + r; return length(max(q, 0.)) + min(max(q.x, q.y), 0.) - r; }
void main(){
  vec2 h = uR.zw * .5, c = uR.xy + h, q = v - c; float r = min(uP.x, min(h.x, h.y)), d = rr(q, h, r), in_ = smoothstep(.7, -.7, d);
  vec3 glass = mix(vec3(.145, .045, .175), vec3(.33, .06, .20), uP.z * (.35 + .65 * (v.x - uR.x) / uR.z)); float a = uP.w;
  if (uP.y > 0.) { vec3 bg = texture(uTex, clamp((v - uG.xy) / uG.zw, 0., 1.)).rgb; float l = dot(bg, vec3(.3, .6, .1)); bg = mix(vec3(l), bg, 1.35); vec3 f = bg * .30 + glass * .92; glass = mix(glass * a + bg * 0., f, uP.y); a = mix(a, 1., uP.y); glass = min(glass, vec3(.42)); } else glass *= a;
  float top = 1. - (v.y - uR.y) / uR.w; glass += .055 * top * top; 
  float edge = smoothstep(1.3, .2, abs(d + .7)) * (.13 + .30 * pow(top, 2.)); glass = mix(glass, vec3(1., .82, .95), edge);
  float sh = .34 * exp(-max(rr(q - vec2(0., 5.), h, r), 0.) / 9.) + .10 * exp(-max(d, 0.) / 2.); sh *= 1. - in_;
  float sg = .30 * uP.z * exp(-max(d, 0.) / 12.) * (1. - in_);
  o = (vec4(glass, a) * in_ + vec4(vec3(.08, 0., .10) * sh + vec3(1., .30, .62) * sg, min(1., sh + sg))) * uA; o.rgb = min(o.rgb, o.a);
}"""

TRAIL = HEAD + """
uniform vec4 uP[32]; uniform int uN; uniform float uW;       // x, y, age 0..1, speed 0..1
void main(){
  float best = 0., age = 1.;
  for (int i = 0; i < uN - 1; i++) {
    vec2 a = uP[i].xy, b = uP[i + 1].xy, e = b - a; float k = clamp(dot(v - a, e) / max(dot(e, e), .001), 0., 1.), t = mix(uP[i].z, uP[i + 1].z, k);
    float w = uW * (.28 + .72 * sqrt(t)), d = length(v - a - e * k) / w, s = exp(-d * d * 2.4) * pow(1. - t, 1.4) * smoothstep(0., .10, t) * mix(uP[i].w, uP[i + 1].w, k);
    if (s > best) { best = s; age = t; }
  }
  if (best < .004) discard;
  vec3 c = mix(mix(vec3(1., .47, .55), vec3(1., .36, .85), smoothstep(0., .4, age)), vec3(.62, .34, 1.), smoothstep(.35, 1., age));
  c = mix(c, vec3(1., .93, .98), .75 * pow(best, 2.2)); float a = min(1., best * 1.05) * uA; o = vec4(min(c, 1.) * a, a);
}"""

TEXT = HEAD + """
uniform sampler2D uTex; uniform vec4 uQ; uniform vec4 uCol; uniform vec4 uF;      // blur, shimmer place 0..1 (or -1), width and height
void main(){
  vec2 t = (v - uQ.xy) / uQ.zw, px = 1. / uF.zw; float a = 0.;
  if (uF.x < .25) a = texture(uTex, t).a;
  else { float w = 0.; for (int i = -4; i <= 4; i++) for (int j = -2; j <= 2; j++) { vec2 e = vec2(i, j) * vec2(.5, .7); float g = exp(-dot(e, e) * .5); a += g * texture(uTex, t + e * uF.x * px).a; w += g; } a /= w; }
  if (uF.y > -.5) a *= 1. - .62 * exp(-pow((t.x - uF.y) * uQ.z / 26., 2.));
  o = vec4(uCol.rgb, 1.) * a * uCol.a * uA;
}"""

def surface_format():
    f = QSurfaceFormat(); f.setAlphaBufferSize(8); f.setStencilBufferSize(8); f.setSamples(8); f.setSwapInterval(0); f.setProfile(QSurfaceFormat.CompatibilityProfile); f.setVersion(3, 3); return f

class Canvas:
    """One graphics context shared by every window (and by the test renders)."""
    def __init__(self):
        self.ctx = QOpenGLContext(); self.ctx.setFormat(surface_format())
        if not self.ctx.create(): raise RuntimeError("The graphics card did not give Glide a drawing surface")
        self.g = self.progs = None; self.texts, self.size = {}, (1, 1)
    def start(self, surface, w, h, z=1.0):
        """Clears the surface; w x h in logical pixels, z real pixels each."""
        if not self.ctx.makeCurrent(surface): return False
        if not self.progs:
            self.g = self.ctx.functions(); self.progs = {}
            for n, src in (("icon", ICON), ("box", BOX), ("trail", TRAIL), ("text", TEXT)):
                q = QOpenGLShaderProgram(); ok = q.addShaderFromSourceCode(QOpenGLShader.Vertex, VERT) and q.addShaderFromSourceCode(QOpenGLShader.Fragment, src) and q.link()
                if not ok: raise RuntimeError(f"shader {n}: {q.log()}")
                self.progs[n] = q
        self.size, self.z = (w, h), z; self.clear(); return True
    def clear(self):
        w, h = self.size; self.g.glViewport(0, 0, round(w * self.z), round(h * self.z)); self.g.glClearColor(0, 0, 0, 0); self.g.glClear(0x4000 | 0x400)
    def painter(self):
        self.dev = QOpenGLPaintDevice(QSize(round(self.size[0] * self.z), round(self.size[1] * self.z))); self.dev.setDevicePixelRatio(self.z)
        p = QPainter(self.dev); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.TextAntialiasing); return p
    def quad(self, name, x, y, w, h, alpha=1.0, t=0.0, **u):
        if alpha <= 0.003 or w <= 0 or h <= 0: return
        g, q = self.g, self.progs[name]; g.glEnable(0x0BE2); g.glBlendFuncSeparate(1, 0x0303, 1, 0x0303); g.glDisable(0x0B71); g.glDisable(0x0B90); g.glDisable(0x0C11); q.bind()
        q.setUniformValue("uQ", QVector4D(x, y, w, h)); q.setUniformValue("uV", QVector2D(*self.size)); q.setUniformValue1f("uA", alpha); q.setUniformValue1f("uT", t)
        for k, v in u.items():
            if isinstance(v, tuple): q.setUniformValue(k, QVector4D(*v))
            elif isinstance(v, list):
                for i, e in enumerate(v): q.setUniformValue(f"{k}[{i}]", QVector4D(*e))
            elif isinstance(v, int): q.setUniformValue1i(k, v)
            elif isinstance(v, float): q.setUniformValue1f(k, v)
            else: g.glActiveTexture(0x84C0); v.bind(); q.setUniformValue1i(k, 0)
        g.glBindBuffer(0x8892, 0); g.glDrawArrays(5, 0, 4); q.release()
    def icon(self, x, y, s, t, level=0.0, glow=0.0, angle=0.0, colour=1.0, ring=0.0, alpha=1.0):
        r = s * 2.1 + 26; self.quad("icon", x - r, y - r, 2 * r, 2 * r, alpha, t, uC=(x, y, s, level), uL=(glow, angle, colour, ring))
    def box(self, x, y, w, h, corner, alpha=1.0, warm=0.0, dark=0.9, frost=None):
        m = 40; pic, at = frost or (None, (0, 0, 1, 1)); u = {"uTex": pic} if pic else {}
        self.quad("box", x - m, y - m, w + 2 * m, h + 2 * m, alpha, uR=(x, y, w, h), uP=(corner, 1.0 if pic else 0.0, warm, dark), uG=at, **u)
    def trail(self, pts, width, alpha=1.0):
        if len(pts) < 2: return
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]; m = width * 1.6
        self.quad("trail", min(xs) - m, min(ys) - m, max(xs) - min(xs) + 2 * m, max(ys) - min(ys) + 2 * m, alpha, uP=pts, uN=len(pts), uW=float(width))
    def label(self, text, font):
        """A line of text as a picture: (texture, width, height, margin). Kept while it is in use."""
        k = (text, font.key(), self.z)
        if k not in self.texts:
            m = QFontMetricsF(font); pad = 8; w, h = round(m.horizontalAdvance(text)) + 2 * pad, round(m.height()) + 2 * pad
            im = QImage(round(w * self.z), round(h * self.z), QImage.Format_RGBA8888_Premultiplied); im.setDevicePixelRatio(self.z); im.fill(0); p = QPainter(im); p.setRenderHint(QPainter.TextAntialiasing); p.setFont(font); p.setPen(QColor("white"))
            p.drawText(QPointF(pad, pad + m.ascent()), text); p.end()
            while len(self.texts) > 40: self.texts.pop(next(iter(self.texts)))[0].destroy()
            t = QOpenGLTexture(im, QOpenGLTexture.DontGenerateMipMaps); t.setMinMagFilters(QOpenGLTexture.Linear, QOpenGLTexture.Linear); t.setWrapMode(QOpenGLTexture.ClampToEdge); self.texts[k] = (t, w, h, pad)
        return self.texts[k]
    def text(self, text, font, x, y, alpha=1.0, blur=0.0, shimmer=-1.0, colour=(1, 1, 1, 1), centre=True):
        """Draws a line centred on x, y."""
        if not text or alpha <= 0.003: return
        t, w, h, pad = self.label(text, font); x, y = (x - w / 2, y - h / 2) if centre else (x - pad, y - h / 2)
        if blur < 0.25: x, y = round(x), round(y)
        self.quad("text", x, y, w, h, alpha, uTex=t, uCol=tuple(map(float, colour)), uF=(blur * self.z, shimmer, w * self.z, h * self.z))
    def picture(self, im):
        t = QOpenGLTexture(im, QOpenGLTexture.DontGenerateMipMaps); t.setMinMagFilters(QOpenGLTexture.Linear, QOpenGLTexture.Linear); t.setWrapMode(QOpenGLTexture.ClampToEdge); return t

class Glass(QWindow):
    """A see-through window the mouse goes straight through. Hidden from screenshots, so Claude never sees it."""
    def __init__(self, canvas):
        super().__init__(); self.canvas = canvas; self.setSurfaceType(QSurface.OpenGLSurface); self.setFormat(surface_format()); self.setFlags(FLAGS | Qt.WindowTransparentForInput)
    def open(self):
        self.show(); self.hidden = veil.add(self); return self.hidden
    def draw(self, paint):
        if not self.isExposed() or not self.canvas.start(self, self.width(), self.height(), self.devicePixelRatio()): return
        paint(self.canvas); self.canvas.ctx.swapBuffers(self)

def hide_from_capture(h, on=True):
    f = ctypes.windll.user32.SetWindowDisplayAffinity; f.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    return bool(f(h, 0x11 if on else 0))

class Veil:
    """Windows hides our windows from every copy of the screen or from none. To let people see Glide in a screen share while Claude does not,
    they are hidden just for the moment a picture is taken for Claude: `with veil: ...`."""
    def __init__(self): self.lock, self.handles, self.shared, self.busy = threading.RLock(), set(), False, 0
    def add(self, w):
        with self.lock: h = int(w.winId()); self.handles.add(h); return hide_from_capture(h, not self.shared or self.busy > 0)
    def _all(self, on): [hide_from_capture(h, on) for h in self.handles]
    def share(self, on):
        with self.lock: self.shared = on; self._all(not on or self.busy > 0)
    def __enter__(self):
        with self.lock:
            self.busy += 1; wait = self.shared
            if wait and self.busy == 1: self._all(True)
        if wait: ctypes.windll.dwmapi.DwmFlush(); ctypes.windll.dwmapi.DwmFlush()       # it takes effect with the next picture Windows puts together
        return self
    def __exit__(self, *_):
        with self.lock:
            self.busy -= 1
            if self.shared and not self.busy: self._all(False)
veil = Veil()

class Beat(QObject):
    """Calls tick(dt) once per screen refresh, in step with Windows' own drawing, so nothing stutters."""
    sig = Signal()
    def __init__(self, tick, rate):
        super().__init__(); self.tick, self.rate, self.busy, self.on, self.last, self.n = tick, rate, False, True, time.perf_counter(), 0
        self.sig.connect(self.go, Qt.QueuedConnection); threading.Thread(target=self.run, daemon=True, name="beat").start()
    def run(self):
        flush = ctypes.windll.dwmapi.DwmFlush
        while self.on:
            t = time.perf_counter()
            if flush() or time.perf_counter() - t < 0.002: time.sleep(0.008)      # no compositor (locked screen, remote desktop)
            self.n += 1
            if not self.busy and self.n % max(1, self.rate()) == 0:
                self.busy = True
                try: self.sig.emit()
                except RuntimeError: return
    def go(self):
        now = time.perf_counter(); dt, self.last = min(0.1, now - self.last), now
        try: self.tick(dt)
        finally: self.busy = False

class Words:
    """A paragraph that can type itself out, in any direction of writing."""
    def __init__(self, text, font, width):
        self.text = text; self.l = QTextLayout(text.replace("\n", "\u2028"), font); o = QTextOption(); o.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere); self.rtl = text.isascii() is False and _rtl(text)
        o.setTextDirection(Qt.RightToLeft if self.rtl else Qt.LeftToRight); o.setAlignment((Qt.AlignRight if self.rtl else Qt.AlignLeft) | Qt.AlignAbsolute); self.l.setTextOption(o); self.l.beginLayout(); y = w = 0.0; self.rows = []
        while (r := self.l.createLine()).isValid(): r.setLineWidth(width); r.setPosition(QPointF(0, y)); y += r.height() * 1.12; w = max(w, r.naturalTextWidth()); self.rows.append(r)
        self.l.endLayout(); self.w, self.h, self.room = w, y, width
    def left(self): return self.room - self.w if self.rtl else 0.0
    def extent(self, n):
        """How wide and tall the first n letters are."""
        w = h = 0.0
        for r in self.rows:
            if r.textStart() > n and r.textStart(): break
            w = max(w, self.w if r.textStart() + r.textLength() <= n and len(self.rows) > 1 else abs(r.cursorToX(min(n, r.textStart() + r.textLength()))[0] - r.cursorToX(r.textStart())[0])); h = r.y() + r.height()
        return w, h
    def tip(self, n):
        """Where the next letter comes: x, middle of the line."""
        r = next((r for r in reversed(self.rows) if r.textStart() <= n), self.rows[0]); return r.cursorToX(min(n, r.textStart() + r.textLength()))[0] - self.left(), r.y() + r.height() / 2
    def draw(self, p, x, y, n, colour=QColor("white"), soft=6):
        """The first n letters; the newest ones are still fading in."""
        total = len(self.text); k = int(n); o = QPointF(x - self.left(), y); p.setPen(colour); base = p.opacity()
        if n >= total + soft: self.l.draw(p, o); return
        def cells(a, b):
            """The screen area of letters a to b."""
            out = QPainterPath()
            for r in self.rows:
                s, e = max(a, r.textStart()), min(b, r.textStart() + r.textLength())
                if s < e: xa, xb = r.cursorToX(s)[0], r.cursorToX(e)[0]; out.addRect(QRectF(o.x() + min(xa, xb), o.y() + r.y() - 1, abs(xb - xa), r.height() + 2))
            return out
        def part(a, b, al):
            q = cells(a, b)
            if q.isEmpty() or al <= 0: return
            p.save(); p.setClipPath(q, Qt.IntersectClip); p.setOpacity(base * min(1, al)); self.l.draw(p, o); p.restore()
        part(0, max(0, k - soft), 1)
        for i in range(max(0, k - soft), min(total, k), 2): part(i, min(i + 2, k, total), (n - i) / soft)

def _rtl(s): return next((c in "\u200f" or "\u0590" <= c <= "\u08ff" for c in s if c.isalpha()), False)

def font(px, weight=QFont.Weight.Normal):
    f = QFont("Segoe UI Variable Text"); f.setFamilies(["Segoe UI Variable Text", "Segoe UI"]); f.setPixelSize(px); f.setWeight(weight); f.setHintingPreference(QFont.PreferNoHinting); return f
