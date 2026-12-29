"""Microphone -> text. Everything here runs on this PC; audio is never saved or sent."""
import re, os, queue, threading, time, collections
import numpy as np
from .log import log as note_down, oops

RATE, BLOCK = 16000, 512
WORDS_BY = 1.5      # longest wait for the words of a pause
LAST_WORD = 0.3     # when the microphone is turned off, the end of the last word is still on its way for so long
# The microphone is checked every 0.064 s, so 0.45 really meant 0.51.
# Transcription starts at the first short pause (SPECULATE) and is thrown away if you go on talking.
SPECULATE, QUICK_END, SILENCE, LONG_PAUSE, PARTIAL_EVERY, MAX_SPEECH, MAX_DICTATION = 0.12, 0.25, 0.44, 1.1, 0.3, 25, 120

def mend(t):
    """Words the Hebrew model always breaks the same way: "שים מיוט" (mute) comes out as סימיוט."""
    return re.sub(r"(?<!\w)(?:[סש]י?ם?י?מיו[טת]|[סש]ים (?:יוט|מיות))(?!\w)", "שים מיוט", t)

class Transcriber:
    cfg = {}
    def __init__(self, cfg):
        self.cfg = cfg          # shared with the panel, so choosing another language works at once
        for d in cfg["cuda_dirs"]:
            if os.path.isdir(d): os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]
        from faster_whisper import WhisperModel
        from faster_whisper.utils import download_model
        path = lambda n: download_model(n, local_files_only=True)
        self.prompt = f"Hey {cfg['name']}, open Spotify, YouTube, Google Chrome, Discord, WhatsApp."
        quiet = np.zeros(RATE, np.float32)
        try:
            self.live = WhisperModel(path(cfg["live_model"]), device="cuda", compute_type="int8_float16")
            list(self.live.transcribe(quiet, language="en")[0])
            self.device = "cuda"
        except Exception as e:
            print("GPU speech unavailable, using the processor:", e)
            self.live = WhisperModel(path(cfg["live_model"]), device="cpu", compute_type="int8", cpu_threads=4)
            self.device = "cpu"
        self.heb = None
        if self.device == "cuda":
            try:
                self.heb = WhisperModel(path(cfg["hebrew_model"]), device="cuda", compute_type="int8_float16")
                list(self.heb.transcribe(quiet, language="he")[0])
            except Exception as e:
                self.heb = None
                print("Hebrew model unavailable, using the general one:", e)

    spoke = "en"        # language of the last finished sentence
    def language(self, audio):
        """The small model often takes Hebrew for English, so an unclear sentence keeps the language of the one before it.
        When they chose a language there is nothing to guess."""
        if (lang := self.cfg.get("language")) in ("en", "he"): self.unsure = self.clear = False; self.sure = f"{lang} (chosen)"; return lang
        _, _, probs = self.live.detect_language(audio)
        p = dict(probs); he, en = p.get("he", 0) + p.get("ar", 0) * 0.5, p.get("en", 0)
        # Real English is recognised with 0.94 and more. Spoken Hebrew often comes out as English with 0.15-0.65, and the Hebrew model
        # writes English down well too, so everything that is not clearly English goes to it.
        lang = ("en" if en >= 0.85 else "he") if self.heb else "he" if he > en * (0.25 if self.spoke == "he" else 0.8) else "en"
        self.unsure = bool(self.heb) and lang == "he" and he < 0.5; self.clear = bool(self.heb) and lang == "he" and he >= 0.9
        self.sure = f"{lang} (he {he:.2f} en {en:.2f})"
        return lang

    def text(self, audio, lang, final=False):
        m = self.heb if lang == "he" and self.heb else self.live      # the small model is poor at Hebrew, even for live text
        segs, _ = m.transcribe(audio, language=lang, beam_size=3 if final else 1, temperature=0,
                               condition_on_previous_text=False, without_timestamps=True,
                               initial_prompt=self.prompt if lang == "en" else None)
        t = " ".join(s.text.strip() for s in segs if s.no_speech_prob < 0.8).strip(); return mend(t) if lang == "he" else t

    unsure = False      # could be either language
    clear = False       # certainly Hebrew: no need to check again when the sentence ends
    def both(self, audio, lang):
        """(what was said, how it sounds as English or ''). The second only when the language is unclear; Claude gets to see both."""
        if not self.unsure or lang != "he": return self.text(audio, lang, True), ""
        other = []; t = threading.Thread(target=lambda: other.append(self.text(audio, "en", True)), daemon=True); t.start(); main = self.text(audio, lang, True); t.join(2)
        return main, (other[0] if other and other[0].lower().strip(" .!?") != main.lower().strip(" .!?") else "")

