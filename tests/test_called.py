"""Its name anywhere in what was said, and app opening through the real event bus. The sentences are made up, in the way people really talk."""
import time, pytest
from test_agent import rig, idle, wait          # noqa: F401 (rig is a fixture)
from glide import config, intent as I, log
AL = config.load()["name_aliases"]
@pytest.mark.parametrize("s,cmd",[
    ("וואו, תראה, היא פתחה שיתוף מסך! קלוד, תוריד את השיתוף מסך!","תוריד את השיתוף מסך!"),
    ("אוקיי, בסדר. קלוד, כנס לדיסקורד.","כנס לדיסקורד."),
    ("בינתיים הכול עובד מצוין. קלוד, תעשה, שים מיוט למי שאיתי בשיחה, למי שבצד ימין.","תעשה, שים מיוט למי שאיתי בשיחה, למי שבצד ימין."),
    ("זה עובד ממש טוב. קלוד, תרשום לי שאני מגיע בשמונה","תרשום לי שאני מגיע בשמונה"),
    ("לא, לא, לא. קלוד, קלוד, לא הראתה לו את המיוט. תוריד לו את המיוט.","לא הראתה לו את המיוט. תוריד לו את המיוט."),
    ("היי קלוד, קלוד צא מהמשחק הזה, קלוד צא מהמשחק","צא מהמשחק הזה, קלוד צא מהמשחק"),
    ("היא בחרה כחול. אוקיי, נראה לי שהיא התכוונה לירוק. סגור את מה שפתחת, סגור את מה שפתחת. קלוד.","סגור את מה שפתחת, סגור את מה שפתחת."),
    ("תראה היא עשתה שיתוף מסך קלוד תוריד את זה","תוריד את זה"), ("קלודס תפתח את הדיסקורד","תפתח את הדיסקורד"), ("מה השעה, קלוד?","מה השעה"), ("אוי לא. קלוד,",""), ("קלוד",""),
    ("wow, look at that! Claude, close it","close it"), ("open WhatsApp. Claude, write hello","open WhatsApp. write hello"),
    ("אז בניתי משהו שכאילו עובד עם קלוד. כאילו, קודם כל תראה איזה צבעים יפים",None),
    ("אני עוד לא החלטתי, אני עוד לא החלטתי אם לשאול את השכן או את הקלוד, חבר.",None), ("I asked Claude about it",None), ("it works with Claude. Look",None), ("למה היא נכנסה ליוטיוב? אני לא מבין אותה, חבר.",None)])
def test_called(s,cmd): assert I.called(s,AL)==cmd
@pytest.mark.parametrize("s,yes",[("לא, תעשה מסך מלא על השיתוף מסך",1),("לא תיכנס לצ'אט עם הסף, מיד.",1),("כאילו תחזור לרובלוקס",1),("תגיד לאסף שאני בא",1),("no, make it bigger",1),
    ("למה היא נכנסה ליוטיוב? אני לא מבין אותה, חבר.",0),("אתה לא רואה שהידיים שלי למעלה",0),("מה זאת אומרת?",0),("אוקיי לפחות החלק הזה מצליח",0),("איזה יופי חבר",0),("תשים לב",0),("זה בסדר",0),("it goes on and on",0)])
def test_asks(s,yes): assert I.asks(s)==bool(yes)
def test_name_only(rig):
    a=rig({"שיתוף":[["key esc"],["done"]],"מסך מלא":[["key f"],["done"]],"menu":[["key f1"],["done"]]}); a.listen("name")
    a.heard(1,"למה הוא עושה שיתוף מסך?"); time.sleep(.1); assert not a.seen
    a.heard(2,"וואו, תראה, היא פתחה שיתוף מסך! קלוד, תוריד את השיתוף מסך!"); assert wait(lambda: a.seen) and idle(a) and "וואו" not in a.seen[0] and a.h.log==[("key","esc")]
    n=len(a.seen); a.heard(3,"למה היא נכנסה ליוטיוב? אני לא מבין אותה"); time.sleep(.1); assert len(a.seen)==n          # right after an action, but said to a friend
    a.heard(4,"לא, תעשה מסך מלא"); assert wait(lambda: ("key","f") in a.h.log) and idle(a)
    a.last=-99; a.follow=0; n=len(a.seen); a.heard(5,"תעשה מסך מלא"); time.sleep(.1); assert len(a.seen)==n
    a.heard(6,"קלוד"); a.heard(7,"the menu thing"); assert wait(lambda: ("key","f1") in a.h.log) and idle(a)        # name, a breath, then the request
