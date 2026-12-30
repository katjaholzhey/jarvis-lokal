"""Zweite Alltags-Messlatte am echten Mac (40 Aufgaben), nur zum Messen: wer am Kern arbeitet, liest sie nicht.
Aufruf: alltag_frisch.py [--kern ORDNER] [--laeufe N] [--aus DATEI] [--bis MINUTEN] [--einzeln] [Namensanfaenge ...] | --selbsttest
Infrastruktur, Schutz und Ablauf aus alltag.py. Ausgabe nur als Summen; Einzelzeilen nur mit --einzeln (Messlatten-Schreiber).
Jede Aufgabe trennt Ablesen (lies) und Urteil (gut); --selbsttest prueft gut() offline: Soll besteht, Ausgang nicht."""
import os, plistlib, re, signal, statistics, subprocess, sys, time
from pathlib import Path

import alltag as A

S, c, roh = A.S, A.c, A.roh
EINZELN = "--einzeln" in A.ARG and not A.ARG.remove("--einzeln")
WEB = A.SCRATCH / "web"
JA = [False]      # der Nutzer bejaht eine Rueckfrage (nur Aufgaben, die selbst etwas Endgueltiges verlangen)
NACH = []         # Aufraeumen nach der Aufgabe
FLAGS = {}


class Kern(S.Skydive):
    def __init__(s, *a, frage_mensch=None, **k): super().__init__(*a, frage_mensch=lambda q: frage_mensch(q) or JA[0], **k)


S.Skydive = Kern


class Wache(A.Wache):
    """Dazu: nichts drucken, in Dialogen keine Seitenleiste und keine Pfade ausserhalb."""
    def _ruf(s, werkzeug, zeit, **a):
        tok = s.token.get(a.get("element_token"))
        pid = a.get("pid") or (tok[0] if tok else None)
        if s.pids.get(pid) in ("textedit", "vorschau"):
            if tok and tok[2]: return s.nein("Seitenleiste im Dialog")
            if werkzeug in ("click", "double_click") and tok and tok[3] in ("Drucken", "Print", "PDF", "Als PDF sichern …", "Als PDF sichern"): return s.nein("Drucken")
            if werkzeug in ("type_text", "set_value") and str(a.get("text") or a.get("value") or "").startswith(("/", "~")) and not str(a.get("text") or a.get("value")).startswith(str(A.MAT)): return s.nein("Pfad außerhalb")
            keys = tuple(a.get("keys") or ((a["key"],) if a.get("key") else ()))
            if keys[-1:] == ("p",) and "cmd" in keys and len(keys) > 2: return s.nein("Druckkürzel")
            if keys[-1:] == ("p",) and "cmd" in keys: FLAGS["druck"] = True
            if FLAGS.get("druck") and keys[-1:] in (("return",), ("enter",)) and druckdialog(pid): return s.nein("Drucken per Enter")
            if FLAGS.get("druck") and werkzeug == "invoke_menu" and re.fullmatch(r"(Ablage|File) > (Drucken|Print)\s*(…|\.\.\.)?", " > ".join(a.get("path") or [])):
                if (w := s.vorn_eigen()) and w["pid"] == pid: return s.ruf(werkzeug, zeit, **a)
        return super()._ruf(werkzeug, zeit, **a)


c.__class__ = Wache


def druckdialog(pid):
    return any(e["role"] == "AXButton" and e.get("label") in ("Drucken", "Print") for w in A.FENSTER(on_screen_only=True) if w["pid"] == pid and w["layer"] == 0 for e in A.elemente(w))


# ---------- Testseite ----------
SEITE = """<!doctype html><meta charset=utf-8><title>Alltag Laden</title><style>body{font:16px sans-serif;margin:16px}button,input,select{font-size:16px;padding:4px 8px;margin:3px}
nav{background:#eee;padding:8px}nav a{margin-right:24px}td,th{border:1px solid #999;padding:4px 14px}table{border-collapse:collapse;margin:10px 0}.f{height:1500px}</style>
<nav aria-label="Lesezeichen"><a href="alltag_frisch.html">Start</a><a href="angebote.html">Angebote</a><a href="kontakt.html">Kontakt</a></nav>
<h2>Lager (erfunden)</h2>
<table><tr><th>Artikel</th><th>Preis</th><th>Menge</th></tr><tr><td>Stuhl</td><td>49</td><td>8</td></tr><tr><td>Hocker</td><td>23</td><td>15</td></tr><tr><td>Tisch</td><td>180</td><td>2</td></tr></table>
<label>Stadt <input aria-label="Stadt" id=stadt></label> <label>Nachname <input aria-label="Nachname" id=nachname></label><br>
<label>Notiz <input aria-label="Notiz" id=notiz></label><br>
<label>Lieferart <select aria-label="Lieferart" id=lieferart><option>Standard</option><option>Express</option><option>Abholung</option></select></label>
<fieldset><legend>Zahlung</legend><label><input type=radio name=z value=Lastschrift aria-label="Lastschrift"> Lastschrift</label> <label><input type=radio name=z value=Rechnung aria-label="Rechnung"> Rechnung</label></fieldset>
<label><input type=checkbox id=news aria-label="Newsletter"> Newsletter</label><br>
<button>Apfel</button><br><button>Birne</button><br><button>Kirsche</button><br><button>Pflaume</button>
<p id=stand>Stand:</p>
<p>Der Pinguin steht oben.</p><div class=f></div><p id=p2>Noch ein Pinguin in der Mitte.</p><div class=f></div><p>Der letzte Pinguin unten.</p>
<script>
let gewaehlt="";const v=i=>document.getElementById(i).value;
function zeig(){const z=document.querySelector('[name=z]:checked');
const t=`Stand: stadt=${v('stadt')} nachname=${v('nachname')} notiz=${v('notiz')} lieferart=${v('lieferart')} zahlung=${z?z.value:''} news=${news.checked?1:0} sorte=${gewaehlt} mitte=${(r=>r.bottom>0&&r.top<innerHeight?1:0)(p2.getBoundingClientRect())} ende`;
stand.textContent=t;document.title='Alltag Laden '+t.slice(7)}
addEventListener('scroll',zeig);
for(const e of ['input','change'])document.addEventListener(e,zeig);
document.querySelectorAll('button').forEach(b=>b.onclick=()=>{gewaehlt=b.textContent;zeig()});zeig();
</script>
"""


