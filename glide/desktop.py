"""Windows: screenshots, what is clickable, mouse and keyboard, and noticing the user."""
import math
import base64, ctypes as C, io, json, re, subprocess, threading, time, webbrowser
from ctypes import wintypes as W
from pathlib import Path

u32, k32 = C.WinDLL("user32", use_last_error=True), C.WinDLL("kernel32", use_last_error=True)
u32.SetProcessDpiAwarenessContext.argtypes = [C.c_void_p]
u32.SetProcessDpiAwarenessContext(C.c_void_p(-4))
for f, r, a in [("GetForegroundWindow", W.HWND, []), ("SetForegroundWindow", W.BOOL, [W.HWND]), ("IsWindow", W.BOOL, [W.HWND]),
                ("IsIconic", W.BOOL, [W.HWND]), ("ShowWindow", W.BOOL, [W.HWND, C.c_int]), ("WindowFromPoint", W.HWND, [W.POINT]),
                ("GetAncestor", W.HWND, [W.HWND, W.UINT]), ("GetWindowTextW", C.c_int, [W.HWND, W.LPWSTR, C.c_int]),
                ("GetWindowRect", W.BOOL, [W.HWND, C.POINTER(W.RECT)]), ("GetClassNameW", C.c_int, [W.HWND, W.LPWSTR, C.c_int]),
                ("GetWindowThreadProcessId", W.DWORD, [W.HWND, C.POINTER(W.DWORD)]), ("GetAsyncKeyState", C.c_short, [C.c_int]),
                ("GetCursorPos", W.BOOL, [C.POINTER(W.POINT)]), ("BringWindowToTop", W.BOOL, [W.HWND])]:
    fn = getattr(u32, f); fn.restype, fn.argtypes = r, a
k32.OpenProcess.restype = W.HANDLE; k32.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
k32.CloseHandle.argtypes = [W.HANDLE]
k32.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD)]
ME = k32.GetCurrentProcessId()
PW, PH = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)
SHOT_W = min(1280, PW); SCALE = PW / SHOT_W; SHOT_H = round(PH / SCALE)

class MI(C.Structure):
    _fields_ = [("dx", W.LONG), ("dy", W.LONG), ("data", W.DWORD), ("flags", W.DWORD), ("time", W.DWORD), ("extra", C.c_size_t)]
class KI(C.Structure):
    _fields_ = [("vk", W.WORD), ("scan", W.WORD), ("flags", W.DWORD), ("time", W.DWORD), ("extra", C.c_size_t)]
class _U(C.Union): _fields_ = [("mi", MI), ("ki", KI)]
class INPUT(C.Structure): _fields_ = [("type", W.DWORD), ("u", _U)]
class LII(C.Structure): _fields_ = [("cb", W.UINT), ("t", W.DWORD)]
u32.SendInput.argtypes = [W.UINT, C.POINTER(INPUT), C.c_int]; u32.SendInput.restype = W.UINT

