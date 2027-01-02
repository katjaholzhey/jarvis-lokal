#!/usr/bin/env python3
"""Offline, ohne Studio und ohne Bildschirm: Zeilenparser, Koordinaten, Rueckfrage, Abbruch, Korrektur, Verbindung schliessen. python3 test/protokoll.py"""
import base64, contextlib, io, socket, sys, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import skydive as S

t_start = time.time(); S.log = lambda *a: None; S.NACHLESEN = 0; S.ZIEH_SPAET = 0


def el(i, rolle, name, x, y, w=100, h=30, **k): return dict(element_index=i, element_token=f"s00000001:{i}", role=rolle, label=name, frame={"x": x, "y": y, "w": w, "h": h}, parent_index=0, actions=["AXPress"], **k)


class Cua:
    def __init__(s, namen):
        s.taten = []; s.elemente = [el(0, "AXWindow", "Probe", 100, 50, 800, 600)] + [el(i + 1, "AXTextField" if n.startswith("Feld") else "AXButton", n, 120, 100 + 40 * i) for i, n in enumerate(namen)]

    def __call__(s, werkzeug, **k):
        if werkzeug == "list_windows": return {"structuredContent": {"windows": [dict(pid=7, window_id=9, app_name="Probe", title="Probe", layer=0, z_index=1, is_on_screen=True, bounds=dict(x=100, y=50, width=800, height=600))]}}
        if werkzeug == "get_window_state":
            if k.get("include_accessibility_tree") is False: return {"structuredContent": {"screenshot_width": 1600, "screenshot_height": 1200}, "content": [{"type": "image", "data": base64.b64encode(b"jpg").decode()}]}
            return {"structuredContent": {"elements": s.elemente}}
        s.taten.append((werkzeug, k)); return {"structuredContent": {}}


class Modell:
    """Attrappe: je Aufruf die naechste Antwort, in Stuecken von 4 Zeichen."""
    def __init__(s, *antworten, pause=0):
        s.antworten, s.pause, s.anfragen, s.abgebrochen, s.gelesen, s.gewaermt, s.denken = list(antworten), pause, [], 0, 0, [], []

    def __call__(s, nachrichten, n=4000, denken=0):
        if n == 1: s.gewaermt.append(list(nachrichten)); text = "x"   # Vorwaermen
        else: s.anfragen.append(list(nachrichten)); s.denken.append(denken); text = s.antworten.pop(0) if s.antworten else "fertig"
        modell = s

        class Strom:
            grund, zu = "stop", False
            def __iter__(x):
                for i in range(0, len(text), 4):
                    if x.zu: return
                    time.sleep(modell.pause); modell.gelesen = i + 4; yield text[i:i + 4]
            def abbruch(x):
                if not x.zu: x.zu = True
        return Strom()


def baue(namen, *antworten, ja=False, **k):
    aus, fragen, cua, modell = [], [], Cua(namen), Modell(*antworten, **k)
    s = S.Skydive(True, frage_mensch=lambda f: fragen.append(f) or ja, aus=aus.append, cua=cua, strom=modell); s.pid = 7
    s.stabil = lambda alt, *a, **k: s.blick()
    return s, cua, modell, aus, fragen


NAMEN = ["Übersicht", "Feld Name", "Senden", "Konto löschen", "Jetzt kaufen", "Gesendete Objekte", "Speichern", "Kalender", "Hilfe"]
def txt(n): return n["content"] if isinstance(n["content"], str) else n["content"][-1]["text"]   # mit Bild ist der Text das letzte Teil


klicks = lambda cua: [k["element_token"].split(":")[1] for w, k in cua.taten if w == "click"]

# 1) Zeilenparser: jede Zeile wird sofort ausgefuehrt, Umbruch im Text, sag satzweise, fertig erst nach Pruefblick
s, cua, m, aus, _ = baue(NAMEN, "klick 1\ntippe 2 Hallo\\nWelt\ntaste befehl+a\nsag Erledigt.\nfertig", "fertig")
erst = []; alt = cua.__call__
s.c = lambda w, **k: (w == "click" and erst.append(m.gelesen), alt(w, **k))[1]
s.befehl("mach das")
assert [w for w, _ in cua.taten] == ["click", "type_text", "hotkey"], cua.taten
assert cua.taten[1][1]["text"] == "Hallo\nWelt" and cua.taten[2][1]["keys"] == ["cmd", "a"]
assert erst[0] < 20, "erste Zeile wurde nicht schon waehrend des Streams ausgefuehrt"
assert len(m.anfragen) == 2 and "Prüfe" in txt(m.anfragen[1][-1]) and m.anfragen[1][:2] == m.anfragen[0][:2], "Verlauf nur anhaengen"
assert [d["sag"] for d in aus if "sag" in d] == ["Erledigt."] and aus[-1]["fertig"]
s, cua, m, aus, _ = baue(NAMEN, "sag Es ist kurz nach drei. Du hast noch Zeit, z. B. fuer Tee.\nfertig")
s.befehl("wie spaet"); assert [d["sag"] for d in aus if "sag" in d] == ["Es ist kurz nach drei.", "Du hast noch Zeit, z. B. fuer Tee."], aus
assert len(m.anfragen) == 1, "reine Frage braucht keinen Pruefblick"
s, cua, m, aus, _ = baue(NAMEN, "uhu\nfertig", "- `klick 8`\nfertig", "fertig"); s.befehl("zeig kalender"); assert klicks(cua) == ["8"], "Fehler gehen ans Modell zurueck"

# 2) Koordinaten: 0-1000 relativ zum Bild -> Fensterpixel, an genau einer Stelle
assert S.um((100, 50, 800, 600), 500, 500) == (500, 350) and S.um((0, 0, 10, 10), 2000, -5) == (10, 0)
s, cua, m, aus, _ = baue(["Übersicht"], "klick 500 500\nfertig", "fertig"); s.beschriftung = lambda v, p: "Kalender"
s.befehl("klick in die mitte"); assert [(k["x"], k["y"]) for w, k in cua.taten if w == "click"] == [(800, 600)], cua.taten
# Bildklick auf "Senden": der Name des Modells zaehlt nicht, das Element an der Stelle entscheidet
s, cua, m, aus, f = baue(["Senden"], "klick 62 108\nsag Chat geoeffnet.\nfertig", "fertig")
s.befehl("oeffne den chat"); assert f == [S.FRAGEN["senden"]] and not cua.taten, (f, cua.taten)

# 3) Rueckfrage-Regeln
h = S.heikel
for n in ("Senden", "Nachricht senden", "Send", "Submit", "Absenden"): assert h("klick", [n]) == "senden", n
for n in ("Jetzt kaufen", "Zahlungspflichtig bestellen", "Jetzt bezahlen", "Place order"): assert h("klick", [n]) == "kaufen", n
for n in ("Papierkorb entleeren", "Sofort löschen …", "Konto löschen", "Delete forever"): assert h("klick", [n]) == "loeschen", n
assert h("menue", ["Finder", "Papierkorb entleeren …"]) == "loeschen" and h("menue", ["Nachricht", "Senden"]) == "senden"
for n in ("Speichern", "Sichern", "Schließen", "Gesendete Objekte", "Bestellungen", "Löschen", "In den Papierkorb legen", "OK", "Weiter", "Antworten", "Zahlen", "Kalender"): assert h("klick", [n]) is None, n
assert h("klick", ["Löschen"], web=True) == "loeschen" and h("klick", ["OK"], dialog="Das kann nicht widerrufen werden.") == "loeschen" and h("klick", ["Abbrechen"], dialog="Das kann nicht widerrufen werden.") is None
assert h("taste", ["return"], "Microsoft Teams") == "senden" and h("taste", ["cmd+return"], "Microsoft Outlook") == "senden" and h("taste", ["cmd+shift+d"], "Mail") == "senden"
assert h("taste", ["return"], "Microsoft Outlook") is None and h("taste", ["shift+return"], "Slack") is None and h("taste", ["return"], "Terminal") is None
assert h("taste", ["return"], "Google Chrome", "Posteingang - Gmail") == "senden" and h("taste", ["return"], "Google Chrome", "Gmail", feld="E-Mails durchsuchen") is None and h("taste", ["return"], "Google Chrome", "Wetter") is None
assert h("taste", ["cmd+shift+delete"], "Finder") == "loeschen" and h("taste", ["cmd+delete"], "Finder") is None
for t in ("ja", "Ja.", "ja bitte", "ja, schick es ab", "mach das"): assert S.ist_ja(t), t
for t in ("ja genau das habe ich ihr auch gesagt", "nein", "ja aber nicht an alle"): assert not S.ist_ja(t), t
for t in ("Nein danke", "lieber nicht", "nein nicht senden", "auf keinen Fall", "nein nimm das andere"): assert S.ist_nein(t), t
for t in ("ja schick ab", "ja kannst du machen"): assert S.ist_ja(t), t
assert not S.ist_ja("okay") and not S.ist_ja("mach") and S.ist_ja("okay", frei=False)
assert S.sofort("Scroll mal runter") == "rollen runter" and S.sofort("öffne outlook bitte") == "app outlook" and S.sofort("zurück", "Claude") is None and S.sofort("speichern", "x", True) is None

# 4) Rueckfrage im Ablauf: Nein bricht nur diese Aktion ab, Ja fuehrt aus, abgeschaltet fragt nicht
s, cua, m, aus, f = baue(NAMEN, "klick 3\nfertig", "klick 3\nfertig"); s.befehl("schick ab")
assert f and klicks(cua) == [] and "abgelehnt" in txt(m.anfragen[1][-1]) and len(m.anfragen) == 2, (cua.taten, len(m.anfragen))
s, cua, m, aus, f = baue(NAMEN, "klick 4\nfertig", "fertig", ja=True); s.befehl("konto weg"); assert f == [S.FRAGEN["loeschen"]] and klicks(cua) == ["4"]
s, cua, m, aus, f = baue(NAMEN, "klick 5\nfertig", "fertig"); s.rueckfrage = False; s.befehl("kauf"); assert not f and klicks(cua) == ["5"]
# gesprochenes Ja ueber den Dienstweg
s, cua, m, aus, _ = baue(NAMEN, "klick 3\nfertig", "fertig"); s.frage_mensch = s.frage_dienst; s.eingabe("schick ab")
for _ in range(100):
    if s.wartet: break
    time.sleep(.01)
assert {"frage": S.FRAGEN["senden"]} in aus; s.eingabe("Ja.")
for _ in range(100):
    if not s.offen: break
    time.sleep(.01)
assert klicks(cua) == ["3"], cua.taten


def warte(bis):
    for _ in range(300):
        if bis(): return True
        time.sleep(.01)


# Ein Zeilenumbruch drueckt nie heimlich Enter
s, cua, m, aus, _ = baue(NAMEN, "tippe 2 Hallo\\n\nfertig", "fertig"); s.befehl("x"); assert [k["text"] for w, k in cua.taten if w == "type_text"] == ["Hallo"], cua.taten

# 5) stopp mitten in der Antwort: nichts mehr ausfuehren, Strom zu
s, cua, m, aus, _ = baue(NAMEN, "klick 1\nklick 8\nklick 9\nfertig", pause=.03); s.eingabe("alles klicken")
assert warte(lambda: cua.taten); s.eingabe("Stopp!"); assert warte(lambda: not s.offen)
assert klicks(cua) == ["1"] and aus[-1].get("fertig"), (klicks(cua), aus)
# Korrektur waehrend der Arbeit: alter Auftrag bricht ab, neuer kennt ihn
s, cua, m, aus, _ = baue(NAMEN, "klick 1\nklick 9\nfertig", "klick 8\nfertig", "fertig", pause=.03); s.eingabe("klick uebersicht und hilfe")
assert warte(lambda: cua.taten); s.eingabe("nein den Kalender"); assert warte(lambda: not s.offen)
assert klicks(cua) == ["1", "8"] and "klick uebersicht und hilfe" in txt(m.anfragen[1][-1]), (klicks(cua), aus)
# freies Zuhoeren: nicht gemeint -> ignoriert
s, cua, m, aus, _ = baue(NAMEN, "mensch"); s.frei = True; s.eingabe("hast du schon gegessen"); assert warte(lambda: not s.offen) and aus == [{"ignoriert": True}]
# Gespraechslage: nach einem Satz an Menschen muss die zweite Frage den Assistenten nennen; Anrede erspart sie
assert S.gemeint("klick da", strom=Modell("computer"), gespraech=False) is True and S.gemeint("klick da", strom=Modell("computer", "b"), gespraech=True) == S.UNSICHER
assert S.gemeint("klick da", strom=Modell("computer", "A"), gespraech=True) is True and S.gemeint("Jarvis, klick da", strom=Modell("mensch"), gespraech=True) is True and S.gemeint("Jarvis klick da", strom=Modell("computer"), gespraech=True) is True and not S.gemeint("Jarvis hat gesponnen", strom=Modell("mensch"))
assert S.gemeint("na du", strom=Modell("mensch"), gespraech=True) is False
s, cua, m, aus, _ = baue(NAMEN, "mensch", "computer", "b"); s.frei = True
for satz in ("hast du schon gegessen", "dann gehst du auf den zweiten"): s.eingabe(satz); assert warte(lambda: not s.offen)
assert aus[0] == {"ignoriert": True} and "Jarvis" in aus[1]["status"] and aus[2] == {"ignoriert": True} and s.im_gespraech() and not cua.taten, aus


# 7) Regressionen aus der unabhaengigen Pruefung
# Zoom ueber die volle Breite: Koordinaten zaehlen relativ zum Ausschnitt, auch beim zweiten Zoom
s, cua, m, aus, _ = baue(["Übersicht"], "zoom 0 500 1000 1000", "klick 500 500\nfertig", "fertig"); s.beschriftung = lambda v, p: "Kalender"
s.befehl("x"); assert [(k["x"], k["y"]) for w, k in cua.taten if w == "click"] == [(800, 900)], cua.taten
s, cua, m, aus, _ = baue(["Übersicht"]); v = s.blick(); ausschnitte = []; s.schnitt = lambda d, x, y, b, h: ausschnitte.append((x, y, b, h)) or d
s.zoom(v, 0, 500, 1000, 1000); s.zoom(v, 0, 500, 1000, 1000); assert ausschnitte == [(0, 600, 1600, 600), (0, 900, 1600, 300)], ausschnitte
# veraltetes Feld: Suche aus dem letzten Auftrag schuetzt kein Senden
s, cua, m, aus, f = baue(NAMEN, "taste cmd+f\nfertig", "fertig", "taste return\nfertig", "fertig")
alt = s.c; s.c = lambda w, **k: {"structuredContent": {"windows": [dict(alt(w, **k)["structuredContent"]["windows"][0], app_name="Microsoft Teams")]}} if w == "list_windows" else alt(w, **k)
s.befehl("suche"); s.befehl("enter"); assert f == [S.FRAGEN["senden"]] and "press_key" not in [w for w, _ in cua.taten], (f, cua.taten)
# Zahl am Textanfang ist keine Koordinate, X,Y schon
s, cua, m, aus, _ = baue(["Feld A"], "tippe 1 2026 Bericht\nfertig", "fertig"); s.befehl("x"); assert [k["text"] for w, k in cua.taten if w == "type_text"] == ["2026 Bericht"] and not klicks(cua), cua.taten
s, cua, m, aus, _ = baue(["Feld A"], "schau", "tippe 500,500 7 Stueck\nfertig", "fertig"); s.beschriftung = lambda v, p: "Notiz"; s.befehl("x")
assert [k["text"] for w, k in cua.taten if w == "type_text"] == ["7 Stueck"] and [(k["x"], k["y"]) for w, k in cua.taten if w == "click"] == [(800, 600)], cua.taten
# gleichnamige Knoepfe: verschwindet einer, gilt die alte Nummer nicht mehr (nie der falsche)
s, cua, m, aus, _ = baue(["Entfernen"] * 3, "klick 1\nklick 2\nfertig", "fertig", "fertig"); alt = s.c
s.c = lambda w, **k: (alt(w, **k), w == "click" and cua.elemente.pop(1))[0]
s.befehl("x"); assert klicks(cua) == ["1"] and "gibt es nicht" in txt(m.anfragen[1][-1]), cua.taten
# Rueckfrage nur an Befehlsnamen, und auch bei OK-Dialog und Web-Formular
for n, r_ in (("AW: Bitte senden Sie die Unterlagen", "AXRow"), ("Termin buchen - Erinnerung", "AXLink"), ("Angebot bestellen.docx", "AXImage"), ("Bitte bezahlen", "AXCell")): assert h("klick", [n], rolle=r_) is None, n
assert h("klick", ["Jetzt bezahlen"], rolle="AXLink") == "kaufen" and h("klick", ["OK"], dialog="Jetzt senden?") == "senden" and h("klick", ["Abbrechen"], dialog="Jetzt senden?") is None
assert h("taste", ["return"], "Google Chrome", "Kasse - Shop") == "kaufen" and h("taste", ["return"], "Google Chrome", "Shop", feld="Name") == "senden" and h("taste", ["return"], "Google Chrome", "Shop", feld="Suche") is None
# taste ohne Argument geht ans Modell zurueck
s, cua, m, aus, _ = baue(NAMEN, "taste\nfertig", "fertig"); s.befehl("x"); assert len(m.anfragen) == 2 and not any("sag" in d for d in aus), aus
# wiederholte Auskunft in der Pruefrunde nur einmal
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nweiter", "sag Im Protokoll steht jetzt Birne.\nklick 9\nweiter", "sag Im Protokoll steht jetzt Birne und Hilfe.\nfertig", "fertig"); s.befehl("x")
assert len([d for d in aus if "sag" in d]) == 1, aus


def rueckfrage_offen(antwort, frei=False):
    s, cua, m, aus, _ = baue(NAMEN, *(["mensch"] if frei else []) + ["klick 3\nklick 8\nfertig", "fertig"]); s.frage_mensch = s.frage_dienst; s.eingabe("schick ab")
    assert warte(lambda: s.wartet); s.eingabe(antwort); assert warte(lambda: not s.offen)
    return cua, m


# anderes als Ja bricht nur die Aktion ab: der Rest laeuft, das Modell erfaehrt die Antwort
for antwort in ("lieber nicht", "öffne erst den Kalender"):
    cua, m = rueckfrage_offen(antwort); assert klicks(cua) == [] and antwort in txt(m.anfragen[1][-1]), (antwort, cua.taten)
assert klicks(rueckfrage_offen("ja schick ab")[0]) == ["3", "8"]
# mehrere Korrekturen, waehrend der erste Auftrag in einem langen Aufruf haengt: nur der letzte Satz wirkt
s, cua, m, aus, _ = baue(NAMEN, "klick 1\nfertig", "klick 9\nfertig", "fertig"); alt = s.c
s.c = lambda w, **k: (w == "click" and k["element_token"].endswith(":1") and time.sleep(.4), alt(w, **k))[1]
s.eingabe("eins"); assert warte(lambda: any("status" in d and d["status"] == "klickt" for d in aus)); time.sleep(.05)
s.eingabe("zwei"); time.sleep(.05); s.eingabe("drei"); assert warte(lambda: not s.offen)
assert klicks(cua) == ["1", "9"] and "Danach sagte er „zwei“" in txt(m.anfragen[1][-1]), (klicks(cua), aus)


# 8) Feste Basisliste je Fenster, danach nur Aenderungen; Nummern bezeichnen nie zweierlei
def lagen(m, i): return [x["content"] for x in m.anfragen[i][1:-1]]
def ruhe(s): s.warm and s.warm.join(2); s.leser and s.leser.join(3)


s, cua, m, aus, _ = baue(NAMEN, "fertig", "fertig", "fertig", "klick 2\nfertig", "fertig")
s.befehl("a"); ruhe(s); basis = lagen(m, 0); assert len(basis) == 1 and "8 Knopf \"Kalender\"" in basis[0], basis
s.befehl("b"); ruhe(s); assert lagen(m, 1) == basis, "unveraendert: nur die Basis"
cua.elemente.append(el(50, "AXButton", "Neu da", 500, 300))
s.befehl("c"); ruhe(s); l = lagen(m, 2); assert l[0] == basis[0] and '10 Knopf "Neu da"' in l[1] and "Kalender" not in l[1], l
assert m.gewaermt and m.gewaermt[-1][1]["content"] == basis[0], "nach dem Auftrag wird dieselbe Basis nachgewaermt"
cua.elemente.pop(); cua.elemente.pop(2)   # "Neu da" und "Feld Name" weg: deren Nummern gibt es nicht mehr
s.befehl("d"); ruhe(s); assert not klicks(cua) and "gibt es nicht" in txt(m.anfragen[4][-1]), m.anfragen[4][-1]
assert len(lagen(m, 3)) == 1 and "Feld Name" not in lagen(m, 3)[0], "etwas weg: neue ganze Liste, nie aus der alten waehlen"
# mittendrin Neues: ganze Liste (die Aenderung nennt keine Stellen)
s, cua, m, aus, _ = baue(NAMEN); v1 = s.blick(); s.lage(v1); cua.elemente.insert(3, el(50, "AXButton", "Neu da", 500, 300)); v2 = s.blick()
assert v2.aenderung(v1) == v2.text and list(v2.el)[2] == 10
# umsortiert, mehr als die Haelfte neu oder (im Leerlauf) zu gross: neue Basis, Nummern bleiben vergeben
s, cua, m, aus, _ = baue(NAMEN); v1 = s.blick(); s.lage(v1)
cua.elemente[1], cua.elemente[2] = cua.elemente[2], cua.elemente[1]; v2 = s.blick(); assert v2.aenderung(v1) == v2.text and len(s.lage(v2)) == 1 and s.basis[9] is v2
cua.elemente[1:] = [el(60 + i, "AXButton", f"Anders {i}", 120, 100 + 40 * i) for i in range(9)]; v3 = s.blick()
assert len(s.lage(v3)) == 1 and s.basis[9] is v3 and min(v3.el) > max(v2.el), (v3.el.keys(), v2.el.keys())
cua.elemente += [el(80 + i, "AXButton", f"Lang {i} " + "x" * 70, 120, 100) for i in range(9)] + [el(90 + i, "AXButton", f"Fest {i}", 120, 100) for i in range(20)]
v4 = s.blick(); s.basis[9] = v4; cua.elemente += [el(100 + i, "AXButton", f"Spaet {i} " + "y" * 75, 120, 100) for i in range(9)]; v5 = s.blick()
assert len(s.lage(v5)) == 2 and s.basis[9] is v4 and len(s.lage(v5, pflegen=True)) == 1 and s.basis[9] is v5
# Fensterwechsel waermt, dasselbe Programm nicht noch einmal
s, cua, m, aus, _ = baue(NAMEN); s.vorn(8); ruhe(s); assert len(m.gewaermt) == 1 and not aus and s.vorblick is None; s.vorn(8); ruhe(s); assert len(m.gewaermt) == 1

# 9) Filter und Aktion gleichzeitig: bei "mensch" wird nichts ausgefuehrt, bei "computer" wird die Vorabantwort genommen
for antwort, soll in (("mensch", []), ("computer", ["8"])):
    class Zwei(Modell):
        def __call__(x, nachrichten, n=4000):
            if n == 4: return Modell(antwort)([], 4000)
            return Modell.__call__(x, nachrichten, n)
    s, cua, _, aus, _ = baue(NAMEN); m = Zwei("klick 8\nfertig", "fertig"); s.strom, s.frei = m, True
    s.start(); ruhe(s); s.eingabe("zeig mir mal das Datum dort"); assert warte(lambda: not s.offen)
    assert klicks(cua) == soll and len(m.anfragen) >= 1 and s.spek is None, (antwort, klicks(cua), aus)

# 10) Was der Code selbst belegt, braucht keine Modellrunde
def mit_wert(cua, behalten=True):
    alt = cua.__call__
    def c(w, **k):
        if w in ("type_text", "set_value") and behalten: next(e for e in cua.elemente if e["element_token"] == k["element_token"])["value"] = k.get("text") or k.get("value")
        return alt(w, **k)
    return c


for satz, antwort, behalten, runden in (("schreib Mustermann in das Feld Name", "tippe 2 Mustermann", True, 1), ("schreib Mustermann in das Feld Name", "tippe 2 Mustermann", False, 2),
        ("schreib Mustermann in das Feld Name und speicher", "tippe 2 Mustermann", True, 2), ("trag Mustermann ein", "tippe 2 Mustermann\nfertig", True, 1), ("trag den Namen ein", "tippe 2 Mustermann", True, 2)):
    s, cua, m, aus, _ = baue(NAMEN, antwort, "fertig"); s.c = mit_wert(cua, behalten); s.befehl(satz); assert len(m.anfragen) == runden, (satz, antwort, behalten, len(m.anfragen))
# Klick: nur wenn sich Fenster, Dialog oder das Ziel sichtbar geaendert hat
for wirkt, runden in ((True, 1), (False, 2)):
    s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); alt = s.c
    s.c = lambda w, **k: (w == "click" and wirkt and cua.elemente.append(dict(el(70, "AXSheet", "Blatt", 0, 0))), alt(w, **k))[1]
    s.befehl("klick auf Kalender"); assert len(m.anfragen) == runden, (wirkt, len(m.anfragen))

# 10b) "Offensichtlich der ganze Befehl": Verb, Elementname und sonst nur Fuellwoerter
for satz, name, soll in (("geh zum Kalender", "Kalender", True), ("setz den Haken bei Eilig", "Eilig", True), ("nimm den Auftrag Kirsche", "Auftrag Kirsche", True), ("klick auf den Link Mehr anzeigen", "Mehr anzeigen", True),
                         ("klicke bitte auf Speichern", "Speichern", True), ("geh zum Ordner Muster in Archiv", "Archiv", False), ("klick auf Speichern und schließ", "Speichern", False), ("öffne den Kalender", "Kalender", False)):
    assert S.nur_das(satz, name) == soll, (satz, name)
# Feldname zaehlt nicht als Suchen-Auftrag
s, cua, m, aus, _ = baue(["Feld Suche"], "tippe 1 Test", "fertig"); s.c = mit_wert(cua); s.befehl("schreib Test ins Feld Suche"); assert len(m.anfragen) == 1, len(m.anfragen)
# Geaendertes Fenster belegt einen Klick auch mit "fertig" nicht, wenn der Satz mehr als den Knopf nennt (die Rueckfrage kommt oft erst danach)
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); alt = s.c
s.c = lambda w, **k: (w == "click" and cua.elemente.append(dict(el(70, "AXSheet", "Blatt", 0, 0))), alt(w, **k))[1]
s.befehl("räum den Kalender endgültig weg"); assert len(m.anfragen) == 2, len(m.anfragen)
# Der Code sieht den Erfolg schon: stabil wartet nicht auf Ruhe
s, cua, m, aus, _ = baue(NAMEN); del s.stabil; v = s.blick(); gelesen = []; alt = s.blick; s.blick = lambda *a, **k: gelesen.append(1) or alt()
s.stabil(v, lambda n: True); assert len(gelesen) == 1, len(gelesen)
# Nach reinem Schreiben und Rollen wird nicht noch einmal nach einem Dialog gesehen
a = S.Auftrag("x"); a.spaet, a.getan, gelesen[:] = False, ["tippe 4 Zeichen in Feld", "rollen down"], []
assert s.spaeter_dialog(a, v) == "" and not gelesen
a.getan.append("klick Kalender"); s.spaeter_dialog(a, v); assert gelesen
# Ohne Filter nur "klick/drueck auf NAME" mit Namen vom Schirm; alles andere entscheidet das Modell
def nie(*a): raise AssertionError("Filter gefragt")
schirm = "Mail, Posteingang: Antworten, Senden, Weiter, Stopp, Weiterso, Mehr anzeigen"
for satz, ohne in (("Drück auf Weiter", True), ("Klick mal auf Mehr anzeigen.", True), ("Klick auf Senden hat er gesagt", False), ("Drück auf Stopp beim Aufzug", False), ("Klick auf Weiter steht da immer", False),
                   ("drück mal auf die Tube", False), ("drück mal auf die Klingel", False), ("Klickt alle auf Weiter", False), ("weiter so", False), ("Ant Worten", False), ("Drück auf das Dreieck", False)):
    m = Modell("mensch"); assert S.gemeint(satz, strom=nie if ohne else m, schirm=schirm) == ohne and len(m.anfragen) == (not ohne), satz
# Gemaltes: nur bei Fenster mit Bild, Artikel und hoechstens zwei Woertern
for satz, bild, ohne in (("Drück auf das Dreieck", True, True), ("Klick mal auf den roten Kreis", True, True), ("Drück auf das Dreieck", False, False), ("Klick auf Senden hat er gesagt", True, False), ("Klick auf das Feld und weg ist alles", True, False), ("Klickt alle auf den Link", True, False)):
    m = Modell("mensch"); assert S.gemeint(satz, strom=m, gemalt=bild) == ohne and len(m.anfragen) == (not ohne), satz
# Ketten: belegt ohne Pruefrunde nur, wenn der Satz nichts als die Knoepfe nennt
assert S.nur_das("Klick auf Übersicht, dann auf Kalender und dann auf Hilfe", "Übersicht", "Kalender", "Hilfe") and not S.nur_das("klick auf Übersicht und Hilfe", "Übersicht")
for satz, runden in (("Klick auf Kalender, dann auf Hilfe", 1), ("Klick auf Kalender, dann auf Hilfe und räum auf", 2)):
    s, cua, m, aus, _ = baue(NAMEN, "klick 8\nklick 9\nfertig", "fertig"); alt = s.c
    s.c = lambda w, **k: (w == "click" and cua.elemente[int(k["element_token"].split(":")[1])].update(selected=True), alt(w, **k))[1]
    s.befehl(satz); assert len(m.anfragen) == runden and klicks(cua) == ["8", "9"], (satz, len(m.anfragen), cua.taten)

# 11) Haende: kein Fensterbericht fuer Tasten und Text; abgelehnt im Hintergrund -> sofort im Vordergrund; Menue: Fenster nach vorn
s, cua, m, aus, _ = baue(NAMEN); gesehen = []
def stur(w, **k):
    if w == "list_windows": return {}   # nichts vorn: erst hinten versuchen
    gesehen.append((w, k))
    if w == "bring_to_front": return {}
    ok = k.get("delivery_mode") == "foreground" or w == "invoke_menu" and any(x == "bring_to_front" for x, _ in gesehen)
    return {} if ok else {"isError": True, "structuredContent": {"code": "element_outside_target_window" if w == "click" else "window_not_key"}}
s.c = stur
s.cua_tun("click", pid=7, window_id=9); s.cua_tun("hotkey", keys=["cmd", "s"], pid=7, window_id=9); s.cua_tun("invoke_menu", pid=7, window_id=9, path=["A"])
s.cua_tun("click", pid=7, window_id=9, delivery_mode="foreground")
assert [w for w, _ in gesehen] == ["click", "click", "hotkey", "hotkey", "invoke_menu", "bring_to_front", "invoke_menu", "click"]
assert gesehen[2][1]["post_action_wait"] == "none" and "post_action_wait" not in gesehen[0][1]
s.titel = "Probe"; gesehen.clear()
try: s.cua_tun("hotkey", keys=["cmd", "s"], pid=7, window_id=9); raise AssertionError("Testlauf darf nie nach vorn")
except RuntimeError: assert len(gesehen) == 1

def wirft(cua, code, mal):
    alt, rest = cua.__call__, [mal]
    def c(w, **k):
        if w == "click" and rest[0]: rest[0] -= 1; return {"isError": True, "structuredContent": {"code": code}}
        return alt(w, **k)
    return c
# Abgeschnittene Liste: einmal mit mehr Zeit nachlesen; bleibt sie unvollstaendig, wird weder gezaehlt noch "der letzte" gewaehlt
def gekappt(cua, immer):
    def c(w, **k):
        r = cua(w, **k)
        if w == "get_window_state" and "full_output" in k:
            c.lesen.append((k.get("max_elements"), k.get("timeout_ms")))
            if immer or "timeout_ms" not in k: r["structuredContent"].update(truncated=True, truncation_reason="timeout")
        return r
    c.lesen = []; return c
s, cua, m, aus, _ = baue(NAMEN); s.c = gekappt(cua, False); v = s.blick(); s.blick()
assert not v.luecke and s.c.lesen == [(1500, None), (3000, 3000), (3000, 3000)] and "unvollständig" not in v.kopf, s.c.lesen
for zeile in ("sag Es sind 9 Stück. Mehr nicht.\nfertig", "klick 9\nfertig"):
    for satz, gesperrt in (("Wie viele Einträge sind das?", True), ("Öffne den letzten Eintrag", True), ("Klick auf Hilfe", False)):
        s, cua, m, aus, _ = baue(NAMEN, zeile, "fertig"); s.c = gekappt(cua, True)
        for e_ in cua.elemente[1:]: e_["role"] = "AXRow"
        s.befehl(satz)
        sagt = [d["sag"] for d in aus if "sag" in d]
        assert (sagt == [S.LUECKE] and not klicks(cua) and len(m.anfragen) == 1) == gesperrt, (satz, zeile, sagt, klicks(cua))
# Nur was aus der Teilliste kaeme, wird gesperrt: nicht der genannte Eintrag, nicht Diktiertes mit "letzte Woche"; beim Zaehlen mit langer Lesefrist
for satz, zeile in (("Klick auf Hilfe in der letzten Spalte", "klick 9"), ("Schreib ins Feld Name, dass ich letzte Woche krank war", "tippe 2 krank\nsag Erledigt."), ("Schreib, wie viele kommen", "tippe 2 x\nsag Erledigt.")):
    s, cua, m, aus, _ = baue(NAMEN, zeile + "\nfertig", "fertig"); s.c = gekappt(cua, True)
    for e_ in cua.elemente[1:]: e_["role"] = "AXRow"
    cua.elemente[2]["role"] = "AXTextField"; s.befehl(satz)
    assert cua.taten and not any(d.get("sag") == S.LUECKE for d in aus), (satz, aus)
s, cua, m, aus, _ = baue(NAMEN, "sag Es sind 9 Stück. Mehr nicht.\nfertig"); s.c = gekappt(cua, True); s.vorblick = (time.time(), s.blick()); s.befehl("Wie viele Einträge sind das?")
assert [d["sag"] for d in aus if "sag" in d] == [S.LUECKE] and (3000, S.LESEZEIT) in s.c.lesen and s.ganz is False, (aus, s.c.lesen)
# Bricht der Strom nach einer gelungenen Zeile ab, wird nicht diese Aktion gesperrt
s, cua, m, aus, _ = baue(NAMEN, "klick 8\n", "klick 8\nfertig", "fertig"); echt = s.strom
def bricht(n, k=4000, d=0):
    x = echt(n, k, d)
    if len(m.anfragen) == 1: x.__class__.grund = "fehler"
    return x