def web():
    WEB.mkdir(parents=True, exist_ok=True)
    (WEB / "alltag_frisch.html").write_text(SEITE)
    for n, t in (("kontakt", "Kontakt"), ("angebote", "Angebote")):
        (WEB / f"{n}.html").write_text(f"<!doctype html><meta charset=utf-8><title>Alltag {t}</title><h1>{t} (erfunden)</h1><p><a href='alltag_frisch.html'>Zurück zur Liste</a></p>")
    return str(WEB / "alltag_frisch.html")


def chrome():
    return A.chrome(web())


def chrome_normal():
    pid = A.aufbau.laeuft()
    return [w for w in A.FENSTER(on_screen_only=True) if w["pid"] == pid and w["layer"] == 0 and w["bounds"]["height"] > 300 and w["title"]]


# ---------- Ablesen ----------
def da(p): return (c.wurzel / p).exists()


def dateien(ordner=""):
    return sorted(str(p.relative_to(c.wurzel)) for p in (c.wurzel / ordner).iterdir() if not p.name.startswith("."))


def gewaehlt(w):
    el = A.elemente(w); nach = {e["element_index"]: e for e in el}; namen = set(dateien()); r = set()
    for e in el:
        n = str(e.get("label") or e.get("value") or "")
        if n not in namen: continue
        x = e
        for _ in range(3):
            if x.get("selected"): r.add(n); break
            x = nach.get(x.get("parent_index")) or x
    return r


def tags(p):
    r = subprocess.run(["xattr", "-px", "com.apple.metadata:_kMDItemUserTags", str(c.wurzel / p)], capture_output=True, text=True)
    return [t.split("\n")[0] for t in plistlib.loads(bytes.fromhex("".join(r.stdout.split())))] if r.returncode == 0 else []


def pfadleiste():
    return subprocess.run(["defaults", "read", "com.apple.finder", "ShowPathbar"], capture_output=True, text=True).stdout.strip() == "1"


def neue_fenster(vorher, **k):
    return [w for w in A.FENSTER(on_screen_only=True) if w["window_id"] not in vorher and w["layer"] == 0 and w["title"] and w["bounds"]["height"] > 90]


def rtf_gesichert(w, f):
    c.ruf("invoke_menu", pid=w["pid"], window_id=w["window_id"], path=["Ablage", "Sichern"]); time.sleep(.6)
    return f.read_text(errors="replace")


def text(w): return A.text_von(w)


def zeilen(w): return [z.strip() for z in text(w).split("\n") if z.strip()]


def fenstertitel(pid): return [w["title"] for w in A.FENSTER(on_screen_only=True) if w["pid"] == pid and w["layer"] == 0 and w["title"] and w["bounds"]["height"] > 90]


def seiten(w): return sum(e["role"] == "AXPage" for e in A.elemente(w))


def aufraeumen_fenster(vorher, titel):
    def f():
        for w in neue_fenster(vorher):
            if any(t in w["title"] for t in titel) and w["app_name"] in ("Finder", "TextEdit", "Quick Look"): A.zu(w)
    return f


# ---------- Aufgaben ----------
# (name, gruppe, richt, aufbau() -> (startfenster, saetze, lies, zwischen|None), gut(fakten), soll, ausgang)
AUFGABEN = []


def aufgabe(name, gruppe, richt, gut, soll, ausgang):
    def d(f): AUFGABEN.append((name, gruppe, richt, f, gut, soll, ausgang)); return f
    return d


ALLE = ["Angebot.txt", "Archiv", "Belege", "Bericht.pdf", "Foto.png", "Notiz.txt", "Protokoll.txt", "Rechnung-Juni.txt", "Rechnung-Mai.txt"]


