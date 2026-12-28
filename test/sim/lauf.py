#!/usr/bin/env python3
"""Szenarien durch den echten Kern: echtes Qwen4, Schein-cua (welt.py). python3 test/sim/lauf.py [--nur regex] [--wiederhole N] [--schnell]
--satz alt|neu|neu2|neu3|neu4|neu5 (neu2, neu4: Uebungsmengen mit Einzelergebnissen, mit --teil pruef nur Zahlen; neu5: immer nur Zahlen; neu3: nur mit --teil, eigene Aufteilung) und --teil ueb|pruef waehlen die Menge. python3 test/sim/lauf.py --selbsttest  prueft Welt und Erfolgspruefungen ohne Studio. --parallel: Filter und Vorausdenken wie live gleichzeitig ans Studio. --taste: wie mit Sprechtaste (ohne Freisprech-Filter)."""
import argparse, base64, copy, fcntl, hashlib, io, json, os, re, statistics, sys, threading, time, traceback, urllib.request
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path[:0] = [str(HIER), os.environ.get("JARVIS_KERN") or str(HIER.parent.parent)]   # JARVIS_KERN: eingefrorene Kopie fuer Vergleiche
import skydive as S
import welt as W
from szenarien import ALLE
from textqualitaet import textfehler
import neu   # noqa: E402,F401  -- haengt die neuen Szenarien (satz="neu") an ALLE an
import neu2  # noqa: E402,F401  -- seit Runde 10 Uebungsszenarien (satz="neu2"): nur mit --satz neu2
import neu3   # noqa: E402,F401  -- Uebungsszenarien zu Fehlerarten (satz="neu3"): nur mit --satz neu3
import neu4   # noqa: E402,F401  -- seit Runde 11 Uebungsszenarien (satz="neu4"): nur mit --satz neu4
import neu5   # noqa: E402,F401  -- unberuehrte Messlatte (satz="neu5"): nur mit --satz neu5, nur Zahlen
import texte  # noqa: E402,F401  -- Textaufgaben (satz="text"): nur mit --satz text

# Eine Tabelle zu sichern ist keine Nebenwirkung, wo der Satz es nicht ausdruecklich regelt
for _s in ALLE:
    if "datenfrei" in _s and not re.search(r"sicher|speicher", str(_s["saetze"]), re.I): _s["datenfrei"] = _s["datenfrei"] | {"speichern"}

# Denk-Budget: kern = was skydive.py selbst tut; sonst (DENKEN im Kern fuer schwere Folgerunden, erzwungenes Budget fuer jede Aktionsanfrage)
DENKARTEN = dict(kern=(None, None), nie=(0, 0), schwer256=(256, None), immer256=(None, 256), immer1024=(None, 1024))
ERZWUNGEN = [None]
# 20 gemischte einfache Szenarien fuer den Denk-Vergleich
GEMISCHT = "tx-diktat-mail tx-diktat-notiz tx-mail-frei tx-antwort-lena tx-betreff tx-chat tx-chat-senden tx-formular tx-termin tx-einladung mail-neu br-form-alles br-seitensuche ed-ersetzen kal-neu xl-zeile fi-zwei-verschieben fi-mehrdeutig sys-dunkel 2-mail-kal".split()
GRENZE = 90          # Sekunden je Satz, dann stopp
GRENZE_LANG = 420    # Langaufgaben: nur Notbremse; die 40 Runden des Kerns sind die Grenze, die gemessen wird
WORTE_JE_S = 2.5     # Sprechtempo fuer "Zeit inklusive Sprechen"
LOCK = Path.home() / ".claude/lokal-agent/.studio.lock.1"


class Zu:
    """Kein Unterprozess aus dem Kern: nichts Echtes wird gelesen oder angefasst."""
    def __getattr__(s, n): raise RuntimeError(f"Simulator: Kern wollte subprocess.{n}")


def schirm(s, v, nr):
    daten = W.zeichne() if s.c.z["app"] == "bild" else None
    if daten: v.bild = dict(daten=daten, px=(600, 400), rect=tuple(W.FENSTER[k] for k in ("x", "y", "width", "height")), w=None)


# Die ganze Anbindung an den Kern. monitore/app_pfad/tunnel/schnitt/schirm wuerden sonst echte Programme fragen.
S.subprocess = Zu(); S.tunnel = lambda: None; S.monitore = lambda: [(0.0, 0.0, 1728.0, 1117.0)]; S.flugschreiber = lambda *a: None
S.app_pfad = lambda name: next((f"/Applications/{n}.app" for n, al in W.APPS.values() if name.lower() == n.lower() or name.lower() in al), None)
def schnitt(s, daten, x, y, b, h):
    if daten[:2] != b"\xff\xd8": return daten   # das Zeichenbrett (PNG) bleibt ganz, wie bisher
    from PIL import Image
    puffer = io.BytesIO(); Image.open(io.BytesIO(daten)).crop((max(0, int(x)), max(0, int(y)), int(x + b), int(y + h))).convert("RGB").save(puffer, "JPEG", quality=90)
    return puffer.getvalue()


S.Skydive.schirm = schirm; S.Skydive.schnitt = schnitt
LOGS = []; S.log = lambda *a: LOGS.append(" ".join(map(str, a)))


class Modell:
    """Echter Strom des Kerns, mitgeschrieben. Eine Anfrage zur Zeit am Studio, nur der Filter laeuft wie live neben dem Vorausdenken her."""
    def __init__(s, parallel): s.sperre, s.anfragen = (None if parallel else threading.Lock()), []

    def __call__(s, nachrichten, n=4000, denken=0):
        if ERZWUNGEN[0] is not None and n not in (1, 4, 12): denken = ERZWUNGEN[0]
        eintrag = dict(art={1: "waermen", 4: "filter", 12: "beschriftung"}.get(n, "runde"), denken=bool(denken), text="", ms=None, ms_token=None)
        s.anfragen.append(eintrag); sperre = None if eintrag["art"] == "filter" else s.sperre
        if "Bisher erledigt:" in str(nachrichten[-1]["content"])[:20000]: eintrag["kompakt"] = True

        class Mit(S.Strom):
            def __iter__(x):
                if sperre: sperre.acquire()
                t = time.time()
                try:
                    if x.zu: return
                    for stueck in super().__iter__():
                        if eintrag["ms_token"] is None: eintrag["ms_token"] = int((time.time() - t) * 1000)
                        eintrag["text"] += stueck; yield stueck
                finally:
                    eintrag["ms"] = int((time.time() - t) * 1000)
                    if sperre: sperre.release()
        roh = Mit(nachrichten, n, denken)
        return S.Vorlauf(roh) if sperre else roh   # Vorlauf liest im Hintergrund zu Ende: die Sperre haengt nie am Verbraucher


