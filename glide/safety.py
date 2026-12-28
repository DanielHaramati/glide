"""Decides in code, not in the model, what needs a yes. Returns None (fine), a question (ask), or raises Refused."""
import re

class Refused(Exception): pass

PEN = re.compile(r"pencil|brush|עיפרון|עפרון|מברש", re.I)      # Paint tools that draw
TOOL = re.compile(PEN.pattern + r"|\bfill\b|bucket|eraser|\btext\b|picker|magnif|select|\bline\b|\bcurve\b|\boval\b|rectangle|polygon|triangle|מילוי|מלא|דלי|מחק|טקסט|דוגם|זכוכית|בחירה|בחר", re.I)

SEND = re.compile(r"\b(send|post|publish|tweet|submit|reply all)\b|שלח|שליחה|פרסם|פרסום", re.I)
# Money, and things that cannot be undone: always a question.
HARD = re.compile(
    r"\b(buy|purchase|pay|place order|order now|complete order|checkout|check out|subscribe|donate|transfer (?:money|funds)|withdraw|"
    r"delete (?:forever|permanently|account|my account|everything|all)|permanently delete|empty (?:the )?(?:trash|bin|recycle|spam)\w*|factory reset|reset this pc|format (?:disk|drive))\b"
    r"|קנה עכשיו|לקנייה|רכישה|לתשלום|שלם|בצע הזמנה|מחק לצמיתות|מחיקה לצמיתות|מחיקת חשבון|רוקן", re.I)
# Fine when the user said it themselves, a question when it was Haiku's own idea.
UNASKED = [(re.compile(r"\b(?:delete|erase)\b|מחק|מחיקה", re.I), lambda said: asked_delete(said)),
           (re.compile(r"\b(?:un)?install\b|התקן|הסר התקנה", re.I), lambda said: re.search(r"install|remove|תתקין|התקן|תוריד|להתקין|תסיר|הסר", said, re.I)),
           (re.compile(r"\bdon.?t save\b|\bdiscard\b|אל תשמור", re.I), lambda said: NOT_SAVE.search(said))]
ASKED_SEND = re.compile(
    r"\b(send|post|publish|tweet|submit)\b|(?:^|[,.;|!?]\s*|\b(?:and|then|to|please|now|you|just|claude)\s+)(?:reply|respond|answer|tell|text|message|write (?:to|him|her|them|back))\s+(?!box|field|area|bar|size|colou?r|file|me\b|us\b)\w"
    r"|(?:^|\s)ו?(?:ת)?(?:שלח|שלחי|פרסם|פרסמי|ענה|עני|שיב|שיבי)(?:\s|$)|(?:^|\s)ו?ת(?:גיד|גידי|כתוב|כתבי) ל(?!י(?:\s|$)|נו(?:\s|$))", re.I)
NOT_SEND = re.compile(r"\b(?:don.?t|do not|never|not|without|before|dont)\s+(?:\w+\s+){0,2}(?:send|sending|post|posting|publish|submit|submitting|reply|replying|tweet)\w*|(?:^|\s)(?:אל|לא|בלי|לפני)\s+(?:ש|ל)?\S*(?:שלח|שלוח|פרסם|ענה)\S*", re.I)
def asked_send(said): return bool(ASKED_SEND.search(NOT_SEND.sub(" ", said))) and not NOT_SEND.search(said)
def risky(label, said):
    """said: the user's own words. Only what is really important; sending messages, signing in and shortcuts are not."""
    return bool(HARD.search(label)) or any(what.search(label) and not asked(said) for what, asked in UNASKED)
SHELLS = {"cmd.exe", "powershell.exe", "pwsh.exe", "windowsterminal.exe", "conhost.exe", "openconsole.exe", "wt.exe", "bash.exe", "mintty.exe"}
SYSTEM_TOOLS = {"regedit.exe", "mmc.exe", "diskpart.exe"}
# Every shortcut is fine unless it is here: the Run box and the admin menu start commands, the last one deletes for good.
# A terminal inside another program: typing there runs commands just like a terminal window.
HOSTS = {"claude.exe", "code.exe", "cursor.exe", "windsurf.exe", "devenv.exe", "pycharm64.exe", "idea64.exe", "webstorm64.exe", "rider64.exe"}
TERMINAL = re.compile(r"terminal|powershell|command (?:line|prompt)|\bconsole\b|טרמינל", re.I)
NOT_SAVE = re.compile(r"\b(?:don.?t|do not|without) sav(?:e|ing)\b|\bdiscard\b|(?:אל תשמור|אל תשמרי|לא לשמור|בלי לשמור)", re.I)
ASK_KEYS = {"shift+delete"}        # deletes for good. Everything else is allowed
ASKED_DELETE = re.compile(r"\b(delete|remove|erase|trash|get rid of)\b|(?:^|\s)ו?ת?(?:מחק|מחקי|זרוק|זרקי|הסר|סיר)(?:\s|$)", re.I)
NOT_DELETE = re.compile(r"\b(?:don.?t|do not|never|not|without|dont)\s+(?:\w+\s+){0,2}(?:delet|remov|eras|trash)\w*|(?:^|\s)(?:אל|לא|בלי)\s+\S*(?:מחק|מחוק|זרוק|סיר)\S*", re.I)
def asked_delete(said): return bool(ASKED_DELETE.search(said)) and not NOT_DELETE.search(said)

