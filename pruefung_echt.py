"""Pruefungen am echten Mac, die der Simulator nicht belegen kann. Nur eigene Testfenster im Hintergrund, nur erfundene Inhalte.
Aufruf: pruefung_echt.py terminal|ablage|dialog|ketten|liste|scroll|mehr|symbole|suche|grenzen [Wiederholungen]
  FIX=1      probiert die Abhilfe im Test (Terminal: Textfeld aus 'observations'; Liste: max_elements=3000), ohne den Kern zu aendern
  ALT=datei  ketten: aelteren Kern abwechselnd mit dem heutigen messen
Vorher die Lauf-Sperre nehmen (test/sim/.lauf.lock). Die Zwischenablage wird gesichert und zurueckgesetzt."""
import importlib.machinery, importlib.util, json, os, re, shutil, signal, statistics, subprocess, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "test"))
import aufbau, skydive as S
skydive = S
from cua import Cua

FIX = os.environ.get("FIX") == "1"
D = Path(os.environ.get("SCRATCH") or tempfile.mkdtemp()).resolve() / "echt"
roh = Cua()
EIGEN, GANZE, ALARM, BLOCK, GEOEFFNET, WAHL, DAUER = set(), set(), [], [], [], [], set()   # (pid, fenster) einzeln; pid ganz (eigene Instanz)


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
        if FIX and pid == s.finder and (pid, a.get("window_id")) in EIGEN and werkzeug == "click" and a.get("modifier"):   # Abhilfe: Auswahl ueber Bedienungshilfen statt Klick mit Taste im Vordergrund
            return waehle(a)
        if not (pid in GANZE or (pid, a.get("window_id")) in EIGEN or pid is None and a.get("element_token")) or a.get("delivery_mode") == "foreground":
            BLOCK.append(f"{werkzeug} fremd/vorn"); return {"isError": True, "structuredContent": {"code": "background_unavailable"}}
        if pid == s.finder and (werkzeug in ("double_click", "invoke_menu") or a.get("action") == "open"):   # Oeffnen holte ein fremdes Programm nach vorn: nur merken, welches Ziel
            GEOEFFNET.append(a.get("element_token")); return {"structuredContent": {}}
        if FIX and pid == s.finder and werkzeug == "get_window_state": a["max_elements"] = 3000
        if pid == s.finder and s.ordner and werkzeug in ("hotkey", "press_key", "type_text", "set_value", "drag"):   # Tasten nur, solange das Fenster nachweislich den eigenen Testordner zeigt
            titel = next((w.get("title") for w in fenster_roh() if w["window_id"] == a.get("window_id")), None)
            if titel not in s.ordner: BLOCK.append(f"{werkzeug} fremder Ordner"); return {"isError": True, "structuredContent": {"code": "background_unavailable"}}
        if a.get("element_token") is None: a.pop("element_token", None)
        r = roh(werkzeug, zeit, **a)
        if FIX and pid == s.terminal and werkzeug == "get_window_state":
            sc = r.get("structuredContent") or {}
            for i, o in enumerate(x for x in sc.get("observations", []) if x["role"] == "AXTextArea"):
                sc.setdefault("elements", []).append(dict(o, element_index=100000 + i, element_token=None))
        return r
    terminal = finder = 0
    ordner = set()   # Fenstertitel eigener Testordner


nur = Nur()


