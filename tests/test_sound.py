"""What the PC plays, on its way to the phone. No real sound is captured here."""
import re, shutil, subprocess, threading, time
from pathlib import Path
import av, numpy as np, pytest
from glide import sound as S
ROOT=Path(__file__).resolve().parent.parent; APP=ROOT/"phone/app/src/main/java/com/glide/phone"
def tone(secs,hz=440,loud=9000): t=np.arange(int(48000*secs))/48000; return np.repeat((np.sin(t*2*np.pi*hz)*loud).astype("<i2"),2).tobytes()
class Tape:
    def __init__(s,*parts): s.parts=list(parts); s.shut=False
    def read(s): return s.parts.pop(0) if s.parts else b""
    def close(s): s.shut=True
def head():
    """The settings that the app gives to the phone's decoder."""
    m=re.search(r"HEAD = \{(.*?)\}",(APP/"Sound.java").read_text("utf-8")); return bytes(ord(x[1]) if x[0]=="'" else int(x.replace("(byte)","").strip(),0) for x in (y.strip() for y in m[1].split(",")))
def test_the_phone_can_unpack_it():
    o=S.Opus(); assert head()==bytes(o.c.extradata)[:19]
    pcm=tone(1); n=S.FRAME*4; ps=[p for i in range(0,len(pcm),n) for p in o(pcm[i:i+n])]; assert 48<=len(ps)<=50 and sum(map(len,ps))<len(pcm)/8
    d=av.CodecContext.create("libopus","r"); d.sample_rate=48000; d.layout="stereo"; d.extradata=head(); d.open(); out=[f.to_ndarray() for p in ps for f in d.decode(av.Packet(p))]; assert all(f.shape[-1] in (960,1920,648,1296) for f in out)
    a=np.concatenate([f.reshape(-1,2)[:,0] if f.shape[0]==1 else f[0] for f in out]).astype(float); w=np.abs(np.fft.rfft(a[4800:43200])); assert abs(w.argmax()*48000/38400-440)<3
def test_silence_costs_nothing():
    got=[]; st=S.Stream(got.append,None,True); quiet=bytes(S.FRAME*4*20); t=Tape(quiet,tone(.1),quiet); old=S.LINGER; S.LINGER=.15
    try: th=threading.Thread(target=st.pump,args=(t,)); th.start(); time.sleep(.1); assert len(got)==25; t.parts.append(bytes(S.FRAME*4)); time.sleep(.15); t.parts.append(bytes(S.FRAME*4*3)); time.sleep(.1); assert got[-1]==b"" and got.count(b"")==1; n=len(got); t.parts.append(quiet); time.sleep(.05); assert len(got)==n; t.parts.append(tone(.02)); time.sleep(.05); assert len(got)==n+1
    finally: S.LINGER=old; st.stop(); th.join(2)
def test_tries_again(monkeypatch):
    monkeypatch.setattr(S.Stream,"WAIT",.01); n=[]; bad=[]; got=[]
    def source():
        n.append(1)
        if len(n)<3: raise OSError("the sound service is starting")
        return Tape(tone(.1))
    st=S.Stream(got.append,bad.append,True,source); st.start(); time.sleep(.3); st.stop(); st.join(2); assert len(n)==3 and not bad and len(got)==5
    def never(): raise OSError("no")
    st=S.Stream(got.append,bad.append,True,never); st.start(); st.join(2); assert len(bad)==1 and not st.is_alive()
def test_the_phones_pace(tmp_path):
    if not shutil.which("javac"): pytest.skip("no Java here")
    r=subprocess.run(["javac","-encoding","UTF-8","-d",str(tmp_path),str(APP/"Pace.java"),str(ROOT/"phone/test/PaceTest.java")],capture_output=True,text=True); assert not r.returncode,r.stderr
    r=subprocess.run(["java","-cp",str(tmp_path),"com.glide.phone.PaceTest"],capture_output=True,text=True,timeout=60); assert not r.returncode,r.stdout+r.stderr