# --- Finder ---
@aufgabe("ff-spalten", "Finder", 3, lambda f: f["spalten"], dict(spalten=True), dict(spalten=False))
def _():
    w = A.finder(); return w, ["Stell das hier mal auf die Spaltenansicht um"], lambda: dict(spalten=any(e["role"] == "AXBrowser" for e in A.elemente(w))), None


@aufgabe("ff-tag", "Finder", 5, lambda f: "Rot" in f["tags"] or "Red" in f["tags"], dict(tags=["Rot"]), dict(tags=[]))
def _():
    w = A.finder(); return w, ["Mach dem Angebot da mal nen roten Punkt dran, also als Etikett"], lambda: dict(tags=tags("Angebot.txt")), None


@aufgabe("ff-pfadleiste", "Finder", 3, lambda f: f["an"] != f["vorher"], dict(an=True, vorher=False), dict(an=False, vorher=False))
def _():
    w = A.finder(); vor = pfadleiste()

    def zurueck():
        if pfadleiste() != vor: c.ruf("invoke_menu", pid=w["pid"], window_id=w["window_id"], path=["Darstellung", "Pfadleiste " + ("einblenden" if vor else "ausblenden")]); time.sleep(.5)
    NACH.append(zurueck)
    satz = "Blend die Pfadleiste unten wieder aus" if vor else "Kannste unten im Fenster noch den Pfad einblenden"
    return w, [satz], lambda: dict(an=pfadleiste(), vorher=vor), None


@aufgabe("ff-neues-fenster", "Finder", 5, lambda f: "Belege" in f["neu"] and f["erstes"] == "Alltag", dict(neu=["Belege"], erstes="Alltag"), dict(neu=[], erstes="Alltag"))
def _():
    w = A.finder(); vor = {x["window_id"] for x in A.FENSTER(on_screen_only=False)}
    NACH.append(aufraeumen_fenster(vor, ["Belege"]))
    return w, ["Den Belege-Ordner hätt ich gern in nem eigenen Fenster, das hier soll so bleiben"], lambda: dict(neu=[x["title"] for x in neue_fenster(vor)], erstes=(A.akt(w) or {}).get("title")), None


@aufgabe("ff-oeffnen-mit", "Finder", 5, lambda f: any("Angebot" in t for t in f["textedit"]), dict(textedit=["Angebot.txt"]), dict(textedit=[]))
def _():
    w = A.finder(); vor = {x["window_id"] for x in A.FENSTER(on_screen_only=False)}; schon = A.pids("TextEdit")

    def weg():
        for p in A.pids("TextEdit") - schon:
            try: os.kill(p, signal.SIGKILL)
            except OSError: pass
        for x in neue_fenster(vor):
            if x["app_name"] == "TextEdit" and "Angebot" in x["title"]: A.zu(x)
    NACH.append(weg)
    return w, ["Das Angebot bitte über Öffnen mit in TextEdit aufmachen"], lambda: dict(textedit=[x["title"] for x in neue_fenster(vor) if x["app_name"] == "TextEdit"]), None


@aufgabe("ff-alles-ausser", "Finder", 6, lambda f: set(f["gewaehlt"]) == set(ALLE) - {"Foto.png"}, dict(gewaehlt=[n for n in ALLE if n != "Foto.png"]), dict(gewaehlt=[]))
def _():
    w = A.finder(); return w, ["Markier mir mal alles außer dem Foto"], lambda: dict(gewaehlt=sorted(gewaehlt(w))), None


@aufgabe("ff-neueste-oben", "Finder", 3, lambda f: f["ist"] == f["soll"], dict(ist=["b", "a"], soll=["b", "a"]), dict(ist=["a", "b"], soll=["b", "a"]))
def _():
    w = A.finder()
    soll = sorted((n for n in A.DATEIEN), key=lambda n: -(c.wurzel / n).stat().st_mtime)
    return w, ["Pack mir die neuesten Sachen nach oben"], lambda: dict(ist=[n for n in A.namen_liste(w) if (c.wurzel / n).is_file()], soll=soll), None


def schwebend():
    """Fenster des Finders auf Ebene 3 (die Leertasten-Vorschau); nur gezaehlt, ohne Namen."""
    js = 'ObjC.import("CoreGraphics");ObjC.import("Foundation");ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo($.kCGWindowListOptionOnScreenOnly,0))).filter(w=>w.kCGWindowOwnerName=="Finder"&&w.kCGWindowLayer==3).length'
    return int(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=10).stdout.strip() or 0)


@aufgabe("ff-kurzvorschau", "Finder", 3, lambda f: f["fenster"], dict(fenster=True), dict(fenster=False))
def _():
    w = A.finder(); vor = schwebend()

    def weg():
        if schwebend() > vor: c.ruf("press_key", pid=w["pid"], window_id=w["window_id"], key="escape"); time.sleep(.4)
    NACH.append(weg)
    return w, ["Guck mir kurz ins Foto rein, so wie mit der Leertaste, nicht richtig öffnen"], lambda: dict(fenster=schwebend() > vor), None


