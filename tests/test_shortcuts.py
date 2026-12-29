"""Saved voice shortcuts. The ones here are made up for the tests: none come with Glide."""
import threading, time, pytest
from glide import agent as AG, desktop as D
from glide.config import DEFAULTS
from glide.shortcuts import Shortcuts
from test_agent import rig, wait, idle
WORK={"name":"Work","say":["Start work mode!","תפעיל מצב עבודה"],"steps":[{"open":"Spotify"},{"open":"Notepad"}]}
@pytest.fixture
def make(rig,monkeypatch):
    def go(saved,script={},**k):
        monkeypatch.setitem(DEFAULTS,"voice_shortcuts",saved); mode=k.pop("mode","all"); a=rig(script,**k); a.cfg["listen_mode"]=mode; return a
    return go
def test_none_built_in(): assert DEFAULTS["voice_shortcuts"]==[] and not Shortcuts([]).by and not Shortcuts([]).begins("open") and not Shortcuts([]).find("")
def test_matches_whole_sentence_only():
    s=Shortcuts([WORK]); assert not s.problems
    for t in ("start work mode","Please start work mode now.","תפעיל מצב עבודה בבקשה"): assert s.find(t)["name"]=="Work"
    for t in ("start work mode and play music","work mode","do not start work mode",""): assert not s.find(t)
    assert s.begins("start work") and not s.begins("start wo") and not s.begins("start work mode and")
@pytest.mark.parametrize("bad",["x",{},{"name":"A"},{"name":"A","say":[],"steps":[{"open":"x"}]},{"name":"A","say":"go","steps":[{"open":"x"}]},{"name":"A","say":["stop"],"steps":[{"open":"x"}]},{"name":"A","say":["please stop everything"],"steps":[{"open":"x"}]},{"name":"A","say":["go to sleep"],"steps":[{"open":"x"}]},
    {"name":"A","say":["start work mode"],"steps":[{"open":"x"}]},{"name":"A","say":["go"],"steps":[]},{"name":"A","say":["go"],"steps":[{"fly":"x"}]},{"name":"A","say":["go"],"steps":[{"open":""}]}])
def test_bad_one_is_skipped_and_named(bad): s=Shortcuts([WORK,bad]); assert len(s.problems)==1 and "shortcut 2" in s.problems[0] and set(s.by)=={"start work mode","תפעיל מצב עבודה"}
def test_not_a_list(): assert Shortcuts({"a":1}).problems and not Shortcuts(None).by
def test_runs_all_steps_without_claude(make):
    a=make([WORK],auto=False); a.heard(1,"Start work mode."); assert wait(lambda: a.recent)
    assert a.opened==["Spotify","Notepad"] and not a.seen and ("done","") in a.ev and not a.halts and "Notepad" in a.recent[-1][2]
def test_name_only_needs_the_name(make):
    a=make([WORK],mode="name"); a.heard(1,"start work mode"); time.sleep(.1); assert not a.opened and not a.quick("start work mode")
    assert a.quick("Claude, start work mode"); a.heard(2,"Claude, start work mode"); assert wait(lambda: len(a.opened)==2)
def test_smart_needs_no_judge(make):
    a=make([WORK],judge=lambda t,c: False,mode="smart"); a.heard(1,"start work mode"); assert wait(lambda: len(a.opened)==2)
def test_other_language(make):
    a=make([WORK]); a.other(1,"תפעיל מצב עבודה"); a.heard(1,"tough ill mats of avoda"); assert wait(lambda: len(a.opened)==2) and not a.seen
def test_nothing_starts_on_half_of_it(make):
    a=make([dict(WORK,say=["open spotify and then notepad today"])])
    for p in ("open Spotify and","open Spotify and then","open Spotify and then notepad","open Spotify and then notepad today"): a.heard_partial(1,p); a.heard_partial(1,p,True)
    time.sleep(.1); assert not a.opened and not a.tasks; a.heard(1,"open Spotify and then notepad today"); assert wait(lambda: len(a.opened)==2) and not a.seen
def test_longer_one_gets_its_time(make):
    a=make([WORK,{"name":"B","say":["start work mode two"],"steps":[{"open":"Notepad"}]},{"name":"C","say":["stop music"],"steps":[{"open":"Notepad"}]}])
    assert not a.quick("start work mode") and a.quick("start work mode two") and a.quick("stop")
def test_more_words_go_to_claude(make):
    a=make([WORK],{"work":[['done "ok"']]}); a.heard(1,"start work mode but only the music"); assert idle(a) and a.seen and not a.opened
def test_missing_app_does_not_hold_up_the_rest(make):
    a=make([dict(WORK,steps=[{"open":"Zzyzx"},{"open":"Notepad"}])]); a.command("start work mode"); assert wait(lambda: a.recent)
    assert a.opened==["Notepad"] and any(n=="error" and "Work: could not open Zzyzx" in t for n,t in a.ev) and ("done","") not in a.ev
def test_web_address(make,monkeypatch):
    a=make([dict(WORK,steps=[{"open":"https://example.com/a"}])]); got=[]; monkeypatch.setattr(D,"launch",got.append); a.command("start work mode"); assert wait(lambda: got==[("site","https://example.com/a","https://example.com/a")])
def test_stop_ends_it_between_steps(make):
    a=make([WORK],mode="name"); a.command("start work mode"); assert wait(lambda: a.opened==["Spotify"]); a.heard(2,"Stop."); assert wait(lambda: a.recent); time.sleep(.4)
    assert a.opened==["Spotify"] and not a.halts and any(n=="stopped" for n,_ in a.ev) and ("done","") not in a.ev
def test_problem_is_told_at_the_start(make): assert any(n=="error" and "it has no steps" in t for n,t in make([dict(WORK,steps=[])]).ev)