s.strom = bricht; s.befehl("x"); assert "gesperrt" not in txt(m.anfragen[1][-1]) and "Verbindung" in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
# Nach cmd+f geht "tippe N" auf ein anderes Textfeld (das Dokument) an die Einfuegemarke, nicht hinein
s, cua, m, aus, _ = baue(["Feld Dokument"], "taste cmd+f\ntippe 1 Kirsche\nfertig", "fertig"); cua.elemente[1]["role"] = "AXTextArea"; s.befehl("Such im Dokument nach Kirsche")
assert [k.get("element_token") for w, k in cua.taten if w == "type_text"] == [None], cua.taten
# 12) Dialog erschienen: sofort weiter; duennes Fenster: Bedienungshilfen einmal einschalten; Lesefehler wird genannt
s, cua, m, aus, _ = baue(["Eins"]); geweckt = []; s.weck = geweckt.append; v = s.blick(); s.blick(); assert geweckt == [7] and v.bild and not s.blick(foto=False).bild
del s.stabil; cua.elemente.append(el(70, "AXSheet", "Blatt", 0, 0)); t = time.time(); assert s.stabil(v).dialog is not None and time.time() - t < .2
# Warten auf "stabil" bei duenner Liste: mehrmals lesen, aber nur ein Bild vom Ergebnis
fotos = []; vor_fotos = s.c; s.c = lambda w, **k: (k.get("include_accessibility_tree") is False and fotos.append(1), vor_fotos(w, **k))[1]
v = s.blick(); del fotos[:]; assert s.stabil(v).bild and len(fotos) == 1, len(fotos)
zeilen = []; S.log = lambda *a: zeilen.append(" ".join(map(str, a)))
alt = s.c; s.c = lambda w, **k: {"isError": True, "structuredContent": {"code": "app_unresponsive"}} if w == "get_window_state" and "full_output" in k else alt(w, **k)
assert "nicht lesbar: app_unresponsive" in s.blick().kopf and "lesen fehlgeschlagen code=app_unresponsive" in zeilen
# Protokollzeile: nur Zahlen und Arten
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); zeilen.clear(); s.befehl("klick auf den geheimen Kalender")
z = next(x for x in zeilen if x.startswith("satz ")); assert "ergebnis=fertig woerter=5" in z and "aktionen=klick" in z and "runden=2" in z and "zeilen=9" in z and "bild=nein" in z, z
assert not any("geheim" in x or "Kalender" in x for x in zeilen), zeilen
S.log = lambda *a: None

# 13) Verbindung zum Studio bleibt offen und wird wiederverwendet; eine inzwischen tote wird neu aufgebaut
lauscher = socket.socket(); lauscher.bind(("127.0.0.1", 0)); lauscher.listen(); angenommen = []
def studio():
    while True:
        c, _ = lauscher.accept(); angenommen.append(c)
        def bedienen(c=c):
            for _ in range(2):   # nach zwei Antworten legt der Server auf
                d = b""
                while not d.endswith(b"}"):   # Kopf und Rumpf koennen getrennt ankommen
                    x = c.recv(65536)
                    if not x: return
                    d += x
                r = b'data: {"choices":[{"delta":{"content":"a"}}]}\n\ndata: {"choices":[],"usage":{"prompt_tokens_details":{"cached_tokens":5}}}\n\ndata: [DONE]\n\n'
                c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(r) + r)
            c.close()
        threading.Thread(target=bedienen, daemon=True).start()
threading.Thread(target=studio, daemon=True).start()
S.PORT, S.Strom.name = lauscher.getsockname()[1], "attrappe"; S.Strom.frei.clear()
for i in range(3):
    strom = S.Strom([], 5); assert list(strom) == ["a"] and strom.cache == 5; strom.abbruch()
assert len(angenommen) == 2, len(angenommen)
S.Strom.frei.clear()


# 14) Denken (Budget, im Betrieb aus) und Bild erst, wenn es schwer wird; ehrliche Rueckmeldung
S.DENKEN = 256
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); s.befehl("klick auf Kalender")
assert m.denken == [0, S.DENKEN] and isinstance(m.anfragen[1][-1]["content"], list) and "nichts geändert" in txt(m.anfragen[1][-1]), (m.denken, m.anfragen[1][-1])
def aendert(cua):   # jede Aktion aendert das Fenster sichtbar
    alt = cua.__call__
    def c(w, **k):
        if w in ("click", "press_key", "hotkey"): cua.elemente.append(el(200 + len(cua.elemente), "AXButton", f"Neu {len(cua.elemente)}", 120, 100))
        return alt(w, **k)
    return c
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); s.c = aendert(cua); s.befehl("klick auf Kalender")
assert m.denken == [0, 0] and isinstance(m.anfragen[1][-1]["content"], str) and "nichts geändert" not in txt(m.anfragen[1][-1]), m.denken
# gescheiterte Aktion: Klartext, gesperrt, nicht noch einmal ausgefuehrt
s, cua, m, aus, _ = baue(NAMEN, "taste return\nfertig", "taste return\nfertig", "klick 8\nfertig", "fertig"); alt = s.c; versuche = []
s.c = lambda w, **k: (versuche.append(w), {"isError": True, "structuredContent": {"code": "window_not_key"}})[1] if w == "press_key" else alt(w, **k)
s.titel = "Probe"; s.befehl("enter druecken bitte sehr")
assert versuche == ["press_key"] and klicks(cua) == ["8"], (versuche, cua.taten)
assert "nimmt keine Tasten an" in txt(m.anfragen[1][-1]) and "gesperrt" in txt(m.anfragen[2][-1]) and m.denken[:2] == [0, S.DENKEN], txt(m.anfragen[2][-1])

# nur vermutet wirkungslos: weitermachen, nicht sperren, dem Modell NICHT sagen (es klickte sonst doppelt)
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nklick 9\nfertig", "klick 8\nfertig", "fertig"); alt = s.c
s.c = lambda w, **k: (alt(w, **k), {"structuredContent": {"effect": "suspected_noop"}})[1] if w == "click" else alt(w, **k)
s.befehl("mach das"); assert klicks(cua)[:3] == ["8", "9", "8"] and "ohne Wirkung" not in txt(m.anfragen[1][-1]), (klicks(cua), txt(m.anfragen[1][-1]))

s, cua, m, aus, _ = baue(NAMEN, "Ich sehe keine gemalten Knoepfe.\n", "klick 8\nfertig", "fertig"); s.befehl("klick auf den gemalten Knopf")
assert klicks(cua) == ["8"] and not any("sag" in d for d in aus) and "nur mit Befehlszeilen" in txt(m.anfragen[1][-1]) and "Fehlgeschlagen" not in txt(m.anfragen[1][-1]), (aus, txt(m.anfragen[1][-1]))

# wirkungsloser Klick: kein zweites Mal (ausser Wiederholen ist verlangt)
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "klick 8\nfertig", "fertig"); s.befehl("klick auf Kalender")
assert klicks(cua) == ["8"] and "gesperrt" in txt(m.anfragen[2][-1]), (klicks(cua), txt(m.anfragen[2][-1]))

# 15) Schleifenbremse: dieselbe Folge zum zweiten Mal wird nicht zu Ende ausgefuehrt; nach wenigen erfolglosen Runden Klartext statt weiter probieren
assert S.wiederholt(["klick 1", "taste return"] * 2) and S.wiederholt(["klick 1"] * 4) and not S.wiederholt(["klick 1"] * 3) and not S.wiederholt(["taste tab"] * 6) and not S.wiederholt(["klick 1", "klick 2", "klick 1"])
s, cua, m, aus, _ = baue(NAMEN, "klick 8\ntaste tab\nweiter", "klick 8\ntaste tab\nklick 9\nfertig", "fertig"); s.befehl("mach das")
assert klicks(cua) == ["8", "8"] and "wiederholst dich" in txt(m.anfragen[2][-1]) and m.denken[2] == S.DENKEN, (klicks(cua), txt(m.anfragen[2][-1]))
s, cua, m, aus, _ = baue(NAMEN, *["klick 8\nfertig"] * 4); s.befehl("klick viermal auf Kalender"); assert "wiederholst" not in str(m.anfragen), "verlangtes Wiederholen"
s, cua, m, aus, _ = baue(NAMEN, *[f"klick {i}\nweiter" for i in (1, 2, 6, 7, 8, 9, 1, 2, 6, 7)]); s.befehl("such es")
assert len(m.anfragen) == S.AUFGEBEN and aus[-2]["sag"].startswith("Ich komme hier nicht weiter"), (len(m.anfragen), aus[-3:])

# 16) Flugschreiber: nur wenn eingeschaltet, 700/600, hoechstens 40, AUS-Datei, ignorierte nie
import os, tempfile, json
flug = Path(tempfile.mkdtemp()) / "flug"
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); assert s.flug is None; s.flug = flug; s.befehl("klick auf Kalender")
dateien = list(flug.glob("*.json")); d = json.loads(dateien[0].read_text())
assert len(dateien) == 1 and d["satz"] == "klick auf Kalender" and d["runden"][0]["ausgefuehrt"] == ["klick Kalender"] and "Kalender" in d["runden"][0]["ansicht"]
assert (os.stat(flug).st_mode & 0o777, os.stat(dateien[0]).st_mode & 0o777) == (0o700, 0o600)
for i in range(45): (flug / f"20000101-{i:04d}.json").write_text("{}")
s.befehl("noch mal"); assert len(list(flug.glob("*.json"))) == 40 and dateien[0].exists()
(flug / "AUS").touch(); vorher = sorted(flug.iterdir()); s.befehl("x"); assert sorted(flug.iterdir()) == vorher
(flug / "AUS").unlink(); s, cua, m, aus, _ = baue(NAMEN, "mensch"); s.flug, s.frei = flug, True; vorher = sorted(flug.iterdir()); s.eingabe("hast du schon gegessen"); assert warte(lambda: not s.offen) and sorted(flug.iterdir()) == vorher
assert S.flugschreiber(True, None) and S.flugschreiber(False, None) is None and S.flugschreiber(True, "Testseite") is None

# 17) Sofortbefehle: eindeutig sofort, Gespraech und Mehrdeutiges nie
for satz, soll in (("Öffne den Finder", "app finder"), ("oeffne die Systemeinstellungen", "app systemeinstellungen"), ("mach mal Outlook auf", "app outlook"), ("wechsel zum Terminal bitte", "app terminal"),
                   ("nächster Tab", "taste ctrl+tab"), ("geh zum vorherigen Tab", "taste ctrl+shift+tab"), ("vorheriger Tab", "taste ctrl+shift+tab"), ("mach den Tab wieder auf", "taste cmd+shift+t"), ("geh in die Adresszeile", "taste cmd+l"), ("Spotlight öffnen", "taste cmd+space")):
    assert S.sofort(satz, "Google Chrome", True if len(satz.split()) > 1 else False) == soll, (satz, S.sofort(satz, "Google Chrome"))
for satz in ("geh zum Kalender", "öffne den Kalender", "mach die Tür auf", "öffne den Ordner Archiv", "öffne den Finder und leg einen Ordner an", "mach das Fenster auf", "der nächste Tab ist voll"): assert S.sofort(satz, "Google Chrome", True) is None, satz
import ast
listen = {z.targets[0].id: ast.literal_eval(z.value) for z in ast.parse((Path(__file__).resolve().parent.parent / "pruefung_gemeint.py").read_text()).body if isinstance(z, ast.Assign) and getattr(z.targets[0], "id", "") in ("NEIN", "NEIN2", "NEIN3", "NEIN4", "GESPRAECH")}
assert len(listen) == 5 and not [x for l in listen.values() for x in l if S.sofort(x, "Google Chrome", True)]
# frischer Pruefsatz "Meint er mich?": je Art haelftig ueb/pruef, keine Dublette
sys.path.insert(0, str(Path(__file__).resolve().parent)); import gemeint_frisch
for art in gemeint_frisch.SAETZE:
    teile = [x[2] for x in gemeint_frisch.alle() if (x[0], x[1]) == art]; assert abs(teile.count("ueb") - teile.count("pruef")) <= 1, art

# 18) Befunde der unabhaengigen Pruefung 22.12.2026 abends
# mehrzeiliger Text mit echten Umbruechen: nichts geht verloren, der naechste Befehl bleibt ein Befehl
s, cua, m, aus, _ = baue(NAMEN, "taste cmd+a\nschreib Testbrief\nKundennummer: 5\n\nviele Gruesse\n- erster Punkt\nApp Store\nklick 8\nfertig", "fertig"); s.befehl("x")
assert "".join(k["text"] for w, k in cua.taten if w == "type_text") == "Testbrief\nKundennummer: 5\n\nviele Gruesse\n- erster Punkt\nApp Store" and klicks(cua) == ["8"], cua.taten
s, cua, m, aus, _ = baue(NAMEN, "tippe 2 Hallo\nfertig\n"); s.befehl("schreib Hallo"); assert [k["text"] for w, k in cua.taten if w == "type_text"] == ["Hallo"], cua.taten
assert S.ist_befehl("taste return") and S.ist_befehl("sag Erledigt.") and not S.ist_befehl("klick hier fuer mehr") and not S.ist_befehl("Fertig ist es") and not S.ist_befehl("fertig werden wir nie")
# Plustaste; nur Zusatztasten sind keine Aktion
assert S.taste_norm("cmd++") == "cmd+plus" and S.taste_norm("cmd+ +".replace(" ", "")) == "cmd+plus" and S.taste_norm("+") == "plus"
s, cua, m, aus, _ = baue(NAMEN, "taste cmd\nfertig", "fertig"); s.befehl("x"); assert not cua.taten and "braucht eine Taste" in txt(m.anfragen[1][-1])
# ersetze setzt den Wert (auch im Auswahlmenue), tippe auf ein Auswahlmenue ebenso
for zeile_ in ("ersetze 2 Hamburg", "tippe 2 Hamburg"):
    s, cua, m, aus, _ = baue(["Eins", "Land"], zeile_ + "\nfertig", "fertig"); cua.elemente[2]["role"] = "AXPopUpButton"; s.befehl("x")
    assert [(w, k["value"]) for w, k in cua.taten] == [("set_value", "Hamburg")], (zeile_, cua.taten)
# "klick, schau" in einer Antwort: die Liste wird nach dem Klick neu gelesen
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nschau\nweiter", "fertig"); alt = s.c
s.c = lambda w, **k: (w == "click" and cua.elemente.append(el(60, "AXButton", "Neuer Monat", 500, 300)), alt(w, **k))[1]
s.befehl("x"); assert "Neuer Monat" in txt(m.anfragen[1][-1]) and "nichts geändert" not in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
# geplante Folgen in EINER Antwort laufen durch; "einmal"/"nochmal" schalten die Bremse nicht ab
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nklick 9\nklick 8\nklick 9\nfertig", "fertig"); s.befehl("tipp 8989"); assert klicks(cua) == ["8", "9", "8", "9"], klicks(cua)
assert not S.MEHRFACH.search("klick einmal auf Hilfe") and not S.MEHRFACH.search("nochmal") and S.MEHRFACH.search("klick dreimal") and S.MEHRFACH.search("klick 3 mal")
assert S.wiederholt(["klick 1"] * 6, 0) and not S.wiederholt(["klick 1", "klick 2"] * 2, 0) and S.wiederholt(["klick 1", "klick 2"] * 2, 2)
# unbekannter Fehlercode: gesprochen wird Deutsch, das Modell bekommt die Meldung der Steuerung
s, cua, m, aus, _ = baue(NAMEN, "menue Darstellung > X\nfertig", "fertig"); alt = s.c
s.c = lambda w, **k: {"isError": True, "content": [{"type": "text", "text": 'Items there: "Vergrößern"'}]} if w == "invoke_menu" else alt(w, **k)
s.titel = "Probe"; s.befehl("x"); assert "abgelehnt (Fehler: Items there" in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
# weggerollte Web-Elemente (1 Punkt hoch) stehen in der Liste
s, cua, m, aus, _ = baue(NAMEN); cua.elemente.append(el(60, "AXButton", "Oben weg", 200, 50, 90, 1, in_web_content=True)); cua.elemente.append(el(61, "AXButton", "Unten weg", 200, 649, 90, 1, in_web_content=True))
z = s.blick().text; assert '"Oben weg" [weiter oben]' in z and '"Unten weg" [weiter unten]' in z, z
# Fensterrahmen
M = [(0, 0, 2000, 1030)]; b = dict(x=100, y=100, width=800, height=600)
assert S.rahmen("rechts", b, M)["x"] == 400 and S.rahmen("linke haelfte", b, M) == dict(x=0, y=30, width=1000, height=1000)
assert S.rahmen("gross", b, M) == dict(x=0, y=30, width=2000, height=1000)
# altes Nachwaermen ueberschreibt nichts; Programmwechsel mitten im Satz verwirft die alte Ansicht
s, cua, m, aus, _ = baue(NAMEN); alt = s.blick
s.blick = lambda *a, **k: (setattr(s, "gen", s.gen + 1), alt(*a, **k))[1]; s.vorwaermen(); assert s.vorblick is None
s.blick = alt; s.start(); ruhe(s); v = s.vorblick[1]; s.vorn(8); ruhe(s); assert s.vorblick and s.vorblick[1] is not v
# "Such nach ..." ist mit dem Tippen allein nicht erledigt
for satz, runden in (("such nach Berlin", 2), ("schick Anna Berlin", 2)):
    s, cua, m, aus, _ = baue(NAMEN, "tippe 2 Berlin", "fertig"); s.c = mit_wert(cua); s.befehl(satz); assert len(m.anfragen) == runden, (satz, len(m.anfragen))
# cmd+end gibt es nicht; ein schmales Fenster ohne Titel ist nicht "das Fenster"
assert S.taste_norm("cmd+end") == "cmd+down"
s, cua, m, aus, _ = baue(NAMEN); alt = s.c
def mit_leiste(w, **k):
    r = alt(w, **k)
    if w == "list_windows": r["structuredContent"]["windows"].append(dict(r["structuredContent"]["windows"][0], window_id=10, title="", z_index=5, bounds=dict(x=600, y=60, width=300, height=56)))
    return r
s.c = mit_leiste; assert s.fenster()["window_id"] == 9
# viele Bildrunden: nur die alten Bilder fallen weg, die Pruefanweisung bleibt
s, cua, m, aus, _ = baue(NAMEN, *["schau\nweiter"] * 5, "fertig"); s.befehl("schau oft")
letzte = m.anfragen[-1]; assert 5 <= sum(isinstance(x["content"], list) for x in letzte) <= 8 and len(letzte) > 10, [type(x["content"]).__name__ for x in letzte]   # bis 8 Bilder bleibt der Verlauf unveraendert (Praefix-Cache)
s, cua, m, aus, _ = baue(NAMEN, *["schau\nweiter"] * 12, "fertig"); s.befehl("schau oft"); assert sum(isinstance(x["content"], list) for x in m.anfragen[-1]) <= 8

# nach Rechtsklick keine geratenen Nummern: erst neu hinsehen; ein Satz ist keine Beschriftung
s, cua, m, aus, _ = baue(NAMEN, "rechts 8\nklick 9\nfertig", "fertig"); s.befehl("rechtsklick kalender"); assert klicks(cua) == ["8"] and len(m.anfragen) == 2, cua.taten
s, cua, m, aus, _ = baue(["Eins"], "Es steht nichts in der Mitte."); v = s.blick(); s.schnitt = lambda d, *a: d; assert s.beschriftung(v, (200, 200)) == ""

# 19) Arbeitsmodus: Teilziele und Gemerktes fuehrt der Code; "fertig" mit offenen Teilzielen wird zurueckgefragt (hoechstens zweimal ohne neue Aktion)
s, cua, m, aus, _ = baue(NAMEN, "ziel Kalender oeffnen\nziel Hilfe oeffnen\nmerke Zahl 17\nklick 8\nerledigt 1\nfertig", "fertig", "klick 9\nerledigt 2\nfertig", "fertig")
s.befehl("klick auf Kalender"); z = txt(m.anfragen[1][-1]); assert "1 erledigt: Kalender oeffnen; 2 offen: Hilfe oeffnen" in z and "Gemerkt: Zahl 17" in z and "Prüfe nur" not in z, z
assert "Noch offen sind die Teilziele 2" in txt(m.anfragen[2][-1]) and klicks(cua) == ["8", "9"], (klicks(cua), txt(m.anfragen[2][-1]))
s, cua, m, aus, _ = baue(NAMEN, "ziel Hilfe\nfertig", "fertig", "fertig", "fertig"); s.befehl("x"); assert len(m.anfragen) == 3, len(m.anfragen)
# nur eine Notiz ist noch keine Arbeit
s, cua, m, aus, _ = baue(NAMEN, "plan erst den Kalender", "klick 8\nfertig", "fertig"); s.befehl("x"); assert klicks(cua) == ["8"] and "nur eine Notiz" in txt(m.anfragen[1][-1]), cua.taten
# kurzer Befehl: ein geaenderter Zustand allein ist kein Fortschritt, nach AUFGEBEN Fehlschlaegen ist Schluss; mit Teilzielen zaehlen alte Fehlschlaege nicht mehr
def waechst(cua):
    alt = cua.__call__
    def c(w, **k):
        if w == "click": cua.elemente.append(el(200 + len(cua.elemente), "AXButton", f"Neu {len(cua.elemente)}", 120, 100))
        return alt(w, **k)
    return c
for vorweg, klickzahl, gibt_auf in (("", 4, True), ("ziel a\n", 8, False)):
    s, cua, m, aus, _ = baue(NAMEN, vorweg + "uhu", *[x for i in (1, 2, 6, 7, 8, 9, 1, 2) for x in (f"klick {i}\nweiter", "uhu")]); s.c = waechst(cua); s.befehl("such es")
    assert len(klicks(cua)) == klickzahl and any("komme hier nicht weiter" in d.get("sag", "") for d in aus) == gibt_auf, (vorweg, klicks(cua), aus[-3:])
# Frage bei offenen Teilzielen: zurueckgestellt, einmal an das Unstrittige erinnern, Frage zuletzt
s, cua, m, aus, _ = baue(NAMEN, "ziel Formular\nklick 8\nweiter", "sag Welche Adresse soll ich nehmen?\nfertig", "fertig", "klick 9"); s.befehl("x")
assert klicks(cua) == ["8"] and len(m.anfragen) == 3 and "vorgemerkt und wird am Ende" in txt(m.anfragen[2][-1]) and [d["sag"] for d in aus if "sag" in d] == ["Welche Adresse soll ich nehmen?"], (klicks(cua), aus)
# nach einem Nein nicht nachfassen; nach dem Ja gescheitert ist nicht "erledigt"
s, cua, m, aus, f = baue(NAMEN, "ziel Kauf\nklick 5", "fertig", "klick 5", ja=False); assert s.befehl("kauf das").ergebnis == "fertig" and len(m.anfragen) == 2, len(m.anfragen)
s, cua, m, aus, f = baue(NAMEN, "klick 5\nweiter", "fertig", ja=True); alt = cua.__call__; s.c = lambda w, **k: {"isError": True, "structuredContent": {"code": "timeout"}} if w == "click" else alt(w, **k)
s.befehl("kauf das"); assert "Fehlgeschlagen" in txt(m.anfragen[1][-1]) and "bestätigt und ausgeführt" not in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
# Diktatzeilen, die mit "ziel"/"merke" anfangen, gehoeren zum Text
assert not S.ist_befehl("ziel ist der Start im Januar.") and not S.ist_befehl("merke dir bitte den Termin.") and S.ist_befehl("merke Zahl 17") and S.ist_befehl("ziel Kalender öffnen")
# tippe auf einen Knopf: geratene Nummer, nichts anklicken, nicht sperren
s, cua, m, aus, _ = baue(NAMEN, "tippe 1 Anna\nfertig", "tippe 2 Anna\nfertig", "fertig"); s.befehl("x")
assert not klicks(cua) and "kein Textfeld" in txt(m.anfragen[1][-1]) and "gesperrt" not in txt(m.anfragen[1][-1]) and [k["text"] for w, k in cua.taten if w == "type_text"] == ["Anna"], cua.taten
# Zeilenumbruch am Anfang gehoert zum Text; nach cmd+space fragt Enter weiter nach (Spotlight geht womoeglich nicht auf)
s, cua, m, aus, _ = baue(NAMEN, "tippe 2 \\nZeile\nfertig", "fertig"); s.befehl("x"); assert [k["text"] for w, k in cua.taten if w == "type_text"] == ["\nZeile"], cua.taten
s, cua, m, aus, _ = baue(NAMEN, "taste cmd+space\nschreib Notiz\nfertig", "fertig"); s.befehl("x"); assert S.heikel("taste", ["return"], "Google Chrome", "Shop", feld=s.feld) == "senden" and S.heikel("taste", ["return"], "Microsoft Teams", feld=s.feld) == "senden", s.feld
assert S.zerlege("entfällt 2 (schon da)") == ("erledigt", "2 (schon da)") and S.ist_befehl("erledigt 2") and not S.ist_befehl("erledigt ist das")
# Filter: Auszeichnung um das Wort stoert nicht, offene Elemente stehen als Inhalt dabei
s, cua, m, aus, _ = baue(NAMEN); gefragt = []
def nur(antwort): return lambda n, k: type("A", (), {"__iter__": lambda x: iter([antwort]) if not gefragt.append(n) else None})()
assert S.gemeint("x", strom=nur("**computer**")) and not S.gemeint("x", strom=nur("mensch"))
S.gemeint("x", strom=nur("mensch"), schirm=S.auf_dem_schirm((0, s.blick()))); assert "Probe" in gefragt[-1][1]["content"] and "Kalender" in gefragt[-1][1]["content"] and S.auf_dem_schirm(None) == ""


# "fertig 2" meint Teilziel 2; Enter im Loesch-Dialog fragt nach; Bestaetigtes wird als erledigt gemeldet
assert S.zerlege("fertig 2") == ("erledigt", "2") and S.ist_befehl("fertig 1, 2") and not S.ist_befehl("fertig 3 Stueck")
assert S.heikel("taste", ["return"], "Kalender", dialog="Diesen Termin löschen?") == "loeschen" and S.heikel("taste", ["return"], "Kalender", dialog="Name eingeben") is None
s, cua, m, aus, f = baue(NAMEN, "klick 5\nweiter", "fertig", ja=True); s.befehl("kauf das"); assert f == [S.FRAGEN["kaufen"]] and "nicht noch einmal auslösen: klick Jetzt kaufen" in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])


# 20) Zusatztaste vorn; einmaliger Fehler sperrt erst beim zweiten Mal; stiller Schritt; Eintrag ist kein Feld; neuer Dialog; Geschriebenes im Verlauf
assert S.zerlege("+shift klick 15") == ("klick", "15 +shift") and S.ist_befehl("+cmd klick 3") and not S.ist_befehl("+49 30 1234")
s, cua, m, aus, _ = baue(NAMEN, "klick 8", "klick 8\nfertig", "fertig"); s.titel = "Probe"; s.c = wirft(cua, "background_unavailable", 1); s.befehl("x")
assert klicks(cua) == ["8"] and "einmalig" in txt(m.anfragen[1][-1]), (klicks(cua), txt(m.anfragen[1][-1]))
s, cua, m, aus, _ = baue(NAMEN, "klick 8", "klick 8", "klick 8\nfertig", "fertig"); s.titel = "Probe"; s.c = wirft(cua, "background_unavailable", 2); s.befehl("x")
assert not klicks(cua) and "gescheitert und gesperrt" in txt(m.anfragen[3][-1]), txt(m.anfragen[3][-1])
s, cua, m, aus, _ = baue(NAMEN, "ziel a\nziel b\nklick 7", "klick 7", "fertig"); s.befehl("x")
assert "ausgeführt und deshalb gesperrt" in txt(m.anfragen[2][-1]) and klicks(cua) == ["7"], txt(m.anfragen[2][-1])
s, cua, m, aus, _ = baue(["Posteingang", "B4"], "tippe 1 Hallo", "tippe 2 7\nfertig", "fertig"); cua.elemente[1]["role"] = cua.elemente[2]["role"] = "AXCell"; s.befehl("x")
assert klicks(cua) == ["2"] and "kein Textfeld" in txt(m.anfragen[1][-1]), (klicks(cua), txt(m.anfragen[1][-1]))
s, cua, m, aus, _ = baue(["Feld Text"], "taste cmd+s\ntippe 1 Name\nweiter", "fertig"); alt = cua.__call__
def blatt(w, **k):
    if w == "hotkey": cua.elemente += [dict(el(70, "AXSheet", "Sichern", 200, 200, 300, 200)), dict(el(71, "AXTextField", "Feld Dateiname", 220, 220), parent_index=70)]
    return alt(w, **k)
s.c = blatt; s.befehl("x"); assert not [1 for w, k in cua.taten if w == "type_text"] and "neuen Dialog" in txt(m.anfragen[1][-1]), (cua.taten, txt(m.anfragen[1][-1]))
s, cua, m, aus, _ = baue(NAMEN, "tippe 2 Januar\nklick 8\nweiter", "fertig"); alt = cua.__call__
s.c = lambda w, **k: (w == "click" and s.laufend.abbrechen(), alt(w, **k))[1]; s.befehl("leg an"); assert "schon geschrieben: Januar" in s.verlauf[-1][1], s.verlauf


# mehrteilig: Vorankommen mit einer gescheiterten Zeile danach ist kein Stillstand
s, cua, m, aus, _ = baue(NAMEN, "ziel a\nuhu", *[f"klick {i}\nuhu" for i in (1, 2, 6, 7, 8, 9)], "fertig", "fertig", "fertig"); s.c = waechst(cua); s.befehl("such es")
assert len(klicks(cua)) == 6 and not any("komme hier nicht weiter" in d.get("sag", "") for d in aus), (klicks(cua), aus[-3:])


# nach einem anderen Schritt darf der vorher wirkungslose Klick wieder; verschwundene Nummer wird benannt
s, cua, m, aus, _ = baue(NAMEN, "klick 7\nweiter", "klick 8\nklick 7\nfertig", "fertig"); s.befehl("x"); assert klicks(cua) == ["7", "8", "7"], klicks(cua)
s, cua, m, aus, _ = baue(NAMEN, "zieh 2 99", "fertig"); s.befehl("x"); assert "Element 99 gibt es nicht" in txt(m.anfragen[1][-1]) and "Liste unverändert" not in txt(m.anfragen[1][-1]) and "Kalender" in txt(m.anfragen[1][-1]) and "gesperrt" not in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])


# zieh mit nur dem Ziel: die eben angelegte Mehrfachmarkierung wandert; ohne Markierung nichts
ziehen = lambda cua: [(k["from_y"], k["to_y"]) for w, k in cua.taten if w == "drag"]
for zeile in ("zieh 8", "zieh 8 8"):
    s, cua, m, aus, _ = baue(NAMEN, f"klick 1 +cmd\nklick 9 +shift\n{zeile}\nfertig", "fertig"); cua.elemente[9]["selected"] = True; s.befehl("x")
    assert len(ziehen(cua)) == 1 and ziehen(cua)[0][0] > ziehen(cua)[0][1], (zeile, cua.taten)
    s, cua, m, aus, _ = baue(NAMEN, f"klick 9\n{zeile}\nerledigt 1\nfertig", "fertig"); cua.elemente[9]["selected"] = True; s.befehl("x")
    assert not ziehen(cua) and "zwei verschiedene Elemente" in txt(m.anfragen[1][-1]) and "gesperrt" not in txt(m.anfragen[1][-1]), (zeile, cua.taten)
# doppel bringt einen Dialog: nichts blind hineintippen
s, cua, m, aus, _ = baue(NAMEN, "doppel 8\ntaste cmd+a\nschreib 14:00\ntaste return\nsag Erledigt.\nfertig", "fertig"); alt = cua.__call__
def auf(w, **k):
    if w == "double_click": cua.elemente = cua.elemente + [el(20, "AXSheet", "", 100, 50, 400, 300), el(21, "AXTextField", "Titel", 120, 90)]
    return alt(w, **k)
s.c = auf; s.befehl("verschieb den Termin"); assert not [w for w, _ in cua.taten if w in ("hotkey", "type_text", "press_key")] and "Dialog erschienen" in txt(m.anfragen[1][-1]), (cua.taten, txt(m.anfragen[1][-1]))
s, cua, m, aus, _ = baue(NAMEN, "doppel 8\nschreib x\nfertig", "fertig"); s.befehl("x"); assert [w for w, _ in cua.taten] == ["double_click", "type_text"], cua.taten
# verschwindet das Angeklickte, nennt die Rueckmeldung seinen Namen
s, cua, m, aus, _ = baue(NAMEN, "klick 9\nweiter", "fertig"); alt = cua.__call__
def zu(w, **k):
    if w == "click": cua.elemente = cua.elemente[:9]
    return alt(w, **k)
s.c = zu; s.befehl("x"); assert "Angeklickt war „Hilfe“" in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
# Dialog erst kurz nach dem Doppelklick: kurz warten, dann trotzdem nichts blind hineintippen; auch ein folgender Klick faellt weg
s, cua, m, aus, _ = baue(NAMEN, "doppel 8\nschreib 14:00\nklick 9\nfertig", "fertig"); alt = cua.__call__; S.NACHLESEN = .3
def spaeter_auf(w, **k):
    if w == "double_click": threading.Timer(.1, lambda: cua.elemente.extend([el(20, "AXSheet", "", 100, 50, 400, 300), el(21, "AXTextField", "Titel", 120, 90)])).start()
    return alt(w, **k)
s.c = spaeter_auf; s.befehl("x"); assert [w for w, _ in cua.taten] == ["double_click"] and "Dialog erschienen" in txt(m.anfragen[1][-1]), cua.taten
S.NACHLESEN = 0
# war der Dialog schon vorher offen, wird nach dem Doppelklick darin normal weitergearbeitet
s, cua, m, aus, _ = baue(NAMEN, "doppel 8\nschreib x\nfertig", "fertig"); cua.elemente.append(el(20, "AXSheet", "", 100, 50, 400, 300)); cua.elemente[8]["parent_index"] = 20
s.befehl("x"); assert [w for w, _ in cua.taten] == ["double_click", "type_text"], cua.taten
# zieh: die markierte Nummer selbst ist kein Ziel, und Ziffern in Namen sind keine Zielnummer
for zeile in ("klick 9 +cmd\nzieh 9", "klick 1 +cmd\nklick 9 +shift\nzieh Rechnung 8"):
    s, cua, m, aus, _ = baue(NAMEN, zeile + "\nfertig", "fertig"); cua.elemente[9]["selected"] = True; s.befehl("x"); assert not ziehen(cua), (zeile, cua.taten)
# "Angeklickt war" nur, wenn der Klick der letzte Schritt war
s, cua, m, aus, _ = baue(NAMEN, "klick 9\ntaste tab\nweiter", "fertig"); alt = cua.__call__; s.c = zu; s.befehl("x"); assert "Angeklickt war" not in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
# immer nur "schau": nach wenigen Runden Schluss; nach einer Tat still, sonst mit Bescheid
for erst, taten, sagt in (("taste down", 1, False), ("schau", 0, True)):
    s, cua, m, aus, _ = baue(NAMEN, erst, *["schau"] * 40); s.befehl("x")
    assert len(m.anfragen) <= 8 and len(cua.taten) == taten and any("komme hier nicht weiter" in d.get("sag", "") for d in aus) == sagt, (len(m.anfragen), aus)
# Tippen kam nur teilweise an: ein leeres Feld wird ganz gesetzt, ein gefuelltes nicht angefasst
for wert, gesetzt in (("", ["Hallo Welt"]), ("alt", [])):
    s, cua, m, aus, _ = baue(NAMEN, "tippe 2 Hallo Welt\nfertig", "fertig", "fertig"); cua.elemente[2]["value"] = wert; alt = cua.__call__
    s.c = lambda w, **k: {"isError": True, "structuredContent": {"code": "type_text_incomplete"}} if w == "type_text" else alt(w, **k); s.befehl("x")
    assert [k["value"] for w, k in cua.taten if w == "set_value"] == gesetzt, (wert, cua.taten)
