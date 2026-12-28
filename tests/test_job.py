"""Keyboard rows, spoken shortcuts and long jobs. Nothing on the real desktop is touched."""
import threading, time, pytest
from test_agent import rig, idle, wait, Brain          # noqa: F401 (rig is a fixture)
from glide import agent as AG, brain as B, desktop as D, intent as I, safety as S
from glide.job import Job, tidy, unfinished
@pytest.mark.parametrize("s,out",[("ctrl+a",["ctrl+a"]),("Ctrl + Shift + T",["ctrl+shift+t"]),("tab tab enter",["tab","tab","enter"]),("down x3",["down"]*3),("tab, enter",["tab","enter"]),("ctrl+, enter",["ctrl+,","enter"]),
    ("ctrl++",["ctrl+="]),("ctrl+plus",["ctrl+="]),("Alt+ArrowLeft",["alt+left"]),("alt h",["alt","h"]),("page down x2",["pagedown"]*2),("x",["x"]),("+",["+"]),("ctrl+x ctrl+v",["ctrl+x","ctrl+v"])])
def test_rows_of_keys(s,out): assert B.combos(s)==out and [a["key"] for a in B.expand(B.parse("key "+s))]==out and all(D.keys(k) for k in out)
def test_published_shortcuts():
    assert D.shortcut("Control+Shift+a","")=="ctrl+shift+a" and D.shortcut("Alt+ArrowLeft","")=="alt+left" and D.shortcut("","Alt, 1")=="alt 1" and D.shortcut("Ctrl+L","Alt, D")=="ctrl+l" and D.shortcut("F5","")=="f5"
    for s in ("","Space","a","Delete","Ctrl+Mouse Wheel","Whatever this is"): assert D.shortcut(s,"")=="", s
@pytest.mark.parametrize("s,exe,k",[("Press enter.","","enter"),("תלחץ אנטר","","enter"),("תלחץ על אנטר בבקשה","","enter"),("press control S","","ctrl+s"),("press alt F4","","alt+f4"),("Copy.","","ctrl+c"),("תדביק את זה","","ctrl+v"),("close the tab","chrome.exe","ctrl+w"),
    ("close the tab","notepad.exe",None),("press delete","",None),("press play","",None),("press x","",None),("press enter and then write hi","",None),("save it as notes","",None),("press control","",None),("press the red button","",None)])
def test_spoken_shortcuts(s,exe,k): assert I.shortcut(s,exe)==k
def test_shortcut_is_pressed_without_haiku(rig,monkeypatch):
    a=rig({"press enter":[["done"]]}); a.command("press enter"); assert wait(lambda: a.h.log==[("key","enter")]) and wait(lambda: ("done","") in a.ev) and not a.seen
    monkeypatch.setattr(D,"foreground",lambda: {"hwnd":1,"title":"Checkout - Shop","exe":"chrome.exe","pid":999}); a.command("press enter"); assert wait(lambda: a.seen) and idle(a) and len(a.h.log)==1      # money: not without thinking
def test_every_key_of_a_row_is_checked(rig,monkeypatch):
    a=rig({"menu":[["key tab tab enter"],["done"]]}); a.command("menu"); assert idle(a) and a.h.log==[("key","tab"),("key","tab"),("key","enter")] and "press tab x2; press enter" in a.seen[1]
    monkeypatch.setattr(D,"elements",lambda h: [{"n":1,"kind":"button","name":"Place order","x":5,"y":5,"password":False,"keys":"alt p"}])
    b=rig({"menu":[["key alt p"],["done"]]},yes=False); b.command("menu"); assert idle(b) and ("key","p") not in b.h.log and any(e[0]=="question" for e in b.ev) and '"Place order" [alt p]' in b.seen[0]
def test_checklist_is_followed_to_the_end(rig):
    a=rig({"song":[['key ctrl+n','todo "drums" "melody"'],['type "d"','tick 1','done'],['type "m"'],['tick 2','done'],['done']]}); a.command("song"); assert idle(a)
    assert a.h.log==[("key","ctrl+n"),("type","d"),("type","m")] and "1.[ ] drums  2.[ ] melody" in a.seen[1] and "Not ticked on your checklist: melody" in a.seen[2] and "1.[x] drums" in a.seen[2] and a.ev[-1][0]=="done"
