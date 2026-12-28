"""What the PC plays, for the phone. Windows mixes everything that any program plays on any output and hands it over (process loopback, Windows 10 2004 and
later), so headphones, speakers and a separate device for calls all count, and nothing changes for whoever listens at the PC. Nothing is kept."""
import ctypes as C, threading, time
from ctypes import wintypes as W
import numpy as np
from comtypes import COMMETHOD, GUID, HRESULT, COMObject, IUnknown

RATE, FRAME = 48000, 960          # 20 ms, what Opus likes
SILENT, LINGER = 8, 1.5           # quieter than this (of 32768) is silence, and after so many seconds of it nothing is sent

class IOperation(IUnknown):
    _iid_ = GUID("{72A22D78-CDE4-431D-B8CC-843A71199B6D}")
    _methods_ = [COMMETHOD([], HRESULT, "GetActivateResult", (["out"], C.POINTER(HRESULT), "result"), (["out"], C.POINTER(C.POINTER(IUnknown)), "found"))]
class IHandler(IUnknown):
    _iid_ = GUID("{41D949AB-9862-444A-80F6-C261334DA5EB}")
    _methods_ = [COMMETHOD([], HRESULT, "ActivateCompleted", (["in"], C.POINTER(IOperation), "op"))]
class IAgile(IUnknown): _iid_ = GUID("{94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90}"); _methods_ = []
class IAudioClient(IUnknown):
    _iid_ = GUID("{1CB9AD4C-DBFA-4C32-B178-C2F568A703B2}")
    _methods_ = [COMMETHOD([], HRESULT, "Initialize", (["in"], W.DWORD, "mode"), (["in"], W.DWORD, "flags"), (["in"], C.c_longlong, "buffer"), (["in"], C.c_longlong, "period"), (["in"], C.c_void_p, "format"), (["in"], C.c_void_p, "session")),
                 *(COMMETHOD([], HRESULT, n, (["in"], C.c_void_p, "x")) for n in ("GetBufferSize", "GetStreamLatency", "GetCurrentPadding")),
                 COMMETHOD([], HRESULT, "IsFormatSupported", (["in"], W.DWORD, "mode"), (["in"], C.c_void_p, "format"), (["in"], C.c_void_p, "closest")),
                 COMMETHOD([], HRESULT, "GetMixFormat", (["in"], C.c_void_p, "x")), COMMETHOD([], HRESULT, "GetDevicePeriod", (["in"], C.c_void_p, "x"), (["in"], C.c_void_p, "y")),
                 COMMETHOD([], HRESULT, "Start"), COMMETHOD([], HRESULT, "Stop"), COMMETHOD([], HRESULT, "Reset"), COMMETHOD([], HRESULT, "SetEventHandle", (["in"], W.HANDLE, "event")),
                 COMMETHOD([], HRESULT, "GetService", (["in"], C.POINTER(GUID), "iid"), (["out"], C.POINTER(C.POINTER(IUnknown)), "found"))]
class ICapture(IUnknown):
    _iid_ = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
    _methods_ = [COMMETHOD([], HRESULT, "GetBuffer", (["out"], C.POINTER(C.c_void_p), "data"), (["out"], C.POINTER(C.c_uint32), "frames"), (["out"], C.POINTER(W.DWORD), "flags"), (["in"], C.c_void_p, "at", None), (["in"], C.c_void_p, "clock", None)),
                 COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], C.c_uint32, "frames")), COMMETHOD([], HRESULT, "GetNextPacketSize", (["out"], C.POINTER(C.c_uint32), "frames"))]

class Format(C.Structure):
    _pack_ = 1; _fields_ = [("tag", W.WORD), ("channels", W.WORD), ("rate", W.DWORD), ("bytes", W.DWORD), ("align", W.WORD), ("bits", W.WORD), ("extra", W.WORD)]
class Params(C.Structure): _fields_ = [("kind", C.c_int), ("pid", W.DWORD), ("mode", C.c_int)]
class Variant(C.Structure): _fields_ = [("vt", W.WORD), ("r", W.WORD * 3), ("size", W.ULONG), ("data", C.c_void_p)]

class Done(COMObject):
    _com_interfaces_ = [IHandler, IAgile]
    def __init__(self): super().__init__(); self.ready = threading.Event()
    def ActivateCompleted(self, *a): self.ready.set(); return 0

_com = threading.local()          # COM is set up once for each thread, however often the capture starts again

