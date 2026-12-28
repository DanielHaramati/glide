"""Seen by others in a screen share, never by Claude."""
import threading, pytest
from test_agent import rig, idle, wait          # noqa: F401 (rig is a fixture)
from glide import desktop as D, gl, intent as I
@pytest.mark.parametrize("s,on",[("show yourself in screen share",True),("תראה את עצמך בשיתוף מסך",True),("תופיע בשיתוף מסך קלוד",True),("hide yourself from screen sharing",False),("תסתיר את עצמך בשיתוף המסך",False),("אל תראה את עצמך בשיתוף מסך",False),("start a screen share",None),("תפתח שיתוף מסך בדיסקורד",None),("stop the screen share",None),("why can't they see you in the screen share",None),("תראה לי איך עושים שיתוף מסך",None)])
def test_share_order(rig,s,on):
    assert I.share_order(s)==on
    if on is not None: a=rig({}); a.listen("all"); got=[]; a.ui=lambda n,**k: got.append((n,k)); a.heard(1,s); assert ("share",{"on":on}) in got and not a.tasks
def test_veil(monkeypatch):
    now={}; monkeypatch.setattr(gl,"hide_from_capture",lambda h,on=True: now.__setitem__(h,on) or True); v=gl.Veil(); w=lambda n: type("w",(),{"winId":lambda s: n})()
    v.add(w(1)); assert now=={1:True}
    with v: assert now[1]
    assert now[1]; v.share(True); assert not now[1]
    with v:
        assert now[1]; v.add(w(2)); assert now[2]            # opened in the middle of a picture
        with v: pass
        assert now[1] and now[2]                             # a second task's picture must not uncover it
    assert not now[1] and not now[2]; v.share(False); assert now=={1:True,2:True}
    v.share(True)
    with pytest.raises(OSError):
        with v: raise OSError                                # a failed picture must not leave it hidden
    assert not now[1]
    with v: v.share(False)
    assert now[1]
def test_our_own_pointer_does_not_hold_it_up(monkeypatch):
    import numpy as np, time; k=[0]
    def sample(): k[0]+=1; a=np.zeros((135,240,3),np.int16); a[:15,15*(k[0]%9):15*(k[0]%9)+15]=200; return a
    monkeypatch.setattr(D,"veil",type("v",(),{"shared":True})()); monkeypatch.setattr(D,"sample",sample); s=D.Still(); s.mark(); t=time.monotonic(); s.settle(threading.Event()); assert time.monotonic()-t<.3
