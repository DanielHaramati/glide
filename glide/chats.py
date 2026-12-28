"""Is the open chat the one of the person they named? Pure functions, no I/O.
A message to the wrong friend cannot be taken back, and nobody wants to be asked before every message, so the code looks instead."""
import re, unicodedata
from difflib import SequenceMatcher

class Check(str):
    """Something to look at before going on. Not a failure."""

APPS = {"whatsapp.exe", "whatsapp.root.exe", "discord.exe", "telegram.exe", "signal.exe", "slack.exe", "ms-teams.exe", "teams.exe", "messenger.exe"}
_site = re.compile(r"\b(?:whatsapp|discord|messenger|telegram|instagram|slack|microsoft teams)\b", re.I)
BROWSERS = {"chrome.exe", "opera.exe", "msedge.exe", "firefox.exe", "brave.exe", "vivaldi.exe"}
def is_chat(win): return win["exe"] in APPS or win["exe"] in BROWSERS and bool(_site.search(win["title"]))

SEARCH = re.compile(r"\b(?:search|find|look up|new chat|quick switcher|where would you like)\b|חיפוש|חפש|צ'אט חדש", re.I)
_box = re.compile(r"^(?:(?:type|write|send|enter)\s+(?:a\s+)?message|message|(?:הקלדת|הקלד|הקלידו|הקלידי|כתיבת|כתוב|כתבו|שליחת|שלח)\s+(?:את\s+)?ה?הודעה)(?:\s+(?:to|in|אל|ב))?(?:\s*[@#]\s*|\s+|$)(.*)$", re.I)
SEND = re.compile(r"^(?:(?:the )?send(?: message| now)?(?: button| icon| arrow)?|(?:כפתור )?שלח(?: הודעה)?|שליחה|שליחת הודעה)$", re.I)
ENTER = {"enter", "return", "ctrl+enter"}
EDITING = {"ctrl+a", "ctrl+c", "ctrl+x", "ctrl+v", "ctrl+z", "ctrl+y", "ctrl+end", "ctrl+home", "end", "home", "left", "right", "backspace", "ctrl+backspace", "delete", "shift+enter"}
FINDING = {"ctrl+k", "ctrl+f", "ctrl+n", "ctrl+t"}
def box(name):
    """Whose chat a message box belongs to, by its own name: 'Message @Asaf' -> 'Asaf'. '' when it does not say, None when it is no message box."""
    s = re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", name or "").strip(); m = _box.match(s)
    if not m: return None
    who = m[1].strip(" .…"); return "" if who.lower() in ("box", "field", "input", "here") else who

_he_verb = r"(?:^|[\s,.!?])ו?(?:ת|ל|אפשר ל)?(?:שלח|שלחי|גיד|גידי|רשום|רשמי|כתוב|כתבי|ענה|עני|שיב|שיבי|סמס|מסור|מסרי)"
_he_fill = r"(?:\s+(?:את|זה|הודעה|ההודעה|הודעת|וואטסאפ|בוואטסאפ|בדיסקורד|גם|עכשיו|רגע|בבקשה|כבר|שוב|שם|פה|מהר|מיד))*"
_he = re.compile(_he_verb + _he_fill + r"\s+ל([\u05d0-\u05ea'\"]{2,}|[A-Za-z]\w+)")
_he_verb_only = re.compile(_he_verb + r"(?=[\s,.!?]|$)")
_he_not = {"ו", "ה", "הם", "הן", "י", "נו", "ך", "כם", "כן", "זה", "זאת", "כולם", "קבוצה", "חבר", "חברה", "חברים", "שם", "פה", "כאן", "מעלה", "מטה", "מה", "פני", "אחר", "מישהו", "אף", "צ'אט", "צאט"}
_en = re.compile(r"\b(?:tell|ask|answer|reply(?:\s+to)?|respond\s+to|write\s+(?:back\s+)?to|message|text|send\s+(?:it|this|that|a\s+message|the\s+message)\s+to|send\s+to|send|write)\s+([^\W\d_][\w']+)", re.I)
_en_not = set("me him her them it us the a an this that these those my your his their our to in on at and or but if what when where why how who whether with about for from box field area message text back everyone everybody someone somebody anyone people yes no ok okay hello hi hey something anything nothing now please again later down up here there first one all claude glide code number is are was i you we they he she go new good".split())
_en_noun = re.compile(r"\b(?:the|a|an|this|that|my|his|her|last|first|new|type|copy)\s*$", re.I)
_send_x = re.compile(r"^(?:send|write|answer|message|text)$", re.I)
_he_far = re.compile(r"(?:^|[\s,.!?])ו?ת?(?:שלח|שלחי|עביר|עבירי|כתוב|רשום)((?:\s+(?!ש|ל)[^\s,.!?]+){1,4})\s+ל([\u05d0-\u05ea]{2,})(?=[\s,.!?]|$)")          # 'תשלח היי לאסף'
_en_far = re.compile(r"\b(?:send|write|forward)\s+(?:[^\s,.!?]+\s+){1,5}?to\s+(?:my\s+\w+\s+)?([A-Z][\w']+)")                # 'send a photo to my friend Asaf'
_only_to = re.compile(r"^(?:(?:no|not him|not her|sorry|לא|רגע|סליחה)[\s,.!]+)*(?:to\s+([^\W\d_][\w']+)|ל([\u05d0-\u05ea]{2,}))[\s.!]*$", re.I)
def _one(s):
    n = _near(s)
    if n: return n
    m = _he_far.search(s) or _en_far.search(s); n = m and m[m.lastindex]
    if m and re.search(r"\b(?:tell|ask|answer|message|text|reply)\b", s[:m.start()], re.I) or m and _he_verb_only.search(s[:m.start()]): return None        # part of the message itself
    return n if n and n.lower() not in _he_not | _en_not else None
