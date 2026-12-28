"""The right person before sending. Everything here is an example."""
import pytest
from glide import chats as C, brain as B
from tests.test_agent import rig, idle
@pytest.mark.parametrize("said,who",[("תרשום לאסף, אתה ממש מצחיק.","אסף"),("עכשיו תענה לאסף ותשלח לו, תגיד לו שיבוא","אסף"),("תשלח הודעה לאלון שאני מאחר","אלון"),("תשלח את זה לאורי","אורי"),("תגיד לו שתגיד לאמא","" ),("שלח לו","" ),("תשלח את ההודעה",""),("תרשום לי פתק",""),("פתח וואטסאפ ותרשום להסף היי","הסף"),
    ("tell Asaf I'm late","Asaf"),("send Omri a message that I'm here","Omri"),("send a message to dana","dana"),("send it",""),("tell him hi",""),("click the message box",""),("write hello world",""),("search for cheap flights",""),("message alon that it works","alon"),
    ("tell Asaf hi | no, to Alon","Alon"),("תשלח לאסף היי | לא, לאלון","אלון"),("תשלח לאסף היי | תוסיף נקודה","אסף"),("tell him to tell Asaf",""),("תשלח לקבוצה היי",""),("תשלח היי לאסף","אסף"),("תשלח הודעה קצרה לאמא","אמא"),("תשלח לו שאני הולך לים",""),("send this to my friend Asaf","Asaf"),("send a photo to Dana","Dana"),("reply to Asaf in the group","Asaf"),("tell him I will send it to Omri","")])
def test_recipient(said,who): assert (C.recipient(said) or "")==who
@pytest.mark.parametrize("a,b,ok",[("אסף","אסף",1),("הסף","אסף",1),("אסף","Assaf",1),("עמרי","עומרי 🎸",1),("עמרי","Omri",1),("אורי","Uri Cohen",1),("Asaf","לחסף (אסף)",1),("מיכל","Michal",1),("אלון","Alon",1),
    ("אסף","יוסף",0),("אסף","Yosef",0),("אסף","עמרי",0),("אורי","Nightowl",0),("Dana","Dan",0),("אלון","עלינו השמיים",0),("Asaf","",0),("אורי","Roy",0),("Dan","Dana",0),("דן","דנה",0),("עומר","עומרי",0),("עומר","Amir",0),("עומר","Omer",1),("אורי","ארי",0),("Asaf","Asaf, Omri",0),("Asaf","Asaf & Dana",0),("מור","מאור",0),("אילן","Alon",0),("איתי","Itay",1),("שרה","Sarah",1),("משה","Moshe",1),("נועה","Noa",1)])
def test_same(a,b,ok): assert C.same(a,b)==bool(ok)
@pytest.mark.parametrize("n,t",[("Message @Nightowl","Nightowl"),("Message עלינו השמיים","עלינו השמיים"),("Type a message to אסף (אסף)","אסף (אסף)"),("Type a message",""),("Message #general","general"),("Search or start a new chat",None),("הקלדת הודעה אל אסף","אסף"),("Messages",None),("",None)])
def test_box(n,t): assert C.box(n)==t
SEND=['type "hi"','key enter','done']
def chat(monkeypatch,focus=None,exe="whatsapp.root.exe"):
    from glide import desktop as D
    f={"hwnd":1,"title":"WhatsApp","exe":exe,"pid":999}; monkeypatch.setattr(D,"foreground",lambda: dict(f)); monkeypatch.setattr(D,"window_at",lambda x,y: dict(f)); monkeypatch.setattr(D,"focused",lambda: {"name":focus,"kind":"field","password":False} if focus else None)
def test_right_box_sends_at_once(rig,monkeypatch):
    a=rig({"tell Asaf":[SEND]}); chat(monkeypatch,"Type a message to אסף"); a.command("tell Asaf hi"); assert idle(a); assert a.h.log==[("type","hi"),("key","enter")] and len(a.seen)==1
def test_wrong_box_never_sends(rig,monkeypatch):
    a=rig({"tell Asaf":[SEND,['answer "no Asaf here"']]}); chat(monkeypatch,"Message @Omri","discord.exe"); a.command("tell Asaf hi"); assert idle(a); assert a.h.log==[] and "Omri" in a.seen[1]