class Loop:
    """Everything that is played on this PC except by this program, as 16 bit stereo. Made, read and closed on one thread."""
    def __init__(self):
        k = C.WinDLL("kernel32", use_last_error=True); ole = C.WinDLL("ole32"); act = C.WinDLL("mmdevapi").ActivateAudioInterfaceAsync
        act.argtypes = [W.LPCWSTR, C.POINTER(GUID), C.c_void_p, C.POINTER(IHandler), C.POINTER(C.POINTER(IOperation))]; act.restype = C.HRESULT
        if not getattr(_com, "on", False): ole.CoInitializeEx(None, 0); _com.on = True
        self.client = self.cap = None
        p = Params(1, k.GetCurrentProcessId(), 1); v = Variant(vt=65, size=C.sizeof(p), data=C.addressof(p)); done = Done(); op = C.POINTER(IOperation)()        # 1: process loopback; 1: all but this process tree
        act("VAD\\Process_Loopback", C.byref(IAudioClient._iid_), C.byref(v), done.QueryInterface(IHandler), C.byref(op))
        if not done.ready.wait(5): raise OSError("Windows did not hand over the sound")
        hr, found = op.GetActivateResult()
        if hr < 0 or not found: raise OSError(f"Windows does not hand over the sound: {hr & 0xffffffff:#x}")
        self.client = found.QueryInterface(IAudioClient); f = Format(1, 2, RATE, RATE * 4, 4, 16, 0)
        self.client.Initialize(0, 0x00020000 | 0x80000000 | 0x08000000, 2_000_000, 0, C.addressof(f), None)         # loopback, converted to our format
        self.cap = self.client.GetService(C.byref(ICapture._iid_)).QueryInterface(ICapture); self.client.Start()
    def read(self):
        """All that has come since the last time, as bytes; maybe nothing."""
        out = []
        while self.cap.GetNextPacketSize():
            data, n, flags = self.cap.GetBuffer(); out.append(bytes(n * 4) if flags & 2 else C.string_at(data, n * 4)); self.cap.ReleaseBuffer(n)
        return b"".join(out)
    def close(self):
        try: self.client and self.client.Stop()
        except Exception: pass            # COMError is not an OSError; the device may be gone
        self.cap = self.client = None

class Opus:
    """Makes it about 12 times smaller. The first packet's settings are fixed, so the phone knows them without asking (Sound.java)."""
    def __init__(self):
        import av
        self.av, self.at = av, 0; c = self.c = av.CodecContext.create("libopus", "w"); c.sample_rate, c.layout, c.format, c.bit_rate = RATE, "stereo", "s16", 128_000; c.options = {"frame_duration": "20", "application": "audio"}; c.open()
    def __call__(self, b):
        f = self.av.AudioFrame.from_ndarray(np.frombuffer(b, "<i2").reshape(1, -1), format="s16", layout="stereo"); f.sample_rate = RATE; f.pts = self.at; self.at += FRAME
        return [bytes(p) for p in self.c.encode(f)]

class Stream(threading.Thread):
    """Sends it for as long as something is playing. send(bytes) gets one packet of 20 ms; empty means: now it is quiet, the rest is not late."""
    WAIT = 1            # seconds before it is tried again
    def __init__(self, send, failed, plain=False, source=Loop):
        super().__init__(daemon=True, name="phone-sound"); self.send, self.failed, self.plain, self.source, self.end = send, failed, plain, source, threading.Event()
    def stop(self): self.end.set()
    def run(self):
        tries = 0
        while not self.end.is_set():
            loop, t = None, time.monotonic()
            try: loop = self.source(); self.pump(loop)
            except Exception as e:                  # the sound service was restarted, for example
                tries = 1 if time.monotonic() - t > 30 else tries + 1
                if tries >= 5: self.end.set(); self.failed(e); return
                self.end.wait(self.WAIT)
            finally: loop and loop.close()
    def pump(self, loop):
        pack = (lambda b: [b]) if self.plain else Opus(); n, rest, heard, on = FRAME * 4, b"", 0.0, False
        while not self.end.is_set():
            rest += loop.read()
            while len(rest) >= n:
                b, rest = rest[:n], rest[n:]; a = np.frombuffer(b, "<i2"); now = time.monotonic()
                if a.max() > SILENT or a.min() < -SILENT: heard, on = now, True
                elif on and now - heard > LINGER: on = False; self.send(b"")
                if on: [self.send(p) for p in pack(b)]
            self.end.wait(.008)
