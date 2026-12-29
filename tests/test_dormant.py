"""The small program that waits for the phone while Glide is closed. Only on 127.0.0.1; it never starts the real Glide."""
import asyncio, json, struct, sys, threading, time, types, subprocess
from pathlib import Path
import pytest
from glide import dormant as N, remote as R
from test_remote import Client, wait, keys, home, Agent, join     # noqa: F401
class Child:
    code=None
    def poll(s): return s.code
@pytest.fixture
def door(keys):
    (keys/"phones.json").unlink(missing_ok=True); k=N.Keys(keys); i,t=k.add("Phone"); s=types.SimpleNamespace(up=False,cfg={"phone":True,"phone_port":0},starts=0,child=None,hello={"t":"hello","id":i,"token":t},dir=keys)
    def start(): s.starts+=1; s.child=Child(); return s.child
    d=N.Door(lambda: N.Keys(keys),"127.0.0.1",0,start,lambda: s.up,lambda: s.cfg); s.d=d; loop=asyncio.SelectorEventLoop(); stop=threading.Event()
    async def go():
        while not stop.is_set(): await d.step(); await asyncio.sleep(.02)
        d.close(); await asyncio.sleep(.05)
    th=threading.Thread(target=lambda: loop.run_until_complete(go()),daemon=True); th.start(); s.open=lambda: d.server is not None; assert wait(s.open); yield s; stop.set(); th.join(3); assert not th.is_alive()
@pytest.fixture(autouse=True)
def quiet(monkeypatch,tmp_path): monkeypatch.setattr(N,"LOG",tmp_path/"x"/"dormant.log"); monkeypatch.setattr(R,"ensure",lambda: None)
def gone(c):
    try:
        while True: c.read()
    except (EOFError,OSError): return True
def test_wake_and_back(door):
    c=Client(door.d,door.hello); ok=c.until("ok"); assert ok["dormant"] and ok["doing"]=="asleep" and ok["w"]>0 and ok["pc"]; c.send({"t":"ping","at":7}); assert c.until("pong")["at"]==7 and door.starts==0
    c.send({"t":"wake"}); assert c.until("waking") and gone(c) and wait(lambda: door.starts==1) and wait(lambda: not door.open()); time.sleep(.2); assert not door.open()          # Glide is loading: the port is free for it
    door.up=True; time.sleep(.1); door.child.code=0; door.up=False; assert wait(door.open)          # Glide was closed
    c=Client(door.d,door.hello); assert c.until("ok")["dormant"]; c.send({"t":"wake"}); assert c.until("waking") and wait(lambda: door.starts==2)
@pytest.mark.parametrize("m,starts",[({"t":"talk","on":True,"held":True},1),({"t":"ask","text":"hi"},1),({"t":"talk","on":False},0),({"t":"click","x":1,"y":1},0),({"t":"view","on":True},0),({"t":"type","text":"x"},0),({"t":"dormant"},0)])
def test_the_first_version_of_the_app_wakes_it_by_talking(door,m,starts):
    c=Client(door.d,door.hello); c.until("ok"); c.send(m); starts or time.sleep(.4); assert wait(lambda: door.starts==starts)
def test_strangers_wake_nothing(door):
    for m in ({"t":"wake"},dict(door.hello,token="x"),{"t":"hello","id":"nobody","token":""},{"t":"pair","nonce":"a"*32,"proof":"b"},[1],{"t":"hello"}):
        c=Client(door.d,m)
        try: c.send({"t":"wake"}); k,b=c.read(); assert json.loads(b)["t"]=="no"
        except (EOFError,OSError): pass
    c=Client(door.d); c.s.sendall(struct.pack(">IB",50_000_000,74)+b"x"); assert gone(c); c=Client(door.d,door.hello); c.until("ok"); c.send(b"not json"); assert gone(c); c=Client(door.d,door.hello); c.until("ok"); c.send({"t":"wake"},"A"); time.sleep(.3)
    assert not door.starts and door.open()
def test_two_phones_start_it_once(door):
    a,b=(Client(door.d,door.hello) for _ in "ab"); a.until("ok"); b.until("ok"); a.send({"t":"wake"}); b.send({"t":"wake"}); assert gone(a) and gone(b) and wait(lambda: door.starts==1); time.sleep(.3); assert door.starts==1
def test_glide_started_by_hand_gets_the_port(door):
    c=Client(door.d,door.hello); c.until("ok"); door.up=True; assert gone(c) and wait(lambda: not door.open()) and not door.starts
def test_not_allowed(door): door.cfg["phone"]=False; assert wait(lambda: not door.open()); door.cfg["phone"]=True; assert wait(door.open)
def test_no_known_phone_no_door(door): N.Keys(door.dir).forget(); door.up=True; assert wait(lambda: not door.open()); door.up=False; time.sleep(.3); assert not door.open()
def test_a_failed_start_opens_it_again(door):
    def bad(): door.starts+=1; raise OSError("no")
    door.d.start=bad; c=Client(door.d,door.hello); c.until("ok"); c.send({"t":"wake"}); assert gone(c) and wait(lambda: door.starts==1) and wait(door.open)
def test_the_real_side_takes_over_the_same_port(door,keys):
    """With a phone still connected, the way it happens every time."""
    port=door.d.port; door.d.want_port=port; c=Client(door.d,door.hello); c.until("ok"); c.send({"t":"wake"}); assert wait(lambda: not door.open()); a=Agent(); a.byes=0
    def bye(): a.byes+=1
    a.bye=bye; p=R.Phone(dict(phone_port=port),a,types.SimpleNamespace(),types.SimpleNamespace(held=False),a.ui,R.Keys(keys),"127.0.0.1",lambda: None); p.start()
    try: c=Client(p,door.hello); ok=c.until("ok"); assert "dormant" not in ok; c.send({"t":"dormant"}); assert wait(lambda: a.byes==1)
    finally: p.stop(); p.ear.stopping=True
    time.sleep(.3); door.child.code=0; assert wait(door.open) and door.d.port==port
def test_small_and_alone():
    """Nothing heavy may creep in, and a second one leaves."""
    r=subprocess.run([sys.executable,"-c","import sys,glide.dormant; print([m for m in ('numpy','PySide6','comtypes','faster_whisper','PIL') if m in sys.modules])"],capture_output=True,text=True,cwd=N.ROOT); assert r.stdout.strip()=="[]",r.stderr
def test_mutex():
    n=f"Local\\GlideTest{time.time()}"; assert not N.held(n); h=N.k32.CreateMutexW(None,False,n); assert N.held(n); N.k32.CloseHandle(h); assert not N.held(n)