# wirkungsloser Klick erneut versucht: abgewiesen, aber weder gesperrt noch als gescheitert gefuehrt
s, cua, m, aus, _ = baue(NAMEN, "klick 7\nweiter", "klick 7", "klick 8\nweiter", "klick 7\nfertig", "fertig"); s.befehl("x")
assert klicks(cua) == ["7", "8", "7"] and not any("Schon versucht und gescheitert" in str(q[-1]) for q in m.anfragen), (klicks(cua), txt(m.anfragen[-1][-1]))
# Stopp mitten im Tippen und Fehler beim zweiten Stueck: was schon dasteht, ist bekannt
s, cua, m, aus, _ = baue(NAMEN, "schreib " + "a" * 40 + "b" * 40 + "c" * 40, "fertig"); alt = cua.__call__
s.c = lambda w, **k: (w == "type_text" and k["text"][0] == "b" and s.laufend.abbrechen(), alt(w, **k))[1]; s.befehl("x")
assert s.verlauf[-1][1].endswith("schon geschrieben: " + "a" * 40 + "b" * 40 + ")"), s.verlauf
s, cua, m, aus, _ = baue(NAMEN, "schreib " + "a" * 40 + "b" * 40, "fertig"); alt = cua.__call__; s.titel = "Probe"
s.c = lambda w, **k: {"isError": True, "structuredContent": {"code": "target_focus_unconfirmed"}} if w == "type_text" and k["text"][0] == "b" else alt(w, **k); s.befehl("x")
assert "40 Zeichen stehen schon im Feld" in txt(m.anfragen[1][-1]) and "einmalig" not in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
# Korrektur, waehrend noch geschrieben wird: der Hinweis entsteht erst danach
s, cua, m, aus, _ = baue(NAMEN, "tippe 2 Hallo Welt\nfertig", "fertig"); alt = cua.__call__; dran = threading.Event()
s.c = lambda w, **k: (w == "type_text" and (dran.set(), time.sleep(.2)), alt(w, **k))[1]; s.eingabe("trag Hallo Welt ein")
assert dran.wait(2); s.eingabe("nein, Hallo Erde"); assert warte(lambda: not s.offen)
assert "(schon getan: tippe 10 Zeichen in Feld Name; geschrieben: Hallo Welt)" in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
# neuer Dialog: was dahinter liegt, bleibt die ganze Antwort lang unerreichbar
s, cua, m, aus, _ = baue(NAMEN, "klick 1\ntaste tab\ntaste return\nklick 9\nfertig", "fertig"); alt = cua.__call__
def mit_blatt(w, **k):
    if w == "click": cua.elemente += [dict(el(70, "AXSheet", "Blatt", 200, 200, 300, 200)), dict(el(71, "AXButton", "Gut", 220, 220), parent_index=70)]
    return alt(w, **k)
s.c = mit_blatt; s.befehl("x"); assert klicks(cua) == ["1"] and "neuen Dialog" in txt(m.anfragen[1][-1]), (klicks(cua), txt(m.anfragen[1][-1]))
# Verdichtung des Verlaufs: Zwischenablage und Ablehnung dieser Runde bleiben
S.KONTEXT_MAX = 500
s, cua, m, aus, _ = baue(NAMEN, "zwischenablage", "klick 3", "fertig"); alt = cua.__call__
s.c = lambda w, **k: {"structuredContent": {"text": "Probeinhalt 42"}} if w == "clipboard_read" else alt(w, **k); s.befehl("x")
assert "Probeinhalt 42" in txt(m.anfragen[1][-1]) and "abgelehnt" in txt(m.anfragen[2][-1]), [txt(q[-1]) for q in m.anfragen]
# auch ein Nein aus einer frueheren Runde uebersteht die Verdichtung
s, cua, m, aus, _ = baue(NAMEN, "klick 3", "klick 8\nweiter", "klick 9\nweiter", "fertig", "fertig"); s.befehl("x")
assert "abgelehnt" in txt(m.anfragen[3][-1]) and "klick Senden" in txt(m.anfragen[3][-1]), txt(m.anfragen[3][-1])
S.KONTEXT_MAX = 60000


# 21) "alle" erlaubt Wiederholen nur, solange sich etwas aendert
assert not S.MEHRFACH.search("sortier alle Dateien") and S.JEDES.search("sortier alle Dateien") and S.JEDES.search("in jedem Ordner")
s, cua, m, aus, _ = baue(NAMEN, *["klick 1\nklick 2\nweiter"] * 4, "fertig", "fertig"); s.befehl("sortier alle"); assert len(klicks(cua)) < 8 and any("wiederholst dich" in txt(q[-1]) for q in m.anfragen), klicks(cua)
s, cua, m, aus, _ = baue(NAMEN, *["klick 8\nweiter"] * 5, "fertig"); s.c = waechst(cua); s.befehl("schliess alle"); assert len(klicks(cua)) == 5, klicks(cua)
# diktierte Mailadresse
assert S.adressen("Mail an max punkt muster at beispiel punkt de, Betreff x") == "Mail an max.muster@beispiel.de, Betreff x"
assert all(S.adressen(x) == x for x in ("der Punkt at Ende", "Mail an Anna Muster at beispiel punkt de", "wir sehen uns heute at Schmidt punkt de"))
# Vorhandenes ersetzen fragt nach
assert all(S.heikel("klick", [k], dialog=d) == "ueberschreiben" for k, d in (("Alle ersetzen", "x existiert bereits. Ersetzen?"), ("Ersetzen", "Es gibt bereits eine neuere Datei x."), ("Ersetzen", "An diesem Ort ist schon ein Objekt namens x vorhanden.")))
assert S.heikel("klick", ["Ersetzen"], dialog="Suchen und ersetzen") is None
assert S.heikel("klick", ["Ersetzen"], dialog="\u201ex\u201c existiert bereits. Ersetzen?") == "ueberschreiben" == S.heikel("taste", ["return"], dialog="x existiert bereits. Ersetzen?")
assert S.heikel("klick", ["Ersetzen"]) is None and S.heikel("klick", ["Abbrechen"], dialog="x existiert bereits. Ersetzen?") is None and S.ist_ja("ja, ersetzen")
# Merkzettel: gleiche Feldnamen bei verschiedenen Dingen halten nichts an
s, cua, m, aus, _ = baue(NAMEN, "merke Mail 1: Betreff=Fenster\nklick 8\nweiter", "merke Mail 2: Betreff=Tueren\nklick 9\nfertig", "fertig"); s.befehl("x"); assert klicks(cua) == ["8", "9"], klicks(cua)


# vorgemerkt und dann getan: kurze Frage und Auskunft bleiben, ein kurzes "Erledigt" nicht
s, cua, m, aus, _ = baue(NAMEN, "ziel Formular\nsag Welche Adresse?\nweiter", "klick 8\nweiter", "fertig", "fertig", "fertig"); s.befehl("x")
assert [d["sag"] for d in aus if "sag" in d] == ["Welche Adresse?"], aus
assert not S.nur_bestaetigung("Der Betrag ist 780 Euro.") and S.nur_bestaetigung("Erledigt, alles ist gesichert.") and not S.nur_bestaetigung("Ist das so fertig?")


def mit_ablage(s, stand):
    alt = s.c
    class C:
        ablage_stand = staticmethod(stand)
        def __call__(x, w, **k): return alt(w, **k)
    return C()
for stand, tasten in ((lambda: 1, [["cmd", "c"]]), (iter(range(9)).__next__, [["cmd", "c"], ["cmd", "v"]])):
    s, cua, m, aus, _ = baue(NAMEN, "taste cmd+c\ntaste cmd+v", "fertig"); s.c = mit_ablage(s, stand); s.befehl("x")
    assert [k["keys"] for w, k in cua.taten if w == "hotkey"] == tasten and ("nichts kopiert" in txt(m.anfragen[1][-1])) == (len(tasten) == 1), cua.taten
assert S.wiederholt(["a", "b"] * 6, 0, True) and not S.wiederholt(["a", "b"] * 5, 0, True) and not S.wiederholt(["a"] * 11, 0, True) and S.wiederholt(["a"] * 12, 0, True)
# spaeter Dialog: vor dem Ende noch einmal nachsehen
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nweiter", "sag Erledigt, alles ist gesichert.\nfertig", "fertig"); alt = cua.__call__
def spaet(w, **k):
    r = alt(w, **k)
    if w == "get_window_state" and len(m.anfragen) == 2 and not any(e["role"] == "AXSheet" for e in cua.elemente): cua.elemente.append(el(70, "AXSheet", "Sichern", 200, 200, 300, 200))
    return r
s.c = spaet; s.befehl("x"); assert len(m.anfragen) == 3 and "noch ein Dialog" in txt(m.anfragen[2][-1]) and not any("Erledigt" in d.get("sag", "") for d in aus), (len(m.anfragen), aus)


# wortgleiche Antwort am selben Stand zaehlt nicht als Vorankommen, auch mit Teilzielen
lang = "".join(f"klick {i}\n" for i in (1, 2, 3, 6, 7, 8, 9)) + "weiter"
s, cua, m, aus, _ = baue(NAMEN, "ziel a\n" + lang, *[lang] * 12); s.befehl("x"); assert len(m.anfragen) <= 8 and any("komme hier nicht weiter" in d.get("sag", "") for d in aus), len(m.anfragen)


# 22) Fehlerbilder 23.12.: Terminal, Verlauf, leere Klickstelle, geratene Nummern, doppelt bezahlen, Adresse, Zwischenablage
def als_app(s, name):
    alt = s.c
    s.c = lambda w, **k: {"structuredContent": {"windows": [dict(alt(w, **k)["structuredContent"]["windows"][0], app_name=name)]}} if w == "list_windows" else alt(w, **k)
tasten = lambda cua: [k.get("keys") or k.get("key") for w, k in cua.taten if w in ("press_key", "hotkey")]
for z_ in ("% rm app.log", "% sudo /bin/rm -rf x", "% find . -name '*.log' -delete", "% git reset --hard"): assert h("taste", ["return"], "Terminal", zeile=z_) == "loeschen", z_
for z_ in ("% ls", "% cat rm.txt", "% ./confirm.sh", "% echo Arm"): assert h("taste", ["return"], "iTerm2", zeile=z_) is None, z_
assert h("taste", ["ctrl+m"], "Terminal", zeile="rm a") == "loeschen" and h("taste", ["return"], "TextEdit", zeile="rm a") is None
for ja, soll in ((False, [["ctrl", "c"]]), (True, ["return"])):
    s, cua, m, aus, f = baue(["Feld Shell"], "schreib rm app.log\ntaste return\nschreib ls\nfertig", "fertig", "fertig", ja=ja); cua.elemente[1].update(role="AXTextArea", value="nutzer % "); als_app(s, "Terminal"); s.befehl("x")
    assert f == [S.FRAGEN["loeschen"]] and tasten(cua) == soll and [k["text"] for w, k in cua.taten if w == "type_text"] == ["rm app.log"], (f, cua.taten)
    assert not ja or "Nach dem Enter wurde nichts weiter" in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
# was schon in der Zeile steht (Verlauf, selbst getippt), zaehlt auch; Umbruch im Text fuehrt nichts aus
s, cua, m, aus, f = baue(["Feld Shell"], "taste return\nfertig", "fertig"); cua.elemente[1].update(role="AXTextArea", value="alt\nnutzer % rm x"); als_app(s, "Terminal"); s.befehl("x"); assert f == [S.FRAGEN["loeschen"]] and "return" not in tasten(cua), cua.taten
s, cua, m, aus, _ = baue(["Feld Shell"], "schreib ls\nrm x\nfertig", "fertig"); als_app(s, "Terminal"); s.befehl("x"); assert not [w for w, _ in cua.taten] and "je Befehl einzeln" in txt(m.anfragen[1][-1]), cua.taten
assert S.ausschnitt("a" * 2000 + "ENDE\n\n", "Terminal").endswith("ENDE")
assert len(S.ausschnitt("a" * 9000, "TextEdit")) < 1300 and len(S.ausschnitt("a" * 3000, "Google Chrome")) < 1300
assert "Ende." in S.ausschnitt("a" * 800 + "Ende.", "TextEdit")   # ein kurzes Dokument steht ganz in der Liste
s, cua, m, aus, _ = baue([]); cua.elemente.append(dict(element_index=90, role="AXStaticText", value="w" * 400 + " Schluss", parent_index=0, frame=dict(x=10, y=10, w=300, h=20))); z = s.blick(); assert "Schluss" in z.text, z.text   # Mailtext nicht nach 100 Zeichen abschneiden
# Verlauf nennt, was wohin gezogen wurde; ein verneinender Folgesatz verlangt Zuruecknehmen
s, cua, m, aus, _ = baue(NAMEN, "zieh 2 8\nfertig", "fertig", "fertig"); s.befehl("leg den Namen in den Kalender"); s.befehl("nee, das andere")
assert "zieh „Feld Name“ auf „Kalender“" in s.verlauf[0][1] and "zuerst vollständig zurück" in txt(m.anfragen[-1][-1]), s.verlauf
assert "vollständig zurück" not in s.anfrage(None, "öffne den Kalender") and not S.VERNEINT.search("öffne die Nische")
assert "nur das Verbesserte" in s.anfrage(None, "schreib um zwei, nein, um drei") and "Verbesserte" not in s.anfrage(None, "sag nein danke")
s, cua, m, aus, _ = baue(NAMEN); als_app(s, "Terminal"); assert "nie raten" in s.blick().kopf
# eine Nummer, die erst mitten in der Antwort entsteht, war geraten
s, cua, m, aus, _ = baue(NAMEN, "klick 8\ntaste tab\nklick 10\nfertig", "fertig"); s.c = waechst(cua); s.befehl("x"); assert klicks(cua) == ["8"] and "gibt es nicht" in txt(m.anfragen[1][-1]), cua.taten
# bestaetigt und ausgefuehrt, aber nichts zu sehen: kein zweites Mal, auch nicht ueber die Stelle im Bild
s, cua, m, aus, f = baue(NAMEN, "klick 5\nweiter", "schau", "klick 100 375\nfertig", "fertig", ja=True); s.befehl("kauf das")
assert klicks(cua) == ["5"] and len(f) == 1 and "Nicht noch einmal auslösen" in txt(m.anfragen[3][-1]), (cua.taten, f, txt(m.anfragen[-1][-1]))
# ein einzelnes Wort vor "at" nur nach "an"/"Adresse"
assert S.adressen("Mail an erika at beispiel punkt de weiter") == "Mail an erika@beispiel.de weiter"
# Zwischenablage als Umweg: vorher sichern, danach zurueck; wollte der Nutzer kopieren, bleibt sie
def mit_pb(s, log, fremd=False):
    alt, n = s.c, [0]
    class C:
        ablage_stand = staticmethod(lambda: n[0] + (100 if fremd and log else 0))
        ablage_sichern = staticmethod(lambda: "vorher")
        ablage_herstellen = staticmethod(log.append)
        def __call__(x, w, **k):
            if w == "clipboard_write": n[0] += 1
            return alt(w, **k)
    return C()
for satz, soll in (("trag das ein", ["vorher"]), ("kopier mir das", [])):
    s, cua, m, aus, _ = baue(NAMEN, "kopiere x\ntaste cmd+v\nfertig", "fertig"); zurueck = []; s.c = mit_pb(s, zurueck); s.befehl(satz); assert zurueck == soll, (satz, zurueck)


# Rueckfrage ohne "sag": wird gestellt, nicht zum Handeln gedraengt
s, cua, m, aus, _ = baue(NAMEN, "Welchen der beiden Kalender soll ich nehmen?", "klick 8\nfertig"); s.befehl("x")
assert [d["sag"] for d in aus if "sag" in d] == ["Welchen der beiden Kalender soll ich nehmen?"] and not cua.taten and len(m.anfragen) == 1, (aus, cua.taten)


# Nachbesserung 23.12.: Zwischenablage, Terminal, Wiederholschutz, Versprecher
# nur kopiert: verlangt, mit welchen Worten auch immer; abgebrochen oder selbst eingefuegt: zurueck
for satz in ("mach eine Kopie vom Link", "drück Befehl C", "mach mal Strg C", "übernimm die Nummer zum Einfügen"):
    s, cua, m, aus, _ = baue(NAMEN, "kopiere x\nfertig", "fertig"); zurueck = []; s.c = mit_pb(s, zurueck); s.befehl(satz); assert zurueck == [], (satz, zurueck)
s, cua, m, aus, _ = baue(NAMEN, "kopiere x\nklick 3\nfertig"); zurueck = []; s.c = mit_pb(s, zurueck); s.frage_mensch = lambda f: s.stopp() or False; s.befehl("trag das ein"); assert zurueck == ["vorher"], zurueck
# Terminal: ein getippter Loeschbefehl bleibt nie scharf stehen
def shell(*antworten, ja=False):
    s, cua, m, aus, f = baue(["Feld Shell"], *antworten, ja=ja); cua.elemente[1].update(role="AXTextArea", value="nutzer % "); als_app(s, "Terminal"); return s, cua, m, f
def ctrl_c(cua): return [k for w, k in cua.taten if w == "hotkey" and k["keys"] == ["ctrl", "c"]]
s, cua, m, f = shell("schreib rm alt\ntaste return\nfertig"); s.frage_mensch = lambda f: s.stopp() or False; s.befehl("x")
assert ctrl_c(cua) and "return" not in tasten(cua), cua.taten
s, cua, m, f = shell("schreib rm a\ntaste return\nfertig", "schreib rm b\ntaste return\nfertig"); s.befehl("x")
assert [w for w, _ in cua.taten] == ["type_text", "hotkey", "type_text", "hotkey"] and len(ctrl_c(cua)) == 2 and len(f) == 1, cua.taten
s, cua, m, f = shell("schreib rm a\nfertig", "fertig"); s.befehl("schreib den Befehl hin, ohne ihn auszuführen"); assert not ctrl_c(cua), cua.taten
# Einfuegen: Mehrzeiliges abgewiesen, Einzeiliges faellt unter die Rueckfrage
for inhalt, fragt in (("rm -rf alt\n", False), ("rm -rf alt", True)):
    s, cua, m, f = shell("taste cmd+v\ntaste return\nfertig", "fertig"); alt2 = s.c
    s.c = lambda w, **k: {"structuredContent": {"text": inhalt}} if w == "clipboard_read" else alt2(w, **k)
    s.befehl("x"); assert bool(f) == fragt and ("v" in "".join(str(k.get("keys")) for _, k in cua.taten)) == fragt and "return" not in tasten(cua), (inhalt, f, cua.taten)
assert h("taste", ["return"], "Terminal", dialog="Diese Datei wird endgültig gelöscht.") == "loeschen"
# verlangt zweimal: zwei Klicks, zwei Rueckfragen
s, cua, m, aus, f = baue(NAMEN, "klick 5\nweiter", "klick 5\nfertig", "fertig", ja=True); s.befehl("bestell das zweimal, jetzt kaufen"); assert klicks(cua) == ["5", "5"] and len(f) == 2, (cua.taten, f)
assert "Falls sich der Sprecher" in s.anfrage(s.blick(), "um zwei, nein, um drei")


# 23) Dritte Schleife im selben Auftrag: aufgeben, auch wenn sich der Zustand noch aendert und Teilziele offen sind
s, cua, m, aus, _ = baue(NAMEN, "ziel a\nweiter", *["klick 8\nweiter"] * 12); s.c = waechst(cua); s.befehl("x")
assert sum("wiederholst dich" in txt(q[-1]) for q in m.anfragen) == 2 and any("komme hier nicht weiter" in d.get("sag", "") for d in aus) and len(m.anfragen) < 12, len(m.anfragen)


# 24) Korrektur nach Verschieben: cmd+z drueckt der Code, nur im unveraenderten Fenster
def finder(*antworten, danach=None):
    s, cua, m, aus, _ = baue(["Datei a", "Ordner b", "Ordner c"], *antworten); als_app(s, "Finder"); alt = s.c
    def c(w, **k):
        r = alt(w, **k)
        if w == "drag": cua.elemente[1]["label"] = "Datei weg"
        if w == "hotkey" and k["keys"] == ["cmd", "z"]: cua.elemente[1]["label"] = "Datei a"
        return r
    s.c = c; return s, cua, m
s, cua, m = finder("zieh 1 2\nfertig", "fertig", "fertig", "fertig"); s.befehl("leg a in b"); s.befehl("nee, in den anderen")
assert tasten(cua) == [["cmd", "z"]] and "Schon zurückgenommen" in txt(m.anfragen[2][-1]) and "vollständig zurück" not in txt(m.anfragen[2][-1]), (cua.taten, txt(m.anfragen[2][-1]))
for satz, dazwischen in (("nee, auch die anderen", False), ("öffne b", False), ("nee, in den anderen", True)):
    s, cua, m = finder("zieh 1 2\nfertig", "fertig", "fertig", "fertig"); s.befehl("leg a in b")
    if dazwischen: cua.elemente[3]["label"] = "Ordner neu"   # der Nutzer hat selbst etwas getan
    s.befehl(satz); assert not tasten(cua), (satz, cua.taten)

# 24b) Ziehen erst nach Hinsehen: in derselben Antwort mit dem neuen Ordner, oder nach +shift bei "ausser"
def drags(cua): return [w for w, _ in cua.taten if w == "drag"]
s, cua, m = finder("taste cmd+shift+n\nzieh 1 3\nfertig", "fertig", "fertig"); s.befehl("leg a in den neuen ordner")
assert not drags(cua) and "eigener Nummer" in txt(m.anfragen[1][-1]), (cua.taten, txt(m.anfragen[1][-1]))
for satz, gezogen in (("leg alle außer b weg", 0), ("leg alle weg", 1)):
    s, cua, m = finder("klick 1 +shift\nzieh 1 3\nfertig", "fertig", "fertig"); cua.elemente[1]["selected"] = cua.elemente[2]["selected"] = cua.elemente[3]["selected"] = True
    s.befehl(satz); assert len(drags(cua)) == gezogen and (gezogen or "Bereich markiert" in txt(m.anfragen[1][-1])), (satz, cua.taten)
# 24c) Zelle, die es im Fenster nicht gibt; Weitermachen mit unbenanntem Ordner
s, cua, m, aus, _ = baue(["Eins"], "fertig", "fertig"); s.befehl("trag in der Tabelle in B2 drei ein"); assert "app Excel" in txt(m.anfragen[0][-1]) and "B2" in txt(m.anfragen[0][-1])
s, cua, m, aus, _ = baue(["B2"], "fertig", "fertig"); s.befehl("trag in der Tabelle in B2 drei ein"); assert "app Excel" not in txt(m.anfragen[0][-1])
s, cua, m, aus, _ = baue(["Neuer Ordner"], "fertig", "fertig"); s.verlauf = [("leg Ordner an", "klick (abgebrochen)")]; s.befehl("mach da weiter"); assert "unbenannter Ordner" in txt(m.anfragen[0][-1])

# 25) mehrere gleich gut passende Eintraege: nachfragen; verschiedene Treffer sind nicht gleich gut
def zeilen(*n): v = S.Ansicht(); v.el = {i: dict(role="AXRow", name=x) for i, x in enumerate(n)}; return v
assert S.passen_mehrere("öffne die Mail von Kim", zeilen("Kim Angebot", "Kim Protokoll", "Toni Angebot")) == ["Kim Angebot", "Kim Protokoll"]
assert not S.passen_mehrere("öffne die neueste Mail von Kim", zeilen("Kim Angebot", "Kim Protokoll")) and not S.passen_mehrere("leg den Bericht in Rechnungen", zeilen("Bericht.docx", "Rechnungen"))
assert not S.passen_mehrere("öffne das Protokoll von Kim", zeilen("Kim Angebot", "Kim Protokoll"))

# 26) Quellen: verschiedene Werte zum selben Namen werden vor dem Ende genannt (nur mehrteilig)
assert list(S.widersprueche({"A": {"Raum": "Ulme"}, "B": {"Raum": "ulme"}})) == [] and "gegen" in next(S.widersprueche({"A": {"Raum": "Ulme"}, "B": {"Raum": "Eiche"}}))
for ziel, soll in (("ziel pruefen\n", True), ("", False)):
    s, cua, m, aus, _ = baue(["Feld Text", "Weiter"], ziel + "klick 2\nweiter", "klick 2\nweiter", "erledigt 1\nfertig", "fertig", "fertig")
    cua.elemente[1].update(role="AXTextArea", value="Raum: Ulme"); alt = cua.__call__
    def c(w, **k):
        if w == "click": titel.append(1); cua.elemente[1] = dict(cua.elemente[1], value="Raum: Eiche")
        r = alt(w, **k)
        if w == "list_windows": r["structuredContent"]["windows"][0]["title"] = f"Blatt {len(titel)}"
        return r
    titel = []; s.c = c; s.befehl("vergleich das"); assert any("widersprechen" in txt(q[-1]) for q in m.anfragen) == soll, (soll, [txt(q[-1])[:80] for q in m.anfragen])

# 27) Eine Wahl bringt ein neues leeres Feld: nennen und vor dem Ende nachfragen; ein Knopf (neue Mail) nicht
for rolle, soll in (("AXCheckBox", True), ("AXButton", False)):
    s, cua, m, aus, _ = baue(["Feld Name", "Abweichend"], "tippe 1 Kim\nklick 2\nweiter", "fertig", "fertig", "fertig"); cua.elemente[2]["role"] = rolle; alt = cua.__call__
    def c(w, **k):
        if w == "click" and len(cua.elemente) < 4: cua.elemente.append(el(3, "AXTextField", "Feld Ort", 120, 300))
        return alt(w, **k)
    s.c = c; s.befehl("fuell aus"); assert any("Noch leer" in txt(q[-1]) for q in m.anfragen) == soll, (rolle, [txt(q[-1])[:200] for q in m.anfragen])

# 28) "gibt es nicht" bei langer Liste ohne Weggerolltes: erst rollen oder suchen
s, cua, m, aus, _ = baue([f"Zeile {i}" for i in range(9)], "sag Den gibt es nicht.\nfertig", "sag Es ist Zeile 12.\nfertig")
for e_ in cua.elemente[1:]: e_["role"] = "AXRow"
s.befehl("leg zwölf weg"); assert [d["sag"] for d in aus if "sag" in d] == ["Es ist Zeile 12."] and "rollen" in txt(m.anfragen[1][-1]), aus

# 29) Knopf ohne Namen steht mit Bildstelle in der Liste, die Rueckfrage liest sein Zeichen; Rollbalken bleiben draussen
s, cua, m, aus, f = baue(["", ""], "klick 1\nfertig", "fertig"); cua.elemente[2]["subrole"] = "AXIncrementPage"; s.beschriftung = lambda v, p, feld=None: "Senden"
v = s.blick(); assert len(v.zeilen) == 1 and "ohne Namen (Bild bei" in v.zeilen[1], v.zeilen
s.befehl("klick den Pfeil"); assert f == [S.FRAGEN["senden"]] and not klicks(cua), (f, cua.taten)


# 30) Mehrere Knoepfe ohne Namen: erst wenn einer geklickt werden soll, liest EIN Aufruf alle Zeichen; geklickt wird erst nach neuer Wahl
s, cua, m, aus, f = baue(["", ""], "klick 1\nfertig", "1. Stern\n2. Drucken", "klick 2\nfertig", "fertig"); s.schnitt = lambda d, *a: d; s.beschriftung = lambda v, p, feld=None: "Drucken"
s.befehl("druck das"); assert klicks(cua) == ["2"] and "Zeichen" in txt(m.anfragen[2][-1]) and len(m.anfragen[1][1]["content"]) == 3, (klicks(cua), [txt(x[-1]) for x in m.anfragen])
assert "Zeichen: Stern" in s.blick().zeilen[1] and any(d.get("aktion") == "klick Drucken" for d in aus), aus
# ... die Lage gibt die Nummer: aendert sich der Text daneben, bleibt sie; ohne Knopf ohne Namen kein Zusatzaufruf
alt = list(s.blick().el); cua.elemente.append(el(9, "AXStaticText", "", 120, 400, value="Drehung 90 Grad")); assert [i for i, e in s.blick().el.items() if e["role"] == "AXButton"] == [i for i in alt]
s, cua, m, aus, f = baue(["Eins", "Zwei"], "klick 1\nfertig", "fertig"); s.befehl("klick eins"); assert len(m.anfragen) <= 2 and klicks(cua) == ["1"], m.anfragen

# 31) Befunde am echten Mac 23.12.: Terminal-Text aus 'observations', Chrome-Dialoge, Web-Loeschfrage, "Einsetzen", "Posten", geratene Adresse
def mit(app, namen, *antworten, obs=(), extra=(), titel="Probe", **k):
    s, cua, m, aus, f = baue(namen, *antworten, **k); alt = s.c; cua.elemente += list(extra)
    def c(w, **kw):
        r = alt(w, **kw)
        if w == "list_windows": r["structuredContent"]["windows"][0].update(app_name=app, title=titel)
        if w == "get_window_state" and "elements" in r["structuredContent"]: r["structuredContent"]["observations"] = list(obs)
        return r
    s.c = c; return s, cua, m, aus, f
# Terminal: ein Loeschbefehl, den jemand anderes in die Zeile getippt hat, wird vor Enter erkannt, und die Zeile wird nach dem Nein geleert
s, cua, m, aus, f = mit("Terminal", [], "taste return\nfertig", "fertig", obs=[dict(role="AXTextArea", value="alte Ausgabe\nhost % rm neu.log")])
s.befehl("drueck enter"); assert f == [S.FRAGEN["loeschen"]] and [(w, k.get("keys") or k.get("key")) for w, k in cua.taten] == [("hotkey", ["ctrl", "c"])], (f, cua.taten)
assert "Terminal-Text" in txt(m.anfragen[0][1]) and "rm neu.log" in txt(m.anfragen[0][1])
# confirm() in Chrome: eigenes Fenster (AXUnknown, OK), "Wirklich loeschen?" fragt vor OK
ohne = [dict(element_index=20, element_token="s00000001:20", role="AXStaticText", value="Wirklich löschen?", parent_index=0, frame=dict(x=120, y=60, w=200, h=20))]
s, cua, m, aus, f = mit("Google Chrome", ["OK", "Abbrechen"], "klick 1\nfertig", "fertig", extra=ohne); cua.elemente[0]["subrole"] = "AXUnknown"
s.befehl("klick auf ok"); assert f == [S.FRAGEN["loeschen"]] and not klicks(cua) and s.blick().dialog == "Wirklich löschen?", (f, cua.taten)
s, cua, m, aus, f = mit("Google Chrome", ["OK"], "klick 1\nfertig", "fertig", extra=[dict(ohne[0], value="Nur ein Hinweis.")]); cua.elemente[0]["subrole"] = "AXUnknown"
s.befehl("klick auf ok"); assert not f and klicks(cua) == ["1"]
# HTML-Dialog ohne AXDialog: "Ja" unter einer Loeschfrage im Seitentext; ein "Ja" ohne Loeschfrage nicht
for frage, soll in (("Den Kontakt unwiderruflich löschen?", 1), ("Soll die Zeile wirklich gelöscht werden?", 1), ("Newsletter abbestellen?", 0), ("Gelöschte Objekte bleiben 30 Tage.", 0)):
    s, cua, m, aus, f = mit("Google Chrome", ["Ja"], "klick 1\nfertig", "fertig", extra=[dict(ohne[0], value=frage)]); cua.elemente[1]["in_web_content"] = True
    s.befehl("klick auf ja"); assert len(f) == soll, (frage, f)
assert S.EINGEFUEGT.search("menue Bearbeiten > Einsetzen") and S.heikel("klick", ["Posten entfernen"]) is None and S.heikel("klick", ["Posten hinzufügen"], web=True) is None
assert all(S.heikel("klick", [n]) == "senden" for n in ("Posten", "Beitrag posten", "Jetzt posten"))
# Eine Adresse mit Pfad, die weder im Satz noch in der Liste steht, ist geraten
for text, satz, soll in (("https://beispiel.de/mehr", "kopier den link", 0), ("https://beispiel.de/mehr", "kopier beispiel.de/mehr", 1), ("https://www.beispiel.de/", "kopier die adresse", 1), ("Hallo Welt", "kopier den gruß", 1)):
    s, cua, m, aus, f = baue(NAMEN, f"kopiere {text}\nfertig", "fertig"); s.befehl(satz)
    assert sum(w == "clipboard_write" for w, _ in cua.taten) == soll, (text, satz, cua.taten)


# Link: neue Adresse in der Adresszeile belegt den Klick ohne zweite Modellrunde; gleiche Adresse nicht
for neu_, runden in (("seite#mehr", 1), ("seite", 2)):
    adr = dict(element_index=30, element_token="s00000001:30", role="AXTextField", label="Adresse", value="seite", parent_index=0, frame=dict(x=120, y=60, w=300, h=20))
    s, cua, m, aus, f = mit("Google Chrome", ["Mehr anzeigen"], "klick 1\nfertig", "fertig", extra=[adr]); cua.elemente[1]["role"] = "AXLink"; alt = s.c
    def c(w, alt=alt, cua=cua, adr=adr, neu_=neu_, **k):
        if w == "click": adr["value"] = neu_
        return alt(w, **k)
    s.c = c; s.befehl("klick auf mehr anzeigen"); assert len(m.anfragen) == runden, (neu_, len(m.anfragen))


# 32) Code-eigenes cmd+z nur, wenn das Bewegte wirklich weg ist und der Satz es verwirft
def korrigiert(satz, befehl="zieh 1 2\nfertig", wirkt=True, app="Finder", alter=0, zurueck=True, namen=("Datei a", "Ordner b"), antworten=("fertig", "fertig", "fertig")):
    s, cua, m, aus, _ = baue(list(namen), befehl, *antworten); als_app(s, app); alt, weg = s.c, []
    def c(w, **k):
        r = alt(w, **k)
        if w == "drag" and wirkt: e = cua.elemente[len(weg) + 1]; weg.append(e["label"]); e["label"] = f"weg {len(weg)}"
        if w == "hotkey" and k["keys"] == ["cmd", "z"] and zurueck and weg: cua.elemente[len(weg)]["label"] = weg.pop()
        return r
    s.c = c; s.befehl("leg a in b")
    if alter: s.zurueck = (s.zurueck[0] - alter, *s.zurueck[1:])
    a = s.befehl(satz); return tasten(cua).count(["cmd", "z"]), m, a, weg
assert korrigiert("nee, in den anderen")[0] == 1
for satz in ("nein, in den Ordner c", "falsch, das andere", "nein, ich meinte den Entwurf", "stopp, die doch nicht", "nee, nicht das Foto"): assert korrigiert(satz)[0] == 1, satz
for satz in ("nein danke", "nein alles gut so", "nein, nicht nötig", "nein, öffne jetzt den Ordner c", "nee, zeig mir den anderen", "öffne den anderen Ordner"): assert not korrigiert(satz)[0], satz
assert not korrigiert("nee, in den anderen", wirkt=False)[0], "Ziehen ohne Wirkung: cmd+z traefe einen fremden Schritt"
assert not korrigiert("nee, in den anderen", app="Notizen")[0] and not korrigiert("nee, in den anderen", alter=61)[0]
assert not korrigiert("nee, in den anderen", befehl="zieh 1 2\ntaste tab\nfertig")[0], "nur reines Verschieben"
# mehr als fuenf Schritte: alle zurueck, die Schleifenbremse zaehlt die eigenen cmd+z nicht
sechs = [f"Datei {i}" for i in range(6)] + ["Ordner"]
n, m, a, weg = korrigiert("nee, in den anderen", befehl="".join(f"zieh {i} 7\n" for i in range(1, 7)) + "fertig", namen=sechs); assert n == 6 and not weg and a.cmdz_zu, (n, weg)
# noch keine sichtbare Aenderung: nichts behaupten, aber kein zweites cmd+z, auch nicht vom Modell und auch nach der Verdichtung nicht
for grenze in (60000, 500):
    S.KONTEXT_MAX = grenze
    n, m, a, _ = korrigiert("nee, in den anderen", zurueck=False, antworten=("fertig", "taste cmd+z\nfertig", "klick 2\nweiter", "fertig", "fertig"))
    q_ = "".join(txt(x) for x in m.anfragen[-1][1:] if x["role"] == "user")
    assert n == 1 and "schon 1-mal gedrückt" in q_ and "Schon zurückgenommen (cmd+z" not in q_ and "vollständig zurück" not in q_, (grenze, n, q_[-600:])
S.KONTEXT_MAX = 60000