def _near(s):
    if m := _he_verb_only.search(s):
        # only the first verb: in 'tell him to tell Mom' the second name is part of the message
        n = _he.match(s, m.start()); return n[1] if n and n[1] not in _he_not else None
    for m in _en.finditer(s):
        if _en_noun.search(s[:m.start()]): continue          # 'click the message box'
        w = m[1]; verb = m[0][:m.start(1) - m.start()].strip()
        if w.lower() in _en_not: return None
        if _send_x.match(verb) and not (w[0].isupper() or verb.lower() in ("message", "text")): return None         # 'send flowers', 'write hello'
        return w
def recipient(said):
    """The person a message is for, in the user's own words, or None ('send it', 'tell him'). The latest correction counts."""
    who = None
    for i, s in enumerate((said or "").split(" | ")):
        n = _one(s.strip())
        if i and not n and (m := _only_to.match(s.strip())): n = m[1] or m[2]; n = None if n.lower() in _he_not | _en_not else n
        who = n or who
    return who

_heb = dict(zip("בגדזטכךלמםנןסקרשתפףצץ", "bgdztkklmmnnskrstppzz"))
def _plain(w): return "".join(c for c in unicodedata.normalize("NFKD", w.lower()) if not unicodedata.combining(c))
def _bones(w):
    """Only the consonants, the same for both alphabets: אסף, הסף and Assaf are all 'sp'."""
    w = _plain(w)
    if re.search(r"[\u05d0-\u05ea]", w): out = "".join(_heb.get(c, "") for c in w)
    else:
        for a, b in (("tz", "z"), ("ts", "z"), ("sch", "s"), ("sh", "s"), ("ch", "k"), ("ck", "k"), ("kh", "k"), ("ph", "p"), ("th", "t"), ("f", "p"), ("v", "b"), ("c", "k"), ("q", "k"), ("x", "ks"), ("j", "g")): w = w.replace(a, b)
        out = re.sub(r"[^bgdzklmnsprt]", "", w)
    return re.sub(r"(.)\1+", r"\1", out)
def _start(w):
    c = _plain(w)[:1]; return "a" if c in "aeiouhאהעח" else "y" if c in "yי" else _bones(w)[:1]
_open = re.compile(r"(?:[aeiouy]h?|[אהוי])$")
def _is(a, b):
    a, b = _plain(a), _plain(b)
    if a == b: return True
    if bool(_open.search(a)) != bool(_open.search(b)): return False            # Dan is not Dana, Omer is not Omri
    for x, y in ((a, b), (b, a)):
        if not re.search(r"[\u05d0-\u05ea]", x): continue
        if re.search(r"[\u05d0-\u05ea]", y):
            if x.startswith("או") and y[0] == "א" and y[1:2] != "ו": return False        # Uri is not Ari
            if "א" in x[1:] and "א" not in y[1:]: return False                             # Maor is not Mor
        elif "ו" in x[1:] and not re.search("[ouvw]", y) or x.startswith("אי") and y[0] in "aou" or x[0] == "א" and x[1:2] != "ו" and y[0] in "ou": return False        # Omer is not Amir, Ilan is not Alon
    x, y = _bones(a), _bones(b); alike = SequenceMatcher(None, a, b).ratio()
    if bool(re.search(r"[\u05d0-\u05ea]", a)) == bool(re.search(r"[\u05d0-\u05ea]", b)): return alike >= .8 or bool(x) and x == y and alike >= .6          # Asaf is not Yosef
    return bool(x) and _start(a) == _start(b) and (x == y or min(len(x), len(y)) > 2 and SequenceMatcher(None, x, y).ratio() >= .8)
def same(want, title):
    """Could this chat's title be the person they named? Speech recognition and two alphabets spell names in many ways."""
    ws = re.findall(r"[^\W_]+(?:'[^\W_]+)?", want or ""); ts = re.findall(r"[^\W_]+(?:'[^\W_]+)?", title or "")
    if re.search(r"[,&+]|\band\b", title or "") and not re.search(r"[,&+]|\band\b", want): return False         # a group with them in it is not them
    return bool(ws) and all(any(_is(w, t) for t in ts) for w in ws)
