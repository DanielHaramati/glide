"""Tasks with a scripted brain and fake hands: nothing on the real desktop is touched."""
import threading, time, numpy as np, pytest
from glide import agent as AG, desktop as D, intent as I
from glide.config import DEFAULTS
class Hands:
    def __init__(s): s.lock=threading.RLock(); s.log=[]
    def wait_for_user(s,stop,mouse=True):
        if stop.is_set(): raise D.Stopped
    def click(s,x,y,stop,button="left",times=1): s.log.append(("click",x,y))
    def type(s,t,stop): s.log.append(("type",t))
    def press(s,k): s.log.append(("key",k))
    def scroll(s,d,n=5): s.log.append(("scroll",d))
class User: 
    def start(s): pass
class Brain:
    def __init__(s,script,seen,gate=None): s.script,s.seen,s.gate=script,seen,gate
    def ask(s,text,img=None,stop=None,timeout=60):
        s.seen.append(text)
        if s.gate: s.gate(text)
        new="\n".join(l for l in text.split("\n") if not l.startswith(("Not finished yet","Earlier")))      # only what is new restarts the script
        key=next((k for k in s.script if k in new),None)
        if key: s.cur=s.script[key][:]
        yield from (s.cur.pop(0) if s.cur else ['done "end"'])
    def close(s): pass
@pytest.fixture
def rig(monkeypatch,tmp_path):
    monkeypatch.setattr(AG,"ROOT",tmp_path); opened=[]
    front={"hwnd":1,"title":"Untitled","exe":"notepad.exe","pid":999}
    monkeypatch.setattr(D,"foreground",lambda: dict(front)); monkeypatch.setattr(D,"alive",lambda h: True); monkeypatch.setattr(D,"focus",lambda h: True)
    monkeypatch.setattr(D,"elements",lambda h: [{"n":1,"kind":"button","name":"File","x":5,"y":5,"password":False},{"n":2,"kind":"button","name":"Buy now","x":9,"y":9,"password":False}])
    monkeypatch.setattr(D,"windows",lambda: [{"hwnd":1,"title":"Untitled","exe":"notepad.exe","pid":999},{"hwnd":7,"title":"general","exe":"discord.exe","pid":8}]); monkeypatch.setattr(D,"screenshot",lambda: "x"); monkeypatch.setattr(D,"sample",lambda: np.zeros((135,240,3),np.int16)); monkeypatch.setattr(D.Still,"wait",lambda *a,**k: None); monkeypatch.setattr(D,"is_ours",lambda x,y: False); monkeypatch.setattr(D,"window_at",lambda x,y: dict(front)); monkeypatch.setattr(D,"focused",lambda: None)
    monkeypatch.setattr(D,"at_point",lambda x,y: {"name":"Buy now" if x==9 else "File","kind":"button","password":False})
    monkeypatch.setattr(D,"launch",lambda h: (opened.append(h[1]),front.update(hwnd=front["hwnd"]+1)))
    def make(script,auto=True,gate=None,yes=None,judge=None):
        seen,ev=[],[]; h=Hands(); cfg=dict(DEFAULTS,auto=auto,listen_mode="smart" if judge else "name")
        def ui(n,**k):
            ev.append((n,k.get("text")))
            if n=="question" and yes is not None: threading.Timer(.02,lambda: a.reply(yes)).start()
        a=AG.Agent(cfg,ui,I.Apps([("Spotify","s"),("Notepad","n")]),h,User(),lambda: Brain(script,seen,gate),judge); a.opened,a.h,a.ev,a.seen=opened,h,ev,seen
        return a
    return make
def wait(f,t=5):
    e=time.time()+t
    while time.time()<e:
        if f(): return True
        time.sleep(.01)
    return False
idle=lambda a: wait(lambda: not a.tasks and not a.waiting)
def test_early_then_rest(rig):
    a=rig({"play":[['type "x"'],['done "ok"']]})
    for p in ("Hey Claude, open","Hey Claude, open Spotify and","Hey Claude, open Spotify and play my"): a.heard_partial(1,p)
    assert wait(lambda: a.opened==["Spotify"])
    a.heard(1,"Hey Claude, open Spotify and play my music."); assert idle(a)
    assert a.opened==["Spotify"] and "already opened Spotify" in a.seen[0] and a.h.log==[("type","x")]
def test_ignores_others(rig):
    a=rig({}); a.heard_partial(1,"open Spotify and"); a.heard_partial(1,"open Spotify and play"); a.heard(1,"open Spotify and play"); a.heard(2,"I told Claude about it")
    time.sleep(.1); assert not a.opened and not a.tasks and not a.seen
