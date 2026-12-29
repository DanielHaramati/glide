"""Headphones that come and go: Glide listens to whichever microphone Windows uses. A pretend sounddevice; nothing is recorded."""
import sys, threading, time, types
import numpy as np, pytest
from glide import speech
from test_remote import wait
class Sound:
    """Like PortAudio, it only knows the devices that were there when it started."""
    def __init__(s): s.windows="laptop"; s.known="laptop"; s.opened=[]; s.dead=set(); s.open=0
    def _terminate(s): assert not s.open; s.known=None
    def _initialize(s): s.known=s.windows
    def query_devices(s,d,kind): return {"name":d}
    def InputStream(s,device=None,callback=None,**k):
        name=device or s.known
        if not name: raise OSError("no microphone")
        me=types.SimpleNamespace(device=name,end=threading.Event())
        def go():
            while not me.end.wait(.01):
                if name not in s.dead: callback(np.full((512,1),.1,"float32"),512,None,None)
        class Open:
            def __enter__(_): s.opened.append(name); s.open+=1; me.t=threading.Thread(target=go,daemon=True); me.t.start(); return me
            def __exit__(_,*a): me.end.set(); me.t.join(); s.open-=1
        return Open()
@pytest.fixture
def ears(monkeypatch):
    s=Sound(); monkeypatch.setitem(sys.modules,"sounddevice",s); monkeypatch.setattr(speech,"windows_mic",lambda: s.windows); monkeypatch.setattr(speech.Listener,"LOOK",.05); made=[]
    def start(mic=None): l=speech.Listener(None,None,None,mic=mic); l.fed=0; l._feed=lambda b: setattr(l,"fed",l.fed+1); l.start(); made.append(l); return l
    yield s,start
    for l in made: l.stopping=True; l.join(3); assert not l.is_alive(); l.jobs.put(None)
def test_headphones_come_and_go(ears):
    s,start=ears; l=start(); assert wait(lambda: l.fed>3); s.windows="buds"; assert wait(lambda: s.opened==["laptop","buds"]); n=l.fed; assert wait(lambda: l.fed>n+3); s.windows="laptop"; assert wait(lambda: s.opened[-1]=="laptop" and len(s.opened)==3)
def test_no_microphone_yet(ears):
    s,start=ears; s.windows=s.known=""; l=start(); time.sleep(.2); assert l.is_alive() and not l.fed; s.windows="buds"; assert wait(lambda: l.fed>3)
def test_a_chosen_one_stays(ears):
    s,start=ears; l=start("desk"); assert wait(lambda: l.fed>3); s.windows="buds"; time.sleep(.3); assert s.opened==["desk"]
def test_one_that_goes_quiet_is_opened_again(ears):
    s,start=ears; l=start(); assert wait(lambda: l.fed>3); s.dead.add("laptop"); s.windows="laptop"; assert wait(lambda: len(s.opened)>1,8)
def loud(l,n=4): l._buf=[np.zeros(512,"float32")]*n; l._uid+=1
def words(l): cut=[]; said=[]; l.on_lost=cut.append; l.on_partial=lambda u,t,*a: said.append((u,"partial")); l.on_final=lambda u,t: said.append((u,"final")); l.stt=types.SimpleNamespace(language=lambda a: "en",text=lambda *a: "open",both=lambda *a: ("open",""),clear=True,spoke="en"); return cut,said
def test_the_phone_takes_over_in_the_middle_of_a_sentence(ears):
    """The rest never comes, so whoever began on it is told, and words that are still being made out are dropped."""
    s,start=ears; l=start(); cut,said=words(l); assert wait(lambda: l.fed>3)
    loud(l); u=l._uid; l.held=True; assert wait(lambda: cut==[u]) and l._buf is None; l.jobs.put((u,np.zeros(16000,"float32"),"partial",0)); l.held=False; n=l.fed; assert wait(lambda: l.fed>n+3)
    l.jobs.put((u+1,np.zeros(16000,"float32"),"partial",0)); assert wait(lambda: said==[(u+1,"partial")]); l.held=True; time.sleep(.1); assert cut==[u]
def test_switched_off_in_the_middle_of_a_sentence(ears):
    """What was said until then counts, also when Windows changes to another microphone at the same moment."""
    s,start=ears; l=start(); cut,said=words(l); assert wait(lambda: l.fed>3)
    loud(l,20); u=l._uid; l.muted=True; assert wait(lambda: said==[(u,"final")]) and l._buf is None; l.muted=False
    loud(l,20); l.muted=True; s.windows="buds"; assert wait(lambda: said==[(u,"final"),(u+1,"final")]) and not cut
def test_windows_says_which(): a=speech.windows_mic(); assert isinstance(a,str) and a==speech.windows_mic()
