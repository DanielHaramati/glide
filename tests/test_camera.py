"""Taking pictures must not make the mouse pointer flicker (CAPTUREBLT does, once for every picture)."""
import inspect, re
from pathlib import Path
from glide import desktop as D
def test_the_flag_is_left_out(monkeypatch):
    import mss.windows.gdi as gdi
    monkeypatch.setattr(gdi,"CAPTUREBLT",0x40000000); assert "SRCCOPY | CAPTUREBLT)" in inspect.getsource(gdi)          # else a new mss does it another way: look again
    with D.camera() as m: assert gdi.CAPTUREBLT==0 and m.grab({"left":0,"top":0,"width":32,"height":16}).size==(32,16)
def test_everything_uses_it():
    for f in Path(D.__file__).parent.glob("*.py"): assert len(re.findall(r"\bmss\.MSS\(",f.read_text("utf-8")))==(f.name=="desktop.py"),f.name