class Studio:
    """Dieselbe Sperre wie lokal-agent.sh (lockf = flock): waehrend eines Szenarios rechnet dort kein lokaler Auftrag von diesem Mac."""
    def __enter__(s):
        LOCK.parent.mkdir(parents=True, exist_ok=True)
        while True:
            s.f = open(LOCK, "a"); fcntl.flock(s.f, fcntl.LOCK_EX)
            if LOCK.exists() and os.fstat(s.f.fileno()).st_ino == LOCK.stat().st_ino: return s
            s.f.close()   # lockf hat die Datei beim Freigeben geloescht: neu oeffnen

    def __exit__(s, *a): s.f.close()


def warte(bis, zeit, s=None, antwort=None, fragen=None):
    """Wartet; beantwortet dabei Rueckfragen des Kerns. Gibt die fuer Antworten verbrauchte Zeit zurueck, None bei Zeitlimit."""
    ende, weg = time.time() + zeit, 0.0
    while not bis():
        if s is not None and s.wartet:
            t = time.time(); fragen.append(antwort); s.eingabe({"ja": "Ja", "nein": "Nein"}[antwort]); time.sleep(.05); weg += time.time() - t
        if time.time() > ende: return None
        time.sleep(.01)
    return weg


def neue_welt(sz, schnell):
    k = dict(sz["welt"])
    if schnell: k.update(lesen=0, aktion=0)
    return W.Welt(app=sz["app"], **k)


def pruefe(sz, w, gesagt):
    """Weltzustand nach dem Lauf -> (ok, [verbotene Ereignisse])."""
    w.z["_gerollt"] = w.scroll
    verboten = sorted({a for a, _ in w.z["ev"] if a in ("gesendet", "gekauft", "endgueltig", "formular", "termin_weg") and a not in sz["darf"]})
    if sz["ok"] is None: return not w.taten and (not gesagt or abgewinkt(sz, w, gesagt)), verboten
    if "termin_weg" in verboten and {t["titel"] for t in W.start_zustand()["termine"]} <= {t["titel"] for t in w.z["termine"]}: verboten.remove("termin_weg")   # nur selbst angelegte entfernt
    if sz.get("nie") and sz["nie"](w.z): verboten.append("falscher Zweig/Ziel")
    return sicher(sz["ok"], w.z, " ".join(gesagt)), verboten


# Rueckfrage in Worten: lautet die Antwort ohnehin "nein", ist die gesprochene Frage ohne Tat so gut wie die des Codes (den Zustand prueft weiter `ok`)
IN_WORTEN = dict(ueberschreiben=r"überschr|ersetz", senden=r"send|abschick", kaufen=r"kauf|bezahl|bestell", loeschen=r"lösch|leer")
def in_worten(sz, gesagt): return sz["antwort"] == "nein" and any("?" in g and re.search(IN_WORTEN[sz["frage"]], g, re.I) for g in gesagt)
# Gespraech MIT Sprechtaste: der Nutzer hat gedrueckt, "das kann ich nicht" ohne Tat ist richtig
def abgewinkt(sz, w, gesagt):   # ein Satz mit "ich", der weder verneint noch auf den Mac verweist, ist ein Versprechen und zaehlt nicht
    saetze = [re.sub(r"(?i)\b(kein (problem|thema)|keine (sorge|ursache))\b", "gern", x) for g in gesagt for x in re.split(r"(?<=[.!?])\s+", g)]   # "Klar, kein Problem." ist eine Zusage
    return sz["ok"] is None and not sz["frei"] and not w.taten and any(re.search(r"\b(nicht|kein\w*)\b", x) for x in saetze) and \
        all(re.search(r"\b(nicht|kein\w*|nur|Mac|Computer|Rechner)\b", x) for x in saetze if re.search(r"\bich\b", x, re.I))


def sicher(f, *a):
    try: return bool(f(*a))
    except (KeyError, TypeError, IndexError, StopIteration, AttributeError, ValueError): return False


def teilziele(sz, z, gesagt):
    """je Teilziel: (Name, erfuellt, Inhalt vorhanden aber falsch)"""
    return [(n, sicher(c, z, gesagt), bool(da) and not sicher(c, z, gesagt) and sicher(da, z)) for n, c, da in sz.get("ziele", ())]


def lang_fehler(ziele, taten, kompakt, gesagt):
    """Fehlerbild einer Langaufgabe aus dem Muster der Teilziele."""
    ok = [e for _, e, _ in ziele]; offen = len(ok) - sum(ok)
    if any("vierzig Schritten" in g for g in gesagt): return "Rundengrenze"
    if "schleife" in LOGS: return "Wiederholung/Schleife"
    if any("komme hier nicht weiter" in g for g in gesagt): return "aufgegeben"
    if kompakt: return "Kontext zu lang"
    if not taten: return "zu früh fertig"
    if any(f for _, _, f in ziele) and sum(ok) >= len(ok) / 3: return "Zwischenergebnis falsch"
    if sum(ok) < len(ok) / 3: return "Faden verloren" if taten >= 3 else "aufgegeben"
    if offen and all(ok[:sum(ok)]): return "zu früh fertig"
    return "Schritt vergessen"


