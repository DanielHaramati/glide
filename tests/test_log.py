"""Logs are kept: every start puts the last one away, old ones go, and each task leaves one line."""
import json, os, time, pytest
from glide import log as L, config, agent as AG, brain as B
from tests.test_agent import rig, idle
@pytest.fixture
def home(monkeypatch,tmp_path):
    import sys,threading
    monkeypatch.setattr(config,"ROOT",tmp_path); monkeypatch.setattr(L,"on",False); monkeypatch.setattr(L,"_file",None); monkeypatch.setattr(threading,"excepthook",threading.excepthook); monkeypatch.setattr(sys,"excepthook",sys.excepthook)
    yield tmp_path
    if L._file: L._file.close()
def test_last_log_is_kept(home):
    (home/"glide.log").write_text("one","utf-8"); L.start(); L.log("two"); L._file.close(); L.start(); L.log("three")
    assert sorted(f.read_text("utf-8")[-4:].strip() for f in (home/"logs").glob("*.log"))==["one","two"] and "three" in (home/"glide.log").read_text("utf-8")
def test_old_ones_go_and_other_files_stay(home):
    d=home/"logs"; d.mkdir(); past=time.time()-40*86400
    for n in ("glide-20200101-000000.log","notes.log","glide-20991231-000000.log"): (d/n).write_text("x")
    for n in ("glide-20200101-000000.log","notes.log"): os.utime(d/n,(past,past))
    (d/"tasks.jsonl").write_text('{"when": "2020-01-01 00:00:00", "said": "old"}\n{"when": "2099-01-01 00:00:00", "said": "new"}\n'); L.start(30)
    assert sorted(f.name for f in d.iterdir())==["glide-20991231-000000.log","notes.log","tasks.jsonl"]; assert "old" not in (d/"tasks.jsonl").read_text() and "new" in (d/"tasks.jsonl").read_text()
def test_full_file_moves_on(home,monkeypatch):
    monkeypatch.setattr(L,"MAX",50); L.start(); [L.log("line",i) for i in range(20)]
    assert "line 19" in (home/"glide.log").read_text("utf-8") and len("".join(f.read_text("utf-8") for f in (home/"logs").glob("*.log")).splitlines())+len((home/"glide.log").read_text("utf-8").splitlines())==20
def test_each_task_leaves_a_line(home,rig):
    L.start(); a=rig({"כתוב":[['type "x"'],['done']]}); a.command("כתוב x"); assert idle(a); r=[json.loads(l) for l in (home/"logs"/"tasks.jsonl").read_text("utf-8").splitlines()]
    assert len(r)==1 and r[0]["said"]=="כתוב x" and r[0]["end"]=="done" and r[0]["steps"]==["type “x”"] and r[0]["model"]==config.DEFAULTS["model"]
def test_who_does_what(monkeypatch):
    seen=[]; monkeypatch.setattr(B,"Brain",lambda cfg,*a: seen.append(cfg["model"]) or type("X",(),{"prime":lambda s,*a: s})()); j=B.Judge.__new__(B.Judge); j.cfg,j.on_usage=dict(config.DEFAULTS),None; j._make()
    assert seen==["claude-haiku-5-5"] and config.DEFAULTS["model"]=="claude-sonnet-5-6" and config.DEFAULTS["effort"]=="low"