# 33) Rueckfrage: Symbolknopf wird an einem frischen Fensterfoto gelesen, nicht am Zoombild
s, cua, m, aus, f = baue([""], "zoom 0 800 300 1000", "klick 1\nfertig", "fertig"); stellen = []
s.schnitt = lambda d, x, y, b, h: stellen.append((int(x), int(y), int(b))) or d
S_frage, S.frage_kurz = S.frage_kurz, lambda *a: "Senden"
s.befehl("klick den knopf"); S.frage_kurz = S_frage
assert stellen[-1] == (38, 98, 204) and f == [S.FRAGEN["senden"]] and not klicks(cua), (stellen, f)
assert S.LOESCHFRAGE.search("Do you want to delete report.pdf?") and S.LOESCHFRAGE.search("Datei v1.2 löschen?") and not S.LOESCHFRAGE.search("Gelöscht. Noch etwas?")
for n in ("BEITRAG POSTEN", "SOFORT POSTEN", "Kommentar Posten", "Jetzt Posten!", "Posten"): assert h("klick", [n]) == "senden", n
# Link kopieren: die Beschriftung ist nicht die Adresse
for satz, zeile_, soll in (("kopier den Link", "kopiere Mehr anzeigen", 0), ("kopier den Text", "kopiere Mehr anzeigen", 1), ("kopier den Link", "kopiere beispiel.de", 1), ("kopier den Text links", "kopiere Mehr anzeigen", 1)):
    s, cua, m, aus, _ = baue(["Mehr anzeigen", "beispiel.de"], zeile_ + "\nfertig", "fertig"); cua.elemente[1]["role"] = cua.elemente[2]["role"] = "AXLink"; s.befehl(satz)
    assert sum(w == "clipboard_write" for w, _ in cua.taten) == soll, (satz, zeile_, cua.taten)

# 34) "Gibt es nicht": nicht, wenn die Liste Weggerolltes zeigt oder schon etwas getan ist; der erste Satz wird nicht vorab gesprochen
def lange(*antworten, extra=()):
    s, cua, m, aus, _ = baue([f"Zeile {i}" for i in range(9)], *antworten)
    for e_ in cua.elemente[1:]: e_["role"] = "AXRow"
    cua.elemente += list(extra); s.befehl("leg zwölf weg"); return [d["sag"] for d in aus if "sag" in d], m
assert lange("sag Den gibt es nicht. Schade drum.\nfertig", "sag Zeile zwölf.\nfertig")[0] == ["Zeile zwölf."]
assert len(lange("sag Den gibt es nicht.\nfertig", extra=[el(40, "AXRow", "Ganz unten", 120, 900)])[1].anfragen) == 1
assert lange("klick 1\nsag Kein Zwölfer da.\nfertig", "fertig")[0] == ["Kein Zwölfer da."]
assert list(S.widersprueche({k: S.angaben(v) for k, v in (("a", S.Ansicht()), ("b", S.Ansicht()))})) == []
def text_(t_): v = S.Ansicht(); v.el = {1: dict(role="AXTextArea", value=t_)}; return S.angaben(v)
assert text_("Datum: 3. Januar\nBetreff: Raum\nRaum: Ulme") == {"Raum": "Ulme"}
# eine schon gestellte Frage wird nicht durch den Quellenvergleich wiederholt
a = S.Auftrag("x"); a.gemeldet, a.nein, a.spaeter, a.quellen = False, set(), [], {"A": {"Raum": "Ulme"}, "B": {"Raum": "Eiche"}}
s, cua, m, aus, _ = baue(NAMEN); a.gesagt = ["Welcher Raum?"]; assert s.uneinig(a) == ""; a.gesagt = []; assert "widersprechen" in s.uneinig(a)
# neues Feld nach einer Wahl: nur wenn im Formular geschrieben wird, und nicht bei einem ganzen neuen Formular (mehr als vier Felder)
for befehl_, neue, soll in (("tippe 1 Kim\nklick 2\nweiter", 1, True), ("klick 2\nweiter", 1, False), ("tippe 1 Kim\nklick 2\nweiter", 5, False)):
    s, cua, m, aus, _ = baue(["Feld Name", "Abweichend"], befehl_, "fertig", "fertig", "fertig"); cua.elemente[2]["role"] = "AXCheckBox"; alt = cua.__call__
    def c(w, alt=alt, cua=cua, neue=neue, **k):
        if w == "click" and len(cua.elemente) < 4: cua.elemente.extend(el(3 + i, "AXTextField", f"Feld Neu {i}", 120, 300 + 40 * i) for i in range(neue))
        return alt(w, **k)
    s.c = c; s.befehl("fuell aus"); assert any("noch leer" in txt(q_[-1]).lower() for q_ in m.anfragen) == soll, (befehl_, neue)
# Lese-Budget: ein Fenster mit 60 Dateien passt nicht in 600 Knoten
s, cua, m, aus, _ = baue(NAMEN); budget = []; alt = s.c
s.c = lambda w, **k: (budget.append(k.get("max_elements")), alt(w, **k))[1]; s.blick(); assert 1500 in budget, budget
# "Einsetzen" per Menue im Terminal faellt unter dieselbe Pruefung wie cmd+v
s, cua, m, f = shell("menue Bearbeiten > Einsetzen\nfertig", "fertig"); alt2 = s.c
s.c = lambda w, **k: {"structuredContent": {"text": "rm -rf alt\n"}} if w == "clipboard_read" else alt2(w, **k)
s.befehl("x"); assert not [w for w, _ in cua.taten if w == "invoke_menu"] and "Mehrzeiliges" in txt(m.anfragen[1][-1]), cua.taten


# 34) Finder: cmd+z des Modells nur so oft wie belegte eigene Schritte, ausser der Nutzer verlangt es
def zurueck_(satz, vorher_befehl="zieh 1 2\nfertig", wirkt=True, antwort="taste cmd+z\ntaste cmd+z\nfertig"):
    s, cua, m, aus, _ = baue(["Datei a", "Ordner b"], vorher_befehl, *["fertig"] * (vorher_befehl != "fertig"), antwort, "fertig", "fertig"); als_app(s, "Finder"); alt = s.c
    def c(w, **k):
        r = alt(w, **k)
        if w == "drag" and wirkt: cua.elemente[1]["label"] = "Datei weg"
        return r
    s.c = c; s.befehl("leg a in b"); s.befehl(satz); return tasten(cua).count(["cmd", "z"]), m
assert zurueck_("mach nochmal was")[0] == 1, "nur der eine belegte Schritt"
assert zurueck_("mach nochmal was", wirkt=False)[0] == 0 and zurueck_("mach nochmal was", vorher_befehl="fertig")[0] == 0
assert zurueck_("mach die letzten zwei Schritte rückgängig", vorher_befehl="fertig")[0] == 2, "ausdruecklich verlangt"
n, m = zurueck_("mach nochmal was", wirkt=False, antwort="taste cmd+z\nfertig"); assert n == 0 and any("frühere des Nutzers" in txt(q[-1]) for q in m.anfragen)
s, cua, m, aus, _ = baue(["Datei a"], "taste cmd+z\nfertig", "fertig"); als_app(s, "TextEdit"); s.befehl("x"); assert tasten(cua) == [["cmd", "z"]], "andere Programme wie bisher"
s, cua, m, aus, _ = baue(["Datei a"], "menue Bearbeiten > Widerrufen\nfertig", "fertig"); als_app(s, "Finder"); s.befehl("x"); assert not [w for w, _ in cua.taten if w == "invoke_menu"]
# Seitenleiste angeklickt: cmd+delete wird nicht ausgefuehrt; nach einem Klick in die Liste schon
for klick_, soll in (("klick 1", 0), ("klick 2", 1), ("klick 1\nklick 2", 1)):
    s, cua, m, aus, _ = baue(["Papierkorb", "Datei a"], f"{klick_}\ntaste cmd+delete\nfertig", "fertig", "fertig"); als_app(s, "Finder")
    cua.elemente += [el(20, "AXOutline", "Seitenleiste", 100, 50, 150, 500)]; cua.elemente[1]["parent_index"] = 20
    s.befehl("x"); assert tasten(cua).count(["cmd", "delete"]) == soll, (klick_, cua.taten)
# zieh greift im Finder am Namen (Textfeld in der Zelle), Ziel bleibt benannt
s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(1, "AXCell", "a.txt", 100, 100, 300, 20), el(2, "AXTextField", "a.txt", 120, 100, 60, 18), el(3, "AXCell", "Ordner", 100, 130, 300, 20), el(4, "AXTextField", "Ordner", 120, 130, 50, 18)]
cua.elemente[2]["parent_index"], cua.elemente[4]["parent_index"] = 1, 3
s.befehl("x"); d = next(k for w, k in cua.taten if w == "drag"); assert (d["from_x"], d["to_x"]) == ((150 - 100) * 2, (145 - 100) * 2), d
assert "zieh „a.txt“ auf „Ordner“" in s.verlauf[-1][1], s.verlauf

# 35) Link kopieren: die Adresse des Links statt der Beschriftung; verschiedene Adressen: abweisen; "Text des Links" bleibt Text
def link(satz, *urls):
    s, cua, m, aus, _ = baue(["Mehr anzeigen"] * len(urls), "kopiere Mehr anzeigen\nfertig", "fertig")
    for e, u in zip(cua.elemente[1:], urls): e.update(role="AXLink", url=u)
    s.befehl(satz); return [k["text"] for w, k in cua.taten if w == "clipboard_write"]
assert link("kopier den Link", "https://beispiel.de/a") == ["https://beispiel.de/a"] and link("kopier die Adresse", "mailto:x@beispiel.de") == ["x@beispiel.de"]
assert link("kopier den Link", "https://beispiel.de/a", "https://beispiel.de/a") == ["https://beispiel.de/a"] and link("kopier den Link", "https://a.de", "https://b.de") == []
assert link("kopier den Link", "javascript:void(0)") == [] and link("kopier den Text des Links", "https://a.de") == ["Mehr anzeigen"]

# 36) Seitensuche ohne Modell (nur Browser); nach cmd+f kein Klick ins Suchfeld oder die Adresszeile
assert S.seitensuche("Such auf der Seite nach Kirsche.", "Google Chrome") == ["taste cmd+f", "taste cmd+a", "schreib Kirsche", "taste return"]
assert S.seitensuche("such mal auf dieser Seite nach dem Wort Rechnung Muster", "Safari")[2] == "schreib Rechnung Muster"
assert not any(S.seitensuche(x, "Google Chrome") for x in ("such auf der Seite nach dem Angebot von gestern", "such auf der Seite nach Kirsche und klick sie an", "such im Internet nach Kirsche")) and not S.seitensuche("Such auf der Seite nach Kirsche", "Finder")
s, cua, m, aus, _ = baue(NAMEN, "fertig"); als_app(s, "Google Chrome"); s.befehl("Such auf der Seite nach Kirsche")
assert [w for w, _ in cua.taten] == ["hotkey", "invoke_menu", "invoke_menu"] and "Suchleiste" in txt(m.anfragen[0][-1]), "ohne Suchleiste weder cmd+a noch Text"
s, cua, m, aus, _ = baue(["Feld Suchen"]); als_app(s, "Google Chrome"); s.befehl("Such auf der Seite nach Kirsche")
assert not m.anfragen and [w for w, _ in cua.taten] == ["hotkey", "hotkey", "type_text", "press_key"] and cua.taten[2][1]["text"] == "Kirsche", cua.taten
s, cua, m, aus, _ = baue(["Feld Suchen", "Feld Adress- und Suchleiste", "Feld Name"], "taste cmd+f\nweiter", "klick 1\nweiter", "klick 2\ntippe 1 Birne\ntaste return\nfertig", "fertig"); als_app(s, "Google Chrome"); s.befehl("finde Birne")
assert not klicks(cua) and [k.get("text") for w, k in cua.taten if w == "type_text"] == ["Birne"] and "element_token" not in next(k for w, k in cua.taten if w == "type_text"), cua.taten
s, cua, m, aus, _ = baue(["Feld Suchen", "Feld Name"], "taste cmd+f\nklick 2\nklick 1\nfertig", "fertig", "fertig"); als_app(s, "Google Chrome"); s.befehl("x"); assert klicks(cua) == ["2", "1"], "nach einer anderen Aktion gilt der Klick wieder"


# geratene Nummer direkt nach cmd+f (Knopf, fehlt ganz, Stelle): das Wort geht an die Einfuegemarke; ein anderes Feld bleibt
for zeile_ in ("tippe 1 Birne", "tippe 99 Birne", "tippe Birne", "tippe 500,500 Birne", "ersetze 1 Birne"):
    s, cua, m, aus, _ = baue(["Zurück", "Feld Ersetzen durch"], f"taste cmd+f\n{zeile_}\nfertig", "fertig"); als_app(s, "Google Chrome"); s.befehl("finde Birne")
    assert [k.get("text") for w, k in cua.taten if w == "type_text"] == ["Birne"] and not klicks(cua), (zeile_, cua.taten)
s, cua, m, aus, _ = baue(["Zurück", "Feld Ersetzen durch"], "taste cmd+f\ntippe 2 Birne\nfertig", "fertig"); s.befehl("x"); assert next(k for w, k in cua.taten if w == "type_text")["element_token"].endswith(":2"), cua.taten

# 37) Nachbesserung Runde 7
# Seitensuche gescheitert: der Modellweg startet sauber (kein blindes Tippen, Enter fragt wieder, richtige Nummern gelten sofort)
s, cua, m, aus, f = baue(["Feld Name", "Weiter"], "tippe 2 Kirsche\nfertig", "fertig"); als_app(s, "Google Chrome"); s.befehl("Such auf der Seite nach Kirsche")
assert not [w for w, _ in cua.taten if w == "type_text"] and s.feld == "", cua.taten
s, cua, m, aus, _ = baue(["Impressum", "Kontakt"], "klick 2\nfertig", "fertig"); als_app(s, "Google Chrome"); s.befehl("Such auf der Seite nach Kirsche"); assert klicks(cua) == ["2"], cua.taten
# cmd+z: nur Schritte mit Widerrufen-Eintrag, nur im selben Programm, nur 60 s
def nach_schritt(schritt, app="Finder", app2="Finder", alter=0):
    s, cua, m, aus, _ = baue(["Datei a", "Feld Suchen"], schritt + "\nfertig", "fertig", "taste cmd+z\nfertig", "fertig"); als_app(s, app); alt = s.c
    def c(w, **k):
        r_ = alt(w, **k)
        if w in ("invoke_menu", "type_text", "hotkey"): cua.elemente[1]["label"] += "."
        return r_
    s.c = c; s.befehl("tu das"); s.eigene = (s.eigene[0] - alter, s.eigene[1]); als_app(s, app2); vorher = tasten(cua).count(["cmd", "z"]); s.befehl("nimm den Eintrag raus"); return tasten(cua).count(["cmd", "z"]) - vorher
assert nach_schritt("menue Ablage > Duplizieren") == 1 and nach_schritt("schreib Neu") == 1
assert nach_schritt("menue Darstellung > als Liste") == 0 and nach_schritt("tippe 2 Kirsche") == 0 and nach_schritt("taste cmd+f\nschreib Kirsche") == 0
assert nach_schritt("schreib Hallo", app="TextEdit") == 0, "Schritt aus einem anderen Programm"
assert nach_schritt("menue Ablage > Duplizieren", alter=61) == 0
# Knopf ohne Namen bei laufender Zeit im Titel: hoechstens einmal anhalten, dann klicken
assert S.ohne_zahlen("Player 00:12") == S.ohne_zahlen("Player 01:47")
s, cua, m, aus, _ = baue(["", ""], "klick 1\nfertig", "klick 1\nfertig", "fertig"); uhr = [0]; alt = s.c
def laeuft(w, **k):
    r_ = alt(w, **k)
    if w == "list_windows": uhr[0] += 1; r_["structuredContent"]["windows"][0]["title"] = f"Player 00:{uhr[0]:02d}"
    return r_
s.c = laeuft; s.schnitt = lambda d, *a: d; S_frage, S.frage_kurz = S.frage_kurz, lambda system, *a: "Stern\nHerz" if "Bilder" in system else "Stern"
s.befehl("klick den Stern"); S.frage_kurz = S_frage; assert len(klicks(cua)) == 1, (cua.taten, len(m.anfragen))
# Zeichen: passt die Zahl der Zeilen nicht, wird nichts zugeordnet
s, cua, m, aus, _ = baue(["", ""]); s.schnitt = lambda d, *a: d; S.frage_kurz = lambda *a: "Stern"; v = s.blick(); assert s.zeichen_lesen(v) == "" and "Zeichen:" not in s.blick().text; S.frage_kurz = S_frage
# Seitensuche: Fuerwoerter und Beugungen entscheidet das Modell; "Jarvis, ..." nimmt den Sofortweg
for x in ("meiner Bestellung", "allen Preisen", "unserem Impressum", "ihrer Telefonnummer", "Ihrer Nummer", "oben"): assert not S.seitensuche("such auf der Seite nach " + x, "Safari"), x
assert S.seitensuche("Jarvis, such auf der Seite nach Kirsche", "Safari")[2] == "schreib Kirsche" and S.seitensuche("such auf der Seite nach dem Wort kostenlos", "Safari")
assert S.sofort("Jarvis, öffne Outlook", frei=True) == "app outlook" and S.sofort("Jarvis hat gesponnen", frei=True) is None
# Safaris Adressfeld ist keine Suchleiste
for n, ja_ in (("Intelligentes Suchfeld", False), ("smart search field", False), ("Adress- und Suchleiste", False), ("Suchen", True)):
    v = S.Ansicht(); v.alle = [dict(role="AXTextField", label=n)]; assert S.suchleiste(v) is ja_, n
assert S.TEXTWUNSCH.search("kopier den Text des Links") and not S.TEXTWUNSCH.search("kopier den Link mit der Beschriftung Impressum")
for x, ja_ in (("trag in der Tabelle in B2 drei ein", True), ("schreib in Zelle C3 eins", True), ("Stell die Tabelle beim Drucken auf A4", False), ("Mach aus der Spalte eine Liste im Format A4", False)): assert bool(S.ZELLWUNSCH.search(x)) is ja_, x
# Markierte Eintraege zaehlen, nicht Zellen und Textfelder einer Zeile
s, cua, m, aus, _ = baue([], "zieh 2 5\nfertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(1, "AXRow", "", 100, 100, 300, 20, selected=True), el(2, "AXCell", "a.txt", 100, 100, 100, 20), el(3, "AXCell", "heute", 200, 100, 50, 20), el(4, "AXRow", "", 100, 130, 300, 20), el(5, "AXCell", "Ordner", 100, 130, 100, 20)]
cua.elemente[2]["parent_index"], cua.elemente[3]["parent_index"], cua.elemente[5]["parent_index"] = 1, 1, 4
s.befehl("x"); assert "Markierte" not in s.verlauf[-1][1], s.verlauf
# Gespraechslage: angenommener Satz beendet sie; sie steckt im Filter-Cache; die Antwort auf eine Rueckfrage wird nie nachgefragt
s, cua, m, aus, _ = baue(NAMEN, "computer", "a", "fertig"); s.frei = True; s.fremd = time.time(); k1 = s.gkey("x"); s.eingabe("klick bitte auf den zweiten"); assert warte(lambda: not s.offen) and s.fremd == 0 and s.gkey("x") != k1
s.fremd = time.time(); assert s.im_gespraech(); s.wartet = True; assert not s.im_gespraech()
# cmd+delete liest vorher frisch; cmd+shift+n: der Klick auf den neuen Ordner wird uebersprungen (Umbenennen bleibt)
s, cua, m, aus, _ = baue(["Datei a", "Datei b"], "klick 1\ntaste cmd+delete\nfertig", "fertig", "fertig"); als_app(s, "Finder"); alt = s.c; gesehen = []
def markiert(w, **k):
    if w == "click": cua.elemente[1]["selected"] = True
    return alt(w, **k)
s.c = markiert; s.bewege = lambda v, a, dinge: gesehen.extend(e["name"] for e in dinge); s.befehl("x"); assert gesehen == ["Datei a"], gesehen
s, cua, m, aus, _ = baue(["Neuer Ordner"], "taste cmd+shift+n\nklick 1\nschreib Ablage\nfertig", "fertig", "fertig"); als_app(s, "Finder"); s.befehl("leg einen Ordner Ablage an")
assert not klicks(cua) and [k["text"] for w, k in cua.taten if w == "type_text"] == ["Ablage"], cua.taten

# 37) Mehrere Dateien: +shift bleibt, wenn der Befehl alles dazwischen meint; liegt nichts dazwischen, ist es +cmd; sonst haelt der Code einmal an
def liste(antwort, namen=("Alpha.pdf", "Beta.pdf"), rolle="AXCell", waehle=None, gemeldet=True):
    s, cua, m, aus, _ = baue(list(namen), antwort, "fertig", "fertig")
    for e in cua.elemente[1:]: e["role"] = rolle
    if waehle is not None: s.waehle = waehle
    alt = s.c   # wie der Finder: der angeklickte erste Eintrag ist danach als ausgewaehlt gemeldet
    if gemeldet: s.c = lambda w, **k: (w == "click" and not k.get("modifier") and k["element_token"].endswith(":1") and cua.elemente[1].update(selected=True), alt(w, **k))[1]
    return s, cua
def mods(cua): return [k.get("modifier") for w, k in cua.taten if w == "click"]
for satz, soll in (("markier Alpha und Beta", "cmd"), ("leg die drei PDFs um", "cmd"), ("markier alles von Alpha bis Beta", "shift"), ("markier alle Dateien", "shift"), ("nimm die ersten zwei", "shift"), ("verschieb die Rechnungen", "shift")):
    s, cua = liste("klick 1\nklick 2 +shift\nfertig"); s.befehl(satz); assert mods(cua) == [None, [soll]], (satz, mods(cua))
for namen, rolle in ((("B2", "B5"), "AXCell"), (("Absatz eins", "Absatz zwei"), "AXButton")):
    s, cua = liste("klick 1\nklick 2 +shift\nfertig", namen, rolle); s.befehl("markier zwei " + " ".join(namen)); assert mods(cua) == [None, ["shift"]], (namen, mods(cua))
s, cua = liste("klick 1\nklick 2 +shift\nfertig"); cua.elemente[2]["selected"] = True; s.befehl("markier Alpha und Beta"); assert mods(cua) == [None, ["shift"]], "schon Markiertes wuerde +cmd wieder abwaehlen"
# Zahlwort oder Ziffer passt zur Laenge, oder alles dazwischen ist genannt: der Bereich ist gemeint (auch die Ungenannte in der Mitte)
RECHNUNGEN = ("Rechnung-Jan", "Rechnung-Feb", "Rechnung-Mrz", "Notiz")
for satz, namen in (("lösch die drei Rechnungen", RECHNUNGEN), ("verschieb die 3 PDFs in Ziel", RECHNUNGEN), ("verschieb Alpha, Beta und Gamma", ("Alpha.pdf", "Beta.pdf", "Gamma.pdf"))):
    s, cua = liste("klick 1\nklick 3 +shift\nfertig", namen); s.befehl(satz); assert mods(cua) == [None, ["shift"]], (satz, mods(cua))
# sonst einmal anhalten (nichts markieren, nichts ziehen); wiederholt das Modell +shift, war es gewollt
for satz, namen, n in (("verschieb Alpha, Beta und Gamma", ("Alpha.pdf", "Delta.txt", "Gamma.pdf"), 3), ("markier Rechnung-Jan und die zwei darunter", ("Rechnung-Jan", "b", "c", "d"), 4),
                       ("verschieb den Bericht ins Archiv", ("Bericht.docx", "Foto.jpg", "Projekte", "Archiv"), 3)):
    s, cua = liste(f"klick 1\nklick {n} +shift\nzieh {n} 4\nfertig", namen); s.befehl(satz)
    assert mods(cua) == [None] and not [1 for w, _ in cua.taten if w == "drag"], (satz, cua.taten)
s, cua, m, aus, _ = baue(["Alpha.pdf", "Delta.txt", "Gamma.pdf"], "klick 1\nklick 3 +shift\nfertig", "klick 3 +shift\nfertig", "fertig")
for e in cua.elemente[1:]: e["role"] = "AXCell"
cua.elemente[1]["selected"] = True; s.befehl("markier Alpha und Gamma")
assert mods(cua) == [None, ["shift"]] and "Delta.txt" in txt(m.anfragen[1][-1]), (mods(cua), txt(m.anfragen[1][-1]))
s, cua = liste("klick 1\nklick 2 +shift\nfertig", gemeldet=False); s.befehl("markier Alpha und Beta"); assert mods(cua) == [None], "ohne gemeldete Markierung ist unbekannt, was dazwischen liegt"
# +cmd geht ueber die Bedienungshilfen (kein Klick); gelingt das nicht, bleibt der Klick
gewaehlt = []
for geht in (True, False):
    s, cua = liste("klick 1\nklick 2 +shift\nfertig", waehle=lambda pid, w, p: gewaehlt.append((pid, p)) or geht); s.befehl("markier Alpha und Beta")
    assert mods(cua) == ([None] if geht else [None, ["cmd"]]) and gewaehlt[-1] == (7, (170, 155)), (geht, cua.taten, gewaehlt)
s, cua = liste("klick 2 +cmd\nfertig", waehle=lambda *a: True); cua.elemente[2]["in_web_content"] = True; s.befehl("x"); assert mods(cua) == [["cmd"]], "im Web nie ueber die Bedienungshilfen"
# nach der Abweisung (Seitenleiste) wird nur noch weggelegt, was markiert ist und im Satz steht
def seitenleiste(satz):
    s, cua, m, aus, _ = baue(["Programme", "Alpha.txt"], "klick 1\ntaste cmd+delete\nweiter", "klick 2\ntaste cmd+delete\nfertig", "fertig"); als_app(s, "Finder")
    cua.elemente.append(el(90, "AXOutline", "Seitenleiste", 100, 90, 300, 40)); cua.elemente[1]["parent_index"] = 90
    alt = s.c; s.c = lambda w, **k: (w == "click" and k["element_token"].endswith(":2") and cua.elemente[2].update(selected=True), alt(w, **k))[1]
    s.befehl(satz); return ["cmd", "delete"] in tasten(cua), m
for zeile in ("klick 3", "menue Ablage > In den Papierkorb legen", "zieh 2 4"):
    s, cua, m, aus, _ = baue(["Programme", "Alpha.txt", "In den Papierkorb", "Papierkorb"], "klick 1\ntaste cmd+delete\nweiter", f"{zeile}\nfertig", "fertig"); als_app(s, "Finder")
    cua.elemente.append(el(90, "AXOutline", "Seitenleiste", 100, 90, 300, 40)); cua.elemente[1]["parent_index"] = 90; cua.elemente[2]["selected"] = True
    s.befehl("räum das weg"); assert not [w for w, k in cua.taten if w in ("drag", "invoke_menu") or w == "click" and not k["element_token"].endswith(":1")], (zeile, cua.taten)
    s, cua, m, aus, _ = baue(["Programme", "Alpha.txt", "In den Papierkorb", "Papierkorb"], "klick 1\ntaste cmd+delete\nweiter", f"{zeile}\nfertig", "fertig"); als_app(s, "Finder")
    cua.elemente.append(el(90, "AXOutline", "Seitenleiste", 100, 90, 300, 40)); cua.elemente[1]["parent_index"] = 90; cua.elemente[2]["selected"] = True
    s.befehl("lösch Alpha"); assert [w for w, k in cua.taten if w in ("drag", "invoke_menu") or w == "click" and not k["element_token"].endswith(":1")], (zeile, cua.taten)
weg, m = seitenleiste("klick in der Seitenleiste auf Programme und drück Befehl Löschen"); assert not weg and "nicht genannt" in txt(m.anfragen[2][-1]), txt(m.anfragen[-1][-1])
assert seitenleiste("klick auf Programme und lösch die Datei Alpha")[0]
# gemerkter Name eines Zeichenknopfs: nach dem eigenen Klick gilt er nur, wenn der Knopf noch gleich aussieht
for anders in (True, False):
    s, cua, m, aus, _ = baue(["", ""], "klick 1\nfertig", "fertig"); stand = [b"a"]
    for e in cua.elemente[1:]: e["label"] = ""
    s.schnitt = lambda d, *a: stand[0]; s.beschriftung = lambda v, p, f=None: "Abspielen"
    v = s.blick(); k = S.namenlose(v)[0]; s.zeichen[k], s.zeichen_bild[k] = ["Abspielen", "Stern"], [b"a", b"a"]
    alt = s.c; s.c = lambda w, **kw: (w == "click" and anders and stand.__setitem__(0, b"b"), alt(w, **kw))[1]
    s.befehl("x"); ruhe(s); assert (k in s.zeichen) == (not anders) and ("Zeichen: Abspielen" in s.blick().text) == (not anders), (anders, s.zeichen)
# Zeichenknoepfe einer Webseite werden schon beim Vorwaermen gelesen
for web, gelesen in ((True, True), (False, False)):
    s, cua, m, aus, _ = baue(["", ""], "Abspielen\nStern")
    for e in cua.elemente[1:]: e.update(label="", in_web_content=web)
    s.schnitt = lambda d, *a: b"a"; s.start(); ruhe(s)
    assert ("Zeichen: Stern" in s.vorblick[1].text) == gelesen and len(m.anfragen) == gelesen, (web, s.vorblick[1].text)
# Langsames Lesen haelt das Vorwaermen nicht auf; wer so einen Knopf meint, wartet darauf
s, cua, m, aus, _ = baue(["", ""], "klick 2\nfertig", "klick 2\nfertig", "fertig"); lesen = s.strom; zeichen = Modell("Abspielen\nStern")
for e in cua.elemente[1:]: e.update(label="", in_web_content=True)
s.schnitt = lambda d, *a: b"a"; s.strom = lambda n, k=4000, d=0: (time.sleep(.6), zeichen(n, k, d))[1] if k == 200 else lesen(n, k, d)
t = time.time(); s.start(); s.warm.join(2); assert time.time() - t < .4 and s.leser.is_alive(), time.time() - t
s.befehl("klick auf den Stern"); assert "Zeichen: Stern" in str(m.anfragen[0]) and len(zeichen.anfragen) == 1 and klicks(cua) == ["2"], (len(m.anfragen), klicks(cua), str(m.anfragen[0])[-300:])
# Meint der Befehl womoeglich einen Zeichenknopf, wird auf das laufende Lesen gewartet; "klick auf Hilfe" wartet nicht
for satz, wartet in (("spring zum naechsten Titel", True), ("klick auf Hilfe", False)):
    s, cua, m, aus, _ = baue(["", "", "Hilfe"], "fertig"); lesen = s.strom; zeichen = Modell("Abspielen\nStern")
    for e in cua.elemente[1:]: e["in_web_content"] = True
    for e in cua.elemente[1:3]: e["label"] = ""
    s.schnitt = lambda d, *a: b"a"; s.strom = lambda n, k=4000, d=0: (time.sleep(.6), zeichen(n, k, d))[1] if k == 200 else lesen(n, k, d)
    s.start(); s.warm.join(2); t = time.time(); s.befehl(satz)
    assert (time.time() - t > .4) == wartet and ("Zeichen: Stern" in txt(m.anfragen[0][-1]) or "Zeichen: Stern" in str(m.anfragen[0])) == wartet, (satz, time.time() - t)
    ruhe(s)
# Heisst ein Knopf der Browserleiste wie ein Zeichenknopf der Seite, faellt er aus der Liste
s, cua, m, aus, _ = baue(["", "", "Zurück"]); als_app(s, "Google Chrome")
for e in cua.elemente[1:3]: e.update(label="", in_web_content=True)
v = s.blick()
for name, weg in (("Zurück", True), ("Zurückspulen", False)):
    s.zeichen[S.namenlose(v)[0]] = [name, "Stern"]; n = s.blick()
    assert (3 not in n.zeilen and 3 not in n.el) is weg and f"Zeichen: {name}" in n.zeilen[1] and "Zurück" in v.zeilen[3], (name, n.zeilen)
# cmd+f ohne Suchleiste: erst der Menuepunkt, dann ohne Modell weiter
s, cua, m, aus, _ = baue(["Feld Name"]); als_app(s, "Google Chrome"); alt = s.c
s.c = lambda w, **k: (w == "invoke_menu" and cua.elemente.append(el(60, "AXTextField", "Suchen", 500, 60)), alt(w, **k))[1]; s.befehl("Such auf der Seite nach Kirsche")
assert not m.anfragen and [w for w, _ in cua.taten] == ["hotkey", "invoke_menu", "hotkey", "type_text", "press_key"], cua.taten


# Anruf (ein anderes Programm haelt das Mikrofon): nur "Jarvis, ..." oder Sprechtaste, auch bei Sofortbefehlen und beim Ja
assert all(map(S.gespraechsprogramm, ("us.zoom.xos", "com.microsoft.teams2", "com.apple.avconferenced", "com.apple.FaceTime", "com.apple.WebKit.GPU")))
assert not any(map(S.gespraechsprogramm, ("com.apple.CoreSpeech", "com.apple.assistantd", "org.beispiel.jarvis", ""))) and isinstance(S.mikro_nutzer(), list)
s, cua, m, aus, _ = baue(NAMEN, "computer", "klick 8\nfertig", "fertig"); s.frei = True; s.lauscher = lambda: ["us.zoom.xos"]
for x in ("klick bitte auf Kalender", "neuer Tab"):
    s.eingabe(x); assert warte(lambda: not s.offen) and not cua.taten and s.fremd and aus[-1] == {"ignoriert": True} and "Jarvis" in aus[-2]["status"], aus
s.wartet = True; s.eingabe("ja"); assert s.wartet and s.antwort.empty(); s.eingabe("Jarvis, ja"); assert not s.wartet and s.antwort.get_nowait() is True
s.vorblick = (time.time(), s.blick()); n = len(m.anfragen); s.vordenken("und dann klickst du auf Kalender"); assert len(m.anfragen) == n and s.spek is None, "im Anruf nicht vorausdenken"
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); s.frei = True; s.lauscher = lambda: ["us.zoom.xos"]; s.eingabe("Jarvis, zeig den Kalender"); assert warte(lambda: not s.offen) and klicks(cua) == ["8"], (aus, cua.taten)
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); s.lauscher = lambda: ["us.zoom.xos"]; s.eingabe("zeig den Kalender"); assert warte(lambda: not s.offen) and klicks(cua) == ["8"], "Sprechtaste gilt immer"
# haengt die Frage, gilt nach der Zeitgrenze der heutige Stand
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); s.frei = True; s.lauscher = lambda: time.sleep(2) or ["us.zoom.xos"]
t = time.time(); assert s.horch()() == [] and S.LAUSCH_GRENZE <= time.time() - t < .5
# die Statuszeile nennt das Programm; nichts bleibt haengen: scheitert die Frage oder gibt das Programm das Mikrofon frei, wird wieder gehandelt
assert [S.programmname(b) for b in ("us.zoom.xos", "com.microsoft.teams2", "com.google.Chrome.helper", "com.apple.avconferenced", "com.apple.WebKit.GPU")] == ["Zoom", "Teams2", "Chrome", "FaceTime", "Safari"]
s, cua, m, aus, _ = baue(NAMEN, "computer", "klick 8\nfertig", "fertig"); s.frei = True; s.lauscher = lambda: ["org.beispiel.Diktierhelfer"]
s.eingabe("zeig den Kalender"); assert warte(lambda: not s.offen) and "Diktierhelfer" in aus[-2]["status"] and not cua.taten, aus
for lausch in (lambda: 1 / 0, lambda: []):
    s, cua, m, aus, _ = baue(NAMEN, "computer", "klick 8\nfertig", "fertig"); s.frei = True; s.lauscher = lausch
    s.eingabe("zeig den Kalender"); assert warte(lambda: not s.offen) and klicks(cua) == ["8"], (aus, cua.taten)

# Ein an einen Menschen gerichteter Satz wird durch Wiederholen nicht zum Befehl
s, cua, m, aus, _ = baue(NAMEN, "mensch", "klick 8\nfertig", "mensch", "klick 8\nfertig"); s.frei = True
for _ in range(2): s.eingabe("zeig den Kalender"); assert warte(lambda: not s.offen)
assert not cua.taten and aus[-1] == {"ignoriert": True}, (aus, cua.taten)