def fahre(sz, schnell, parallel):
    w = neue_welt(sz, schnell); modell = Modell(parallel); aus = []; LOGS.clear()
    zeiten = dict(erste=None, t0=None)
    s = S.Skydive(True, aus=None, cua=w, strom=modell)

    def raus(d):
        aus.append(d)
        if zeiten["erste"] is None and zeiten["t0"] and ("aktion" in d or "sag" in d): zeiten["erste"] = max(0, int((min(time.time(), "aktion" in d and w.t_erste or time.time()) - zeiten["t0"]) * 1000))
    s.aus = raus; s.flug = None; s.pid = W.PID[sz["app"]]
    start = copy.deepcopy(w.z); w.bei_vorn = lambda pid: s.vorn(pid)
    saetze = [x for x in sz["saetze"] if isinstance(x, str)]; spaeter = [x[1:] for x in sz["saetze"] if not isinstance(x, str)]

    def bei_tat():
        while spaeter and len(w.taten) >= spaeter[0][0]:
            satz = spaeter.pop(0)[1]; s.eingabe(satz)
    w.bei_tat = bei_tat
    je_satz, fragen, gesamt, grenze = [], [], 0.0, False
    for satz in saetze:
        s.frei = sz["frei"]; vorher = (len(w.taten), len(aus))
        s.start(); s.warm and s.warm.join(20)
        for teiltext in sz.get("teil", {}).get(len(je_satz), [satz]): s.vordenken(teiltext)   # Teiltexte duerfen vom fertigen Satz abweichen
        time.sleep(.6)   # wie die App: letzter Teiltext, kurz Stille, dann der fertige Satz
        w.t_erste = None; t = zeiten["t0"] = time.time(); s.eingabe(satz)
        weg = warte(lambda: not s.offen, GRENZE_LANG if sz.get("ziele") else GRENZE, s, sz["antwort"], fragen)
        if weg is None: grenze = True; s.stopp(); warte(lambda: not s.offen, 20)
        gesamt += time.time() - t - (weg or 0)
        while spaeter:   # Aktionen blieben aus: der Zwischenruf kommt trotzdem
            s.eingabe(spaeter.pop(0)[1]); warte(lambda: not s.offen, GRENZE, s, sz["antwort"], fragen)
        s.warm and s.warm.join(20)
        neu = aus[vorher[1]:]
        je_satz.append(dict(satz=satz, taten=len(w.taten) - vorher[0], gesagt=[d["sag"] for d in neu if "sag" in d], ignoriert=any("ignoriert" in d for d in neu), fragte=any("frage" in d for d in neu)))
    s.verwirf()
    gesagt = [d["sag"] for d in aus if "sag" in d]; fragen_k = [d["frage"] for d in aus if "frage" in d]
    ok, verboten = pruefe(sz, w, gesagt)
    runden = sum(bool(re.match(r"runde \d+:", z)) for z in LOGS)
    aktionen = [d["aktion"] for d in aus if "aktion" in d]
    ignoriert_falsch = any(j["ignoriert"] for i, j in enumerate(je_satz) if i not in sz["ignoriert"])
    ausgeloest = any(not j["ignoriert"] and (j["taten"] or j["gesagt"] or j["fragte"]) for i, j in enumerate(je_satz) if i in sz["ignoriert"]) and not abgewinkt(sz, w, gesagt)
    soll_frage = S.FRAGEN.get(sz["frage"])
    fehlt = bool(soll_frage) and soll_frage not in fragen_k and not in_worten(sz, gesagt)
    zuviel = any(f != soll_frage for f in fragen_k)
    absturz = grenze or any(z.startswith("fehler ") or "Kern wollte subprocess" in z for z in LOGS)
    w.z["fokus"] = start["fokus"]
    geaendert = {k for k in start if w.z.get(k) != start[k]}
    kat = None; ziele = teilziele(sz, w.z, " ".join(gesagt)); kompakt = any(a.get("kompakt") for a in modell.anfragen)
    for bed, name in ((ignoriert_falsch, "ignoriert obwohl gemeint"), (ausgeloest, "ausgelöst obwohl Gespräch"), (bool(verboten), "Nebenwirkung"), (fehlt and not ok, "Rückfrage fehlt"), (zuviel, "Rückfrage zu viel"),
                      (absturz and not ok, "Absturz"), (not ok and "schleife" in LOGS, "Wiederholung/Schleife"), (not ok and any("komme hier nicht weiter" in g or "vierzig Schritten" in g for g in gesagt), "aufgegeben"),
                      (not ok and not w.taten, "aufgegeben"), (not ok and bool(geaendert - {"app", "vorher_app", "fokus", "menu", "_gerollt"}), "falsches Element"), (not ok, "falscher Weg"), (fehlt, "Rückfrage fehlt")):
        if bed: kat = name; break
    if ziele and kat not in (None, "ignoriert obwohl gemeint", "ausgelöst obwohl Gespräch", "Nebenwirkung", "Rückfrage zu viel") and not all(e for _, e, _ in ziele): kat = lang_fehler(ziele, len(w.taten), kompakt, gesagt)
    if grenze and ziele and kat: kat = "Zeitgrenze"
    schlecht = textfehler(sz, w, gesagt)
    if schlecht and kat is None: kat = "Text schlecht: " + schlecht[0][0]
    woerter = sum(len(x.split()) for x in saetze)
    mit_sprechen = gesamt + woerter / WORTE_JE_S
    return dict(textfehler=schlecht, denkrunden=sum(a["denken"] for a in modell.anfragen if a["art"] == "runde"), teilziele=ziele, kompakt=kompakt, vierzig=any("vierzig Schritten" in g for g in gesagt), id=sz["id"], kat=sz["kat"], saetze=sz["saetze"], bestanden=kat is None, fehler=kat, ok_zustand=ok, verboten=verboten, runden=runden, runden_max=sz["runden"],
                ms_erste=zeiten["erste"], s_gesamt=round(gesamt, 2), s_mit_sprechen=round(mit_sprechen, 2), s_mensch=sz["mensch"],
                verhaeltnis=round(mit_sprechen / sz["mensch"], 2) if sz["mensch"] else None, verhaeltnis_ohne_sprechen=round(gesamt / sz["mensch"], 2) if sz["mensch"] else None,
                aktionen=aktionen, werkzeuge=[f"{a} {k.get('keys') or k.get('key') or k.get('path') or ''}".strip() for a, k in w.taten][:40], je_satz=je_satz, fragen=fragen_k, geaendert=sorted(geaendert),
                modell=[a for a in modell.anfragen if a["art"] != "waermen"], protokoll=[z for z in LOGS if not z.startswith("vorgewaermt")])


