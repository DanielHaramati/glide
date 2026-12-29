"""The iPhone's entrance: pages, WebSocket and who may come in. Only on 127.0.0.1; no real mouse, screen or microphone."""
import base64, json, os, shutil, socket, struct, subprocess, time
from pathlib import Path
import pytest
from glide import remote as R, web as W
from test_remote import wait, keys, home, sound     # noqa: F401
from test_dormant import door, quiet     # noqa: F401
ROOT=Path(__file__).resolve().parent.parent
def get(port,path="/",host=None,extra="",how="GET"):
    s=socket.create_connection(("127.0.0.1",port),5); s.sendall(f"{how} {path} HTTP/1.1\r\nHost: {host or f'localhost:{port}'}\r\n{extra}\r\n".encode()); b=b""
    while x:=s.recv(65536): b+=x
    h,_,body=b.partition(b"\r\n\r\n"); return int(h.split()[1]),h.decode(),body
class Phone:
    def __init__(s,port,first=None,host="pc.tail1234.ts.net",origin=None):
        s.host=host; s.b=b""; s.s=socket.create_connection(("127.0.0.1",port),5); s.s.settimeout(5)
        s.s.sendall(f"GET /link HTTP/1.1\r\nHost: {host}\r\nOrigin: {origin or 'https://'+host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n".encode()); h=b""
        while not h.endswith(b"\r\n\r\n"):
            x=s.s.recv(1)
            if not x: raise EOFError
            h+=x
        s.head=h.decode(); first and s.send(first)
    def frame(s,d,op=2,fin=128):
        m=os.urandom(4); n=len(d); s.s.sendall(bytes([fin|op])+(bytes([128|n]) if n<126 else struct.pack(">BH",254,n) if n<65536 else struct.pack(">BQ",255,n))+m+bytes(c^m[i%4] for i,c in enumerate(d)))
    def send(s,m,kind="J"): s.frame(kind.encode()+(m if isinstance(m,bytes) else json.dumps(m).encode()))
    def n(s,k):
        while len(s.b)<k:
            x=s.s.recv(65536)
            if not x: raise EOFError
            s.b+=x
        a,s.b=s.b[:k],s.b[k:]; return a
    def raw(s):
        a,l=s.n(2); l=struct.unpack(">H",s.n(2))[0] if l==126 else struct.unpack(">Q",s.n(8))[0] if l==127 else l; return a&15,s.n(l)
    def read(s):
        op,b=s.raw()
        if op==8: raise EOFError
        return chr(b[0]),b[1:]
    def until(s,t,secs=5):
        e=time.time()+secs
        while time.time()<e:
            k,b=s.read()
            if k=="J" and (m:=json.loads(b))["t"]==t: return m
        raise AssertionError("no "+t)
def join(p): i,t=p.keys.add("iPhone"); c=Phone(p.web_port,{"t":"hello","id":i,"token":t}); c.ok=c.until("ok"); return c

def test_pages(home):
    p=home.web_port
    for f,(name,kind) in W.FILES.items():
        code,h,b=get(p,f); assert code==200 and kind in h and b==(ROOT/"phone/web"/name).read_bytes() and "script-src 'self'" in h
    assert {f.name for f in (ROOT/"phone/web").iterdir()}=={n for n,_ in W.FILES.values()}
    assert get(p,"/",how="HEAD")[2]==b"" and all(get(p,x)[0]==404 for x in ("/../settings.json","/phone-keys/phones.json","/%2e%2e/README.md","/x")) and get(p,"/",how="POST")[0]==404
def test_only_through_the_right_door(home):
    p=home.web_port; assert get(p,host="evil.example")[0]==403 and get(p,host="ts.net.evil.example")[0]==403 and get(p,extra="Tailscale-Funnel-Request: ?1\r\n")[0]==403 and get(p,host="pc.tail1234.ts.net")[0]==200
    assert "403" in Phone(p,origin="https://evil.example").head and "403" in Phone(p,origin="https://other.tail1234.ts.net").head and "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=" in Phone(p).head
def test_pairing(home):
    code=home.new_code().replace("-",""); n="ab"*16; o="https://pc.tail1234.ts.net"; m=lambda key: {"t":"pair","name":"iPhone","nonce":n,"proof":R.proof(code,"phone",key,n)}
    assert Phone(home.web_port,m("https://evil.example")).until("no")["why"]=="code" and Phone(home.web_port,m(home.keys.fp)).until("no")
    c=Phone(home.web_port,m(o)); a=c.until("paired"); assert a["proof"]==R.proof(code,"pc",o,n) and c.until("ok") and Phone(home.web_port,m(o)).until("no")          # a code works once
    assert Phone(home.web_port,{"t":"hello","id":a["id"],"token":a["token"]}).until("ok") and Phone(home.web_port,{"t":"hello","id":a["id"],"token":"x"}).until("no")["why"]=="unknown"
def test_picture_touch_and_talk(home):
    c=join(home); c.send({"t":"view","on":True,"w":1200}); k,b=c.read()
    while k!="V": k,b=c.read()
    assert b[12:14]==b"\xff\xd8"
    c.send({"t":"click","x":3,"y":4,"b":"right"}); assert wait(lambda: any(len(x)==3 and x[1][1]==8 for x in home.out))
    c.frame(b'J{"t":"ty',2,0); c.frame(b"hi",9); c.frame(b'pe","text":"q"}',0); assert wait(lambda: any(e[0]==1 and e[2]==ord("q") for x in home.out for e in x))          # in two pieces, with a ping between
    c.send({"t":"talk","on":True,"held":True}); assert wait(lambda: home.desk.held); sound(c); c.send({"t":"talk","on":False}); assert wait(lambda: ("heard","open the window") in home.agent.did)
    c.send({"t":"down","x":5,"y":5}); assert wait(lambda: home.now.touch.down); t=home.now.touch; c.s.close(); assert wait(lambda: not home.now and not t.down)
def test_choosing_a_language(home):
    c=join(home); assert c.ok["lang"]=="auto"
    c.send({"t":"lang","v":"xx"}); c.send({"t":"lang"}); c.send({"t":"lang","v":"he"}); assert wait(lambda: ("language",{"to":"he"}) in home.agent.did) and home.cfg["language"]=="he" and sum(x[0]=="language" for x in home.agent.did)==1
    home.tell({"t":"lang","v":"en"}); assert c.until("lang")["v"]=="en"; assert join(home).ok["lang"]=="he"
def test_nonsense(home):
    c=join(home); c.frame(b"x"*70000)
    with pytest.raises((EOFError,OSError)):
        while True: c.read()
    c=Phone(home.web_port); c.s.sendall(b"\x82\x02hi")          # not masked: no browser does that
    with pytest.raises((EOFError,OSError)): c.read()
    assert wait(lambda: not home.now) and not home.out and {x[0] for x in home.agent.did}=={"phone"}
def test_wakes_it(door):
    c=Phone(door.d.web.port,door.hello); assert c.until("ok")["dormant"] and get(door.d.web.port)[0]==200; c.send({"t":"wake"}); assert c.until("waking") and wait(lambda: door.starts==1) and wait(lambda: door.d.web is None)
def test_fingers():
    if not shutil.which("node"): pytest.skip("no Node here")
    r=subprocess.run(["node","--input-type=module","-e","import('"+(ROOT/"phone/test/gestures.mjs").as_uri()+"')"],capture_output=True,text=True,timeout=20); assert not r.returncode,r.stderr
