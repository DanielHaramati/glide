"""Looking ahead while they talk, waiting no longer than needed, and never handing a job back. No real screen."""
import threading, time, types, numpy as np, pytest
from test_agent import rig, idle, wait, Brain          # noqa: F401 (rig is a fixture)
from glide import desktop as D, intent as I, speech
BLANK=np.zeros((135,240,3),np.int16)
def tile(*at,v=200):
    s=BLANK.copy()
    for y,x in at: s[y*15:y*15+15,x*15:x*15+15]=v
    return s
def test_the_screen_is_read_while_they_talk(rig,monkeypatch):
    a=rig({"menu":[["click #1"],["done"]]}); n=[0]; real=D.screenshot; monkeypatch.setattr(D,"screenshot",lambda: n.__setitem__(0,n[0]+1) or "x")
    a.heard_partial(1,"Claude, click"); assert wait(lambda: a.peek) and n[0]==1; a.heard_partial(1,"Claude, click the menu"); a.heard(1,"Claude, click the menu please now"); assert idle(a) and a.h.log==[("click",5,5)] and n[0]==2      # once while talking, once after the click
def test_a_new_look_when_the_screen_changed(rig,monkeypatch):
    a=rig({"menu":[['answer "ok"']]}); n=[0]; monkeypatch.setattr(D,"screenshot",lambda: n.__setitem__(0,n[0]+1) or "x"); a.heard_partial(1,"Claude, open"); assert wait(lambda: a.peek)
    monkeypatch.setattr(D,"sample",lambda: tile((1,1),(1,2),(2,1),(2,2),(3,1),(3,2))); a.heard(1,"Claude, open the menu"); assert idle(a) and n[0]==2
def test_not_for_others(rig):
    a=rig({}); a.heard_partial(1,"so I told him that"); a.heard_partial(1,"so I told him that it is"); time.sleep(.1); assert not a.peek and not a.peeking
def test_picture_and_list_show_the_same_window(rig,monkeypatch):
    a=rig({}); n=[0]; seen=[]
    def front(): n[0]+=1; return {"hwnd":1 if n[0]<2 else 2,"title":"","exe":"x.exe","pid":9}
    monkeypatch.setattr(D,"foreground",front); monkeypatch.setattr(D,"elements",lambda h: seen.append(h) or []); assert a._see()["front"]["hwnd"]==2 and seen[-1]==2
def play(monkeypatch,frames,step=.01):
    n=iter(frames); last=[frames[-1]]
    monkeypatch.setattr(D,"sample",lambda: next(n,last[0])); monkeypatch.setattr(D,"veil",D.NoVeil())
@pytest.mark.parametrize("frames,lo,hi",[
    ([BLANK,BLANK,tile((2,2))],.05,.3),                     # it reacted and stands still
    ([BLANK,BLANK],.18,.35)])                                # nothing happened at all
def test_waits_only_until_the_screen_stands_still(monkeypatch,frames,lo,hi):
    play(monkeypatch,frames); s=D.Still(); s.mark(); t=time.monotonic(); s.settle(threading.Event()); assert lo<time.monotonic()-t<hi
def test_a_video_does_not_hold_it_up(monkeypatch):
    k=[0]
    def sample(): k[0]+=1; return np.maximum(tile((0,0),(0,1),v=40*(k[0]%5)+20),tile((5,5)) if k[0]>2 else BLANK)
    monkeypatch.setattr(D,"sample",sample); monkeypatch.setattr(D,"veil",D.NoVeil()); s=D.Still(); s.mark(); t=time.monotonic(); s.settle(threading.Event()); assert time.monotonic()-t<.3
def test_a_window_that_cannot_be_read_is_left_alone(monkeypatch):
    calls=[]; monkeypatch.setattr(D,"_slow",{}); monkeypatch.setattr(D,"_uia",lambda: (calls.append(1),time.sleep(.3)))
    assert D.elements(5,budget=.05)==[] and D.elements(5,budget=.05)==[] and len(calls)==1