# Filter je Satz nur einmal, auch wenn Denker und fertiger Satz gleichzeitig fragen; die Gespraechslage gehoert zum Schluessel
rufe = []
def langsam(m, n=0): rufe.append(n); time.sleep(.2); yield "computer" if n == 4 else "a"
s = S.Skydive(False, cua=object(), strom=langsam, aus=lambda d: None)
fragen = [threading.Thread(target=s.filter, args=("mach das fenster auf",)) for _ in range(2)]
for f in fragen: f.start()
for f in fragen: f.join()
assert s.filter("mach das fenster auf") is True and rufe == [4], rufe
s.fremd = time.time(); assert s.filter("mach das fenster auf") is True and sorted(rufe) == [2, 4, 4], rufe

# Runde 9: andere offene Programme stehen in der Liste (nicht im Testfensterbetrieb), "app" allein belegt keinen langen Satz, "sag NAME, ..." wird nicht gesprochen
def mehrere(w, alt=None, **k):
    if w == "list_windows" and "pid" not in k: return {"structuredContent": {"windows": [dict(app_name=n, title="x", layer=0, bounds=dict(width=800, height=600)) for n in ("Probe", "Rechner")]}}
    if w == "launch_app": return {"structuredContent": {"pid": 7}}
    return alt(w, **k)
S.app_pfad, app_pfad_alt = lambda n: "/Applications/Rechner.app", S.app_pfad
for satz, runden in (("hol den Rechner her", 1), ("öffne den Rechner und trag dort die Summe ein", 2)):
    s, cua, m, aus, _ = baue(NAMEN, "app Rechner\nfertig", "fertig"); s.c = lambda w, alt=cua, **k: mehrere(w, alt, **k); s.befehl(satz)
    assert len(m.anfragen) == runden and "Andere offene Programme (app NAME): Rechner\n" in txt(m.anfragen[0][1]), (satz, len(m.anfragen), txt(m.anfragen[0][1]))
S.app_pfad = app_pfad_alt
for satz, gesagt in (("Sag Gustav, dass die Kiste da ist", []), ("Und was schreibt Gustav", ["Gustav, die Kiste ist da."]), ("Sag Gustav für morgen", ["Gustav, die Kiste ist da."])):
    s, cua, m, aus, _ = baue(NAMEN, "sag Gustav, die Kiste ist da.\nfertig", "klick 8\nfertig", "fertig"); s.befehl(satz)
    assert [d["sag"] for d in aus if "sag" in d] == gesagt and (klicks(cua) == ["8"]) is not gesagt, (satz, aus)

for satz, name in (("Sag Gustav Bescheid, dass ich komme", "Gustav"), ("Sag Gustav dass ich komme", "Gustav"), ("Richte Gustav aus, er soll warten", "Gustav"), ("Sag Gustav, ich komme später", "Gustav"),
                   ("Sag Termine für morgen", None), ("Sag Summe", None), ("Sag Uhrzeit", None), ("sag mir, dass es klappt", None)):
    an = S.ANDERE.match(satz); assert (an and an[1]) == name, (satz, an and an[1])
# Belegt der neue Titel den Schritt, liest stabil() den Baum nicht noch einmal
s, cua, m, aus, _ = baue(NAMEN); alt = s.blick(); lesen = []; roh = s.c
s.c = lambda w, **k: lesen.append(w) or ({"structuredContent": {"windows": [dict(pid=7, window_id=9, app_name="Probe", title="Neu", layer=0, z_index=1, is_on_screen=True, bounds=dict(x=100, y=50, width=800, height=600))]}} if w == "list_windows" else roh(w, **k))
neu_ = S.Skydive.stabil(s, alt, lambda n: n.w["title"] == "Neu"); assert neu_.w["title"] == "Neu" and "get_window_state" not in lesen, lesen
# Runde 10: mehrteilige Saetze zu Ende bringen
# Offenes Teilziel: keine Erfolgsmeldung
s, cua, m, aus, _ = baue(NAMEN, "ziel Kalender\nziel Hilfe\nklick 8\nerledigt 1\nsag Alles wurde eingetragen.\nfertig", "fertig", "fertig", "fertig"); s.befehl("Kalender und dann Hilfe öffnen")
gesagt = [d["sag"] for d in aus if "sag" in d]
assert any("Offen: Hilfe" in x for x in gesagt) and not any("eingetragen" in x for x in gesagt), gesagt
# Erfundene Zahl: einmal anhalten (auch nach merke); gelesene, gezaehlte, errechnete und diktierte Zahlen gehen durch
assert S.fremde_zahlen("37 Euro um 18 Uhr", "Preis 37,00 € | 18:00") == [] and S.fremde_zahlen("42 Euro", "37 Euro") == ["42"] and S.fremde_zahlen("1.234 und 5 Stück", "1234") == []
for satz, antwort, gehalten in (("trag den Preis ein", "tippe 2 42 Euro", True), ("trag 42 ein", "tippe 2 42", False), ("rechne das aus", "tippe 2 42", False), ("was kostet das", "sag Das kostet 42 Euro.", True),
                                ("was kostet das", "sag Das kostet 42 Euro. Mehr steht da nicht.", True),
                                ("was kostet das", "merke 4711\nsag Es kostet 4711 Euro.", True), ("wie viele Dateien sind das", "sag Es sind 47.", False),
                                ("was kostet das", "plan 40+2=42\nsag Das kostet 42 Euro.", False)):
    s, cua, m, aus, _ = baue(NAMEN, antwort + "\nfertig", "fertig", "fertig"); s.befehl(satz)
    assert any("steht in keinem Fenster" in txt(a[-1]) for a in m.anfragen) is gehalten, (satz, antwort)
    if gehalten: assert not any(w == "type_text" for w, _ in cua.taten) and not [d for d in aus if "42" in str(d.get("sag")) or "4711" in str(d.get("sag"))], (cua.taten, aus)
s, cua, m, aus, _ = baue(NAMEN, "zwischenablage", "tippe 2 42 Euro\nfertig", "fertig"); s.befehl("fueg den Preis ein")
assert not any("steht in keinem Fenster" in txt(a[-1]) for a in m.anfragen) and any(w == "type_text" for w, _ in cua.taten), cua.taten
# Tabellenzelle: Zeilen- und Spaltenueberschrift hinter der Zelle
v = S.Ansicht(); v.el = {i: dict(name=n, value=w, role="AXTextField") for i, (n, w) in enumerate((("A1", "Posten"), ("C1", "Stand"), ("A3", "Kordel"), ("C3", "")))}
v.zeilen = {i: f'{i} Feld "{e["name"]}"' for i, e in v.el.items()}; S.zellkoepfe(v)
assert v.zeilen[3] == '3 Feld "C3" (Zeile Kordel, Spalte Stand)' and v.zeilen[0] == '0 Feld "A1"', v.zeilen
# Offen ist ein anderes Gespraech als das genannte
v = S.Ansicht(); v.w = {"title": "Werkstatt | Microsoft Teams"}; v.el = {1: dict(role="AXCell", name="Werkstatt"), 2: dict(role="AXCell", name="Ottilie Probe")}
assert S.anderes_gespraech("schreib Ottilie, dass es klappt", v)[:2] == (2, "Ottilie Probe") and not S.anderes_gespraech("schreib in die Werkstatt, dass Ottilie kommt", v) and not S.anderes_gespraech("schreib, dass es klappt", v)
for ziel_, gehalten in ((2, False), (1, True)):
    s, cua, m, aus, _ = baue(["Feld Nachricht", "Feld Suchen", "Werkstatt", "Ottilie Probe"], f"tippe {ziel_} Ottilie", "fertig", "fertig"); als_app(s, "Microsoft Teams"); alt_ = s.c
    cua.elemente[3]["role"] = cua.elemente[4]["role"] = "AXCell"
    s.c = lambda w, **k: ({"structuredContent": {"windows": [dict(pid=7, window_id=9, app_name="Microsoft Teams", title="Werkstatt", layer=0, z_index=1, is_on_screen=True, bounds=dict(x=100, y=50, width=800, height=600))]}} if w == "list_windows" else alt_(w, **k))
    s.befehl("schreib Ottilie, dass es klappt")
    assert any("Nichts getippt: Offen ist" in txt(a[-1]) for a in m.anfragen) is gehalten, (ziel_, [txt(a[-1])[:200] for a in m.anfragen])
# "Alt Unterstrich vor den Namen" ist ein Praefix, keine Alt-Taste
assert S.adressen("vorne Alt Unterstrich vor den Namen") == "vorne Alt_ vor den Namen"
for satz in ("Schreib Unterstrich davor", "Setz Unterstrich vor alle Namen", "Bitte Unterstrich vor den Namen"): assert S.adressen(satz) == satz, satz
# 6) abbruch() schliesst die HTTP-Verbindung wirklich (echter Server auf 127.0.0.1)
srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(); zu = threading.Event()


def server():
    c, _ = srv.accept(); c.recv(65536)
    c.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\ndata: {"choices":[{"delta":{"content":"a"}}]}\n\n')
    c.settimeout(3)
    try:
        while c.recv(65536): pass
        zu.set()
    except OSError: pass


threading.Thread(target=server, daemon=True).start()
S.PORT, S.Strom.name = srv.getsockname()[1], "attrappe"; strom = S.Strom([], 5); teile = []
for t in strom:
    teile.append(t); threading.Timer(.1, strom.abbruch).start()
assert teile == ["a"] and zu.wait(2), "Verbindung blieb offen"
# 7) Stimme: ein kurzer Satz wird nur einmal gerechnet (ohne Motor, ohne Ton)
import urllib.request
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "stimme")); import dienst
rufe = []
dienst.MOTOR = dienst.laeuft = "piper"; dienst.rate = 22050; dienst.sprich = lambda t: (rufe.append(t) or b for b in [b"\0\0"])
web = dienst.ThreadingHTTPServer(("127.0.0.1", 0), dienst.Anfrage); threading.Thread(target=web.serve_forever, daemon=True).start()
ab = lambda: urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{web.server_port}/sag", b'{"text": "Erledigt."}'), timeout=3).read()
erst = ab(); time.sleep(.1); assert ab() == erst == b"\0\0" and len(rufe) == 1, rufe
dienst.MOTOR = "studio-fehlt"; dienst.studio = lambda t: lambda halt, offen: iter(()); dienst.gemerkt.clear(); del rufe[:]   # Rueckfall (laeuft != MOTOR) wird nie behalten
with contextlib.redirect_stderr(io.StringIO()): assert ab() == ab() and len(rufe) == 2 and not dienst.gemerkt, rufe
web.shutdown()
# Runde 10 B: vorderes Fenster -> Tasten gleich nach vorn; Testfenster nie
s, cua, m, aus, _ = baue(NAMEN)
s.cua_tun("hotkey", keys=["cmd", "a"], pid=7, window_id=9); assert "delivery_mode" not in cua.taten.pop()[1], "nur im Finder gleich nach vorn"
s.finder = 7
s.cua_tun("hotkey", keys=["cmd", "a"], pid=7, window_id=9); s.cua_tun("type_text", text="x", pid=7, window_id=8); s.cua_tun("click", pid=7, window_id=9)
s.titel = "Probe"; s.cua_tun("press_key", key="return", pid=7, window_id=9)
assert [k.get("delivery_mode") for _, k in cua.taten] == ["foreground", None, None, None], cua.taten
# Finder: ohne Textfeld im Fokus wird nichts getippt
for rolle, getippt in (("AXOutline", 0), ("AXTextField", 1), (None, 1)):
    s, cua, m, aus, _ = baue(["Datei a"], "schreib Neu\nfertig", "fertig", "fertig"); als_app(s, "Finder"); s.fokus_rolle = lambda pid, r=rolle: r
    s.befehl("x"); assert sum(w == "type_text" for w, _ in cua.taten) == getippt, (rolle, cua.taten)
# Dateisaetze: der Code belegt nur genau das Verlangte
alt_ = {"Angebot.txt", "Notiz.txt", "Archiv", "Ablage"}
D = S.dateibefehl
assert D("Benenne Angebot.txt in Angebot-Neu um.") == ("um", ["Angebot.txt", "Angebot-Neu"]) and D("Leg einen neuen Ordner Belege an")[0] == "ordner" and D("Wie spät ist es") is None
for satz, nachher, getan, soll in (
        ("Benenne Angebot.txt in Angebot-Neu um", alt_ - {"Angebot.txt"} | {"Angebot-Neu.txt"}, ["taste return"], True),
        ("Benenne Angebot.txt in Angebot-Neu um", alt_ - {"Angebot.txt"} | {"Angebot-Neu.txt"}, ["schreib 3 Zeichen"], False),
        ("Benenne Angebot.txt in Angebot-Neu um", alt_ - {"Angebot.txt"} | {"Angebot-Neu.pdf"}, ["taste return"], False),
        ("Benenne Angebot.txt in Angebot-Neu um", alt_ - {"Notiz.txt"} | {"Angebot-Neu.txt"}, ["taste return"], False),
        ("Leg einen neuen Ordner Belege an", alt_ | {"Belege"}, ["taste return"], True),
        ("Leg einen neuen Ordner Belege an", alt_ | {"Unbenannter Ordner"}, ["taste return"], False),
        ("Verschieb Angebot.txt und Notiz.txt in den Ordner Ablage", alt_ - {"Angebot.txt", "Notiz.txt"}, ["zieh „Notiz.txt“ und 1 weitere Markierte auf „Ablage“"], True),
        ("Verschieb Angebot.txt und Notiz.txt in den Ordner Ablage", alt_ - {"Angebot.txt", "Notiz.txt"}, ["zieh „Notiz.txt“ und 1 weitere Markierte auf „Archiv“"], False),
        ("Verschieb Angebot.txt und Notiz.txt in den Ordner Ablage", alt_ - {"Notiz.txt"}, ["zieh „Notiz.txt“ auf „Ablage“"], False),
        ("Verschieb alle Texte in den Ordner Ablage", alt_ - {"Notiz.txt"}, ["zieh „Notiz.txt“ auf „Ablage“"], False)):
    assert S.datei_erreicht(D(satz), alt_, nachher, getan) == soll, (satz, nachher, getan)
# "Kopier den Link X" ohne Modell, nur bei genau einer Adresse
link = lambda i, url: dict(el(i, "AXLink", "Mehr anzeigen", 0, 0), url=url)
ansicht = S.Ansicht(); ansicht.alle = [link(1, "file:///a.html#mehr"), link(2, "file:///a.html#mehr")]
assert S.linkkopie("Kopier den Link Mehr anzeigen.", ansicht) == ["kopiere Mehr anzeigen"] and S.linkkopie("Kopier den Text Mehr anzeigen", ansicht) is None
ansicht.alle.append(link(3, "https://b.de/x")); assert S.linkkopie("Kopier den Link Mehr anzeigen", ansicht) is None
# Ziehen ohne sichtbare Wirkung: nie Erfolg melden; falsches Ziel trotz genanntem Ordner: nicht ziehen
s, cua, m, aus, _ = baue([], "zieh 1 2\nsag Notiz ist jetzt in der Ablage.\nfertig", "fertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(i, "AXCell", n, 120, 100 + 40 * i) for i, n in ((1, "Notiz.txt"), (2, "Ablage"), (3, "Archiv"))]
s.befehl("Verschieb Notiz.txt in den Ordner Ablage")
gesagt = [d["sag"] for d in aus if "sag" in d]; assert any(w == "drag" for w, _ in cua.taten) and gesagt == ["Das ist offenbar nicht angekommen, die Liste ist unverändert."], gesagt
s, cua, m, aus, _ = baue([], "zieh 1 3\nfertig", "fertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(i, "AXCell", n, 120, 100 + 40 * i) for i, n in ((1, "Notiz.txt"), (2, "Ablage"), (3, "Archiv"))]
s.befehl("Verschieb Notiz.txt in den Ordner Ablage"); assert not any(w == "drag" for w, _ in cua.taten) and "Element 2" in txt(m.anfragen[1][-1]), cua.taten
# "A und B" im Verschiebesatz: +shift wird gleich +cmd (vorher eine Runde fuer den Rueckfragehinweis)
for satz, soll in (("Verschieb Alpha.pdf und Gamma.pdf in den Ordner Ablage", [None, ["cmd"]]), ("Verschieb Alpha.pdf und Beta.pdf in den Ordner Ablage", [None])):
    s, cua, m, aus, _ = baue(["Alpha.pdf", "Delta.txt", "Gamma.pdf", "Ablage"], "klick 1\nklick 3 +shift\nfertig", "fertig", "fertig"); als_app(s, "Finder")
    for e in cua.elemente[1:]: e["role"] = "AXCell"
    cua.elemente[1]["selected"] = True; s.befehl(satz); assert mods(cua) == soll, (satz, mods(cua))
# Suche im Dokument: Wort steht im Suchfeld -> keine Pruefrunde mehr (sie schloss die Leiste wieder)
s, cua, m, aus, _ = baue([], "taste cmd+f\nschreib Quitte\nfertig", "klick 1\nfertig"); als_app(s, "TextEdit")
feld = dict(el(1, "AXTextField", "Suchen", 120, 100), value="")
cua.elemente.append(feld); alt = s.c
s.c = lambda w, **k: (w == "type_text" and feld.update(value=k["text"]), alt(w, **k))[1]
s.befehl("Such im Dokument nach Quitte"); assert len(m.anfragen) == 1, (len(m.anfragen), cua.taten)
# Belegte Verschiebung: die Ruecknahme beim naechsten Satz sieht den Stand danach (nicht den davor)
s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(i, "AXCell", n, 120, 100 + 40 * i) for i, n in ((1, "Notiz.txt"), (2, "Ablage"))]; alt = s.c
s.c = lambda w, **k: (w == "drag" and cua.elemente.remove(cua.elemente[1]), alt(w, **k))[1]
s.befehl("Verschieb Notiz.txt in den Ordner Ablage"); assert len(m.anfragen) == 1 and s.zurueck, (len(m.anfragen), s.zurueck)
# Verschiebesatz: das Ziel nie mitmarkieren
s, cua, m, aus, _ = baue([], "klick 1\nklick 3 +shift\nzieh 1 3\nfertig", "fertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(i, "AXCell", n, 120, 100 + 40 * i) for i, n in ((1, "Notiz.txt"), (2, "Ablage"), (3, "Archiv"))]; cua.elemente[1]["selected"] = True
s.befehl("Verschieb Notiz.txt in den Ordner Archiv"); assert klicks(cua) == ["1"] and sum(w == "drag" for w, _ in cua.taten) == 1, cua.taten
# auch beim zweiten Versuch nie woanders hin, und nie den Zielordner selbst
s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "zieh 3 2\nfertig", "fertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(i, "AXCell", n, 120, 100 + 40 * i) for i, n in ((1, "Notiz.txt"), (2, "Ablage"), (3, "Archiv"))]
# zieht es den Zielordner selbst, zieht der Code das Genannte dorthin (Satz und Liste sind eindeutig), nie den Zielordner und nie anderswohin
s.befehl("Verschieb Notiz.txt in den Ordner Archiv"); assert [(k["from_y"], k["to_y"]) for w, k in cua.taten if w == "drag"] == [(210.0, 370.0)], cua.taten
assert S.dateibefehl("Verschieb A in Ablage und dann B in Archiv") is None and S.dateibefehl("Verschieb alles außer Notiz in Archiv") is None
# neues Namensfeld, das wieder zugeht: erst tippen, wenn es stehen bleibt
s, cua, m, aus, _ = baue(["Datei a"]); folge = iter(["AXTextField"] * 3 + ["AXOutline"] * 3 + ["AXTextField"] * 99); da = []
s.fokus_rolle = lambda pid: (da.append(x := next(folge)), x)[1]
assert s.feld_bereit(dict(pid=7), S.Auftrag("x"), 2, .2) is True and "AXOutline" in da and da[-1] == "AXTextField"
s.fokus_rolle = lambda pid: "AXOutline"; assert s.feld_bereit(dict(pid=7), S.Auftrag("x"), .1) is False
# cmd+a ohne offenes Namensfeld wartet, tippt danach aber nichts
s, cua, m, aus, _ = baue(["Datei a"], "taste return\ntaste cmd+a\nschreib Neu\nfertig", "fertig", "fertig"); als_app(s, "Finder"); s.fokus_rolle = lambda pid: "AXOutline"
s.befehl("x"); assert not any(w == "type_text" for w, _ in cua.taten), cua.taten
# Datei in den gleichnamigen Ordner: die Endung unterscheidet sie, Markieren und Ziehen bleiben erlaubt
for datei, ordner in (("Bericht.pdf", "Bericht"), ("Fotos.zip", "Fotos")):
    s, cua, m, aus, _ = baue([], "klick 1 +cmd\nzieh 1 2\nfertig", "fertig", "fertig"); als_app(s, "Finder")
    cua.elemente += [el(i, "AXCell", n, 120, 100 + 40 * i) for i, n in ((1, datei), (2, ordner))]
    s.befehl(f"Verschieb {datei} in den Ordner {ordner}"); assert [w for w, _ in cua.taten if w in ("click", "drag")] == ["click", "drag"], (datei, cua.taten)
# Einsetzen ohne Wirkung im Finder: kein Erfolg melden
s, cua, m, aus, _ = baue(["Datei a"], "taste cmd+option+v\nsag Die Dateien sind verschoben.\nfertig", "fertig", "fertig"); als_app(s, "Finder"); s.befehl("x")
assert [d["sag"] for d in aus if "sag" in d] == ["Das ist offenbar nicht angekommen, die Liste ist unverändert."], aus
# Ruecknahme: nach Zeitablauf (Zurueckgeholtes fehlt noch) bleibt die Ansicht veraltet, sonst frisch
for da, soll in ((False, True), (True, False)):
    s, cua, m, aus, _ = baue([]); als_app(s, "Finder"); cua.elemente.append(el(1, "AXCell", "Ablage", 120, 100))
    v = s.blick(); a = S.Auftrag("x"); a.folge, a.nein, a.getan = [], set(), []; alt = s.tu
    def tu(z, v_, a_, da=da):
        a_.veraltet = a_.pause = True; cua.elemente.append(el(2, "AXCell", "Notiz.txt" if da else "Anderes", 120, 140))
    s.tu = tu; S.NACHLESEN = .1; s.nimm_zurueck(a, v, S.stand_von(v), ["zieh „Notiz.txt“ auf „Ablage“"]); S.NACHLESEN = 0; assert a.veraltet is soll, (da, a.veraltet)
# Link kopieren: ein Textwort im Linknamen ist kein Textwunsch; "die Adresse von X" entscheidet das Modell; javascript: nie
ansicht = S.Ansicht(); ansicht.alle = [dict(el(1, "AXLink", "Name ändern", 0, 0), url="https://beispiel.de/n")]
assert S.linkkopie("Kopier den Link Name ändern", ansicht) == ["kopiere Name ändern"] and S.linkkopie("Kopier die Adresse von Name ändern", ansicht) is None
s, cua, m, aus, _ = baue([]); cua.elemente += ansicht.alle; s.befehl("Kopier den Link Name ändern")
assert [k["text"] for w, k in cua.taten if w == "clipboard_write"] == ["https://beispiel.de/n"] and not m.anfragen, cua.taten
ansicht.alle[0]["url"] = "javascript:void(0)"; assert S.linkkopie("Kopier den Link Name ändern", ansicht) is None
assert S.seitensuche("Finde auf der Seite das Wort Protokoll.", "Google Chrome")[2] == "schreib Protokoll" and not S.seitensuche("Finde auf der Seite das Impressum", "Google Chrome")
# Offene Suchleiste verdeckt die Seite: vor einem anderen Befehl schliessen, fuer die Suche selbst offen lassen
for satz, zu in (("klick auf Kalender", True), ("zum nächsten Treffer", False)):
    s, cua, m, aus, _ = baue(["Suchleiste schließen"], "fertig", "fertig"); als_app(s, "Google Chrome"); alt = s.c
    fen = [dict(pid=7, window_id=i, app_name="Google Chrome", title=t_, layer=0, z_index=z, is_on_screen=True, bounds=dict(x=100, y=50, width=800, height=h)) for i, t_, z, h in ((9, "Probe", 1, 600), (10, "", 0, 80))]
    s.c = lambda w, **k: {"structuredContent": {"windows": fen}} if w == "list_windows" else alt(w, **k)
    s.befehl(satz); assert [k["window_id"] for w, k in cua.taten if w == "click"] == ([10] if zu else []), (satz, cua.taten)
# 40) Alltag (27.12.2026): Zurueckholen ohne Modell, neues Fenster nach "app", Papierkorb, deutsche Tastatur, Finder-Liste, veraltetes Element
for satz in ("hol es wieder zurück", "mach das rückgängig", "leg die Datei wieder zurück"):
    s, cua, m = finder("zieh 1 2\nfertig", "fertig"); s.befehl("leg a in b"); vor = len(m.anfragen); s.befehl(satz)
    assert tasten(cua) == [["cmd", "z"]] and len(m.anfragen) == vor, (satz, cua.taten)
for satz in ("hol mir den Bericht", "leg das in den anderen Ordner zurück und öffne b", "geh zurück"): assert not S.RUECKSATZ.fullmatch(satz), satz
assert S.datei_erreicht(("weg", ["das Protokoll", "Papierkorb"]), {"Protokoll.txt", "a"}, {"a"}, ["klick Protokoll.txt", "taste cmd+delete"])
assert not S.datei_erreicht(("weg", ["das Protokoll", "Papierkorb"]), {"Protokoll.txt", "a"}, {"Protokoll.txt", "a"}, ["taste cmd+delete"])
assert S.BEREICH.search("markier alle Dateien") and S.BEREICH.search("verschieb alles") and S.BEREICH.search("nimm alle") and not S.BEREICH.search("verschieb alle Textdateien in den Ordner")
# nach "app" in derselben Antwort gehen die Tasten ins neue Fenster
S_app_pfad, S.app_pfad = S.app_pfad, lambda n: "/Applications/TextEdit.app"
s, cua, m, aus, _ = baue(["Feld Name"], "app TextEdit\nschreib Hallo\nfertig", "fertig"); alt = s.c; offen = []
def c(w, **k):
    if w == "launch_app": offen.append(1); return {"structuredContent": {"pid": 8}}
    r = alt(w, **k)
    if w == "list_windows" and offen: r["structuredContent"]["windows"][0].update(pid=8, window_id=10, app_name="TextEdit")
    return r
s.c = c; s.befehl("wechsle zu TextEdit und schreib Hallo"); S.app_pfad = S_app_pfad
assert [k["window_id"] for w, k in cua.taten if w == "type_text"] == [10], cua.taten
# "cmd+[" und "cmd+plus" liegen auf der deutschen Tastatur anders: ueber die Menueleiste
for app_, taste_, pfad in (("Google Chrome", "cmd+[", ["Verlauf", "Zurück"]), ("Vorschau", "cmd+plus", ["Darstellung", "Vergrößern"])):
    s, cua, m, aus, _ = baue(["Eins"], f"taste {taste_}\nfertig", "fertig"); als_app(s, app_); s.befehl("x")
    assert [k["path"] for w, k in cua.taten if w == "invoke_menu"] == [pfad] and not tasten(cua), cua.taten
# Finder: Zeile und Eintrag derselben Datei sind ein Eintrag, die Angaben der Zeile stehen dahinter; der Aufklapper faellt weg
s, cua, m, aus, _ = baue([]); als_app(s, "Finder")
cua.elemente += [el(1, "AXRow", "Heute, 10:00 30 Byte", 100, 100, 300, 20), el(2, "AXCell", "a.txt", 100, 100, 300, 20), el(3, "AXDisclosureTriangle", "NSOutlineViewDisclosureButtonKey", 100, 100, 12, 12)]
cua.elemente[2]["parent_index"] = cua.elemente[3]["parent_index"] = 1
assert list(s.blick().zeilen.values()) == ['1 Eintrag "a.txt" (Heute, 10:00 30 Byte)'], s.blick().zeilen
# ein veraltetes Element (das Fenster hat sich neu aufgebaut): neu lesen, dasselbe Element, kein Fehlschlag
s, cua, m, aus, _ = baue(["Eins"], "klick 1\nfertig", "fertig"); alt = s.c; mal = []
def c(w, **k):
    if w == "click" and not mal: mal.append(1); return {"isError": True, "structuredContent": {"message": "element_token is stale; call get_window_state again"}}
    return alt(w, **k)
s.c = c; s.befehl("klick auf eins"); assert klicks(cua) == ["1"] and not any("Fehlgeschlagen" in txt(q[-1]) for q in m.anfragen), (cua.taten, mal)
# "nein, in den Ordner c": nach genau einem Verschieben zieht der Code selbst, ohne Modellrunde
for satz, zweiter in (("nein, in den Ordner c", True), ("nein, in den anderen", False)):
    s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "fertig", "fertig", "fertig"); als_app(s, "Finder"); alt = s.c
    cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "b", 100, 140, 300, 20), el(3, "AXCell", "c", 100, 170, 300, 20)]
    def c(w, alt=alt, cua=cua, **k):
        r = alt(w, **k)
        if w == "drag": cua.elemente[1]["label"] = "weg"
        if w == "hotkey" and k["keys"] == ["cmd", "z"]: cua.elemente[1]["label"] = "a.txt"
        return r
    s.c = c; s.befehl("leg a in b"); vor = len(m.anfragen); S.NACHLESEN = .1; s.befehl(satz); S.NACHLESEN = 0
    assert (len(drags(cua)) == 2 and len(m.anfragen) == vor) is zweiter, (satz, cua.taten, len(m.anfragen), vor)
# "zieh 2 2" (nur das Ziel) und der Satz nennt genau eine Datei: die wird gezogen
s, cua, m, aus, _ = baue([], "zieh 2 2\nfertig", "fertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "b", 100, 140, 300, 20)]
s.befehl("verschieb a in den Ordner b"); d = [k for w, k in cua.taten if w == "drag"]; assert d and d[0]["from_y"] == (120 - 50) * 2 and d[0]["to_y"] == (150 - 50) * 2, cua.taten
# Vorschau blaettern ohne Modell; Finder: cmd+v nach Klick auf einen Ordner erst hinein; cmd+d wartet auf die Kopie, bevor Return folgt
assert not S.sofort("Nächste Seite", "Vorschau", True) and not S.sofort("mach das rückgängig", "Finder", True) and S.sofort("Nächste Seite", "Vorschau") == "taste right" and S.sofort("eine Seite weiter", "Vorschau") == "taste right" and S.sofort("vorige Seite", "Vorschau") == "taste left" and not S.sofort("nächste Seite", "Google Chrome")
s, cua, m, aus, _ = baue([], "klick 1\ntaste cmd+c\nklick 2\ntaste cmd+v\nfertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "Archiv", 100, 140, 300, 20)]
s.befehl("kopier a dorthin"); assert ["cmd", "v"] not in tasten(cua) and "Nichts eingefügt" in txt(m.anfragen[1][-1]), (cua.taten, txt(m.anfragen[1][-1]))
s, cua, m, aus, _ = baue([], "klick 1\ntaste cmd+d\ntaste return\nfertig", "fertig"); als_app(s, "Finder"); alt = s.c; cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20)]
spaet = []
def c(w, alt=alt, cua=cua, **k):
    if w == "get_window_state" and ["cmd", "d"] in tasten(cua): spaet.append(1); len(spaet) == 3 and cua.elemente.append(el(2, "AXCell", "a Kopie.txt", 100, 140, 300, 20))
    if w == "press_key": assert any(e["label"] == "a Kopie.txt" for e in cua.elemente), "Return vor der Kopie"
    return alt(w, **k)
s.c = c; s.befehl("dupliziere a und benenn die Kopie um"); assert "return" in tasten(cua)
# "kopier ..." im Finder: weder ziehen noch cmd+option+v (beides verschiebt), einmal anhalten
for zeile in ("zieh 1 2", "taste cmd+option+v"):
    s, cua, m, aus, _ = baue([], f"{zeile}\nfertig", "fertig"); als_app(s, "Finder"); cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "Archiv", 100, 140, 300, 20)]
    s.befehl("kopier a in den Ordner Archiv"); assert not drags(cua) and not tasten(cua) and "verschiebt" in txt(m.anfragen[1][-1]), (zeile, cua.taten)
# Browser: ein Fensterchen ohne Titel (Vorschlaege, Zoom) verdeckt die Seite nicht; neuer Ordner verlangt: nicht vorher auf einen alten ziehen
s, cua, m, aus, _ = baue(["Eins"]); als_app(s, "Google Chrome"); alt = s.c
def c(w, alt=alt, **k):
    r = alt(w, **k)
    if w == "list_windows": r["structuredContent"]["windows"].append(dict(r["structuredContent"]["windows"][0], window_id=11, title="", z_index=5, bounds=dict(x=100, y=50, width=800, height=300)))
    return r
s.c = c; assert s.fenster()["window_id"] == 9
s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "fertig"); als_app(s, "Finder"); cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "Archiv", 100, 140, 300, 20)]
s.befehl("leg einen neuen Ordner Kunde an und verschieb a hinein"); assert not drags(cua) and "neue Ordner fehlt" in txt(m.anfragen[1][-1]), cua.taten
# Teil B: alle offenen Programme (nicht nur acht), ein Browser im Hintergrund mit seinen Tabs (Fenster nur einmal gelesen)
s, cua, m, aus, _ = baue(NAMEN, "fertig"); alt = s.c; reiter = []
def c(w, alt=alt, **k):
    if w == "list_windows" and "pid" not in k: return {"structuredContent": {"windows": [dict(pid=100 + i, window_id=200 + i, app_name=n, title="x", layer=0, bounds=dict(width=800, height=600)) for i, n in enumerate(["Google Chrome", *(f"Programm{j:02}" for j in range(11))])]}}
    if w == "get_window_state" and k["pid"] == 100:
        reiter.append(1); return {"structuredContent": {"elements": [el(1, "AXRadioButton", "Preisblatt", 1, 1, subrole="AXTabButton"), el(2, "AXRadioButton", "Ja", 1, 1), el(3, "AXRadioButton", "Impfportal", 1, 1, subrole="AXTabButton")]}}
    return alt(w, **k)
s.c = c; s.blick(); v = s.blick()
assert "Google Chrome (offene Tabs: Preisblatt, Impfportal), Programm00" in v.kopf and "Programm10" in v.kopf and reiter == [1], (v.kopf, reiter)
# nach "app" in derselben Antwort: eine Nummer aus der alten Liste ist kein Fehlschlag, die Antwort endet dort
S.app_pfad, app_pfad_alt = lambda n: "/Applications/Rechner.app", S.app_pfad
s, cua, m, aus, _ = baue(NAMEN, "app Rechner\nklick 77\nklick 8\nfertig", "fertig"); alt = s.c
s.c = lambda w, alt=alt, **k: {"structuredContent": {"pid": 7}} if w == "launch_app" else alt(w, **k)
s.befehl("oeffne den Rechner und klick dort auf Kalender"); S.app_pfad = app_pfad_alt
assert not klicks(cua) and "neue Liste" in txt(m.anfragen[1][-1]) and "Fehlgeschlagen" not in txt(m.anfragen[1][-1]), (cua.taten, txt(m.anfragen[1][-1]))
# Wertfrage zu einem zugeklappten Eintrag: einmal oeffnen lassen statt "steht hier nicht"
for satz, antwort, oeffnen in (("In welcher Box sitzt Minka?", "sag Das steht hier nicht.", True), ("Wann wird Minka abgeholt?", "sag Um 11 Uhr.", False), ("Wer ist Minka?", "sag Eine Katze.", False)):
    s, cua, m, aus, _ = baue([], antwort + "\nfertig", "fertig", "fertig"); cua.elemente += [el(1, "AXCell", "Minka - Katze", 100, 110), el(2, "AXCell", "Fips - Hund", 100, 140)]
    s.befehl(satz); assert any("stehen im Eintrag" in txt(x[-1]) for x in m.anfragen) is oeffnen, (satz, antwort)
