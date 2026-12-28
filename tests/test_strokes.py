import math, pytest
from glide.strokes import points, dense
from glide.brain import parse
from glide import intent as I, safety as S
def test_shapes():
    assert all(abs(math.dist(p,(300,200))-50)<.01 for p in points("circle 300 200 50"))
    s=points("sine 100 300 500 300 40 3"); assert s[0]==(100,300) and abs(s[-1][0]-500)<.01 and 255<min(y for _,y in s)<265 and 335<max(y for _,y in s)<345
    c=points("curve 0 0 50 80 100 0"); assert any(math.dist(p,(50,80))<.01 for p in c) and len(c)>20
    d=dense(points("line 0 0 100 0"),5); assert max(math.dist(a,b) for a,b in zip(d,d[1:]))<=5
    for t in ("circle 1 2","banana 1 2 3 4","line 1 2 3"):
        with pytest.raises(ValueError): points(t)
    assert parse("draw 1 2 30 40 50 6")["do"]=="draw" and parse("switch W3")["w"]==3
def test_stop_in_a_sentence():
    for t in ("אוקיי, אוקיי רגע. קלוד, תעצור את כל מה שאתה עושה.","Okay wait, Claude, stop everything","תפסיק לצייר","stop it now"): assert I.wants_stop(t), t
    for t in ("don't stop","stop the video","אל תעצור","open the bus schedule"): assert not I.wants_stop(t), t
def test_going_to_open_apps():
    a=I.Apps([("Discord","d"),("Claude","c"),("Settings","s"),("Paint","p")],lambda n: n!="Settings")
    for t,w in (("תלך לדיסקורד","Discord"),("תחזור לדיסקורט.","Discord"),("כנס לאפליקציה של Cloud רגע","Claude"),("go back to paint","Paint")): assert I.instant(t,a)==("open",("app",*a.by[I.norm(w)])), t
    for t in ("go to settings","תיכנס לראשון שמופיע","go to the second one"): assert I.instant(t,a) is None, t
def test_terminal_inside_apps_and_dont_save():
    c={"exe":"claude.exe","title":"Claude","hwnd":1,"pid":2}; k={"do":"key","key":"enter"}
    assert S.check(k|{"term":True},c) and S.check(k,c,None,{"name":"Terminal input","kind":"field","password":False}) and S.check(k,c) is None
    b={"do":"click","x":1,"y":1,"label":"Don't Save"}; assert S.check(b,c,said="אל תשמור, לא צריך") is None and S.check(b,c,said="close it")