BACK=["Still not finished: Rule 9 and Rule 18 are both failing. Tell me to keep going and I will, or which rule to prioritise.","I'm not able to reach level 25 right now. Please tell me to keep trying and I'll continue, or let me know if you'd like to stop here.",
      "Everything else passes, so I'll keep going if you say which element to try next.","I'm still stuck on the password.","נתקעתי בחוק 9. תגיד לי אם להמשיך","עדיין לא סיימתי, רוצה שאמשיך?"]
@pytest.mark.parametrize("s",BACK)
def test_hands_back(s): assert I.hands_back(s)
@pytest.mark.parametrize("s",["Nightowl is muted in the call.","It is 14:05.","Assaf is not in the call.","אסף לא בשיחה כרגע, אז אי אפשר להשתיק אותו.","The cheapest is the second one."])
def test_real_answers_stay(s): assert not I.hands_back(s)
@pytest.mark.parametrize("s,on",[("just continue doing the task",True),("don't stop",True),("continue until you reach level 25",True),("תמשיך",True),("אל תפסיק עד שאתה מסיים",True),("open the menu",False),("תפתח דיסקורד",False)])
def test_goes_on(s,on): assert I.goes_on(s)==on
def test_it_goes_on_by_itself(rig):
    a=rig({"Do not hand it back":[["key f5"],["done"]],"game":[["click #1",'answer "Still not finished. Tell me to keep going and I will."']]}); a.command("play the game"); assert idle(a)
    assert a.h.log==[("click",5,5),("key","f5")] and not any(n=="answer" for n,_ in a.ev)
def test_a_dead_end_is_still_told(rig):
    a=rig({"game":[["click #1"]]+[['answer "I am stuck. Tell me what to do."']]*9}); a.command("play the game"); assert idle(a) and [n for n,_ in a.ev].count("answer")==1 and len(a.seen)<8
def test_just_continue_needs_no_name(rig):
    a=rig({"continue":[["key f5"],["done"]]}); a.recent=[(time.monotonic(),"play","NOT FINISHED (got stuck)")]; a.follow=time.monotonic()-5; a.heard(1,"Yeah, I know you're not finished, but just continue doing the task."); assert wait(lambda: a.h.log==[("key","f5")])
    b=rig({}); b.recent=[(time.monotonic(),"play","done")]; b.follow=time.monotonic()-5; b.heard(1,"let's continue the movie"); time.sleep(.1); assert not b.seen
def test_bare_esc():
    from glide import brain as B; assert B.parse("esc")=={"do":"key","key":"esc"} and B.parse("enter")["key"]=="enter"
def test_old_pauses_are_skipped():
    out=[]; stt=types.SimpleNamespace(language=lambda a:"he",text=lambda a,l,f=False:"x",spoke="he"); l=speech.Listener.__new__(speech.Listener); import queue
    l.jobs,l.ready,l.stt,l.on_partial,l.on_final,l.on_alt,l.unfinished,l.on_error=queue.Queue(),{},stt,lambda *a: out.append(a),lambda *a: out.append(("final",*a)),lambda *a:None,lambda t:False,lambda e:out.append(e); l._uid,l._gen=1,2
    z=np.zeros(9000); [l.jobs.put(j) for j in ((1,z,"early",1),(1,z,"early",2),(1,z,"final",2),None)]; l._work(); assert out==[(1,"x",True),("final",1,"x")]
@pytest.mark.parametrize("s,w",[("Click on the file button up there.","file"),("click Save","save"),("תלחץ על File","file"),("תלחץ על ה-don't save","don't save"),("click File and then Open",None),("click the second result",None),("open File",None)])
def test_click_target(s,w): assert I.click_target(s)==w
def test_a_named_button_needs_no_claude(rig):
    a=rig({"Buy":[["done"]]}); a.heard_partial(1,"Claude, click"); assert wait(lambda: a.peek); a.heard(1,"Claude, click File"); assert wait(lambda: a.h.log==[("click",5,5)]) and not a.seen
    a.peek=None; a.heard_partial(2,"Claude, click"); assert wait(lambda: a.peek); a.heard(2,"Claude, click Buy now"); assert wait(lambda: a.seen) and idle(a) and len(a.h.log)==1        # money still goes the careful way