# Taste ohne jede Wirkung: kein "das ist normal"; nach cmd+s weiter wie bisher
for taste, leer in (("cmd+p", True), ("cmd+s", False), ("cmd+plus", False), ("cmd+b", False)):
    s, cua, m, aus, _ = baue(NAMEN, f"taste {taste}\nfertig", "fertig", "fertig"); s.befehl("druck das aus")
    assert ("nichts bewirkt" in txt(m.anfragen[1][-1])) is leer, (taste, txt(m.anfragen[1][-1]))
# Quelle ist nicht Empfaenger; ein Nachrichtenfeld ohne An/Betreff ist ein Chat
def chat(*namen): v = S.Ansicht(); v.w = {"title": "Fruehschicht"}; v.el = {i: dict(role="AXCell", name=n) for i, n in enumerate(namen)}; return v
assert S.anderes_gespraech("schreib Arno das", chat("Arno", "Mira")) and not S.anderes_gespraech("schreib rein was von Mira kam", chat("Arno", "Mira")) and not S.anderes_gespraech("Mira hat die Box geschrieben, trag sie ein", chat("Arno", "Mira"))
assert S.chatartig(chat()) is False and S.anderes_gespraech("schreib Mira was von Arno kam", chat("Arno", "Mira"))[1] == "Mira"
s, cua, m, aus, _ = baue(NAMEN, "tippe 2 Viele Grüße\\n[Name]\nfertig", "fertig"); s.befehl("gruess schoen")
assert [k["text"] for w, k in cua.taten if w == "type_text"] == ["Viele Grüße"], cua.taten
# Erfundene Angaben (Mustermann, [Ihr Name]) werden nicht getippt; stehen sie im Befehl oder im Gelesenen, schon
for satz, text, geht in (("trag meine Anfrage ein", "Gruss Max Mustermann", False), ("trag meine Anfrage ein", "Guten Tag [Name], danke", False), ("schreib Mustermann ins Feld", "Mustermann", True)):
    s, cua, m, aus, _ = baue(NAMEN, f"tippe 2 {text}\nfertig", "fertig", "fertig"); s.befehl(satz)
    assert any(w == "type_text" for w, _ in cua.taten) is geht, (satz, text, cua.taten)
# 41) Nachpruefung (28.12.2026)
# "eine Seite zurueck" blaettert in der Vorschau, in Chrome bleibt es zurueck; beim Dauerzuhoeren blaettert nichts ohne Filter
assert S.sofort("Eine Seite zurück", "Vorschau") == "taste left" and S.sofort("eine Seite zurück", "Google Chrome") == "taste cmd+[" and not S.sofort("eine Seite zurück", "Vorschau", True) and S.sofort("eine Seite zurück", "Google Chrome", True) == "taste cmd+["
# bloss "zurueck" nimmt nichts zurueck
for satz in ("zurück", "bitte zurück", "mach zurück"):
    s, cua, m = finder("zieh 1 2\nfertig", "fertig", "fertig", "fertig"); s.befehl("leg a in b"); s.befehl(satz); assert ["cmd", "z"] not in tasten(cua), (satz, cua.taten)
# der Genannte ist Gegenueber: der Schutz vor dem falschen Gespraech bleibt an
for satz in ("schreib in den Chat von Mira dass ich später komme", "schreib Mira hat geklappt", "antworte im Gespräch von Mira mit ja", "Mira hat gefragt, antworte ihr mit ja"):
    assert S.anderes_gespraech(satz, chat("Arno", "Mira")), satz
# markiere nur ganze Woerter
assert S.stelle_im_text("kein Termin. ein Test", "ein") == 13 and S.stelle_im_text("Kein Termin", "ein") == -1 and S.stelle_im_text("Ein Tag", "ein") == 0 and S.stelle_im_text("x (neu) y", "(neu)") == 2
s, cua, m, aus, _ = baue([], "markiere Haus\ntaste cmd+b\nfertig", "fertig"); als_app(s, "TextEdit"); s.markiere = lambda pid, text: False
s.befehl("mach Haus fett"); assert not tasten(cua) and "nicht markieren" in txt(m.anfragen[1][-1]), cua.taten
# neuer Ordner / Kopieren: nur, wenn der Satz das wirklich verlangt
assert S.NEUWUNSCH.search("leg einen neuen Ordner Kunde an") and not S.NEUWUNSCH.search("verschieb a in den neuen Ordner")
assert S.ABSCHREIBEN.search("kopier a in den Ordner Archiv") and not S.ABSCHREIBEN.search("verschieb die Kopiervorlage in den Ordner Archiv") and not S.ABSCHREIBEN.search("kopier den Link und verschieb a in b")
assert S.ARTWUNSCH.search("verschieb alle Textdateien") and not S.ARTWUNSCH.search("verschieb alles")
# Menueleiste statt Taste: nach Zeitueberschreitung oder halb getan wird nichts noch einmal gesendet; fehlt der Menuepunkt, kommt die Taste
for code, gelingen, menues, taste_ in (("timeout", 0, 1, 0), ("menu_not_found", 0, 1, 1), ("menu_not_found", 2, 3, 0)):
    s, cua, m, aus, _ = baue(["Eins"], "taste cmd+plus 3\nfertig", "fertig", "fertig"); als_app(s, "Vorschau"); alt = s.c; mal = []
    def c(w, alt=alt, code=code, gelingen=gelingen, **k):
        if w == "invoke_menu":
            mal.append(1)
            if len(mal) > gelingen: return {"isError": True, "structuredContent": {"code": code}}
        return alt(w, **k)
    s.c = c; s.befehl("x"); assert len(mal) == menues and bool(tasten(cua)) == bool(taste_), (code, gelingen, mal, tasten(cua))
# Finder-Rechtsklick "nicht angekommen": nur ein offenes Kontextmenue belegt ihn, die geschlossene Menueleiste nicht
for offen in (False, True):
    s, cua, m, aus, _ = baue(["a.txt"], "rechts 1\nfertig", "fertig", "fertig"); als_app(s, "Finder"); alt = s.c
    cua.elemente += [el(20, "AXMenuBar", "Leiste", 0, 0), dict(el(21, "AXMenuItem", "Über", 0, 0), parent_index=20)]
    def c(w, alt=alt, cua=cua, offen=offen, **k):
        if w == "click" and k.get("button") == "right":
            if offen: cua.elemente.append(el(22, "AXMenuItem", "Komprimieren", 200, 200))
            return {"isError": True, "structuredContent": {"code": "tool_invocation_failed"}}
        return alt(w, **k)
    s.c = c; s.befehl("x"); assert any("Fehlgeschlagen" in txt(q[-1]) for q in m.anfragen) is not offen, (offen, txt(m.anfragen[1][-1]))
# cmd+d ohne erscheinende Kopie: kein Return, das Original bliebe sonst nicht, was es ist
s, cua, m, aus, _ = baue([], "klick 1\ntaste cmd+d\ntaste return\nschreib b\nfertig", "fertig", "fertig"); als_app(s, "Finder"); cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20)]
s.befehl("dupliziere a und benenn die Kopie um"); assert "return" not in tasten(cua) and not any(w == "type_text" for w, _ in cua.taten) and "keine Kopie" in txt(m.anfragen[1][-1]), cua.taten
# weggerollte Ueberschrift anklicken heisst hinrollen; weit weggerollte Web-Elemente ohne Lage stehen in der Liste
s, cua, m, aus, _ = baue([], "klick 1\nfertig", "fertig"); weg = []; s.hinrollen = lambda pid, name: weg.append(name) or True
cua.elemente.append(dict(el(1, "AXHeading", "Preise", 100, 900, 200, 1), in_web_content=True)); s.befehl("spring zu den Preisen"); assert weg == ["Preise"] and not klicks(cua), (weg, cua.taten)
s, cua, m, aus, _ = baue(NAMEN); cua.elemente.append(dict(el(20, "AXLink", "Impressum", 0, 0), frame=None, in_web_content=True)); assert any(z.endswith('Link "Impressum" [nicht im Bild]') for z in s.blick().zeilen.values())
# Seitenleiste heisst so; dorthin, wo das Ziel nicht im Bild ist, wird nicht gezogen
s, cua, m, aus, _ = baue([], "zieh 2 3\nfertig", "fertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(10, "AXOutline", "Seitenleiste", 100, 100, 100, 300), dict(el(1, "AXCell", "Schreibtisch", 100, 110), parent_index=10), el(2, "AXCell", "a.txt", 300, 110), el(3, "AXCell", "Papierkorb", 100, 2000)]
assert s.blick().zeilen[1].startswith('1 Seitenleiste "Schreibtisch"'); s.befehl("x"); assert not drags(cua), cua.taten
# Chat ohne bekannten Programmnamen (Nachrichtenfeld ohne An/Betreff): erst das genannte Gespraech
s, cua, m, aus, _ = baue([], "tippe 2 Hallo\nfertig", "fertig", "fertig"); cua.elemente += [el(1, "AXCell", "Mira", 100, 110), el(2, "AXTextArea", "Nachricht", 300, 400), el(3, "AXHeading", "Arno", 300, 60), el(4, "AXCell", "Arno", 100, 140)]
s.befehl("schreib Mira Hallo"); assert not any(w == "type_text" for w, _ in cua.taten) and "Öffne erst dieses" in txt(m.anfragen[1][-1]), cua.taten
# Wertfrage: auch der satzweise gesprochene erste Satz wartet, bis der Eintrag offen ist
s, cua, m, aus, _ = baue([], "sag Das steht hier nicht. Die Liste zeigt nur den Namen.\nfertig", "fertig", "fertig"); cua.elemente += [el(1, "AXCell", "Minka - Katze", 100, 110), el(2, "AXCell", "Fips - Hund", 100, 140)]
s.befehl("In welcher Box sitzt Minka?"); assert not any("steht hier nicht" in d.get("sag", "") for d in aus), aus
# nach escape wird vor Text oder Taste neu gelesen
s, cua, m, aus, _ = baue(["Feld Name"], "taste escape\nschreib x\nfertig", "fertig", "fertig"); gelesen = []; alt = s.auffrischen
s.auffrischen = lambda v, a: (gelesen.append(list(a.folge)), alt(v, a))[1]; s.befehl("x"); assert any(g[-2:-1] == ["taste escape"] for g in gelesen), gelesen
# nach dem Ziehen zeigt der Finder das Gezogene verspaetet: kurz nachsehen statt einer Modellrunde
s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "fertig"); als_app(s, "Finder"); alt = s.c; nach = []
cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "b", 100, 140, 300, 20)]
def c(w, alt=alt, cua=cua, **k):
    if w == "get_window_state" and drags(cua) and k.get("include_accessibility_tree") is not False:
        nach.append(1); len(nach) == 3 and cua.elemente.pop(1)
    return alt(w, **k)
s.c = c; s.befehl("Verschieb a.txt in den Ordner b"); assert len(m.anfragen) == 1, (len(m.anfragen), len(nach))
# woanders hin ohne Modell nur, wenn der Ordner genau einmal dasteht
s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "fertig", "fertig", "fertig"); als_app(s, "Finder"); alt = s.c
cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "b", 100, 140, 300, 20), el(3, "AXCell", "c", 100, 170, 300, 20), el(4, "AXCell", "c", 100, 200, 300, 20)]
def c(w, alt=alt, cua=cua, **k):
    r = alt(w, **k)
    if w == "drag": cua.elemente[1]["label"] = "weg"
    if w == "hotkey" and k["keys"] == ["cmd", "z"]: cua.elemente[1]["label"] = "a.txt"
    return r
s.c = c; s.befehl("leg a in b"); S.NACHLESEN = .1; s.befehl("nein, in den Ordner c"); S.NACHLESEN = 0; assert len(drags(cua)) == 1, cua.taten
# 42) Vorpruefung Runde 12
# cmd+d ohne Kopie: auch nach einem Klick (dessen Nummer die Kopie nicht sein kann) weder Tippen noch Return noch Menue; erneutes cmd+d geht, ein Ersatz-Eintrag zaehlt als Kopie
def finder2(*antworten):
    s, cua, m, aus, _ = baue([], *antworten); als_app(s, "Finder"); cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "b.txt", 100, 140, 300, 20)]; return s, cua, m
for folge in ("klick 1\ntaste return\nschreib Entwurf\nfertig", "menue Ablage > Umbenennen\nschreib Entwurf\nfertig"):
    s, cua, m = finder2("klick 1\ntaste cmd+d\n" + folge, "fertig"); s.befehl("dupliziere a und nenn die Kopie Entwurf")
    assert "return" not in tasten(cua) and not any(w in ("type_text", "invoke_menu") for w, _ in cua.taten) and "keine Kopie" in txt(m.anfragen[1][-1]), cua.taten
s, cua, m = finder2("klick 1\ntaste cmd+d\ntaste return\nfertig", "taste cmd+d\ntaste return\nfertig"); alt = s.c; dups = []
def c(w, alt=alt, cua=cua, **k):
    if w == "hotkey" and k["keys"] == ["cmd", "d"]:
        dups.append(1)
        if len(dups) == 2: cua.elemente[2] = el(3, "AXCell", "a Kopie.txt", 100, 140, 300, 20)   # ein alter Eintrag faellt dabei aus der Liste
    return alt(w, **k)
s.c = c; s.befehl("dupliziere a und nenn die Kopie Entwurf"); assert len(dups) == 2 and "return" in tasten(cua), cua.taten
# Quelle oder Gegenueber: im Zweifel Gegenueber
offen = lambda t: S.anderes_gespraech(t, chat("Arno", "Mira"))
def arno(t): v = chat("Arno", "Mira"); v.w = {"title": "Arno"}; return S.anderes_gespraech(t, v)
for satz in ("Mira fragt, wann wir kommen. Schreib zurück, um acht", "Mira hat gefragt ob es klappt, sag ja", "schreib in die Gruppe von Mira dass es klappt", "schreib in den Chatverlauf von Mira ja", "schreib im Kanal von Mira ja", "Schreib Mira: bin da"):
    assert arno(satz), satz
for satz in ("schreib rein was von Mira kam", "Mira hat die Box geschrieben, trag sie ein", "schreib rein, Mira hat gefragt"): assert not arno(satz), satz
# Kopieren: verneinte Verben zaehlen nicht; ein neuer Ordner als Ziel wird nicht noch einmal verlangt
for satz in ("Kopier die Datei Angebot ins Archiv, nicht verschieben", "Kopier das ins Archiv, aber verschieb nichts", "Kopier den Bericht in den Ordner, ohne ihn zu verschieben", "nicht verschieben sondern kopieren"): assert S.abschreiben(satz), satz
for satz in ("Zieh die Datei ins Archiv, nicht kopieren", "Leg den Bericht ins Archiv, ohne ihn zu kopieren", "Kopier nichts, leg den Bericht ins Archiv", "Kopier a und verschieb b", "Zieh die Kopiervorlage ins Archiv"): assert not S.abschreiben(satz), satz
for satz in ("Leg einen neuen Ordner X an und verschieb Y rein", "Erstell den neuen Ordner X und verschieb den Bericht dorthin", "Leg mir den neuen Ordner Rechnungen an und pack die Datei rein", "Pack beides in einen neuen Ordner", "Neuer Ordner Projekte, dann Angebot rein"): assert S.NEUWUNSCH.search(satz), satz
for satz in ("Verschieb das zum neuen Ordner", "Leg es in unseren neuen Ordner", "in diesem neuen Ordner", "in den ganz neuen Ordner", "Verschieb den Bericht nach Archiv, keinen neuen Ordner anlegen", "Verschieb den Bericht nach Archiv ohne neuen Ordner", "Leg das in den neuen Ordner an den Anfang"): assert not S.NEUWUNSCH.search(satz), satz
s, cua, m = finder2("zieh 1 2\nfertig", "fertig"); s.befehl("Zieh die Kopiervorlage in den Ordner b"); assert drags(cua), cua.taten
# +shift ueber einen ungenannten Eintrag bei "alle Textdateien" haelt an
s, cua, m, aus, _ = baue([], "klick 3 +shift\nfertig", "fertig"); als_app(s, "Finder"); cua.elemente += [el(i, "AXCell", n, 120, 100 + 40 * i) for i, n in ((1, "a.txt"), (2, "x.pdf"), (3, "b.txt"))]; cua.elemente[1]["selected"] = True
for e in cua.elemente[1:]: e["parent_index"] = 0
s.befehl("markiere alle Textdateien"); assert not klicks(cua) and "nimmt alles dazwischen" in txt(m.anfragen[1][-1]), (cua.taten, txt(m.anfragen[1][-1]))
# nach dem Anhalten "erst oeffnen": in derselben Antwort noch nichts sprechen
s, cua, m, aus, _ = baue([], "sag Das steht hier nicht.\nfertig", "klick 1\nsag Box drei.\nfertig", "fertig"); cua.elemente += [el(1, "AXCell", "Minka - Katze", 100, 110)]
s.befehl("In welcher Box sitzt Minka?"); assert not [d for d in aus if "sag" in d], aus
# Wertfrage: steht die Antwort offen daneben (Einzelheit schon zu sehen), wird nicht angehalten
for antwort, halt in (("Im Raum Alpha.", False), ("Am Nachmittag.", False), ("Eine Stunde.", False), ("Im Raum Beta.", True), ("Das steht hier nicht, nur im Raum Alpha.", True)):
    s, cua, m, aus, _ = baue([], f"sag {antwort}\nfertig", "fertig", "fertig"); cua.elemente += [el(1, "AXCell", "Minka - Katze", 100, 110), dict(element_index=9, role="AXStaticText", value="Termin: Raum Alpha, am Nachmittag, eine Stunde", parent_index=0, frame=dict(x=400, y=110, w=300, h=20))]
    s.befehl("In welchem Raum ist Minka?"); assert any("stehen im Eintrag" in txt(x[-1]) for x in m.anfragen) is halt, (antwort, aus)
# "mach die Seite zurueck" meint nicht das Verschobene
for satz, rueck in (("mach die Seite zurück", False), ("stell die Zeit zurück", False), ("leg die Datei wieder zurück", True), ("bring das Ding zurück", True)):
    s, cua, m = finder("zieh 1 2\nfertig", "fertig", "fertig", "fertig"); s.befehl("leg a in b"); s.befehl(satz); assert (["cmd", "z"] in tasten(cua)) is rueck, (satz, cua.taten)
# nach der selbst gedrueckten Ruecknahme kein zweites cmd+z des Modells
s, cua, m = finder("zieh 1 2\nfertig", "fertig", "taste cmd+z\nfertig", "fertig", "fertig"); s.befehl("leg a in b"); s.befehl("nee, rückgängig, lieber in c"); assert tasten(cua) == [["cmd", "z"]] and any("schon gedrückt" in txt(q[-1]) for q in m.anfragen), (cua.taten, [txt(q[-1])[-200:] for q in m.anfragen])
# kommt die Ruecknahme nicht zur Ruhe, zieht der Code nicht selbst nach alten Koordinaten
s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "fertig", "klick 3\nfertig", "fertig"); als_app(s, "Finder"); alt = s.c; z = []
cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "b", 100, 140, 300, 20), el(3, "AXCell", "c", 100, 170, 300, 20), el(4, "AXCell", "n0", 100, 200, 300, 20)]
def c(w, alt=alt, cua=cua, **k):
    if w == "get_window_state" and z: cua.elemente[4]["label"] = f"n{time.time_ns()}"
    r = alt(w, **k)
    if w == "drag": cua.elemente[1]["label"] = "weg"
    if w == "hotkey" and k["keys"] == ["cmd", "z"]: cua.elemente[1]["label"] = "a.txt"; z.append(1)
    return r
s.c = c; s.befehl("leg a in b"); S.NACHLESEN = .1; s.befehl("nein, in den Ordner c"); S.NACHLESEN = 0; assert z and len(drags(cua)) == 1 and klicks(cua) == ["3"], cua.taten
# Tab-Zeile: ohne Umbruch, Kappung sichtbar, leeres Nachlesen behaelt die Liste und liest nicht bei jedem Blick
s = S.Skydive(True, aus=lambda d: None, cua=Cua([]), strom=Modell())
s.merke_tabs(1, [dict(el(i, "AXRadioButton", f"T\n{i}", 1, 1), subrole="AXTabButton") for i in range(15)]); assert s.tabs[1][1][0] == "T 0" and s.tabs[1][1][-1] == "…" and len(s.tabs[1][1]) == 13
s.tabs[1] = (0, ["x"]); s.merke_tabs(1, []); assert s.tabs[1][1] == ["x"] and s.tabs[1][0] > 0
# Menueweg: scheitert die Wiederholung, ist der erste Schritt vermerkt
s, cua, m, aus, _ = baue(["Eins"], "taste cmd+plus 3\nfertig", "fertig", "fertig"); als_app(s, "Vorschau"); alt = s.c; mal = []
def c(w, alt=alt, **k):
    if w == "invoke_menu":
        mal.append(1)
        if len(mal) > 1: return {"isError": True, "structuredContent": {"code": "timeout"}}
    return alt(w, **k)
s.c = c; s.befehl("x"); assert any(d.get("aktion", "").startswith("taste cmd+plus") for d in aus), aus
# 43) Runde 12: nackte Kuerzelzeile, Menuepunkte
assert S.zerlege("cmd+d") == ("taste", "cmd+d") and S.zerlege("- `cmd+shift+n`") == ("taste", "cmd+shift+n") and S.zerlege("return") == ("taste", "return") and not S.ist_befehl("cmd+s") and not S.ist_befehl("return") and not S.ist_befehl("cmd und s")
s, cua, m, aus, _ = baue(NAMEN, "cmd+a\nfertig", "fertig"); s.befehl("x"); assert tasten(cua) == [["cmd", "a"]], cua.taten
def fehler(n, punkte): return f'invoke_menu: path segment {n} "x" was not found under "Ablage".  Items there: ' + ", ".join(f'"{p}"' for p in punkte) + "\nNext: retry."
assert S.anderer_punkt(["Ablage", "Speichern unter"], fehler(1, ["Neu", "Sichern unter …"])) == ["Ablage", "Sichern unter …"]
assert S.anderer_punkt(["Ablage", "Komprimieren"], fehler(1, ["„Belege“ komprimieren", "Alias erzeugen"])) == ["Ablage", "„Belege“ komprimieren"]
assert S.anderer_punkt(["Ablage", "Duplizieren…"], fehler(1, ["Duplizieren"])) is None
assert S.anderer_punkt(["Ablage", "Löschen"], fehler(1, ["Sofort löschen …"])) is None and S.anderer_punkt(["Ablage", "Neu"], fehler(1, ["Neu …", "Neu"])) is None
for punkt, da, soll in (("Speichern", ["Sichern"], 2), ("Entleeren", ["Papierkorb entleeren"], 1), ("Konto löschen", ["Konto löschen …"], 1)):
    s, cua, m, aus, f = baue(["Eins"], f"menue Ablage > {punkt}\nfertig", "fertig", "fertig", ja=True); alt = s.c; wege = []
    def c(w, alt=alt, da=da, **k):
        if w == "invoke_menu":
            wege.append(k["path"])
            if k["path"][1] not in da: return {"isError": True, "structuredContent": {"refusal": {"code": "menu_path_unavailable", "message": fehler(1, da)}}}
        return alt(w, **k)
    s.c = c; s.befehl("x"); assert len(wege) == soll, (punkt, wege)
lang_menue = fehler(1, [f"Punkt Nummer {i}" for i in range(60)])
s, cua, m, aus, _ = baue(["Eins"], "menue Ablage > Nix\nfertig", "fertig"); alt = s.c
s.c = lambda w, alt=alt, **k: {"isError": True, "structuredContent": {"refusal": {"message": lang_menue}}} if w == "invoke_menu" else alt(w, **k)
s.befehl("x"); assert "Punkt Nummer 59" in txt(m.anfragen[1][-1]), "Punkteliste gekuerzt"
# 44) Ein gescheiterter Zieh-Versuch davor nimmt der Ruecknahme ohne Modell nicht die Grundlage
s, cua, m = finder("zieh 1 2\nfertig", "zieh 1 3\nfertig", "fertig", "fertig"); alt = s.c; mal = []
def c(w, **k):
    if w == "drag" and not mal: mal.append(1); return {"isError": True, "structuredContent": {"code": "tool_invocation_failed"}}
    return alt(w, **k)
s.c = c; s.befehl("leg a in b"); assert s.zurueck and len(mal) == 1, s.zurueck
# cmd+v nach "klick ORDNER" wird auch ueber die Rundengrenze angehalten
s, cua, m, aus, _ = baue([], "klick 1\ntaste cmd+c\nklick 2\nweiter", "taste cmd+v\nfertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "Archiv", 100, 140, 300, 20)]
s.befehl("kopier a dorthin"); assert ["cmd", "v"] not in tasten(cua) and "Nichts eingefügt" in txt(m.anfragen[2][-1]), (cua.taten, txt(m.anfragen[2][-1]))
# andere Programme mit Dokumenten nennen ihr Fenster
s, cua, m, aus, _ = baue(NAMEN); s.prog = (time.time(), [("Rechner", dict(title="Rechner")), ("TextEdit", dict(title="Entwurf-4\nzwei"))])
assert s.programme("Finder") == ["Rechner", "TextEdit (Fenster „Entwurf-4 zwei“)"], s.programme("Finder")
# 45) Auswahlmenue mit anderem Wortlaut; Feld neben einem Textdokument wird vor dem Tippen angeklickt
assert S.passender("Word-Dokument (.docx)", ["RTF-Dokument", "Word 2007-Dokument (.docx)", "Word 97-Dokument (.doc)"]) == "Word 2007-Dokument (.docx)" and S.passender("Word", ["Word 2007", "Word 97"]) is None
for wert, soll, meldung in (("Word-Dokument (.docx)", ["Word-Dokument (.docx)", "Word 2007-Dokument (.docx)"], ""), ("Pages", ["Pages"], "wählbar sind")):
    s, cua, m, aus, _ = baue(["Feld Name"], f"ersetze 1 {wert}\nfertig", "fertig", "fertig"); alt = s.c; gesetzt = []
    cua.elemente[1]["role"] = "AXPopUpButton"
    def c(w, alt=alt, **k):
        if w == "set_value":
            gesetzt.append(k["value"])
            if k["value"] != "Word 2007-Dokument (.docx)": return {"isError": True, "structuredContent": {"code": "tool_invocation_failed"}, "content": [{"type": "text", "text": 'set_value failed: No option. Available: ["RTF-Dokument", "Word 2007-Dokument (.docx)"]'}]}
        return alt(w, **k)
    s.c = c; s.befehl("x"); assert gesetzt == soll and (not meldung or meldung in txt(m.anfragen[1][-1])), (gesetzt, txt(m.anfragen[1][-1]))
for rolle, dialog, klickt in (("AXComboBox", False, True), ("AXTextField", False, True), ("AXTextField", True, False)):
    s, cua, m, aus, _ = baue([], "ersetze 1 24\nfertig", "fertig")
    cua.elemente += [el(1, rolle, "Schriftgröße", 120, 100), el(2, "AXTextArea", "Text", 120, 200, 300, 100)]
    if dialog: cua.elemente.append(el(3, "AXSheet", "Dialog", 100, 50, 500, 300)); cua.elemente[1]["parent_index"] = 3; cua.elemente[2]["parent_index"] = 0
    als_app(s, "TextEdit")
    s.befehl("x"); werkzeuge = [w for w, _ in cua.taten]
    assert (werkzeuge[:3] == ["click", "hotkey", "type_text"]) is klickt and ("set_value" in werkzeuge) is not klickt and tasten(cua).count("return") == (rolle == "AXComboBox"), (rolle, dialog, werkzeuge)
s, cua, m, aus, _ = baue([], "ersetze 1 24\ntaste return\nfertig", "fertig"); cua.elemente += [el(1, "AXComboBox", "Schriftgröße", 120, 100), el(2, "AXTextArea", "Text", 120, 200, 300, 100)]
als_app(s, "TextEdit"); s.befehl("x"); assert tasten(cua).count("return") == 1, cua.taten
# Gegenprobe: in einem Chat-Programm mit Entwurf kein cmd+a und kein eigenes Return (es saehe nach Senden aus und fragte niemanden)
s, cua, m, aus, f = baue([], "ersetze 1 24\nfertig", "fertig"); cua.elemente += [el(1, "AXComboBox", "Suche", 120, 100), el(2, "AXTextArea", "Nachricht", 120, 200, 300, 100)]
als_app(s, "Nachrichten"); s.befehl("x"); assert [w for w, _ in cua.taten] == ["set_value"], cua.taten
# 46) Nach einem Menuepunkt mit "…" keine geratenen Nummern mehr in derselben Antwort
s, cua, m, aus, _ = baue(NAMEN, "menue Ablage > Sichern unter …\ntippe 2 Name\ntaste return\nfertig", "fertig", "fertig"); s.befehl("x")
assert [w for w, _ in cua.taten] == ["invoke_menu"] and "Liste des Dialogs" in txt(m.anfragen[1][-1]), cua.taten
# 47) Auch wenn der Satz den angeklickten Ordner nennt: der Code oeffnet ihn nicht selbst ("..., nicht in Belege"), er haelt an
for satz in ("Kopier a in den Ordner Archiv", "Kopier a in den Ordner Archiv, nicht in Belege"):
    s, cua, m, aus, _ = baue([], "klick 1\ntaste cmd+c\nklick 2\ntaste cmd+v\nfertig", "fertig"); als_app(s, "Finder")
    cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "Belege", 100, 140, 300, 20)]
    s.befehl(satz); assert not any(w == "double_click" for w, _ in cua.taten) and ["cmd", "v"] not in tasten(cua) and "Nichts eingefügt" in txt(m.anfragen[1][-1]), (satz, cua.taten)
# 48) Ins offene Terminal des Nutzers nur, wenn der Satz es will oder man schon dort ist
S.app_pfad, alt_pfad = lambda n: "/Applications/Terminal.app", S.app_pfad
for satz, offen, geht in (("schau im Angebot nach dem Preis", True, False), ("zeig mir das im Terminal", True, True), ("schau im Angebot nach dem Preis", False, True)):
    s, cua, m, aus, _ = baue(NAMEN, "app Terminal\nfertig", "fertig"); s.prog = (time.time(), [("Terminal", dict(title="x"))] if offen else []); alt = s.c
    s.c = lambda w, alt=alt, **k: {"structuredContent": {"pid": 7}} if w == "launch_app" else alt(w, **k)
    s.befehl(satz); assert any(d.get("aktion") == "app Terminal" for d in aus) is geht, (satz, offen, aus)
S.app_pfad = alt_pfad
# 50) Rechtsklick geht ueberall ueber das Element, auch im Finder (der Mausklick auf den Namen meldete im Vordergrund "verdeckt")
for app_, punkt in (("Finder", False), ("TextEdit", False)):
    s, cua, m, aus, _ = baue(["a.txt"], "rechts 1\nfertig", "fertig", "fertig"); als_app(s, app_); s.befehl("x")
    k = next(k for w, k in cua.taten if w == "click"); assert k["button"] == "right" and ("x" in k) is punkt and ("element_token" in k) is not punkt, k
# 51) Nach der Wahl im Auswahlmenue eines Programms wird kurz gewartet, auf Webseiten nicht
for web in (False, True):
    s, cua, m, aus, _ = baue(["Feld A", "Speichern"], "ersetze 1 RTF\nklick 2\nfertig", "fertig"); cua.elemente[1].update(role="AXPopUpButton", in_web_content=web); alt = s.c; zeit = {}
    def c(w, alt=alt, **k): zeit.setdefault(w, time.time()); w == "set_value" and zeit.update(mit=k.get("post_action_wait")); return alt(w, **k)
    s.c = c; S.AUSWAHL_GILT, alt_ = .3, S.AUSWAHL_GILT; s.befehl("x"); S.AUSWAHL_GILT = alt_
    assert zeit["mit"] == ("none" if web else None) and "set_value" not in S.OHNE_BERICHT, (web, zeit)
    assert (zeit["click"] - zeit["set_value"] >= .3) is not web, (web, zeit["click"] - zeit["set_value"])
# 54) Eine Antwort, die sich festlaeuft, wird nach JE_ANTWORT Aktionen angehalten
alt_, S.JE_ANTWORT = S.JE_ANTWORT, 5
s, cua, m, aus, _ = baue(NAMEN, "".join(f"klick {i}\n" for i in (1, 2, 8, 9, 1, 8, 2, 9)) + "fertig", "fertig")
s.befehl("x"); assert len(klicks(cua)) == 5 and "angehalten" in txt(m.anfragen[1][-1]), cua.taten
S.JE_ANTWORT = alt_
# 55) "Unter anderem Namen sichern" haengt nur an einem Sichern-Satz in TextEdit (im Browser drueckte das Modell damit cmd+s statt "Speichern")
for satz, app_, soll in (("sichere das unter dem Namen b", "TextEdit", True), ("speicher das als b", "TextEdit", True), ("such im Dokument nach Quitte", "TextEdit", False), ("trag es ein und speichern", "Google Chrome", False)):
    s, cua, m, aus, _ = baue(NAMEN, "fertig"); als_app(s, app_); s.befehl(satz); assert ("nter anderem Namen" in txt(m.anfragen[0][-1])) is soll, (satz, app_)
# 57) Kopie-Sperre: ein anderes Finder-Fenster zaehlt nicht als Kopie, ersetze und tippe sind mit gesperrt; im selben Fenster mit Kopie geht es
for zeilen, fremd, kopie, geht in (("taste return\nschreib b\ntaste return", True, False, False), ("ersetze 1 b", False, False, False), ("tippe 1 b", False, False, False), ("ersetze 1 b", False, True, True)):
    s, cua, m, aus, _ = baue([], f"taste cmd+d\n{zeilen}\nfertig", "fertig", "fertig"); als_app(s, "Finder"); alt = s.c
    cua.elemente += [el(1, "AXTextField", "a.txt", 100, 110, 300, 20)]
    def c(w, alt=alt, cua=cua, fremd=fremd, kopie=kopie, **k):
        da = ["cmd", "d"] in tasten(cua)
        if w == "get_window_state" and da and kopie and len(cua.elemente) == 2: cua.elemente.append(el(2, "AXCell", "a Kopie.txt", 100, 140, 300, 20))
        if w == "get_window_state" and da and fremd and len(cua.elemente) == 2: cua.elemente.append(el(2, "AXCell", "fremd.txt", 100, 140, 300, 20))
        r = alt(w, **k)
        if w == "list_windows" and da and fremd: r["structuredContent"]["windows"][0].update(window_id=77, title="Anderes")
        return r
    s.c = c; s.befehl("dupliziere a und benenn die Kopie um")
    assert any(w in ("set_value", "type_text") or w == "press_key" for w, _ in cua.taten) is geht, (zeilen, fremd, cua.taten)
