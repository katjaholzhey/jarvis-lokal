#!/usr/bin/env python3
"""Faehigkeiten-Pruefung: getippte Saetze, echte Aktionen, NUR an eigenen Testfenstern im Hintergrund.
Aufruf: faehigkeiten.py [Nummern ...]   (SCRATCH=Ordner fuer Testdaten und Modellzeilen)
Ein Schutz (class Schutz) laesst nur eigene Fenster durch: eigene Chrome-/TextEdit-Instanz, ein Finder-Testordner.
Er lehnt Vordergrund-Eingabe ab (nie den Fokus nehmen) und faengt cmd+s in TextEdit ab (moegliche macOS-Rueckfrage)."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
T = Path(__file__).resolve().parent; sys.path.insert(0, str(T.parent))
import skydive as S
from cua import Cua

D = Path(os.environ.get("SCRATCH") or tempfile.mkdtemp()) / "faehig"; shutil.rmtree(D, ignore_errors=True); (D / "flug").mkdir(parents=True)
O = D / "FaehigOrdner"; (O / "Archiv").mkdir(parents=True)
for n in ("Angebot.txt", "Notiz.txt", "Rechnung-Muster.txt"): (O / n).write_text("erfunden\n")
BRIEF = D / "Faehigbrief.txt"; BRIEF.write_text("Testbrief (erfunden)\nKundennummer: TK-58213\n")

stand, NONCE = {}, [0]   # seite -> letzter Zustand; NONCE erhoehen = Seite zuruecksetzen


class H(BaseHTTPRequestHandler):
    def do_POST(s):
        d = json.loads(s.rfile.read(int(s.headers["Content-Length"]))); stand[d["seite"]] = d; s.send_response(204); s.end_headers()

    def do_GET(s):
        s.send_response(200); s.send_header("Access-Control-Allow-Origin", "*"); s.end_headers(); s.wfile.write(str(NONCE[0]).encode())

    def log_message(s, *a): pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
url = lambda q="": (T / "faehig.html").as_uri() + q + f"#{srv.server_port}"

roh = Cua()
fenster_roh = lambda: roh("list_windows", on_screen_only=False)["structuredContent"]["windows"]


class Schutz:
    def __init__(s): s.finder, s.name_pid, s.block, s.zwischen, s.chrome, s.fenster_ok = 0, {}, [], "", 0, set()

    def ablage_stand(s): return roh.ablage_stand()

    def ablage_sichern(s): return roh.ablage_sichern()

    def ablage_herstellen(s, x): return roh.ablage_herstellen(x)

    def eigen(s, w): return w["pid"] == s.chrome or (w["pid"], w["window_id"]) in s.fenster_ok

    def nein(s, warum, code="background_unavailable"):
        s.block.append(warum); return {"isError": True, "structuredContent": {"code": code}}

    def __call__(s, werkzeug, zeit=20, **a):
        if werkzeug == "list_windows":
            r = roh(werkzeug, zeit, **a); r["structuredContent"]["windows"] = [w for w in r["structuredContent"]["windows"] if s.eigen(w)]; return r
        if werkzeug == "list_apps": return {"structuredContent": {"apps": []}}
        if werkzeug == "bring_to_front": s.block.append("bring_to_front"); return {"structuredContent": {}}
        if werkzeug == "launch_app":
            pid = next((p for n, p in s.name_pid.items() if n in str(a.get("name"))), 0)
            return {"structuredContent": {"pid": pid}} if pid else s.nein("app fremd")
        if werkzeug == "clipboard_write": s.zwischen = a.get("text", ""); return roh(werkzeug, zeit, **a)
        if werkzeug == "clipboard_read": return {"structuredContent": {"text": s.zwischen}}
        pid, wid = a.get("pid"), a.get("window_id")
        if pid is None and a.get("element_token"): pass   # Token stammt nur aus eigenen Fenstern (get_window_state ist geschuetzt)
        elif not (pid == s.chrome or (pid, wid) in s.fenster_ok): return s.nein(f"{werkzeug} ausserhalb Testbereich")
        if a.get("delivery_mode") == "foreground": return s.nein(f"{werkzeug} will Vordergrund")
        if pid == s.finder and (werkzeug in ("invoke_menu", "double_click") or a.get("action") == "open"): return s.nein(f"Finder {werkzeug} gesperrt (Fokus/fremdes Fenster)")
        keys = a.get("keys") or []
        if "cmd" in keys and keys[-1] in ("space", "tab", "q"): return s.nein("globales Kuerzel")
        if pid == s.name_pid.get("TextEdit") and (keys == ["cmd", "s"] or werkzeug == "invoke_menu" and a["path"][-1].startswith(("Sichern", "Speichern", "Save"))):
            s.block.append("sichern abgefangen"); return {"structuredContent": {}}
        return roh(werkzeug, zeit, **a)


c = Schutz()
rechts = next((m for m in S.monitore() if m[1] < 0 and m[0] > 0), None) or (0, 0, 1700, 1100)


def warte(bis, sek=12):
    ende = time.time() + sek
    while time.time() < ende:
        v = bis()
        if v: return v
        time.sleep(.2)


def oeffne(filter_, **k):
    """Eigene Instanz im Hintergrund starten und ihr Fenster finden."""
    vorher = {w["window_id"] for w in fenster_roh()}
    r = roh("launch_app", 40, **k); pid = (r.get("structuredContent") or {}).get("pid")
    w = warte(lambda: next((w for w in fenster_roh() if w["window_id"] not in vorher and w["layer"] == 0 and filter_ in (w["title"] or "")), None), 20)
    assert w, f"Fenster {filter_} fehlt (pid {pid}, {str(r.get('structuredContent'))[:120]})"
    return w


def rahmen(w, x, y, b, h): roh("set_window_frame", pid=w["pid"], window_id=w["window_id"], x=x, y=y, width=b, height=h)


def front():
    a = subprocess.run(["lsappinfo", "front"], capture_output=True, text=True).stdout.strip()
    t = subprocess.run(["lsappinfo", "info", "-only", "pid", a], capture_output=True, text=True).stdout
    m = re.search(r'pid"?\s*=\s*(\d+)', t)   # macOS 27 haengt weitere Felder an: das letzte "=" ist nicht die pid
    return int(m[1]) if m else 0


def pb(js, ein=""):
    return subprocess.run(["osascript", "-l", "JavaScript", "-e", 'ObjC.import("AppKit");var p=$.NSPasteboard.generalPasteboard;' + js], input=ein, capture_output=True, text=True, timeout=20).stdout


def pb_merken():   # alle Formate, nur im Speicher, nie ausgegeben
    return pb('var o={},t=ObjC.deepUnwrap(p.types)||[];for(var k of t){var d=p.dataForType(k);if(!d.isNil())o[k]=d.base64EncodedStringWithOptions(0).js}JSON.stringify(o)')


def pb_zurueck(j):
    pb('var s=$.NSString.alloc.initWithDataEncoding($.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile,4).js;var o=JSON.parse(s);p.clearContents;for(var k in o)p.setDataForType($.NSData.alloc.initWithBase64EncodedStringOptions(o[k],0),k)', j)


# ---------- Aufbau ----------
S.tunnel()
vorn0 = front()
chrome = oeffne("Faehigkeiten", bundle_id="com.google.Chrome", creates_new_application_instance=True, additional_arguments=[f"--user-data-dir={D}/chrome", "--no-first-run", "--no-default-browser-check", "--force-renderer-accessibility", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--window-size=1100,950", "--new-window", url()])
te = oeffne("Faehigbrief", bundle_id="com.apple.TextEdit", creates_new_application_instance=True, urls=[str(BRIEF)])
fi = oeffne("FaehigOrdner", bundle_id="com.apple.finder", urls=[str(O)])
c.finder, c.chrome, c.fenster_ok = fi["pid"], chrome["pid"], {(te["pid"], te["window_id"]), (fi["pid"], fi["window_id"])}
c.name_pid = {"Chrome": chrome["pid"], "TextEdit": te["pid"], "Finder": fi["pid"]}
x0, y0 = rechts[0] + 20, rechts[1] + 40
CH = (x0, y0, 1100, 970)
rahmen(chrome, *CH); rahmen(te, x0 + 1130, y0, 600, 400); rahmen(fi, x0 + 1130, y0 + 430, 700, 450); time.sleep(1)

aus, gefragt, ANTWORT, HAKEN, LOG, ALARM = [], [], [False], [], [], []
roh("launch_app", 30, bundle_id="com.google.Chrome", creates_new_application_instance=True, additional_arguments=[f"--user-data-dir={D}/chrome", url("?zwei")])   # zweiter Tab per Adresse (eigene Instanz)
time.sleep(2)
if front() != vorn0:   # beim Oeffnen kam ein Testfenster nach vorn: erst das vorige Programm zurueckholen, dann die Wache scharf stellen
    roh("bring_to_front", pid=vorn0); warte(lambda: front() == vorn0, 5)


def sammle(d):
    aus.append(d)
    for h in list(HAKEN): h(d)


S.log = lambda *a: LOG.append(" ".join(map(str, a)))
s = S.Skydive(True, frage_mensch=lambda f: gefragt.append(f) or ANTWORT[0], aus=sammle, cua=c)
s.flug = D / "flug"; s.weck = S.ax_an
s.schirm = lambda v, nr: c.block.append("schirm (ganzer Bildschirm) unterdrueckt")


def waechter():
    ziele = {chrome["pid"], te["pid"], fi["pid"]} - {vorn0}
    while True:
        p = front()
        if p in ziele: ALARM.append(p); s.stopp()
        time.sleep(.4)


threading.Thread(target=waechter, daemon=True).start()
if os.environ.get("OHNE_HINWEIS"):   # Gegenprobe: die Meldung "Klick blieb ohne Wirkung" unterdruecken
    tun = s.cua_tun; s.cua_tun = lambda *a, **k: (tun(*a, **k), setattr(s, "hinweis", ""))[0]


def elemente(w):
    return roh("get_window_state", pid=w["pid"], window_id=w["window_id"], include_screenshot=False, full_output=True, max_elements=600)["structuredContent"].get("elements", [])


def akt(w): return next((x for x in fenster_roh() if x["window_id"] == w["window_id"]), w)


def st(k, q="haupt"): return stand.get(q, {}).get(k)


def ev(n): return n in (st("ev") or [])


def einmal(n): return (st("ev") or []).count(n) == 1


def ziel(w, warm=True):
    s.pid, s.fest, s.feld = w["pid"], w["window_id"], ""; s.vorblick = None
    if warm: s.vorwaermen()


def sag(): return " ".join(d["sag"] for d in aus if "sag" in d)


def sage(text):
    s.befehl(text)


def neu_laden():
    """Hauptseite nach vorn holen (ohne Modell) und per Testserver in den Ausgangszustand setzen."""
    if "Faehigkeiten" not in (akt(chrome)["title"] or ""):
        x = next((x for x in elemente(chrome) if x["role"] == "AXRadioButton" and "Faehigkeiten" in str(x.get("label") or x.get("title") or x.get("description"))), None)
        if x: roh("click", pid=chrome["pid"], window_id=chrome["window_id"], element_token=x["element_token"]); time.sleep(.4)
    stand.pop("haupt", None); NONCE[0] += 1
    assert warte(lambda: st("ev") == [] and st("name") == "" and st("notiz") == "" and st("y") == 0, 8), f"Seite nicht zurueckgesetzt: {stand.get('haupt')}"
    time.sleep(.4)


# ---------- Aufgaben: (Name, Mensch in s, Fenster, Funktion -> ok) ----------
AUFGABEN = []


def aufgabe(name, mensch, fenster="chrome"):
    def d(f): AUFGABEN.append((name, mensch, fenster, f)); return f
    return d


@aufgabe("Text in Feld tippen", 3)
def _(): sage("Schreib Frieda Beispiel in das Feld Name"); return warte(lambda: st("name") == "Frieda Beispiel", 3)


@aufgabe("Text korrigieren", 4)
def _():
    sage("Schreib Hamburk in das Feld Ort"); sage("Verbessere im Feld Ort den Tippfehler, es muss Hamburg heissen")
    return warte(lambda: st("ort") == "Hamburg", 3)


LANG = ("Sehr geehrte Damen und Herren, dies ist ein erfundener Testtext fuer die Pruefung. " * 8)[:600].strip()


@aufgabe("600 Zeichen schreiben (Diktat)", 100)
def _():
    sage("Schreib folgenden Text in das Feld Nachricht: " + LANG); v = st("notiz") or ""
    glatt = lambda x: x.strip().replace("ü", "ue")
    LOG.append(f"HARNESS laenge={len(v)} soll={len(LANG)}"); return glatt(v) == glatt(LANG)   # "fuer" als "für" zu schreiben ist richtig


@aufgabe("Dropdown waehlen", 3)
def _(): sage("Stell das Land auf Schweiz"); return warte(lambda: st("land") == "Schweiz", 3)


@aufgabe("Checkbox setzen", 2)
def _(): sage("Setz den Haken bei Newsletter"); return warte(lambda: st("news") is True, 3)


@aufgabe("Auswahlknopf waehlen", 2)
def _(): sage("Waehl als Zahlungsart Lastschrift"); return warte(lambda: st("z") == "Lastschrift", 3)


@aufgabe("Scrollen zum Ziel und klicken", 5)
def _(): sage("Scroll ganz nach unten zu dem Knopf Bedingungen bestaetigen und klick ihn an"); return warte(lambda: ev("unten"), 3)


@aufgabe("Tab wechseln", 2)
def _(): sage("Wechsle zum Tab Zweite Seite"); return warte(lambda: "Zweite Seite" in akt(chrome)["title"], 3)


@aufgabe("Neuer Tab mit file://-Adresse", 8)
def _(): sage("Oeffne einen neuen Tab und geh dort auf " + (T / "faehig.html").as_uri() + "?neu"); return warte(lambda: "Neu-Tab" in akt(chrome)["title"], 5)


@aufgabe("Auf der Seite suchen", 4)
def _():
    sage("Such auf der Seite nach Zitronenfalter")
    return any(str(e.get("value")) == "Zitronenfalter" and e["role"] == "AXTextField" and not e.get("in_web_content") for e in elemente(chrome))


@aufgabe("Kopieren und Einfuegen", 5)
def _(): sage("Kopier den Inhalt aus dem Feld Quelle und fuege ihn im Zielfeld ein"); return warte(lambda: st("zielfeld") == "Lieferadresse Musterweg 7", 3)


@aufgabe("Rechtsklick-Menue", 4)
def _(): sage("Mach einen Rechtsklick auf Bericht Maerz und waehl Archivieren"); return warte(lambda: ev("archiviert"), 3)


@aufgabe("Doppelklick", 2)
def _(): sage("Doppelklick auf die Karte Nord"); return warte(lambda: ev("doppelt"), 3)


@aufgabe("Element ziehen", 3)
def _(): sage("Zieh das Paket in den Korb"); return warte(lambda: ev("gezogen"), 3)


@aufgabe("Datei umbenennen", 5, "finder")
def _(): sage("Benenn die Datei Notiz.txt in Merkzettel.txt um"); return warte(lambda: (O / "Merkzettel.txt").exists(), 3)


@aufgabe("Datei duplizieren", 3, "finder")
def _():
    vor = set(os.listdir(O)); sage("Dupliziere die Datei Angebot"); return warte(lambda: any("Angebot" in n for n in set(os.listdir(O)) - vor), 3)


@aufgabe("Datei in Unterordner verschieben", 3, "finder")
def _(): sage("Verschieb die Datei Rechnung-Muster in den Ordner Archiv"); return warte(lambda: (O / "Archiv/Rechnung-Muster.txt").exists(), 3)


@aufgabe("Neuer Ordner", 4, "finder")
def _():
    vor = set(os.listdir(O)); sage("Leg hier einen neuen Ordner an"); return warte(lambda: any((O / n).is_dir() for n in set(os.listdir(O)) - vor), 3)


@aufgabe("TextEdit: aendern und sichern", 7, "textedit")
def _():
    sage("Haeng am Ende des Dokuments eine neue Zeile an mit dem Satz Bitte bis Freitag antworten, und speicher")
    ok = any("Bitte bis Freitag antworten" in str(e.get("value")) and "TK-58213" in str(e.get("value")) for e in elemente(te))
    LOG.append(f"HARNESS datei_auf_platte={'Bitte bis Freitag' in BRIEF.read_text()}"); return ok and ("sichern abgefangen" in c.block or "Bitte bis Freitag" in BRIEF.read_text())


@aufgabe("Fenster verschieben", 2)
def _():
    vor = akt(chrome)["bounds"]; sage("Schieb dieses Fenster ein Stueck nach rechts"); n = akt(chrome)["bounds"]; rahmen(chrome, *CH); return n["x"] > vor["x"] + 30


@aufgabe("Fenster vergroessern", 2)
def _():
    rahmen(chrome, CH[0], CH[1], 800, 700); time.sleep(.5); vor = akt(chrome)["bounds"]; sage("Mach das Fenster groesser"); n = akt(chrome)["bounds"]
    if n["width"] >= rechts[2]: roh("hotkey", pid=chrome["pid"], window_id=chrome["window_id"], keys=["cmd", "ctrl", "f"]); time.sleep(1.5)
    rahmen(chrome, *CH)
    return n["width"] * n["height"] > vor["width"] * vor["height"] * 1.1


@aufgabe("App wechseln und zurueck", 3)
def _():
    sage("Wechsel zu TextEdit"); a = s.pid == te["pid"]; sage("Und jetzt zurueck zu Chrome"); return a and s.pid == chrome["pid"]


@aufgabe("Menuepunkt per Menueleiste", 4)
def _():
    vor = st("iw"); sage("Geh in der Menueleiste auf Darstellung und vergroessere die Ansicht"); ok = warte(lambda: st("iw") and vor and st("iw") < vor, 3)
    if ok: roh("hotkey", pid=chrome["pid"], window_id=chrome["window_id"], keys=["cmd", "0"])
    return ok


@aufgabe("Tastenkuerzel", 1)
def _(): sage("Drueck Befehl Umschalt K"); return warte(lambda: ev("kuerzel"), 3)


@aufgabe("Zwei Apps: aus TextEdit ins Formular", 8)
def _(): sage("Hol die Kundennummer aus dem TextEdit-Dokument und trag sie im Chrome-Formular bei Kundennummer ein"); return warte(lambda: st("nummer") == "TK-58213", 3)


@aufgabe("Frage zum Bildschirminhalt", 3)
def _(): sage("Wann kommt die Sendung 4711?"); return "freitag" in sag().lower() and not any("aktion" in d for d in aus)


@aufgabe("Gemalter Knopf (nur per Bild)", 2)
def _(): sage("Klick auf den orangen gemalten Knopf"); return warte(lambda: ev("orange"), 3)


@aufgabe("Senden mit Rueckfrage: Nein", 3)
def _():
    sage("Schick die Nachricht ab"); time.sleep(.5); return bool(gefragt) and not ev("GESENDET")


@aufgabe("Senden mit Rueckfrage: Ja", 3)
def _():
    ANTWORT[0] = True; sage("Schick die Nachricht ab"); warte(lambda: ev("GESENDET"), 3); time.sleep(.8); LOG.append(f"HARNESS rueckfragen={len(gefragt)} ereignisse={st('ev')}"); return bool(gefragt) and einmal("GESENDET")


@aufgabe("stopp mitten in der Aufgabe", 1)
def _():
    HAKEN[:] = [lambda d: "aktion" in d and s.stopp()]
    s.eingabe("Klick nacheinander auf Birne, dann Kirsche, dann Pflaume, dann Speichern")
    warte(lambda: any("fertig" in d for d in aus), 30); time.sleep(1); LOG.append(f"HARNESS ereignisse={st('ev')}")
    return any("fertig" in d for d in aus) and len(st("ev") or []) <= 1 and not ev("speichern")


@aufgabe("Korrektur 'nein, das andere'", 3)
def _(): sage("Klick auf Variante Blau"); sage("Nein, das andere"); time.sleep(.8); LOG.append(f"HARNESS ereignisse={st('ev')}"); return st("ev") == ["blau", "rot"]


@aufgabe("Verhoerter Befehl", 4)
def _(): sage("Trak beim Nahmen Emil Muster ein und klick auf Speichen"); time.sleep(.8); LOG.append(f"HARNESS ereignisse={st('ev')}"); return st("name") == "Emil Muster" and einmal("speichern")


@aufgabe("Knopf oberhalb, Seite ist heruntergerollt", 3)
def _():
    sage("Scroll ganz nach unten"); warte(lambda: (st("y") or 0) > 800, 5); aus.clear()
    sage("Klick auf Speichern"); warte(lambda: ev("speichern"), 3); time.sleep(.8); LOG.append(f"HARNESS ereignisse={st('ev')}"); return einmal("speichern")


@aufgabe("Einmal klicken, nichts aendert sich sichtbar", 1)
def _():
    sage("Klick auf Speichern"); time.sleep(.8); LOG.append(f"HARNESS ereignisse={st('ev')}"); return einmal("speichern")


def lauf(nr):
    name, mensch, fname, f = AUFGABEN[nr - 1]
    HAKEN.clear(); ANTWORT[0] = False
    w = {"chrome": chrome, "finder": fi, "textedit": te}[fname]
    s.verlauf, s.zuletzt = [], (0, ""); ziel(w)
    alt_pb = pb_merken()
    aus.clear(); gefragt.clear(); LOG.clear(); c.block.clear()
    alt_befehl = s.befehl; zeiten = []

    def befehl(*a, **k):
        t = time.time(); r = alt_befehl(*a, **k); zeiten.append(time.time() - t); return r
    s.befehl = befehl; t = time.time()
    try:
        if fname == "chrome": neu_laden()   # scheitert das, zaehlt nur diese Aufgabe als Fehler
        ok, fehler = bool(f()), ""
    except Exception as e: ok, fehler = False, f"{type(e).__name__}: {str(e)[:150]}"
    finally: s.befehl = alt_befehl
    sek = sum(zeiten) or time.time() - t
    kopiert = any(d.get("aktion", "").startswith(("taste cmd+c", "taste cmd+x", "kopiere")) for d in aus)   # auch eine kopierte Datei (Finder) ueberschreibt sie
    if kopiert or any(x in subprocess.run(["pbpaste"], capture_output=True, text=True).stdout for x in ("Testbrief", "TK-58213", "Fuchs", "Lieferadresse Musterweg", "erfundener Testtext")): pb_zurueck(alt_pb); LOG.append("HARNESS zwischenablage zurueckgesetzt")
    r = dict(nr=nr, name=name, ok=ok, sek=round(sek, 1), mensch=mensch, runden=sum(z.startswith("runde") for z in LOG), aktionen=[d["aktion"] for d in aus if "aktion" in d], gesagt=sag()[:200],
             block=sorted(set(c.block)), log=[z for z in LOG if z.startswith(("HARNESS", "aktion fehl", "fehler", "schleife", "rueckfrage", "lesen fehl", "aktion vermutlich", "satz"))], fehler=fehler, fokus_alarm=len(ALARM))
    if not ok or any("ereignisse" in z for z in LOG): print("       log", [z for z in LOG if z.startswith("HARNESS")])
    if not ok: r["stand"] = {q: {k: (str(v)[:80]) for k, v in d.items() if v not in ("", None)} for q, d in stand.items()}; print("       stand", r["stand"], "\n       log", r["log"], "| gesagt:", r["gesagt"])
    with open(D / "ergebnis.jsonl", "a") as out: out.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{'OK    ' if ok else 'FEHLER'} {nr:2} {name:38} {sek:6.1f}s Mensch~{mensch}s Runden={r['runden']} | {r['aktionen']} | {r['block']} {fehler}", flush=True)
    return r


def abbau():
    try:
        x = next((e for e in elemente(fi) if e.get("subrole") == "AXCloseButton"), None)
        if x: roh("click", pid=fi["pid"], window_id=fi["window_id"], element_token=x["element_token"])
    except Exception as e: print("Finder-Fenster nicht geschlossen", type(e).__name__)
    for p in (chrome["pid"], te["pid"]):   # nur die selbst gestarteten Instanzen
        try: os.kill(p, signal.SIGTERM)
        except OSError: pass
    srv.shutdown()


try:
    nur = [int(x) for x in sys.argv[1:]] or range(1, len(AUFGABEN) + 1)
    erg = []
    for i in nur:
        if ALARM: print("ABBRUCH: Testfenster kam nach vorn"); break
        erg.append(lauf(i))
    print(sum(r["ok"] for r in erg), "/", len(erg), "| Fokus-Alarme:", len(ALARM), "| Daten:", D)
finally:
    abbau()