def order(combo):
    p = [x.strip() for x in combo.lower().split("+") if x.strip()]
    p = [{"control": "ctrl", "return": "enter", "del": "delete"}.get(x, x) for x in p]
    return "+".join([m for m in ("ctrl", "alt", "shift", "win") if m in p and len(p) > 1] + [x for x in p if x not in ("ctrl", "alt", "shift", "win") or len(p) == 1])

def check(act, win, under=None, focus=None, ours=False, said="", owner=""):
    """act: parsed action. win: window in front. under: element at the click point. focus: focused element.
    owner: the button this shortcut belongs to, so a shortcut cannot get round the question its button would bring."""
    do = act["do"]; exe = win["exe"]
    if ours: raise Refused("that spot is this assistant's own window")
    if exe in SYSTEM_TOOLS and do in ("click", "double", "right", "drag", "type", "key"): return f"Control {exe.removesuffix('.exe')} ({describe(act)})"
    # in a terminal only running something matters; a line break in typed text runs it too
    term = exe in SHELLS or exe in HOSTS and (act.get("term") or focus and TERMINAL.search(focus["name"])) or exe == "explorer.exe" and win["title"] in ("Run", "הפעלה")
    if term and (do == "key" and "enter" in order(act["key"]) or do == "type" and "\n" in act["text"]): return "Run what is typed in the terminal"
    if do in ("click", "double", "right"):
        if under and under["password"]: return None
        # Windows says it is a text box: Haiku's own description of it ("area to reply in") is not a risk
        text_box = under and under["kind"] in ("field", "document")
        for label in (under["name"] if under else "", "" if text_box else act.get("label", "")):
            if label and len(label) <= 120 and risky(label, said): return f"Click “{label[:60]}”"
        if under is None and not act.get("label"): raise Refused("name what you are clicking: click X Y \"what\"")
    if do == "type":
        if focus and focus["password"]: raise Refused("that is a password field; the user must type it")
        if focus is None and re.search(r"password|sign in|log ?in|סיסמ|התחבר", win["title"], re.I): raise Refused("this looks like a sign-in page and I cannot tell which field is active; the user must type there")
    if do == "key":
        k = order(act["key"])
        if focus and focus["password"]:
            if k in ("ctrl+v", "shift+insert"): raise Refused("that is a password field; the user must fill it in")
        if owner and HARD.search(owner): return f"Press {k} for “{owner[:60]}”"
        if k in ASK_KEYS: return f"Press {k} in {win['title'][:50] or exe}"
        if k == "space" and focus and focus["kind"] == "button" and risky(focus["name"], said): return f"Press Space on “{focus['name'][:60]}”"
        if k in ("enter", "ctrl+enter"):
            if focus and re.search(r"search|find|address|url|חיפוש|חפש", focus["name"], re.I): return None
            if HARD.search(win["title"]): return f"Press {k} in {win['title'][:50]}"
            if focus and risky(focus["name"], said): return f"Press {k} on “{focus['name'][:60]}”"
            return None
    return None

def describe(a):
    d = a["do"]
    if d in ("click", "double", "right"): return f"{d} {a.get('label') or (a['x'], a['y'])}"
    if d == "type": return "type “" + a["text"][:60] + ("…" if len(a["text"]) > 60 else "") + "”"
    if d == "key": return "press " + a["key"]
    if d == "scroll": return "scroll " + a["dir"]
    if d == "open": return "open " + a["what"]
    if d == "draw": return "draw " + a["shape"][:60]
    if d == "switch": return "switch to " + a["label"][:60]
    if d == "drag": return "drag " + (a.get("label") or "")
    return d
