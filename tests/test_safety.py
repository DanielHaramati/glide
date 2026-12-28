import pytest
from glide.safety import *
from glide.brain import parse
W=lambda exe="notepad.exe",title="Untitled": {"exe":exe,"title":title,"hwnd":1,"pid":2}
EL=lambda n="",k="button",p=False: {"name":n,"kind":k,"password":p}
C=lambda l="": {"do":"click","x":1,"y":1,"label":l}
K=lambda k: {"do":"key","key":k}
def test_click():
    for l in ("File","Send","שלח","Sign in","Post","Log out","Reply","Save"): assert check(C("ok"),W(),EL(l)) is None, l
    for l in ("Buy now","Place order","Pay $20","Delete forever","Empty Recycle Bin","Delete account","מחק לצמיתות"): assert check(C("ok"),W(),EL(l),said="delete it and buy it"), l
    assert check(C("Buy button"),W(),None) and check(C("Buyer name"),W(),EL("Buyer name")) is None
    for l,said in (("Delete","delete this"),("מחק","תמחק את זה"),("Install","install it"),("Don't save","אל תשמור")): assert check(C("ok"),W(),EL(l),said=said) is None and check(C("ok"),W(),EL(l),said="open it"), l
    with pytest.raises(Refused): check(C(""),W(),None)
    with pytest.raises(Refused): check(C("x"),W(),EL("x"),ours=True)
def test_keys_do_not_ask():
    for k in ("enter","ctrl+enter","alt+enter","alt+f4","alt+s","win+r","win+x","win+l","delete","ctrl+d","ctrl+v","f12","space","ctrl+shift+esc"):
        for w in (W(),W("discord.exe","general"),W("whatsapp.root.exe","WhatsApp"),W("chrome.exe","Gmail"),W("explorer.exe","Docs")): assert check(K(k),w) is None,(k,w)
    assert check(K("shift+delete"),W("explorer.exe")) and check(K("enter"),W("chrome.exe","Checkout - Shop"),None,EL("Zip","field"))
def test_terminals_ask_only_to_run():
    T=W("cmd.exe"); assert check(K("enter"),T) and check({"do":"type","text":"a\nb"},T) and check({"do":"type","text":"ls"},T) is None and check(C("x"),T,EL("x")) is None
    assert check(K("enter"),W("explorer.exe","Run"))
def test_type():
    T={"do":"type","text":"hi"}
    assert check(T,W(),None,EL("body","field")) is None
    with pytest.raises(Refused): check(T,W(),None,EL("Password","field",True))
def test_parse():
    e=[{"n":3,"x":5,"y":6,"name":"Go","kind":"button","password":False}]
    assert parse("click #3",e)["label"]=="Go"
    assert parse('click 10 20 "Search box"')=={"do":"click","x":10,"y":20,"label":"Search box"}
    assert parse(r'type "say \"hi\"\nok"')["text"]=='say "hi"\nok'
    assert parse("open https://x.com/a?b=c")["what"]=="https://x.com/a?b=c"
    assert parse("wait 99")["s"]==30
    for b in ("click #9","I will click","type hello"):
        with pytest.raises(ValueError): parse(b,e)
def test_password_and_forms():
    pw=EL("Password","field",True)
    with pytest.raises(Refused): check(K("ctrl+v"),W("chrome.exe","Bank"),None,pw)
    assert check(K("enter"),W("chrome.exe","Checkout - Shop"),None,EL("Zip","field"))

def test_literal_xy():
    assert parse('note X 150 90 "hi"')["x"]==150 and parse('click X=5, Y=6 "a"')["y"]==6 and parse('note 1 2 "z"')["text"]=="z"

def test_what_counts_as_asking_to_send():
    from glide.safety import ASKED_SEND as A
    for t in ("send it","tell Dana I'm late","open discord and message Tom hi","please reply that I'm coming","text mom I'm late","תשלח לדנה שאני מאחר","תגיד לדנה שלום","ותשלח את זה"): assert A.search(t), t
    for t in ("click the text box","what does this text say","open the message","tell me what this is","make the text bigger","read the answer","תגיד לי מה כתוב","find the post office"[:8],"write hello"): assert not A.search(t), t

def test_do_not_send_is_not_send():
    from glide.safety import asked_send as A
    for t in ("write hi to Dana but don't send it","type it, do not press send","draft a reply without sending it","תכתוב לדנה אבל אל תשלח"): assert not A(t), t
    assert A("send it to Dana") and A("תשלח לדנה")