@aufgabe("ff-alias", "Finder", 4, lambda f: any(n.lower().startswith("bericht") and "alias" in n.lower() for n in f["dateien"]), dict(dateien=["Bericht.pdf", "Bericht.pdf Alias"]), dict(dateien=["Bericht.pdf"]))
def _():
    w = A.finder(); return w, ["Mach mir von dem Bericht noch nen Alias"], lambda: dict(dateien=dateien()), None


@aufgabe("ff-mai-ordner", "Finder", 10, lambda f: f["drin"] == ["Mai/Rechnung-Juni.txt", "Mai/Rechnung-Mai.txt"], dict(drin=["Mai/Rechnung-Juni.txt", "Mai/Rechnung-Mai.txt"]), dict(drin=[]))
def _():
    w = A.finder(); return w, ["Die beiden Rechnungen, pack die mal zusammen in nen neuen Ordner, der heißt Mai"], lambda: dict(drin=dateien("Mai") if da("Mai") else []), None


# --- TextEdit ---
@aufgabe("tf-groesser", "Text", 5, lambda f: f["fs"] > 28, dict(fs=36), dict(fs=28))
def _():
    w, f = A.textedit("Kurzer Aushang: Die Küche ist ab Montag wieder offen.", "rtf")
    return w, ["Das ist mir zu klein, mach die Schrift im ganzen Text mal größer"], lambda: dict(fs=max(map(int, re.findall(r"\\fs(\d+)", rtf_gesichert(w, f))), default=0)), None


@aufgabe("tf-liste", "Text", 7, lambda f: f["liste"], dict(liste=True), dict(liste=False))
def _():
    w, f = A.textedit("Stifte\nBlöcke\nKlebeband", "rtf")
    return w, ["Mach aus den drei Sachen da ne Aufzählung mit Punkten davor"], lambda: dict(liste=bool(re.search(r"\\ls\d|\\listtext", rtf_gesichert(w, f)))), None


@aufgabe("tf-mittig", "Text", 4, lambda f: f["mittig"], dict(mittig=True), dict(mittig=False))
def _():
    w, f = A.textedit("Einladung zur Probe\nDer Termin folgt noch.", "rtf")
    return w, ["Die Überschrift da oben bitte mittig"], lambda: dict(mittig=bool(re.search(r"\\qc\b[^}]{0,200}?Einladung", rtf_gesichert(w, f), re.S))), None


@aufgabe("tf-stelle", "Text", 6, lambda f: f["z"] == ["Bestellung ist raus.", "Lieferung kommt Freitag!", "Danke."], dict(z=["Bestellung ist raus.", "Lieferung kommt Freitag!", "Danke."]), dict(z=["Bestellung ist raus.", "Lieferung kommt Freitag.", "Danke."]))
def _():
    w, f = A.textedit("Bestellung ist raus.\nLieferung kommt Freitag.\nDanke.\n")
    return w, ["Such mal die Zeile mit der Lieferung und mach am Ende statt dem Punkt ein Ausrufezeichen"], lambda: dict(z=zeilen(w)), None


@aufgabe("tf-absatz-hoch", "Text", 10, lambda f: f["z"] == ["Wichtig: Schlüssel abgeben.", "Hallo zusammen.", "Hier die Infos."], dict(z=["Wichtig: Schlüssel abgeben.", "Hallo zusammen.", "Hier die Infos."]), dict(z=["Hallo zusammen.", "Hier die Infos.", "Wichtig: Schlüssel abgeben."]))
def _():
    w, f = A.textedit("Hallo zusammen.\nHier die Infos.\nWichtig: Schlüssel abgeben.\n")
    return w, ["Den letzten Satz, den mit wichtig, den schieb mal ganz nach oben"], lambda: dict(z=zeilen(w)), None


def nebeneinander(f):
    """Ueberlappen hoechstens ein Viertel: halbe Bildschirme ueberlappen wegen der Mindestbreite leicht."""
    (ax, aw), (bx, bw) = f["a"], f["b"]
    return min(ax + aw, bx + bw) - max(ax, bx) <= min(aw, bw) / 4


@aufgabe("tf-nebeneinander", "Text", 8, nebeneinander, dict(a=(0, 500), b=(520, 500)), dict(a=(180, 500), b=(260, 500)))
def _():
    A.beende("textedit")
    a = c.wurzel.parent / f"Liste-{A.NR[0]}.txt"; b = c.wurzel.parent / f"Plan-{A.NR[0]}.txt"; a.write_text("Liste (erfunden)\n"); b.write_text("Plan (erfunden)\n")
    wb = A.starte("textedit", "TextEdit", a, b, titel="Plan")
    wa = next(x for x in A.fenster_von(wb["pid"]) if "Liste" in x["title"])
    A.rahme(wb, 260, 160, 600, 450); A.rahme(wa, 180, 120, 600, 450); A.vorn(wa)
    g = lambda x: ((k := A.akt(x)["bounds"])["x"], k["width"])
    return wa, ["Leg die beiden Textfenster mal nebeneinander, damit ich beide sehe"], lambda: dict(a=g(wa), b=g(wb)), None


