"""Turning the microphone off right after talking: what was said before still counts, nothing after it does. A pretend voice and pretend words."""
import threading, time, types, numpy as np
from test_agent import rig, idle, wait          # noqa: F401 (rig is a fixture)
from test_show import st          # noqa: F401 (st is a fixture)
from glide import speech
class Words:
    """The transcript says how much loud and other sound it got, so nothing can sneak in or go missing."""
    def __init__(s): s.sound=[]
    def language(s,a): return "en"
    def text(s,a,l,f=False): f and s.sound.append(a); return "write to Dana that I am late"
def mic(final=None, hold=lambda t: 3.0):
    got=[]; w=Words(); l=speech.Listener(w,lambda *a: None,final or (lambda u,t: got.append(t)),unfinished=hold); l.vad=lambda a: np.array([1.0 if a[-600:].max()>.3 else 0.0]); l.clock=time.monotonic(); return l,w,got
def say(l,secs,v=1.0):
    for _ in range(round(secs*speech.RATE/speech.BLOCK)): l.clock+=speech.BLOCK/speech.RATE; l._take(l.clock,np.full(speech.BLOCK,v,np.float32))
def off(l): l.muted=True; l._until=l.clock+speech.LAST_WORD
def on(l): l.muted=False
def test_the_last_words_are_heard():
    l,w,got=mic(); say(l,.5,0); say(l,1.5); off(l); say(l,1,0); assert wait(lambda: got) and got==["write to Dana that I am late"] and l._buf is None
    assert (w.sound[-1]>.9).sum()>1.45*speech.RATE
def test_a_dictation_need_not_wait_for_its_pause():
    l,w,got=mic(); say(l,1.5); say(l,.8,0); assert not got; off(l); say(l,.4,0); assert wait(lambda: got)          # else 3 s of quiet end it
def test_the_end_of_the_last_word_still_arrives():
    l,w,got=mic(); say(l,1); off(l); say(l,.2,.7); say(l,1,0); assert wait(lambda: got) and ((w.sound[-1]>.6)&(w.sound[-1]<.8)).sum()>.15*speech.RATE
def test_nothing_after_that_is_heard():
    l,w,got=mic(); say(l,1); off(l); say(l,5,.5); assert wait(lambda: got); time.sleep(.05); assert len(got)==1 and (abs(w.sound[-1]-.5)<.01).sum()<(speech.LAST_WORD+.05)*speech.RATE
    l,w,got=mic(); off(l); l._until=l.clock; say(l,3); time.sleep(.05); assert not got and l._buf is None          # it was off all along
def test_on_again_does_not_repeat_the_old_words():
    l,w,got=mic(); say(l,1); off(l); say(l,.5,0); assert wait(lambda: got); on(l); say(l,1,.6); off(l); say(l,.5,0); assert wait(lambda: len(got)==2) and w.sound[-1].max()<.7
def test_the_phone_still_silences_the_desk():
    l,w,got=mic(); say(l,1); l.held=True; say(l,1); l.held=False; say(l,1,0); time.sleep(.05); assert not got
def test_the_request_is_carried_out(rig):
    a=rig({"write to Dana":[['type "I am late"'],["done"]]}); a.listen("all"); l,w,_=mic(a.heard,a.hold); l.on_partial=a.heard_partial; say(l,1.5); off(l); say(l,1,0)
    assert wait(lambda: a.h.log==[("type","I am late")]) and idle(a)
def test_the_next_request_is_not_swallowed(rig):
    """Off in the middle of a sentence that was already begun on, and on again at once."""
    a=rig({"write to Dana":[['type "I am late"'],["done"]]}); a.listen("all"); l,w,_=mic(a.heard,a.hold); l.on_partial=a.heard_partial
    for n in (1,2): say(l,1.5); time.sleep(.2); off(l); say(l,.5,0); on(l); say(l,.3,0); assert wait(lambda: a.h.log==[("type","I am late")]*n) and idle(a)
def test_the_real_loop(monkeypatch):
    import sounddevice as sd; go=threading.Event()
    class Stream:
        device=0
        def __init__(s,callback,**k): s.cb=callback
        def __enter__(s): threading.Thread(target=s.play,daemon=True).start(); return s
        def __exit__(s,*a): pass
        def play(s):
            for i in range(400):
                if l.stopping: return
                s.cb(np.full((speech.BLOCK,1),1.0 if i<30 else 0,np.float32),0,None,None); time.sleep(.002)
                if i==30: l.muted=True; go.set()
    monkeypatch.setattr(sd,"InputStream",Stream); monkeypatch.setattr(sd,"query_devices",lambda *a: {"name":"pretend"}); l,w,got=mic(); l.start(); assert go.wait(3) and wait(lambda: got) and got==["write to Dana that I am late"]; l.stopping=True; l.join(2)
def test_it_shows_that_it_works_on_it(st):
    st.s.listener.muted=True; st.run(.5); assert st.s.cur is None; t=types.SimpleNamespace(id=1); st.tasks.append(t); st.run(.5); assert st.s.cur["text"]=="Working" and "halt" in st.names()
    st.tasks.clear(); st.run(2); assert st.s.cur is None
