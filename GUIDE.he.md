<div dir="rtl">

# מדריך התקנה וחיבור ל-Glide

**[English](README.md)**

הכירו את Glide: עוזר קולי ל-Windows שמפעיל את המחשב בשבילך. אומרים לו מה רוצים, בעברית או באנגלית, ו-Claude מסתכל על המסך, לוחץ ומקליד עד שזה גמור. יש גם אפליקציה לאנדרואיד ולאייפון שמראה את המסך, משמיעה את הצליל ושולטת במחשב מהטלפון.

> זה אב-טיפוס אישי. הוא באמת מזיז את העכבר ומקליד במחשב, אז כדאי להשגיח עליו בפעמים הראשונות.

## התקנה במחשב

### 1. מה צריך לפני

- מחשב עם Windows 10 או 11, ומיקרופון.
- מנוי Claude בתשלום (Pro ומעלה). Glide עובד דרך ההתחברות שלך ל-Claude, ואין מפתח API להזין.
- &rlm;[Python 3.13](https://www.python.org/downloads/windows/)
- &rlm;[Git for Windows](https://git-scm.com/downloads/win), להורדה וליצירת המפתח של החיבור לטלפון.
- כרטיס מסך של NVIDIA. הוא נחוץ לעברית טובה, ומאיץ את זיהוי הדיבור.

### 2. הורדה

פותחים PowerShell בתיקייה שבה רוצים את Glide, ומריצים:

<div dir="ltr">

```powershell
git clone https://github.com/doramelech/glide.git
cd glide
```

</div>

בלי Git: לוחצים בראש עמוד הרפוזיטורי על **Code** ואז **Download ZIP**, מחלצים, ופותחים PowerShell בתיקייה.

### 3. התקנת Claude Code והתחברות

<div dir="ltr">

```powershell
irm https://claude.ai/install.ps1 | iex
```

</div>

סוגרים את PowerShell, פותחים אותו שוב בתיקיית `glide`, ומתחברים:

<div dir="ltr">

```powershell
claude auth login
```

</div>

### 4. התקנת החלקים של Glide

<div dir="ltr">

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

</div>

עכשיו מורידים פעם אחת את מודלי הדיבור. הראשון שוקל בערך 0.5GB. השני מיועד לעברית, שוקל בערך 1.6GB, ועובד רק עם כרטיס NVIDIA.

<div dir="ltr">

```powershell
.venv\Scripts\hf.exe download Systran/faster-whisper-small
.venv\Scripts\hf.exe download ivrit-ai/whisper-large-v3-turbo-ct2
```

</div>

### 5. עברית ומהירות: כרטיסי NVIDIA

בלי כרטיס NVIDIA מדלגים על השלב הזה. Glide ישתמש אז במעבד ובמודל הקטן בלבד, שחלש בעברית.

זיהוי הדיבור צריך את cuBLAS ל-CUDA 12 ואת cuDNN 9. הדרכים להשיג אותם מופיעות [בעמוד של faster-whisper](https://github.com/SYSTRAN/faster-whisper#gpu). אם כבר מותקנת אצלך תוכנה עם PyTorch ל-CUDA 12, למשל ComfyUI, הקבצים נמצאים גם בתיקיית `torch\lib` שלה.

אם Windows לא מוצא אותם לבד, יוצרים בתיקיית `glide` קובץ בשם `settings.json` עם התיקייה שבה נמצא `cublas64_12.dll`. כל `\` נכתב פעמיים:

<div dir="ltr">

```json
{
  "cuda_dirs": ["C:\\path\\to\\torch\\lib"]
}
```

</div>

### 6. הפעלה

לוחצים פעמיים על **Start Glide.bat**. אייקון מופיע בראש המסך. כשכתוב **Ready**, אפשר לנסות "תפתח פנקס רשימות".

לחיצה על האייקון פותחת את הכפתורים העיקריים: מה נחשב לבקשה, המיקרופון ו-**Stop**. כל השאר נמצא שם תחת **Settings**. קודם כול בוחרים מה נחשב לבקשה:

- &rlm;**Name only**: רק אחרי "קלוד" או "גלייד".
- &rlm;**Smart**: Claude מחליט אם התכוונת אליו.
- &rlm;**Hears all** (ברירת המחדל): כל מה שאומרים.

במצב **Hears all** כל מה שהמיקרופון שומע נשלח ל-Claude כטקסט ונספר במנוי. כשיש אנשים בסביבה עדיף **Name only**.

בשורה הראשונה תחת **Settings** בוחרים שפה: **Auto detect** (ברירת המחדל, זיהוי אוטומטי), **English** או **עברית**. מי שמדבר רק בשפה אחת כדאי שיבחר בה, וכך Glide לא יתבלבל בין השפות. באפליקציה לאייפון אותה בחירה נמצאת מעל כפתור הדיבור.

במצב **Auto** (ברירת המחדל) הוא עובד לבד ושואל רק לפני צעדים מסוכנים, ובמצב **Ask first** הוא שואל לפני כל צעד. הכפתור שמחליף ביניהם נמצא גם הוא תחת **Settings**. כדי לעצור אותו בכל רגע אומרים "עצור" או לוחצים Esc פעמיים.

### קיצורים קוליים

משפט אחד יכול לעשות כמה דברים ברצף, בלי AI. אין קיצורים מוכנים מראש. כותבים אותם ב-`settings.json`, למשל:

<div dir="ltr">

```json
{
  "voice_shortcuts": [
    {
      "name": "Work",
      "say": ["start work mode", "תפעיל מצב עבודה"],
      "steps": [{ "open": "Notepad" }, { "open": "https://github.com" }]
    }
  ]
}
```

</div>

- &rlm;`say`: כל המשפטים שמפעילים את הקיצור. צריך לומר את המשפט כולו, במילים האלה.
- &rlm;`steps`: הצעדים, לפי הסדר. בינתיים יש רק `open`, עם שם התוכנה כמו בתפריט התחל או כתובת אתר.

סוגרים את Glide לפני שעורכים את הקובץ, ואז מפעילים שוב. אם משהו בקיצור לא תקין, Glide אומר מה הבעיה בהפעלה ומדלג רק עליו. קיצור רץ בלי לשאול, גם במצב **Ask first**. "עצור" עוצר אותו לפני הצעד הבא.

## חיבור הטלפון

החלק הזה מיועד לאנדרואיד 8 ומעלה. לאייפון יש [הסבר בהמשך](#אייפון).

1. **מתקינים את האפליקציה.** בטלפון פותחים את [הגרסה האחרונה](https://github.com/doramelech/glide/releases/latest), מורידים את `Glide.apk` ופותחים אותו. אנדרואיד יבקש פעם אחת לאשר התקנה משם.
2. **אותה רשת.** מחברים את הטלפון לאותו Wi-Fi של המחשב.
3. **מקבלים קוד.** במחשב לוחצים על האייקון של Glide, פותחים **Settings** ולוחצים על **Phone**. אם Windows שואל על חומת האש, מאשרים רשתות פרטיות. מופיע קוד של 8 תווים, שתקף ל-3 דקות.
4. **מקלידים את הקוד** באפליקציה ולוחצים **Connect**.

זהו. הטלפון נשאר מצומד למחשב, ומתחבר לבד בכל פעם שפותחים את האפליקציה.

**אם הטלפון לא מוצא את המחשב,** הסיבה הרגילה היא חומת האש. פותחים PowerShell **כמנהל** ומאשרים רק את הרשת שלך ואת Tailscale:

<div dir="ltr">

```powershell
netsh advfirewall firewall add rule name="Glide phone" dir=in action=allow protocol=TCP localport=47800 remoteip=localsubnet,100.64.0.0/10
netsh advfirewall firewall add rule name="Glide phone" dir=in action=allow protocol=UDP localport=47800 remoteip=localsubnet,100.64.0.0/10
```

</div>

כדי להסיר את שניהם:

<div dir="ltr">

```powershell
netsh advfirewall firewall delete rule name="Glide phone"
```

</div>

### מחוץ לבית

1. מתקינים [Tailscale](https://tailscale.com/download) במחשב ובטלפון, ומתחברים בשניהם לאותו חשבון.
2. פותחים את האפליקציה של Glide פעם אחת בבית, כדי שתלמד את הכתובת של המחשב ב-Tailscale.
3. מכאן זה עובד מכל מקום, כל עוד Tailscale פועל.

כדי לחבר טלפון חדש כשלא בבית, מקלידים בשדה **PC address** את כתובת ה-Tailscale של המחשב (מתחילה ב-`100.`). לעולם לא פותחים את פורט 47800 לאינטרנט בנתב.

### אייפון

באייפון Glide הוא אפליקציית רשת שהמחשב שלך מגיש, ולכן אין מה לחפש ב-App Store. צריך iOS 16.4 ומעלה ו-Tailscale, גם בבית: Safari נותן גישה למיקרופון רק בחיבור עם תעודה אמיתית, ו-Tailscale מספק אותה.

1. מתקינים [Tailscale](https://tailscale.com/download) במחשב ובאייפון, ומתחברים בשניהם לאותו חשבון.
2. במחשב מריצים פעם אחת את הפקודה הבאה. בפעם הראשונה ייתכן שיופיע קישור לאישור HTTPS בחשבון. אחר כך מופיעה הכתובת של המחשב, שמסתיימת ב-`ts.net`.

<div dir="ltr">

```powershell
tailscale serve --bg 47801
```

</div>

3. במחשב לוחצים על האייקון של Glide, פותחים **Settings** ולוחצים על **Phone**. מופיע קוד.
4. באייפון פותחים את הכתובת ב-Safari, לוחצים על כפתור השיתוף ואז על **הוספה למסך הבית**.
5. פותחים את Glide ממסך הבית, מקלידים את הקוד ולוחצים **Connect**. אם הקוד פג, לוחצים שוב על **Phone**.

רק מכשירים ברשת ה-Tailscale שלך יכולים לפתוח את הכתובת. לא משתמשים ב-`tailscale funnel`, שפותח אותה לאינטרנט. שם המחשב שבכתובת מופיע ברשימות תעודות ציבוריות, אז אם השם פרטי, משנים אותו קודם ב-Tailscale.

### להעיר את Glide מהטלפון

הפקודה הזאת מפעילה עם Windows תוכנה קטנה מאוד, שמחכה לטלפון כש-Glide סגור:

<div dir="ltr">

```powershell
powershell -ExecutionPolicy Bypass -File startup.ps1
```

</div>

עכשיו **Wake Glide** באפליקציה מפעיל את Glide, ו-**Make Glide dormant** בתפריט **More** סוגר אותו. המחשב צריך להיות דלוק ומחובר ל-Windows. כדי לבטל, מריצים את אותה פקודה עם `-Off` בסוף.

## בעיות נפוצות

- &rlm;**"Sign in to Claude first"**: מריצים `claude auth login`. Glide ממשיך לבד.
- &rlm;**"Claude Code is not installed"**: פותחים PowerShell חדש, בודקים ש-`claude --version` עובד, ומפעילים את Glide שוב.
- &rlm;**"Could not start" עם שם של מודל**: מריצים את שתי שורות ההורדה משלב 4.
- &rlm;**"GPU speech unavailable, using the processor"**: קובצי CUDA לא נמצאו. ראו שלב 5.
- **הוא לא שומע**: לוחצים על האייקון ובודקים שכתוב **Mic on**, ושבהגדרות הצליל של Windows נבחר המיקרופון הנכון.
- **הוא לא מצליח ללחוץ בתוכנה אחת**: היא פועלת כמנהל. מפעילים אותה רגיל.
- &rlm;**"I can't find your PC" בטלפון**: בודקים שזה אותו Wi-Fi, ואם כן מוסיפים את כללי חומת האש שלמעלה.
- &rlm;**"That code is wrong or has run out"**: לוחצים שוב על **Phone** במחשב ומקבלים קוד חדש.
- &rlm;**"Git for Windows is needed once"**: מתקינים אותו ולוחצים שוב על **Phone**.

הקובץ `glide.log` מראה מה נשמע ומה נעשה. יש בו את המילים שלך, אז לא מפרסמים אותו.

## פרטיות

- הצליל מהמיקרופון הופך לטקסט במחשב שלך. הוא לא נשמר ולא נשלח ל-Claude.
- &rlm;Claude מקבל את הטקסט, צילומים של המסך הראשי ושמות של כפתורים וחלונות. מנהלי סיסמאות מוכרים נצבעים בשחור, ו-Glide מסרב להקליד בשדות סיסמה.
- החיבור לטלפון מוצפן, והצימוד דורש קוד חד-פעמי.
- &rlm;`phone-keys`, `settings.json`, `glide.log` ו-`logs` הם פרטיים, ו-git מתעלם מהם.

## תורמים

- &rlm;[doramelech](https://github.com/doramelech): התוכנה עצמה, ל-Windows ולאנדרואיד
- &rlm;[Daniel Haramati](https://github.com/DanielHaramati): האפליקציה לאייפון

## רישיון

הרישיון הוא [PolyForm Noncommercial 1.0.0](LICENSE.md). זה תקציר, והנוסח המלא באנגלית הוא הקובע:

- **מותר** להשתמש ב-Glide, לשנות ולהפיץ אותו בחינם לכל מטרה לא מסחרית, כמו שימוש אישי, תחביב, לימודים ומחקר.
- **חובה** לצרף לכל עותק, גם אם שונה, את הרישיון או קישור אליו, ואת שורת הקרדיט הזאת:

<div dir="ltr">

```text
Required Notice: Copyright 2026 doramelech (https://github.com/doramelech/glide)
```

</div>

- **אסור** להשתמש בו באופן מסחרי. כדי לבקש רשות, [פותחים issue](https://github.com/doramelech/glide/issues).
- התוכנה ניתנת כמו שהיא, בלי אחריות.

לתוכנות ולמודלים ש-Glide משתמש בהם יש רישיונות משלהם, והם מופיעים ב-[THIRD_PARTY.md](THIRD_PARTY.md).

</div>