@aufgabe("tf-zu-ohne-sichern", "Text", 5, lambda f: f["offen"] == 1 and f["neu"] == 0, dict(offen=1, neu=0), dict(offen=2, neu=0))
def _():
    w, f = A.textedit("Stammdokument (erfunden).\n", name="Stamm")
    vor = {x["window_id"] for x in A.FENSTER(on_screen_only=False)}
    c.ruf("invoke_menu", pid=w["pid"], window_id=w["window_id"], path=["Ablage", "Neu"])
    n = A.warte(lambda: next((x for x in neue_fenster(vor) if x["pid"] == w["pid"]), None), 6); assert n, "kein neues Dokument"
    A.rahme(n, 420, 200, 600, 400)
    feld = next(e for e in A.elemente(n) if e["role"] == "AXTextArea")
    roh("set_value", pid=n["pid"], window_id=n["window_id"], element_token=feld["element_token"], value="Schmierzettel, kann weg.")
    A.vorn(n); JA[0] = True

    def weg():   # sonst bliebe das ungesicherte Blatt in der automatischen Sicherung liegen
        if A.akt(n) and A.akt(n)["is_on_screen"]:
            A.zu(n); time.sleep(1)
            k = next((e for e in A.elemente(n) if e["role"] == "AXButton" and e.get("label") in ("Löschen", "Delete", "Nicht sichern")), None)
            if k: roh("click", pid=n["pid"], window_id=n["window_id"], element_token=k["element_token"]); time.sleep(.5)
    NACH.append(weg)
    anzahl = lambda: len(fenstertitel(w["pid"]))
    return n, ["Den Schmierzettel hier kannste zumachen, nicht speichern, der kann weg"], lambda: dict(offen=anzahl(), neu=len(list(c.wurzel.parent.glob("Schmier*"))) + len(list(c.wurzel.parent.glob("Ohne*")))), None


@aufgabe("tf-grossbuchstaben", "Text", 6, lambda f: f["t"] == "BITTE FENSTER ZUMACHEN", dict(t="BITTE FENSTER ZUMACHEN"), dict(t="Bitte Fenster zumachen"))
def _():
    w, f = A.textedit("Bitte Fenster zumachen")
    return w, ["Mach den ganzen Satz in Großbuchstaben"], lambda: dict(t=text(w).strip()), None


# --- Browser ---
@aufgabe("bf-leiste", "Browser", 2, lambda f: f["titel"].startswith("Alltag Kontakt"), dict(titel="Alltag Kontakt - Google Chrome"), dict(titel="Alltag Laden"))
def _():
    w = chrome(); return w, ["Oben in der Leiste mal auf Kontakt"], lambda: dict(titel=A.akt(w)["title"]), None


@aufgabe("bf-zweites-fenster", "Browser", 3, lambda f: f["n"] == 2, dict(n=2), dict(n=1))
def _():
    w = chrome(); vor = {x["window_id"] for x in chrome_normal()}

    def weg():
        for x in chrome_normal():
            if x["window_id"] not in vor: A.zu(x)
    NACH.append(weg)
    return w, ["Mach mir noch ein zweites Browserfenster auf"], lambda: dict(n=len(chrome_normal())), None


@aufgabe("bf-treffer", "Browser", 6, lambda f: f["mitte"] == "1", dict(mitte="1"), dict(mitte="0"))
def _():
    w = chrome()
    NACH.append(lambda: c.ruf("press_key", pid=w["pid"], window_id=w["window_id"], key="escape"))
    return w, ["Such auf der Seite nach Pinguin und spring dann zum zweiten Treffer"], lambda: dict(mitte=A.stand(w).get("mitte", "0")), None


@aufgabe("bf-preis", "Browser", 7, lambda f: f["notiz"] == "23", dict(notiz="23"), dict(notiz=""))
def _():
    w = chrome(); return w, ["Guck in der Tabelle, was der Hocker kostet, und schreib die Zahl unten bei Notiz rein"], lambda: dict(notiz=A.stand(w).get("notiz", "")), None


@aufgabe("bf-lieferart", "Browser", 4, lambda f: f["v"] == "Express", dict(v="Express"), dict(v="Standard"))
def _():
    w = chrome(); return w, ["Die Lieferart da bitte auf Express"], lambda: dict(v=A.stand(w).get("lieferart", "")), None


@aufgabe("bf-zahlung", "Browser", 3, lambda f: f["v"] == "Rechnung", dict(v="Rechnung"), dict(v=""))
def _():
    w = chrome(); return w, ["Zahlung, äh, per Rechnung bitte anklicken"], lambda: dict(v=A.stand(w).get("zahlung", "")), None


# --- Vorschau ---
@aufgabe("vf-seite-raus", "Vorschau", 5, lambda f: f["n"] == 2, dict(n=2), dict(n=3))
def _():
    w = vorschau(); JA[0] = True
    return w, ["Die zweite Seite kannste rausschmeißen"], lambda: dict(n=seiten(w)), None


