"""The show without windows: what he does for each event, and what can be clicked."""
import os, types
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from glide import config
from glide.show import Show, MID, W, H

class Stage:
    def __init__(self):
        self.s = Show(dict(config.DEFAULTS), QRect(0, 0, 1920, 1080), QRect(0, 0, 1920, 1040), 0.0); self.t = 0.0; self.cur = (900, 700); self.tasks = []
        self.s.agent = types.SimpleNamespace(tasks=self.tasks); self.s.listener = types.SimpleNamespace(muted=False)
    def run(self, secs):
        for _ in range(round(secs * 75)): self.t += 1 / 75; self.s.tick(self.t, 1 / 75, self.cur)
        return self.s
    def on(self, name, **k): self.s.on(name, k); return self
    def ready(self): self.run(.5); self.on("ready"); self.run(3); return self
    def names(self): return [n for n, *_ in self.s.touch()]

@pytest.fixture
def st(): return Stage().ready()

def test_quiet_when_idle(st):
    assert st.s.cur is None and not st.s.abroad and st.s.fps == 2 and st.names() == ["icon"]
def test_flies_out_and_home(st):
    st.tasks.append(types.SimpleNamespace(id=1)); st.on("acting", task=1, kind="click"); st.on("glide", x=1200, y=500); st.cur = (1200, 500); st.run(.2); assert st.s.abroad
    st.on("press", what="click"); st.run(1.5); assert abs(st.s.x.x - 1244) < 12 and abs(st.s.y.x - 550) < 12 and st.s.man.open.x > .9
    st.on("title", task=1, text="Send the email"); st.run(.1); assert st.s.cur["text"] == "Send the email" and "halt" in st.names()
    st.tasks.clear(); st.on("done", task=1); st.run(.2); assert st.s.cur["text"] == "Done"; st.run(3); assert not st.s.abroad and st.s.cur is None and st.s.home_k.x > .99
def test_two_tasks_one_finishes(st):
    a, b = types.SimpleNamespace(id=1), types.SimpleNamespace(id=2); st.tasks += [a, b]; st.on("acting", task=1, kind="click"); st.run(.5); st.tasks.remove(a); st.on("done", task=1); st.run(.5); assert st.s.out
def test_question_has_buttons_inside_the_window(st):
    st.on("question", text="Delete the files for good?", kind="yesno", task=1); st.run(1); assert {"yes", "no"} <= set(st.names())
    for _n, r, _k in st.s.touch(): assert 0 <= r.left() and r.right() <= W and 0 <= r.top() and r.bottom() <= H
    st.on("answered"); st.run(1); assert st.names() == ["icon"]
def test_typed_question_has_a_field(st): st.on("question", text="Which name?", kind="text", task=1); st.run(.5); assert "field" in st.names()
def test_answer_goes_away(st): st.on("answer", text="It is noon."); st.run(1); assert st.s.cur["kind"] == "card"; st.run(8); assert st.s.cur is None
def test_long_answer_fits(st):
    st.on("answer", text="word " * 120); st.run(1.5); assert st.s.touch()[1][1].bottom() <= H
def test_sleep_wake(st):
    st.on("asleep"); st.run(5); assert st.s.asleep and st.s.cur is None and st.s.colour.x < .5; st.on("hearing", mine=True); st.run(.3); assert st.s.cur is None; st.on("awake"); st.run(1); assert not st.s.asleep and st.s.cur["text"] == "Listening"
def test_stop_brings_him_home(st):
    st.tasks.append(types.SimpleNamespace(id=1)); st.on("acting", task=1, kind="click"); st.on("glide", x=300, y=800); st.run(1); st.tasks.clear(); st.on("stopped", busy=True); st.run(.3); assert st.s.cur["text"] == "Stopped" and not st.s.out; st.run(3); assert not st.s.abroad
def test_bye_from_anywhere(st):
    st.tasks.append(types.SimpleNamespace(id=1)); st.on("acting", task=1, kind="click"); st.run(.6); st.tasks.clear(); st.on("bye"); st.run(1.2); assert st.s.leaving and st.s.fade.x < .05
