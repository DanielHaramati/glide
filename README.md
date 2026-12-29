# Glide

**[מדריך התקנה וחיבור בעברית](GUIDE.he.md)**

A voice assistant for Windows that operates the PC for you. Say what you want in Hebrew or English, and Claude looks at the screen, clicks, types and uses shortcuts until it is done. There are also apps for Android and iPhone to see, hear and control the PC from a phone.

> A personal prototype. It really moves the mouse and types on your PC, so watch it the first few times.

[Install on the PC](#install-on-the-pc) · [Connect a phone](#connect-a-phone) · [iPhone](#iphone) · [Problems](#problems) · [Privacy](#privacy)

## What it does

- **Always listening.** Speech becomes text on your own PC (Whisper), and it can start while you are still talking.
- **Works in most programs.** It uses the buttons Windows publishes, a screenshot, and the keyboard first.
- **Quick things need no AI.** "Open Spotify", "press Ctrl S" and "go back to Discord" happen at once.
- **Long jobs.** It keeps a checklist, notices when it is going in circles, and hands hard jobs to a stronger model.
- **Asks only when it matters:** paying, deleting for good, or running something in a terminal. It does not ask before sending a message, but it first checks that the open chat belongs to the person you named.
- **Dictation**, notes drawn beside things on the screen, and drawing in Paint.
- **Phone app:** the live screen and sound of the PC, touch, typing, a talk button, and waking Glide while it is closed.

## Install on the PC

### 1. What you need first

| What | Why |
|---|---|
| Windows 10 or 11 and a microphone | |
| A paid Claude plan (Pro or higher) | Glide works through your own Claude sign-in. There is no API key to enter |
| [Python 3.13](https://www.python.org/downloads/windows/) | Runs Glide |
| [Git for Windows](https://git-scm.com/downloads/win) | Downloads Glide, and makes the key for the phone connection |
| An NVIDIA card (recommended) | Needed for Hebrew, and makes speech faster. See [step 5](#5-hebrew-and-speed-nvidia-cards) |

### 2. Download Glide

Open PowerShell in the folder where you want it:

```powershell
git clone https://github.com/doramelech/glide.git
cd glide
```

Without Git: press **Code**, then **Download ZIP** at the top of this page, unpack it and open PowerShell in that folder.

### 3. Install Claude Code and sign in

```powershell
irm https://claude.ai/install.ps1 | iex
```

Close PowerShell, open it again in the `glide` folder, and sign in:

```powershell
claude auth login
```

### 4. Install Glide's parts

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Glide loads the speech models offline, so download them once. The first is about 0.5 GB. The second is for Hebrew, about 1.6 GB, and only works with an NVIDIA card.

```powershell
.venv\Scripts\hf.exe download Systran/faster-whisper-small
.venv\Scripts\hf.exe download ivrit-ai/whisper-large-v3-turbo-ct2
```

### 5. Hebrew and speed: NVIDIA cards

Skip this without an NVIDIA card. Glide then uses the processor and only the small model, which is weak in Hebrew.

Speech needs cuBLAS for CUDA 12 and cuDNN 9. [faster-whisper's page](https://github.com/SYSTRAN/faster-whisper#gpu) lists the ways to get them. If you already have a program with PyTorch for CUDA 12, such as ComfyUI, its `torch\lib` folder has them too.

If Windows does not find them by itself, make a file named `settings.json` in the `glide` folder with the folder that holds `cublas64_12.dll`. Write every `\` twice:

```json
{
  "cuda_dirs": ["C:\\path\\to\\torch\\lib"]
}
```

### 6. Start it

Double-click **Start Glide.bat**. An icon appears at the top of the screen. When it says **Ready**, try "open Notepad".

Click the icon for the main buttons: what counts as a request, the microphone and **Stop**. Everything else is under **Settings** there. The first thing to choose is what counts as a request:

| Button | In `settings.json` | What counts as a request |
|---|---|---|
| Name only | `name` | Only after "Claude" or "Glide" |
| Smart | `smart` | Claude decides whether you meant it |
| Hears all (default) | `all` | Everything you say |

With **Hears all**, everything the microphone hears is sent to Claude as text and counts towards your plan. Use **Name only** when other people are around.

The first row under **Settings** is the language you speak: **Auto detect** (default), **English** or **עברית**. If you use only one, choose it: Glide then never mistakes it for the other. In `settings.json` it is `language`: `auto`, `en` or `he`. The iPhone app has the same choice above the talk button.

With **Auto** (default) Glide works by itself and asks only before risky steps. **Ask first** makes it ask before every step. The button for it is under **Settings** too. To stop it at any time, say "stop" or press Esc twice.

### Voice shortcuts

One sentence can do several things at once, with no AI. None are built in. You write them in `settings.json`, for example:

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

- `say`: every sentence that starts it. It has to be the whole sentence, in those words.
- `steps`: done in this order. The only kind so far is `open`, with an app's name as in the Start menu, or a web address.

Close Glide before you edit the file, then start it again. If something in a shortcut is wrong, Glide says what when it starts and skips only that one. A shortcut runs without asking, also with **Ask first**. "Stop" ends it before the next step.

## Connect a phone

This is for Android 8 and later. For an iPhone, see [below](#iphone).

1. **Install the app.** On the phone, open the [latest release](https://github.com/doramelech/glide/releases/latest), download `Glide.apk` and open it. Android asks once to allow installing apps from there.
2. **Same network.** Connect the phone to the same Wi-Fi as the PC.
3. **Get a code.** On the PC, click the Glide icon, open **Settings** and press **Phone**. If Windows asks about the firewall, allow private networks. An 8 character code appears and works for 3 minutes.
4. **Type the code** into the app and press **Connect**.

That is all. The phone stays paired, and connects by itself whenever you open the app.

**If the phone does not find the PC,** the firewall is the usual reason. Open PowerShell **as administrator** and allow only your own network and Tailscale:

```powershell
netsh advfirewall firewall add rule name="Glide phone" dir=in action=allow protocol=TCP localport=47800 remoteip=localsubnet,100.64.0.0/10
netsh advfirewall firewall add rule name="Glide phone" dir=in action=allow protocol=UDP localport=47800 remoteip=localsubnet,100.64.0.0/10
```

To remove both again: `netsh advfirewall firewall delete rule name="Glide phone"`.

### Away from home

1. Install [Tailscale](https://tailscale.com/download) on the PC and on the phone, and sign in to the same account on both.
2. Open the Glide app once at home, so that it learns the PC's Tailscale address.
3. From then on it works anywhere while Tailscale is on.

To pair while you are away, type the PC's Tailscale address (it starts with `100.`) into **PC address** in the app. Never open port 47800 to the internet in your router.

### iPhone

The iPhone version is a web app that your own PC serves, so there is nothing in the App Store. It needs iOS 16.4 or later and Tailscale, also at home: Safari gives out the microphone only over a connection with a real certificate, and Tailscale provides one. No firewall rule is needed.

1. Install [Tailscale](https://tailscale.com/download) on the PC and on the iPhone, and sign in to the same account on both.
2. On the PC, run this once. The first time it may show a link where you allow HTTPS for your account. It then prints the address of your PC, like `https://my-pc.tail1234.ts.net`, and keeps working after a restart.

   ```powershell
   tailscale serve --bg 47801
   ```

3. On the PC, click the Glide icon, open **Settings** and press **Phone**. This lets phones in and shows a code.
4. Open the address in Safari on the iPhone, press **Share**, then **Add to Home Screen**.
5. Open Glide from the Home Screen, type the code and press **Connect**. If the code has run out, press **Phone** again.

Only devices in your own Tailscale network can open the address. Do not use `tailscale funnel`, which would open it to the internet; Glide refuses that anyway. The name of the PC in the address appears in public certificate lists, so rename the PC in Tailscale first if its name is private. To stop: `tailscale serve reset`.

What an iPhone does differently: Glide disconnects as soon as you leave the app, the PC's sound starts only after a tap, and holding a finger down shows a ring instead of a buzz.

### Wake Glide from the phone

This starts a very small program with Windows. It waits for your phone while Glide is closed:

```powershell
powershell -ExecutionPolicy Bypass -File startup.ps1
```

Now **Wake Glide** in the app starts Glide, and **More > Make Glide dormant** closes it. The PC must be on and signed in to Windows. `startup.ps1 -Off` in the same command removes it.

## Problems

| What you see | What to do |
|---|---|
| "Sign in to Claude first" | Run `claude auth login`. Glide goes on by itself |
| "Claude Code is not installed" | Open a new PowerShell and check `claude --version`, then start Glide again |
| "Could not start", with the name of a model | Run the two `hf.exe download` lines from step 4 |
| "GPU speech unavailable, using the processor" | The CUDA files were not found. See step 5 |
| It does not hear you | Click the icon and check **Mic on**, and the microphone chosen in Windows' sound settings |
| It cannot click in one program | That program runs as administrator. Run it normally |
| "I can't find your PC" on the phone | Same Wi-Fi? Otherwise add the firewall rules above |
| "That code is wrong or has run out" | Press **Phone** on the PC again for a new code |
| "Git for Windows is needed once" | Install it, then press **Phone** again |

`glide.log` in Glide's folder shows what was heard and done. It holds your own words, so do not post it anywhere.

## Privacy

- Sound from the microphone is turned into text on your PC. It is not saved or sent to Claude.
- Claude gets the text, screenshots of the main screen and the names of buttons and windows. Known password managers are painted black, and Glide refuses to type into password fields.
- The phone connection is encrypted. The phone accepts only your PC's key, pairing needs a one-time code, and only home networks and Tailscale get an answer.
- `phone-keys/`, `settings.json`, `glide.log` and `logs/` are private and listed in `.gitignore`. To switch the logs off, set `"log": false` in `settings.json`.

## For developers

| File | What it does |
|---|---|
| `glide/config.py` | Every setting and its default |
| `glide/speech.py` | Microphone and speech to text |
| `glide/intent.py` | Its name, instant commands, dictation, stop |
| `glide/shortcuts.py` | Saved voice shortcuts: reading and matching them |
| `glide/agent.py`, `job.py` | Running tasks, checklists, long jobs |
| `glide/brain.py` | Talking to Claude, and the commands it can use |
| `glide/desktop.py` | Screenshots, buttons, mouse and keyboard |
| `glide/safety.py`, `chats.py` | What needs a yes, and the check for the right person |
| `glide/overlay.py`, `show.py`, `rig.py`, `gl.py` | The icon and everything drawn |
| `glide/remote.py`, `dormant.py`, `sound.py` | The PC's side of the phone app |
| `glide/web.py`, `phone/web/` | The iPhone's web app and its way in, port 47801 on this PC only |
| `phone/` | The Android app, plain Java without libraries |

The tests use a pretend mouse and a pretend Claude, so nothing on your desktop is touched. The phone tests also need a JDK.

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q tests
```

To build the phone app yourself you need JDK 17 or later, the Android SDK (with `ANDROID_HOME` pointing to it) and Gradle 8.9. Run this in `phone/`. The app lands in `app/build/outputs/apk/release/`, signed with your own debug key, so remove an app from the release page first.

```powershell
gradle assembleRelease
```

## Contributors

- [doramelech](https://github.com/doramelech): Glide itself, for Windows and Android
- [Daniel Haramati](https://github.com/DanielHaramati): the iPhone app

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md). In short, and the full text is what counts:

- **You may** use, change and share Glide for free for any noncommercial purpose, such as personal use, hobby projects, study and research.
- **You must** pass on the license, or its link, and this credit line with every copy, changed or not:
  `Required Notice: Copyright 2026 doramelech (https://github.com/doramelech/glide)`
- **You may not** use it commercially. To ask for permission, [open an issue](https://github.com/doramelech/glide/issues).
- It comes as is, without any warranty.

What Glide is built on has its own licenses, listed in [THIRD_PARTY.md](THIRD_PARTY.md).