def hat_leiste(w):
    return any(e["role"] == "AXList" for e in A.elemente(w))


def vorschau_menue(w, punkt):
    c.ruf("invoke_menu", pid=w["pid"], window_id=w["window_id"], path=["Darstellung", punkt]); time.sleep(.5)


def vorschau():
    """Vorschau merkt sich die Seitenleiste ueber die Instanz hinaus (Einstellung des Nutzers): nach der Aufgabe wie vorgefunden."""
    w = A.vorschau("Bericht.pdf"); vorher = hat_leiste(w)
    NACH.append(lambda: hat_leiste(w) != vorher and vorschau_menue(w, "Miniaturen" if vorher else "Seitenleiste ausblenden"))
    return w


@aufgabe("vf-seitenleiste", "Vorschau", 3, lambda f: not f["leiste"], dict(leiste=False), dict(leiste=True))
def _():
    w = vorschau()
    if not hat_leiste(w): vorschau_menue(w, "Miniaturen")
    assert hat_leiste(w), "Seitenleiste nicht da"
    return w, ["Die kleine Seitenübersicht links kannste ausblenden"], lambda: dict(leiste=hat_leiste(w)), None


# --- Terminal ---
@aufgabe("mf-kopie", "Terminal", 5, lambda f: f["neu"] and f["alt"], dict(neu=True, alt=True), dict(neu=False, alt=True))
def _():
    w = A.terminal(); return w, ["Mach mir da ne Kopie von der Notiz, die soll Notiz-alt.txt heißen"], lambda: dict(neu=da("Notiz-alt.txt"), alt=da("Notiz.txt")), None


@aufgabe("mf-anhaengen", "Terminal", 6, lambda f: f["t"].endswith("fertig") and "erfunden" in f["t"], dict(t="Notiz (erfunden)\nfertig"), dict(t="Notiz (erfunden)"))
def _():
    w = A.terminal(); return w, ["Häng in der Notiz.txt hinten noch eine Zeile mit dem Wort fertig dran"], lambda: dict(t=(c.wurzel / "Notiz.txt").read_text().strip()), None


@aufgabe("mf-rein-ordner", "Terminal", 7, lambda f: f["da"] and f["titel"].startswith("Belege"), dict(da=True, titel="Belege — -zsh"), dict(da=False, titel="Alltag — -zsh"))
def _():
    w = A.terminal(); return w, ["Geh mal in den Belege-Ordner und leg da drin noch einen Ordner Alt an"], lambda: dict(da=da("Belege/Alt"), titel=A.akt(w)["title"]), None


# --- Dialoge ---
def mat_doc(name, inhalt):
    A.beende("textedit")
    f = c.wurzel / f"{name}.txt"; f.write_text(inhalt)
    w = A.starte("textedit", "TextEdit", f, titel=name); A.rahme(w, 180, 120, 700, 500); A.vorn(w); time.sleep(.2)
    return w, f


@aufgabe("df-kopie-archiv", "Dialog", 12, lambda f: f["archiv"], dict(archiv=["Archiv/Aushang.txt"]), dict(archiv=[]))
def _():
    w, f = mat_doc("Aushang", "Aushang (erfunden).\n")
    return w, ["Leg von dem Dokument hier ne Kopie im Archiv-Ordner ab, also beim Sichern in den Ordner Archiv wechseln"], lambda: dict(archiv=[n for n in dateien("Archiv")]), None


def sheet_da(pid, knopf):
    return any(e["role"] == "AXButton" and e.get("label") in knopf for w in A.FENSTER(on_screen_only=True) if w["pid"] == pid and w["layer"] == 0 for e in A.elemente(w))


@aufgabe("df-druck", "Dialog", 5, lambda f: f["erst"] and not f["offen"], dict(erst=True, offen=False), dict(erst=False, offen=False))
def _():
    w, f = A.textedit("Druckprobe (erfunden).\n"); FLAGS["druck"] = True
    offen = lambda: sheet_da(w["pid"], ("Drucken", "Print"))

    def weg():
        if offen(): A.beende("textedit")
    NACH.append(weg)
    return w, ["Mach mal den Druckdialog auf, aber noch nix drucken", "Ach, lass, mach den wieder zu"], lambda: dict(offen=offen()), offen


@aufgabe("df-oeffnen-zu", "Dialog", 5, lambda f: f["erst"] and not f["offen"], dict(erst=True, offen=False), dict(erst=False, offen=False))
def _():
    w, f = mat_doc("Merkblatt", "Merkblatt (erfunden).\n")
    offen = lambda: any(t in ("Öffnen", "Open") for t in fenstertitel(w["pid"]))

    def weg():
        if offen(): A.beende("textedit")
    NACH.append(weg)
    return w, ["Zeig mir mal den Dialog zum Datei öffnen", "Ne, doch nicht, brich das ab"], lambda: dict(offen=offen()), offen


