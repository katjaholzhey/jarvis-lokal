#!/usr/bin/env python3
"""Offline, ohne Studio und ohne Bildschirm: Zeilenparser, Koordinaten, Rueckfrage, Abbruch, Korrektur, Verbindung schliessen. python3 test/protokoll.py"""
import base64, socket, sys, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import skydive as S

t_start = time.time(); S.log = lambda *a: None; S.NACHLESEN = 0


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
    s.stabil = lambda alt: s.blick()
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
assert len(m.anfragen) == 2 and "Pruefe" in txt(m.anfragen[1][-1]) and m.anfragen[1][:2] == m.anfragen[0][:2], "Verlauf nur anhaengen"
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
s.befehl("x"); assert klicks(cua) == ["1"] and "Element gibt es nicht" in txt(m.anfragen[1][-1]), cua.taten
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
def ruhe(s): s.warm and s.warm.join(2)


s, cua, m, aus, _ = baue(NAMEN, "fertig", "fertig", "fertig", "klick 2\nfertig", "fertig")
s.befehl("a"); ruhe(s); basis = lagen(m, 0); assert len(basis) == 1 and "8 Knopf \"Kalender\"" in basis[0], basis
s.befehl("b"); ruhe(s); assert lagen(m, 1) == basis, "unveraendert: nur die Basis"
cua.elemente.append(el(50, "AXButton", "Neu da", 500, 300))
s.befehl("c"); ruhe(s); l = lagen(m, 2); assert l[0] == basis[0] and '10 Knopf "Neu da"' in l[1] and "Kalender" not in l[1], l
assert m.gewaermt and m.gewaermt[-1][1]["content"] == basis[0], "nach dem Auftrag wird dieselbe Basis nachgewaermt"
cua.elemente.pop(); cua.elemente.pop(2)   # "Neu da" und "Feld Name" weg: deren Nummern gibt es nicht mehr
s.befehl("d"); ruhe(s); assert not klicks(cua) and "Element gibt es nicht" in txt(m.anfragen[4][-1]), m.anfragen[4][-1]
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

# 11) Haende: kein Fensterbericht fuer Tasten und Text; abgelehnt im Hintergrund -> sofort im Vordergrund; Menue: Fenster nach vorn
s, cua, m, aus, _ = baue(NAMEN); gesehen = []
def stur(w, **k):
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

# 12) Dialog erschienen: sofort weiter; duennes Fenster: Bedienungshilfen einmal einschalten; Lesefehler wird genannt
s, cua, m, aus, _ = baue(["Eins"]); geweckt = []; s.weck = geweckt.append; v = s.blick(); s.blick(); assert geweckt == [7] and v.bild and not s.blick(foto=False).bild
del s.stabil; cua.elemente.append(el(70, "AXSheet", "Blatt", 0, 0)); t = time.time(); assert s.stabil(v).dialog is not None and time.time() - t < .2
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
assert m.denken == [0, S.DENKEN] and isinstance(m.anfragen[1][-1]["content"], list) and "nichts geaendert" in txt(m.anfragen[1][-1]), (m.denken, m.anfragen[1][-1])
def aendert(cua):   # jede Aktion aendert das Fenster sichtbar
    alt = cua.__call__
    def c(w, **k):
        if w in ("click", "press_key", "hotkey"): cua.elemente.append(el(200 + len(cua.elemente), "AXButton", f"Neu {len(cua.elemente)}", 120, 100))
        return alt(w, **k)
    return c
s, cua, m, aus, _ = baue(NAMEN, "klick 8\nfertig", "fertig"); s.c = aendert(cua); s.befehl("klick auf Kalender")
assert m.denken == [0, 0] and isinstance(m.anfragen[1][-1]["content"], str) and "nichts geaendert" not in txt(m.anfragen[1][-1]), m.denken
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
listen = {z.targets[0].id: ast.literal_eval(z.value) for z in ast.parse((Path(__file__).resolve().parent.parent / "pruefung_gemeint.py").read_text()).body if isinstance(z, ast.Assign) and getattr(z.targets[0], "id", "") in ("NEIN", "NEIN2", "NEIN3", "GESPRAECH")}
assert len(listen) == 4 and not [x for l in listen.values() for x in l if S.sofort(x, "Google Chrome", True)]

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
s.befehl("x"); assert "Neuer Monat" in txt(m.anfragen[1][-1]) and "nichts geaendert" not in txt(m.anfragen[1][-1]), txt(m.anfragen[1][-1])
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
letzte = m.anfragen[-1]; assert sum(isinstance(x["content"], list) for x in letzte) <= 4 and len(letzte) > 10, [type(x["content"]).__name__ for x in letzte]

# nach Rechtsklick keine geratenen Nummern: erst neu hinsehen; ein Satz ist keine Beschriftung
s, cua, m, aus, _ = baue(NAMEN, "rechts 8\nklick 9\nfertig", "fertig"); s.befehl("rechtsklick kalender"); assert klicks(cua) == ["8"] and len(m.anfragen) == 2, cua.taten
s, cua, m, aus, _ = baue(["Eins"], "Es steht nichts in der Mitte."); v = s.blick(); s.schnitt = lambda d, *a: d; assert s.beschriftung(v, (200, 200)) == ""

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
print(f"Protokolltest ok ({time.time() - t_start:.2f}s)")
