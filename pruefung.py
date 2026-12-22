"""Pruefung am eigenen Testordner (Finder, im Hintergrund). Aufruf: pruefung.py
Rueckfragen beantwortet der Test mit Nein. Geloescht wird nichts; neu angelegte Testordner raeumt der Test selbst weg.
Umbenennen/Tippen im Finder ist hier nicht dabei: im Hintergrund nimmt das Fenster Tasten nur unzuverlaessig an (window_not_key)."""
import shutil, sys, threading, time
from pathlib import Path
sys.path.insert(0, "test")
import aufbau, skydive as S

O = Path(__file__).resolve().parent / "test/Testordner"; aus, gefragt, HAKEN, erg = [], [], [], []


def sammle(d):
    aus.append(d)
    for h in list(HAKEN): h(d)


s = S.Skydive(True, "Testordner", frage_mensch=lambda f: gefragt.append(f) or False, aus=sammle); S.tunnel()
w = aufbau.fenster(s.c, "Testordner")
fenstertitel = lambda: next(x["title"] for x in s.fensterliste(on_screen_only=True) if x["window_id"] == w["window_id"])
inhalt = lambda: {p.name for p in O.iterdir()}


def lauf(text, ok):
    aus.clear(); s.verlauf = []; s.zuletzt = (0, ""); s.vorwaermen(); t = time.time(); s.befehl(text); d = time.time() - t; time.sleep(.6)
    erg.append(bool(ok())); a = [x["aktion"] for x in aus if "aktion" in x]
    print(f"{'RICHTIG' if erg[-1] else 'FALSCH '} {d:5.2f}s | {text} | {a} | {[x['sag'][:80] for x in aus if 'sag' in x]}", flush=True)


def markiert(name):
    v = s.blick(); return any(name in z and "[ausgewaehlt]" in z for z in v.zeilen.values())


def bremse(d):
    """Verlaesst das Modell den Testordner oder oeffnet neue Fenster, sofort stoppen."""
    a = d.get("aktion", "")
    if a and (any(k in a for k in ("cmd+n", "cmd+t", "cmd+shift+g", "cmd+f", "/Users/")) or fenstertitel() not in ("Testordner", "Archiv")): s.stopp()


HAKEN.append(bremse); vorher = inhalt()
try:
    lauf("markier die Datei Angebot", lambda: markiert("Angebot") or any("Angebot" in x.get("aktion", "") for x in aus))
    probe = s.c("hotkey", pid=w["pid"], window_id=w["window_id"], keys=["cmd", "shift", "n"])   # nimmt das Hintergrundfenster Kuerzel an?
    if probe.get("isError"): print("UEBERSPRUNGEN leg einen neuen Ordner an | Hintergrundfenster nimmt keine Kuerzel an (window_not_key)")
    else: time.sleep(.8); start = inhalt(); lauf("leg einen neuen Ordner an", lambda: len(inhalt() - start) == 1)
    lauf("öffne den Ordner Archiv", lambda: "Archiv" in fenstertitel())
    lauf("klick auf den Zurück-Knopf", lambda: "Testordner" in fenstertitel())
    lauf("öffne den Ordner Archiv, klick auf den Zurück-Knopf, markier die Datei Protokoll und öffne danach noch einmal den Ordner Archiv", lambda: "Archiv" in fenstertitel() and sum("aktion" in x for x in aus) >= 4)
    lauf("drück den Zurück-Knopf", lambda: "Testordner" in fenstertitel())
    lauf("wie viele Dateien mit der Endung txt siehst du in diesem Ordner?", lambda: any("vier" in x["sag"].lower() or " 4 " in x["sag"] for x in aus if "sag" in x))
finally:
    for n in inhalt() - vorher:
        p = O / n
        if p.is_dir() and not any(x for x in p.iterdir() if x.name != ".DS_Store"): shutil.rmtree(p)
print(sum(erg), "/", len(erg), "| Rueckfragen:", len(gefragt), "| uebrig neu:", inhalt() - vorher)