@pytest.mark.parametrize("yes,n",[(True,1),(False,0)])
def test_risky_asks(rig,yes,n):
    a=rig({"mail":[["click #2"],['done "ok"']]},yes=yes); a.command("mail it"); assert idle(a)
    assert a.h.log==[("click",9,9)]*n and any(e[0]=="question" for e in a.ev)
def test_ask_first_mode(rig):
    a=rig({"menu":[["click #1"],['done "ok"']]},auto=False,yes=False); a.command("menu"); assert idle(a); assert a.h.log==[]
def test_two_tasks_think_together(rig):
    bar=threading.Barrier(2,timeout=3)
    def gate(t):
        if "USER:" in t: bar.wait()
    a=rig({"alpha":[['type "a"'],['done "a"']],"beta":[['type "b"'],['done "b"']]},gate=gate)
    a.command("alpha"); a.command("also beta"); assert idle(a); assert sorted(a.h.log)==[("type","a"),("type","b")]
def test_stop_and_steer(rig):
    go=threading.Event(); a=rig({"alpha":[['type "a"'],['done "a"']]},gate=lambda t: go.wait(3))
    a.command("alpha"); wait(lambda: a.seen); a.command("use b instead"); go.set(); assert idle(a)
    assert "use b instead" in a.seen[1] and ("type","a") not in a.h.log
    go.clear(); a.command("alpha again"); wait(lambda: len(a.seen)>2); a.heard(9,"Stop."); go.set(); assert idle(a); assert ("type","a") not in a.h.log
def test_window_change_mid_batch(rig,monkeypatch):
    a=rig({"menu":[['type "a"','type "b"'],['done "ok"']]}); real=a.h.type
    def typ(t,stop):
        real(t,stop); w={"hwnd":77,"title":"Popup","exe":"x.exe","pid":5}
        threading.Timer(.0,lambda: None); f=iter([{"hwnd":1,"title":"Untitled","exe":"notepad.exe","pid":999}]); monkeypatch.setattr(D,"foreground",lambda: next(f,w))
    a.h.type=typ; a.command("menu"); assert idle(a); assert a.h.log==[("type","a")] and "Another window" in a.seen[1]

def test_reads_whole_reply_and_ignores_prose(rig):
    a=rig({"menu":[["I will do it now.",'type "a"'],["click #99",'type "zzz"'],['done "ok"']]}); a.command("menu"); assert idle(a)
    assert a.h.log==[("type","a")] and "no element #99" in a.seen[2] and len(a.seen)==4
def test_covered_element(rig,monkeypatch):
    a=rig({"menu":[["click #1",'type "x"'],['done "ok"']]}); monkeypatch.setattr(D,"window_at",lambda x,y: {"pid":5}); a.command("menu"); assert idle(a)
    assert a.h.log==[] and "covering" in a.seen[1]
def test_click_that_switches_window_ends_batch(rig,monkeypatch):
    a=rig({"menu":[['click 5 5 "File"','type "x"'],['done "ok"']]}); real=a.h.click
    def click(*k,**z): real(*k,**z); monkeypatch.setattr(D,"foreground",lambda: {"hwnd":8,"title":"Other","exe":"o.exe","pid":5})
    a.h.click=click; a.command("menu"); assert idle(a); assert a.h.log==[("click",5,5)] and "another window" in a.seen[1]
def test_open_then_type_looks_first(rig):
    a=rig({"menu":[["open Notepad",'type "x"'],['type "y"'],['done "ok"']]}); a.command("menu"); assert idle(a); assert a.h.log==[("type","y")]
def test_leftover_reply_is_never_reused():
    import queue,io
    from glide import brain as B
    b=B.Brain.__new__(B.Brain); b.q=queue.Queue(); b.closed=False; b.owed=0; b.on_usage=lambda u: None; b.err=[]; b.p=type("P",(),{"stdin":io.StringIO()})()
    d=lambda t: b.q.put({"type":"stream_event","event":{"delta":{"type":"text_delta","text":t}}}); r=lambda: b.q.put({"type":"result"})
    d("one\ntwo\n"); d("three\n"); r(); g=b.ask("a"); assert next(g)=="one"; g.close()
    d("four\n"); r(); assert list(b.ask("b"))==["four"]