def test_notes_close_and_expire(st):
    st.on("note", x=400, y=300, w=80, h=20, text="Look here"); st.on("note", x=600, y=500, w=80, h=20, text="זה הכפתור"); st.run(2); a, b = st.s.notes; assert not a.end.intersects(b.end); a.shut(st.t); st.run(.5); assert st.s.notes == [b]; st.run(15); assert not st.s.notes and not st.s.abroad
def test_steps_aside_and_returns(st):
    st.tasks.append(types.SimpleNamespace(id=1)); old = (st.s.ax.to, st.s.ay.to); st.on("dodge", y=10); st.run(1); assert st.s.up and st.s.ay.x > 900; st.tasks.clear(); st.on("done", task=1); st.run(3); assert (st.s.ax.to, st.s.ay.to) == old
def test_choosing_a_language(st, monkeypatch):
    from glide import overlay as O; saved = []; monkeypatch.setattr(O.config, "save", lambda c: saved.append(c["language"])); told = []; b = types.SimpleNamespace(cfg=st.s.cfg, show=st.s, phone=types.SimpleNamespace(tell=told.append)); st.s.panel = True; st.run(1); st.s.settings()
    on = lambda: [q[0] for q in st.s.cur["buttons"] if q[0] in ("auto", "en", "he") and q[3]]; assert on() == ["auto"]
    for n in ("he", "en", "auto"): O.Bar.tongue(b, n); assert on() == [n]
    assert saved == ["he", "en", "auto"] and [m["v"] for m in told] == saved
    for _n, r, _k in st.s.touch(): assert 0 <= r.left() and r.right() <= W and 0 <= r.top() and r.bottom() <= H
def test_every_panel_button_has_an_action(st):
    import inspect; from glide.overlay import Bar; src = inspect.getsource(Bar.release); st.s.panel = True; st.run(1); st.s.settings(); st.run(1)
    for n in st.names(): assert f'"{n}"' in src or n == "field"
MAIN = ["icon", "box", "field", "name", "smart", "all", "mic", "stop", "more"]
def test_only_the_main_buttons_until_the_settings_are_opened(st):
    st.s.panel = True; st.run(1); small = st.s.cur["h"]; at = {n: r for n, r, _ in st.s.touch()}; assert st.names() == MAIN
    st.s.settings(); st.run(1); assert st.names()[:9] == MAIN and {"auto", "en", "he", "mode", "phone", "share", "sleep", "debug", "quit"} == set(st.names()[9:]); assert all(r == at[n] for n, r, _ in st.s.touch() if n in MAIN[2:])
    st.s.settings(); st.run(1); assert st.names() == MAIN and st.s.cur["h"] == small == round(st.s.bh.x)
    st.s.settings(); st.run(.1); st.s.panel = False; st.run(1); assert st.names() == ["icon"]; st.s.panel = True; st.run(1); assert st.names() == MAIN; st.s.panel = False; st.run(1); st.s.settings(); assert not st.s.more
@pytest.mark.parametrize("low", [False, True])
def test_the_open_settings_stay_inside_the_window(st, low):
    if low: st.s.ay.to = 976; st.run(2); assert st.s.up
    st.s.panel = True; st.run(1); st.s.settings()
    for _ in range(40):
        st.run(.03)
        for _n, r, _k in st.s.touch(): assert 0 <= r.left() and r.right() <= W and 0 <= r.top() and r.bottom() <= H
        assert 0 <= st.s.top() and st.s.top() + st.s.bh.x <= H
def test_hearing_mode_is_chosen_directly(st, monkeypatch):
    from glide import overlay as O; saved = []; monkeypatch.setattr(O.config, "save", lambda c: saved.append(c["listen_mode"])); told = []; b = types.SimpleNamespace(cfg=st.s.cfg, show=st.s, agent=types.SimpleNamespace(listen=told.append)); keep = st.s.agent; st.s.panel = True; st.run(1)
    for n in ("name", "smart", "all"): O.Bar.ears(b, n); assert [q[0] for q in st.s.cur["buttons"] if q[0] in ("name", "smart", "all") and q[3]] == [n]
    assert saved == told == ["name", "smart", "all"]