VK = {"ctrl": 17, "control": 17, "shift": 16, "alt": 18, "win": 91, "enter": 13, "return": 13, "tab": 9, "esc": 27, "escape": 27,
      "space": 32, "backspace": 8, "delete": 46, "del": 46, "up": 38, "down": 40, "left": 37, "right": 39, "home": 36, "end": 35,
      "pageup": 33, "pagedown": 34, "insert": 45, "printscreen": 44, "prtsc": 44, "menu": 93, "playpause": 179, "nexttrack": 176, "prevtrack": 177, "volumeup": 175,
      "volumedown": 174, "mute": 173, **{f"f{i}": 111 + i for i in range(1, 13)},
      **{c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"},
      ",": 188, ".": 190, "/": 191, "-": 189, "=": 187, "+": 187, ";": 186, "[": 219, "]": 221, "\\": 220, "'": 222, "`": 192, "capslock": 20, "stop": 178}
EXT = {33, 34, 35, 36, 37, 38, 39, 40, 45, 46, 91}

class Stopped(Exception): pass

class User(threading.Thread):
    """Polls for the user's own input. No hooks, so it can never make the mouse lag."""
    def __init__(self, on_stop):
        super().__init__(daemon=True, name="user-watch")
        self.on_stop, self.last, self.keyed, self.ours, self.pos, self._esc = on_stop, 0.0, 0.0, 0.0, None, 0.0   # last: any input; keyed: keys and buttons
        self.lock = threading.Lock()
    def mark(self, pos=None):
        with self.lock:
            self.ours = time.monotonic()
            if pos: self.pos = pos
    def run(self):
        info = LII(C.sizeof(LII)); seen = None; prev = cursor()
        while True:
            time.sleep(0.015); now = time.monotonic()
            if u32.GetAsyncKeyState(27) & 1 and now - self.ours > 0.15:
                if now - self._esc < 1: self._esc = 0; self.on_stop()
                else: self._esc = now
            p = cursor(); u32.GetLastInputInfo(C.byref(info))
            with self.lock:
                quiet = now - self.ours > 0.12
                if quiet:       # a mouse lying on the desk reports input all day long, so only real movement or a key held down counts
                    if abs(p[0] - prev[0]) + abs(p[1] - prev[1]) > 3: self.last = now
                    if seen is not None and info.t != seen and any(u32.GetAsyncKeyState(v) & 0x8000 for v in range(1, 255)): self.last = self.keyed = now
            prev, seen = p, info.t
    def busy(self, idle=0.6): return time.monotonic() - self.last < idle
    def typing(self, idle=0.6): return time.monotonic() - self.keyed < idle

def cursor():
    p = W.POINT(); u32.GetCursorPos(C.byref(p)); return p.x, p.y

_mag = None; pointer_shown = True
def show_pointer(on):
    """Hides or shows Windows' own pointer everywhere, while ours is drawn in its place. Windows brings it back by itself if this program dies.
    Always from the same thread."""
    global _mag, pointer_shown
    if on == pointer_shown: return
    try:
        if _mag is None: _mag = C.WinDLL("magnification"); _mag.MagInitialize()
        if not _mag.MagShowSystemCursor(1 if on else 0): return
    except OSError: return
    pointer_shown = on
    if on: x, y = cursor(); u32.SetCursorPos(x, y)          # it is only drawn again once something moves it

def win_info(h):
    if not h: return {"hwnd": 0, "title": "", "exe": "", "pid": 0}
    t = C.create_unicode_buffer(300); u32.GetWindowTextW(h, t, 300)
    pid = W.DWORD(); u32.GetWindowThreadProcessId(h, C.byref(pid)); exe = ""
    p = k32.OpenProcess(0x1000, False, pid.value)
    if p:
        b, n = C.create_unicode_buffer(600), W.DWORD(600)
        if k32.QueryFullProcessImageNameW(p, 0, b, C.byref(n)): exe = Path(b.value).name.lower()
        k32.CloseHandle(p)
    return {"hwnd": h, "title": t.value, "exe": exe, "pid": pid.value}

def foreground(): return win_info(u32.GetForegroundWindow())
def alive(h): return bool(h and u32.IsWindow(h))
def rect(h):
    r = W.RECT(); u32.GetWindowRect(h, C.byref(r)); return r.left, r.top, r.right, r.bottom

def focus(h):
    if u32.GetForegroundWindow() == h: return True
    if u32.IsIconic(h): u32.ShowWindow(h, 9)
    for _ in range(3):
        me, fg = k32.GetCurrentThreadId(), u32.GetWindowThreadProcessId(u32.GetForegroundWindow(), None)
        u32.AttachThreadInput(me, fg, True); u32.BringWindowToTop(h); u32.SetForegroundWindow(h); u32.AttachThreadInput(me, fg, False)
        time.sleep(0.08)
        if u32.GetForegroundWindow() == h: return True
    return False

# -- seeing ------------------------------------------------------------------
PASSWORD_APPS = {"1password.exe", "bitwarden.exe", "keepassxc.exe", "keepass.exe", "dashlane.exe", "lastpass.exe", "proton pass.exe", "protonpass.exe", "credentialuibroker.exe"}
_tls = threading.local()
class NoVeil:       # the window code puts gl.veil here; tests and benches have no windows of ours to hide
    shared = False
    def __enter__(self): return self
    def __exit__(self, *_): pass
veil = NoVeil()

def camera():
    """For taking pictures of the screen; every thread needs its own. mss asks Windows for CAPTUREBLT, which blinks the mouse pointer with every
    picture. It was for see-through windows before Windows 8; now they are in the picture without it."""
    import mss
    from mss.windows import gdi
    gdi.CAPTUREBLT = 0; return mss.MSS()

def _grab():
    if not hasattr(_tls, "mss"): _tls.mss = camera()
    return _tls.mss.grab({"left": 0, "top": 0, "width": PW, "height": PH})

def screenshot():
    """base64 JPEG of the main screen; password manager windows are painted black."""
    from PIL import Image, ImageDraw
    with veil: g = _grab()
    im = Image.frombytes("RGB", g.size, bytes(g.raw), "raw", "BGRX")
    d = ImageDraw.Draw(im); hidden = []
    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        if u32.IsWindowVisible(h) and not u32.IsIconic(h) and win_info(h)["exe"] in PASSWORD_APPS: hidden.append(rect(h))
        return True
    u32.EnumWindows(each, 0)
    for r in hidden: d.rectangle(r, fill="black")
    b = io.BytesIO(); im.resize((SHOT_W, SHOT_H), Image.BILINEAR).save(b, "JPEG", quality=72)
    return base64.b64encode(b.getvalue()).decode()

def sample():
    """The screen as coarse dots, one in 8: about 20 ms, only for comparing two moments."""
    import numpy as np
    g = _grab(); return np.frombuffer(g.raw, np.uint8).reshape(g.height, g.width, 4)[4::8, 4::8, :3].astype(np.int16)
def moved(a, b):
    """Which tiles (about 120 pixels wide) differ. A blinking text cursor is too small to count."""
    d = abs(a - b).max(2) > 16; h, w = d.shape[0] // 15, d.shape[1] // 15
    return d[:h * 15, :w * 15].reshape(h, 15, w, 15).sum((1, 3)) > 2

def around(m, n=2):
    """The same tiles and those near them: a video has quiet parts too."""
    m = m.copy()
    for _ in range(n): c = m.copy(); m[1:] |= c[:-1]; m[:-1] |= c[1:]; c = m.copy(); m[:, 1:] |= c[:, :-1]; m[:, :-1] |= c[:, 1:]
    return m

class Still:
    """Has the screen reacted to an action, and is it done moving? Parts that move by themselves (a video, a call, our icon) do not count:
    waiting for those to stop used to cost the full 0.6 s after every step."""
    def __init__(self, first=None): self.first, self.before, self.own, self.busy = sample() if first is None else first, None, None, False
    def mark(self):
        """Right before acting."""
        self.before = sample(); self.own = around(moved(self.first, self.before), 1); self.busy = self.own.mean() > 0.6       # busy: a video fills the screen
        if self.busy: self.own[:] = False
    def wait(self, stop, most, slow, quiet=0.08, until=lambda: False):
        """Until something changed and then stayed the same for `quiet` s; `slow` s when nothing changes at all, and never more than `most`."""
        if self.before is None: self.mark()
        t0, prev, at, acted = time.monotonic(), self.before, 0.0, False; stop.wait(0.05)
        while (t := time.monotonic() - t0) < most and not stop.is_set() and not until():
            now = sample(); acted = acted or bool((moved(self.before, now) & ~self.own).any())
            if (moved(prev, now) & ~self.own).sum() > (2 if veil.shared else 0): at = t        # shared: our own pointer is in the picture
            if t - at >= quiet and (acted or t >= slow): return
            prev = now; stop.wait(0.03)
    def settle(self, stop): most = 0.35 if self.busy or veil.shared else 0.6; self.wait(stop, most, 0.2)

KINDS = {50000: "button", 50002: "checkbox", 50003: "combo", 50004: "field", 50005: "link", 50007: "item", 50011: "menu item",
         50013: "radio", 50019: "tab", 50024: "tree item", 50029: "data", 50030: "document", 50031: "split button"}

def _uia():
    if not hasattr(_tls, "uia"):
        import comtypes, comtypes.client
        try: comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError: pass
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen import UIAutomationClient as U
        a = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation)
        cr = a.CreateCacheRequest()
        for p in (30001, 30003, 30005, 30006, 30007, 30010, 30019, 30022): cr.AddProperty(p)
        cond = a.CreatePropertyCondition(30003, 50000)
        for k in list(KINDS)[1:]: cond = a.CreateOrCondition(cond, a.CreatePropertyCondition(30003, k))
        cond = a.CreateAndCondition(cond, a.CreatePropertyCondition(30022, False))
        _tls.uia, _tls.cr, _tls.cond = a, cr, cond
    return _tls.uia

