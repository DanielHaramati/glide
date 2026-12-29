import ctypes, sys, threading, time
from . import config

def main():
    for s in (sys.stdout, sys.stderr):
        if s: s.reconfigure(encoding="utf-8", errors="replace")
    m = ctypes.WinDLL("kernel32", use_last_error=True); keep = m.CreateMutexW(None, False, "Local\\GlideAssistant")
    if ctypes.get_last_error() == 183: print("Glide is already running."); return 1
    from PySide6.QtWidgets import QApplication
    from .overlay import Bar, Bus
    from . import desktop as D
    cfg = config.load(); ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Glide"); app = QApplication(sys.argv); app.setQuitOnLastWindowClosed(False); bus = Bus(); bar = Bar(cfg, bus)
    def boot():
        try:
            from . import brain, agent, speech, intent, log
            if cfg["log"]: log.start(cfg["log_days"])
            while not brain.signed_in():
                bus("error", text="Sign in to Claude first. In PowerShell run:  claude.cmd auth login"); time.sleep(4)
            a = agent.Agent(cfg, bus); a.user.start(); bar.agent = a;
            stt = speech.Transcriber(cfg)
            l = speech.Listener(stt, a.heard_partial, a.heard, lambda v: bus("level", v=v), cfg["mic"], quick=a.quick, unfinished=a.hold, on_alt=a.other, on_lost=a.cut, on_error=lambda e: bus("error", text="Something went wrong inside Glide, so I did not do that. The reason is in glide.log")); bar.listener = l; l.start()
            from . import remote
            bar.phone = remote.Phone(cfg, a, stt, l, bus); bus("ready")
            if cfg["phone"]:
                for n in range(6):
                    try: bar.phone.start(); remote.ensure(); break
                    except OSError as e:          # dormant.py may need a moment to give up the port
                        if n == 5: bus("error", text=f"The phone cannot connect: {e}")
                        else: time.sleep(1)
        except Exception as e:
            import traceback; traceback.print_exc(); bus("error", text=f"Could not start: {e}")
    threading.Thread(target=boot, daemon=True).start()
    code = app.exec()
    D.show_pointer(True)
    if bar.phone: bar.phone.stop()
    if bar.agent:
        bar.agent.gone = True; bar.agent.stop_all(quiet=True); end = time.monotonic() + 2
        while bar.agent.tasks and time.monotonic() < end: time.sleep(0.02)        # let them put the mouse button up
        for b in list(bar.agent.spare) + [bar.agent.judge] * bool(bar.agent.judge) + [k[0] for k in [bar.agent.kept] if k] + [bar.agent.big] * bool(bar.agent.big): b.close()
    return code

if __name__ == "__main__": sys.exit(main())