def test_a_named_button_is_not_sent_at_the_pause(rig):
    a=rig({"File":[["done"]]}); a.heard_partial(1,"Claude, click"); assert wait(lambda: a.peek); a.heard_partial(1,"Claude, click File.",True); assert not a.tasks and a.quick("Claude, click File."); a.heard(1,"Claude, click File."); assert wait(lambda: a.h.log==[("click",5,5)]) and not a.seen
def test_a_button_that_moved_goes_to_claude(rig,monkeypatch):
    a=rig({"File":[["done"]]}); a.heard_partial(1,"Claude, click"); assert wait(lambda: a.peek); monkeypatch.setattr(D,"at_point",lambda x,y: {"name":"Else","kind":"button","password":False}); a.heard(1,"Claude, click File"); assert wait(lambda: a.seen) and idle(a) and not a.h.log
def test_a_video_does_not_make_the_picture_old(rig,monkeypatch):
    a=rig({"menu":[['answer "ok"']]}); n=[0]; monkeypatch.setattr(D,"screenshot",lambda: n.__setitem__(0,n[0]+1) or "x"); a.heard_partial(1,"Claude, open"); assert wait(lambda: a.peek); k=[0]
    def sample(): k[0]+=1; return tile(*[(y,x) for y in range(3) for x in range(3) if (x+y+k[0])%2],v=90+40*(k[0]%3))
    monkeypatch.setattr(D,"sample",sample); a.heard(1,"Claude, open the menu"); assert idle(a) and n[0]==1
def big(rig,script,strong,**cfg):
    a=rig(script); a.cfg.update(cfg); a.big=None; got=[]; wait(lambda: len(a.spare)==2)
    def make(): b=Brain(strong,a.seen); got.append(b); return b
    a.make_big=make; a.big=None; return a,got
def test_hard_jobs_go_to_the_stronger_claude(rig):
    a,got=big(rig,{"mines":[["hard"]]},{"mines":[["click #1"],["done"]]}); a.command("play mines"); assert idle(a) and a.h.log==[("click",5,5)] and got and a.seen[1].count("play mines")==1 and "half way" not in a.seen[1]
def test_giving_up_brings_the_stronger_claude(rig):
    a,got=big(rig,{"mines":[["click #1",'answer "I lost. I am still stuck, tell me to continue."']]},{"half way":[["key f5"],["done"]]}); a.command("play mines"); assert idle(a) and a.h.log==[("click",5,5),("key","f5")] and "half way" in a.seen[1] and "Do not hand it back" in a.seen[1]
def test_long_jobs_too_and_small_ones_never(rig):
    a,got=big(rig,{"tidy":[[f"key f{i}"] for i in range(1,12)]},{"half way":[["key esc"],["done"]]}); a.command("tidy up"); assert idle(a) and a.h.log[-1]==("key","esc") and len(a.h.log)==7
    b,got=big(rig,{"menu":[["click #1"],["done"]]},{}); b.command("click the menu"); assert idle(b) and not got and b.seen
def test_the_stronger_claude_can_be_turned_off(rig):
    a,got=big(rig,{"mines":[["hard"],["click #1"],["done"]]},{},strong_model=""); a.command("play mines"); assert idle(a) and not got and a.h.log==[("click",5,5)]
def test_only_the_quick_one_knows_the_word_hard():
    from glide import brain as B; assert "\nhard  " in B.SYSTEM and "\nhard  " not in B.STRONG and "\ndone  " in B.STRONG
def test_nothing_is_left_running_after_closing(rig):
    a,got=big(rig,{},{}); closed=[]; b=types.SimpleNamespace(close=lambda: closed.append(1))
    def slow(): time.sleep(.1); return b
    a.make_big=slow; a._warm_big(); time.sleep(.03); a.gone=True; assert wait(lambda: closed) and not a.big
def test_just_continue_goes_straight_to_the_stronger_one(rig):
    a,got=big(rig,{},{"continue":[["key f5"],["done"]]}); a.recent=[(time.monotonic(),"play","NOT FINISHED (got stuck)")]; a.command("just continue"); assert idle(a) and a.h.log==[("key","f5")] and got