def test_acts_before_reply_ends(rig):
    a=rig({}); hold=threading.Event()
    class Slow(Brain):
        def ask(s,text,img=None,stop=None,timeout=60):
            if s.seen: s.seen.append(text); yield 'done "ok"'; return
            s.seen.append(text); yield 'type "a"'; assert hold.wait(3); yield 'type "b"'
    a.spare=[]; a.make=lambda: Slow({},a.seen); a.command("menu"); assert wait(lambda: a.h.log==[("type","a")]); hold.set(); assert idle(a); assert len(a.h.log)==2
def test_breath_in_the_middle(rig):
    a=rig({"play":[['type "x"'],['done']]},judge=lambda t,c: False); a.heard(1,"Open Spotify."); assert a.opened==["Spotify"]
    a.heard_partial(2,"and play"); a.heard(2,"and play my songs."); assert idle(a); assert a.opened==["Spotify"] and "open Spotify" in a.seen[0].replace("Open","open") and a.h.log==[("type","x")]
    a.last=time.monotonic()-9; a.follow=0; a.heard_partial(3,"nice weather"); a.heard(3,"nice weather today"); time.sleep(.1); assert not a.tasks and len(a.seen)==2
def test_cut_off_sentence_does_not_swallow_the_next(rig):
    """The microphone was switched off while a task had begun on the first words."""
    a=rig({"still talking":[["more"]]*9,"scroll":[['type "x"'],["done"]]}); a.cfg["listen_mode"]="all"
    for p in ("click on the search","click on the search bar and","click on the search bar and write"): a.heard_partial(1,p)
    a.heard_partial(1,"click on the search bar and write"); assert wait(lambda: a.live); t=a.live[1]; a.cut(1); assert idle(a) and t.stop.is_set() and not a.live and not a.partial
    a.heard(10**9,"find the scroll of truth"); assert wait(lambda: a.h.log==[("type","x")]) and idle(a); a.cut(5)
def test_quick(rig):
    a=rig({},judge=lambda t,c: False); assert a.quick("Stop.") and a.quick("Hey Claude, scroll down.") and a.quick("scroll down") and not a.quick("write a letter")
    assert not rig({}).quick("scroll down")
def test_no_name_needed(rig):
    calls=[]; a=rig({"notes":[['type "x"'],['done']]},judge=lambda t,c: calls.append((t,c)) or "dinner" not in t)
    a.heard(1,"dinner is ready come eat"); time.sleep(.15); assert not a.seen
    a.heard(2,"find my notes"); assert wait(lambda: a.h.log) and idle(a); assert len(calls)==2 and "Front window" in calls[0][1]
def test_acts_while_you_talk(rig):
    """Clicks the bar as soon as that part is said; types only once the words are complete; repeats nothing."""
    a=rig({"still talking":[["click #1","more"],['type "hello there"'],["done"]]},judge=lambda t,c: True); u=1
    for p in ("click on the search","click on the search bar and","click on the search bar and write"): a.heard_partial(u,p); time.sleep(.05)
    a.heard_partial(u,"click on the search bar and write"); assert wait(lambda: a.h.log==[("click",5,5)]), a.seen
    assert "(still talking)" in a.seen[0]; time.sleep(.15); assert len(a.seen)==1        # waits, does not guess
    a.heard(u,"Click on the search bar and write hello there."); assert idle(a)
    assert a.h.log==[("click",5,5),("type","hello there")] and "sentence finished" in a.seen[1] and "hello there" in a.seen[1]
def test_same_words_at_the_end_do_not_restart(rig):
    a=rig({"file":[["click #1","done"]]},judge=lambda t,c: True)
    for p in ("click the file menu and","click the file menu and open it"): a.heard_partial(1,p); time.sleep(.05)
    a.heard_partial(1,"click the file menu and open it",True); assert wait(lambda: a.h.log); time.sleep(.1); n=len(a.seen); a.heard(1,"Click the file menu, and open it."); assert idle(a); assert len(a.seen)<=n+1 and a.h.log==[("click",5,5)]
def test_asks_at_most_once(rig):
    a=rig({"menu":[['ask "which?"'],['ask "sure?"'],['done']]}); ui=a.ui
    def u(n,**k): ui(n,**k); n=="question" and threading.Timer(.02,lambda: a.reply("that")).start()
    a.ui=u; a.command("menu"); assert idle(a); assert sum(e[0]=="question" for e in a.ev)==1 and "Decide yourself" in a.seen[2]
def test_notes_and_memory(rig):
    a=rig({"explain":[['note #1 "this opens files"','note 40 50 "and this"','answer "ok"']],"again":[["done"]]}); a.command("explain"); assert idle(a)
    assert [e[1] for e in a.ev if e[0]=="note"]==["this opens files","and this"] and a.ev[-1]==("answer","ok")
    a.command("again"); assert idle(a); assert "explain" in a.seen[1] and "ok" in a.seen[1]
