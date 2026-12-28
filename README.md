# Glide

A voice assistant for Windows that operates the PC for you. Say what you want in Hebrew or English, and Claude looks at the screen, clicks, types and uses shortcuts until it is done. There is also an Android app to see, hear and control the PC from a phone.

> A personal prototype. It really moves the mouse and types on your PC, so watch it the first few times.

## What it does

- **Always listening.** Speech becomes text on your own PC (Whisper), and it can start while you are still talking.
- **Works in any program.** It uses the buttons Windows publishes, a screenshot, and the keyboard first.
- **Quick things need no AI.** "Open Spotify", "press Ctrl S" and "go back to Discord" happen at once.
- **Long jobs.** It keeps a checklist, notices when it is going in circles, and hands hard jobs to a stronger model.
- **Asks only when it matters:** paying, deleting for good, or running something in a terminal. It does not ask before sending a message, but it first checks that the open chat belongs to the person you named.
- **Dictation**, notes drawn beside things on the screen, and drawing in Paint.
- **Phone app:** the live screen and sound of the PC, touch, typing, a talk button, and waking Glide while it is closed.

## What you need

- Windows 10 or 11 and Python 3.13
- [Claude Code](https://code.claude.com/docs) installed with npm and signed in with your own Claude plan. Glide uses that sign-in, so there is no API key to enter.
- An NVIDIA card with the CUDA 12 libraries for Hebrew and for speed. Without one it uses the processor and only the small speech model.
- For the phone app: [Git for Windows](https://git-scm.com/) (its `openssl` makes your PC's key), JDK 17, the Android SDK and Gradle 8.9

## Set up

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Glide loads the speech models offline, so download them once:

```powershell
.venv\Scripts\hf.exe download Systran/faster-whisper-small
.venv\Scripts\hf.exe download ivrit-ai/whisper-large-v3-turbo-ct2
```

Sign in to Claude, then start Glide:

```powershell
claude.cmd auth login
& ".\Start Glide.bat"
```

An icon appears at the top of the screen. Click it for the settings.

## Settings

Everything has a default in [glide/config.py](glide/config.py). What you change is kept in `settings.json`, which is created by itself and stays on your PC. For example:

```json
{
  "listen_mode": "name",
  "cuda_dirs": ["C:\\path\\to\\torch\\lib"]
}
```

| `listen_mode` | What counts as a request |
|---|---|
| `all` (default) | Everything you say |
| `smart` | Claude decides whether you meant it |
| `name` | Only after "Claude" or "Glide" |

In `all` mode everything the microphone hears is sent to Claude as text and counts towards your plan. Use `name` when other people are around.

## The phone app

Build it in the `phone` folder, with `ANDROID_HOME` pointing to your Android SDK:

```powershell
gradle assembleRelease
```

Install `app/build/outputs/apk/release/app-release.apk`, choose **Phone** in the icon's panel, and type the code it shows into the app. The build is signed with your own debug key.

- Away from home both devices need [Tailscale](https://tailscale.com/). Never open port 47800 to the internet.
- Windows' firewall may block the phone until you allow Python on that port.
- `startup.ps1` makes a tiny program start with Windows, so the phone can wake Glide while it is closed. `startup.ps1 -Off` removes it.

## Privacy

- Sound from the microphone is turned into text on your PC. It is not saved or sent to Claude.
- Claude gets the text, screenshots of the main screen and the names of buttons and windows. Known password managers are painted black, and Glide refuses to type into password fields.
- The phone connection is encrypted. The phone accepts only your PC's key, pairing needs a one-time code, and only home networks and Tailscale get an answer.
- `phone-keys/`, `settings.json`, `glide.log` and `logs/` are private and listed in `.gitignore`. The logs contain what you said, so do not share them. To switch them off, set `"log": false`.

## Where things are

| File | What it does |
|---|---|
| `glide/speech.py` | Microphone and speech to text |
| `glide/intent.py` | Its name, instant commands, dictation, stop |
| `glide/agent.py`, `job.py` | Running tasks, checklists, long jobs |
| `glide/brain.py` | Talking to Claude, and the commands it can use |
| `glide/desktop.py` | Screenshots, buttons, mouse and keyboard |
| `glide/safety.py`, `chats.py` | What needs a yes, and the check for the right person |
| `glide/overlay.py`, `show.py`, `rig.py`, `gl.py` | The icon and everything drawn |
| `glide/remote.py`, `dormant.py`, `sound.py` | The PC's side of the phone app |
| `phone/` | The Android app, plain Java without libraries |

## Tests

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q tests
```

They use a pretend mouse and a pretend Claude, so nothing on your desktop is touched. The phone tests also need a JDK.