def test_unreadable_box_needs_the_title(rig,monkeypatch):
    a=rig({"tell Asaf":[SEND,['chat "Assaf"']+SEND]}); chat(monkeypatch); a.command("tell Asaf hi"); assert idle(a); assert a.h.log==[("type","hi"),("key","enter")] and 'chat "' in a.seen[1]
    a=rig({"tell Asaf":[['chat "Omri"']+SEND,['answer "cannot find Asaf"']]}); a.command("tell Asaf hi"); assert idle(a); assert a.h.log==[]
def test_nickname_is_confirmed_once(rig,monkeypatch):
    a=rig({"tell Uri":[SEND,['chat "Nightowl"']+SEND]}); chat(monkeypatch,"Message @Nightowl","discord.exe"); a.command("tell Uri hi"); assert idle(a); assert a.h.log==[("type","hi"),("key","enter")] and len(a.seen)==2
    a.kept=None; a.command("tell Uri hi"); assert idle(a); assert len(a.h.log)==4 and len(a.seen)==3
def test_a_title_said_before_opening_the_chat_does_not_count(rig,monkeypatch):
    a=rig({"tell Asaf":[['chat "Asaf"','click 100 200 "chat with Asaf"']+SEND,['chat "Asaf"']+SEND]}); chat(monkeypatch); a.command("tell Asaf hi"); assert idle(a)
    assert a.h.log==[("click",100,200),("type","hi"),("key","enter")] and len(a.seen)==2
def test_looking_someone_up_is_free(rig,monkeypatch):
    a=rig({"tell Asaf":[['click 100 60 "search box"','type "Asaf"','key enter'],['chat "Asaf"']+SEND]}); chat(monkeypatch); a.command("tell Asaf hi"); assert idle(a)
    assert a.h.log==[("click",100,60),("type","Asaf"),("key","enter"),("type","hi"),("key","enter")] and len(a.seen)==2
def test_no_name_no_check(rig,monkeypatch):
    a=rig({"send":[['key enter','done']]}); chat(monkeypatch,"Message @Omri"); a.command("send it"); assert idle(a); assert a.h.log==[("key","enter")] and len(a.seen)==1
def test_other_programs_are_left_alone(rig):
    a=rig({"write to Asaf":[SEND]}); a.command("write to Asaf in this letter that hi"); assert idle(a); assert a.h.log==[("type","hi"),("key","enter")]
def test_draft_is_not_sent_in_another_chat(rig,monkeypatch):
    a=rig({"write to Asaf":[['type "hi"','done']],"\"send it\"":[["key enter","done"],['answer "other chat"']]}); chat(monkeypatch,"Message @Asaf","discord.exe"); a.command("write to Asaf hi"); assert idle(a)
    chat(monkeypatch,"Message @Omri","discord.exe"); a.kept=None; a.command("send it"); assert idle(a); assert a.h.log==[("type","hi")]
def test_press_enter_without_claude_looks_too(rig,monkeypatch):
    a=rig({"write to Asaf":[['type "hi"','done']],"\"press enter\"":[['answer "other chat"']]}); chat(monkeypatch,"Message @Asaf","discord.exe"); a.command("write to Asaf hi"); assert idle(a); assert a.draft
    chat(monkeypatch,"Message @Omri","discord.exe"); a.kept=None; a._shortcut("press enter","enter"); assert idle(a); assert ("key","enter") not in a.h.log
    chat(monkeypatch,"Message @Asaf","discord.exe"); a._shortcut("press enter","enter"); assert idle(a); assert ("key","enter") in a.h.log and a.draft is None
def test_going_to_another_chat_forgets_the_title(rig,monkeypatch):
    a=rig({"tell Asaf":[['chat "Asaf"','key alt+down']+SEND,['answer "stop"']]}); chat(monkeypatch); a.command("tell Asaf hi"); assert idle(a); assert a.h.log==[("key","alt+down")]
def test_a_page_called_research_is_not_a_search_box(rig,monkeypatch):
    from glide import desktop as D
    a=rig({"tell Asaf":[SEND,['answer "stop"']]}); chat(monkeypatch); monkeypatch.setattr(D,"focused",lambda: {"name":"Search results","kind":"document","password":False}); a.command("tell Asaf hi"); assert idle(a); assert a.h.log==[]
def test_send_button_counts_as_sending(rig,monkeypatch):
    a=rig({"tell Asaf":[['click 300 300 "Send"'],['answer "stop"']]}); chat(monkeypatch,"Message @Omri","discord.exe"); a.command("tell Asaf hi"); assert idle(a); assert a.h.log==[]
def test_parse(): assert B.parse('chat "אסף"')=={"do":"chat","text":"אסף"}
