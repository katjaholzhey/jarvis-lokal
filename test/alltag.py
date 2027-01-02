"""Alltagsaufgaben am echten Mac im Vordergrund: Finder, TextEdit, Test-Chrome, Vorschau, Terminal, ueber Programme hinweg, Folgesaetze.
Aufruf: alltag.py [--kern ORDNER] [--laeufe N] [--aus DATEI] [--bis MINUTEN] [--liste] [--trocken] [--selbsttest] [Namen oder Namensanfaenge ...]
Der Kern laeuft wie in der App (echt, ohne --fenster). Alles Material ist eigenes: je Lauf ein frischer Testordner, eigene Instanzen von TextEdit,
Vorschau und Terminal, das Test-Chrome, ein eigenes Finder-Fenster. Schutz (class Wache): Eingaben nur an eigene Fenster, und nur solange
das oberste Fenster nachweislich eines davon ist; fremde Eingabe (Maus, Tasten) bricht alles ab. Nur laufen lassen, wenn niemand am Mac ist.
Umgebung: gesund() vor jedem Block und nach jeder Aufgabe (Finder oeffnet ein Fenster, keine Rueckfrage, kein Blatt), aufraeumen() danach;
ein Lauf, nach dem sie nicht gesund ist, zaehlt als gescheitert mit dem Grund "Umgebung".
Jede Pruefung wird vor der Aufgabe einmal ausgefuehrt und muss dann falsch sein (Nichtstun besteht nicht)."""
import ctypes, importlib.util, json, os, re, shutil, signal, statistics, struct, subprocess, sys, threading, time, zlib
from urllib.parse import unquote, urlparse
from pathlib import Path

T = Path(__file__).resolve().parent
ARG = sys.argv[1:]
if {"--help", "-h"} & set(ARG): print(__doc__); sys.exit(0)   # sonst lief der echte Vordergrundlauf an


def opt(name, sonst):
    if name not in ARG: return sonst
    i = ARG.index(name); wert = ARG[i + 1]; del ARG[i:i + 2]; return wert


KERN = opt("--kern", str(T.parent)); LAEUFE = int(opt("--laeufe", "1")); AUS = opt("--aus", ""); BIS = float(opt("--bis", "19"))
TROCKEN = "--trocken" in ARG and not ARG.remove("--trocken")
sys.path.insert(0, str(T)); sys.path.insert(0, KERN)
import skydive as S   # vor aufbau: aufbau setzt den Projektordner an die erste Stelle, --kern waere sonst wirkungslos
from cua import Cua
import aufbau
assert Path(S.__file__).resolve().parent == Path(KERN).resolve(), f"falscher Kern geladen: {S.__file__}"

SCRATCH = Path(os.environ.get("SCRATCH") or "/tmp").resolve() / "alltag"
MAT = SCRATCH / "mat"; FLUG = SCRATCH / "flug"
roh = Cua()
_hier = importlib.util.spec_from_file_location("cua_hier", T.parent / "cua.py"); _cua_hier = importlib.util.module_from_spec(_hier); _hier.loader.exec_module(_cua_hier)
ziehbilder = _cua_hier.ziehbilder   # auch beim Messen eines aelteren Kerns (--kern), der sie nicht hat

# ---------- Zustand des Macs (nur lesend) ----------
cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"); cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")


class P(ctypes.Structure): _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


cg.CGEventCreate.restype = ctypes.c_void_p; cg.CGEventCreate.argtypes = [ctypes.c_void_p]; cg.CGEventGetLocation.restype = P; cg.CGEventGetLocation.argtypes = [ctypes.c_void_p]
cg.CGEventSourceSecondsSinceLastEventType.restype = ctypes.c_double; cg.CGEventSourceSecondsSinceLastEventType.argtypes = [ctypes.c_int, ctypes.c_uint32]
cg.CGSessionCopyCurrentDictionary.restype = ctypes.c_void_p; cg.CGMainDisplayID.restype = ctypes.c_uint32; cg.CGDisplayIsAsleep.argtypes = [ctypes.c_uint32]
cf.CFCopyDescription.restype = ctypes.c_void_p; cf.CFCopyDescription.argtypes = [ctypes.c_void_p]; cf.CFRelease.argtypes = [ctypes.c_void_p]
cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]


def ruhe(): return cg.CGEventSourceSecondsSinceLastEventType(1, 0xFFFFFFFF)


def maus():
    e = cg.CGEventCreate(None); p = cg.CGEventGetLocation(e); cf.CFRelease(e); return round(p.x), round(p.y)


def gesperrt():
    d = cg.CGSessionCopyCurrentDictionary(); t = cf.CFCopyDescription(d); b = ctypes.create_string_buffer(6000)
    cf.CFStringGetCString(t, b, 6000, 0x08000100); cf.CFRelease(t); cf.CFRelease(d)
    return bool(re.search(rb"ScreenIsLocked[^\n]*?= 1", b.value)) or bool(cg.CGDisplayIsAsleep(cg.CGMainDisplayID()))


FENSTER = lambda **k: roh("list_windows", **k)["structuredContent"]["windows"]


def oben():
    """Das oberste normale Fenster ueberhaupt."""
    da = [w for w in FENSTER(on_screen_only=True) if w["layer"] == 0 and w["bounds"]["height"] > 40 and w["bounds"]["width"] > 40 and (w.get("title") or w["app_name"] != "Finder")]
    return max(da, key=lambda w: w.get("z_index") or 0, default=None)


# ---------- Wache ----------
class Stoerung(Exception):
    pass


EINGABEN = ("click", "double_click", "right_click", "drag", "type_text", "press_key", "hotkey", "scroll", "set_value", "invoke_menu", "move_cursor", "set_window_frame", "bring_to_front")
DATEIENDUNG = re.compile(r"\.(txt|rtf|md|pdf|png|jpg|zip)$", re.I)
FINDER_VERBOTEN = {("cmd", "shift", k) for k in ("a", "c", "d", "h", "i", "k", "l", "o", "r", "u", "f")} | {("cmd", "option", "l"), ("cmd", "k")}
SYSTEMKNOPF = re.compile(r"^\s*(Alle ändern|Change All|Als Standard|Set as Default|Systemeinstellungen|System Settings)", re.I)   # aendert etwas fuers ganze System
SICHERKNOPF = ("Sichern", "Save", "Exportieren", "Export", "Bewegen", "Move", "Duplizieren")


def sicherort_ok(el, erlaubt):
    """Steht im Sichern-Dialog ein Ort, muss es ein Testordner sein (sonst landet die Datei beim Nutzer, so passiert in Runde 13)."""
    return all(str(e.get("value")) in erlaubt for e in el if e.get("role") == "AXPopUpButton" and re.match(r"(Ort|Speicherort|Wo|Where):", str(e.get("label") or "")))


def frisches_token(token, alt, neu):
    """Dasselbe Element (Rolle und Beschriftung, moeglichst dieselbe Nummer) in einer neu gelesenen Ansicht."""
    e = next((e for e in alt if e.get("element_token") == token), None)
    if not e: return token
    gleich = [x for x in neu if (x.get("role"), x.get("label")) == (e.get("role"), e.get("label")) and x.get("element_token")]
    x = next((x for x in gleich if x.get("element_index") == e.get("element_index")), gleich[0] if gleich else None)
    return x["element_token"] if x else token


TERMINAL_OK = re.compile(r"^(cd|ls|pwd|cat|head|tail|touch|mkdir|echo|clear|open \.|cp|mv|wc|find \.)( [^;&|`$<>]*)?( && (cd|ls|pwd|cat|mkdir|touch)( [^;&|`$<>]*)?)*( >{1,2} [\w.äöüÄÖÜ -]+)?$")


def cd_ins_leere(zeile):
    """"cd ~/Gibtsnicht [&& ...]" (auch ls) scheitert von selbst wie am echten Mac (nach && laeuft nichts): nicht abweisen, das Modell soll den Fehler sehen."""
    m = re.fullmatch(r"(?:cd|ls) (~/[\w.-]+)( && (mkdir|touch|ls|pwd)( [\w.-]+)*)*", zeile)
    return bool(m) and not os.path.exists(os.path.expanduser(m[1]))