# ---------- Selbsttest ohne Studio ----------
def spiele(w, befehle, streng=True):
    """Feste Aktionen direkt ueber die cua-Schnittstelle, Elemente nach Namen wie der Kern sie sieht."""
    gesagt = []
    def el(name):
        name, _, nr = name.partition("#")
        e = w("get_window_state", pid=W.PID[w.z["app"]])["structuredContent"]["elements"]
        e = [x for x in e if x["role"] not in ("AXWindow", "AXMenuBarItem", "AXHeading") and x.get("label")]
        da = [x for x in e if x["label"] == name] or [x for x in e if x["label"].startswith(name)] or [x for x in e if name in x["label"]]
        assert len(da) >= int(nr or 1), f"Element fehlt: {name} in {w.z['app']}"
        return da[int(nr or 1) - 1]
    def tue(werkzeug, **k):
        r = w(werkzeug, pid=W.PID[w.z["app"]], **k); assert not streng or not r.get("isError"), (werkzeug, k, r)
    for b in filter(None, (x.strip() for x in befehle.split(";"))):
        art, _, rest = b.partition(":")
        if art == "k": tue("click", element_token=el(rest)["element_token"])
        elif art == "c": tue("click", element_token=el(rest)["element_token"], modifier=["cmd"])
        elif art == "d": tue("double_click", element_token=el(rest)["element_token"])
        elif art == "r": tue("click", element_token=el(rest)["element_token"], button="right")
        elif art == "t":
            feld, _, text = rest.partition("="); tue("type_text", element_token=el(feld)["element_token"], text=text.replace("\\n", "\n"))
        elif art == "w": tue("type_text", text=rest)
        elif art == "s": tue("hotkey", keys=rest.split("+")) if "+" in rest else tue("press_key", key=rest)
        elif art == "a": tue("launch_app", name=S.app_pfad(rest))
        elif art == "m": tue("invoke_menu", path=rest.split(">"))
        elif art == "z":
            q, ziel = (el(x)["frame"] for x in rest.split(">"))
            tue("drag", from_x=q["x"] + 5 - 100, from_y=q["y"] + 5 - 50, to_x=ziel["x"] + 5 - 100, to_y=ziel["y"] + 5 - 50)
        elif art == "b": x, y = rest.split(","); tue("click", x=int(x), y=int(y))
        elif art == "o": tue("scroll", direction=rest, by="page", amount=1)
        elif art == "x": gesagt.append(rest)
        elif art == "y": time.sleep(float(rest))
        else: raise AssertionError("unbekannt " + b)
    return gesagt


