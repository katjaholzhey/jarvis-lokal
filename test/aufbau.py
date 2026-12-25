"""Eigene Testfenster im Hintergrund oeffnen (eigenes Chrome-Profil, Finder-Testordner), moeglichst auf dem rechten Zusatzmonitor. Nimmt nie den Fokus."""
import os, subprocess, sys, tempfile, time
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


PROFIL = Path(tempfile.gettempdir()) / "skydive-testchrome"


def elemente(c, w): return c("get_window_state", pid=w["pid"], window_id=w["window_id"], include_screenshot=False, full_output=True, max_elements=600)["structuredContent"].get("elements", [])


def laeuft():
    """pid des Chrome, das das Testprofil gerade haelt (0 = keines): so findet jeder Lauf dasselbe wieder."""
    try: pid = int(os.readlink(PROFIL / "SingletonLock").rsplit("-", 1)[1]); os.kill(pid, 0); return pid
    except (OSError, ValueError): return 0


def lade(c, w, url):
    for ziel in ("about:blank", url):   # sonst ist nur ein neues #... dieselbe Seite und laedt nicht neu
        feld = next(e for e in elemente(c, w) if e["role"] == "AXTextField" and not e.get("in_web_content"))
        k = dict(pid=w["pid"], window_id=w["window_id"], element_token=feld["element_token"])
        c("set_value", value=ziel, **k); c("press_key", key="return", **k); time.sleep(.3)


def tabs(c, w, url, zweite):
    """Genau zwei Tabs: im ersten (vorn) steht url, im zweiten zweite. Weitere werden geschlossen."""
    def druck(wahl):
        e = wahl(elemente(c, w)); c("click", pid=w["pid"], window_id=w["window_id"], element_token=e["element_token"]); time.sleep(.5)
    reiter = lambda el: [e for e in el if e.get("subrole") == "AXTabButton"]
    while len(reiter(el := elemente(c, w))) > 1:   # von hinten schliessen
        zu = reiter(el)[-1]["element_index"]; druck(lambda el: next(e for e in el if e.get("parent_index") == zu and e["role"] == "AXButton"))
    druck(lambda el: reiter(el)[0]); lade(c, w, url); time.sleep(.8)
    druck(lambda el: next(e for e in el if e.get("label") == "Neuer Tab" and e["role"] == "AXButton"))
    lade(c, w, zweite); time.sleep(.8)
    druck(lambda el: reiter(el)[0])


def chrome(c, url, titel):
    """EIN Test-Chrome fuer alle Pruefungen, bleibt stehen. Nur sein erster Start holt Chrome rund 1 s nach vorn (launch_app);
    danach wird das Fenster ueber die Adresszeile umgeschaltet, ohne dass es nach vorn kommt (gemessen 24.12.2026; open -g oder ein
    zweiter Programmaufruf holen es dauerhaft nach vorn). Beenden: python3 test/aufbau.py aus"""
    def offen(pid): return next((w for w in c("list_windows", on_screen_only=False)["structuredContent"]["windows"] if w["pid"] == pid and w["layer"] == 0 and w["bounds"]["height"] > 200 and w["title"]), None)
    w = offen(laeuft())
    if w: lade(c, w, url)
    else:
        c("launch_app", 40, bundle_id="com.google.Chrome", creates_new_application_instance=True, additional_arguments=[f"--user-data-dir={PROFIL}", "--no-first-run", "--no-default-browser-check", "--force-renderer-accessibility", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--window-size=1100,950", "--new-window", url])
    for _ in range(60):
        time.sleep(.2); w = offen(laeuft())
        if w and titel in w["title"]: return w
    raise AssertionError(f"Testfenster {titel} fehlt")


def fenster(c, titel):
    w = _finde(c, titel)
    if not w:
        if titel == "Testordner": starte(c, bundle_id="com.apple.finder", urls=[str(T / "Testordner")])
        else: chrome(c, (T / "seite.html").as_uri(), titel)
        for _ in range(40):
            time.sleep(.25); w = _finde(c, titel)
            if w: break
    assert w, f"Testfenster {titel} fehlt"
    rechts = [m for m in S.monitore() if m[1] < 0 and m[0] > 0]
    if rechts and w["bounds"]["x"] < rechts[0][0]:
        m = rechts[0]; c("set_window_frame", pid=w["pid"], window_id=w["window_id"], x=m[0] + 40, y=m[1] + 40, width=1000, height=980)
        time.sleep(.3); w = _finde(c, titel)
    return w


if __name__ == "__main__" and sys.argv[1:] == ["aus"]:
    if laeuft(): os.kill(laeuft(), 15)
    else: print("kein Test-Chrome")