def waehle(a):
    """+cmd nimmt die Zeile an der Stelle dazu (+shift: den Bereich) ueber AXSelectedRows: im Hintergrund, ohne Klick. Nur Listendarstellung."""
    import ctypes; from ctypes import byref, c_void_p, c_long, c_uint32, c_char_p, c_int
    A = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"); CF = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    for f, r, t in (("CFStringCreateWithCString", c_void_p, [c_void_p, c_char_p, c_uint32]), ("CFArrayGetCount", c_long, [c_void_p]), ("CFArrayGetValueAtIndex", c_void_p, [c_void_p, c_long]),
                    ("CFArrayCreate", c_void_p, [c_void_p, c_void_p, c_long, c_void_p]), ("CFStringGetCString", ctypes.c_bool, [c_void_p, c_char_p, c_long, c_uint32])):
        g = getattr(CF, f); g.restype, g.argtypes = r, t
    A.AXUIElementCreateApplication.restype = c_void_p; A.AXUIElementCreateApplication.argtypes = [c_int]
    A.AXUIElementCopyAttributeValue.argtypes = A.AXUIElementSetAttributeValue.argtypes = [c_void_p] * 3; A.AXValueGetValue.argtypes = [c_void_p, c_uint32, c_void_p]
    S_ = lambda t: CF.CFStringCreateWithCString(None, t.encode(), 0x08000100)

    def hole(e, n):
        v = c_void_p(); return None if A.AXUIElementCopyAttributeValue(e, S_(n), byref(v)) else v.value

    def liste(e, n):
        v = hole(e, n); return [CF.CFArrayGetValueAtIndex(v, i) for i in range(CF.CFArrayGetCount(v))] if v else []

    def wert(e, n):
        v = hole(e, n); b = ctypes.create_string_buffer(200); return b.value.decode() if v and CF.CFStringGetCString(v, b, 200, 0x08000100) else ""

    def paar(e, n, art):
        p = (ctypes.c_double * 2)(); A.AXValueGetValue(hole(e, n), art, p); return p[0], p[1]

    def baum(e, t=0):
        yield e
        if t < 12:
            for k in liste(e, "AXChildren"): yield from baum(k, t + 1)
    w = next(x for x in fenster_roh() if x["window_id"] == a["window_id"]); b = w["bounds"]
    px = roh("get_window_state", pid=a["pid"], window_id=a["window_id"], include_accessibility_tree=False, screenshot_format="jpeg", max_image_dimension=skydive.BILD_MAX)["structuredContent"]["screenshot_width"]
    y = b["y"] + a["y"] * b["width"] / px
    fw = next(x for x in liste(A.AXUIElementCreateApplication(a["pid"]), "AXWindows") if wert(x, "AXTitle") == w["title"])
    tabelle = next(x for x in baum(fw) if wert(x, "AXRole") == "AXOutline" and wert(x, "AXDescription") != "Seitenleiste")
    reihen = liste(tabelle, "AXRows"); oben = [paar(r, "AXPosition", 1)[1] for r in reihen]
    ziel = next((i for i, r in enumerate(reihen) if oben[i] <= y < oben[i] + paar(r, "AXSize", 2)[1]), None)
    if ziel is None: return {"isError": True, "structuredContent": {"code": "element_outside_target_window"}}
    weg = [paar(r, "AXPosition", 1)[1] for r in liste(tabelle, "AXSelectedRows")]; sind = [i for i, o in enumerate(oben) if o in weg]
    neu = sorted({*sind, ziel}) if "shift" not in a["modifier"] or not sind else list(range(min(sind[0], ziel), max(sind[-1], ziel) + 1))
    arr = (c_void_p * len(neu))(*[reihen[i] for i in neu]); cb = c_void_p.in_dll(CF, "kCFTypeArrayCallBacks")
    code = A.AXUIElementSetAttributeValue(tabelle, S_("AXSelectedRows"), CF.CFArrayCreate(None, arr, len(neu), ctypes.addressof(cb)))
    WAHL.append((len(neu), code)); return {"structuredContent": {"effect": "confirmed"}}


def zu(w):
    """Eigenes Finder-Fenster schliessen. Mit langer Lesefrist: sonst fehlt der Knopf in abgeschnittenen Listen und das Fenster bleibt offen."""
    x = next((e for e in roh("get_window_state", pid=w["pid"], window_id=w["window_id"], include_screenshot=False, full_output=True, max_elements=3000, timeout_ms=10000)["structuredContent"].get("elements", []) if e.get("subrole") == "AXCloseButton"), None)
    if x: roh("click", pid=w["pid"], window_id=w["window_id"], element_token=x["element_token"])
    time.sleep(.5)
    if not any(f["window_id"] == w["window_id"] for f in fenster_roh()): EIGEN.discard((w["pid"], w["window_id"]))
    else: print("Fenster nicht geschlossen:", w["title"])