def shortcut(fast, menu):
    """How Windows describes a button's shortcut ('Control+B', 'Alt, 1') -> how we write it ('ctrl+b', 'alt 1'), or ''."""
    from .brain import combos
    for s in (fast, menu):
        try: row = combos((s or "").strip())
        except ValueError: continue
        try: [keys(k) for k in row]
        except ValueError: continue
        if len(row) < 5 and (row[0].split("+")[0] in ("ctrl", "alt", "win") or re.fullmatch(r"(shift\+)?f\d+", row[0])): return " ".join(row)
    return ""

_slow = {}      # window -> (when to try again, how often it was too slow). WhatsApp needs 8 s: asking every time cost 1.2 s per step and kept it frozen
def elements(hwnd, limit=90, budget=1.2):
    """Clickable things in a window: [{n, kind, name, x, y (screenshot pixels), password}]. Gives up after `budget` s."""
    box = []; until, n = _slow.get(hwnd, (0, 0))
    if time.monotonic() < until: return []
    def work():
        try:
            a = _uia(); found = a.ElementFromHandle(hwnd).FindAllBuildCache(4, _tls.cond, _tls.cr); wr = rect(hwnd); out = []
            for i in range(min(found.Length, 600)):
                e = found.GetElement(i); r = e.CachedBoundingRectangle; name = (e.CachedName or "").strip()
                pw = bool(e.CachedIsPassword); kind = KINDS.get(e.CachedControlType, "?")
                if r.right - r.left < 4 or r.bottom - r.top < 4 or not (name or kind == "field") or kind == "document": continue
                x, y = (r.left + r.right) // 2, (r.top + r.bottom) // 2
                if not (max(0, wr[0]) <= x < min(PW, wr[2]) and max(0, wr[1]) <= y < min(PH, wr[3])): continue
                out.append({"n": len(out) + 1, "kind": kind, "name": re.sub(r"\s+", " ", name)[:60], "x": round(x / SCALE), "y": round(y / SCALE), "password": pw, "keys": shortcut(e.CachedAcceleratorKey, e.CachedAccessKey),
                            "w": round((r.right - r.left) / SCALE), "h": round((r.bottom - r.top) / SCALE)})
                if len(out) >= limit: break
            box.append(out)
        except Exception: pass
    t = threading.Thread(target=work, daemon=True); t.start(); t.join(budget)
    if t.is_alive(): _slow[hwnd] = (time.monotonic() + min(300, 10 * 4 ** n), n + 1)
    elif box: _slow.pop(hwnd, None)
    return box[0] if box else []