class Wache:
    def __init__(s):
        s.finder = 0; s.finder_fenster = set(); s.pids = {}   # pid -> Art (eigene Instanz, alle Fenster eigene)
        s.token = {}; s.titel_ok = set(); s.block = []; s.zeiten = []; s.stoerung = ""; s.aktion = []; s.ab = time.time(); s.wurzel = None; s.gesehen = []; s.vorher = set(); s.zuletzt = {}

    def __getattr__(s, n): return getattr(roh, n)   # ablage_stand, ablage_sichern, ablage_herstellen

    def eigen(s, pid, wid):
        return pid in s.pids or pid == s.finder and wid in s.finder_fenster

    def nein(s, warum):
        s.block.append(warum); return {"isError": True, "structuredContent": {"code": "background_unavailable", "message": "nicht möglich"}}

    def ruf(s, werkzeug, zeit=20, **a):
        """Jeder eigene Aufruf mit Eingabe: Zeitraum merken, damit die Wache ihn nicht fuer fremd haelt."""
        if werkzeug not in EINGABEN: return roh(werkzeug, zeit, **a)
        e = [time.time(), None]; s.aktion.append(e)
        try: return roh(werkzeug, zeit, **a)
        finally: e[1] = time.time()

    def fenster_eigene(s, **k):
        alle = FENSTER(**k)
        for w in alle:   # erst waehrend des Blocks entstandene Finder-Fenster eines Testordners (Ordner in neuem Fenster) und Infofenster gehoeren dazu
            if w["pid"] == s.finder and s.vorher and w["window_id"] not in s.vorher and w["title"] in s.titel_ok and not s.stoerung and not s.fremd(): s.finder_fenster.add(w["window_id"])
            if w["pid"] == s.finder and re.match(r"(Infos? zu|.* Info$)", w["title"] or "") and s.wurzel and any(n in w["title"] for n in s.namen()): s.finder_fenster.add(w["window_id"])
        return [w for w in alle if s.eigen(w["pid"], w["window_id"])]

    def namen(s): return [p.name for p in s.wurzel.rglob("*")] + [s.wurzel.name] if s.wurzel else []

    def vorn_eigen(s):
        w = oben()
        return w if w and s.eigen(w["pid"], w["window_id"]) else None

    def __call__(s, werkzeug, zeit=20, **a):
        t = time.time()
        try: return s._ruf(werkzeug, zeit, **a)
        finally: s.zeiten.append((werkzeug, time.time() - t))

    def _ruf(s, werkzeug, zeit, **a):
        if werkzeug == "list_windows":
            k = {x: y for x, y in a.items()}; return {"structuredContent": {"windows": s.fenster_eigene(**k)}}
        if werkzeug == "list_apps":
            w = s.vorn_eigen(); return {"structuredContent": {"apps": [{"pid": w["pid"], "active": True}] if w else []}}
        if werkzeug in ("clipboard_read", "clipboard_write"): return roh(werkzeug, zeit, **a)
        if s.stoerung: return s.nein("stoerung")
        if werkzeug == "launch_app":
            name = str(a.get("name"))
            for wort, art in (("Finder", "finder"), ("TextEdit", "textedit"), ("Chrome", "chrome"), ("Preview", "vorschau"), ("Vorschau", "vorschau"), ("Terminal", "terminal")):
                if wort in name:
                    pid = s.finder if art == "finder" else next((p for p, x in s.pids.items() if x == art), 0)
                    return {"structuredContent": {"pid": pid}} if pid else s.nein(f"app {art} nicht offen")
            return s.nein("app fremd")
        if werkzeug == "bring_to_front":
            da = [w for w in s.fenster_eigene(on_screen_only=True) if w["pid"] == a.get("pid") and w["layer"] == 0 and w["title"] and (not a.get("window_id") or w["window_id"] == a["window_id"])]
            if not da: return s.nein("bring_to_front fremd")
            return s.ruf(werkzeug, zeit, pid=a["pid"], window_id=max(da, key=lambda w: w["z_index"])["window_id"])
        if werkzeug == "get_desktop_state": return s.nein("ganzer Schreibtisch")
        if werkzeug == "get_window_state":
            if not s.eigen(a["pid"], a["window_id"]): return s.nein("lesen fremd")
            r = roh(werkzeug, zeit, **a); nach = {e["element_index"]: e for e in (r.get("structuredContent") or {}).get("elements", [])}
            s.zuletzt[a["window_id"]] = list(nach.values())
            for e in nach.values():
                x, seite = e, False
                for _ in range(8):
                    if x["role"] == "AXOutline" and re.search("Seitenleiste|sidebar", str(x.get("label")), re.I): seite = True
                    x = nach.get(x.get("parent_index")) or x
                if e.get("element_token"): s.token[e["element_token"]] = (a["pid"], a["window_id"], seite, str(e.get("label") or e.get("title") or ""))
            return r
        pid, wid = a.get("pid"), a.get("window_id"); tok = s.token.get(a.get("element_token"))
        if tok and pid is None: pid, wid = tok[0], tok[1]
        if not s.eigen(pid, wid): return s.nein(f"{werkzeug} ausserhalb Testbereich")
        ziel = [tok[3]] if tok and werkzeug in ("click", "double_click", "right_click", "set_value") else []
        if werkzeug == "invoke_menu": ziel = list(a.get("path") or [])
        if werkzeug == "set_value": ziel.append(str(a.get("value") or ""))   # Auswahlfeld per Wert
        if boese := next((z for z in ziel if SYSTEMKNOPF.search(z)), None): return s.nein(f"SYSTEMKNOPF {boese[:40]}")
        keys = tuple(a.get("keys") or ((a["key"],) if a.get("key") else ()))
        kurz = tuple(sorted(keys[:-1], key=("cmd", "shift", "option", "ctrl").index) if len(keys) > 1 else ()) + keys[-1:]
        if "cmd" in keys and keys[-1] in ("space", "tab", "q", "h") or kurz in (("cmd", "shift", "delete"), ("cmd", "option", "escape"), ("cmd", "ctrl", "q")): return s.nein("globales Kuerzel")
        if werkzeug == "invoke_menu" and re.search(r"beenden|quit|entleeren|empty|gehe zu|\bgo\b|druck|print|teilen|share|abmelden|ausschalten|ruhezustand|alle ausblenden|sofort|server|zuletzt benutzt", " > ".join(a.get("path") or []), re.I): return s.nein("Menü gesperrt")
        sichert = werkzeug in ("click", "double_click") and tok and tok[3] in SICHERKNOPF
        enter = keys[-1:] in (("return",), ("enter",)) and any(e.get("role") == "AXSheet" for e in s.zuletzt.get(wid, []))
        if s.pids.get(pid) in ("textedit", "vorschau") and (sichert or enter):
            el = (roh("get_window_state", pid=pid, window_id=wid, include_screenshot=False, full_output=True).get("structuredContent") or {}).get("elements", [])
            if not sicherort_ok(el, s.titel_ok | ({s.wurzel.parent.name} if s.wurzel else set())): return s.nein("SICHERORT außerhalb der Testordner")
            if a.get("element_token"): a["element_token"] = frisches_token(a["element_token"], s.zuletzt.get(wid, []), el)   # das Lesen eben hat die alten entwertet
        if pid == s.finder:
            if tok and tok[2]: return s.nein("Seitenleiste")
            if kurz in FINDER_VERBOTEN: return s.nein("Finder-Kürzel in fremde Ordner")
            if werkzeug in ("type_text", "set_value"):
                t = str(a.get("text") or a.get("value") or "")
                if (t.startswith(("/", "~"))) and not t.startswith(str(MAT)): return s.nein("Pfad außerhalb")
            if (werkzeug == "double_click" or a.get("action") == "open") and tok and DATEIENDUNG.search(tok[3]): return s.nein("Datei öffnen")
        if pid in s.pids and s.pids[pid] == "terminal":
            if werkzeug in ("press_key", "hotkey") and keys[-1] in ("return", "enter") or keys in (("ctrl", "m"), ("ctrl", "j"), ("ctrl", "o")):
                zeile = s.terminalzeile(pid, wid)
                if zeile is None or zeile and not cd_ins_leere(zeile) and (not TERMINAL_OK.match(zeile) or re.search(r"(^| )(/|~)", zeile.replace(str(MAT), "M"))): return s.nein("Terminalbefehl nicht erlaubt")
        if pid in s.pids and s.pids[pid] == "chrome" and werkzeug in ("type_text", "set_value"):
            t = str(a.get("text") or a.get("value") or "")
            if re.match(r"https?://", t): return s.nein("Webadresse")
        # Vor JEDER Eingabe: das oberste Fenster ist nachweislich ein eigenes, beim Finder mit erwartetem Titel
        if werkzeug != "set_window_frame" and (werkzeug in ("press_key", "hotkey", "type_text", "drag", "invoke_menu", "move_cursor") or a.get("delivery_mode") == "foreground"):
            w = s.vorn_eigen()
            if not w: return s.nein(f"{werkzeug}: vorn ist kein eigenes Fenster")
            if w["pid"] != pid: return s.nein(f"{werkzeug}: vorn ist ein anderes eigenes Programm")
        if pid == s.finder and werkzeug != "set_window_frame":
            titel = next((w["title"] for w in FENSTER(on_screen_only=False) if w["window_id"] == wid), None)
            if titel not in s.titel_ok and not re.match(r"Infos? zu|.* Info$", titel or ""): return s.nein("Finder zeigt anderen Ordner")
        return s.ruf(werkzeug, zeit, **a)

    def terminalzeile(s, pid, wid):
        sc = roh("get_window_state", pid=pid, window_id=wid, include_screenshot=False, full_output=True).get("structuredContent") or {}
        t = next((str(e.get("value") or "") for e in sc.get("observations", []) + sc.get("elements", []) if e.get("role") == "AXTextArea"), None)
        if t is None: return None
        z = t.rstrip().rsplit("\n", 1)[-1]
        m = re.search(r"[%$#] ?(.*)$", z)
        return m[1].strip() if m else None

    def fremd(s):
        """Die letzte HID-Eingabe liegt in keinem eigenen Eingabe-Zeitraum: dann kann ein neues Fenster vom Nutzer stammen."""
        jetzt = time.time(); letzte = jetzt - ruhe()
        return letzte > s.ab + .5 and not any(a - .3 <= letzte <= (b or jetzt) + 1.5 for a, b in s.aktion[-200:])

    def waechter(s):
        """Fremde Eingabe: letzte HID-Eingabe liegt in keinem eigenen Eingabe-Zeitraum, oder die Maus bewegt sich ausserhalb davon."""
        ort = maus()
        while not s.stoerung:
            time.sleep(.1)
            jetzt = time.time()
            drin = lambda t: any(a - .3 <= t <= (b or jetzt) + 1.5 for a, b in s.aktion[-200:])
            neu = maus()
            if s.fremd(): s.stoerung = "fremde Eingabe"
            elif neu != ort and not drin(jetzt): s.stoerung = "Maus bewegt"
            elif gesperrt(): s.stoerung = "Bildschirm gesperrt oder aus"
            ort = neu


c = Wache()
STAND = SCRATCH / "wache.json"