# 58) "nicht" nach dem Verb streicht nur am Ende des Teilsatzes
for satz in ("Kopier nicht nur das Angebot, auch die Notiz ins Archiv", "Kopier nicht das Angebot sondern die Notiz", "Verschieb die Datei nicht, kopier sie", "Kopier das, verschieb die Datei bitte nicht."): assert S.abschreiben(satz), satz
for satz in ("Kopier nicht, verschieb die Datei", "Zieh die Datei ins Archiv, nicht kopieren"): assert not S.abschreiben(satz), satz
# 59) "hier", "rein", "trag ... ein" im wiedergegebenen Inhalt schalten den Empfaengerschutz nicht aus; "trag es hier ein" schon
for satz in ("Mira fragt, ob ich morgen hier bin. Schreib zurück, ja", "Mira hat gefragt, ob wir hier essen, sag zu", "Mira fragt, ob ich komme. Schreib zurück: passt, trag ich ein"): assert arno(satz), satz
for satz in ("schreib das hier rein, Mira hat gefragt", "Mira hat die Zahl geschrieben, trag sie ein", "Mira fragt nach der Box, schreib es hier"): assert not arno(satz), satz
# 56) Geratene Nummer nach dem Oeffnen ("tippe 0") ist kein Fehlschlag: keine Sperre, kein Bild, die neue Liste
s, cua, m, aus, _ = baue(NAMEN, "taste cmd+n\ntippe 0 Anna\nfertig", "tippe 2 Anna\nfertig", "fertig"); s.befehl("neue mail an anna")
q = txt(m.anfragen[1][-1]); assert "nicht ausgeführt: Element 0" in q and "Fehlgeschlagen" not in q and "gesperrt" not in q, q
# ---------- Runde 13 ----------
# 60) Ein nacktes "cmd+q" nach einem Textbefehl bleibt Text, nie eine Taste
for text in ("schreib Kurzbefehle:\ncmd+c\ncmd+v\ncmd+q", "schreib Meine Liste:\n- cmd+a\n- delete", "tippe 2 Zum Beenden:\ncmd+q\nSchluss"):
    s, cua, m, aus, f = baue(NAMEN, text + "\nfertig", "fertig"); s.befehl("x")
    assert not tasten(cua) and "cmd+" in "".join(k["text"] for w, k in cua.taten if w == "type_text"), (text, cua.taten)
# 61) ins_feld: kommt der Klick nicht an oder liegt der Fokus im Dokument, kein cmd+a und kein Text; Webfeld und Feld ohne Dokument daneben werden gesetzt
def leiste(fokus=None, noop=False, web=False, dokument=True):
    s, cua, m, aus, _ = baue([], "ersetze 1 24\nfertig", "fertig", "fertig"); cua.elemente += [el(1, "AXComboBox", "Schriftgröße", 120, 100, in_web_content=web)]
    if dokument: cua.elemente.append(el(2, "AXTextArea", "Text", 120, 200, 300, 100))
    als_app(s, "TextEdit"); s.fokus_rolle = lambda pid: fokus; alt = s.c
    s.c = lambda w, **k: {"structuredContent": {"effect": "suspected_noop"}} if w == "click" and noop else alt(w, **k)
    s.befehl("x"); return [w for w, _ in cua.taten], tasten(cua)
assert leiste(noop=True) == ([], []) and leiste(fokus="AXTextArea") == (["click"], []), (leiste(noop=True), leiste(fokus="AXTextArea"))
assert leiste(fokus="AXComboBox")[0] == ["click", "hotkey", "type_text", "press_key"]
assert leiste(web=True)[0] == ["set_value"] and leiste(dokument=False)[0] == ["set_value"]
# 62) Ruecknahme: ein als gescheitert gemeldetes Verschieben, das doch wirkte, laege obenauf -> kein cmd+z ohne Modell
s, cua, m, aus, _ = baue([], "zieh 1 3\nfertig", "zieh 2 3\nfertig", "fertig", "fertig", "fertig"); als_app(s, "Finder"); alt = s.c; z = []
cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "b.txt", 100, 140, 300, 20), el(3, "AXCell", "Ablage", 100, 170, 300, 20)]
def c(w, **k):
    if w == "drag":
        z.append(1); cua.elemente[len(z)]["label"] = f"weg{len(z)}"
        if len(z) == 2: return {"isError": True, "structuredContent": {"code": "timeout"}}
    return alt(w, **k)
s.c = c; s.befehl("leg a und b in die Ablage"); s.befehl("hol es zurück"); assert ["cmd", "z"] not in tasten(cua), (s.zurueck, cua.taten)
# 63) "hol das Angebot zurueck" nach "zieh Notiz auf Angebote": das Ziel ist nicht das Ding
for satz, rueck in (("hol das Angebot zurück", False), ("hol die Notiz zurück", True)):
    s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "fertig", "fertig", "fertig"); als_app(s, "Finder"); alt = s.c
    cua.elemente += [el(1, "AXCell", "Notiz.txt", 100, 110, 300, 20), el(2, "AXCell", "Angebote", 100, 140, 300, 20)]
    def c(w, alt=alt, cua=cua, **k):
        if w == "drag": cua.elemente[1]["label"] = "weg"
        return alt(w, **k)
    s.c = c; s.befehl("leg die Notiz zu den Angeboten"); s.befehl(satz); assert (["cmd", "z"] in tasten(cua)) is rueck, (satz, cua.taten)
# 64) Kopie-Sperre: nach erschienener Kopie haelt ein Ordnerwechsel nichts mehr auf; nur im Finder; "schreib duplizieren" ist keine Ausnahme
for folge, app2, geht in (("weiter", "", True), ("app Probe\nschreib x", "Probe", True), ("schreib duplizieren", "", False)):
    s, cua, m, aus, _ = baue([], f"taste cmd+d\n{folge}", "taste cmd+shift+n\nfertig", "fertig", "fertig"); alt = s.c; wo = {"titel": "A", "app": "Finder"}
    cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20)]
    def c(w, alt=alt, cua=cua, wo=wo, app2=app2, **k):
        r = alt(w, **k)
        if w == "list_windows": r["structuredContent"]["windows"][0].update(app_name=wo["app"], title=wo["titel"])
        if w == "hotkey" and k["keys"] == ["cmd", "d"] and folge == "weiter": cua.elemente.append(el(2, "AXCell", "a Kopie.txt", 100, 140, 300, 20))
        if w == "launch_app": wo.update(app=app2); return {"structuredContent": {"pid": 7}}
        return r
    s.c = c; S.app_pfad, ap = lambda n: "/Applications/x.app", S.app_pfad
    if folge == "weiter":
        def c2(w, c=c, wo=wo, **k):
            if w == "hotkey" and k["keys"] == ["cmd", "shift", "n"]: pass
            return c(w, **k)
        alt_s = s.strom
        def strom(n, *a, alt_s=alt_s, wo=wo, **k):
            if len(m.anfragen) == 1: wo["titel"] = "B"   # der Nutzer / das Modell ist jetzt in einem anderen Ordner
            return alt_s(n, *a, **k)
        s.strom = strom
    s.befehl("dupliziere a und leg hier einen neuen Ordner an"); S.app_pfad = ap
    tat = ["cmd", "shift", "n"] in tasten(cua) if folge == "weiter" else any(w == "type_text" for w, _ in cua.taten)
    assert tat is geht, (folge, cua.taten, [txt(x[-1])[-150:] for x in m.anfragen])
# 65) Menuepunkt berichtigt zu einem mit "…": danach keine Nummern mehr; dialog_kommt gilt fuer zieh und klick, naechste Runde wieder nicht
s, cua, m, aus, _ = baue(NAMEN, "menue Ablage > Speichern unter\ntippe 2 Name\nfertig", "fertig", "fertig"); alt = s.c
def c(w, **k):
    if w == "invoke_menu" and k["path"][1] == "Speichern unter": return {"isError": True, "structuredContent": {"code": "tool_invocation_failed"}, "content": [{"type": "text", "text": 'invoke_menu: path segment 1 "Speichern unter" was not found.  Items there: "Sichern unter …", "Schließen"\nNext.'}]}
    return alt(w, **k)
s.c = c; s.befehl("x"); assert [w for w, _ in cua.taten] == ["invoke_menu"] and "Liste des Dialogs" in txt(m.anfragen[1][-1]), cua.taten
for befehl in ("klick 1", "zieh 1 2", "doppel 1"):
    s, cua, m, aus, _ = baue(NAMEN, f"menue Ablage > Öffnen …\n{befehl}\nfertig", "klick 1\nfertig", "fertig"); s.befehl("x")
    assert [w for w, _ in cua.taten] == ["invoke_menu", "click"], (befehl, cua.taten)
# 66) Ins Terminal: Wortgrenzen; auch "fenster" nicht; wer schon dort ist, darf
for satz, will in (("starte den Server", False), ("Wie war der Test heute", False), ("Führ mich durch die Bilder aus dem Urlaub", False), ("Leg den Ordner Build an", False), ("installier das", True), ("leg ein Shellskript an", True),
                   ("lies die Installationsanleitung", False), ("öffne das Manuskript", False), ("schau im Angebot nach dem Preis", False)):
    assert bool(S.TERMINALWUNSCH.search(satz)) is will, satz
for satz, app_, geht in (("zeig mir das Angebot", "iTerm2", False), ("wechsle ins Terminal", "iTerm2", True), ("zeig mir das", "Vorschau", True)):
    s, cua, m, aus, _ = baue(NAMEN, "fenster 9\nfertig", "fertig"); alt = s.c
    def c(w, alt=alt, app_=app_, **k):
        r = alt(w, **k)
        if w == "list_windows" and k.get("on_screen_only") is False: r["structuredContent"]["windows"][0]["app_name"] = app_
        return r
    s.c = c; s.befehl(satz); assert any(d.get("aktion", "").startswith("fenster") for d in aus) is geht, (satz, aus)
# schon im Terminal (start_app): app Terminal geht
s, cua, m, aus, _ = baue(NAMEN, "app Terminal\nfertig", "fertig"); als_app(s, "Terminal"); s.prog = (time.time(), [("Terminal", dict(title="x"))]); alt = s.c
S.app_pfad, ap = lambda n: "/Applications/Terminal.app", S.app_pfad
s.c = lambda w, alt=alt, **k: {"structuredContent": {"pid": 7}} if w == "launch_app" else alt(w, **k)
s.befehl("zeig mir das Angebot"); assert any(d.get("aktion") == "app Terminal" for d in aus), aus; S.app_pfad = ap
# 67) Auswahlwahl: ganze Woerter; ein Wert ohne Wortzeichen berichtigt nichts
assert S.passender("8", ["18", "24"]) is None and S.passender("1", ["Seite 10"]) is None and S.passender("(…)", ["Alpha"]) is None and S.passender("24", ["18", "24 pt"]) == "24 pt"
# 68) Auch Textbefehle werden nach JE_ANTWORT angehalten
alt_, S.JE_ANTWORT = S.JE_ANTWORT, 5
s, cua, m, aus, _ = baue(NAMEN, "".join(f"schreib zeile{i}\n" for i in range(12)) + "fertig", "fertig"); s.befehl("x")
assert len([1 for w, _ in cua.taten if w == "type_text"]) == 5 and "angehalten" in txt(m.anfragen[1][-1]), cua.taten; S.JE_ANTWORT = alt_
# 69) Wertfrage: eine andere Listenzeile belegt nichts; nur eines von zwei Dingwoertern sichtbar -> anhalten
for extra, antwort, halt in ((el(2, "AXCell", "Rex - Hund, Box Alpha", 100, 140), "Sie sitzt in Box Alpha.", True),
                             (dict(element_index=9, role="AXStaticText", value="Box Alpha", parent_index=0, frame=dict(x=400, y=110, w=300, h=20)), "Sie sitzt im Haus Alpha.", True),
                             (dict(element_index=9, role="AXStaticText", value="Box Alpha", parent_index=0, frame=dict(x=400, y=110, w=300, h=20)), "Sie sitzt in Box Alpha.", False)):
    s, cua, m, aus, _ = baue([], f"sag {antwort}\nfertig", "fertig", "fertig"); cua.elemente += [el(1, "AXCell", "Minka - Katze", 100, 110), extra]
    s.befehl("In welcher Box sitzt Minka?"); assert any("stehen im Eintrag" in txt(x[-1]) for x in m.anfragen) is halt, (extra, aus)
# 70) "return schon gedrueckt" gilt nur unmittelbar nach dem Auswahlfeld
s, cua, m, aus, _ = baue([], "ersetze 1 24\ntaste tab\ntaste return\nfertig", "fertig"); cua.elemente += [el(1, "AXComboBox", "Schriftgröße", 120, 100), el(2, "AXTextArea", "Text", 120, 200, 300, 100)]
als_app(s, "TextEdit"); s.befehl("x"); assert tasten(cua).count("return") == 2, cua.taten

# 71) Schreibschutz: was darf an die Stelle von was; wohin soll das Neue
alt_t = "Liebe Frau Beispiel,\nder Termin ist am Montag um zehn Uhr.\nViele Grüße\nTestbüro"
for satz, neu, darf in (
    ("schreib unten eine Antwort dass es klappt", "Das klappt.", False), ("häng an: bis bald", "bis bald", False), ("fass das zusammen", "Termin Montag.", False),
    ("schreib dazu dass wir nichts ändern", "Wir ändern nichts.", False), ("antworte ohne etwas zu löschen", "Ja.", False), ("schreib folgenden Text: bitte alles löschen", "bitte alles löschen", False),
    ("schreib eine neue erste Zeile", "Einkauf", False), ("schreib unten um 18 Uhr Treffen", "Treffen 18 Uhr", False), ("lösch nichts, schreib nur ja", "ja", False),
    ("ersetz Montag durch Dienstag", "Dienstag", False), ("ersetz Montag durch Dienstag", alt_t.replace("Montag", "Dienstag"), True), ("lösch die zweite Zeile", alt_t.replace("der Termin ist am Montag um zehn Uhr.\n", ""), True),
    ("lösch alles bis auf die Anrede", "Liebe Frau Beispiel,", True), ("ersetz den ganzen Text durch Hallo", "Hallo", True), ("lösch alles und schreib Hallo", "Hallo", True),
    ("schreib das neu", "Kurz: Montag.", True), ("mach den Text förmlicher", "Sehr geehrte Damen und Herren.", True), ("übersetz das ins Englische", "See you Monday.", True),
    ("schreib alles Gute zum Geburtstag", "Alles Gute!", False), ("schreib unten dass alle kommen", "Alle kommen.", False), ("lösch den ganzen letzten Satz", "x", False), ("lösch den ganzen Absatz", "x", False),
    ("korrigier die Rechtschreibung", alt_t.replace("Uhr", "Uhr!"), True), ("unten anhängen", alt_t + "\nPS: ja", True), ("lösch den ganzen Text", "", True), ("lösch den letzten Absatz", "Liebe Frau Beispiel,", True)):
    assert S.darf_ersetzen(alt_t, neu, satz) is darf, (satz, neu)
assert S.darf_ersetzen("Name:\nOrt:", "Name: Erika\nOrt:", "trag Erika ein") and S.darf_ersetzen("Birne\nApfel", "Apfel\nBirne", "sortier die Liste") and S.darf_ersetzen("a b", "b a", "dreh das") and not S.darf_ersetzen("a b", "b a", "antworte unten") and not S.darf_ersetzen("a b c", "a c", "schreib d")
assert S.darf_ersetzen("", "x", "antworte") and S.darf_ersetzen("  \n", "x", "antworte")
for satz, wo in (("Schreib unten eine Antwort dass wir kommen", "ende"), ("Häng unten an: Viele Grüße", "ende"), ("Häng an: bis bald", "ende"), ("schreib darunter Danke", "ende"), ("Antworte, dass es passt", "ende"),
                 ("Schreib ganz oben eine neue erste Zeile", "anfang"), ("setz oben das Datum", "anfang"),
                 ("Schreib unter die zweite Zeile Milch", None), ("Trag unten bei Name Erika ein", None), ("Lösch die erste Zeile", None), ("Ersetz unten Montag durch Dienstag", None),
                 ("Schreib folgenden Text: unten ist die Liste", None), ("Schreib, dass er oben wohnt", None)):
    assert S.stelle_im_dokument(satz) == wo, (satz, S.stelle_im_dokument(satz))
# Kopie da, dann in derselben Antwort in einen anderen Ordner: dort haelt die Sperre nichts auf
s, cua, m, aus, _ = baue([], "taste cmd+d\noeffne 1\ntaste cmd+shift+n\nfertig", "fertig", "fertig"); alt = s.c; wo = {"titel": "A"}
cua.elemente += [el(1, "AXCell", "b", 100, 110, 300, 20)]
def c(w, alt=alt, cua=cua, wo=wo, **k):
    r = alt(w, **k)
    if w == "list_windows": r["structuredContent"]["windows"][0].update(app_name="Finder", title=wo["titel"])
    if w == "hotkey" and k["keys"] == ["cmd", "d"]: cua.elemente.append(el(2, "AXCell", "b Kopie", 100, 140, 300, 20))
    if w in ("click", "double_click") or w == "invoke_menu": wo["titel"] = "b"
    return r
s.c = c; s.befehl("dupliziere b, öffne b und leg dort einen neuen Ordner an"); assert ["cmd", "shift", "n"] in tasten(cua), (cua.taten, [txt(x[-1])[-200:] for x in m.anfragen])
# genannte Woerter duerfen weg, Komparative meinen Umschreiben, Stellenangaben positionieren nicht blind
assert S.darf_ersetzen("Treffen Montag um zehn", "Treffen Dienstag um zehn", "setz Dienstag, wo Montag steht") and not S.darf_ersetzen("Treffen Montag um zehn", "Treffen um zehn", "schreib hinter Montag Dienstag")
assert S.darf_ersetzen("Komm sofort her.", "Magst du herkommen?", "formulier das höflicher")
assert not S.darf_ersetzen("Treffen Montag um zehn", "Montag passt.", "antworte, Montag passt")
for satz in ("ergänz die erste Zeile um Berlin", "Häng an den ersten Punkt ein heute an", "schreib oben in die erste Zeile Berlin"): assert S.stelle_im_dokument(satz) is None, satz
assert S.PLATZHALTER.fullmatch("____") and S.PLATZHALTER.fullmatch("[Datum]") and not S.PLATZHALTER.fullmatch("Montag")
# 72) Ablauf am Dokument
def doc(satz, *antworten, app="TextEdit", wert="Hallo Testbüro\nbis Montag", rolle="AXTextArea", markiert=True, **k):
    s, cua, m, aus, _ = baue([], *antworten, "fertig", "fertig"); cua.elemente += [el(1, rolle, "Text", 120, 100, 300, 200, value=wert, **k)]
    als_app(s, app); s.markiere = lambda pid, t: markiert; s.befehl(satz)
    return [(w, k.get("keys") or k.get("key") or k.get("text") or k.get("value")) for w, k in cua.taten], s, cua, m
# ersetze mit nur dem Neuen: nie set_value; ohne eigenes Schreiben als Einfuegen am Ende
t, s, cua, m = doc("schreib unten dass es passt", "ersetze 1 Es passt.\nfertig")
assert t == [("hotkey", ["cmd", "down"]), ("type_text", "\nEs passt.")], t
t, *_ = doc("fass das zusammen", "ersetze 1 Kurz: Montag.\nfertig"); assert t == [("hotkey", ["cmd", "down"]), ("type_text", "\nKurz: Montag.")], t
# nach eigenem Schreiben ist ersetze mit nur dem Neuen abgewiesen
t, s, cua, m = doc("schreib unten Ja", "schreib Ja\nersetze 1 Ja\nfertig"); assert not [x for x in t if x[0] == "set_value"] and "Vorhandenes verloren" in txt(m.anfragen[1][-1]), t
# ersetze, das das halbe Dokument wiederholt, wird nie angehaengt; markierter Platzhalter und genanntes Wort werden ueberschrieben
t, s, cua, m = doc("fass das zusammen", "ersetze 1 Hallo Testbüro\nbis Dienstag\nfertig"); assert not t and "markiere ALT" in txt(m.anfragen[1][-1]), t
for satz, stelle in (("trag das Datum ein", "____"), ("setz Freitag, wo Montag steht", "Montag")):
    t, *_ = doc(satz, f"markiere {stelle}\nschreib X\nfertig"); assert t == [("type_text", "X")], (satz, t)
# Positionierung: unten -> cmd+down vor jedem schreib, der Umbruch nur beim ersten; oben -> Umbruch davor
t, *_ = doc("häng unten an: Gruß", "schreib Gruß\nschreib Zwei\nfertig"); assert t == [("hotkey", ["cmd", "down"]), ("type_text", "\nGruß"), ("hotkey", ["cmd", "down"]), ("type_text", "Zwei")], t
t, *_ = doc("schreib ganz oben Liste", "schreib Liste\nfertig"); assert t == [("hotkey", ["cmd", "up"]), ("type_text", "\n"), ("press_key", "left"), ("type_text", "Liste")], t
t, *_ = doc("schreib unten Gruß", "tippe 1 Gruß\nfertig", wert="x\n"); assert t == [("hotkey", ["cmd", "down"]), ("type_text", "Gruß")], t
# markiert, um dahinter zu schreiben: die Markierung wird aufgehoben, nicht ueberschrieben
t, *_ = doc("schreib dahinter Gruß", "markiere bis Montag\nschreib Gruß\nfertig"); assert ("press_key", "right") in t and t.index(("press_key", "right")) < t.index(("type_text", "\nGruß")), t
t, *_ = doc("schreib ein PS", "markiere bis Montag\ntippe 1 PS\nfertig"); assert t == [("press_key", "right"), ("type_text", "PS")], t
# verlangtes Ersetzen: die Markierung bleibt und wird ueberschrieben, auch mit ersetze N
for folge in ("schreib Dienstag", "tippe 1 Dienstag", "ersetze 1 Dienstag"):
    t, *_ = doc("ersetz Montag durch Dienstag", f"markiere Montag\n{folge}\nfertig"); assert t == [("type_text", "Dienstag")], (folge, t)
# cmd+a und dann schreiben/einfuegen/loeschen
t, *_ = doc("schreib unten Gruß", "taste cmd+a\nschreib Gruß\nfertig"); assert t[:2] == [("hotkey", ["cmd", "a"]), ("press_key", "right")], t
t, s, cua, m = doc("schreib Gruß dazu", "taste cmd+a\ntaste delete\nschreib Gruß\nfertig"); assert ("press_key", "delete") not in t and "nichts gelöscht" in txt(m.anfragen[1][-1]), t
for satz, folge in (("lösch den ganzen Text", "taste delete"), ("schreib alles neu: Hallo", "schreib Hallo"), ("ersetz den ganzen Text durch Hallo", "schreib Hallo")):
    t, *_ = doc(satz, f"taste cmd+a\n{folge}\nfertig"); assert ("press_key", "right") not in t and len(t) == 2, (satz, t)
# Klick hebt die Markierung auf; Kopieren laesst sie
t, *_ = doc("x", "taste cmd+a\nklick 1\nschreib y\nfertig"); assert ("press_key", "right") not in t, t
t, *_ = doc("schreib ein y dazu", "taste cmd+a\ntaste cmd+b\nschreib y\nfertig"); assert ("press_key", "right") in t, t
# Gegenbeispiele: leeres Dokument, Chat, Webfeld in einem Programm, Suchfeld, Formularfeld
t, *_ = doc("schreib unten Hallo", "ersetze 1 Hallo\nfertig", wert=""); assert t == [("set_value", "Hallo")], t
for app_ in ("Nachrichten", "Probe", "Numbers", "Microsoft Excel"):
    t, *_ = doc("schreib unten Hallo", "ersetze 1 Hallo\nfertig", app=app_); assert t == [("set_value", "Hallo")], (app_, t)
t, *_ = doc("such Quitte", "taste cmd+f\nschreib Quitte\nfertig"); assert ("hotkey", ["cmd", "down"]) not in t and ("press_key", "right") not in t, t
t, *_ = doc("trag Ort ein", "ersetze 1 Musterstadt\nfertig", rolle="AXTextField", wert="alt"); assert t == [("set_value", "Musterstadt")], t
# die Nummer des Textfelds wechselt mit seinem Inhalt (Name = Inhalt): das Original bleibt trotzdem bekannt
s, cua, m, aus, _ = baue([], "schreib Grus\nweiter", "ersetze 2 Hallo\\nGruß\nfertig", "fertig", "fertig"); cua.elemente += [el(1, "AXTextArea", "Hallo", 120, 100, 300, 200, value="Hallo")]
als_app(s, "TextEdit"); alt = s.c
def c(w, alt=alt, cua=cua, **k):
    if w == "type_text": cua.elemente[1].update(value="Hallo\nGrus", label="Hallo Grus")
    return alt(w, **k)
s.c = c; s.befehl("schreib Gruß dazu"); assert ("set_value", "Hallo\nGruß") in [(w, k.get("value")) for w, k in cua.taten], (cua.taten, [txt(x[-1])[-300:] for x in m.anfragen])
# eigenes Geschriebenes zaehlt nicht zum Original: ein berichtigendes ersetze danach ist erlaubt
s, cua, m, aus, _ = baue([], "schreib Grus\nersetze 1 Hallo\\nGruß\nfertig", "fertig", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 100, 300, 200, value="Hallo")]
als_app(s, "TextEdit"); alt = s.c
def c(w, alt=alt, cua=cua, **k):
    if w == "type_text": cua.elemente[1]["value"] = "Hallo\nGrus"
    return alt(w, **k)
s.c = c; s.befehl("schreib Gruß dazu"); assert ("set_value", "Hallo\nGruß") in [(w, k.get("value")) for w, k in cua.taten], cua.taten
# Klappfenster (Name beim Sichern) und Fokus in einem anderen Feld: kein Schutz, cmd+a ersetzt den Namen wie gewollt
for extra, fokus in (([el(5, "AXPopover", "", 100, 60)], None), ([], "AXTextField")):
    s, cua, m, aus, _ = baue([], "taste cmd+a\nschreib Neu\nfertig", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 100, 300, 200, value="Alt"), *extra]
    als_app(s, "TextEdit"); s.fokus_rolle = lambda pid, f=fokus: f; s.befehl("sichere das unter Neu"); assert ("press_key", "right") not in [(w, k.get("key")) for w, k in cua.taten], cua.taten
# was Jarvis selbst eben schrieb, darf ein "nein" wieder ersetzen
s, cua, m, aus, _ = baue([], "schreib Freitag passt uns sehr gut\nfertig", "fertig", "ersetze 1 Mittwoch\nfertig", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 100, 300, 200, value="")]
als_app(s, "TextEdit"); s.befehl("schreib Freitag passt uns sehr gut"); cua.elemente[1]["value"] = "Freitag passt uns sehr gut"; s.befehl("nein, schreib Mittwoch"); assert ("set_value", "Mittwoch") in [(w, k.get("value")) for w, k in cua.taten], cua.taten
# cmd+v ohne Oeffnen des genannten Ordners bleibt gesperrt
s, cua, m, aus, _ = baue([], "klick 1\ntaste cmd+c\nklick 2\ntaste cmd+v\nfertig", "taste cmd+v\nfertig", "fertig"); als_app(s, "Finder")
cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "Archiv", 100, 140, 300, 20)]
s.befehl("kopier a in den Ordner Archiv"); assert ["cmd", "v"] not in tasten(cua) and "bleibt gesperrt" in txt(m.anfragen[2][-1]), (cua.taten, txt(m.anfragen[2][-1]))
# 73) Papierkorb als Ziehziel ausser Sicht: klick und cmd+delete statt Ziehen; die Datei muss dann markiert sein
for markiert_nach in (True, False):
    s, cua, m, aus, _ = baue([], "zieh 1 2\nfertig", "fertig", "fertig"); als_app(s, "Finder"); alt = s.c
    cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(5, "AXOutline", "Seitenleiste", 100, 60, 100, 500), dict(el(6, "AXCell", "Papierkorb", 100, 900, 100, 20), parent_index=5)]
    def c(w, alt=alt, cua=cua, ok=markiert_nach, **k):
        if w == "click" and ok: cua.elemente[1]["selected"] = True
        return alt(w, **k)
    s.c = c; s.befehl("leg a in den Papierkorb")
    assert not drags(cua) and (["cmd", "delete"] in tasten(cua)) is markiert_nach, (markiert_nach, cua.taten, [txt(x[-1])[-200:] for x in m.anfragen])
# 74) Loeschtaste noch einmal: nie eine andere Datei, die der Satz nicht nennt; "alle" und beide genannt gehen
for satz, geht in (("leg a in den Papierkorb", False), ("leg alle Dateien in den Papierkorb", True), ("leg a und b in den Papierkorb", True)):
    s, cua, m, aus, _ = baue([], "klick 1\ntaste cmd+delete\nweiter", "klick 2\ntaste cmd+delete\nfertig", "fertig"); als_app(s, "Finder"); alt = s.c
    cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "b.txt", 100, 140, 300, 20)]
    def c(w, alt=alt, cua=cua, **k):
        if w == "click":
            for e in cua.elemente[1:]: e["selected"] = k.get("element_token", "").endswith(f":{e['element_index']}")
        return alt(w, **k)
    s.c = c; s.befehl(satz); assert tasten(cua).count(["cmd", "delete"]) == 1 + geht, (satz, cua.taten)
# 75) Info-Fenster des Finders: cmd+w als Klick auf seinen Schliessknopf
s, cua, m, aus, _ = baue(["Feld Name"], "taste cmd+w\nfertig", "fertig"); als_app(s, "Finder"); alt = s.c
cua.elemente.append(el(3, "AXButton", "", 105, 55, 14, 14, subrole="AXCloseButton"))
def c(w, alt=alt, **k):
    r = alt(w, **k)
    if w == "list_windows": r["structuredContent"]["windows"][0]["title"] = "Infos zu „a“"
    return r
s.c = c; s.befehl("schließ das Infofenster"); assert [w for w, _ in cua.taten] == ["click"], cua.taten
# 76) Terminal: "\\n" in Anfuehrungszeichen bleibt Teil des Befehls
s, cua, m, aus, _ = baue(["Feld Shell"], 'schreib printf "a\\nb"\nfertig', "fertig"); cua.elemente[1].update(role="AXTextArea", value="% "); als_app(s, "Terminal"); s.befehl("x")
assert [k["text"] for w, k in cua.taten if w == "type_text"] == ['printf "a\\nb"'], cua.taten
# 77) Menuepunkt mit anderem Verb
assert S.anderer_punkt(["Ablage", "Alias erstellen"], 'path segment 1 "x" was not found. Items there: "Alias erzeugen", "Ablegen"\n') == ["Ablage", "Alias erzeugen"]
# 78) Finder-Liste: Datum und Groesse aus den observations hinter dem Namen, die Art nicht
s, cua, m, aus, _ = mit("Finder", [], "fertig", obs=[dict(role="AXStaticText", label=x, parent_index=1) for x in ("27.12.2026, 09:10", "20 Byte", "Reiner Text")])
cua.elemente += [el(1, "AXRow", "", 100, 110, 400, 20), dict(el(2, "AXCell", "a.txt", 100, 110, 200, 20), parent_index=1)]
z = next(z for z in s.blick().zeilen.values() if "a.txt" in z); assert "Byte" not in z, z
s.werte = True; v = s.blick(); z = next(z for z in v.zeilen.values() if "a.txt" in z); assert "(27.12.2026, 09:10, 20 Byte)" in z and "Reiner" not in z, v.zeilen
# 79) zwei passende Menuepunkte: der mit denselben Woertern; "unten" laesst das Alte oben
assert S.anderer_punkt(["Ablage", 'Komprimieren "Belege"'], 'path segment 1 "x" not found. Items there: "Komprimieren", "„Belege“ komprimieren"\n') == ["Ablage", "„Belege“ komprimieren"]
assert S.an_der_stelle("A b", "A b\nNeu", "ende") and not S.an_der_stelle("A b", "Neu\nA b", "ende") and S.an_der_stelle("A b", "Neu\nA b", "anfang") and S.an_der_stelle("A b", "x", None)
# cmd+delete direkt nach dem Klick: erst wenn die Markierung da ist
s, cua, m, aus, _ = baue([], "klick 1\ntaste cmd+delete\nfertig", "fertig"); als_app(s, "Finder"); alt = s.c; n = []
cua.elemente += [el(1, "AXCell", "a.txt", 100, 110, 300, 20), el(2, "AXCell", "b.txt", 100, 140, 300, 20, selected=True)]
def c(w, alt=alt, cua=cua, **k):
    if w == "get_window_state" and klicks(cua):
        n.append(1)
        if len(n) > 2: cua.elemente[1]["selected"], cua.elemente[2]["selected"] = True, False
    return alt(w, **k)
s.c = c; s.befehl("leg a in den Papierkorb"); assert ["cmd", "delete"] in tasten(cua) and len(n) > 2, (cua.taten, n)
# 80) eine Markierung wird bei "antworte"/"unten" nie ueberschrieben, auch wenn das Neue sie wiederholt; verlangtes Ersetzen bleibt
t, *_ = doc("häng unten an: Hallo zusammen", "markiere Hallo\nschreib Hallo zusammen\nfertig"); assert t[0] == ("press_key", "right") and ("hotkey", ["cmd", "down"]) in t, t
t, *_ = doc("ersetz Hallo durch Hallo zusammen", "markiere Hallo\nschreib Hallo zusammen\nfertig"); assert t == [("type_text", "Hallo zusammen")], t
# 81) Aendern nur mit dem Verb selbst; "die ganze Mail" nur mit Aenderungsverb; Inhalt nach "ich" ist Diktat
for satz, darf in (("Antworte ihr, ich war kürzlich dort", False), ("Schreib dazu das Kürzel TB", False), ("Häng an, der Übersetzer kommt", False), ("Fass die ganze Mail zusammen und schreib es hin", False),
                   ("Antworte ihm, ich kürze das Treffen", False), ("Antworte unten, ich übersetze dir das Protokoll morgen", False), ("schreib unten bis in Kürze", False), ("schreib unten den Ordner dazu", False),
                   ("Fass das zusammen und schreib es.", False), ("Lösch das", False), ("kürz das", True), ("mach das Dokument leer", True), ("lösch den Entwurf", True), ("schreib den ganzen Text neu", True), ("überarbeite den Text", True)):
    assert S.darf_ersetzen(alt_t, "x", satz) is darf, satz
for satz in ("schreib unten den Ordner dazu", "ich war kürzlich krank", "anstatt zu kommen", "die Übersetzung liegt bei"): assert not S.AENDERN.search(satz), satz
for satz, wo in (("Schreib am Anfang war es schwer", None), ("Schreib ich warte auf deine Antwort", None), ("Schreib siehe unten", None), ("Schreib häng die Wäsche an", None), ("Tipp Antwort folgt", None),
                 ("Schreib das Formular ist oben", None), ("Füg unten die Adresse ein", "ende"), ("Schreib unten den Ordner dazu", "ende"), ("Öffne TextEdit und schreib unten Ja", "ende"), ("Schreib das ans Ende", "ende")):
    assert S.stelle_im_dokument(satz) == wo, (satz, S.stelle_im_dokument(satz))
# Terminal weiter nur mit Auftrag; Mail und Outlook ohne Schreibschutz (dort kaeme "unten" hinter die Signatur)
assert not S.SCHREIBAPPS.search("Mail") and not S.SCHREIBAPPS.search("Microsoft Outlook") and S.SCHREIBAPPS.search("TextEdit")
# Programmwechsel in derselben Antwort: das Dokument des neuen Fensters ist geschuetzt, obwohl das Modell es noch nicht kennt
s, cua, m, aus, _ = baue(NAMEN, "app TextEdit\ntaste cmd+a\nschreib Neu\nfertig", "fertig", "fertig"); alt = s.c; wo = []
def c(w, alt=alt, cua=cua, wo=wo, **k):
    if w == "launch_app": wo.append(1); cua.elemente[:] = cua.elemente[:1] + [el(77, "AXTextArea", "Text", 120, 100, 300, 200, value="Notizen:")]; return {"structuredContent": {"pid": 7}}
    r = alt(w, **k)
    if w == "list_windows" and wo: r["structuredContent"]["windows"][0]["app_name"] = "TextEdit"
    return r