def _on_side(fn, budget=0.6):
    """UI Automation can hang on a frozen app, so ask from a side thread. None = no answer."""
    box = []
    def work():
        try: box.append(fn(_uia()))
        except Exception: pass
    t = threading.Thread(target=work, daemon=True); t.start(); t.join(budget)
    return box[0] if box else None

def at_point(x, y):
    """What is really under a screenshot point: {name, kind, password}, or None if unknown."""
    def f(a):
        e = a.ElementFromPoint(W.tagPOINT(round(x * SCALE), round(y * SCALE)))
        return {"name": (e.CurrentName or "")[:200], "kind": KINDS.get(e.CurrentControlType, "?"), "password": bool(e.CurrentIsPassword)}
    return _on_side(f)

def focused():
    def f(a):
        e = a.GetFocusedElement()
        return {"name": (e.CurrentName or "")[:200], "kind": KINDS.get(e.CurrentControlType, "?"), "password": bool(e.CurrentIsPassword)}
    return _on_side(f)

def window_at(x, y): return win_info(u32.WindowFromPoint(W.POINT(round(x * SCALE), round(y * SCALE))))
def is_ours(x, y):
    """Our icon or a comment box is there. The pointer effect does not count: clicks go straight through it."""
    h = u32.WindowFromPoint(W.POINT(round(x * SCALE), round(y * SCALE)))
    return win_info(h)["pid"] == ME and not u32.GetWindowLongW(h, -20) & 0x20

