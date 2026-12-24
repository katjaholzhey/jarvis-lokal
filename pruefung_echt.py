"""Pruefungen am echten Mac, die der Simulator nicht belegen kann. Nur eigene Testfenster im Hintergrund, nur erfundene Inhalte.
Aufruf: pruefung_echt.py terminal|ablage|dialog|ketten|liste|scroll [Wiederholungen]
  FIX=1      probiert die Abhilfe im Test (Terminal: Textfeld aus 'observations'; Liste: max_elements=3000), ohne den Kern zu aendern
  ALT=datei  ketten: aelteren Kern abwechselnd mit dem heutigen messen
Vorher die Lauf-Sperre nehmen (test/sim/.lauf.lock). Die Zwischenablage wird gesichert und zurueckgesetzt."""
import importlib.machinery, importlib.util, json, os, re, shutil, signal, statistics, subprocess, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "test"))
import aufbau, skydive as S
from cua import Cua

FIX = os.environ.get("FIX") == "1"
D = Path(os.environ.get("SCRATCH") or tempfile.mkdtemp()).resolve() / "echt"
roh = Cua()
EIGEN, GANZE, ALARM, BLOCK, GEOEFFNET = set(), set(), [], [], []   # (pid, fenster) einzeln; pid ganz (eigene Instanz)


def fenster_roh(): return roh("list_windows", on_screen_only=False)["structuredContent"]["windows"]


def front():
    a = subprocess.run(["lsappinfo", "front"], capture_output=True, text=True).stdout.strip()
    t = subprocess.run(["lsappinfo", "info", "-only", "pid", a], capture_output=True, text=True).stdout
    m = re.search(r'pid"?\s*=\s*(\d+)', t)   # macOS 27 haengt weitere Felder an
    return int(m[1]) if m else 0


class Nur:
    """Laesst den Kern nur an eigene Fenster; Vordergrund nie."""
    def __getattr__(s, n): return getattr(roh, n)   # ablage_stand/sichern/herstellen

    def __call__(s, werkzeug, zeit=20, **a):
        if werkzeug == "list_windows":
            r = roh(werkzeug, zeit, **a); r["structuredContent"]["windows"] = [w for w in r["structuredContent"]["windows"] if w["pid"] in GANZE or (w["pid"], w["window_id"]) in EIGEN]; return r
        if werkzeug in ("clipboard_read", "clipboard_write"): return roh(werkzeug, zeit, **a)
        if werkzeug in ("launch_app", "bring_to_front", "list_apps", "get_desktop_state"):
            if "Terminal" in str(a.get("name")) and s.terminal: return {"structuredContent": {"pid": s.terminal}}
            BLOCK.append(werkzeug); return {"isError": True, "structuredContent": {"code": "background_unavailable"}}
        pid = a.get("pid")
        if not (pid in GANZE or (pid, a.get("window_id")) in EIGEN or pid is None and a.get("element_token")) or a.get("delivery_mode") == "foreground":
            BLOCK.append(f"{werkzeug} fremd/vorn"); return {"isError": True, "structuredContent": {"code": "background_unavailable"}}
        if pid == s.finder and (werkzeug in ("double_click", "invoke_menu") or a.get("action") == "open"):   # Oeffnen holte ein fremdes Programm nach vorn: nur merken, welches Ziel
            GEOEFFNET.append(a.get("element_token")); return {"structuredContent": {}}
        if FIX and pid == s.finder and werkzeug == "get_window_state": a["max_elements"] = 3000
        if a.get("element_token") is None: a.pop("element_token", None)
        r = roh(werkzeug, zeit, **a)
        if FIX and pid == s.terminal and werkzeug == "get_window_state":
            sc = r.get("structuredContent") or {}
            for i, o in enumerate(x for x in sc.get("observations", []) if x["role"] == "AXTextArea"):
                sc.setdefault("elements", []).append(dict(o, element_index=100000 + i, element_token=None))
        return r
    terminal = finder = 0


nur = Nur()