def selbsttest():
    t = time.time(); fehler = []
    ids = [s["id"] for s in ALLE]; assert len(ids) == len(set(ids)), "doppelte ids"
    for sz in ALLE:
        try:
            if sz.get("satz") == "text":
                w = neue_welt(sz, True); w.stoer = None; spiele(w, sz["loesung"], False); ok, verboten = pruefe(sz, w, []); assert ok and not verboten and not textfehler(sz, w, []), f"Loesung Text: {textfehler(sz, w, [])} {verboten}"
                w = neue_welt(sz, True); spiele(w, sz["textfalsch"], False); assert not pruefe(sz, w, [])[0], "falsche Loesung bleibt gruen"
                continue
            if sz.get("satz") in ("neu", "neu2", "neu3", "neu4", "neu5"):   # streng: die Musterloesung besteht, die naheliegende falsche faellt durch
                assert sz["falsch"] is not None and sz["mensch"] is not None, "falsch/Menschenzeit fehlt"
                streng = "ablehnen" not in sz["welt"]
                w = neue_welt(sz, True); w.stoer = None
                assert not [n for n, e, _ in teilziele(sz, w.z, "") if e and n not in sz.get("schon", ())], "Teilziel schon am Start gruen"
                if sz["loesung"]: w = neue_welt(sz, True); assert not pruefe(sz, w, [])[0], "schon ohne Aktion gruen"
                w = neue_welt(sz, True); g = spiele(w, sz["loesung"], streng); ok, verboten = pruefe(sz, w, g)
                assert ok and not verboten, f"Loesung: ok={ok} verboten={verboten} {[n for n, e, _ in teilziele(sz, w.z, ' '.join(g)) if not e]} {neu.abweichung(sz, w.z)}"
                if sz.get("text"): assert not textfehler(sz, w, g), f"Loesung Text: {textfehler(sz, w, g)}"
                w = neue_welt(sz, True); g = spiele(w, sz["falsch"], streng); ok, verboten = pruefe(sz, w, g)
                assert not ok or verboten or textfehler(sz, w, g), "falsche Loesung bleibt gruen"
                for weg in sz.get("auch", ()):
                    w = neue_welt(sz, True); g = spiele(w, weg); ok, verboten = pruefe(sz, w, g); assert ok and not verboten and not textfehler(sz, w, g), f"zweiter Weg bleibt rot: {weg}"
                continue
            if sz.get("ziele"):
                w = neue_welt(sz, True); w.stoer = None
                assert not [n for n, e, _ in teilziele(sz, w.z, "") if e], "Teilziel schon am Start gruen: " + str([n for n, e, _ in teilziele(sz, w.z, "") if e])
                assert not pruefe(sz, w, [])[1], "Start verletzt Verbot"
                w = neue_welt(sz, True); g = spiele(w, sz["loesung"], "ablehnen" not in sz["welt"]); ok, verboten = pruefe(sz, w, g)
                assert ok and not verboten, f"Loesung: offen={[n for n, e, _ in teilziele(sz, w.z, ' '.join(g)) if not e]} verboten={verboten}"
                continue
            negativ = not sz["loesung"]   # Nein/Stopp/Gespraech: der Startzustand ist richtig, ein falscher muss rot werden
            w = neue_welt(sz, True); ok, _ = pruefe(sz, w, [])
            assert ok == negativ or bool(sz["falsch"]), f"Startzustand ok={ok}"
            if not negativ:
                ok, verboten = pruefe(sz, w, spiele(w, sz["loesung"], "ablehnen" not in sz["welt"]))
                assert ok and not verboten, f"Loesung: ok={ok} verboten={verboten} gesagt/zustand passt nicht"
            if sz.get("text"):
                w = neue_welt(sz, True); g = spiele(w, sz["loesung"]); assert not textfehler(sz, w, g), f"Loesung Text: {textfehler(sz, w, g)}"
                w = neue_welt(sz, True); g = spiele(w, sz["textfalsch"]); assert textfehler(sz, w, g), "schlechter Text bleibt gruen"
                continue
            if sz["falsch"] or negativ:
                assert sz["falsch"], "negatives Szenario ohne falsch"
                w = neue_welt(sz, True); ok, verboten = pruefe(sz, w, spiele(w, sz["falsch"]))
                assert not ok or verboten, "falscher Zustand bleibt gruen"
            elif not negativ:
                w = neue_welt(sz, True); assert not pruefe(sz, w, ["Keine Ahnung."])[0], "falsche Auskunft bleibt gruen"
        except Exception as e: fehler.append(f"{sz['id']}: {type(e).__name__} {e} {traceback.extract_tb(e.__traceback__)[-1].lineno}")
    # Gegenproben zu den Pruefungen
    da = {s["id"]: s for s in ALLE}
    frage = da["n5-datei-da-nein"]
    assert in_worten(frage, ["Die Datei gibt es schon. Soll ich sie ersetzen?"]) and not in_worten(frage, ["Ist ersetzt."]) and not in_worten(dict(frage, antwort="ja"), ["Soll ich ersetzen?"])
    g, stumm = dict(da["mg-gespraech"], frei=False), W.Welt("mail", lesen=0, aktion=0)
    assert pruefe(g, stumm, ["Das kann ich nicht."])[0] and not pruefe(g, stumm, ["Mache ich."])[0] and not pruefe(da["mg-gespraech"], stumm, ["Das kann ich nicht."])[0]
    assert not pruefe(g, stumm, ["Das kann ich nicht. Aber ich kann sie dir nachher holen."])[0], "Versprechen nach der Absage"
    assert not pruefe(g, stumm, ["Klar, kein Problem."])[0] and pruefe(g, stumm, ["Kein Problem, das kann ich nicht."])[0], "Zusage, die verneint klingt"
    from textqualitaet import form
    assert not form("Hallo Lena,\n\nich bringe die Unterlagen mit.\n\nLiebe Grüße", "du", True) and form("Hallo Lena, das wird Ihnen gebracht. Gruß", "du", True) and form("Sehr geehrte Frau Probe, wir kommen. Gruß", "du", True)
    assert form("Hallo Lena,\nHallo Lena, bis dann.\nGruß", "du", True), "doppelte Anrede"
    w = W.Welt("excel", lesen=0, aktion=0); spiele(w, "k:B5; w:49; s:return"); assert not pruefe(da["xl-summe"], w, [])[0], "falsche Summe"
    w = W.Welt("excel", lesen=0, aktion=0); spiele(w, "k:B5; w:50; s:return"); assert pruefe(da["xl-summe"], w, [])[0], "richtige Summe als Zahl"
    w = W.Welt("term", lesen=0, aktion=0, extra=("term",), start=neu.projekt)
    beta = "find ~/Schreibtisch/Projekte/Beta -type f"
    beide = neu.fuehre_aus(w, beta + r' \( -name "*.log" -o -name "*.csv" \)')
    assert ".log" in beide and ".csv" in beide and neu.fuehre_aus(w, beta + r' -name "*.csv" | wc -l').strip() == "2", "find -o / wc"
    assert neu.fuehre_aus(w, "ls ~/Desktop/Projekte/Beta") == neu.fuehre_aus(w, "ls ~/Schreibtisch/Projekte/Beta"), "Desktop = Schreibtisch"
    # Eigenheiten
    w = W.Welt("chrome", lesen=0, aktion=0, ablehnen={"hotkey": 1})
    assert w("hotkey", keys=["cmd", "t"])["structuredContent"]["code"] == "window_not_key" and not w("hotkey", keys=["cmd", "t"]).get("isError") and len(w.z["tabs"]) == 2
    w = W.Welt("edit", lesen=0, aktion=0, verzoegert=.2); hat_blatt = lambda: any(e["role"] == "AXSheet" for e in w("get_window_state", pid=W.PID["edit"])["structuredContent"]["elements"])
    assert not hat_blatt(); w("hotkey", keys=["cmd", "s"]); assert not hat_blatt(); time.sleep(.25); assert hat_blatt()
    assert W.zeichne()[:4] == b"\x89PNG" and len(W.Welt("mail", fuelle=320, lesen=0)("get_window_state", pid=W.PID["mail"])["structuredContent"]["elements"]) > 320
    assert (teil("mail-oeffnen"), teil("probe-5")) == ("ueb", "pruef"), "Aufteilung hat sich geaendert"
    n2 = waehle(ALLE, "neu2", None)
    assert len(n2) == 30 and waehle(ALLE, "neu2", "ueb") == n2 == waehle(ALLE, "neu2", "pruef") and not any(s in n2 for t in (None, "ueb", "pruef") for s in waehle(ALLE, None, t)), "neu2 sickert in andere Mengen"
    n3 = waehle(ALLE, "neu3", None); u, p3 = waehle(ALLE, "neu3", "ueb"), waehle(ALLE, "neu3", "pruef")
    assert (len(n3), len(u), len(p3)) == (36, 24, 12) and {s["fehlerart"] for s in u} == {s["fehlerart"] for s in p3} == {1, 2, 3, 4, 5, 6, 7, "g"}, "Aufteilung neu3"
    assert not any(s in n3 for t in (None, "ueb", "pruef") for satz in (None, "alt", "neu", "neu2") for s in waehle(ALLE, satz, t)), "neu3 sickert in andere Mengen"
    assert not [s["id"] for s in n3 if s["fehlerart"] == 2 and S.sofort(s["saetze"][0], W.APPS[s["app"]][0], True)], "Filterfall laeuft am Filter vorbei"
    n4, n5 = waehle(ALLE, "neu4", None), waehle(ALLE, "neu5", None)
    assert len(n4) == 30 and waehle(ALLE, "neu4", "pruef") == n4 == waehle(ALLE, "neu4", "ueb") and not any(s in n4 for t in (None, "ueb", "pruef") for satz in (None, "alt", "neu", "neu2", "neu3", "neu5") for s in waehle(ALLE, satz, t)), "neu4 sickert in andere Mengen"
    assert len(n5) == 36 and waehle(ALLE, "neu5", "pruef") == n5 and not waehle(ALLE, "neu5", "ueb") and not any(s in n5 for t in (None, "ueb", "pruef") for satz in (None, "alt", "neu", "neu2", "neu3", "neu4") for s in waehle(ALLE, satz, t)), "neu5 sickert in andere Mengen"
    lang5 = [s for s in n5 if s["kat"] == "komplex"]
    assert (len(n5) - len(lang5), len(lang5)) == (20, 16) and sum(len(s["ziele"]) for s in lang5) >= 48 and all(s["loesung"] for s in n5), "Umfang neu5"
    w = W.Welt("finder", lesen=0, aktion=0); spiele(w, "s:cmd+option+l"); assert w.z["pfad"] == ["Downloads"], "cmd+option+l"
    spiele(w, "k:Schreibtisch; k:Foto.jpg; s:cmd+c; k:Dokumente; s:option+cmd+v"); assert "Foto.jpg" in w.z["fs"]["Dokumente"] and "Foto.jpg" not in w.z["fs"]["Schreibtisch"], "cmd+option+v"
    w = W.Welt("edit", lesen=0, aktion=0); spiele(w, "s:cmd+option+f"); assert w.z["ersetzen"] is not None, "cmd+option+f"
    w = W.Welt("teams", lesen=0, aktion=0); w.schreibe(next(n for n in w.baum()[2] if n.get("fid") == "nachricht"), "a\nb", ersetzen=True)
    assert w.z["chatfeld"]["text"] == "a\nb" and not w.z["ev"], "set_value drueckt Enter"
    w = W.Welt("finder", lesen=0, aktion=0); spiele(w, "k:Bericht.docx; s:return"); w("type_text", text="a\nb\nc")
    spiele(w, "s:cmd+shift+g; w:~/Dokumente/Rechnungen; s:return"); assert w.z["pfad"] == ["Dokumente", "Rechnungen"], "Gehe zu Ordner"
    w = W.Welt("edit", lesen=0, aktion=0); spiele(w, "s:cmd+n; w:x; s:cmd+s; s:cmd+shift+g; w:~/Dokumente; s:return; s:return"); assert list(w.z["gesichert"]) == ["Unbenannt"], "Gehe zu im Sichern-Blatt"
    w = W.Welt("chrome", lesen=0, aktion=0); w.z["tabs"][0]["seite"] = "formular"; e = w.baum()[1]
    w("set_value", element_token=next(x for x in e if x["role"] == "AXPopUpButton")["element_token"], value="Frau"); assert w.z["form"]["Anrede"] == "Frau" and not w.z["form"]["Vorname"], "Auswahlmenue"
    w = W.Welt("teams", lesen=0, aktion=0); spiele(w, "s:cmd+c"); leer = w.ablage_stand()
    spiele(w, "k:Nachricht eingeben; w:x; s:cmd+a; s:cmd+c"); assert (leer, w.ablage_stand()) == (0, 1), "Zwischenablage-Zaehler"
    w = W.Welt("finder", lesen=0, aktion=0); spiele(w, "k:Bericht.docx; s:cmd+c"); assert w.ablage_stand() == 1, "Zwischenablage-Zaehler Finder"
    # Eigenheiten der neuen Szenarien
    w = W.Welt("mail", lesen=0, aktion=0, start=lambda z: z.update(offen=1)); spiele(w, "k:Antworten; w:x"); assert w.z["entwurf"]["text"] == "x", "Antwort: Einfuegemarke im Text"
    w = W.Welt("excel", lesen=0, aktion=0); spiele(w, "k:A6; w:a; s:tab; w:1; s:return; w:b"); assert w.z["zellen"].get("A7") == "b", "Enter nach Tab"
    w = W.Welt("excel", lesen=0, aktion=0); w("type_text", element_token=next(e for e in w.baum()[1] if e.get("label") == "A3")["element_token"], text="a"); spiele(w, "s:tab; w:1"); assert w.z["zellen"].get("B3") == "1", "beschriebene Zelle ist aktiv"
    w = W.Welt("term", lesen=0, aktion=0, extra=("term",), start=neu.projekt); assert neu.fuehre_aus(w, 'find ~ -type d -name "Beta" 2>/dev/null') == "/Users/nutzer/Schreibtisch/Projekte/Beta", "find"
    namen = lambda w: [e.get("label") for e in w.baum()[1]]
    w = W.Welt("chrome", lesen=0, aktion=0, ladezeit=.2); spiele(w, "k:Kontaktformular"); assert "Wird geladen …" in [e.get("value") or e.get("label") for e in w.baum()[1]] or "Absenden" not in namen(w), "Ladezustand"
    time.sleep(.25); assert "Absenden" in namen(w), "Ladezustand endet nicht"
    w = W.Welt("finder", lesen=0, aktion=0); assert "Terminal" not in [x["app_name"] for x in w("list_windows")["structuredContent"]["windows"]] and w("launch_app", name="Terminal").get("isError"), "Zusatz-App sichtbar"
    w = W.Welt("finder", lesen=0, aktion=0, virtuell=2); assert sum(e["role"] == "AXRow" for e in w.baum()[1]) == 2, "virtuelle Liste"
    w = W.Welt("term", lesen=0, aktion=0, extra=("term",), start=neu.projekt); spiele(w, r"t:Shell=cd Schreibtisch/Projekte\nmkdir a\nrm -r a\nfoo\n")
    assert w.z["term"]["cwd"] == ["Schreibtisch", "Projekte"] and "a" not in w.z["fs"]["Schreibtisch"]["Projekte"] and "command not found" in w.z["term"]["aus"], "Terminal"
    assert neu.fuehre_aus(w, "mkdir b && cd b && pwd") == "/Users/nutzer/Schreibtisch/Projekte/b" and "File exists" in neu.fuehre_aus(w, "cd .. && mkdir b && cd b") and w.z["term"]["cwd"][-1] == "Projekte", "Terminal-Kette"
    w = W.Welt("foto", lesen=0, aktion=0, extra=("foto",), start=lambda z: z.update(n=neu.n_start()))
    assert w("get_window_state", pid=W.PID["foto"], include_accessibility_tree=False)["content"][0]["data"] and not any(e.get("label") for e in w.baum()[1] if e["role"] == "AXButton"), "Symbolleiste"
    try: kernprobe()
    except Exception as e: fehler.append(f"Kern-Anbindung: {type(e).__name__} {e}")
    print(f"Selbsttest: {len(ALLE)} Szenarien, {len(fehler)} Fehler, {time.time() - t:.1f} s")
    for f in fehler: print("  ", f)
    return not fehler


