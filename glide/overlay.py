"""The windows: a small see-through one for the icon, a screen-sized one that exists only while he is out, and invisible ones that catch clicks.
What is drawn in them is decided in show.py."""
import threading, time
from PySide6.QtCore import QObject, QRect, QRectF, QSize, Qt, Signal, Slot
from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu, QSystemTrayIcon, QWidget
from . import config, desktop as D, dormant, gl, log, rig, trace
from .show import EDGE, H, MID, W, Show, beside     # noqa: F401 (beside is used by the tests)

class Bus(QObject):
    """News from the working threads. It is always handled on the window thread, in order."""
    sig = Signal(str, dict)
    def __init__(self): super().__init__(); self.to = None; self.sig.connect(self.take, Qt.QueuedConnection)
    def __call__(self, event, /, **kw): self.sig.emit(event, kw)       # event is positional only: "acting" also carries a name
    @Slot(str, dict)
    def take(self, name, kw): self.to and self.to(name, kw)

class Line(QLineEdit):
    """Holds the typed words; what you see of them is drawn by show.py."""
    esc = Signal()
    def keyPressEvent(self, e): self.esc.emit() if e.key() == Qt.Key_Escape else super().keyPressEvent(e)

class Touch(QWidget):
    """Catches the mouse over the drawn things and nowhere else: only pixels that are not fully clear get clicks, and 1/255 is invisible."""
    def __init__(self, on_press, on_move, on_release, on_hover):
        super().__init__(None, gl.FLAGS); self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating); self.setMouseTracking(True)
        self.areas, self.at, self.press, self.shift, self.release, self.hover, self.over = [], None, on_press, on_move, on_release, on_hover, None
    def place(self, rect, areas):
        """areas: [(name, rectangle, corner)], topmost last."""
        if self.geometry() != rect: self.setGeometry(rect)
        key = [(n, r.toRect().getRect()) for n, r, _ in areas]
        if key != self.at: self.at, self.areas = key, areas; self.update()
        if not self.isVisible(): self.show()
    def paintEvent(self, _):
        p = QPainter(self); p.setCompositionMode(QPainter.CompositionMode_Source); p.fillRect(self.rect(), Qt.transparent); p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 1))
        for _n, r, k in self.areas: p.drawRoundedRect(r, k, k)
    def hit(self, pos): return next((n for n, r, _ in reversed(self.areas) if r.contains(pos)), None)
    def mousePressEvent(self, e): self.press(self.hit(e.position()), e)
    def mouseReleaseEvent(self, e): self.release(self.hit(e.position()), e)
    def mouseMoveEvent(self, e):
        n = self.hit(e.position())
        if n != self.over: self.over = n; self.setCursor(Qt.IBeamCursor if n == "field" else Qt.PointingHandCursor if n else Qt.ArrowCursor); self.hover(n)
        self.shift(e)
    def leaveEvent(self, _): self.over = None; self.hover(None)