# -- acting ------------------------------------------------------------------
class Hands:
    """One mouse and keyboard, shared by both tasks through `lock`."""
    def __init__(self, user, on_glide=lambda *a: None, on_press=lambda what: None):
        self.user, self.on_glide, self.on_press, self.lock = user, on_glide, on_press, threading.RLock()     # on_press: click | down | up, for the show

    def _send(self, *evs, pos=None):
        self.user.mark(pos)
        a = (INPUT * len(evs))(*evs)
        if u32.SendInput(len(evs), a, C.sizeof(INPUT)) != len(evs): raise OSError("Windows blocked the input (is that window running as administrator?)")
        self.user.mark()

    def wait_for_user(self, stop, mouse=True):
        """mouse=False: keys and typing do not mind a hand on the mouse."""
        t = time.monotonic()
        while self.user.typing() or mouse and self.user.busy(0.3) and time.monotonic() - t < 1:      # a hand resting on the mouse must not block it for good
            if stop.is_set(): raise Stopped
            time.sleep(0.05)
        if stop.is_set(): raise Stopped

    def _mouse(self, flags, x=0, y=0, data=0):
        return INPUT(0, _U(mi=MI(x, y, data & 0xffffffff, flags, 0, 0)))
    def _goto(self, px, py):
        self._send(self._mouse(0x8001, round(px * 65535 / (PW - 1)), round(py * 65535 / (PH - 1))), pos=(px, py))

    def glide(self, x, y, stop, secs=0.12):
        px, py = min(PW - 1, max(0, round(x * SCALE))), min(PH - 1, max(0, round(y * SCALE)))
        sx, sy = cursor(); t0 = time.monotonic()
        self.on_glide(px, py)
        while (k := (time.monotonic() - t0) / secs) < 1:
            if stop.is_set(): raise Stopped
            e = 1 - (1 - k) ** 3
            self._goto(round(sx + (px - sx) * e), round(sy + (py - sy) * e)); time.sleep(0.008)
        self._goto(px, py)

    def click(self, x, y, stop, button="left", times=1):
        self.glide(x, y, stop); d, u = (2, 4) if button == "left" else (8, 16)
        for _ in range(times): self._send(self._mouse(d), self._mouse(u)); self.on_press("click"); time.sleep(0.04)

    def drag(self, x1, y1, x2, y2, stop):
        """Like a hand: press, hold, pull a little so the app sees a drag, travel, hover over the target, let go."""
        self.glide(x1, y1, stop); time.sleep(0.08)
        ax, ay = cursor(); bx, by = min(PW - 1, max(0, round(x2 * SCALE))), min(PH - 1, max(0, round(y2 * SCALE)))
        far = math.hypot(bx - ax, by - ay) or 1; ux, uy = (bx - ax) / far, (by - ay) / far
        self._send(self._mouse(2)); self.on_press("down")
        try:
            time.sleep(0.14)
            first = min(far, 14)
            for i in range(1, 8): self._check(stop); self._goto(round(ax + ux * first * i / 7), round(ay + uy * first * i / 7)); time.sleep(0.015)
            time.sleep(0.05); self.on_glide(bx, by); t0, secs = time.monotonic(), min(0.9, 0.3 + far / 2200)
            while (k := (time.monotonic() - t0) / secs) < 1:
                self._check(stop); e = k * k * (3 - 2 * k); d = first + (far - first) * e
                self._goto(round(ax + ux * d), round(ay + uy * d)); time.sleep(0.01)
            for dx in (2, 0, -2, 0): self._goto(min(PW - 1, max(0, bx + dx)), by); time.sleep(0.05)     # the target only lights up on movement
            time.sleep(0.12)
        except Stopped: self._send(self._key(27), self._key(27, True)); raise           # esc cancels the drag instead of dropping it anywhere
        finally: self._send(self._mouse(4)); self.on_press("up")
    def stroke(self, pts, stop):
        """Draws one line through screenshot points without lifting the button."""
        from .strokes import dense
        px = [(min(PW - 1, max(0, round(x * SCALE))), min(PH - 1, max(0, round(y * SCALE)))) for x, y in dense(pts, 5 / SCALE)]
        self.glide(pts[0][0], pts[0][1], stop, 0.05); self._send(self._mouse(2)); self.on_press("down")
        try:
            time.sleep(0.02)
            for i, (x, y) in enumerate(px):
                if i % 8 == 0: self._check(stop)
                self._send(self._mouse(0xA001, round(x * 65535 / (PW - 1)), round(y * 65535 / (PH - 1))), pos=(x, y)); time.sleep(0.002)    # 0x2000: every point counts
            time.sleep(0.02)
        finally: self._send(self._mouse(4)); self.on_press("up")
    def _check(self, stop):
        if stop.is_set(): raise Stopped

    def scroll(self, direction, n=5):
        for _ in range(max(1, min(20, n))): self._send(self._mouse(0x800, data=120 if direction == "up" else -120)); time.sleep(0.02)

    def _key(self, vk, up=False): return INPUT(1, _U(ki=KI(vk, 0, (2 if up else 0) | (1 if vk in EXT else 0), 0, 0)))
    def press(self, combo):
        vks = keys(combo); self._send(*[self._key(v) for v in vks], *[self._key(v, True) for v in reversed(vks)])

    def type(self, text, stop):
        start = u32.GetForegroundWindow()
        for ch in text:
            if stop.is_set(): raise Stopped
            if self.user.typing(0.3): raise Interrupted("you used the mouse or keyboard while I was typing")
            if u32.GetForegroundWindow() != start: raise Interrupted("another window came to the front while I was typing")
            if ch == "\n": self._send(self._key(16), self._key(13), self._key(13, True), self._key(16, True))   # shift+enter never sends a chat
            else:
                units = ch.encode("utf-16-le"); us = [int.from_bytes(units[i:i + 2], "little") for i in range(0, len(units), 2)]
                self._send(*[INPUT(1, _U(ki=KI(0, c, 4 | up, 0, 0))) for up in (0, 2) for c in us])
            time.sleep(0.006)