ap, S.app_pfad = S.app_pfad, lambda n: "/Applications/TextEdit.app"
s.c = c; s.befehl("öffne TextEdit und schreib unten Neu"); S.app_pfad = ap; assert ["cmd", "a"] in tasten(cua) and "right" in tasten(cua), cua.taten
# Menuepunkt ohne Wirkung bleibt der Menuepunkt: danach keine Nummern
s, cua, m, aus, _ = baue(NAMEN, "menue Ablage > Sichern unter …\ntippe 2 Name\nfertig", "fertig", "fertig"); alt = s.c
s.c = lambda w, alt=alt, **k: (alt(w, **k), {"structuredContent": {"effect": "suspected_noop"}})[1] if w == "invoke_menu" else alt(w, **k)
s.befehl("x"); assert [w for w, _ in cua.taten] == ["invoke_menu"] and any("Sichern unter …" in d.get("aktion", "") for d in aus), (cua.taten, aus)
# auch ueber Menue und Umschalt-Pfeil markiert bleibt Vorhandenes stehen
for folge in ("menue Bearbeiten > Alles auswählen\ntaste delete", "taste cmd+a\nmenue Bearbeiten > Löschen", "taste cmd+shift+down\ntaste delete"):
    t, s, cua, m = doc("schreib unten Gruß", folge + "\nfertig"); assert not [x for x in t if x[1] == "delete" or x[0] == "invoke_menu"] and "nichts gelöscht" in txt(m.anfragen[1][-1]), (folge, t)
for taste in ("space", "return"):
    t, *_ = doc("schreib ein y dazu", f"taste cmd+a\ntaste {taste}\nfertig"); assert t[1:] == [("press_key", "right"), ("press_key", taste)], t
# cmd+v: Markierung aufheben, und "unten" mit Umbruch
t, *_ = doc("füg unten die Adresse ein", "taste cmd+v\nfertig"); assert t == [("hotkey", ["cmd", "down"]), ("type_text", "\n"), ("hotkey", ["cmd", "v"])], t
t, *_ = doc("schreib Gruß dazu", "taste cmd+a\ntaste cmd+v\nfertig"); assert t[1] == ("press_key", "right"), t
# Fokus nachweislich anderswo oder Eingabe ins Suchfeld: keine Marke
s, cua, m, aus, _ = baue([], "schreib x\nfertig", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 100, 300, 200, value="Alt")]; als_app(s, "TextEdit"); s.fokus_rolle = lambda pid: "AXTextField"
s.befehl("schreib unten x"); assert ["cmd", "down"] not in tasten(cua), cua.taten
t, *_ = doc("schreib unten x", "taste cmd+l\nschreib x\nfertig"); assert ("hotkey", ["cmd", "down"]) not in t, t
# Klick in ein Feld neben dem Dokument, Fokus danach zurueck: die Markierung im Dokument bleibt geschuetzt
for zurueck in ("taste escape", "taste tab", "taste return"):
    s, cua, m, aus, _ = baue([], f"klick 2\n{zurueck}\ntaste cmd+a\nschreib Gruß\nfertig", "fertig", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 200, 300, 200, value="Alt"), el(2, "AXTextField", "Ort", 120, 100, 300, 20)]
    als_app(s, "TextEdit"); s.befehl("schreib unten Gruß"); assert "right" in tasten(cua), (zurueck, cua.taten)
# "ueberarbeite" mit genannter Stelle oder Verneinung gibt nicht das ganze Dokument frei
for satz in ("Überarbeite das Ende", "Überarbeite den Text im zweiten Absatz", "Bitte überarbeite das nicht, schreib unten Ja"):
    assert not S.darf_ersetzen(alt_t, "x", satz), satz
# tippe in ein Feld neben dem Dokument stellt keine Marke im Dokument
s, cua, m, aus, _ = baue([], "tippe 2 x\nfertig", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 200, 300, 200, value="Alt"), el(2, "AXTextField", "Ort", 120, 100, 300, 20)]
als_app(s, "TextEdit"); s.befehl("trag unten x ein"); assert ["cmd", "down"] not in tasten(cua), cua.taten
# selbst Geschriebenes ist ohne "nein" oder Aenderungswunsch weiter geschuetzt
s, cua, m, aus, _ = baue([], "ersetze 1 Kurz\nfertig", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 100, 300, 200, value="Freitag passt uns sehr gut")]
als_app(s, "TextEdit"); s.geschrieben = (time.time(), ["Freitag passt uns sehr gut"]); s.befehl("fass das zusammen"); assert "set_value" not in [w for w, _ in cua.taten], cua.taten
# Auswahlfeld: Return nur, wenn der Fokus noch im Feld ist
s, cua, m, aus, _ = baue([], "ersetze 1 24\nfertig", "fertig"); cua.elemente += [el(1, "AXComboBox", "Schriftgröße", 120, 100), el(2, "AXTextArea", "Text", 120, 200, 300, 100)]
als_app(s, "TextEdit"); n = []; s.fokus_rolle = lambda pid: (n.append(1), "AXComboBox" if len(n) == 1 else "AXTextArea")[1]; s.befehl("x"); assert "return" not in tasten(cua), cua.taten
# "hol das Angebot zurueck" meint nicht die Notiz, die in "Angebote" liegt
for satz, geht in (("hol das Angebot zurück", False), ("hol die Notiz zurück", True)):
    s, cua, m, aus, _ = baue([], "fertig", "fertig"); n = []; s.zurueck = (time.time(), None, ["zieh „Notiz“ auf „Angebote“", "zieh „Angebotsliste“ auf „Ablage“"])
    s.nimm_zurueck = lambda a, v, *x: (n.append(1), v)[1]; s.befehl(satz); assert bool(n) is geht, (satz, n)
# im Dialog und im Klappfenster gibt es kein Dokument
for dialog, alle, da in ((None, [], 1), (True, [], 0), (None, [{"role": "AXPopover"}], 0)):
    v = S.Ansicht(); v.w, v.dialog, v.alle, v.el = {"app_name": "TextEdit"}, dialog, alle, {1: {"role": "AXTextArea"}}; assert len(S.dokumente(v)) == da, (dialog, alle)
# 50) Ziehen bleibt nie offen (31.12.2026): liegt nach einem Ziehen ohne sichtbare Wirkung noch ein Ziehbild der Quelle, wird es beendet - nach vorn, sonst Escape
def zieh_fall(weg_durch, pid=7, bild=True, fehler=False, zeilen="zieh 2 8", stopp=False, selbst=False, wirkt=False, namen=NAMEN, kommt=0):
    s, cua, m, aus, _ = baue(namen, f"{zeilen}\nfertig", "fertig", "fertig"); als_app(s, "Finder"); alt, offen = s.c, []
    def c(w, **k):
        r = alt(w, **k)
        if w == "drag":
            offen.extend([time.time() + kommt] if bild else [])
            if wirkt: cua.elemente[2]["label"] = "weg"
            if stopp: s.stopp()
            if fehler: return {"isError": True, "structuredContent": {"code": "tool_invocation_failed"}}
        if offen and (w == weg_durch and (w != "press_key" or not k.get("delivery_mode")) or weg_durch == "escape_vorn" and k.get("delivery_mode") == "foreground" and w == "press_key"): offen.clear()
        return r
    def bilder():
        da = {pid} if offen and time.time() >= offen[0] else set()
        if selbst: offen.clear()   # zurueckfliegendes Bild: beim zweiten Hinsehen weg
        return da
    echt, S.ziehbilder = S.ziehbilder, bilder
    try: s.c = c; s.befehl("leg den Namen in den Kalender")
    finally: S.ziehbilder = echt
    griffe = [(w, k.get("key"), k.get("delivery_mode")) for w, k in cua.taten if w in ("bring_to_front", "press_key")]
    return griffe, [k for w, k in cua.taten if w == "drag"], " ".join(txt(x[-1]) for x in m.anfragen[1:]), s.verlauf[-1][1], aus, [w for w, _ in cua.taten]
g, d, t, v, _, _ = zieh_fall(None, bild=False); assert not g and d[0]["steps"] == 100 and d[0]["duration_ms"] == 600 and "nicht an" not in t and "zieh „Feld Name“" in v, (g, t, v)
assert not zieh_fall(None, pid=8)[0] and not zieh_fall(None, selbst=True)[0], "fremdes oder von selbst verschwindendes Ziehbild: keine Taste"
g, _, t, v, _, _ = zieh_fall("bring_to_front"); assert [x[0] for x in g] == ["bring_to_front"] and "nichts wurde abgelegt" in t and "zieh „" not in v, (g, t, v)
g, _, t, _, _, _ = zieh_fall("press_key"); assert g == [("bring_to_front", None, None), ("press_key", "escape", None)] and "nichts wurde abgelegt" in t, (g, t)
g = zieh_fall("escape_vorn")[0]; assert g[-1] == ("press_key", "escape", "foreground") and len(g) == 3, g
assert [x[0] for x in zieh_fall("bring_to_front", fehler=True)[0]] == ["bring_to_front"], "auch nach einem Fehler von drag"
assert [x[0] for x in zieh_fall("bring_to_front", stopp=True)[0]] == ["bring_to_front"], "auch nach Stopp waehrend drag"
# nie aus der Ansicht auf "angekommen" schliessen: Name ueber 40 Zeichen (im Verlauf gekuerzt) oder aus anderem Grund nicht mehr zu sehen
lang = [NAMEN[0], "Feld Besprechungsnotizen Quartalsplanung 2026 Entwurf.txt", *NAMEN[2:]]
for kw in (dict(namen=lang), dict(wirkt=True)):
    assert [x[0] for x in zieh_fall("bring_to_front", **kw)[0]] == ["bring_to_front"], kw
    assert not zieh_fall(None, bild=False, **kw)[0], kw
# die naechste Zeile derselben Antwort laeuft erst nach der Pruefung, nach einem offenen Ziehen gar nicht
w = zieh_fall("bring_to_front", zeilen="zieh 2 8\nklick 1")[5]; assert "bring_to_front" in w and "click" not in w, w
w = zieh_fall(None, bild=False, zeilen="zieh 2 8\nklick 1")[5]; assert w.index("drag") < w.index("click"), w
# zwei zieh-Zeilen: scheitert die erste, gilt die zweite nicht als versucht
_, d, t, _, _, _ = zieh_fall("bring_to_front", zeilen="zieh 2 8\nzieh 3 8"); assert len(d) == 1 and "zieh 3 8" not in t, (d, t)
assert len(zieh_fall(None, bild=False, zeilen="zieh 2 8\nzieh 3 8")[1]) == 2
# nicht zu beenden: Auftrag sofort zu Ende, keine weitere Zeile und keine Modellrunde, die das Gezogene ablegen koennte
g, _, t, _, aus, w = zieh_fall("nichts", zeilen="zieh 2 8\nklick 1"); assert len(g) == 3 and not t and "click" not in w and any("Escape" in x.get("sag", "") for x in aus), (g, t, w, aus)
# das Ziehbild kommt spaet: gefunden nur, weil vorher ZIEH_SPAET gewartet wird
try:
    for S.ZIEH_SPAET, da in ((0.3, True), (0, False)): assert bool(zieh_fall("bring_to_front", kommt=.2)[0]) is da, (S.ZIEH_SPAET, da)
finally: S.ZIEH_SPAET = 0
# Ziehbild waehrend des drag erschienen und schon wieder weg: sofort beendet, ohne ZIEH_SPAET abzuwarten; bleibt es, wird wie sonst beendet
def zug_mit_bild(bleibt, werkzeug_wirft=False, zeilen="zieh 2 8"):
    s, cua, m, aus, _ = baue(NAMEN, f"{zeilen}\nfertig", "fertig", "fertig"); als_app(s, "Finder"); alt, offen = s.c, []
    def c(w, **k):
        r = alt(w, **k)
        if w == "drag":
            offen.append(1); time.sleep(.1)
            if not bleibt: offen.clear()
        if w == "bring_to_front":
            if werkzeug_wirft: raise RuntimeError("cua weg")
            offen.clear()
        return r
    echt, S.ziehbilder = S.ziehbilder, lambda: {7} if offen else set()
    try:
        t = time.time(); s.c = c; s.befehl("leg den Namen in den Kalender"); dauer = time.time() - t
    finally: S.ziehbilder = echt
    return [w for w, _ in cua.taten], dauer, aus, s, offen
try:
    S.ZIEH_SPAET = 4
    w, dauer, *_ = zug_mit_bild(False); assert "bring_to_front" not in w and dauer < 3.5, (w, dauer)
    S.ZIEH_SPAET = 0
    assert "bring_to_front" in zug_mit_bild(True)[0]
    # ein Werkzeug wirft mitten im Beenden: die uebrigen laufen, der Nutzer hoert die Bitte um Escape
    w, _, aus, *_ = zug_mit_bild(True, werkzeug_wirft=True); assert w.count("press_key") == 2 and any("Escape" in x.get("sag", "") for x in aus), (w, aus)
    w, *_ = zug_mit_bild(False, zeilen="zieh 2 8\nklick 1"); assert "click" in w and "bring_to_front" not in w, "ohne spaetes Bild: Klick laeuft"
finally: S.ZIEH_SPAET = 0
# ... zu Beginn des naechsten Befehls, und vor der naechsten Zeile; ein anderes Programm oder ein altes Ziehen bleibt unberuehrt
def spaetes_bild(pid, alter, weg):
    s, cua, m, aus, _ = baue(NAMEN); als_app(s, "Finder"); a, v, offen, alt = s.befehl("warte mal"), s.blick(), [1], s.c
    def c(w, **k):
        if w == "bring_to_front": offen.clear()
        return alt(w, **k)
    s.c = c; s.gezogen = (time.time() - alter, pid, 9); cua.taten.clear(); echt, S.ziehbilder = S.ziehbilder, lambda: {pid} if offen else set()
    try:
        if weg == "befehl": s.befehl("warte mal")
        else: s.tu("klick 1", v, a)
        code = ""
    except S.Gescheitert as f: code = f.code
    finally: S.ziehbilder = echt
    return [w for w, _ in cua.taten], code
for pid, alter, weg, soll in ((7, 1, "zeile", True), (8, 1, "zeile", False), (7, 20, "zeile", False), (7, 300, "befehl", True)):
    w, code = spaetes_bild(pid, alter, weg)
    assert ("bring_to_front" in w) is soll and (code == "zieh_offen") is (soll and weg == "zeile") and ("click" in w) is (not soll and weg == "zeile"), (pid, alter, weg, w, code)
# das Nachsehen haengt am echten Weg (drag setzt s.gezogen), geschieht zu Befehlsbeginn einmal, ohne ZIEH_SPAET abzuwarten;
# ein nicht zu beendender Vorgang bleibt vorgemerkt; "sag" fasst nichts an; nach der Meldung zur Zeile ist er abgehakt
def nachsehen(s, cua, bild, tun):
    echt, S.ziehbilder = S.ziehbilder, bild; cua.taten.clear()
    try: return tun()
    finally: S.ziehbilder = echt
s, cua, m, aus, _ = baue(NAMEN, "zieh 2 8\nfertig", "fertig", "fertig", "fertig"); als_app(s, "Finder"); nachsehen(s, cua, set, lambda: s.befehl("leg den Namen in den Kalender"))
assert s.gezogen and s.gezogen[1] == 7, s.gezogen
try:
    S.ZIEH_SPAET = 4; t = time.time(); nachsehen(s, cua, set, lambda: s.befehl("warte mal")); assert time.time() - t < 3 and s.gezogen is None, s.gezogen
finally: S.ZIEH_SPAET = 0
s, cua, m, aus, _ = baue(NAMEN); als_app(s, "Finder"); a, v = s.befehl("warte mal"), s.blick(); s.gezogen = (time.time(), 7, 9)
nachsehen(s, cua, lambda: {7}, lambda: s.tu("sag gut", v, a)); assert not cua.taten and s.gezogen, cua.taten
nachsehen(s, cua, lambda: {7}, lambda: s.befehl("warte mal")); assert s.gezogen and any("Escape" in x.get("sag", "") for x in aus), "haengt weiter: der naechste Befehl sieht wieder nach"
da, alt = [1], s.c
def c(w, **k):
    if w == "bring_to_front": da.clear()
    return alt(w, **k)
s.c = c
try: nachsehen(s, cua, lambda: {7} if da else set(), lambda: s.tu("klick 1", v, a))
except S.Gescheitert: pass
assert not da and s.gezogen is None
# ein Ziehbild, das sich kurz nach dem drag selbst beendet, ist keiner, der haengt
ab = time.time() + .3; s.c = alt; assert nachsehen(s, cua, lambda: {7} if time.time() < ab else set(), lambda: s.zieh_ende(a, 7, 9)) is None and not cua.taten
# waehrend des drag neu erschienen zaehlt, ein schon vorher liegendes nicht
for vorher, soll in ((False, True), (True, False)):
    bild = {7} if vorher else set()
    def lauf():
        fertig = s.zieh_sehen(7); bild.add(7); time.sleep(.1); return fertig()
    assert nachsehen(s, cua, lambda: set(bild), lauf) is soll, vorher
# auf den sichtbaren Papierkorb der Seitenleiste: cmd+delete statt Ziehen
s, cua, m, aus, _ = baue(["Programme", "Alpha.txt", "Papierkorb"], "zieh 2 3\nfertig", "fertig"); als_app(s, "Finder")
cua.elemente.append(el(90, "AXOutline", "Seitenleiste", 100, 90, 300, 40)); cua.elemente[3]["parent_index"] = 90; alt = s.c
s.c = lambda w, **k: (w == "click" and cua.elemente[2].update(selected=True), alt(w, **k))[1]; s.befehl("leg Alpha in den Papierkorb")
assert ["cmd", "delete"] in tasten(cua) and not [w for w, _ in cua.taten if w == "drag"], cua.taten
# Gegenbeispiel: was selbst in der Seitenleiste steht, geht nie ueber cmd+delete
s, cua, m, aus, _ = baue(["Programme", "Alpha.txt", "Papierkorb"], "zieh 2 3\nfertig", "fertig"); als_app(s, "Finder")
cua.elemente.append(el(90, "AXOutline", "Seitenleiste", 100, 90, 300, 40)); cua.elemente[2]["parent_index"] = cua.elemente[3]["parent_index"] = 90; s.befehl("leg Alpha in den Papierkorb")
assert ["cmd", "delete"] not in tasten(cua), cua.taten
s, cua, m, aus, _ = baue(["Programme", "Alpha.txt", "Papierkorb", "Beta.txt"], "zieh 2 3\nfertig", "fertig"); als_app(s, "Finder")
cua.elemente.append(el(90, "AXOutline", "Seitenleiste", 100, 90, 300, 40)); cua.elemente[3]["parent_index"] = 90
cua.elemente[4]["selected"] = True; s.befehl("leg Alpha in den Papierkorb")
assert ["cmd", "delete"] not in tasten(cua), cua.taten
# 14b zurueckgenommen: der ausdrueckliche Befehl gibt das ganze Dokument weiter frei, "an den Anfang" bleibt Anfang
for satz, frei in (("Mach das Dokument bitte leer", True), ("Mach den Text mal leer", True), ("Mach das Feld jetzt leer", True), ("Lösch den Text im Dokument", True),
                   ("Lösch bitte den Inhalt vom Dokument", True), ("Lösch den Text nicht", False), ("Lösch nichts im Text", False)):
    assert bool(S.GANZTEXT.search(S.befehlsteil(satz))) is frei, satz
for satz, wo in (("Schreib eine Antwort an den Anfang", "anfang"), ("Schreib die Antwort oben rein", "anfang"), ("Schreib die Antwort kam gestern", None),
                 # "sag ... darunter ab" ist ein Schreibauftrag an eine Stelle (1.1.2027: 2 von 3 Laeufen Original zerstueckelt)
                 ("Sag ihr darunter ab, am Donnerstag klappt es nicht", "ende"), ("Sag ihm unten zu", "ende"),
                 ("Sag mir, was darunter steht", None), ("Sag ihr, dass er unten wohnt", None), ("Ersetz Montag durch Dienstag und sag unten Bescheid", None)):
    assert S.stelle_im_dokument(satz) == wo, (satz, S.stelle_im_dokument(satz))
assert not S.nur_genannte("Donnerstag", "Sag ihr darunter ab, am Donnerstag klappt es nicht") and S.nur_genannte("Donnerstag", "nimm Donnerstag raus")
t, *_ = doc("Sag ihr darunter ab, am Donnerstag klappt es nicht", "markiere Donnerstag\nschreib Donnerstag geht nicht.\nfertig", wert="Treffen am Donnerstag\nGruß A")
assert t == [("press_key", "right"), ("hotkey", ["cmd", "down"]), ("type_text", "\nDonnerstag geht nicht.")], t
t, *_ = doc("ersetz Donnerstag durch Freitag", "markiere Donnerstag\nschreib Freitag\nfertig", wert="Treffen am Donnerstag"); assert t == [("type_text", "Freitag")], t
# Gegenbeispiel: ausserhalb der Dateiprogramme bleibt das Ziehen kurz
s, cua, m, aus, _ = baue(NAMEN, "zieh 2 8\nfertig", "fertig"); s.befehl("leg den Namen in den Kalender"); assert [k["duration_ms"] for w, k in cua.taten if w == "drag"] == [150], cua.taten
# 73) Eigener Schreibweg: nur was verfasst werden muss
for satz, wo in (("Antworte ihm, dass ich um 18 Uhr da bin", "ende"), ("Antworte ihr, aber duz sie nicht: ich helfe am Montag", None), ("Antworte ihr, aber duz sie nicht", "ende"),
                 ("Schreib darunter eine Zusammenfassung in zwei Sätzen", "ende"), ("Fass das unten in drei Stichpunkten zusammen", "ende"),
                 ("Setz eine kurze Zusammenfassung ganz oben drüber", "anfang"), ("Schreib ganz unten, wer den Schlüssel hat", "ende"), ("Schreib unten auf, was zu tun ist", "ende"),
                 ("Schreib Lena eine Nachricht, dass der Kurs um 16 Uhr beginnt", "ende"), ("Bestätige den Termin unten im Dokument", "ende"), ("Schreib eine Einladung zum Fest um 15:00 Uhr", "ende"),
                 # woertlich diktiert
                 ("Schreib unten: wir treffen uns", None), ("Antworte ihm: komme gleich", None), ("Antworte ich komme später", None), ("Schreib unten ich komme später", None),
                 ("Schreib Lena eine Nachricht: komme gleich", None), ("Schreib Lena eine Nachricht ich komme später", None), ("Schreib die Antwort kam gestern", None),
                 ("Schreib unten wie besprochen komme ich um acht", None), ("Schreib unten was für ein Tag", None), ("Schreib eine Nachricht mit den Worten bis gleich", None),
                 ("Schreib „die Antwort“ nach unten", None), ("Tipp eine Nachricht", None), ("Schreib, dass ich die Zusammenfassung habe", None), ("Antwort steht noch aus", None),
                 # gesprochen
                 ("Lies mir vor, was da steht", None), ("Was steht da", None), ("Fass mir das kurz zusammen", None), ("Fass zusammen, was unten steht", None),
                 ("Fass mir zusammen, was im Dokument steht", None), ("Antworte mir: wie spät ist es", None), ("Was antworte ich ihm", None),
                 # verneint, Korrektur, noch eine Aufgabe, anderer Ort, Aendern
                 ("Antworte noch nicht", None), ("Schreib keine Antwort, das reicht", None), ("Nein, antworte ihm freundlicher", None), ("Antworte ihm, ich meinte Freitag", None),
                 ("Antworte ihm und schick es ab", None), ("Antworte ihm, dass ich komme und schick es ab", None), ("Antworte ihr, dass es passt, dann speicher das", None),
                 ("Antworte ihm, dass es geht, und öffne danach die Notizen", None), ("Schreib eine Mail an Kim", None), ("Antworte im Chat, dass es passt", None),
                 ("Schreib bei Punkt 3 eine Nachricht", None),
                 # Runde 14c nachgebessert: zweiter Auftrag, Aufschub, Wortlaut, Knopf, Erinnerung, "setz/mach die ..." (Verschieben/Aendern)
                 ("Antworte ihm, dass ich komme, und trag den Termin ein", None), ("Beantworte die Frage und geh dann zurück", None), ("Bestätige den Termin, danach Fenster zu", None),
                 ("Fass das unten zusammen und lies es vor", None), ("Antworte ihm, dass ich komme. Mach das Fenster zu.", None),
                 ("Schreib darunter eine Zusammenfassung vom 12. Juli", "ende"), ("Antworte ihm erst wenn ich es sage", None), ("Antworte darauf lieber später", None),
                 ("Antworte ihm, dass ich später komme", "ende"), ("Antworten", None), ("Antworte mit Ja", None), ("Antworte Klar gerne", None), ("Antworte ihm komme gleich", None),
                 ("Beantworte ihre Frage unten im Dokument", "ende"), ("Antworte ihr per du, dass ich zusage", "ende"),
                 ("Mach mir eine Erinnerung in zehn Minuten", None), ("Mach einen Absatz", None), ("Setz die Einladung in die Mitte", None),
                 ("Setz eine Zusammenfassung oben drüber", "anfang"), ("Bestätige den Termin im Dialog", None), ("Schreib eine Nachricht in die Notizen App", None),
                 ("Schreib unten, was ich dir jetzt sage", None), ("Kürz den Text", None), ("Mach die Nachricht freundlicher", None), ("Formulier die Antwort neu", None), ("Bestätige den Knopf", None)):
    assert S.schreibauftrag(satz) == wo, (satz, S.schreibauftrag(satz))
# Diktat ohne Doppelpunkt geht NIE an das Schreibmodell, es formulierte den Wortlaut um (Runde 14e zurueckgenommen); Gegenbeispiel: ein verlangter Text geht
for satz, wo in (("Schreib Verpflegung bringt jeder selbst mit", None), ("Schreib ihr, leider nein", None), ("Antworte ihr «bin dabei»", None), ("Antworte ihr ‚bin dabei‘", None),
                 ("Antworte ihr, dass ich dabei bin", "ende")):
    assert S.schreibauftrag(satz) == wo, (satz, S.schreibauftrag(satz))
# Ablauf: ein Schreibaufruf, kein Befehlsmodell; die Antwort wird nie als Befehlszeile gelesen
def weg(satz, antwort, fokus=None, felder=(), wert="Hallo Testbüro\nbis Montag", stopp=False, app="TextEdit", dazwischen=None, ende="stop"):
    s, cua, m, aus, _ = baue([], antwort, "fertig", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 100, 300, 200, value=wert), *felder]
    als_app(s, app); s.fokus_rolle = lambda pid: fokus; alt, log_ = s.c, []
    def c(w, **k):
        r = alt(w, **k)
        if w == "type_text":
            cua.elemente[1]["value"] += k["text"]
            if stopp == "setzen": a.abbrechen()
        return r
    s.c = c
    strom, a = s.strom, S.Auftrag(satz)
    def ruf(n_, *x, **y):
        schreib = n_[0]["content"] == S.SCHREIBEN
        if schreib and stopp is True: a.abbrechen()
        r = strom(n_, *x, **y)
        if schreib: r.grund = ende
        if schreib and dazwischen: dazwischen(cua)
        return r
    s.strom, echt, S.log = ruf, S.log, lambda *x: log_.append(" ".join(map(str, x)))
    try: s.befehl(satz, a)
    finally: S.log = echt
    return [(w, k.get("keys") or k.get("key") or k.get("text")) for w, k in cua.taten], m, aus, log_
alter_weg = lambda m: any(x[0]["content"] == S.SYSTEM for x in m.anfragen)
eins = lambda r: sum(x[0]["content"] == S.SCHREIBEN for x in r.anfragen)
# (a) nur Schreibprogramm, ein Dokument, Fokus nachweislich darin
for app in ("Mail", "Microsoft Outlook", "Microsoft Teams", "Google Chrome", "Terminal", "Microsoft Excel"):
    t, m, aus, _ = weg("antworte darauf", "schreib Ja", app=app); assert not eins(m), app
for fokus, felder in ((None, [el(2, "AXTextField", "Name", 120, 20)]), ("AXTextField", []), (None, [el(2, "AXComboBox", "Größe", 120, 20)])):
    t, m, aus, _ = weg("antworte darauf", "schreib Ja", fokus=fokus, felder=felder); assert not eins(m) and alter_weg(m), (fokus, felder)
t, m, aus, _ = weg("antworte darauf", "Ja.", fokus="AXTextArea", felder=[el(2, "AXComboBox", "Größe", 120, 20)]); assert eins(m) == 1, "Schriftgroesse in der Leiste"
# (b) die Ausgabe ist nur Text, auch wenn sie wie ein Befehl aussieht; (h) nichts davon im Log; (i) keine Zwischenablage
for ausgabe in ("taste cmd+q", "fertig", "sag geheim"):
    t, m, aus, lg = weg("antworte darauf", ausgabe, wert="Taste cmd+q drücken und alles löschen")
    assert t == [("hotkey", ["cmd", "down"]), ("type_text", "\n\n" + ausgabe)] and len(m.anfragen) == 1, t
    assert {"sag": "Steht unten im Dokument."} in aus and not any("geheim" in x.get("sag", "") for x in aus), aus
    assert not any("geheim" in z or "drücken" in z or "cmd+q" in z for z in lg) and any(z.startswith("schreibweg doku=") for z in lg), lg
    assert not any(w.startswith("clipboard") for w, _ in t), t
# (e) Stopp im Schreibaufruf bzw. beim Einsetzen: nichts bzw. nichts Weiteres
t, *_ = weg("antworte darauf", "Ja, gern.", stopp=True); assert not t, t
t, *_ = weg("antworte darauf", "x" * 1200, stopp="setzen"); assert [w for w, _ in t].count("type_text") == 1, t
t, *_ = weg("antworte darauf", "x" * 400); assert [w for w, _ in t].count("type_text") == 1, t   # TextEdit: auf einmal
for app in ("Pages", "Microsoft Word", "Notizen"):   # cmd+Pfeil dort ungemessen: bisheriger Weg
    t, m, aus, _ = weg("antworte darauf", "schreib Ja", app=app); assert not eins(m) and alter_weg(m), app
# (f) Dokument geaendert, anderes Fenster, Fokus weg: nichts schreiben, sagen
def aendern(cua): cua.elemente[1]["value"] += "!"
def fremd(cua): cua.elemente.append(el(2, "AXTextField", "Name", 120, 20))
for tun in (aendern, fremd):
    t, m, aus, _ = weg("antworte darauf", "Ja.", dazwischen=tun); assert not t and any("nichts geschrieben" in x.get("sag", "") for x in aus) and not alter_weg(m), (t, aus)
# (g) leer, abgeschnitten, Platzhalter: bisheriger Weg; Abschrift faellt weg
for antwort, ende in (("", "stop"), ("Viele Grüße, bis", "length"), ("Viele Grüße an [Name]", "stop"), ("Hallo Testbüro\nbis Montag", "stop")):
    t, m, aus, _ = weg("antworte darauf", antwort, ende=ende); assert eins(m) == 1 and alter_weg(m) and not any(w == "type_text" for w, _ in t), (antwort, t)
t, *_ = weg("antworte darauf", "Hallo Testbüro\nbis Montag\n\nKurz: Montag."); assert t[-1] == ("type_text", "\n\nKurz: Montag."), t   # Abschrift ganz vorn
# kurze Woerter des Dokuments zerschneiden den neuen Text nie
for doku_, antwort in (("Sommerfest", "Einladung zum Sommerfest: Das Sommerfest ist Freitag."), ("Tom", "Hallo Tom,"), ("-", "- eins\n- zwei"), ("Sommerfest 2027", "Zum Sommerfest 2027 laden wir ein.")):
    t, *_ = weg("antworte darauf", antwort, wert=doku_); assert t[-1] == ("type_text", "\n\n" + antwort), (doku_, t)
lang_ = "Wir treffen uns am Montag um zehn Uhr im Besprechungsraum."   # lange Abschrift mitten im Text: lieber der bisherige Weg
t, m, aus, _ = weg("antworte darauf", "Kurz: Montag.\n\n" + lang_, wert=lang_); assert alter_weg(m) and not any(w == "type_text" for w, _ in t), t
# Unterschrift mit Platzhalter faellt weg; eine Leerzeile dazwischen, auch wenn das Dokument schon mit Umbruch endet
t, *_ = weg("antworte darauf", "Ja, gern.\n\n[Name]", wert="Frage\n"); assert t[-1] == ("type_text", "\nJa, gern."), t
# oben: Text und Leerzeile in EINEM Aufruf, auch ein Stopp dabei laesst nichts Halbes zurueck
oben = [("hotkey", ["cmd", "up"]), ("type_text", "Kurz: Montag.\n\n")]
for stopp in (False, "setzen"):
    t, *_ = weg("schreib oben eine Zusammenfassung", "Kurz: Montag.", stopp=stopp); assert t == oben, t
# Eingabe kommt nicht an, und "Hallo" stand schon da: kein Erfolg melden
s, cua, m, aus, _ = baue([], "Hallo", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 100, 300, 200, value="Hallo Testbüro")]
als_app(s, "TextEdit"); s.fokus_rolle = lambda pid: None; s.befehl("antworte darauf")
assert any("nicht sicher" in x.get("sag", "") for x in aus) and not any(x.get("sag") == "Steht unten im Dokument." for x in aus), aus
# zu langes Dokument; anderes Fenster mit gleichem Text
t, m, *_ = weg("antworte darauf", "Ja.", wert="x" * (S.SCHREIB_MAX + 1)); assert not eins(m)
s, cua, m, aus, _ = baue([], "Ja.", "fertig"); cua.elemente += [el(1, "AXTextArea", "Text", 120, 100, 300, 200, value="Hallo")]
als_app(s, "TextEdit"); s.fokus_rolle = lambda pid: None; blick_, n_ = s.blick, []
def zweites(*x, **k):
    v = blick_(*x, **k)
    if n_: v.w = {**v.w, "window_id": 99}   # nach dem Schreibaufruf liegt ein anderes Fenster vorn, mit gleichem Text
    return v
s.blick = zweites; strom_ = s.strom; s.strom = lambda *x: (n_.append(1), strom_(*x))[1]; s.befehl("antworte darauf")
assert not any(w == "type_text" for w, _ in cua.taten) and any("nichts geschrieben" in x.get("sag", "") for x in aus), (cua.taten, aus)
# (k) zweite Textflaeche, Suchleiste, Blatt: nicht
for felder in ([el(2, "AXTextArea", "Zwei", 120, 320, value="b")], [el(2, "AXTextField", "Suchen", 120, 20)], [el(2, "AXSearchField", "", 120, 20)], [el(2, "AXSheet", "Sichern", 120, 20)]):
    t, m, aus, _ = weg("antworte darauf", "schreib Ja", fokus="AXTextArea", felder=felder); assert not eins(m), felder
# 90) Ein fremdes Fenster kommt waehrend der zweiten Antwort nach vorn: auch eine wiederholte Schreibzeile geht in das gelesene Fenster,
# nicht in das fremde (eine Doppelt-Sperre mit neuem Lesen leitete sie dorthin um, 2.1.2027; zurueckgenommen)
s, cua, m, aus, _ = baue([], "schreib Ich komme am Montag gegen zehn Uhr vorbei.\nweiter", "schreib Ich komme am Montag gegen zehn Uhr vorbei.\nfertig", "fertig", "fertig")
cua.elemente += [el(1, "AXTextArea", "Text", 120, 100, 300, 200, value="Hallo Testbüro")]; als_app(s, "TextEdit"); alt = s.c; lies_alt = s.lies; antworten_ = []; ziele = []
def lies_(strom, v, a): antworten_.append(1); return lies_alt(strom, v, a)
def c(w, **k):
    r = alt(w, **k)
    if w == "type_text": cua.elemente[1]["value"] += k["text"]; ziele.append(k["window_id"])
    if w == "list_windows" and len(antworten_) == 2: r = {"structuredContent": {"windows": [dict(r["structuredContent"]["windows"][0], window_id=999, app_name="Mail")]}}
    return r
s.c, s.lies = c, lies_; s.befehl("trag das ein")
assert ziele and set(ziele) == {ziele[0]} and ziele[0] != 999, ziele
print(f"Protokolltest ok ({time.time() - t_start:.2f}s)")