class Frost(threading.Thread):
    """Photographs what is behind the pill or card a few times a second, small and blurred, so the glass is real glass. Never leaves this PC."""
    def __init__(self): super().__init__(daemon=True, name="frost"); self.want = None; self.got = None; self.wake = threading.Event(); self.start()
    def run(self):
        from PIL import Image, ImageFilter
        with D.camera() as m:
            while True:
                self.wake.wait(); r = self.want
                if not r: self.wake.clear(); continue
                try:
                    g = m.grab({"left": r[0], "top": r[1], "width": r[2], "height": r[3]}); im = Image.frombuffer("RGB", g.size, g.bgra, "raw", "BGRX", 0, 1).resize((max(4, r[2] // 6), max(4, r[3] // 6)), Image.BOX).filter(ImageFilter.GaussianBlur(3.2)); self.got = (r, im.width, im.height, im.convert("RGBA").tobytes())
                except Exception: self.got = None
                time.sleep(0.09)

class Bar:
    """Everything on the screen, and what the buttons do."""
    def __init__(self, cfg, bus):
        self.cfg, self.bus = cfg, bus; self.phone = None; s = QGuiApplication.primaryScreen(); self.screen, self.area, z = s.geometry(), s.availableGeometry(), s.devicePixelRatio(); self.z = z
        self.show = Show(cfg, self.screen, self.area, time.perf_counter()); self.show.z = D.SCALE / z
        self._warm(); self.canvas = gl.Canvas(); self.stage, self.sky = gl.Glass(self.canvas), gl.Glass(self.canvas); self.sky.setGeometry(self.screen.x(), self.screen.y(), self.screen.width(), self.screen.height() - 1)       # one pixel short: a full-screen surface would be treated like a game
        self.touch = Touch(self.press, self.move, self.release, self.hover); self.boxes = {}; self.box = Line(self.touch); self.box.setGeometry(0, 0, 1, 1); self.box.setFrame(False); self.box.setStyleSheet("background:transparent;color:transparent"); self.box.hide()
        self.box.textChanged.connect(self.typed); self.box.cursorPositionChanged.connect(self.typed); self.box.returnPressed.connect(self.enter); self.box.esc.connect(self.escape); self.before = 0
        self.frost, self.pic, self.pic_for = Frost(), None, None; self.grab, self.moved, self.aloft, self.empty, self.game, self.looked = None, False, False, 0, False, 0.0
        self.trace, self.pad = trace.Trace(), gl.Glass(self.canvas); a = self.area; self.pad.setGeometry(a.left() - 8, a.bottom() - trace.H + 9, trace.W, trace.H); self.front, self.front_at = "", 0.0
        log.tap = lambda a: bus("trace", a=a)
        gl.veil.share(cfg["shared"]); D.veil = gl.veil; self.place(); ok = self.stage.open()
        if not ok: print("Note: the icon will be visible in screenshots sent to Claude")
        self._tray(); bus.to = self.on; self.beat = gl.Beat(self.tick, self.rate)
    def _warm(self):
        """Loading a font takes up to 0.3 s: do it now, not in the middle of the first comment."""
        im = QImage(400, 60, QImage.Format_ARGB32_Premultiplied); p = QPainter(im); F = gl.QFont.Weight
        for px, w in ((11, F.DemiBold), (12, None), (13, None), (13, F.DemiBold), (14, None), (14, F.Medium), (15, None), (15, F.Medium)):
            for t in ("Ready, listening. 0123456789 ABC?", "שלום, אני מקשיב. עם Chrome"): gl.Words(t, gl.font(px, w) if w else gl.font(px), 376).draw(p, 0, 0, 99)
        p.end()
    agent = property(lambda s: s.show.agent, lambda s, a: setattr(s.show, "agent", a)); listener = property(lambda s: s.show.listener, lambda s, l: setattr(s.show, "listener", l))

    # -- frames ---------------------------------------------------------------
    def rate(self): return 6 if self.game and self.show.fps == 2 else self.show.fps
    def tick(self, dt):
        q = self.show; now = time.perf_counter(); c = D.cursor(); q.tick(now, dt, (c[0] / self.z, c[1] / self.z)); self.place()
        if now - self.looked > 1: self.looked = now; self.game = full_screen()
        self.stage.draw(lambda c: q.paint_stage(c, self._glass()))
        if q.abroad:
            self.empty = 0
            if not self.aloft: self.aloft = True; self.sky.open(); self.sky.raise_()
            self.sky.draw(q.paint_sky)
        elif self.aloft:
            self.empty += 1
            if self.empty <= 3: self.sky.draw(lambda c: None)        # leave it clear, so nothing old flashes the next time
            else: self.aloft = False; self.sky.hide()
        self._notes(); self._pointer(now); self._debug(now, dt)
        if q.leaving and now - q.leaving > 1.15: q.leaving = now; self.beat.on = False; self.frost.want = None; self.tray.hide(); QApplication.quit()
    def _pointer(self, now):
        """Ours takes the place of the real pointer. Over the Start menu, which nothing can be drawn on, the real one stays."""
        q = self.show; ours = q.abroad and q.pa.to > 0 and q.pa.x > .3 and not q.leaving and self.aloft
        if ours and now - self.front_at > .2: self.front_at, self.front = now, window_class()
        D.show_pointer(not ours or self.front == "Windows.UI.Core.CoreWindow")
    def _debug(self, now, dt):
        t = self.trace; on = self.cfg["debug"] and not self.show.leaving
        if on != self.pad.isVisible():
            if on: self.pad.open(); t.changed = now
            else: self.pad.hide()
        if not on: return
        c = self.show.cursor; t.step(dt, self.pad.geometry().adjusted(24, 24, -24, -24).contains(round(c[0]), round(c[1])))
        if t.moving(now): self.pad.draw(lambda c: t.paint(c, now, {"all": "Hears all", "smart": "Smart", "name": "Name only"}[self.cfg["listen_mode"]]))
    def place(self):
        q = self.show; x, y = round(q.ax.x - MID), round(q.ay.x - q.cy)
        if (self.stage.x(), self.stage.y(), self.stage.width()) != (x, y, W): self.stage.setGeometry(x, y, W, H)
        self.touch.place(QRect(round(q.ax.to - MID), round(q.ay.to - q.cy), W, H), q.touch())
    def _glass(self):
        """The blurred picture of what is behind the box, as a texture, and where it lies."""
        q = self.show
        if not (q.cur or q.ba.x > .05) or gl.veil.shared: self.frost.want = None; return None      # shared: it would photograph itself
        w, h = max(q.bw.x, q.bw.to) + 24, max(q.bh.x, q.bh.to) + 24; z = self.z; top = min(q.top(), q.top(h)) - 12 if q.up else q.top() - 12; x, y = MID - w / 2, top; sx, sy = self.stage.x() + x, self.stage.y() + y
        l, t = max(0, round(sx * z)), max(0, round(sy * z)); r, b = min(D.PW, round((sx + w) * z)), min(D.PH, round((sy + h) * z))
        if r - l < 8 or b - t < 8: return None
        self.frost.want = (l, t, r - l, b - t); self.frost.wake.set(); g = self.frost.got
        if not g: return None
        if g is not self.pic_for:
            if self.pic: self.pic.destroy()
            self.pic = self.canvas.picture(QImage(g[3], g[1], g[2], g[1] * 4, QImage.Format_RGBA8888)); self.pic_for = g
        (l, t, w, h) = g[0]; return self.pic, (l / z - self.stage.x(), t / z - self.stage.y(), w / z, h / z)
    def _notes(self):
        q = self.show; live = [n for n in q.notes if not n.dead]
        for n in live:
            if n not in self.boxes:
                self.boxes[n] = Touch(lambda *_a: None, lambda *_a: None, lambda name, e, n=n: n.shut(q.now), lambda name, n=n: setattr(n.hover, "to", 1 if name else 0)); r = n.end.adjusted(-8, -8, 0, 0); self.boxes[n].place(r, [("note", QRectF(8, 8, n.end.width(), n.end.height()), 14), ("note", QRectF(0, 0, 20, 20), 10)])
        for n in [n for n in self.boxes if n not in live]: b = self.boxes.pop(n); b.hide(); b.deleteLater()

    # -- events ---------------------------------------------------------------
    def on(self, name, k):
        if name == "trace": return self.trace.feed(k["a"], time.perf_counter())
        if name == "debug": return self.debug(k["on"])
        if name == "share": return self.share(k["on"])
        if name == "pair": return self.pair()
        if name == "language": return self.tongue(k["to"])
        if self.phone: self.phone.news(name, k)
        self.show.on(name, k)
        if name == "phone": self.linked.setText("Connect a phone..." if not k["on"] else f"Connected: {k['text']}")
        if name == "ready": self._tray_text()
        elif name in ("asleep", "awake"): self.show.redo(); self._tray_text()
        elif name == "question" and k.get("kind") == "text": self.box.clear()
        elif name == "bye": self.unfocus()
    def hover(self, n): self.show.over = n
    def press(self, n, e):
        q = self.show; q.down = n; self.moved = False
        if n == "field": self.focus()
        elif n in ("icon", "box"): self.grab = e.globalPosition()
    def move(self, e):
        if self.grab is None: return
        d = e.globalPosition() - self.grab
        if self.moved or d.manhattanLength() > 5:
            q = self.show; self.moved, self.grab, q.home = True, e.globalPosition(), None; a = self.screen
            for s, v, lo, hi in ((q.ax, d.x(), a.left() + 30, a.right() - 30), (q.ay, d.y(), a.top() + 40, a.bottom() - 40)): s.to = max(lo, min(hi, s.to + v)); s.f = 5
    def release(self, n, _e):
        q = self.show; was, q.down, dragged = q.down, None, self.moved; self.grab = None; self.moved = False; q.ax.f = q.ay.f = 2.0
        if dragged or n != was: return
        do = {"halt": self.halt, "yes": lambda: self.answer(True), "no": lambda: self.answer(False), "mic": self.mic, "name": lambda: self.ears("name"), "smart": lambda: self.ears("smart"), "all": lambda: self.ears("all"), "more": q.settings, "mode": self.mode, "sleep": self.sleep, "stop": self.stop, "quit": self.quit, "debug": self.debug, "share": self.share, "phone": self.pair, "auto": lambda: self.tongue("auto"), "en": lambda: self.tongue("en"), "he": lambda: self.tongue("he")}.get(n)
        if do: do()
        elif n in ("icon", "box") and q.asleep: self.agent and self.agent.wake()
        elif n == "box" and q.text and not q.kind: q.text = ""       # click an answer to dismiss it
        elif n == "icon" and not q.kind:
            if q.text: q.text = ""
            else: q.panel = not q.panel; q.panel or self.unfocus()
    def halt(self):
        """The round button in the pill: stops the work, or stops listening when there is none."""
        if self.agent: self.agent.stop_all() if self.agent.tasks else self.agent.rest()
    def stop(self): self.show.panel = False; self.agent and self.agent.stop_all()
    def sleep(self):
        if self.agent: self.agent.wake() if self.show.asleep else self.agent.rest()
    def quit(self): self.agent.bye() if self.agent else self.on("bye", {})
    def answer(self, v):
        if self.agent and self.show.kind == "yesno": self.agent.reply(v)
    def mode(self): self.cfg["auto"] = not self.cfg["auto"]; config.save(self.cfg); self.show.redo()
    def ears(self, new):
        """What counts as a request: all, smart or name."""
        self.cfg["listen_mode"] = new; config.save(self.cfg); self.show.redo()
        if self.agent: self.agent.listen(new)
    def tongue(self, new):
        """Which language they speak; the next sentence is already heard that way."""
        self.cfg["language"] = new; config.save(self.cfg); self.show.redo(); self.phone and self.phone.tell({"t": "lang", "v": new})
    def debug(self, on=None):
        self.cfg["debug"] = not self.cfg["debug"] if on is None else on; config.save(self.cfg); self.trace.changed = time.perf_counter(); self.show.redo(); self.bug.setChecked(self.cfg["debug"])
        if on is not None: self.show.say("Debug on" if on else "Debug off", 1.3)
    def share(self, on=None):
        """Lets others see Glide in a screen share, or not."""
        on = self.cfg["shared"] = not self.cfg["shared"] if on is None else on; config.save(self.cfg); gl.veil.share(on); self.show.redo(); self.seen.setChecked(on)
        if not self.show.panel: self.show.say("Visible in screen sharing" if on else "Hidden in screen sharing", 1.8)
    def pair(self):
        """Lets phones in and shows the code that a new one needs."""
        if not self.phone: return
        self.show.panel = False; self.unfocus()
        def go():               # making the key the first time takes a moment
            try: self.phone.start(); dormant.ensure(); self.bus("code", text=self.phone.new_code())
            except OSError as e: self.bus("error", text=f"The phone cannot connect: {e}")
        self.cfg["phone"] = True; config.save(self.cfg); self.door.setChecked(True); threading.Thread(target=go, daemon=True).start()
    def phones(self, on):
        """Phones may connect, or not at all."""
        if on: return self.pair()
        self.cfg["phone"] = False; config.save(self.cfg); self.phone and self.phone.stop(); self.show.say("Phones cannot connect now", 2)
    def forget(self): self.phone and (self.phone.forget(), self.show.say("Forgot all phones", 1.8))
    def mic(self):
        if self.listener: self.listener.muted = not self.listener.muted; log.log("microphone:", "switched off" if self.listener.muted else "switched on"); self.show.redo()

    # -- typing ---------------------------------------------------------------
    def focus(self):
        # Nothing here normally takes the focus, so it cannot steal it from the app being controlled.
        f = D.foreground(); self.before = f["hwnd"] if f["pid"] != D.ME else self.before
        self.touch.setWindowFlag(Qt.WindowDoesNotAcceptFocus, False); self.touch.show(); self.touch.activateWindow(); self.box.show(); self.box.setFocus(); self.show.field.update(focus=True, since=self.show.now)
    def unfocus(self):
        if not self.show.field["focus"]: return
        self.show.field["focus"] = False; self.box.hide(); self.touch.setWindowFlag(Qt.WindowDoesNotAcceptFocus, True); self.touch.show()
        if self.before and D.alive(self.before): D.focus(self.before)
    def escape(self): self.show.panel = False; self.unfocus()
    def typed(self, *_a): self.show.field.update(text=self.box.text(), at=self.box.cursorPosition(), since=self.show.now)
    def enter(self):
        t = self.box.text().strip(); self.box.clear(); self.unfocus()
        if not t or not self.agent: return
        if self.show.kind == "text": self.agent.reply(t)
        else: self.show.panel = False; threading.Thread(target=self.agent.command, args=(t,), daemon=True).start()

    # -- the little icon by the clock -------------------------------------------
    def _tray(self):
        i = QIcon()
        for s in (16, 24, 32, 48, 64, 256): i.addPixmap(QPixmap.fromImage(rig.app_icon(s)))
        QApplication.setWindowIcon(i); self.tray = QSystemTrayIcon(i); self.menu = QMenu(); self.nap = QAction("Sleep"); self.nap.triggered.connect(self.sleep); self.out = QAction("Close Glide"); self.out.triggered.connect(self.quit); self.bug = QAction("Debug"); self.bug.setCheckable(True); self.bug.setChecked(self.cfg["debug"]); self.bug.triggered.connect(lambda *_a: self.debug()); self.seen = QAction("Show in screen sharing"); self.seen.setCheckable(True); self.seen.setChecked(self.cfg["shared"]); self.seen.triggered.connect(lambda *_a: self.share()); self.linked = QAction("Connect a phone..."); self.linked.triggered.connect(lambda *_a: self.pair()); self.door = QAction("Allow phones"); self.door.setCheckable(True); self.door.setChecked(self.cfg["phone"]); self.door.triggered.connect(self.phones); self.shed = QAction("Forget all phones"); self.shed.triggered.connect(lambda *_a: self.forget()); self.sub = self.menu.addMenu("Phone"); [self.sub.addAction(x) for x in (self.linked, self.door, self.shed)]; self.menu.addAction(self.nap); self.menu.addAction(self.seen); self.menu.addAction(self.bug); self.menu.addAction(self.out)
        self.tray.setContextMenu(self.menu); self.tray.activated.connect(lambda why: why == QSystemTrayIcon.Trigger and setattr(self.show, "panel", not self.show.panel)); self.tray.setToolTip("Glide is getting ready"); self.tray.show()
    def _tray_text(self): self.nap.setText("Wake up" if self.show.asleep else "Sleep"); self.tray.setToolTip("Glide is asleep" if self.show.asleep else "Glide is listening")

def window_class():
    b = D.C.create_unicode_buffer(64); D.u32.GetClassNameW(D.u32.GetForegroundWindow(), b, 64); return b.value
def full_screen():
    """Is a game or a video filling the screen? Then the idle icon draws less often."""
    h = D.u32.GetForegroundWindow()
    if not h: return False
    b = D.C.create_unicode_buffer(64); D.u32.GetClassNameW(h, b, 64); return b.value not in ("Progman", "WorkerW") and D.rect(h) == (0, 0, D.PW, D.PH)