class Interrupted(Exception): pass

def keys(combo):
    c = combo.lower().strip(); parts = ["+"] if c == "+" else [p.strip() for p in c.split("+") if p.strip()]
    bad = [p for p in parts if p not in VK]
    if bad or not parts: raise ValueError(f"unknown key {combo!r}")
    return [VK[p] for p in parts]

def start_apps():
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
                       capture_output=True, encoding="utf-8", timeout=30, creationflags=0x08000000)
    d = json.loads(r.stdout or "[]")
    return [(a["Name"], a["AppID"]) for a in (d if isinstance(d, list) else [d])]

def windows():
    """Every open window, front first: [{hwnd, title, exe, pid}]."""
    out, cloaked = [], W.DWORD()
    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        if u32.IsWindowVisible(h) and u32.GetWindowTextLengthW(h) and not u32.GetWindowLongW(h, -20) & 0x80:       # 0x80: tool window
            C.windll.dwmapi.DwmGetWindowAttribute(W.HWND(h), 14, C.byref(cloaked), 4); i = win_info(h)
            if not cloaked.value and i["pid"] != ME and i["title"] != "Program Manager" and i["exe"] != "textinputhost.exe": out.append(i)
        return True
    u32.EnumWindows(each, 0)
    return out

def window_of(app):
    """The open window of an app called by its Start menu name, or None."""
    q = re.sub(r"[^\w]", "", app.lower())
    if len(q) < 3: return None
    for i in windows():
        stem = re.sub(r"[^\w]", "", i["exe"].removesuffix(".exe")); title = re.sub(r"[^\w]", "", i["title"].lower())
        if stem == "applicationframehost" and title.endswith(q): return i
        if stem == q or len(q) >= 4 and stem.startswith(q) or len(q) >= 4 and stem.endswith(q) or len(stem) >= 4 and q.endswith(stem): return i
    return None

def launch(hit):
    """Opens it, or just brings it to the front when it is already open (then returns True)."""
    if hit[0] == "site": webbrowser.open(hit[2]); return False
    w = window_of(hit[1])
    if w and focus(w["hwnd"]): return True
    subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + hit[2]]); return False