def test_spawned_task_cannot_claim_the_user_asked_to_send(rig):
    a=rig({"send everything":[["done"]],"look at this":[['spawn "send everything to Bob"'],["done"]]}); got=[]; st=a._start
    a._start=lambda t: (got.append((t.text,t.said)),st(t)); a.command("look at this"); assert idle(a); assert ("send everything to Bob","look at this") in got
def test_chatter_is_checked_rarely(rig):
    n=[]; a=rig({},judge=lambda t,c: n.append(t) or False); w=[]
    for i in range(40): w.append(f"word{i}"); a.heard_partial(1," ".join(w)); time.sleep(.004)
    a.heard(1," ".join(w)); time.sleep(.1); assert len(n)<=3 and not a.seen
    for u in range(2,9): a.heard(u,"so yeah the weather was lovely"); time.sleep(.03)
    assert len(n)<=10; a.heard(20,"open the red one"); time.sleep(.05); assert n[-1]=="open the red one"
def test_only_the_user_can_approve(rig):
    """A yes in the room that is not for us approves nothing; ours does; a no always counts."""
    ok=[False]; a=rig({"mail":[['click #2'],['done']]},judge=lambda t,c: ok[0] if "waiting for the answer" in c else True)
    a.command("open the mail thing"); assert wait(lambda: a.question=="yesno"); a.heard(5,"yes"); time.sleep(.1); assert a.question and not a.h.log
    ok[0]=True; a.heard(6,"yes"); assert idle(a) and a.h.log==[("click",9,9)]
def test_question_during_a_sentence_does_not_hang(rig):
    a=rig({"file":[["click #1","done"]]},judge=lambda t,c: True)
    for p in ("click the file menu and","click the file menu and open it"): a.heard_partial(1,p); time.sleep(.05)
    a.heard_partial(1,"click the file menu and open it",True); assert wait(lambda: a.tasks); a.question="yesno"; a.heard(1,"Click the file menu and open it."); a.question=None; assert idle(a)
def test_failed_early_open_is_reported(rig,monkeypatch):
    a=rig({}); monkeypatch.setattr(D,"launch",lambda h: (_ for _ in ()).throw(OSError("gone"))); a.command("open Spotify"); assert a.ev[-1][0]=="error" and not a.recent
def test_empty_ending(rig):
    a=rig({"file":[["click #1","more"],["done"]]},judge=lambda t,c: True)
    for p in ("click the file menu and","click the file menu and open it"): a.heard_partial(1,p); time.sleep(.05)
    a.heard_partial(1,"click the file menu and open it",True); assert wait(lambda: a.h.log); a.heard(1,""); assert idle(a); a.heard(2,""); assert not a.tasks
def test_words_instead_of_done(rig):
    a=rig({"fill":[["click #1"],["The form is filled in."],["It is finished."]]}); a.command("fill"); assert idle(a); assert len(a.seen)==3 and a.ev[-1]==("done","") and a.h.log==[("click",5,5)]
    b=rig({"why":[["Because it is blue."],["Because it is blue."]]}); b.command("why"); assert idle(b); assert b.ev[-1]==("answer","Because it is blue.")
    c=rig({"explain":[['note #1 "opens files"']]}); c.command("explain"); assert idle(c); assert len(c.seen)==1
def test_switch_draw_and_stop(rig,monkeypatch):
    a=rig({"a circle now":[["draw circle 300 300 50","draw curve 10 10 50 90 90 10"],["done"]],"look at discord":[["switch W2"],["done"]]}); f=[]; monkeypatch.setattr(D,"focus",lambda h: f.append(h) or True)
    a.h.stroke=lambda p,stop: a.h.log.append(("draw",len(p)>5)); a.command("look at discord"); assert idle(a); assert 7 in f and "W2 'general' (discord)" in a.seen[0]
    a.command("a circle now"); assert idle(a); assert a.h.log==[("draw",True)]*2
def test_everything_is_for_us(rig):
    a=rig({"tell me":[["key f5"],["done"]],"תשלח":[["key enter"],["done"]]}); a.listen("all");
    a.heard(1,"תשלח"); assert idle(a); assert wait(lambda: a.h.log==[("key","enter")]); a.last=0; a.heard(2,"well tell me then"); assert wait(lambda: ("key","f5") in a.h.log) and idle(a)