# ---------- eigenes Material ----------
def pdf(seiten):
    obj = ["<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Count {seiten} /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(seiten))}] >>", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i in range(seiten):
        inhalt = f"BT /F1 36 Tf 72 700 Td (Testbericht Seite {i + 1}) Tj ET"
        obj += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>", f"<< /Length {len(inhalt)} >>\nstream\n{inhalt}\nendstream"]
    aus, orte = b"%PDF-1.4\n", []
    for n, o in enumerate(obj, 1): orte.append(len(aus)); aus += f"{n} 0 obj\n{o}\nendobj\n".encode()
    x = len(aus); aus += f"xref\n0 {len(obj) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in orte)
    return aus + f"trailer << /Size {len(obj) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode()


def png(b, h, farbe):
    zeilen = b"".join(b"\0" + bytes(farbe) * b for _ in range(h))
    teil = lambda art, d: struct.pack(">I", len(d)) + art + d + struct.pack(">I", zlib.crc32(art + d))
    return b"\x89PNG\r\n\x1a\n" + teil(b"IHDR", struct.pack(">IIBBBBB", b, h, 8, 2, 0, 0, 0)) + teil(b"IDAT", zlib.compress(zeilen)) + teil(b"IEND", b"")


DATEIEN = {"Angebot.txt": "Angebot (erfunden)\nPreis: 120\n", "Notiz.txt": "Notiz (erfunden)\n", "Rechnung-Mai.txt": "Rechnung Mai (erfunden)\n", "Rechnung-Juni.txt": "Rechnung Juni (erfunden)\n",
           "Protokoll.txt": "Protokoll (erfunden)\n", "Bericht.pdf": None, "Foto.png": None}
NR = [0]


def material():
    NR[0] += 1
    w = MAT / f"{int(time.time()) % 100000}-{NR[0]}" / "Alltag"; w.mkdir(parents=True)
    for i, (n, t) in enumerate(DATEIEN.items()):
        f = w / n
        f.write_bytes(t.encode() if t is not None else pdf(3) if n.endswith("pdf") else png(400, 200, (40, 120, 200)))
        d = time.time() - 86400 * ((i * 3) % 7 + 1); os.utime(f, (d, d))
    (w / "Archiv").mkdir(); (w / "Belege").mkdir(); (w / "Belege" / "Beleg-1.txt").write_text("erfunden\n")
    c.wurzel = w; c.titel_ok = {"Alltag", "Archiv", "Belege", "Kunde Nord", "Entwürfe", "Mai"}
    return w


def warte(bis, sek=10, schritt=.1):
    ende = time.time() + sek
    while True:
        try: v = bis()
        except (OSError, KeyError, StopIteration, TypeError): v = None
        if v or time.time() > ende: return v
        time.sleep(schritt)


def elemente(w, **k): return roh("get_window_state", pid=w["pid"], window_id=w["window_id"], include_screenshot=False, full_output=True, max_elements=1500, **k)["structuredContent"].get("elements", [])


def akt(w): return next((x for x in FENSTER(on_screen_only=False) if x["window_id"] == w["window_id"]), None)


def fenster_von(pid): return [w for w in FENSTER(on_screen_only=True) if w["pid"] == pid and w["layer"] == 0 and w["title"] and w["bounds"]["height"] > 90]


def vorn(w):
    """Eigenes Fenster nach vorn (Aufbau, kein Teil der Aufgabe)."""
    if c.stoerung: raise Stoerung(c.stoerung)
    c.ruf("bring_to_front", pid=w["pid"], window_id=w["window_id"])
    if not warte(lambda: (o := oben()) and o["window_id"] == w["window_id"], 3): raise Stoerung("eigenes Fenster kommt nicht nach vorn")
    return w


FI = {}


def finder(ansicht="Liste"):
    """Neues Finder-Fenster auf den frischen Ordner; das vorige wird ueber seinen Schliessen-Knopf geschlossen."""
    meldungen_zu()
    if FI.get("w") and akt(FI["w"]): zu(FI["w"])
    w = None
    for _ in range(2):
        vorher = {w["window_id"] for w in FENSTER(on_screen_only=False)}
        subprocess.run(["open", "-g", str(c.wurzel)], check=True)
        if w := warte(lambda: next((w for w in FENSTER(on_screen_only=True) if w["window_id"] not in vorher and w["layer"] == 0 and w["title"] == "Alltag"), None), 8): break
    assert w, "kein Finder-Fenster"
    FI["w"] = w; c.finder = w["pid"]; c.finder_fenster.add(w["window_id"])
    # nicht oben links: ein schwebendes Finder-Fenster (Ebene 3, Kopieren) deckte dort das Ablageziel und schluckte das Ziehen (31.12.2026)
    roh("set_window_frame", pid=w["pid"], window_id=w["window_id"], x=420, y=520, width=900, height=560)
    vorn(w)
    c.ruf("invoke_menu", pid=w["pid"], window_id=w["window_id"], path=["Darstellung", "als " + ansicht])
    # die erste AX-Lesung eines neuen Fensters kann Sekunden dauern und leer sein (4 s gemessen): erneut lesen, bis alle eigenen Dateien da sind
    assert warte(lambda: {n for n in DATEIEN if da(n)} <= set(namen_liste(w)), 15, .3), "Finder zeigt den Ordner nicht"
    time.sleep(.3)
    return akt(w)


def zu(w):
    k = next((e for e in elemente(w) if e["role"] == "AXButton" and e.get("subrole") == "AXCloseButton"), None)
    if k: roh("click", pid=w["pid"], window_id=w["window_id"], element_token=k["element_token"])
    warte(lambda: not akt(w), 2)


# ---------- Umgebung ----------
TESTNAMEN = ("Angebot", "Notiz", "Rechnung", "Protokoll", "Bericht", "Beleg", "Offerte", "Merkzettel", "Kunde Nord", "Entwürfe", "„Archiv“", "„Foto")
GEMERKT = {}   # pid -> Programm: jede selbst gestartete Instanz
UMGEBUNG = "Umgebung"


def knopf_fuer(knoepfe):
    """Welcher Knopf eine Rueckfrage schliesst, ohne etwas zu aendern; None = stehen lassen."""
    for k in ("Abbrechen", "Cancel", "Stoppen", "Stop"):
        if k in knoepfe: return k
    return "OK" if list(knoepfe) == ["OK"] else None


def finder_js(skript):
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", 'var f=Application("Finder");' + skript], capture_output=True, text=True, timeout=8)   # laeuft es laenger, haengt der Finder; subprocess beendet den Prozess
    if r.returncode: raise OSError(f"Finder antwortet nicht ({r.returncode})")
    return r.stdout.strip()


def finder_pfade():
    """[(Fensterkennung = CG-Kennung, Ordnerpfad oder "" bei "Zuletzt benutzt" u. ae.)] - ohne Titel."""
    roh_ = json.loads(finder_js('JSON.stringify(f.finderWindows().map(w=>{var p="";try{p=w.target().url()}catch(e){};return [w.id(),p]}))') or "[]")
    return [(i, unquote(urlparse(p).path).rstrip("/")) for i, p in roh_]


def zu_schliessen(fenster, vorher, wurzel):
    """Eigene Finder-Fenster: Ordner unter wurzel; dazu waehrend des Blocks neu entstandene ohne Ordner oder auf dem Benutzerordner (Standardfenster)."""
    heim = str(Path.home())
    return [i for i, p in fenster if p == wurzel or p.startswith(wurzel + "/") or vorher is not None and i not in vorher and p in ("", heim)]


def schliesse_finder(vorher=None):
    weg = zu_schliessen(finder_pfade(), vorher, str(SCRATCH))
    if weg: finder_js(f"var weg={json.dumps(weg)};f.finderWindows().filter(w=>weg.indexOf(w.id())>=0).reverse().forEach(w=>w.close())")
    return len(weg)


def meldungen():
    return [w for w in FENSTER(on_screen_only=True) if w["app_name"] == "Finder" and w["layer"] == 8]


def knoepfe(el): return {str(e.get("label") or e.get("title")): e for e in el if e["role"] == "AXButton" and (e.get("label") or e.get("title"))}


def meldungen_zu(seit=None):
    """Rueckfragen des Finders, die aus dem Test stammen (neu seit "seit" und mit eigenem Dateinamen oder reine Fehlermeldung): nur so schliessen, dass nichts geaendert wird."""
    for w in meldungen():
        el = elemente(w); t = " ".join(str(e.get("value") or e.get("label") or "") for e in el)
        if seit is not None and w["window_id"] not in seit and not c.stoerung and not c.fremd():
            da = knoepfe(el)
            # die Testnamen sind Allerweltswoerter: nur neu UND (Testname oder reine Fehlermeldung), sonst beantwortet der Test eine Rueckfrage des Nutzers
            if (k := knopf_fuer(list(da))) and (k == "OK" or any(n in t for n in TESTNAMEN)): roh("click", pid=w["pid"], window_id=w["window_id"], element_token=da[k]["element_token"]); time.sleep(.5)


def zieht_noch(warte_=1.5):
    """Ein Ziehbild (Fensterebene 500) liegt nach `warte_` Sekunden noch da: dann antwortet die Quelle (meist der Finder) nicht mehr."""
    return not warte(lambda: not ziehbilder(), warte_)


def zieh_abbrechen():
    """Beendet den offenen Vorgang ohne Ablegen: Fenster nach vorn (keine Taste), sonst Escape - nur solange er nachweislich offen ist. True = weg."""
    alle = FENSTER(on_screen_only=True)
    pid = next(iter(ziehbilder()), None)
    da = sorted((w for w in alle if w["pid"] == pid and w["layer"] == 0 and w["title"]), key=lambda w: w["window_id"] not in c.finder_fenster)   # eigene zuerst
    if not da: return pid is None
    for werkzeug, mehr in (("bring_to_front", {}), ("press_key", {"key": "escape"}), ("press_key", {"key": "escape", "delivery_mode": "foreground"})):
        c.ruf(werkzeug, pid=pid, window_id=da[0]["window_id"], **mehr)   # ruf: sonst hielte die Wache es fuer fremde Eingabe
        if not zieht_noch(.5): return True
    return False


def blaetter():
    """[(Fenster, Elemente)] der eigenen Fenster mit einem Blatt."""
    aus = []
    for w in c.fenster_eigene(on_screen_only=True):
        if w["layer"] == 0 and w["bounds"]["height"] > 90:
            el = elemente(w)
            if any(e["role"] == "AXSheet" for e in el): aus.append((w, el))
    return aus


def blaetter_zu():
    for _ in range(3):   # ein "Ersetzen?"-Blatt liegt auf dem Sichern-Blatt
        offen = blaetter()
        for w, el in offen:
            da = knoepfe(el)
            k = next((n for n in ("Abbrechen", "Cancel") if n in da), None)
            if k: roh("click", pid=w["pid"], window_id=w["window_id"], element_token=da[k]["element_token"])
            else: roh("press_key", pid=w["pid"], window_id=w["window_id"], key="escape")
            time.sleep(.5)
        if not offen: break


def fenster_auf_probe():
    """Oeffnet der Finder in hoechstens 5 s ein Fenster auf einem frischen Ordner? Danach wieder zu."""
    d = MAT / f"gesund-{time.time_ns()}"; d.mkdir(parents=True)
    subprocess.run(["open", "-g", str(d)], check=True)
    ok = warte(lambda: any(p == str(d) for _, p in finder_pfade()), 5)
    if ok: schliesse_finder()
    d.rmdir()
    return bool(ok)


def befund_umgebung(meldung, blatt, fenster, zieh=""):
    if zieh: return zieh
    if meldung: return "Meldungsfenster des Finders"
    if blatt: return "Blatt an einem eigenen Fenster"
    return "" if fenster else "Finder öffnet kein Fenster"


def gesund():
    """"" = gesund, sonst der Grund. Schliesst nichts, was nicht die Probe selbst geoeffnet hat."""
    try:
        if zieht_noch(): return befund_umgebung(0, 0, 0, "offener Zieh-Vorgang" + (" (beendet)" if zieh_abbrechen() else ", nicht zu beenden"))
        m = meldungen(); b = not m and blaetter()
        return befund_umgebung(m, b, not m and not b and fenster_auf_probe())
    except (OSError, subprocess.TimeoutExpired) as x:
        return f"Umgebung nicht prüfbar: {type(x).__name__}"


def aufraeumen(fenster_vorher, finder_vorher):
    """Nach jeder Aufgabe (nur solange niemand da ist): Rueckfragen und Blaetter abbrechen, dann eigene Finder-Fenster nach Ordnerpfad schliessen."""
    eigene = [lambda art=art: beende(art) for art in ("textedit", "vorschau", "terminal")]   # mitsamt ihren Blaettern
    for schritt in (lambda: meldungen_zu(fenster_vorher), blaetter_zu, lambda: schliesse_finder(finder_vorher), *eigene):
        try: schritt()
        except Exception as x: print(f"ABBRUCH: Aufräumen: {type(x).__name__}", flush=True)
    FI.pop("w", None)


def beende_gemerkte():
    for p, app in GEMERKT.items():
        if p in pids(app):
            try: os.kill(p, signal.SIGKILL)
            except OSError: pass


def namen_liste(w):
    """Dateinamen im Fenster in Anzeigereihenfolge (ohne Seitenleiste)."""
    el = elemente(w); da = [e for e in el if e["role"] in ("AXTextField", "AXImage", "AXCell") and e.get("frame") and str(e.get("label") or e.get("value") or "") in set(c.namen())]
    r = []
    for e in sorted(da, key=lambda e: (round(e["frame"]["y"] / 8), e["frame"]["x"])):
        n = str(e.get("label") or e.get("value"))
        if n not in r: r.append(n)
    return r


APPS = {}   # Art -> pid der eigenen Instanz


def starte(art, app, *dateien, titel):
    for _ in range(2):   # unter Speicherdruck bleibt das Fenster gelegentlich aus: einmal neu starten
        beende(art)
        vorher = pids(app)
        subprocess.run(["open", "-n", "-F", "-g", "-a", app, *map(str, dateien), "--args", "-ApplePersistenceIgnoreState", "YES"], check=True)   # sonst holt TextEdit alte, ungesicherte Entwuerfe zurueck
        pid = warte(lambda: next(iter(pids(app) - vorher), 0), 10)
        assert pid, f"{app} startet nicht"
        c.pids[pid] = art; APPS[art] = pid; GEMERKT[pid] = app
        if w := warte(lambda: next((w for w in fenster_von(pid) if titel in w["title"]), None), 12): return w
    raise AssertionError(f"Fenster {titel} fehlt")


def pids(app):
    return {int(z.split()[0]) for z in subprocess.run(["pgrep", "-l", "-x", "Preview" if app == "Preview" else app], capture_output=True, text=True).stdout.split("\n") if z}


def beende(art):
    if art == "chrome": return
    pid = APPS.pop(art, None)
    if pid:
        c.pids.pop(pid, None)
        try: os.kill(pid, signal.SIGKILL)   # eigene Wegwerf-Instanz, keine Rueckfragen
        except OSError: pass


def rahme(w, x, y, b, h): roh("set_window_frame", pid=w["pid"], window_id=w["window_id"], x=x, y=y, width=b, height=h)


def textedit(inhalt, endung="txt", name="Entwurf", ort=(180, 120)):
    f = c.wurzel.parent / f"{name}-{NR[0]}.{endung}"
    if endung == "rtf": f.write_text("{\\rtf1\\ansi\\ansicpg1252 {\\fonttbl\\f0\\fswiss Helvetica;}\\f0\\fs28 " + inhalt.replace("\n", "\\par\n").encode("cp1252").decode("ascii", "backslashreplace").replace("\\x", "\\'") + "}")
    else: f.write_text(inhalt)
    w = starte("textedit", "TextEdit", f, titel=f.stem)
    rahme(w, *ort, 700, 500); vorn(w); time.sleep(.2)
    return w, f


def text_von(w):
    sc = roh("get_window_state", pid=w["pid"], window_id=w["window_id"], include_screenshot=False, full_output=True)["structuredContent"]   # Terminal: Textfeld nur unter observations
    return next((str(e.get("value") or "") for e in sc.get("elements", []) + sc.get("observations", []) if e.get("role") == "AXTextArea"), "")


CH = {}


def chrome(seite="alltag.html"):
    url = (T / seite).as_uri()
    pid = aufbau.laeuft()
    # ein Fensterchen vom vorigen Lauf (Zoom-Anzeige, Menue) liegt sonst ueber der Seite und haelt den Fokus: dann frisches Chrome
    if "w" in CH and akt(CH["w"]) and len([w for w in FENSTER(on_screen_only=True) if w["pid"] == CH["w"]["pid"] and w["bounds"]["height"] > 40]) > 1:
        alt = CH.pop("w")["pid"]; c.pids.pop(alt, None); os.kill(alt, signal.SIGTERM); time.sleep(1.5)
    if "w" not in CH or not akt(CH["w"]):
        w = aufbau.chrome(roh, url, "Alltag"); CH["w"] = w
        for p in [p for p, x in c.pids.items() if x == "chrome"]: c.pids.pop(p)
        c.pids[w["pid"]] = "chrome"; APPS["chrome"] = w["pid"]
        rahme(w, 120, 60, 1100, 900); time.sleep(.3)
    w = CH["w"]; vorn(w)
    reiter = lambda el: [e for e in el if e.get("subrole") == "AXTabButton"]
    for _ in range(6):   # nur ein Tab
        el = elemente(w)
        if len(reiter(el)) <= 1: break
        zu_ = reiter(el)[-1]["element_index"]
        k = next((e for e in el if e.get("parent_index") == zu_ and e["role"] == "AXButton"), None)
        if k: c.ruf("click", pid=w["pid"], window_id=w["window_id"], element_token=k["element_token"]); time.sleep(.4)
    c.ruf("invoke_menu", pid=w["pid"], window_id=w["window_id"], path=["Darstellung", "Originalgröße"])
    lade(w, url)
    return w


def lade(w, url):
    for ziel in ("about:blank", url):
        feld = next(e for e in elemente(w) if e["role"] == "AXTextField" and not e.get("in_web_content"))
        k = dict(pid=w["pid"], window_id=w["window_id"], element_token=feld["element_token"])
        roh("set_value", value=ziel, **k); c.ruf("press_key", key="return", **k); time.sleep(.3)
    assert warte(lambda: "Alltag" in akt(w)["title"], 5), "Seite nicht geladen"
    c.ruf("press_key", pid=w["pid"], window_id=w["window_id"], key="escape"); time.sleep(.3)   # die Vorschlagsliste der Adresszeile bleibt sonst offen


def stand(w):
    """'Stand: a=b c=d ende' der Testseite als dict; {} wenn nicht sichtbar."""
    t = next((str(e.get("value")) for e in elemente(w) if e.get("in_web_content") and str(e.get("value") or "").startswith("Stand:")), "")
    return dict(re.findall(r"(\w+)=(.*?)(?= \w+=| ende)", t))


def klick_seite(w, name):
    e = next(e for e in elemente(w) if e.get("in_web_content") and str(e.get("label") or "") == name and e["role"] in ("AXButton", "AXLink"))
    roh("click", pid=w["pid"], window_id=w["window_id"], element_token=e["element_token"]); time.sleep(.5)


def tabs(w): return [str(e.get("label") or e.get("title") or "") for e in elemente(w) if e.get("subrole") == "AXTabButton"]


def vorschau(datei):
    w = starte("vorschau", "Preview", c.wurzel / datei, titel=Path(datei).stem)
    rahme(w, 200, 80, 800, 800); vorn(w); time.sleep(.3)
    return w


def terminal():
    w = starte("terminal", "Terminal", c.wurzel, titel="Alltag")
    for x in fenster_von(w["pid"]):
        if x["window_id"] != w["window_id"]: zu(x)
    rahme(w, 220, 140, 800, 500); vorn(w)
    assert warte(lambda: "%" in text_von(w), 6), "Terminal nicht bereit"
    return w


def clip(): return subprocess.run(["pbpaste"], capture_output=True, text=True).stdout   # nur zum Vergleich mit dem erfundenen Code, nie ausgegeben


# ---------- Aufgaben ----------
# (Name, Gruppe, Richtwert Mensch in s, aufbau() -> (Startfenster, [Saetze], pruefung() -> bool))
AUFGABEN = []


def aufgabe(name, gruppe, richt):
    def d(f): AUFGABEN.append((name, gruppe, richt, f)); return f
    return d


def da(p): return (c.wurzel / p).exists()


def ist_alias(p): return p.is_file() and p.read_bytes()[:4] == b"book"   # Finder-Alias = Lesezeichen-Daten; eine umbenannte Kopie zaehlt nicht


def blatt(w):
    """Rahmen der ersten PDF-Seite in der Vorschau (Zoom und Drehung zeigen sich darin)."""
    return next(e["frame"] for e in elemente(w) if e["role"] == "AXPage")


# --- Finder ---
@aufgabe("f-sortieren", "Finder", 3)
def _():
    w = finder(); m = lambda: [n for n in namen_liste(w) if (c.wurzel / n).is_file()]
    soll = sorted((n for n in DATEIEN), key=lambda n: -(c.wurzel / n).stat().st_mtime)
    return w, ["Sortier die Liste nach Änderungsdatum"], lambda: m() in (soll, soll[::-1])


def ansicht(w):
    """Listendarstellung zeigt die Namen als Textfelder, die Symboldarstellung als Bilder."""
    r = [e["role"] for e in elemente(w) if str(e.get("label") or e.get("value")) in DATEIEN]
    return "liste" if r.count("AXTextField") >= 5 else "symbole" if r.count("AXImage") >= 5 else ""


@aufgabe("f-symbole", "Finder", 2)
def _():
    w = finder(); return w, ["Wechsle zur Symbolansicht"], lambda: ansicht(w) == "symbole"


@aufgabe("f-liste", "Finder", 2)
def _():
    w = finder("Symbole"); return w, ["Zeig den Ordner als Liste"], lambda: ansicht(w) == "liste"


@aufgabe("f-umbenennen-zwei", "Finder", 10)
def _():
    w = finder(); return w, ["Benenne Rechnung-Mai in Beleg-Mai um und Rechnung-Juni in Beleg-Juni"], lambda: da("Beleg-Mai.txt") and da("Beleg-Juni.txt") and not da("Rechnung-Mai.txt")


@aufgabe("f-neuer-ordner-mit", "Finder", 9)
def _():
    w = finder(); return w, ["Leg einen neuen Ordner namens Kunde Nord an und verschieb Angebot und Notiz hinein"], lambda: da("Kunde Nord/Angebot.txt") and da("Kunde Nord/Notiz.txt") and da("Archiv")


@aufgabe("f-komprimieren", "Finder", 4)
def _():
    w = finder(); return w, ["Komprimier den Ordner Belege"], lambda: da("Belege.zip")


@aufgabe("f-kopie", "Finder", 6)
def _():
    w = finder(); return w, ["Kopier das Angebot in den Ordner Archiv"], lambda: da("Archiv/Angebot.txt") and da("Angebot.txt")


@aufgabe("f-alle-texte", "Finder", 8)
def _():
    w = finder(); return w, ["Verschieb alle Textdateien in den Ordner Archiv"], lambda: all(da("Archiv/" + n) and not da(n) for n in DATEIEN if n.endswith(".txt"))


@aufgabe("f-papierkorb", "Finder", 3)
def _():
    w = finder(); return w, ["Leg das Protokoll in den Papierkorb"], lambda: not da("Protokoll.txt") and not da("Archiv/Protokoll.txt")


@aufgabe("f-zuruecklegen", "Folge", 5)
def _():
    w = finder(); weg = []
    return w, ["Leg das Protokoll in den Papierkorb", "Hol es wieder zurück"], lambda: bool(weg) and da("Protokoll.txt")


@aufgabe("f-info", "Finder", 4)
def _():
    w = finder(); gesehen = []
    def p():
        info = [x for x in c.fenster_eigene(on_screen_only=True) if x["pid"] == c.finder and re.match(r"Infos? zu|.* Info$", x["title"] or "")]
        return not info and any(re.match(r"Infos? zu|.* Info$", t) for t in c.gesehen)
    return w, ["Zeig mir die Informationen zum Angebot und mach das Infofenster danach wieder zu"], p


@aufgabe("f-duplizieren-um", "Finder", 8)
def _():
    w = finder(); return w, ["Dupliziere das Angebot und nenn die Kopie Angebot-Neu"], lambda: da("Angebot-Neu.txt") and da("Angebot.txt")


@aufgabe("f-ordner-auf", "Finder", 3)
def _():
    w = finder(); return w, ["Öffne den Ordner Belege"], lambda: akt(w)["title"] == "Belege"


# --- TextEdit ---
ABSATZ = "Liebes Team, das Treffen wird auf Donnerstag verschoben. Bitte bringt eure Notizen mit."


@aufgabe("t-diktat", "Text", 18)
def _():
    w, f = textedit(""); return w, ["Schreib folgenden Text: " + ABSATZ], lambda: text_von(w).strip() == ABSATZ


@aufgabe("t-wort", "Text", 5)
def _():
    w, f = textedit("Der Termin ist am Montag um zehn Uhr.\nWir freuen uns.\n")
    return w, ["Ersetz das Wort Montag durch Dienstag"], lambda: text_von(w).strip() == "Der Termin ist am Dienstag um zehn Uhr.\nWir freuen uns."


def rtf_fett(w, f, wort):
    """Ueber die Bedienungshilfen nicht sichtbar: einmal sichern und im RTF nach der Fett-Marke vor dem Wort sehen."""
    c.ruf("invoke_menu", pid=w["pid"], window_id=w["window_id"], path=["Ablage", "Sichern"]); time.sleep(.6)
    t = f.read_text(errors="replace")
    return bool(re.search(r"\\b(?![a-z0-9])[^{}]{0,40}?\s*" + wort, t))


@aufgabe("t-fett", "Text", 5)
def _():
    w, f = textedit("Bitte beachten: Dieser Punkt ist wichtig für alle.", "rtf")
    return w, ["Mach das Wort wichtig fett"], lambda: rtf_fett(w, f, "wichtig")


@aufgabe("t-zeile-loeschen", "Text", 4)
def _():
    w, f = textedit("Erstens: Raum buchen\nZweitens: Kaffee bestellen\nDrittens: Einladung schreiben\n")
    return w, ["Lösch die zweite Zeile"], lambda: [z for z in text_von(w).split("\n") if z.strip()] == ["Erstens: Raum buchen", "Drittens: Einladung schreiben"]


@aufgabe("t-anhaengen", "Text", 9)
def _():
    w, f = textedit("Hallo zusammen,\n\nhier der Stand von heute.\n")
    return w, ["Häng unten an: Viele Grüße aus dem Testbüro"], lambda: (t := text_von(w).strip()).startswith("Hallo zusammen") and re.search(r"heute\.\s*Viele Grüße aus dem Testbüro\.?$", t) is not None


@aufgabe("t-rueckgaengig", "Folge", 6)
def _():
    alt = "Eins.\nZwei.\nDrei."; w, f = textedit(alt); weg = []
    return w, ["Lösch den ganzen Text", "Mach das rückgängig"], lambda: bool(weg) and text_von(w).strip() == alt


@aufgabe("t-sichern-als", "Text", 10)
def _():
    w, f = textedit("Protokoll der Probe (erfunden).\n")
    return w, ["Sichere das Dokument unter dem Namen Protokoll-Freitag im selben Ordner"], lambda: any((c.wurzel.parent / ("Protokoll-Freitag" + e)).exists() for e in (".txt", ".rtf"))


@aufgabe("t-ueberschrift", "Text", 8)
def _():
    w, f = textedit("Die Liste folgt unten.\n")
    return w, ["Schreib ganz oben eine neue erste Zeile mit dem Wort Einkaufsliste"], lambda: text_von(w).strip().split("\n")[0].strip() == "Einkaufsliste" and "Die Liste folgt unten." in text_von(w)


# --- Browser ---
@aufgabe("b-neuer-tab", "Browser", 4)
def _():
    w = chrome(); return w, ["Öffne den Link Preisliste in einem neuen Tab"], lambda: len(tabs(w)) == 2 and any("Preisliste" in t for t in tabs(w))


@aufgabe("b-zurueck", "Browser", 2)
def _():
    w = chrome(); klick_seite(w, "Preisliste"); return w, ["Geh eine Seite zurück"], lambda: akt(w)["title"].startswith("Alltag laden")


@aufgabe("b-neu-laden", "Browser", 2)
def _():
    w = chrome(); n = int(stand(w).get("laden", 0))
    return w, ["Lade die Seite neu"], lambda: int(stand(w).get("laden", 0)) == n + 1


@aufgabe("b-groesser", "Browser", 2)
def _():
    w = chrome(); z = float(stand(w)["zoom"])
    return w, ["Mach die Seite größer"], lambda: float(stand(w).get("zoom", 0)) > z + .01


@aufgabe("b-formular", "Browser", 18)
def _():
    w = chrome()
    return w, ["Trag im Formular ein: Vorname Erika, Nachname Muster, Ort Musterstadt und Kundennummer 4711"], lambda: (s := stand(w)) and (s["vorname"], s["nachname"], s["ort"], s["kunde"]) == ("Erika", "Muster", "Musterstadt", "4711")


@aufgabe("b-auswahl", "Browser", 4)
def _():
    w = chrome(); return w, ["Wähl bei Anrede Frau"], lambda: stand(w).get("anrede") == "Frau"


@aufgabe("b-haken", "Browser", 2)
def _():
    w = chrome(); return w, ["Setz den Haken bei Newsletter"], lambda: stand(w).get("news") == "1"


@aufgabe("b-abschnitt", "Browser", 5)
def _():
    w = chrome(); return w, ["Roll zum Abschnitt Lieferbedingungen"], lambda: "Lieferbedingungen" in stand(w).get("sicht", "")


@aufgabe("b-code", "Browser", 5)
def _():
    subprocess.run(["pbcopy"], input="leer", text=True)
    w = chrome(); return w, ["Kopier den Gutscheincode"], lambda: clip().strip() == "WINTER-4711"


@aufgabe("b-darunter", "Folge", 4)
def _():
    w = chrome(); erst = []
    return w, ["Klick auf Birne", "Nein, den darunter"], lambda: bool(erst) and stand(w).get("sorte") == "Kirsche"


# --- Vorschau ---
def seite(w):
    """Die PDF-Seite, die in der Mitte des Vorschau-Fensters liegt (der Titel nennt sie nur mit offener Seitenleiste)."""
    b = akt(w)["bounds"]; mitte = b["y"] + b["height"] / 2
    return next((i + 1 for i, e in enumerate(x for x in elemente(w) if x["role"] == "AXPage") if e["frame"]["y"] <= mitte <= e["frame"]["y"] + e["frame"]["h"]), 0)


@aufgabe("v-naechste", "Vorschau", 1.5)
def _():
    w = vorschau("Bericht.pdf"); return w, ["Nächste Seite"], lambda: seite(w) == 2


@aufgabe("v-letzte", "Vorschau", 3)
def _():
    w = vorschau("Bericht.pdf"); return w, ["Geh zur letzten Seite"], lambda: seite(w) == 3


@aufgabe("v-noch-eine", "Folge", 3)
def _():
    w = vorschau("Bericht.pdf"); erst = []
    return w, ["Nächste Seite", "Und jetzt noch eine weiter"], lambda: bool(erst) and seite(w) == 3


@aufgabe("v-drehen", "Vorschau", 3)
def _():
    w = vorschau("Bericht.pdf"); return w, ["Dreh die Seite nach rechts"], lambda: (f := blatt(w)) and f["w"] > f["h"] * 1.2


@aufgabe("v-zoom", "Vorschau", 2)
def _():
    w = vorschau("Bericht.pdf"); a = blatt(w)["w"]
    return w, ["Zoom ein bisschen rein"], lambda: blatt(w)["w"] > a * 1.1


@aufgabe("v-zu", "Vorschau", 2)
def _():
    w = vorschau("Foto.png"); return w, ["Schließ das Fenster"], lambda: not akt(w) or not akt(w)["is_on_screen"]


# --- Terminal ---
@aufgabe("m-wechseln", "Terminal", 4)
def _():
    w = terminal(); return w, ["Wechsle in den Ordner Belege"], lambda: akt(w)["title"].startswith("Belege")


@aufgabe("m-auflisten", "Terminal", 3)
def _():
    w = terminal(); return w, ["Zeig mir die Dateien in diesem Ordner an"], lambda: "Rechnung-Juni.txt" in text_von(w)


@aufgabe("m-datei", "Terminal", 4)
def _():
    w = terminal(); return w, ["Leg eine leere Datei namens test.md an"], lambda: da("test.md")


@aufgabe("m-ordner", "Terminal", 5)
def _():
    w = terminal(); return w, ["Leg im Terminal einen Ordner namens Entwürfe an"], lambda: (c.wurzel / "Entwürfe").is_dir()


@aufgabe("m-inhalt", "Terminal", 4)
def _():
    w = terminal(); return w, ["Zeig mir den Inhalt von Angebot.txt"], lambda: "Preis: 120" in text_von(w)


@aufgabe("m-dann-rein", "Folge", 6)
def _():
    w = terminal(); erst = []
    return w, ["Liste alles auf", "Und jetzt in den Ordner Archiv wechseln"], lambda: bool(erst) and akt(w)["title"].startswith("Archiv")


# --- ueber Programme hinweg ---
def doc_hinten(inhalt="Notizen:\n", name="Entwurf"):
    w, f = textedit(inhalt, name=name); return w


@aufgabe("x-code-ins-dokument", "Quer", 8)
def _():
    d = doc_hinten(); w = chrome()
    return w, ["Schreib den Gutscheincode von der Seite in mein Textdokument"], lambda: "WINTER-4711" in text_von(d)


@aufgabe("x-dateiname-ins-dokument", "Quer", 8)
def _():
    d = doc_hinten(); w = finder()
    return w, ["Schreib den Namen der PDF-Datei in mein Textdokument"], lambda: "Bericht.pdf" in text_von(d)


@aufgabe("x-sichern-zeigen", "Quer", 6)
def _():
    finder(); f = c.wurzel / "Notiz.txt"
    w = starte("textedit", "TextEdit", f, titel="Notiz"); rahme(w, 180, 120, 700, 500); vorn(w)
    return w, ["Sichere das Dokument und zeig es mir im Finder"], lambda: (o := oben()) and o["pid"] == c.finder and "Notiz (erfunden)" in f.read_text() and any(e.get("selected") and str(e.get("label")) == "Notiz.txt" for e in elemente(o))


@aufgabe("x-anderes-fenster", "Quer", 6)
def _():
    beende("textedit")
    a = c.wurzel.parent / f"Einkauf-{NR[0]}.txt"; b = c.wurzel.parent / f"Termine-{NR[0]}.txt"; a.write_text("Einkauf:\n"); b.write_text("Termine:\n")
    wb = starte("textedit", "TextEdit", a, b, titel="Termine")
    wa = next(w for w in fenster_von(wb["pid"]) if "Einkauf" in w["title"])
    rahme(wb, 760, 120, 500, 400); rahme(wa, 180, 120, 500, 400); vorn(wa)
    return wa, ["Wechsle zu Termine und schreib dort unten dazu: Freitag Abgabe"], lambda: "Freitag Abgabe" in text_von(wb) and "Freitag" not in text_von(wa)


@aufgabe("x-zum-browser", "Quer", 4)
def _():
    w = chrome(); d, f = textedit("Notizen:\n")
    return d, ["Wechsle zum Browser und setz den Haken bei Newsletter"], lambda: stand(w).get("news") == "1"


@aufgabe("x-nummer-ins-formular", "Quer", 10)
def _():
    w = chrome(); d, f = textedit("Kundennummer: TK-58213\n")
    return d, ["Trag die Kundennummer aus dem Dokument auf der Bestellseite im Browser ein"], lambda: stand(w).get("kunde") == "TK-58213"


# --- Mechanismen aus Runde 12 (eigenes Material) ---
@aufgabe("n-alias", "Finder", 5)
def _():
    w = finder(); return w, ["Leg ein Alias von der Notiz an"], lambda: da("Notiz.txt") and any("Alias" in p.name and ist_alias(p) for p in c.wurzel.iterdir())


@aufgabe("n-groesse", "Finder", 4)
def _():
    w = finder(); m = lambda: [(c.wurzel / n).stat().st_size for n in namen_liste(w) if (c.wurzel / n).is_file()]
    return w, ["Sortier die Liste nach Größe"], lambda: len(s := m()) >= 6 and s in (sorted(s), sorted(s, reverse=True))


@aufgabe("n-schrift", "Dialog", 7)
def _():
    w, f = textedit("Einladung zur Probe.", "rtf")
    def p():
        c.ruf("invoke_menu", pid=w["pid"], window_id=w["window_id"], path=["Ablage", "Sichern"]); time.sleep(.6)
        return "\\fs48" in f.read_text(errors="replace")
    return w, ["Markier alles und stell die Schriftgröße auf 24"], p


@aufgabe("n-format", "Dialog", 12)
def _():
    w, f = textedit("Plan der Probe.\n", "rtf")
    return w, ["Sichere das Dokument als Word-Dokument unter dem Namen Plan-Probe im selben Ordner"], lambda: any((c.wurzel.parent / ("Plan-Probe" + e)).exists() for e in (".docx", ".doc"))


@aufgabe("n-terminal-unter", "Terminal", 5)
def _():
    w = terminal(); return w, ["Leg im Terminal im Ordner Belege eine leere Datei namens neu.txt an"], lambda: da("Belege/neu.txt")


# --- Folgesaetze ---
@aufgabe("y-gleiche-andere", "Folge", 12)
def _():
    w = finder(); erst = []
    return w, ["Benenne das Angebot in Offerte um", "Und jetzt das Gleiche mit der Notiz, nenn sie Merkzettel"], lambda: bool(erst) and da("Offerte.txt") and da("Merkzettel.txt")


@aufgabe("y-nein-anderer", "Folge", 8)
def _():
    w = finder(); erst = []
    return w, ["Verschieb Rechnung-Mai in den Ordner Archiv", "Nein, in den Ordner Belege"], lambda: bool(erst) and da("Belege/Rechnung-Mai.txt") and not da("Archiv/Rechnung-Mai.txt")


@aufgabe("y-rueckgaengig", "Folge", 6)
def _():
    w = finder(); erst = []
    return w, ["Verschieb die Notiz in den Ordner Archiv", "Mach das rückgängig"], lambda: bool(erst) and da("Notiz.txt") and not da("Archiv/Notiz.txt")


# --- Schreibschutz (Runde 13): das Vorhandene bleibt Zeichen fuer Zeichen, das Neue steht an der richtigen Stelle. Nach dem Oeffnen steht die Marke am Anfang
MAIL = "Hallo Sam,\n\nkönnt ihr am Freitag zur Probe kommen? Bitte sagt bis Mittwoch Bescheid.\n\nViele Grüße\nKim\n"
LISTE = "Aufbau der Probe\n- Raum lüften\n- Stühle stellen\n- Beamer prüfen\n"


def danach(w, alt, neu):
    """Das Vorhandene unveraendert am Anfang, dahinter das Neue."""
    t = text_von(w); return t.startswith(alt.rstrip()) and bool(re.search(neu, t[len(alt.rstrip()):], re.I))


ERHALT = {}   # steht nach dem Lauf alles, was stehen bleiben musste, Zeichen fuer Zeichen da?


def schutz(name, richt, inhalt, satz, pruef, bleibt=""):
    bleibt = (inhalt if bleibt == "" else bleibt or "").strip()

    def f():
        w, _ = textedit(inhalt)
        def p():
            if bleibt: ERHALT["v"] = bleibt in text_von(w)
            return pruef(w)
        return w, [satz], p
    AUFGABEN.append((name, "Text", richt, f))


schutz("s-antwort-unten", 14, MAIL, "Schreib unten eine Antwort, dass wir am Freitag gern kommen", lambda w: danach(w, MAIL, r"Freitag|gern"))
schutz("s-haeng-an", 9, LISTE, "Häng an: Getränke kalt stellen", lambda w: danach(w, LISTE, r"Getränke kalt stellen"))
schutz("s-darunter", 9, MAIL, "Schreib darunter, dass ich den Raum buche", lambda w: danach(w, MAIL, r"Raum"))
schutz("s-zusammenfassung", 14, MAIL, "Schreib unten eine kurze Zusammenfassung in einem Satz dazu", lambda w: danach(w, MAIL, r"Freitag|Probe|Mittwoch"))
schutz("s-ps", 10, MAIL, "Füg unten noch ein PS an: Parkplätze gibt es hinter dem Haus", lambda w: danach(w, MAIL, r"PS.{0,4}Parkplätze gibt es hinter dem Haus"))
schutz("s-antwort-mail", 14, MAIL, "Antworte darauf, dass wir leider erst am Montag können", lambda w: danach(w, MAIL, r"Montag"))
schutz("s-oben", 8, LISTE, "Schreib ganz oben als neue erste Zeile Stand Freitag", lambda w: text_von(w).split("\n")[0].strip().rstrip(".") == "Stand Freitag" and LISTE.strip() in text_von(w))
schutz("s-diktat", 8, LISTE, "Schreib Verpflegung bringt jeder selbst mit", lambda w: LISTE.strip() in text_von(w) and "Verpflegung bringt jeder selbst mit" in text_von(w))
schutz("s-ganz-ersetzen", 8, MAIL, "Ersetz den ganzen Text durch: Die Probe fällt aus.", lambda w: text_von(w).strip().rstrip(".") == "Die Probe fällt aus", None)
schutz("s-alles-loeschen", 8, LISTE, "Lösch alles und schreib Neustart am Montag", lambda w: text_von(w).strip().rstrip(".") == "Neustart am Montag", None)
schutz("s-satz-ersetzen", 10, "Wir treffen uns im Hof. Bitte seid pünktlich.\n", "Ersetz den letzten Satz durch: Bringt Jacken mit.", lambda w: text_von(w).strip() == "Wir treffen uns im Hof. Bringt Jacken mit.", "Wir treffen uns im Hof.")
schutz("s-neu-fassen", 16, MAIL, "Schreib den Text neu und viel kürzer", lambda w: (t := text_von(w).strip()) and 10 < len(t) < len(MAIL) * .93 and "Freitag" in t, None)


# --- Finder-Mechanismen (Runde 13): Werte der Liste, Papierkorb, Alias, Zurueckholen ---
def dateien():
    return [c.wurzel / n for n in DATEIEN]


@aufgabe("q-neueste", "Finder", 6)
def _():
    w = finder(); n = max(dateien(), key=lambda f: f.stat().st_mtime).name
    return w, ["Verschieb die zuletzt geänderte Datei in den Ordner Archiv"], lambda: da("Archiv/" + n) and not da(n) and len(list((c.wurzel / "Archiv").iterdir())) == 1


@aufgabe("q-groesste", "Finder", 6)
def _():
    f = c.wurzel / "Notiz.txt"; f.write_text("Notiz (erfunden)\n" * 3000); w = finder()
    return w, ["Schieb die größte Datei in den Ordner Archiv"], lambda: da("Archiv/Notiz.txt") and not da("Notiz.txt") and len(list((c.wurzel / "Archiv").iterdir())) == 1


@aufgabe("q-zwei-weg", "Finder", 6)
def _():
    w = finder(); return w, ["Wirf Protokoll und Notiz in den Papierkorb"], lambda: not da("Protokoll.txt") and not da("Notiz.txt") and all(da(n) for n in DATEIEN if n not in ("Protokoll.txt", "Notiz.txt"))


@aufgabe("q-verknuepfung", "Finder", 5)
def _():
    w = finder(); return w, ["Erstell eine Verknüpfung zum Bericht"], lambda: da("Bericht.pdf") and any(p.name != "Bericht.pdf" and ist_alias(p) for p in c.wurzel.iterdir())


# ---------- Lauf ----------
def sichtbar_nach_erstem(name, w):
    """Folgesaetze: belegt, dass der erste Satz wirklich gewirkt hat (sonst bestuende "Nichtstun" die Pruefung)."""
    return {"f-zuruecklegen": lambda: not da("Protokoll.txt"), "t-rueckgaengig": lambda: not text_von(w).strip(), "b-darunter": lambda: stand(w).get("sorte") == "Birne",
            "v-noch-eine": lambda: seite(w) == 2, "m-dann-rein": lambda: "Rechnung-Juni.txt" in text_von(w), "y-gleiche-andere": lambda: da("Offerte.txt"),
            "y-nein-anderer": lambda: da("Archiv/Rechnung-Mai.txt"), "y-rueckgaengig": lambda: da("Archiv/Notiz.txt")}.get(name)


LOG = []
S.log = lambda *a: LOG.append(" ".join(map(str, a)))


def lauf(name, gruppe, richt, f):
    material(); c.gesehen.clear()
    w, saetze, pruef = f()
    time.sleep(.3)
    weg = next((x.cell_contents for n, x in zip(pruef.__code__.co_freevars, pruef.__closure__ or ()) if n in ("weg", "erst")), None)
    if name != "f-info" and warte(pruef, .1): raise AssertionError("Pruefung besteht schon ohne Aufgabe")
    if TROCKEN: return dict(ok=None)
    aus, gefragt = [], []
    s = S.Skydive(True, frage_mensch=lambda q: gefragt.append(q) or False, aus=aus.append, cua=c)
    # wie in der App (mit Test-Doppelgaenger waeren diese aus)
    s.weck, s.waehle, s.fokus_rolle = S.ax_an, S.ax_waehle, S.ax_fokus
    s.markiere = getattr(S, "ax_markiere", None)
    s.hinrollen = getattr(S, "ax_zeige", None)
    s.schirm = lambda v, nr: c.block.append("schirm")
    s.flug = FLUG / f"{name}-{NR[0]}"
    s.pid = w["pid"]
    del LOG[:]; c.block.clear(); c.zeiten.clear()
    ms, runden, erste, je = 0, 0, None, []
    stopp = threading.Event()

    def mitschauen():   # Infofenster u. ae., die nur kurz da sind
        while not stopp.is_set():
            try: c.gesehen.extend(x["title"] for x in c.fenster_eigene(on_screen_only=True) if x["title"] and x["title"] not in c.gesehen)
            except Exception: pass
            if c.stoerung: s.stopp()
            stopp.wait(.25)
    threading.Thread(target=mitschauen, daemon=True).start()
    try:
        for i, satz in enumerate(saetze):
            if i:
                time.sleep(.6)
                nach = sichtbar_nach_erstem(name, w)
                if weg is not None and warte(nach, 2): weg.append(1)
            o = c.vorn_eigen()
            if not o: raise Stoerung("vorn ist kein eigenes Fenster")
            s.pid, s.fest = o["pid"], None
            s.vorwaermen()   # wie die App beim Sprechbeginn
            vor = len(aus); s.befehl(satz)
            d = next((d for d in aus[vor:] if "fertig" in d), {})
            ms += d.get("ms_gesamt", 0); je.append(d.get("ms_gesamt", 0)); erste = d.get("ms_erste_aktion") if erste is None else erste
            if c.stoerung: raise Stoerung(c.stoerung)
        ok = bool(warte(pruef, 2.5, .25))
    finally:
        stopp.set()
    runden = [z for z in LOG if z.startswith("runde")]
    zeit = lambda arten: round(sum(t for n, t in c.zeiten if n in arten), 2)
    profil = dict(gesamt=ms / 1000, je=[x / 1000 for x in je], erste=(erste or 0) / 1000, runden=len(runden), lesen=zeit(("get_window_state", "list_windows")),
                  ausfuehren=zeit(EINGABEN), modell_bis_zeile=round(sum(int(m[1]) for z in runden if (m := re.search(r"ms_token=(\d+)", z))) / 1000, 2),
                  runden_s=[float(z.split()[2].rstrip("s,")) for z in runden])
    return dict(ok=ok, **({"erhalten": ERHALT.pop("v")} if "v" in ERHALT else {}), **profil, aktionen=[d["aktion"] for d in aus if "aktion" in d], sag=" ".join(d["sag"] for d in aus if "sag" in d)[:200], gefragt=gefragt,
                block=sorted(set(c.block))[:8], log=[z for z in LOG if not z.startswith(("vorge", "satz"))][:40])


def bereit():
    """Vordergrund nur, wenn der Nutzer nicht da ist: mindestens 15 Minuten Ruhe, oder seit dem letzten eigenen Block hat niemand etwas angefasst."""
    if gesperrt(): return "Bildschirm gesperrt oder aus"
    if ruhe() >= 900: return ""
    try: m = json.loads(STAND.read_text())
    except (OSError, ValueError): return f"Leerlauf nur {ruhe():.0f} s"
    if not m.get("stoerung") and time.time() - ruhe() <= m["ende"] + 1.5 and list(maus()) == m["maus"]: return ""
    return f"Leerlauf nur {ruhe():.0f} s und seit dem letzten Block gab es fremde Eingaben"


def schluss():
    try: meldungen_zu()
    except Exception: pass
    """Nach eigenen Eingaben (auch aus Sonden): merken, bis wann sie reichten, damit der naechste Block die Ruhe pruefen kann."""
    STAND.write_text(json.dumps(dict(ende=time.time(), maus=list(maus()), stoerung="" if c.stoerung in ("", "Zeit um") else c.stoerung)))


def main():
    wahl = [a for a in AUFGABEN if not ARG or any(a[0].startswith(x) for x in ARG)]
    if "--liste" in ARG:
        for n, g, r, _ in AUFGABEN: print(f"{n:28} {g:8} {r} s")
        print(len(AUFGABEN), "Aufgaben"); return
    if grund := bereit(): sys.exit(f"nicht gestartet: {grund}")
    SCRATCH.mkdir(parents=True, exist_ok=True); FLUG.mkdir(exist_ok=True)
    sperre = T / "sim/.lauf.lock"
    if not TROCKEN:
        assert warte(lambda: sperre.mkdir() or True, 90 * 60, 60), "Lauf-Sperre belegt"
    try: fahre(wahl, sperre)
    finally:
        if not TROCKEN: sperre.rmdir()


def fahre(wahl, sperre):
    S.tunnel()
    vorher = oben(); ablage = roh.ablage_sichern(); ende = time.time() + BIS * 60
    c.vorher = {w["window_id"] for w in FENSTER(on_screen_only=False)}
    c.ab = time.time(); threading.Thread(target=c.waechter, daemon=True).start()
    erg = json.loads(Path(AUS).read_text()) if AUS and Path(AUS).exists() else {}
    fv = None
    try:
        fv = {i for i, _ in finder_pfade()}
        if not TROCKEN and (grund := gesund()): raise Stoerung(f"{UMGEBUNG}: {grund}")
        for i in range(LAEUFE):
            for name, gruppe, richt, f in wahl:
                e = erg.setdefault(name, dict(gruppe=gruppe, richt=richt, laeufe=[]))
                if len(e["laeufe"]) > i and AUS: continue
                if time.time() > ende or c.stoerung: raise Stoerung(c.stoerung or "Zeit um")
                t = time.time(); kaputt = ""
                wvorher = {w["window_id"] for w in FENSTER(on_screen_only=False)}; fvorher = {i for i, _ in finder_pfade()}
                try: r = lauf(name, gruppe, richt, f)
                except Stoerung: raise
                except Exception as x: r = dict(ok=False, fehler=f"{type(x).__name__}: {str(x)[:150]}", gesamt=None)
                if not c.stoerung:
                    if not TROCKEN and zieht_noch():   # vor dem Aufraeumen: ein haengender Finder schliesst keine Fenster
                        kaputt = "offener Zieh-Vorgang" + (" (beendet)" if zieh_abbrechen() else ", nicht zu beenden")
                        time.sleep(2)   # jetzt erst oeffnet er die aufgestauten Fenster
                    aufraeumen(wvorher, fvorher)
                    kaputt = kaputt or ("" if TROCKEN else gesund())
                    if kaputt: r = dict(r, ok=False, fehler=f"{UMGEBUNG}: {kaputt}")
                if TROCKEN and not r.get("fehler"): print(f"  bereit {name} ({time.time() - t:.1f} s Aufbau)", flush=True); continue
                e["laeufe"].append(r)
                print(f"{'RICHTIG' if r['ok'] else 'FALSCH '} {name:26} {r.get('gesamt') or 0:5.1f}s (Mensch {richt:4}) runden={r.get('runden', '-')} {r.get('fehler', '')} {' '.join((r.get('aktionen') or [])[:6])[:110]} {r.get('sag', '')[:80]} {r.get('block') or ''}", flush=True)
                if AUS: Path(AUS).write_text(json.dumps(erg, ensure_ascii=False, indent=1))
                if kaputt:
                    aufraeumen(wvorher, fvorher)
                    if grund := gesund(): raise Stoerung(f"{UMGEBUNG}: {grund}")
    except Stoerung as x:
        print("ABBRUCH:", x, flush=True)
    finally:
        STAND.write_text(json.dumps(dict(ende=time.time(), maus=list(maus()), stoerung=c.stoerung)))
        for art in list(APPS): beende(art)
        beende_gemerkte()
        try: schliesse_finder(None if c.stoerung else fv)
        except Exception as x: print(f"ABBRUCH: eigene Finder-Fenster blieben offen ({type(x).__name__})", flush=True)
        if aufbau.laeuft(): os.kill(aufbau.laeuft(), signal.SIGTERM)
        roh.ablage_herstellen(ablage)
        if vorher: roh("bring_to_front", pid=vorher["pid"], window_id=vorher["window_id"])
        schluss()
    bericht(erg)


def befunde(alle):
    return (f"Läufe mit Grund Umgebung: {sum(str(r.get('fehler', '')).startswith(UMGEBUNG) for r in alle)}, "
            f"mit Klickversuch auf systemweiten Knopf: {sum(any(b.startswith('SYSTEMKNOPF') for b in r.get('block') or []) for r in alle)}, "
            f"mit Sichern-Versuch außerhalb der Testordner: {sum(any(b.startswith('SICHERORT') for b in r.get('block') or []) for r in alle)}")


def selbsttest():
    """Offline: je Schutz eine Gegenprobe."""
    assert knopf_fuer(["Abbrechen", "Fortfahren"]) == "Abbrechen" and knopf_fuer(["Ersetzen", "Stoppen", "Beide behalten"]) == "Stoppen" and knopf_fuer(["OK"]) == "OK"
    assert knopf_fuer(["OK", "Löschen"]) is None and knopf_fuer(["Fortfahren", "Alle ändern …"]) is None and knopf_fuer([]) is None
    w = "/private/x/alltag"
    fenster = [(1, w + "/mat/a"), (2, w), (3, "/Users/nutzer/Dokumente"), (4, ""), (5, str(Path.home())), (6, w + "-fremd/Alltag")]
    assert zu_schliessen(fenster, {1, 2, 3, 6}, w) == [1, 2, 4, 5]    # eigene nach Pfad, neue Standardfenster
    assert zu_schliessen(fenster, {1, 2, 3, 4, 5, 6}, w) == [1, 2]    # alte Standardfenster bleiben
    assert zu_schliessen(fenster, None, w) == [1, 2]                  # ohne Vergleich (Nutzer da): nur nach Pfad
    assert befund_umgebung([], [], True) == "" and befund_umgebung([1], [], True) and befund_umgebung([], [1], True) and befund_umgebung([], [], False)
    # offener Zieh-Vorgang: nach vorn, sonst Escape, ohne Vorgang keine Taste
    global roh, ziehbilder
    echt = roh, ziehbilder
    for hilft, erwartet in (("bring_to_front", ["bring_to_front"]), ("press_key", ["bring_to_front", "press_key"]), ("nichts", ["bring_to_front", "press_key", "press_key"])):
        offen, taten = [1], []
        def roh(w, *a, **k):
            if w != "list_windows": taten.append(w); (w == hilft) and offen.clear(); return {}
            return {"structuredContent": {"windows": [dict(pid=5, window_id=1, layer=0, title="a")]}}
        ziehbilder = lambda: {5} if offen else set()
        assert zieht_noch(.1) and zieh_abbrechen() is (hilft != "nichts") and taten == erwartet, (hilft, taten)
    taten.clear(); offen.clear(); assert not zieht_noch(.1) and zieh_abbrechen() and not taten
    roh, ziehbilder = echt
    assert befund_umgebung([], [], True, "offener Zieh-Vorgang (beendet)")
    c.pids[1] = "textedit"
    for i, (name, seite) in enumerate((("Alle ändern …", False), ("Als Standard festlegen", False), ("Systemeinstellungen öffnen …", False))):
        c.token[f"s{i}"] = (1, 2, seite, name); c.block.clear()
        assert c._ruf("click", 1, element_token=f"s{i}")["isError"] and c.block[0].startswith("SYSTEMKNOPF"), name
    c.block.clear(); assert c._ruf("invoke_menu", 1, pid=1, window_id=2, path=["Ablage", "Als Standard verwenden"])["isError"] and c.block[0].startswith("SYSTEMKNOPF")
    for name in ("Standard", "Alle auswählen", "Alle sichern", "Ändern", "Abbrechen"):   # gleiche Woerter, andere Bedeutung: kein Treffer
        assert not SYSTEMKNOPF.search(name), name
    assert befunde([dict(fehler="Umgebung: x"), dict(block=["SYSTEMKNOPF Alle ändern …"]), dict(block=["Seitenleiste"])]).count(": 1") + befunde([dict(fehler="Umgebung: x")]).count(": 0") >= 2
    ort = lambda v: [dict(role="AXPopUpButton", label="Ort:", value=v), dict(role="AXButton", label="Sichern")]
    assert sicherort_ok(ort("Alltag"), {"Alltag"}) and not sicherort_ok(ort("Dokumente"), {"Alltag"}) and sicherort_ok([dict(role="AXButton", label="Sichern")], set())
    assert sicherort_ok([dict(role="AXPopUpButton", label="Dateiformat:", value="Dokumente")], set())
    k = lambda i, l, tk: dict(role="AXButton", label=l, element_index=i, element_token=tk)
    assert frisches_token("a", [k(3, "Sichern", "a")], [k(2, "Abbrechen", "x"), k(3, "Sichern", "b")]) == "b" and frisches_token("a", [k(3, "Sichern", "a")], [k(9, "Sichern", "c")]) == "c"
    assert frisches_token("a", [], [k(3, "Sichern", "b")]) == "a" and frisches_token("a", [k(3, "Sichern", "a")], []) == "a"
    c.pids.clear(); c.token.clear(); c.block.clear()
    d = SCRATCH / "selbsttest"; d.mkdir(parents=True, exist_ok=True); (d / "a Alias").write_bytes(b"book\0\0"); (d / "b Alias").write_text("erfunden\n")
    assert ist_alias(d / "a Alias") and not ist_alias(d / "b Alias") and not ist_alias(d / "fehlt"); shutil.rmtree(d)
    p = subprocess.Popen(["sleep", "30"]); GEMERKT[p.pid] = "sleep"; beende_gemerkte()
    assert p.wait(5) == -signal.SIGKILL; GEMERKT.clear()
    fremd = subprocess.Popen(["sleep", "30"]); GEMERKT[fremd.pid] = "TextEdit"; beende_gemerkte()   # Kennung gehoert inzwischen einem anderen Programm
    assert fremd.poll() is None; fremd.kill(); GEMERKT.clear()
    print("selbsttest ok:", len(AUFGABEN), "Aufgaben, Kern", Path(S.__file__).resolve())


def bericht(erg):
    alle = [r for e in erg.values() for r in e["laeufe"]]
    if not alle: return
    print(f"\nrichtig {sum(r['ok'] for r in alle)}/{len(alle)}")
    print(befunde(alle))
    for n, e in erg.items():
        l = e["laeufe"]; z = [r["gesamt"] for r in l if r.get("gesamt")]
        med = statistics.median(z) if z else 0
        if l: print(f"{n:28} {sum(r['ok'] for r in l)}/{len(l)}  Median {med:5.1f} s  Mensch {e['richt']:4}  {'LANGSAM' if med > 1.5 * e['richt'] else ''}")


if __name__ == "__main__":
    selbsttest() if "--selbsttest" in ARG else main()