def test_long_job_changes_conversation(rig,monkeypatch):
    monkeypatch.setattr(AG.Agent,"RENEW",5); n=[0]; made=[]
    a=rig({})
    class Long(Brain):
        def ask(s,text,img=None,stop=None,timeout=60):
            s.seen.append(text); a.cfg["strong_model"]=""; n[0]+=1; made.append(id(s))
            yield from ['memo "code 42"','todo "all"',"key f1"] if n[0]==1 else [f'type "{n[0]}"'] if n[0]<14 else ["tick 1","done"]
    a.spare=[]; a.make=lambda: Long({},a.seen); a.command("a very long job"); assert idle(a)
    fresh=[t for t in a.seen if "taking over a job" in t]; assert len(fresh)==2 and "a very long job" in fresh[0] and "code 42" in fresh[0] and "type “4”" in fresh[0] and "1.[ ] all" in fresh[0]
    assert [x[1] for x in a.h.log if x[0]=="type"]==[str(i) for i in range(2,14)] and a.ev[-1][0]=="done"
def test_going_in_circles_ends(rig):
    a=rig({}); a.cfg["strong_model"]=""; a.spare=[]
    class Stuck(Brain):
        def ask(s,text,img=None,stop=None,timeout=60): s.seen.append(text); yield "click #1"
    a.make=lambda: Stuck({},a.seen); a.command("do it"); assert idle(a); assert len(a.seen)==18 and any("round in circles" in t for t in a.seen) and a.ev[-1][0]=="answer" and "several ways" in a.ev[-1][1]
    a.make=lambda: Brain({},a.seen); a.spare=[]; a.command("continue"); assert idle(a) and "NOT FINISHED" in a.seen[18] and "click File x18" in a.seen[18]
def test_a_dropped_connection_does_not_end_the_job(rig):
    a=rig({}); n=[0]; a.spare=[]
    class Drops(Brain):
        def ask(s,text,img=None,stop=None,timeout=60):
            s.seen.append(text); n[0]+=1
            if n[0]==2: yield 'type "b"'; raise B.BrainError("gone")
            yield 'type "a"' if n[0]==1 else "done"
    a.make=lambda: Drops({},a.seen); a.command("job"); assert idle(a); assert a.h.log==[("type","a"),("type","b")] and "type “a”; type “b”" in a.seen[2] and "may or may not" in a.seen[2] and a.ev[-1][0]=="done"
    class Dead(Brain):
        def ask(s,*k,**z): a.seen.append("x"); raise B.BrainError("not signed in"); yield
    a.kept=None; a.spare=[]; a.seen.clear(); a.make=lambda: Dead({},a.seen); a.command("again now"); assert idle(a); assert len(a.seen)==3 and a.ev[-1]==("error","not signed in")
def test_wait_ends_when_the_user_speaks(rig):
    a=rig({"export":[["wait 30"],["done"]]}); a.command("export"); assert wait(lambda: a.seen); t=time.monotonic(); time.sleep(.1); a.command("click it instead"); assert idle(a) and time.monotonic()-t<2 and "click it instead" in a.seen[1]
def test_progress():
    j=Job(); assert [j.round("a",["x"]) for _ in range(3)]==[0,1,2] and j.round("b",["x"])==0 and j.round("b",["y"])==0
    j=Job(); assert j.round("a",[],True)==0 and j.round("a",[],True)==.25
    j=Job(); assert max(j.round(str(i),["scroll down"]) for i in range(12))==0 and j.round("99",["scroll down"])==1
    j.plan(["a","b"]); assert j.tick([1,7])==[7] and j.left()==["b"]; j.plan(["a","c"]); assert j.left()==["c"]; assert j.round("99",["scroll down"])==0
    assert tidy(["a","a","b"])==["a x2","b"] and "Still to do: c" in unfinished(["a"],j,"why")
def test_spoken_shortcut_of_a_risky_button_asks(rig,monkeypatch):
    monkeypatch.setattr(D,"elements",lambda h: [{"n":1,"kind":"button","name":"Buy now","x":5,"y":5,"password":False,"keys":"ctrl+b"}])
    a=rig({"press control b":[["key ctrl+b"],["done"]]},yes=False); a.command("press control b"); assert wait(lambda: a.seen) and idle(a) and not a.h.log and any(e[0]=="question" for e in a.ev)
def test_spoken_shortcut_joins_a_task_that_just_began(rig):
    a=rig({"long":[["wait 1"],["done"]]}); a.hands.lock.acquire(); a.command("press enter"); time.sleep(.05); a.command("long"); assert a.tasks; a.hands.lock.release()
    assert idle(a) and not a.h.log and any("press enter" in t for t in a.seen)
def test_answer_does_not_end_an_open_checklist(rig):
    a=rig({"song":[["key f1",'todo "drums" "melody"'],['answer "Drums are in, shall I go on?"'],['type "m"',"tick 1 2"],["done"],["done"]]}); a.command("song"); assert idle(a) and a.h.log==[("key","f1"),("type","m")] and a.ev[-1][0]=="done"
    b=rig({"song":[["key f1",'todo "drums"'],['answer "No drums installed"'],['answer "No drums installed"']]}); b.command("song"); assert idle(b) and b.ev[-1]==("answer","No drums installed")