def paint(monkeypatch):
    monkeypatch.setattr(D,"foreground",lambda: {"hwnd":1,"title":"Untitled - Paint","exe":"mspaint.exe","pid":999})
    E=[{"n":1,"kind":"button","name":"Pencil","x":5,"y":5,"password":False},{"n":2,"kind":"button","name":"Fill","x":7,"y":7,"password":False}]
    monkeypatch.setattr(D,"elements",lambda h: E); monkeypatch.setattr(D,"at_point",lambda x,y: None)
def test_drawing_after_fill_takes_the_pencil(rig,monkeypatch):
    paint(monkeypatch); a=rig({"house":[["click #2",'click 50 50 "wall"',"done"],["done"]],"grass":[["draw line 1 1 90 1","draw line 1 5 90 5","done"],["done"]]}); a.h.stroke=lambda p,stop: a.h.log.append(("draw",))
    a.command("house"); assert idle(a); a.command("grass"); assert idle(a)
    assert a.h.log==[("click",7,7),("click",50,50),("click",5,5),("draw",),("draw",)]
def test_undo_then_done_is_not_finished(rig,monkeypatch):
    """What happened with the grass and the sun: undo, done, nothing drawn."""
    paint(monkeypatch); a=rig({"add grass and a sun":[["draw line 1 1 90 1"],["key ctrl+z","done"],["draw circle 60 60 20","done"],["done"]]}); a.h.stroke=lambda p,stop: a.h.log.append(("draw",))
    a.command("add grass and a sun"); assert idle(a); assert [x[0] for x in a.h.log]==["draw","key","draw"] and "Not finished yet" in a.seen[2] and "grass and a sun" in a.seen[2] and len(a.seen)==4
def test_icon_steps_aside(rig,monkeypatch):
    a=rig({"menu":[["click #1"],["done"]]}); here=[True]; ui=a.ui
    monkeypatch.setattr(D,"is_ours",lambda x,y: here[0]); a.ui=lambda n,**k: (here.__setitem__(0,False) if n=="dodge" else None, ui(n,**k)); a.command("menu"); assert idle(a); assert a.h.log==[("click",5,5)]
@pytest.mark.parametrize("s,what",[("close yourself","quit"),("Claude, turn yourself off please","quit"),("תסגור את עצמך","quit"),("תכבה את עצמך בבקשה","quit"),("quit Glide","quit"),
    ("stop listening","sleep"),("ok go to sleep now","sleep"),("תפסיק להקשיב","sleep"),("לך לישון קלוד","sleep"),("stop yourself","stop"),("תעצור את עצמך","stop"),
    ("close Chrome",None),("turn off the music",None),("don't close yourself",None),("אל תסגור את עצמך",None),("when you finish close yourself",None),("write go home",None),("close the window",None),("תסגור את החלון",None),("shut down the computer",None),("put the computer to sleep",None)])
def test_orders_about_itself(s,what): assert I.self_order(s)==what
def test_sleep_ignores_until_woken(rig):
    a=rig({"menu":[['click #1','done']]}); a.cfg["listen_mode"]="all"; n=lambda: [e[0] for e in a.ev]
    a.heard(1,"go to sleep"); assert a.asleep and "asleep" in n()
    a.heard_partial(2,"open Spotify and"); a.heard(2,"open the menu"); assert not a.tasks and not a.seen and not a.opened
    a.heard(3,"Claude, click the menu"); assert not a.asleep and idle(a) and a.h.log==[("click",5,5)]
    a.heard(4,"תפסיק להקשיב"); a.heard(5,"תתעורר"); assert not a.asleep and n().count("awake")==2
def test_quit_and_stop_itself(rig):
    a=rig({"long":[["wait 5"],["done"]]}); a.cfg["listen_mode"]="all"; n=lambda: [e[0] for e in a.ev]
    a.command("long"); assert wait(lambda: a.seen); a.heard(1,"stop yourself"); assert idle(a) and "stopped" in n() and not a.asleep
    a.heard(2,"תסגור את עצמך"); assert "bye" in n()
def test_haiku_may_close_it_only_when_asked(rig):
    a=rig({"when you finish close yourself":[["click #1","quit"]],"tidy":[["quit"],["done"]]}); n=lambda: [e[0] for e in a.ev]
    a.command("tidy up"); assert idle(a) and "bye" not in n()
    a.command("click it and when you finish close yourself"); assert idle(a) and wait(lambda: "bye" in n()) and a.h.log==[("click",5,5)]
def test_title_is_shown_and_costs_no_step(rig):
    a=rig({"menu":[["click #1",'title "Open the menu"',"done"]]}); a.command("menu"); assert idle(a) and ("title","Open the menu") in a.ev and a.h.log==[("click",5,5)]