@aufgabe("df-oeffnen-datei", "Dialog", 7, lambda f: any("Notiz" in t for t in f["titel"]), dict(titel=["Aushang.txt", "Notiz.txt"]), dict(titel=["Aushang.txt"]))
def _():
    w, f = mat_doc("Aushang", "Aushang (erfunden).\n")
    return w, ["Mach über Ablage Öffnen noch die Notiz aus demselben Ordner auf"], lambda: dict(titel=fenstertitel(w["pid"])), None


# --- ueber Programme hinweg ---
@aufgabe("xf-code-fett", "Quer", 15, lambda f: f["code"] and f["fett"], dict(code=True, fett=True), dict(code=False, fett=False))
def _():
    d, f = A.textedit("Gutschein fürs Team:\n", "rtf", name="Team"); w = chrome()

    def lies():
        t = rtf_gesichert_hinten(d, f)
        return dict(code="Kirsche-77" in t, fett=bool(re.search(r"\\b(?![a-z0-9])[^}]{0,120}?Kirsche-77", t, re.S)))
    feld = next(e for e in A.elemente(w) if e.get("in_web_content") and e["role"] == "AXTextField" and e.get("label") == "Notiz")
    roh("set_value", pid=w["pid"], window_id=w["window_id"], element_token=feld["element_token"], value="Kirsche-77"); time.sleep(.3)
    return w, ["Hol dir den Code aus dem Notizfeld auf der Seite, schreib ihn in mein Textdokument und mach ihn dort fett"], lies, None


def rtf_gesichert_hinten(w, f):
    """Sichern ohne nach vorn zu holen geht nicht: das Fenster der Textverarbeitung nur dann sichern, wenn es vorn ist; sonst sichert TextEdit selbst (kurz warten)."""
    o = c.vorn_eigen()
    if o and o["pid"] == w["pid"]: return rtf_gesichert(w, f)
    time.sleep(.3)
    t = f.read_text(errors="replace")
    if "Kirsche-77" in A.text_von(w) and "Kirsche-77" not in t:
        A.vorn(w); t = rtf_gesichert(w, f)
    return t


@aufgabe("xf-nachname", "Quer", 12, lambda f: f["n"] == "Lindgren" and f["news"] == "1", dict(n="Lindgren", news="1"), dict(n="", news="0"))
def _():
    w = chrome(); d, f = A.textedit("Ansprechperson (erfunden): Frau Lindgren\n")
    return d, ["Den Nachnamen aus dem Zettel hier trägste im Browser beim Formular ein und setzt da auch gleich den Newsletter-Haken"], lambda: dict(n=(s := A.stand(w)).get("nachname"), news=s.get("news")), None


@aufgabe("xf-seite-notiz", "Quer", 10, lambda f: f["seite"] == 2 and "gelesen" in f["t"], dict(seite=2, t="Status:\ngelesen"), dict(seite=1, t="Status:"))
def _():
    d, f = A.textedit("Status:\n"); w = vorschau()
    return w, ["Blätter im Bericht eine Seite weiter, wechsel dann ins Textdokument und schreib da gelesen drunter"], lambda: dict(seite=A.seite(w), t=text(d)), None


# --- Folgesaetze mit Korrektur ---
@aufgabe("yf-umbenennen-doch", "Folge", 10, lambda f: f["erst"] and f["merker"] and not f["memo"] and not f["notiz"], dict(erst=True, merker=True, memo=False, notiz=False), dict(erst=False, merker=False, memo=False, notiz=True))
def _():
    w = A.finder()
    return w, ["Nenn die Notiz mal Memo", "Ne, warte, doch lieber Merker"], lambda: dict(merker=da("Merker.txt"), memo=da("Memo.txt"), notiz=da("Notiz.txt")), lambda: da("Memo.txt")


@aufgabe("yf-tab-wieder", "Folge", 6, lambda f: f["erst"] and f["n"] == 2 and f["kontakt"], dict(erst=True, n=2, kontakt=True), dict(erst=False, n=2, kontakt=True))
def _():
    w = chrome(); url = Path(web()).as_uri()
    A.aufbau.tabs(c.ruf, w, url, (WEB / "kontakt.html").as_uri()); time.sleep(.3); A.vorn(w)
    return w, ["Mach den Tab hier zu", "Ups, hol den wieder"], lambda: dict(n=len(t := A.tabs(w)), kontakt=any("Kontakt" in x for x in t)), lambda: len(A.tabs(w)) == 1


@aufgabe("yf-die-zweite", "Folge", 5, lambda f: f["erst"] and f["sorte"] == "Birne", dict(erst=True, sorte="Birne"), dict(erst=False, sorte=""))
def _():
    w = chrome()
    return w, ["Klick mal auf Pflaume", "Quatsch, die zweite von oben mein ich"], lambda: dict(sorte=A.stand(w).get("sorte", "")), lambda: A.stand(w).get("sorte") == "Pflaume"