def windows_mic():
    """Which microphone Windows uses now, as its id; "" when there is none. It changes when headphones come and go."""
    import ctypes as C, comtypes
    from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
    global _mics
    if _mics is None:
        skip = lambda n: COMMETHOD([], HRESULT, n)          # only holds the place: never called
        class IDevice(IUnknown): _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}"); _methods_ = [skip("Activate"), skip("OpenPropertyStore"), COMMETHOD([], HRESULT, "GetId", (["out"], C.POINTER(C.c_void_p), "id"))]
        class IDevices(IUnknown): _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}"); _methods_ = [skip("EnumAudioEndpoints"), COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], C.c_int, "flow"), (["in"], C.c_int, "role"), (["out"], C.POINTER(C.POINTER(IDevice)), "found"))]
        _mics = IDevices
    try: comtypes.CoInitializeEx(0); mine = True
    except OSError: mine = False          # this thread is ready for it already
    try:
        try: at = comtypes.CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), _mics).GetDefaultAudioEndpoint(1, 0).GetId()
        except comtypes.COMError: return ""
        t = C.wstring_at(at); C.windll.ole32.CoTaskMemFree(C.c_void_p(at)); return t
    finally: mine and comtypes.CoUninitialize()
_mics = None

class Listener(threading.Thread):
    """Calls on_partial(id, text) while someone speaks and on_final(id, text) when they stop."""
    def __init__(self, stt, on_partial, on_final, on_level=lambda v: None, mic=None, source=None, quick=lambda t: False, unfinished=lambda t: False, on_alt=lambda uid, t: None, on_error=lambda e: None, on_lost=lambda uid: None):
        super().__init__(daemon=True, name="listener")
        from faster_whisper.vad import get_vad_model
        self.vad, self.stt = get_vad_model(), stt
        self.on_alt = on_alt        # (id, the same words heard as the other language)
        self.on_lost, self.lost = on_lost, set()        # (id): this sentence was cut off and will never end
        self.on_error = on_error; self.on_partial, self.on_final, self.on_level = on_partial, on_final, on_level
        self.mic, self.source, self.muted, self.q = mic, source, False, queue.Queue(maxsize=400)
        self.jobs, self.stopping, self.quick, self.unfinished, self.ready = queue.Queue(), False, quick, unfinished, {}
        threading.Thread(target=self._work, daemon=True, name="stt").start()

    def run(self):
        if self.source is not None:
            for b in self.source: self._feed(b)
            self._end(); self.jobs.put(None); return
        import sounddevice as sd
        told = None
        while not self.stopping:
            try: self._hear(sd)
            except Exception as e:              # no microphone, or it was pulled out: look again until there is one
                if str(e) != told: told = str(e); note_down("microphone:", type(e).__name__, told)
                time.sleep(self.LOOK)
            else: told = None
            if self.held: self._drop()
            else: self._end()
            while not self.q.empty(): self.q.get_nowait()
            if not self.stopping:               # it only learns about new devices when it starts afresh
                try: sd._terminate()
                finally: sd._initialize()
    LOOK = 2            # seconds between looking whether Windows uses another microphone now
    def _hear(self, sd):
        """Listens until Windows changes to another microphone, or this one goes quiet for good."""
        def cb(data, n, t, status):
            try: self.q.put_nowait((time.monotonic(), data[:, 0].copy()))
            except queue.Full: pass
        which = windows_mic() if self.mic is None else None
        with sd.InputStream(samplerate=RATE, blocksize=BLOCK, channels=1, dtype="float32", device=self.mic, callback=cb) as s:
            note_down("microphone:", sd.query_devices(s.device, "input")["name"]); came = look = time.monotonic()
            while not self.stopping:
                now = time.monotonic()
                if now - look >= self.LOOK:
                    look = now
                    if now - came > 4 or which is not None and windows_mic() != which: return
                try: at, b = self.q.get(timeout=0.5)
                except queue.Empty: continue
                came = time.monotonic(); self._take(at, b)

    # -- on and off -----------------------------------------------------------
    @property
    def muted(self): return self._muted
    @muted.setter
    def muted(self, on): self._until = time.monotonic() + LAST_WORD; self._muted = on
    def _take(self, at, b):
        """A piece of sound that came at that time. What was said before the microphone was turned off still counts; nothing after that does."""
        if not self.held and (not self._muted or at <= self._until): return self._feed(b)
        if self.held: self._drop()
        else: self._end()
        self._ring = collections.deque(maxlen=32); self.on_level(0.0)          # empty, or the next sentence would begin with the end of this one

    # -- segmenting ---------------------------------------------------------
    lost = frozenset()
    held = False        # they are talking into the phone: this microphone would hear every word a second time
    _n = 0; _buf = None; _quiet = 0.0; _since = 0.0; _hits = 0; _uid = 0; _gen = 0; _asked = False; _slow = False       # _slow: they are dictating
    def _reset(self):
        self._buf, self._quiet, self._since, self._hits, self._asked, self._slow = None, 0.0, 0.0, 0, False, False

    def _drop(self):
        """They went on into the phone. Half a sentence is not carried out, and nothing may go on waiting for the rest of it."""
        if self._buf is not None: self.lost.add(self._uid); self.on_lost(self._uid)
        self._reset()

    def _feed(self, b):
        if not hasattr(self, "_ring"): self._ring = collections.deque(maxlen=32)
        self._ring.append(b); self._n += 1
        if self._buf is not None: self._buf.append(b)
        if self._n % 2: return
        dt = 2 * BLOCK / RATE
        self.on_level(float(min(1, np.sqrt(np.mean(b * b)) * 12)))
        p = float(np.max(self.vad(np.concatenate(self._ring))[-2:]))
        if self._buf is None:
            self._hits = self._hits + 1 if p > 0.5 else 0
            if self._hits >= 2:
                self._uid += 1; self._buf = list(self._ring)[-16:]; self._quiet = self._since = 0.0
            return
        self._quiet = 0.0 if p > 0.35 else self._quiet + dt
        if not self._quiet and self._asked: self._asked = False; self._gen += 1
        self._since += dt
        t = self.ready.get((self._uid, self._gen)) if self._asked else None
        hold = self.unfinished(t) if t else False; long = len(self._buf) * BLOCK / RATE       # hold: False, True, or how many seconds to wait
        if t: self._slow = hold is not False and hold is not True
        # until the words are known nobody can say whether that was all, and ending sooner would not make it any faster
        enough = WORDS_BY * (4 if self._slow else 1) if self._asked and t is None else SILENCE if hold is False else LONG_PAUSE if hold is True else hold
        if self._quiet >= enough or t and self._quiet >= QUICK_END and self.quick(t) or long > (MAX_DICTATION if self._slow else MAX_SPEECH): self._end()
        elif self._quiet >= SPECULATE and not self._asked:
            self._asked = True; self.jobs.put((self._uid, np.concatenate(self._buf), "early", self._gen))
        elif not self._quiet and self._since >= max(PARTIAL_EVERY, long / 25) and self.jobs.empty():
            self._since = 0.0; self.jobs.put((self._uid, np.concatenate(self._buf), "partial", 0))

    def _end(self):
        if self._buf is not None:
            a = np.concatenate(self._buf)
            if len(a) > RATE * 0.35: self.jobs.put((self._uid, a, "final", self._gen if self._asked else -1))
        self._reset()

    # -- transcribing, on its own thread so the microphone never waits ------
    def _work(self):
        langs = {}
        while (j := self.jobs.get()) is not None:
            uid, audio, kind, gen = j
            if uid in self.lost: langs.pop(uid, None); continue
            if kind == "early" and uid == self._uid and gen != self._gen: continue          # they went on talking meanwhile; the next pause has more words
            try:
                t = self.ready.get((uid, gen)) if kind == "final" else None
                if t is None:
                    if uid not in langs or not getattr(self.stt, "clear", False) and (kind != "partial" or len(audio) < RATE * 2): langs[uid] = self.stt.language(audio)
                    if kind == "partial": t = self.stt.text(audio, langs[uid])
                    else: t, alt = self.stt.both(audio, langs[uid]) if hasattr(self.stt, "both") else (self.stt.text(audio, langs[uid], True), ""); self.on_alt(uid, alt)
                if kind == "early": self.ready[uid, gen] = t
                if kind == "partial" and t and uid == self._uid and type(h := self.unfinished(t)) in (int, float): self._slow = True      # dictating without a breath
                if uid in self.lost: continue           # cut off while it was being made out
                if kind != "final": t and self.on_partial(uid, t, kind == "early" and gen == self._gen)
                else:
                    self.stt.spoke = langs.pop(uid, None) or self.stt.spoke if t else self.stt.spoke; note_down("language:", getattr(self.stt, "sure", "")); self.ready = {k: v for k, v in self.ready.items() if k[0] > uid}
                    self.on_final(uid, t)       # even when empty: a task may be waiting for the end of this sentence
            except Exception as e:
                oops(e); self.on_error(e)
        self.done = True
