"""Which language it was, both versions for Claude, debug mode, and the pointer. No microphone, no windows."""
import time, types, pytest
from test_agent import rig, idle, wait          # noqa: F401 (rig is a fixture)
from glide import desktop as D, intent as I, log, speech, trace
class Model:
    def __init__(s, words, probs=None): s.words, s.probs = words, probs or {}
    def detect_language(s, a): return None, None, list(s.probs.items())
    def transcribe(s, a, language=None, **k): return [types.SimpleNamespace(text=s.words, no_speech_prob=0)], None
def ears(he, en, heb="עברית", eng="English"):
    t = speech.Transcriber.__new__(speech.Transcriber); t.live, t.heb, t.prompt = Model(eng, {"he": he, "en": en}), Model(heb), ""; return t
@pytest.mark.parametrize("he,en,lang,unsure",[(.01,.17,"he",True),(.00,.41,"he",True),(.05,.16,"he",True),(.03,.44,"he",True),(.00,.65,"he",True),(.97,.01,"he",False),(.00,.99,"en",False),(.00,.94,"en",False),(.41,.20,"he",True)])
def test_language(he,en,lang,unsure):       # the unsure ones are Hebrew sentences that are easily taken for English
    t = ears(he,en); assert t.language(None)==lang and t.unsure==unsure; assert t.both(None,lang)==(("עברית","English") if unsure else ("עברית" if lang=="he" else "English","")) 
def test_without_the_hebrew_model_nothing_changes(): t = ears(.01,.17); t.heb=None; assert t.language(None)=="en" and t.both(None,"en")==("English","")
@pytest.mark.parametrize("lang,said",[("en","English"),("he","עברית")])
def test_a_chosen_language_is_never_guessed(lang,said):
    t = ears(.5,.5); t.live.detect_language = None; t.cfg = {"language":lang}; assert t.language(None)==lang and not t.unsure and t.both(None,lang)==(said,"") and trace.Trace.tongue(t.sure)==trace.NAMES[lang]
def test_choosing_works_at_once():
    t = ears(.97,.01); t.cfg = c = {"language":"auto"}; assert t.language(None)=="he" and t.clear; c["language"]="en"; assert t.language(None)=="en" and not t.clear; c["language"]="auto"; assert t.language(None)=="he"
def test_claude_sees_both_versions(rig):
    a=rig({"פולסקרין":[["key win+up"],["done"]]}); a.listen("all"); a.other(1,"That's out of full screen."); a.heard(1,"תעשה אותה פולסקרין"); assert idle(a) and a.h.log==[("key","win+up")] and "That's out of full screen." in a.seen[0]
    a.other(2,""); a.heard(2,"פולסקרין שוב"); assert idle(a) and "other language" not in a.seen[-2]
def test_the_version_that_makes_sense_wins(rig):
    a=rig({"tell":[["done"]]}); a.listen("all"); a.other(1,"Open Spotify."); a.heard(1,"אופן ספוטי פיי דה"); assert wait(lambda: a.opened==["Spotify"]) and not a.seen
    a.asleep=True; a.other(2,"wake up"); a.heard(2,"ווייק אפ"); assert not a.asleep
    b=rig({"x y":[["done"]]}); b.other(1,"Claude, x y"); b.heard(1,"קלאו איקס"); assert idle(b) and b.seen          # its name was only in the other version
@pytest.mark.parametrize("s,on",[("debug mode",True),("turn on debug mode",True),("תפעיל מצב דיבאג",True),("תסגור את מצב דיבאג",False),("debug mode off",False),("debug this code",None),("what is debug mode good for in a program like this one here",None)])
def test_debug_by_voice(rig,s,on):
    assert I.debug_order(s)==on
    if on is not None: a=rig({}); a.listen("all"); got=[]; a.ui=lambda n,**k: got.append((n,k)); a.heard(1,s); assert ("debug",{"on":on}) in got and not a.tasks
