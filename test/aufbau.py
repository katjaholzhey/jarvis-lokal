"""Eigene Testfenster im Hintergrund oeffnen (eigenes Chrome-Profil, Finder-Testordner), moeglichst auf dem rechten Zusatzmonitor. Nimmt nie den Fokus."""
import subprocess, sys, tempfile, time
from pathlib import Path
T = Path(__file__).resolve().parent; sys.path.insert(0, str(T.parent))
import skydive as S


def _finde(c, titel):
    return next((w for w in c("list_windows", on_screen_only=True)["structuredContent"]["windows"] if titel in (w["title"] or "") and w["layer"] == 0), None)


def starte(c, **k):
    """launch_app, nur der Finder ueber open -g: launch_app holt ihn fuer 1 bis 2 s nach vorn (gemessen 24.12.2026).
    Chrome bleibt bei launch_app (rund 0,5 s vorn, open -g waere dauerhaft vorn); TextEdit und Terminal bleiben hinten."""
    if k["bundle_id"] == "com.apple.finder": subprocess.run(["open", "-g", *map(str, k["urls"])], check=True); return {}
    return c("launch_app", 40, **k)


def fenster(c, titel):
    w = _finde(c, titel)
    if not w:
        if titel == "Testordner": starte(c, bundle_id="com.apple.finder", urls=[str(T / "Testordner")])
        else: c("launch_app", bundle_id="com.google.Chrome", creates_new_application_instance=True, additional_arguments=[f"--user-data-dir={tempfile.gettempdir()}/skydive-testchrome", "--no-first-run", "--no-default-browser-check", "--force-renderer-accessibility", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--new-window", (T / "seite.html").as_uri()])
        for _ in range(40):
            time.sleep(.25); w = _finde(c, titel)
            if w: break
    assert w, f"Testfenster {titel} fehlt"
    rechts = [m for m in S.monitore() if m[1] < 0 and m[0] > 0]
    if rechts and w["bounds"]["x"] < rechts[0][0]:
        m = rechts[0]; c("set_window_frame", pid=w["pid"], window_id=w["window_id"], x=m[0] + 40, y=m[1] + 40, width=1000, height=980)
        time.sleep(.3); w = _finde(c, titel)
    return w
