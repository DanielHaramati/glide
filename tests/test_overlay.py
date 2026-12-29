from PySide6.QtCore import QRect
from glide.overlay import beside
from glide.intent import parts, changed_mind
A=QRect(0,0,1920,1040)
def test_box_never_covers_its_subject_or_leaves_the_screen():
    for t in (QRect(5,5,60,30),QRect(1850,1000,60,30),QRect(900,500,100,30),QRect(1800,10,110,40),QRect(300,0,1300,60)):
        r=beside(t,280,70,A); assert A.contains(r) and not r.intersects(t), (t,r)
def test_boxes_do_not_pile_up():
    seen=[]
    for i in range(5): seen.append(beside(QRect(500,300+i*30,100,24),250,60,A,seen))
    assert not any(a.intersects(b) for i,a in enumerate(seen) for b in seen[:i])
def test_pictures_do_not_blink_the_pointer():
    from glide import desktop as D; from mss.windows import gdi
    with D.camera(): assert gdi.CAPTUREBLT == 0
def test_parts():
    assert parts("click the bar and write")==1 and parts("click the bar")==0 and parts("open it, scroll down and read")==2 and parts("תלחץ על השורה ותכתוב שלום")==1 and parts("version 3.5 of it")==0
    assert changed_mind("open the red","open the red no the blue") and not changed_mind("open the","open the red one")
def test_news_from_other_threads_arrives_on_the_window_thread():
    import threading, time
    from PySide6.QtCore import QCoreApplication; from PySide6.QtWidgets import QApplication; from glide.overlay import Bus
    app = QCoreApplication.instance() or QApplication([]); bus = Bus(); got = []; bus.to = lambda n, k: got.append((n, k["i"], threading.get_ident()))
    t = threading.Thread(target=lambda: [bus("level", i=i) for i in range(5)]); t.start(); t.join(); assert not got
    end = time.time() + 2
    while len(got) < 5 and time.time() < end: app.processEvents()
    assert [g[1] for g in got] == list(range(5)) and {g[2] for g in got} == {threading.get_ident()}