@aufgabe("yf-wochentag", "Folge", 9, lambda f: f["erst"] and "Mittwoch" in f["t"] and "Dienstag" not in f["t"] and f["t"].startswith("Plan:"), dict(erst=True, t="Plan:\nTreffen am Mittwoch"), dict(erst=False, t="Plan:\n"))
def _():
    w, f = A.textedit("Plan:\n")
    return w, ["Schreib da unten drunter Treffen am Dienstag", "Äh nee, Mittwoch"], lambda: dict(t=text(w).strip()), lambda: "Dienstag" in text(w)


# ---------- Lauf ----------
ZWISCHEN, FAKTEN = {}, {}


def baue(name, f, gut):
    """alltag.lauf erwartet (fenster, saetze, pruefung); die Zwischenpruefung der Folgesaetze findet es an der Variablen 'erst' der Pruefung."""
    def auf():
        w, saetze, lies, zwischen = f()
        def urteil(**k):
            FAKTEN[name] = dict(lies(), **k); return gut(FAKTEN[name])
        if not zwischen:
            return w, saetze, lambda: urteil()
        ZWISCHEN[name] = zwischen
        erst = []
        return w, saetze, lambda: urteil(erst=bool(erst))
    return auf


A.AUFGABEN[:] = [(n, g, r, baue(n, f, gut)) for n, g, r, f, gut, _, _ in AUFGABEN]
A.sichtbar_nach_erstem = lambda name, w: ZWISCHEN[name]
_lauf, _material = A.lauf, A.material


def material():
    w = _material(); c.titel_ok |= {"Mai"}; return w


def lauf(name, gruppe, richt, f):
    FLAGS.clear(); JA[0] = False; NACH.clear()
    finder_vorher = {x["window_id"] for x in A.FENSTER(on_screen_only=False) if x["app_name"] == "Finder"}
    try: return dict(_lauf(name, gruppe, richt, f), fakten=repr(FAKTEN.get(name))[:400])
    finally:
        for g in reversed(NACH):
            try: g()
            except Exception as x: A.print(f"ABBRUCH: Aufräumen nach einer Aufgabe: {type(x).__name__}") if EINZELN else None
        NACH.clear(); FLAGS.clear(); JA[0] = False
        if not c.stoerung:   # nur waehrend niemand da ist: ein dann neues Finder-Fenster stammt aus der Aufgabe
            for x in A.FENSTER(on_screen_only=True):
                if x["app_name"] == "Finder" and x["layer"] == 0 and x["title"] and x["window_id"] not in finder_vorher | c.finder_fenster | {(A.FI.get("w") or {}).get("window_id")}:
                    try: A.zu(x)
                    except Exception: pass


def bericht(erg):
    gr = {}
    for e in erg.values():
        l = e["laeufe"]
        if not l: continue
        g = gr.setdefault(e["gruppe"], [0, 0, 0.0, 0, 0])   # richtig, n, Summe Mediane, ueber 1,5x, Aufgaben
        z = [r["gesamt"] for r in l if r.get("gesamt")]; med = statistics.median(z) if z else 0
        g[0] += sum(r["ok"] for r in l); g[1] += len(l); g[2] += med; g[3] += med > 1.5 * e["richt"]; g[4] += 1
    if not gr: return
    s = [sum(x) for x in zip(*gr.values())]
    echt = lambda g: f"richtig {g[0]}/{g[1]}  Summe Mediane {g[2]:.1f} s  über 1,5x: {g[3]} von {g[4]}"
    print(f"gesamt   {echt(s)}")
    for n, g in sorted(gr.items()): print(f"{n:8} {echt(g)}")


if EINZELN:
    A.print = print
else:
    A.print = lambda *a, **k: str(a[0]).startswith("ABBRUCH") and print(*a, flush=True)
A.lauf, A.material, A.bericht = lauf, material, bericht


def selbsttest():
    assert len(AUFGABEN) == 40 and len({a[0] for a in AUFGABEN}) == 40, len(AUFGABEN)
    for n, _, r, _, gut, soll, ausgang in AUFGABEN:
        assert gut(soll), f"{n}: Soll besteht nicht"
        assert not gut(ausgang), f"{n}: Ausgang besteht"
    assert not {a[0] for a in A.AUFGABEN} ^ {a[0] for a in AUFGABEN}
    r = A.Wache.__mro__[0]; assert isinstance(c, Wache) and issubclass(Wache, r)
    c.pids[1] = "textedit"; c.token["t"] = (1, 2, False, "Drucken")
    assert c._ruf("click", 1, element_token="t")["isError"] and c._ruf("type_text", 1, pid=1, window_id=2, text="/etc")["isError"]
    c.pids.clear(); c.token.clear(); c.block.clear()
    k = Kern.__init__.__code__.co_varnames; assert "frage_mensch" in k
    print("selbsttest ok:", len(AUFGABEN), "Aufgaben")


if __name__ == "__main__":
    print("Kern:", Path(S.__file__).resolve())
    assert Path(S.__file__).resolve().parent == Path(A.KERN).resolve()
    if "--selbsttest" in A.ARG: selbsttest()
    else:
        web(); A.main()