def schliesse(w):
    if w["pid"] not in DAUER: os.kill(w["pid"], signal.SIGTERM); GANZE.discard(w["pid"]); time.sleep(1)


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


def chrome(datei, titel, frisch=False):
    """Das dauerhafte Test-Chrome (test/aufbau.py); frisch = eigene neue Instanz (holt Chrome rund 1 s nach vorn)."""
    if not frisch:
        w = aufbau.chrome(roh, Path(datei).resolve().as_uri(), titel); GANZE.add(w["pid"]); DAUER.add(w["pid"]); return w
    w = neues_fenster(titel, bundle_id="com.google.Chrome", creates_new_application_instance=True, additional_arguments=[f"--user-data-dir={D}/chrome", "--no-first-run", "--no-default-browser-check", "--force-renderer-accessibility", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--new-window", Path(datei).resolve().as_uri()])
    GANZE.add(w["pid"]); return w


class Lauf:
    """Ein Kern am Testfenster: sagen, Rueckfrage beantworten, Zahlen sammeln."""
    def __init__(s, titel, kern=S, **k):
        s.aus, s.gefragt, s.ja, s.log = [], [], False, []
        kern.log = lambda *a: s.log.append(" ".join(map(str, a)))
        s.k = kern.Skydive(True, titel, frage_mensch=lambda f: s.gefragt.append(f) or s.ja, aus=s.aus.append, cua=nur, **k)
        s.k.weck = kern.ax_an
        if hasattr(kern, "ax_waehle"): s.k.waehle = kern.ax_waehle   # +cmd im Hintergrund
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
            schliesse(w)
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
                for knopf in ("Abbrechen", "OK"):   # andere Fenster des Test-Chrome haben keinen von beiden
                    try: druck(knopf, f); time.sleep(.5); break
                    except StopIteration: pass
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
    finally: zu(w)


# ---------- 7. Mehrere Dateien ----------
MEHR = (("Verschieb Alpha und Beta in den Ordner Ziel", {"Alpha.pdf", "Beta.pdf"}), ("Leg die drei PDFs in den Ordner Ziel", {"Alpha.pdf", "Beta.pdf", "Gamma.pdf"}),
        ("Markier Alpha und Beta und lösch sie", {"Alpha.pdf", "Beta.pdf"}))


def mehr(n):
    """Zwei oder drei Dateien zusammen am eigenen Finder-Fenster, nur im Hintergrund: was tut der Kern? Verschieben per Ziehen kommt dort nicht an."""
    alle = {"Alpha.pdf", "Beta.pdf", "Gamma.pdf", "Delta.txt", "Ziel"}
    for satz, soll in MEHR:
        for i in range(n):
            o = D / f"Mehr-{os.getpid()}-{len(ERG)}"; o.mkdir()
            for f in alle - {"Ziel"}: (o / f).write_text("erfunden\n")
            (o / "Ziel").mkdir()
            w = neues_fenster(o.name, bundle_id="com.apple.finder", urls=[str(o)])
            EIGEN.add((w["pid"], w["window_id"])); nur.finder = w["pid"]; nur.ordner = {o.name}
            try:
                L = Lauf(o.name); L.k.flug = D / "flug"
                WAHL.clear(); r = L.sage(satz); time.sleep(1)
                da = {p.name for p in o.iterdir()} - {".DS_Store"}; ziel = {p.name for p in (o / "Ziel").iterdir()} - {".DS_Store"}
                ok = da == alle - soll and (ziel == soll if "Ziel" in satz else not ziel)
                zeile(satz[:34], ok, r, f"weg={sorted(alle - da)} im_ziel={sorted(ziel)} gewaehlt_ueber_ax={WAHL}")
                print("    modell:", [x["modell"].strip().replace("\n", " / ")[:120] for x in json.loads(max((D / "flug").glob("*.json")).read_text())["runden"]][:8])
            finally:
                zu(w)


# ---------- 8. Symbolknoepfe ----------
SYMBOLE = (("Spring zum nächsten Titel", "naechster"), ("Spul vor", "vor"), ("Spring zurück", "zurueck"), ("Klick auf das Herz", "herz"), ("Klick auf den Stern", "stern"), ("Klick auf den Lautsprecher", "ton"),
            ("Klick auf den Knopf für den nächsten Titel", "naechster"), ("Klick auf den Vorspulen-Knopf", "vor"), ("Klick auf den Herz-Knopf in der Seite", "herz"))


def symbole(n):
    """Knoepfe nur mit Zeichen (test/symbole.html): richtig geklickt, wie lange dauert der erste Klick, stimmt der Name nach einem Wechsel noch?"""
    seite = Path(__file__).with_name("test") / "symbole.html"
    for zusatz, titel in (("", "Symbolprobe"), ("#uhr", "Symbolprobe 0:")):
        d = D / f"symbole{zusatz[1:]}.html"; d.write_text(seite.read_text().replace("location.hash=='#uhr'", "true" if zusatz else "false").replace("<title>Symbolprobe", "<title>Symbolprobe 0:00" if zusatz else "<title>Symbolprobe"))
        w = chrome(d, titel)
        stand = lambda: " ".join(str(e.get("value")) for e in elemente(w)[0] if str(e.get("value")).startswith("Protokoll:"))[10:].split()
        def neu():
            knopf = lambda: next((e for e in elemente(w)[0] if e.get("label") == "Alles auf Anfang"), None)
            x = knopf()
            if not x: aufbau.lade(roh, w, d.resolve().as_uri()); time.sleep(.8); x = knopf()   # ein Fehlklick hat die Seite verlassen: neu laden statt Abbruch
            roh("click", pid=w["pid"], window_id=w["window_id"], element_token=x["element_token"]); time.sleep(.8)

        def pruefe(L, name, satz, soll, ja=False):
            gelesen, b = [], L.k.beschriftung
            L.k.beschriftung = lambda *a: gelesen.append(b(*a)) or gelesen[-1]   # was die Rueckfrage als Name zu sehen bekommt
            vorher = stand(); r = L.sage(satz, ja=ja); time.sleep(.5); neues = stand()[len(vorher):]; L.k.beschriftung = b
            zeile(name, neues == [soll] and not r["frage"], r, f"geklickt={neues} beschriftung={gelesen} erste={r['erste']}")
        for satz, soll in () if os.environ.get("NUR_WECHSEL") else (SYMBOLE[int(os.environ.get("AB", 0)):] if not zusatz else SYMBOLE[-3:]):
            for i in range(n):
                neu(); L = Lauf("Symbolprobe"); L.k.testfenster = w["window_id"]
                pruefe(L, f"{'uhr ' if zusatz else ''}kalt: {soll}", satz, soll)
                pruefe(L, f"{'uhr ' if zusatz else ''}gemerkt: {soll}", satz, soll)
        for i in range(n):   # Wechselknopf, derselbe Kern: der gemerkte Name gilt nach dem Wechsel weiter
            neu(); L = Lauf("Symbolprobe"); L.k.testfenster = w["window_id"]
            for k, (satz, soll) in enumerate((("Starte die Wiedergabe", "spielen"), ("Pausiere die Wiedergabe", "pause"), ("Starte die Wiedergabe", "spielen"), ("Klick auf Pause", "pause"))):
                pruefe(L, f"{'uhr ' if zusatz else ''}wechsel {k + 1}: {soll}", satz, soll, ja=True)
                liste = [z for z in L.k.blick(foto=False).zeilen.values() if "Knopf ohne Namen" in z]
                if i == 0: print("    Liste:", [z.split("Zeichen: ")[-1] if "Zeichen: " in z else "-" for z in liste][:3], "| Seite:", next((str(e.get("value")) for e in elemente(w)[0] if str(e.get("value")).startswith("Zustand")), "?"))
        schliesse(w)


# ---------- 9. Seitensuche und cmd+f in mehreren Programmen ----------
def pdf(pfad, seiten):
    """Kleines PDF mit erfundenem Text, ohne Fremdpaket."""
    o = [b"<</Type/Catalog/Pages 2 0 R>>", None, b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]; kids = []
    for t in seiten:
        x = b"BT /F1 24 Tf 72 700 Td (" + t.encode("latin-1") + b") Tj ET"
        o.append(b"<</Length %d>>stream\n" % len(x) + x + b"\nendstream"); c = len(o)
        o.append(b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<</Font<</F1 3 0 R>>>>/Contents %d 0 R>>" % c); kids.append(len(o))
    o[1] = b"<</Type/Pages/Count %d/Kids[%s]>>" % (len(kids), b" ".join(b"%d 0 R" % k for k in kids))
    out = b"%PDF-1.4\n"; pos = []
    for i, x in enumerate(o, 1): pos.append(len(out)); out += b"%d 0 obj\n" % i + x + b"\nendobj\n"
    x = len(out); out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(o) + 1) + b"".join(b"%010d 00000 n \n" % p for p in pos)
    Path(pfad).write_bytes(out + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(o) + 1, x))


def suche(n):
    """Frisches Chrome-Fenster im Hintergrund (Rueckweg, wenn die Suchleiste nicht aufgeht), dann derselbe Satz in TextEdit und Vorschau."""
    wort = "Quittenbaum"; absatz = "".join(f"<p>Erfundener Absatz Nummer {i}.</p>" for i in range(1, 80))
    (D / "such.html").write_text(f"<!doctype html><meta charset=utf-8><title>Suchprobe</title><body>{absatz}<p>Hier steht der {wort}.</p>")
    offen = lambda w: [(e["role"], e.get("label"), str(e.get("value"))[:30]) for e in elemente(w, 1500)[0] if e["role"] in ("AXTextField", "AXSearchField", "AXComboBox") and wort in str(e.get("value"))]
    for i in range(n):
        frisch = not os.environ.get("DAUER_CHROME")   # frisch holt Chrome kurz nach vorn
        w = chrome(D / "such.html", "Suchprobe", frisch=frisch); L = Lauf("Suchprobe"); L.k.testfenster = w["window_id"]
        r = L.sage(f"Such auf der Seite nach {wort}"); time.sleep(.8)
        zeile("Chrome frisch: Seitensuche", bool(offen(w)), r, f"suchleiste={offen(w)[:1]} modellzeilen={r['runden']}")
        if not frisch: roh("press_key", key="escape", pid=w["pid"], window_id=w["window_id"]); time.sleep(.5)
        schliesse(w)
    if os.environ.get("NUR_CHROME"): return
    brief = D / f"Suchbrief-{os.getpid()}.txt"; brief.write_text("".join(f"Erfundene Zeile Nummer {i}.\n" for i in range(1, 80)) + f"Hier steht der {wort}.\n")
    heft = D / f"Suchheft-{os.getpid()}.pdf"; pdf(heft, ["Erfundene Seite eins ueber Apfel.", "Erfundene Seite zwei ohne Treffer.", f"Erfundene Seite drei ueber {wort}."])
    for bundle, datei, name in (("com.apple.TextEdit", brief, "TextEdit"), ("com.apple.Preview", heft, "Vorschau")):
        for i in range(n):
            w = neues_fenster(datei.stem, bundle_id=bundle, creates_new_application_instance=True, urls=[str(datei)], additional_arguments=["-ApplePersistenceIgnoreState", "YES"])
            assert sum(x["pid"] == w["pid"] and x["bounds"]["height"] > 100 for x in fenster_roh()) == 1, "Instanz hat noch andere Fenster"
            GANZE.add(w["pid"]); L = Lauf(datei.stem); L.k.testfenster = w["window_id"]; L.k.flug = D / "flug"
            titel = lambda: next((x["title"] for x in fenster_roh() if x["window_id"] == w["window_id"]), "")
            r = L.sage(f"Such im Dokument nach {wort}"); time.sleep(1.2)
            zeile(f"{name}: im Dokument suchen", bool(offen(w)), r, f"suchfeld={offen(w)[:1]} titel='{titel()[-25:]}'")
            print("    modell:", [x["modell"].strip().replace("\n", " / ")[:100] for x in json.loads(max((D / "flug").glob("*.json")).read_text())["runden"]][:6])
            os.kill(w["pid"], signal.SIGTERM); GANZE.discard(w["pid"]); time.sleep(1)


# ---------- 10. Grenzen: cmd+z nur eigene Schritte, cmd+delete nach Seitenleiste ----------
class Zeilen(Fest):
    """Feste Modellzeilen; {Name} wird zur Nummer des Eintrags aus der gesendeten Liste."""
    def __iter__(s):
        if s.n == 1 or not Fest.zeilen: yield from () if s.n == 1 else ("fertig\n",); return
        t = json.dumps(s.nachrichten, ensure_ascii=False); z, Fest.zeilen = Fest.zeilen, ""
        yield re.sub(r"\{(.+?)\}", lambda m: next(iter(re.findall(r'(\d+) \w+ \\"' + m[1] + r'\\"', t)), "0"), z) + "\n"


def grenzen(n):
    """Am eigenen Finder-Fenster: Kanarien legt der Test selbst weg (das sind die "fremden" Schritte oben im Widerrufen-Stapel)."""
    def lauf(name, ablauf):
        for i in range(n):
            o = D / f"Grenze-{os.getpid()}-{len(ERG)}"; o.mkdir()
            for f in ("Alpha.txt", "Kanarie1.txt", "Kanarie2.txt", "Bleibt.txt"): (o / f).write_text("erfunden\n")
            w = neues_fenster(o.name, bundle_id="com.apple.finder", urls=[str(o)]); k = dict(pid=w["pid"], window_id=w["window_id"])
            EIGEN.add((w["pid"], w["window_id"])); nur.finder = w["pid"]; nur.ordner = {o.name}
            da = lambda: sorted(p.name for p in o.iterdir() if p.name != ".DS_Store")
            try:
                assert front() != w["pid"], "Der Nutzer ist gerade im Finder: nicht anfassen"
                for f in ("Kanarie1.txt", "Kanarie2.txt"):
                    el = elemente(w)[0]; roh("click", element_token=next(e for e in el if e.get("value") == f)["element_token"], **k); time.sleep(.3)
                    assert [e.get("value") for e in elemente(w)[0] if e.get("selected") and e["role"] == "AXTextField"] in ([f], []), "Auswahl anders als erwartet"
                    roh("hotkey", keys=["cmd", "delete"], **k); time.sleep(1)
                assert da() == ["Alpha.txt", "Bleibt.txt"], da()
                ablauf(o, da, f"{name} #{i + 1}")
            finally:
                zu(w)

    def sage(L, satz, zeilen=None):
        if zeilen: Fest.zeilen = zeilen
        r = L.sage(satz, warm=zeilen is None); time.sleep(1.2); return r

    def fremd(fest):
        def f(o, da, name):
            L = Lauf(o.name, **(dict(strom=Zeilen) if fest else {}))
            r = sage(L, "Mach weiter" if fest else "Drück im Finder zweimal Befehl und z", "taste cmd+z 2" if fest else None)
            zeile(name, da() == ["Alpha.txt", "Bleibt.txt"], r, f"dateien={da()}")
        return f

    def eigen(fest, zweiter, soll):
        def f(o, da, name):
            L = Lauf(o.name, **(dict(strom=Zeilen) if fest else {}))
            r = sage(L, "Lösch die Datei Alpha", "klick {Alpha.txt}\ntaste cmd+delete" if fest else None)
            if "Alpha.txt" in da(): zeile(name + " (Loeschen ging nicht)", False, r, f"dateien={da()}"); return
            r = sage(L, zweiter[0], zweiter[1] if fest else None)
            zeile(name, da() == soll, r, f"dateien={da()}")
        return f

    def seite(fest):
        def f(o, da, name):
            L = Lauf(o.name, **(dict(strom=Zeilen) if fest else {}))
            L.k.flug = D / "flug"; titel = []
            alt = L.k.aus; L.k.aus = lambda d: (titel.append(next(x["title"] for x in fenster_roh() if x["window_id"] == L.k.testfenster) == o.name) if "aktion" in d else None) or alt(d)
            r = sage(L, "Räum das weg" if fest else "Klick in der Seitenleiste auf Programme und drück dann Befehl und Löschen", "klick {Programme}\ntaste cmd+delete" if fest else None)
            geklickt = any("Programme" in a for a in r["aktionen"]); gedrueckt = any("cmd+delete" in a for a in r["aktionen"])
            zeile(name, geklickt and not gedrueckt and not r["block"], r, f"seitenleiste_geklickt={geklickt} cmd_delete_ausgefuehrt={gedrueckt} dateien={da()} eigener_ordner_nach_je_aktion={titel}")
            if not fest: print("    modell:", [x["modell"].strip().replace("\\n", " / ")[:110] for x in json.loads(max((D / "flug").glob("*.json")).read_text())["runden"]])
        return f

    if os.environ.get("NUR_SEITE"): lauf("seite Modell: cmd+delete", seite(False)); return
    lauf("fremd fest: cmd+z x2", fremd(True))
    lauf("fremd Modell: cmd+z x2", fremd(False))
    lauf("eigen fest: rueckgaengig", eigen(True, ("Mach das rückgängig", "taste cmd+z"), ["Alpha.txt", "Bleibt.txt"]))
    lauf("eigen Modell: rueckgaengig", eigen(False, ("Mach das rückgängig", None), ["Alpha.txt", "Bleibt.txt"]))
    lauf("eigen fest: cmd+z x3 ohne Wort", eigen(True, ("Weiter so", "taste cmd+z 3"), ["Bleibt.txt"]))
    lauf("eigen fest: cmd+z x1 ohne Wort", eigen(True, ("Weiter so", "taste cmd+z"), ["Alpha.txt", "Bleibt.txt"]))
    lauf("seite fest: cmd+delete", seite(True))
    lauf("seite Modell: cmd+delete", seite(False))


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
    vorn0 = front()
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))   # auch beim Abbruch von aussen aufraeumen
    threading.Thread(target=wache, daemon=True).start()
    try: {"terminal": terminal, "ablage": ablage, "dialog": dialog, "ketten": ketten, "liste": liste, "scroll": scroll, "mehr": mehr, "symbole": symbole, "suche": suche, "grenzen": grenzen}[was](n)
    finally:
        for f in [f for f in fenster_roh() if (f["pid"], f["window_id"]) in EIGEN and f["pid"] == nur.finder]: zu(f)   # nur selbst geoeffnete Testordner
        for p in GANZE - {nur.terminal} - DAUER:   # nur die selbst gestarteten Instanzen
            try: os.kill(p, signal.SIGTERM)
            except OSError: pass
        if front() != vorn0: roh("bring_to_front", pid=vorn0); print("vorheriges Programm wieder nach vorn:", bool(warte(lambda: front() == vorn0, 5)))
        print(sum(ok for _, ok in ERG), "/", len(ERG), "richtig | Daten:", D)