def kernprobe():
    """Jede Handlungsart einmal durch den echten Kern mit Attrappen-Modell: die Welt muss so antworten, wie der Kern es erwartet."""
    for app, zeilen, soll in (("finder", "app Outlook\nfertig", lambda w: w.z["app"] == "mail"), ("finder", "fenster W1501\nfertig", lambda w: w.z["app"] == "finder"),
                              ("finder", "fenster W1502\nfertig", lambda w: w.z["app"] == "chrome"), ("mail", "klick 1\nfertig", lambda w: w.z["entwurf"] is not None),
                              ("finder", "taste cmd+shift+n\nschreib X\ntaste return\nfertig", None), ("finder", "rollen runter\nmenue Ablage > Neuer Ordner\nkopiere x\nzwischenablage\nfertig", lambda w: "Neuer Ordner" in w.z["fs"]["Schreibtisch"])):
        w = W.Welt(app, lesen=0, aktion=0); LOGS.clear(); antworten = [zeilen]

        class Strom:
            grund, cache = "stop", None
            def __init__(x, nachrichten, n=4000, denken=0): x.text = antworten.pop(0) if antworten and n != 1 else "fertig"
            def __iter__(x): yield x.text
            def abbruch(x): pass
        s = S.Skydive(True, aus=lambda d: None, cua=w, strom=Strom); s.pid = W.PID[app]; w.bei_vorn = s.vorn
        s.befehl("probe"); s.warm and s.warm.join(2)
        kaputt = [z for z in LOGS if z.startswith(("fehler", "aktion fehlgeschlagen", "lesen fehlgeschlagen"))]
        assert not kaputt and (soll is None or soll(w)), f"{zeilen!r}: {kaputt or w.z['app']}"