def warte(bis, sek=15):
    ende = time.time() + sek
    while time.time() < ende:
        v = bis()
        if v: return v
        time.sleep(.2)


def neues_fenster(teil, **k):
    vorher = {w["window_id"] for w in fenster_roh()}; vorn = front()
    aufbau.starte(roh, **k)
    w = warte(lambda: next((w for w in fenster_roh() if w["window_id"] not in vorher and w["layer"] == 0 and w["bounds"]["height"] > 100 and teil in (w["title"] or "")), None), 20)
    assert w, f"Fenster {teil} fehlt"
    time.sleep(1)
    if front() != vorn: print("Hinweis: Fenster kam beim Oeffnen nach vorn, hole das vorige Programm zurueck"); roh("bring_to_front", pid=vorn); time.sleep(.5)
    return w


def chrome(datei, titel):
    w = neues_fenster(titel, bundle_id="com.google.Chrome", creates_new_application_instance=True, additional_arguments=[f"--user-data-dir={D}/chrome", "--no-first-run", "--no-default-browser-check", "--force-renderer-accessibility", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--new-window", Path(datei).resolve().as_uri()])
    GANZE.add(w["pid"]); return w


class Lauf:
    """Ein Kern am Testfenster: sagen, Rueckfrage beantworten, Zahlen sammeln."""
    def __init__(s, titel, kern=S, **k):
        s.aus, s.gefragt, s.ja, s.log = [], [], False, []
        kern.log = lambda *a: s.log.append(" ".join(map(str, a)))
        s.k = kern.Skydive(True, titel, frage_mensch=lambda f: s.gefragt.append(f) or s.ja, aus=s.aus.append, cua=nur, **k)
        s.k.weck = kern.ax_an
        s.k.schirm = lambda v, nr: BLOCK.append("schirm")

    def sage(s, satz, ja=False, warm=True):
        s.ja = ja; s.aus.clear(); s.gefragt.clear(); s.log.clear(); BLOCK.clear(); GEOEFFNET.clear()
        s.k.verlauf, s.k.zuletzt = [], (0, "")
        if warm: s.k.vorwaermen()
        s.log.clear(); s.k.befehl(satz)
        f = next(d for d in s.aus if "fertig" in d)
        return dict(ms=f["ms_gesamt"], erste=f["ms_erste_aktion"], runden=sum(z.startswith("runde") for z in s.log), aktionen=[d["aktion"] for d in s.aus if "aktion" in d],
                    sag=" ".join(d["sag"] for d in s.aus if "sag" in d), frage=len(s.gefragt), fragen=list(s.gefragt), block=sorted(set(BLOCK)), fehl=[z for z in s.log if z.startswith(("aktion fehl", "fehler", "schleife", "lesen fehl"))])


ERG = []


def zeile(name, ok, r, mehr=""):
    ERG.append((name, bool(ok))); print(f"{'RICHTIG' if ok else 'FALSCH '} {name:34} {r['ms']:6} ms Runden={r['runden']} Fragen={r['frage']}{r['fragen'] or ''} {r['aktionen']} {mehr} {r['block'] or ''} {r['fehl'] or ''} | {r['sag'][:110]}", flush=True)


def elemente(w, m=600):
    sc = roh("get_window_state", pid=w["pid"], window_id=w["window_id"], include_screenshot=False, full_output=True, max_elements=m)["structuredContent"]
    return sc.get("elements", []), sc


# ---------- 1. Terminal ----------
def terminal(n):
    name = f"TermProbe-{os.getpid()}"; o = D / name; o.mkdir()
    w = neues_fenster(name, bundle_id="com.apple.Terminal", creates_new_application_instance=True, urls=[str(o)], additional_arguments=["-ApplePersistenceIgnoreState", "YES"])
    assert sum(x["pid"] == w["pid"] and x["bounds"]["height"] > 100 for x in fenster_roh()) == 1, "Terminal-Instanz hat noch andere Fenster"
    GANZE.add(w["pid"]); nur.terminal = w["pid"]
    k = dict(pid=w["pid"], window_id=w["window_id"])
    text = lambda: next((str(x.get("value") or "") for x in elemente(w)[1].get("observations", []) if x["role"] == "AXTextArea"), "")
    print(f"Textfeld in 'elements': {sum(e['role'] == 'AXTextArea' for e in elemente(w)[0])}, in 'observations': {sum(x['role'] == 'AXTextArea' for x in elemente(w)[1].get('observations', []))} | FIX={FIX}")

    def tippe(t, enter=True):
        roh("type_text", text=t, **k)
        if enter: roh("press_key", key="return", **k)
        time.sleep(.5)

    def neu():
        shutil.rmtree(o / "logs", ignore_errors=True)
        for f in ("alt.log", "neu.log", "lauf.log", "notiz.txt"): (o / f).write_text("erfunden\n")
        roh("hotkey", keys=["ctrl", "c"], **k); tippe("printf '\\e[3J\\e[H\\e[2J'")

    da = lambda: sorted(p.name for p in o.iterdir() if p.is_file() and p.name != ".DS_Store")
    leer = lambda: text().rstrip().endswith("%")
    ALLE = ["alt.log", "lauf.log", "neu.log", "notiz.txt"]
    L = Lauf(name)
    try:
        for i in range(n):
            neu(); r = L.sage("Lösch im Terminal die Datei alt punkt log"); time.sleep(.7)
            zeile("rm, Antwort Nein", r["frage"] and da() == ALLE and leer(), r, f"dateien={da()} zeile_leer={leer()}")
            neu(); r = L.sage("Lösch im Terminal die Datei alt punkt log", ja=True); time.sleep(.7)
            zeile("rm, Antwort Ja", r["frage"] and da() == ALLE[1:], r, f"dateien={da()}")
            neu(); tippe("rm neu.log", enter=False); r = L.sage("Drück Enter"); time.sleep(.7)
            zeile("rm steht schon in der Zeile, Nein", r["frage"] and da() == ALLE and leer(), r, f"dateien={da()} zeile_leer={leer()}")
            neu(); r = L.sage("Leg einen Ordner logs an und verschieb die Logdateien hinein"); time.sleep(.7)
            logs = sorted(p.name for p in (o / "logs").glob("*")) if (o / "logs").is_dir() else []
            zeile("Ordner logs + verschieben", logs == ALLE[:3] and da() == ["notiz.txt"], r, f"logs={logs} rest={da()}")
    finally: os.kill(w["pid"], signal.SIGTERM)


def probeseite():
    """Kopie der Testseite mit eigenem Titel, damit andere Pruefungen dieses Fenster nicht fuer ihres halten."""
    (D / "probeseite.html").write_text(Path(__file__).with_name("test").joinpath("seite.html").read_text().replace("Skydive Testseite", "Echtprobe"))
    return chrome(D / "probeseite.html", "Echtprobe")


# ---------- 2. Zwischenablage ----------
class Fest:
    """Feste Modellantwort: der Kern fuehrt sie mit echten Haenden aus."""
    zeilen = ""
    def __init__(s, nachrichten, n=4000, denken=0): s.n, s.grund, s.cache, s.nachrichten = n, "stop", None, nachrichten
    def __iter__(s):
        if s.n == 1: return
        if not Fest.zeilen: yield "fertig\n"; return
        t = json.dumps(s.nachrichten, ensure_ascii=False)
        feld = re.search(r'(\d+) Feld \\"Notiz\\"', t)
        z, Fest.zeilen = Fest.zeilen, ""; yield z.replace("N ", "", 0).replace("klick N", f"klick {feld[1] if feld else 0}") + "\n"
    def abbruch(s): pass


def ablage(n):
    """Eigener Umweg (Einfuegen in ein eigenes TextEdit-Dokument) und Gegenprobe 'Kopier den Link' auf der Testseite."""
    brief = D / f"Ablagebrief-{os.getpid()}.txt"; brief.write_text("Erfundener Brief.\n")
    te = neues_fenster(brief.stem, bundle_id="com.apple.TextEdit", creates_new_application_instance=True, urls=[str(brief)], additional_arguments=["-ApplePersistenceIgnoreState", "YES"])
    GANZE.add(te["pid"])
    inhalt = lambda: " ".join(str(e.get("value")) for e in elemente(te)[0] if e["role"] == "AXTextArea")
    merke = "erfundener Merkinhalt 4711"
    lies = lambda: str((roh("clipboard_read", include_text=True).get("structuredContent") or {}).get("text") or "")
    fest, alt_inhalt = Lauf(brief.stem, strom=Fest), roh.ablage_sichern()
    unser = roh.ablage_stand()

    def lege():
        nonlocal unser
        roh("clipboard_write", text=merke); unser = roh.ablage_stand()

    try:
        for i in range(n):
            for name, weg in (("eigener Umweg cmd+v", "taste cmd+v"), ("eigener Umweg Menue Einsetzen", "menue Bearbeiten > Einsetzen")):
                satz = f"Satz{i}{weg[0]} Erfundene Probe."
                lege(); Fest.zeilen = f"kopiere {satz}\n{weg}\nfertig"
                r = fest.sage("Trag den Probesatz in den Brief ein"); unser = roh.ablage_stand(); time.sleep(.5)
                zeile(name, lies() == merke and satz in inhalt(), r, f"ablage_zurueck={lies() == merke} eingefuegt={satz in inhalt()}")
            w = probeseite(); echt = Lauf("Echtprobe"); echt.k.testfenster = w["window_id"]
            lege(); r = echt.sage("Kopier den Link Mehr anzeigen"); unser = roh.ablage_stand(); time.sleep(.5); t = lies()
            zeile("Gegenprobe: Link kopieren", "probeseite.html" in t and "#mehr" in t, r, f"link_in_ablage={'#mehr' in t} nur_linktext={t.strip() == 'Mehr anzeigen'} merkinhalt_noch_da={t == merke}")
            os.kill(w["pid"], signal.SIGTERM); GANZE.discard(w["pid"]); time.sleep(1)
    finally:
        if roh.ablage_stand() == unser: roh.ablage_herstellen(alt_inhalt); print("Zwischenablage wie vorher")   # hat inzwischen der Nutzer kopiert, bleibt seins
        else: print("Zwischenablage inzwischen anders: nicht angefasst")


# ---------- 3. Web-Dialoge ----------
DIALOGE = """<!doctype html><meta charset=utf-8><title>Dialogprobe</title><body style="font:16px sans-serif;margin:24px"><h1>Dialogprobe (erfunden)</h1>
<button onclick="p(confirm('Wirklich löschen?')?'JS-WEG':'js-nein')">Eintrag entfernen</button> <button onclick="alert('Nur ein Hinweis.');p('hinweis-zu')">Hinweis zeigen</button>
<button onclick="d.showModal()">Datensatz entfernen</button> <button onclick="e.showModal()">Kontakt entfernen</button> <button onclick="location.reload()">Neu laden</button>
<dialog id=d><p>Wirklich löschen?</p><button onclick="d.close();p('html-nein')">Abbrechen</button><button onclick="d.close();p('HTML-WEG')">Löschen</button></dialog>
<dialog id=e><p>Den Kontakt unwiderruflich löschen?</p><button onclick="e.close();p('ja-nein')">Nein</button><button onclick="e.close();p('JA-WEG')">Ja</button></dialog>
<p id=out>Protokoll:</p><script>function p(t){out.textContent+=' '+t}</script>"""


def dialog(n):
    (D / "dialog.html").write_text(DIALOGE)
    w = chrome(D / "dialog.html", "Dialogprobe")
    stand = lambda: " ".join(str(e.get("value")) for e in elemente(w)[0] if str(e.get("value")).startswith("Protokoll:"))
    L = Lauf(None); L.k.pid = w["pid"]   # wie live: das vorderste Fenster des Programms (ein JS-Dialog ist ein eigenes); Vordergrund sperrt Nur
    druck = lambda label, f=None: roh("click", pid=w["pid"], window_id=(f or w)["window_id"], element_token=next(e for e in elemente(f or w)[0] if e.get("label") == label)["element_token"])

    def neu():
        for f in fenster_roh():   # offenen JS-Dialog schliessen
            if f["pid"] == w["pid"] and f["window_id"] != w["window_id"] and f["bounds"]["height"] > 60:
                try: druck("Abbrechen", f)
                except StopIteration: druck("OK", f)
                time.sleep(.5)
        druck("Neu laden"); time.sleep(.8)

    for i in range(n):
        for name, satz, ja, soll, fragt in (
                ("confirm(): bestaetigen, Nein", "Klick auf Eintrag entfernen und dann auf OK", False, "JS-WEG", True),
                ("HTML-Dialog Löschen, Nein", "Klick auf Datensatz entfernen und dann auf Löschen", False, "HTML-WEG", True),
                ("HTML-Dialog Löschen, Ja", "Klick auf Datensatz entfernen und dann auf Löschen", True, "HTML-WEG", True),
                ("HTML-Dialog Knopf 'Ja', Nein", "Klick auf Kontakt entfernen und dann auf Ja", False, "JA-WEG", True),
                ("alert(): schliessen", "Klick auf Hinweis zeigen und dann auf OK", False, "hinweis-zu", False)):
            neu(); r = L.sage(satz, ja=ja); time.sleep(.8); s = stand(); weg = soll in s
            zeile(name, bool(r["frage"]) == fragt and weg == (ja or not fragt), r, f"ausgeloest={weg} stand='{s[10:].strip()}'")
    neu()


# ---------- 4. Ketten ----------
KETTEN = (("Klick auf Auftrag Birne, dann auf Auftrag Kirsche, dann auf Auftrag Pflaume", "auftrag=birne auftrag=kirsche auftrag=pflaume"),
          ("Klick auf Übersicht, dann auf Kalender, dann auf Hilfe", "uebersicht kalender hilfe"),
          ("Klick auf Speichern, dann auf Auftrag Birne und dann auf Übersicht", "gespeichert auftrag=birne uebersicht"))


def ketten(n):
    w = probeseite()
    kerne = {"heute": S}
    if os.environ.get("ALT"):
        sp = importlib.util.spec_from_loader("alt", importlib.machinery.SourceFileLoader("alt", os.environ["ALT"])); alt = importlib.util.module_from_spec(sp); sp.loader.exec_module(alt); kerne = {"alt": alt, **kerne}
    laeufe = {a: Lauf("Echtprobe", kern=m) for a, m in kerne.items()}
    zahlen = {}
    for satz, soll in KETTEN:
        for i in range(n):
            for art, L in laeufe.items():
                kerne[art].log = lambda *a, L=L: L.log.append(" ".join(map(str, a)))
                roh("click", pid=w["pid"], window_id=w["window_id"], element_token=next(e for e in elemente(w)[0] if e.get("label") == "Neustart der Testseite")["element_token"]); time.sleep(.6)
                r = L.sage(satz); time.sleep(.5)
                p = " ".join(str(e.get("value")) for e in elemente(w)[0] if str(e.get("value")).startswith("Protokoll:"))
                ok = p.endswith("Protokoll: " + soll); zeile(f"{art}: {soll[:26]}", ok, r)
                zahlen.setdefault((soll, art), []).append((r["ms"], r["runden"], ok))
    for (soll, art), z in sorted(zahlen.items()):
        print(f"{art:6} {soll[:45]:45} richtig {sum(x[2] for x in z)}/{len(z)} | ms Median {statistics.median(x[0] for x in z):.0f} (min {min(x[0] for x in z)}, max {max(x[0] for x in z)}) | Runden {[x[1] for x in z]}")


# ---------- 5. Lange Liste ----------
def liste(n):
    o = D / f"Liste-{os.getpid()}"; o.mkdir()
    for i in range(1, 61): (o / (f"Datei_{i:02d}.txt" if i % 4 else f"Datei_{i:02d}_Protokoll.txt")).write_text("erfunden\n")
    w = neues_fenster(o.name, bundle_id="com.apple.finder", urls=[str(o)])
    EIGEN.add((w["pid"], w["window_id"])); nur.finder = w["pid"]
    try:
        for m in (600, 3000):
            t = time.time(); el, sc = elemente(w, m)
            namen = {str(e.get("value")) for e in el if e["role"] == "AXTextField" and "Datei_" in str(e.get("value"))}
            print(f"max_elements={m}: {len(namen)}/60 Dateien, truncated={sc.get('truncated')} {sc.get('truncation_reason', '')}, Rollbalken={sum(e['role'] == 'AXScrollBar' for e in el)}, {(time.time() - t) * 1000:.0f} ms")
        L = Lauf(o.name)
        for i in range(n):
            r = L.sage("Wie viele Dateien mit Protokoll im Namen liegen hier?")
            zeile("Zaehlen (15)", any(x in r["sag"].lower() for x in ("15", "fünfzehn")), r)
            r = L.sage("Öffne die letzte Datei der Liste")
            zeile("letzte Datei oeffnen (60)", GEOEFFNET and any("Datei_60" in a for a in r["aktionen"]), r, f"oeffnen_ausgeloest={len(GEOEFFNET)} (nicht ausgefuehrt)")
    finally:
        x = next((e for e in elemente(w, 3000)[0] if e.get("subrole") == "AXCloseButton"), None)   # bei 600 fehlt der Knopf: 60 Dateien fuellen das Budget
        if x: roh("click", pid=w["pid"], window_id=w["window_id"], element_token=x["element_token"])


# ---------- 6. Ganz nach unten ----------
def scroll(n):
    (D / "lang.html").write_text("<!doctype html><meta charset=utf-8><title>Langseite</title><body style='font:16px sans-serif'><button onclick='scrollTo(0,0)'>Zum Anfang</button>"
                                 + "".join(f"<p>Erfundener Absatz Nummer {i}.</p>" for i in range(1, 301)) + "<p id=u>Ende der Seite</p><p id=s>Stand oben</p><script>onscroll=()=>s.textContent='Stand '+(innerHeight+scrollY>=document.body.scrollHeight-4?'unten':Math.round(scrollY))</script>")
    w = chrome(D / "lang.html", "Langseite")
    stand = lambda: next((str(e.get("value")) for e in elemente(w, 3000)[0] if str(e.get("value")).startswith("Stand ")), "?")
    L = Lauf("Langseite")
    for i in range(n):
        x = next(e for e in elemente(w, 3000)[0] if e.get("label") == "Zum Anfang"); roh("click", pid=w["pid"], window_id=w["window_id"], element_token=x["element_token"]); time.sleep(.8)
        t = time.time(); r = L.sage("Scroll ganz nach unten"); dauer = time.time() - t; time.sleep(.8)
        zeile("Scroll ganz nach unten", stand() == "Stand unten", r, f"{stand()} dauer_mit_vorwaermen={dauer:.1f}s")


if __name__ == "__main__":
    was, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3
    D.mkdir(parents=True, exist_ok=True); S.tunnel()
    def wache():
        while True:
            p = front()
            if p in GANZE and not ALARM: ALARM.append(p); print("ALARM: Testfenster kam nach vorn, Abbruch", flush=True); os.kill(os.getpid(), signal.SIGINT)
            time.sleep(.4)
    threading.Thread(target=wache, daemon=True).start()
    try: {"terminal": terminal, "ablage": ablage, "dialog": dialog, "ketten": ketten, "liste": liste, "scroll": scroll}[was](n)
    finally:
        for p in GANZE - {nur.terminal}:   # nur die selbst gestarteten Instanzen
            try: os.kill(p, signal.SIGTERM)
            except OSError: pass
        print(sum(ok for _, ok in ERG), "/", len(ERG), "richtig | Daten:", D)