def test_nothing_starts_on_what_came_before_the_name(rig):
    a=rig({"":[["done"]]}); a.listen("name"); s="I went to the shop, and it was closed, and"
    a.heard_partial(1,s); a.heard_partial(1,s+" then. Claude, open"); time.sleep(.1); assert not a.tasks and not a.seen
    a.heard(1,s+" then. Claude, press the button"); assert wait(lambda: a.seen) and idle(a) and "shop" not in a.seen[0]
def test_called_by_name_is_never_met_with_silence(rig):
    a=rig({"סימיוט":[["done"],["key ctrl+shift+m"],["done"]],"תודה":[["done"],["done"]]}); a.listen("name"); a.heard(1,"קלוד סימיוט"); assert wait(lambda: a.h.log==[("key","ctrl+shift+m")]) and idle(a) and "misheard" in a.seen[1]
    n=len(a.seen); a.heard(2,"תודה קלוד, תודה"); a.heard(3,"קלוד תודה"); assert wait(lambda: len(a.seen)>n+1) and idle(a) and len(a.seen)==n+2           # asked once more, then left alone
    a.listen("all"); n=len(a.seen); a.heard(4,"תודה רבה"); assert wait(lambda: len(a.seen)>n) and idle(a); assert len(a.seen)==n+1
def test_open_goes_through_the_real_bus(rig):
    """A stand-in for the bus once hid that every 'open Spotify' crashed."""
    from PySide6.QtCore import QCoreApplication; from PySide6.QtWidgets import QApplication; from glide.overlay import Bus; QApplication.instance() or QApplication([])
    a=rig({}); a.listen("name"); got=[]; bus=Bus(); bus.to=lambda n,k: got.append((n,k)); a.ui=bus; a.heard(1,"טוב אחי. קלוד, פתח את Spotify"); assert wait(lambda: a.opened==["Spotify"])
    assert wait(lambda: QCoreApplication.processEvents() or any(n=="done" for n,_ in got)) and ("acting",{"text":"open Spotify","kind":"open","name":"Spotify"}) in got
def test_mistakes_are_written_down(monkeypatch):
    got=[]; monkeypatch.setattr(log,"tap",got.append)
    try: {}["x"]
    except KeyError as e: log.oops(e)
    assert got[0][0]=="BUG:" and "KeyError" in got[0] and "test_called.py" in got[0][-1]
def test_part_of_a_name_finds_the_app():
    a=I.Apps([("OBSX Studio","o"),("Roblox Player","p"),("Roblox Studio","s"),("Uninstall Roblox","u"),("Notepad","n")]); assert a.find("obsx")[1]=="OBSX Studio" and a.find("רובלוקס")[1]=="Roblox Player" and a.find("Roblox Studio")[1]=="Roblox Studio" and a.find("note") is None
@pytest.mark.parametrize("s,out",[("קלוד סימיוט לדנה","קלוד שים מיוט לדנה"),("קלוד סימיות","קלוד שים מיוט"),("קלוד, שים יוט לאסף מיד!","קלוד, שים מיוט לאסף מיד!"),("תוריד לו את המיוט","תוריד לו את המיוט"),("שים מיוט","שים מיוט"),("יש מיומנות","יש מיומנות")])
def test_mute_is_mended(s,out):
    from glide.speech import mend; assert mend(s)==out