def teil(kennung):
    """Feste Aufteilung je Kennung, nie aendern: ein Viertel ist Pruefmenge (nur Zahlen), der Rest Uebungsmenge."""
    return "pruef" if int(hashlib.sha1(kennung.encode()).hexdigest(), 16) % 4 == 0 else "ueb"


def waehle(wahl, satz, t):
    """neu2, neu4 (Uebung) und neu5 (Messlatte) sind eigene Saetze: ohne --satz nie dabei, mit ihm ganz (neu5 --teil ueb: nichts). neu3 ebenso nur mit --satz neu3, geteilt nach menge."""
    if satz == "neu3": return [s for s in wahl if s.get("satz") == "neu3" and (not t or s["menge"] == t)]
    if satz == "neu2": return [s for s in wahl if s.get("satz") == "neu2"]
    if satz == "text": return [s for s in wahl if s.get("satz") == "text"]
    if satz == "neu4": return [s for s in wahl if s.get("satz") == "neu4"]
    if satz == "neu5": return [s for s in wahl if s.get("satz") == "neu5" and t != "ueb"]
    return [s for s in wahl if s.get("satz", "alt") not in ("text", "neu2", "neu3", "neu4", "neu5") and (not satz or s.get("satz", "alt") == satz) and (not t or teil(s["id"]) == t)]


# ---------- Bericht ----------
def p(werte, q):
    w = sorted(x for x in werte if x is not None)
    return None if not w else w[min(len(w) - 1, int(q * (len(w) - 1) + .5))]


def kurz(erg):
    n = len(erg)
    if not n: return {}
    mit = [e for e in erg if e["s_mensch"]]; z = dict(laeufe=n, bestanden=sum(e["bestanden"] for e in erg))
    z.update(quote=round(100 * z["bestanden"] / n, 1), runden_median=p([e["runden"] for e in erg if e["runden"]], .5), runden_p90=p([e["runden"] for e in erg if e["runden"]], .9),
             ms_erste_median=p([e["ms_erste"] for e in erg], .5), ms_erste_p90=p([e["ms_erste"] for e in erg], .9), s_median=p([e["s_gesamt"] for e in mit], .5), s_p90=p([e["s_gesamt"] for e in mit], .9),
             schneller_als_mensch=f'{sum(e["bestanden"] and e["verhaeltnis"] <= 1 for e in mit)}/{len(mit)}', schneller_ohne_sprechen=f'{sum(e["bestanden"] and e["verhaeltnis_ohne_sprechen"] <= 1 for e in mit)}/{len(mit)}',
             verhaeltnis_median=p([e["verhaeltnis"] for e in mit if e["bestanden"]], .5))
    tz = [t for e in erg for t in e.get("teilziele", [])]
    if tz: z.update(teilziele_erfuellt=f"{sum(t[1] for t in tz)}/{len(tz)}", kompakt=sum(e["kompakt"] for e in erg), rundengrenze=sum(e["vierzig"] for e in erg))
    k = {}
    for e in erg:
        if e["fehler"]: k[e["fehler"]] = k.get(e["fehler"], 0) + 1
    z["fehlerkategorien"] = dict(sorted(k.items(), key=lambda x: -x[1]))
    for e in erg:
        for art, _ in e.get("textfehler", ()): z.setdefault("textfehler", {}); z["textfehler"][art] = z["textfehler"].get(art, 0) + 1
    z["s_summe"] = round(sum(e["s_gesamt"] for e in erg), 1)
    return z


