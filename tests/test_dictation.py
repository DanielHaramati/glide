"""Dictating without hurry: the listener waits, nothing is written before the end. A pretend voice and pretend words."""
import time, pytest, numpy as np
from test_agent import rig, idle, wait, Brain          # noqa: F401 (rig is a fixture)
from glide import intent as I, speech
@pytest.mark.parametrize("s,before",[("תרשום לו שאני מאחר",""),("open WhatsApp and write to Asaf that I'm late","open WhatsApp and "),("תפתח וואטסאפ ותרשום לאסף היי","תפתח וואטסאפ "),("tell him I'm on my way",""),("תגיד לו שאני בדרך",""),("type hello",""),("send Dana a message that I'm late",""),("עכשיו תכתוב","עכשיו "),("תשלח לאסף הודעה שאני מאחר",""),
    ("open the settings",None),("tell me what this is",None),("מה כתוב פה",None),("תגיד לי מה זה",None),("click the text box",None),("תשלח",None),("תשלח לו",None),("what type is this",None),("scroll down",None),("תפתח את הצ'ט עם אסף",None)])
def test_what_is_dictation(s,before): at=I.dictation(s); assert (None if at is None else s[:at])==before
@pytest.mark.parametrize("s,yes",[("תרשום לו שאני מאחר ותשלח",1),("write hi to Dana, send it.",1),("תרשום אני בדרך, זהו.",1),("write hello, that's it",1),("write that I sent",0),("תרשום לו שאני מאחר",0),("write please send",1),("תרשום לו שזהות",0)])
def test_end_words(s,yes): assert I.dictated(s)==bool(yes)
def run(plan, words, hold):
    """plan: [(seconds, talking?)]. words(seconds of sound) -> the transcript. Returns [(when, text)] of the finished sentences, in seconds of sound."""
    class T:
        def language(s,a): return "en"
        def text(s,a,l,f=False): time.sleep(.002); return words(len(a)/speech.RATE)
    talk=np.concatenate([np.full(round(t*speech.RATE),1.0 if on else 0,np.float32) for t,on in plan]); n=[0]; got=[]
    def src():
        for i in range(0,len(talk)-512,512): n[0]=i/speech.RATE; time.sleep(.0008); yield talk[i:i+512]
    l=speech.Listener(T(),lambda *a: None,lambda u,t: got.append((l.at,t)),source=src(),unfinished=hold); l.vad=lambda a: np.array([1.0 if a[-600:].max()>.5 else 0.0]); end=l._end; l.at=0
    def ended(): l.at=n[0]; end()
    l._end=ended; l.start(); l.join(); assert wait(lambda: getattr(l,"done",0)); return got
def test_long_pauses_do_not_cut_a_dictation(rig):
    a=rig({}); a.listen("all"); words=lambda s: "write to him"+" I am late"*(s>3)
    got=run([(.3,0),(1.5,1),(1.8,0),(1.5,1),(3.7,0)],words,a.hold); assert len(got)==1 and got[0][1]=="write to him I am late" and 7.8<got[0][0]<8.5
    got=run([(.3,0),(1.5,1),(1.8,0),(1.5,1),(3.2,0)],lambda s: "open the door",a.hold); assert len(got)==2                                   # other commands stay quick
    got=run([(.3,0),(1.5,1),(3,0)],lambda s: "write to him hello, send it",a.hold); assert len(got)==1 and got[0][0]<2.6                    # they said it is over
def test_long_dictation_is_not_split(rig):
    a=rig({}); a.listen("all"); assert len(run([(.3,0),(20,1),(.6,0),(20,1),(3.7,0)],lambda s: "write to him all of this",a.hold))==1
def test_nothing_is_written_before_the_end(rig):
    class Careful(Brain):
        def ask(s,text,img=None,stop=None,timeout=60): s.seen.append(text); yield from ['type "I am late, sorry"',"done"] if "sentence finished" in text else ["more"]
    a=rig({}); a.spare=[]; a.make=lambda: Careful({},a.seen); a.listen("all"); full="open the menu, click it and write I am late um late sorry".split()
    for i in range(3,len(full)): a.heard_partial(1," ".join(full[:i])); time.sleep(.03)
    a.heard_partial(1," ".join(full),True); time.sleep(.1); assert a.seen and not a.h.log and not any("late" in t for t in a.seen) and ("dictating",None) in a.ev
    a.heard(1," ".join(full)); assert idle(a) and a.h.log==[("type","I am late, sorry")] and "sorry" in a.seen[-1]
    b=rig({"write":[['type "x"'],["done"]]}); b.listen("all"); [b.heard_partial(1," ".join("write to him that I am, well, late and tired".split()[:i])) for i in range(2,10)]; time.sleep(.1); assert not b.seen and not b.tasks
def test_hebrew_starts_with_the_part_before(rig):
    a=rig({"menu":[["more"]]}); a.listen("all"); [a.heard_partial(1," ".join("menu תפתח את הצ'ט עם אסף ותרשום לו שאני מאחר היום".split()[:i])) for i in range(2,11)]; assert wait(lambda: a.seen) and "אסף" in a.seen[0] and "מאחר" not in a.seen[0]; a.stop_all(); assert idle(a)
def test_hold(rig):
    a=rig({}); a.listen("all"); assert a.hold("write hello")==3 and a.hold("write hello, send it") is False and a.hold("open the") is True and a.hold("open it") is False
    a.question="text"; assert a.hold("Dana")==3; a.question=None; a.listen("name"); assert a.hold("write hello") is False and a.hold("Claude, write hello")==3
def test_the_rest_after_a_very_long_pause(rig):
    a=rig({"":[["done"]]}); a.listen("smart"); a.judge=lambda x,c: False; a.heard(1,"Claude, write that I am late"); assert idle(a); a.follow=0; a.last=-99; n=len(a.seen)
    for i in (2,3,4): a.heard_partial(2," ".join("because the bus did not come".split()[:i]))
    assert a.hold("because the bus did not come")==3 and ("dictating",None) in a.ev and a.hold("delete the last word") is False and a.hold("send it") is False and len(a.seen)==n
    a.heard(2,"because the bus did not come"); assert wait(lambda: len(a.seen)>n) and idle(a) and a._more_text("and more")
    a.heard(3,"send it"); assert idle(a) and not a._more_text("and more")               # it was closed, so back to normal speed
    a.listen("all"); a.heard(4,"write hello"); assert idle(a); a.heard(5,"open the menu"); assert idle(a) and a.hold("and then he left") is False
def test_words_to_write_are_never_orders(rig):
    for s in ("write close yourself","תרשום לו תסגור את עצמך","type debug mode off","write show yourself in screen share"):
        a=rig({"":[["done"]]}); a.listen("all"); got=[]; ui=a.ui; a.ui=lambda n,**k: (got.append(n),ui(n,**k)); a.heard(1,s); assert wait(lambda: a.seen) and idle(a) and not {"bye","debug","share"}&set(got) and not a.asleep, s
    assert I.debug_order("how do I turn debug mode off") is None