def test_trace_shows_what_happened(rig,monkeypatch):
    from PySide6.QtWidgets import QApplication; app = QApplication.instance() or QApplication([]); t = trace.Trace(); monkeypatch.setattr(log,"tap",lambda a: t.feed(a,time.monotonic()))
    a=rig({"menu":[["click #9"],["key f1"],["done"]]},judge=lambda x,c: "weather" not in x); log.log("language:","he (he 0.97 en 0.01)"); a.heard_partial(1,"click the"); assert t.live=="click the"
    a.last=-99; a.heard(1,"click the menu"); assert wait(lambda: a.seen) and idle(a); r=t.last(); assert not t.live and r.text=="click the menu" and r.state=="for Claude" and t.tongue(r.lang)=="Hebrew 97%" and any(x.kind=="haiku" and x.text=="click #9" for x in t.rows)
    a.last=-99; a.follow=0; a.heard(2,"nice weather out there today"); assert wait(lambda: t.last().state.startswith("ignored"))
    a.listen("name"); a.heard(3,"and so on it goes"); assert "name" in t.last().state
    for i in range(99): log.log("heard:","word "*30)
    assert len(t.rows)==40 and t.tongue("")=="" and t.tongue("ja")==""
def test_windows_keys_are_not_a_surprise(rig,monkeypatch):
    a=rig({"menu":[["key win",'type "display"',"key enter"],["done"]]}); real=a.h.press
    def press(k): real(k); k=="win" and monkeypatch.setattr(D,"foreground",lambda: {"hwnd":8,"title":"Search","exe":"searchhost.exe","pid":5})
    a.h.press=press; a.command("menu"); assert idle(a) and a.h.log==[("key","win"),("type","display"),("key","enter")]
def test_pointer_is_swapped(monkeypatch):
    from glide.overlay import Bar; import glide.overlay as O; got=[]; monkeypatch.setattr(O.D,"show_pointer",got.append); monkeypatch.setattr(O,"window_class",lambda: cls[0]); cls=["Chrome"]
    q=types.SimpleNamespace(abroad=True,pa=types.SimpleNamespace(to=1,x=1),leaving=False); b=types.SimpleNamespace(show=q,aloft=True,front="",front_at=0)
    Bar._pointer(b,1); q.pa.to=0; Bar._pointer(b,2); q.pa.to=1; cls[0]="Windows.UI.Core.CoreWindow"; Bar._pointer(b,3); cls[0]="x"; Bar._pointer(b,4); q.leaving=True; Bar._pointer(b,5); assert got==[False,True,True,False,True]
def test_smart_takes_what_follows_an_action(rig):
    a=rig({"open the app":[["click #1"],["done"]],"full screen":[["key win+up"],["done"]],"rain":[["done"]]},judge=lambda x,c: "open" in x)
    a.heard(1,"open the app"); assert wait(lambda: a.h.log) and idle(a); a.last=-99; a.heard(2,"make it full screen"); assert wait(lambda: ("key","win+up") in a.h.log) and idle(a)
    a.last=-99; a.heard(3,"the rain is lovely"); assert wait(lambda: any("rain" in t for t in a.seen)) and idle(a); t=a.follow; assert t-time.monotonic()<a.FOLLOW        # nothing was done, so the time is not extended
    a.last=-99; a.follow=0; n=len(a.seen); a.heard(4,"and the rain goes on"); time.sleep(.15); assert len(a.seen)==n
def test_unsure_counts_as_yes():
    from glide import brain as B; import threading; j=B.Judge.__new__(B.Judge); j.lock,j.next,j.n=threading.Lock(),None,0
    for word,want in (("yes",True),("unsure",True),("Unsure.",True),("no",False)): j.b=types.SimpleNamespace(closed=False,p=types.SimpleNamespace(poll=lambda: None),ask=lambda *a,**k: iter([word])); assert j("x")==want