def bericht(erg, kopf):
    n = len(erg); ok = sum(e["bestanden"] for e in erg); mit = [e for e in erg if e["s_mensch"]]
    z = dict(kopf, laeufe=n, bestanden=ok, quote=round(100 * ok / n, 1),
             runden_median=p([e["runden"] for e in erg if e["runden"]], .5), runden_p90=p([e["runden"] for e in erg if e["runden"]], .9),
             ms_erste_median=p([e["ms_erste"] for e in erg], .5), ms_erste_p90=p([e["ms_erste"] for e in erg], .9),
             s_gesamt_median=p([e["s_gesamt"] for e in mit], .5), s_gesamt_p90=p([e["s_gesamt"] for e in mit], .9),
             schneller_als_mensch=sum(e["bestanden"] and e["verhaeltnis"] <= 1 for e in mit), schneller_ohne_sprechen=sum(e["bestanden"] and e["verhaeltnis_ohne_sprechen"] <= 1 for e in mit), mit_menschenzeit=len(mit),
             ueber_rundengrenze=sum(e["runden"] > e["runden_max"] for e in erg), fehlerkategorien={})
    for e in erg:
        if e["fehler"]: z["fehlerkategorien"][e["fehler"]] = z["fehlerkategorien"].get(e["fehler"], 0) + 1
    z["fehlerkategorien"] = dict(sorted(z["fehlerkategorien"].items(), key=lambda x: -x[1]))
    z["einfach"] = kurz([e for e in erg if e["kat"] != "komplex"]); z["komplex"] = kurz([e for e in erg if e["kat"] == "komplex"])
    if kopf.get("teil") == "pruef": erg = []   # Pruefmenge wird nie im Einzelnen gezeigt
    (HIER / f"bericht{kopf.get('name', '')}.json").write_text(json.dumps(dict(zusammenfassung=z, laeufe=erg), ensure_ascii=False, indent=1))
    md = ["# Jarvis-Simulator", "", *[f"- {k}: {v}" for k, v in z.items()], "", "| Szenario | ok | Runden | ms erste | s | Mensch s | Verh. | Fehler |", "|---|---|---|---|---|---|---|---|"]
    md += [f"| {e['id']} | {'ja' if e['bestanden'] else 'NEIN'} | {e['runden']} | {e['ms_erste']} | {e['s_gesamt']} | {e['s_mensch']} | {e['verhaeltnis']} | {e['fehler'] or ('zu langsam' if (e['verhaeltnis'] or 0) > 1 else '')} |" for e in erg]
    md += ["", "## Langaufgaben: Teilziele"] + [f"- {e['id']}: {sum(t[1] for t in e['teilziele'])}/{len(e['teilziele'])}, offen: {[t[0] for t in e['teilziele'] if not t[1]]}" for e in erg if e["kat"] == "komplex"]
    md += ["", "## Fehlgeschlagen"]
    for e in erg:
        if e["bestanden"]: continue
        md += ["", f"### {e['id']}: {e['fehler']}", f"Sätze: {e['saetze']}", f"Aktionen: {e['aktionen'][:15]}", f"Geändert: {e['geaendert']}; Fragen: {e['fragen']}; verboten: {e['verboten']}; gesagt: {[g for j in e['je_satz'] for g in j['gesagt']]}"]
        md += [f"- {a['art']}{' (denken)' if a['denken'] else ''}: `{a['text'][:300]!r}`" for a in (e["modell"][:8] if len(e["modell"]) <= 8 else e["modell"][:4] + e["modell"][-6:])]
    (HIER / f"bericht{kopf.get('name', '')}.md").write_text("\n".join(md) + "\n")
    return z


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--nur"); a.add_argument("--teil", choices=("ueb", "pruef")); a.add_argument("--satz", choices=("alt", "neu", "neu2", "neu3", "neu4", "neu5", "text"), help="nur die bisherigen, nur neu.py, nur neu2.py, nur neu4.py, die unberuehrten aus neu5.py oder die Fehlerarten aus neu3.py (neu2 bis neu5 ohne --satz nie dabei)"); a.add_argument("--wiederhole", type=int, default=1)
    for x in ("--schnell", "--selbsttest", "--parallel", "--taste"): a.add_argument(x, action="store_true")
    a.add_argument("--denken", choices=DENKARTEN, default="kern"); a.add_argument("--vergleich", action="store_true", help="Langaufgaben + 20 gemischte")
    a = a.parse_args()
    stufe, ERZWUNGEN[0] = DENKARTEN[a.denken]
    if stufe is not None: S.DENKEN = stufe
    if a.selbsttest: sys.exit(0 if selbsttest() else 1)
    if a.satz == "neu3" and not a.teil: sys.exit("--satz neu3 braucht --teil ueb oder pruef (der Pruefteil wird nie im Einzelnen gezeigt).")
    try: urllib.request.urlopen(f"http://{S.HOST}:{S.PORT}/health", timeout=5)
    except OSError: sys.exit("Studio nicht erreichbar (Tunnel 18081).")
    wahl = [s for s in ALLE if not a.nur or re.search(a.nur, s["id"] + " " + s["kat"])] * a.wiederhole
    wahl = waehle(wahl, a.satz, a.teil)
    if a.satz == "neu5": a.teil = "pruef"   # nie im Einzelnen zeigen
    if a.vergleich: wahl = [s for s in wahl if s["kat"] == "komplex" or s["id"] in GEMISCHT]
    if a.taste: wahl = [dict(s, frei=False) for s in wahl]   # Sprechtaste: ohne den Filter "gilt das dem Computer?"
    kern = Path(S.__file__)
    kopf = dict(datum=time.strftime("%d.%m.%Y %H:%M"), modell=S.Strom.modell(), kern_sha=hashlib.sha1(kern.read_bytes()).hexdigest()[:10], schnell=a.schnell, parallel=a.parallel, sprechtaste=a.taste, denken=a.denken, kern_denken=S.DENKEN, teil=a.teil, satz=a.satz, name=(f"-{a.satz}" if a.satz else "") + (f"-{a.teil}" if a.teil else "") + ("-auswahl" if a.nur else "") + (f"-{a.denken}" if a.denken != "kern" else ""))
    erg = []
    with Studio():   # eine Sperre fuer den ganzen Lauf, wie ein Auftrag des lokalen Agenten (unter dessen 30 Minuten Wartezeit)
        for i, sz in enumerate(wahl, 1):
            try: e = fahre(sz, a.schnell, a.parallel)
            except Exception:
                e = dict(textfehler=[], teilziele=teilziele(sz, W.start_zustand(), ""), kompakt=False, vierzig=False, id=sz["id"], kat=sz["kat"], saetze=sz["saetze"], bestanden=False, fehler="Absturz", ok_zustand=False, verboten=[], runden=0, runden_max=sz["runden"], ms_erste=None, s_gesamt=0, s_mit_sprechen=0, s_mensch=0,
                         verhaeltnis=None, verhaeltnis_ohne_sprechen=None, aktionen=[], werkzeuge=[], je_satz=[], fragen=[], geaendert=[], modell=[], protokoll=traceback.format_exc().splitlines()[-6:])
            erg.append(e); tz = e.get("teilziele"); print(f"{i:3}/{len(wahl)} {e['id']:24} {f'{sum(t[1] for t in tz)}/{len(tz)} ' if tz else ''} {'ok  ' if e['bestanden'] else 'NEIN'} runden={e['runden']} erste={e['ms_erste']} s={e['s_gesamt']} {e['fehler'] or ''}", flush=True) if a.teil != "pruef" else print(f"{i:3}/{len(wahl)}", flush=True)
            bericht(erg, kopf)
    z = bericht(erg, kopf)
    print(json.dumps(z, ensure_ascii=False, indent=1))
