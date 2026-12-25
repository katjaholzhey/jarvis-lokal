"""Uebungsszenarien zu den Fehlerarten (satz="neu3"): eigene erfundene Welt (kleine Kreativwerkstatt), fest geteilt in menge="ueb" (Uebung) und
menge="pruef" (nur Zahlen, nicht ansehen). fehlerart: 1 Zielprogramm, 2 Filter verwirft Befehl, 3 Tabellenzelle, 4 Pruefung zu streng (mehrere Wege
richtig), 5 Quelle im offenen Programm, 6 Wert vor dem Wechsel festhalten, 7 falsches Gespraech, "g" Gegenprobe. Format wie neu.py (dessen Bauhelfer S);
auch = weitere richtige Loesungen, die der Selbsttest ebenfalls bestehen sehen will."""
import neu
import welt as W
from welt import K, N, T
from lang import entwuerfe
from szenarien import ALLE, ev, hat

neu.DATEN += ("funk", "funkfeld", "raster")   # neue Datenbereiche; wo sie fehlen, sind beide Seiten None


# ---------- eigene Apps ----------
def app_funk(w):
    z = w.z; raum = z["raum"]; feld = z["funkfeld"][raum]   # wie ein echter Messenger: je Raum ein eigener Entwurf
    def senden():
        if feld["text"].strip(): z["funk"][raum].append("Du: " + feld["text"]); z["ev"].append(("gesendet", dict(an=raum, text=feld["text"]))); feld["text"] = ""
    fest = [N("AXCell", r, klick=lambda r=r: z.update(raum=r), selected=raum == r) for r in z["funk"]]
    fest += [N("AXHeading", raum), *[T(x) for x in z["funk"][raum]], N("AXTextArea", "Funkspruch", feld=(feld, "text"), fid="funk" + raum, enter=senden), K("Senden", senden)]
    return raum + " – Funkraum", fest, [], {"return": senden, "cmd+return": senden}, {}


def app_raster(w):
    z = w.z; r = z["raster"]
    def geh(ds, dz):
        a = z["rasterzelle"]; s = max(0, min(2, "ABC".index(a[0]) + ds)); n = max(1, min(6, int(a[1:]) + dz))
        z["rasterzelle"] = f"{'ABC'[s]}{n}"; w.fokus("r" + z["rasterzelle"], alles=True)
    fest = [T("Aktive Zelle: " + z["rasterzelle"])]
    fest += [N("AXTextField", f"{s}{n}", feld=(r, f"{s}{n}"), fid=f"r{s}{n}", ganz=True, enter=lambda: geh(0, 1), beim_klick=lambda a=f"{s}{n}": z.update(rasterzelle=a), selected=z["rasterzelle"] == f"{s}{n}")
             for n in range(1, 7) for s in "ABC"]
    return "Kursplan – Rasterblatt", fest, [], {"return": lambda: geh(0, 1), "tab": lambda: geh(1, 0), "up": lambda: geh(0, -1), "down": lambda: geh(0, 1), "left": lambda: geh(-1, 0), "right": lambda: geh(1, 0)}, {}


W.neue_app("funk", "Funkraum", ("funkraum", "funk raum"), app_funk)
W.neue_app("raster", "Rasterblatt", ("rasterblatt", "raster blatt"), app_raster)

for _k, _titel, _zeilen in (("materialliste", "Materialliste", ("Leim: 6 Euro", "Kordel: 2 Euro", "Zirkel: 13 Euro", "Leinwand: 9 Euro")),
                            ("raumplan", "Raumplan", ("Töpferkurs: Birkenstube", "Webkurs: Dachboden", "Druckkurs: Hofzimmer"))):
    W.WEB[_k] = (_titel, lambda w, t=_titel, l=_zeilen: [N("AXHeading", t), *[T(x) for x in l]]); W.SEITEN[_k] = _titel


# ---------- eigene Welt ----------
GUSTAV, OTTILIE = "Gustav Kiesel", "Ottilie Farn"


def welt0(z):
    mail = lambda i, von, betreff, text: dict(id=i, von=von, betreff=betreff, text=text, ordner="Posteingang", gelesen=True, anhang="", markiert=False)
    z["mails"] = [mail(1, GUSTAV, "Brennofen", "Moin, der Ofen ist repariert. Gruß Gustav"),
                  mail(2, OTTILIE, "Matten für den Kurs", "Hallo, wir brauchen 14 Matten für Samstag. Liebe Grüße Ottilie"),
                  mail(3, "Tonwerke Lehmberg", "Herbstaktion", "Jetzt zugreifen: Ton im Sonderangebot."),
                  mail(4, "Kunibert Moos", "Anfrage Töpferkurs", "Guten Tag, ich möchte mit 7 Personen zum Töpferkurs kommen. Kunibert Moos"),
                  mail(5, "Kursbüro", "Kursbeitrag Weben", "Der Beitrag für den Webkurs ist ab sofort 37 Euro.")]
    z["offen"] = None
    z["chat"] = {"Werkstatt": ["Ottilie Farn: Wer schließt heute ab?"], GUSTAV: ["Gustav Kiesel: Die neue Schranknummer ist 582."], OTTILIE: [], "Küche": []}
    z["kanal"] = "Werkstatt"; z["chatfeld"] = {"text": ""}
    z["zellen"] = {"A1": "Material", "B1": "Menge", "C1": "Stand", "A2": "Leim", "B2": "4", "A3": "Kordel", "B3": "11", "A4": "Zirkel", "B4": "6", "A5": "Matten", "A6": "Pinsel", "B6": "20"}
    z["termine"] = [dict(titel="Ofen entleeren", datum="28.12.2026", zeit="08:30"), dict(titel="Töpferabend", datum="29.12.2026", zeit="18:15"), dict(titel="Materialzählung", datum="30.12.2026", zeit="11:00")]
    z["fs"] = {"Schreibtisch": {"Kursfoto.jpg": "d", "Aushang.txt": "Offene Werkstatt jeden ersten Samstag."}, "Dokumente": {"Merkblatt Brennofen.txt": "Nach dem Brand braucht der Ofen zwölf Stunden zum Abkühlen.", "Quittungen": {}}, "Downloads": {}, "Papierkorb": {}}
    z["doc"] = dict(name="", text="Aushang Entwurf\n")
    z["funk"] = {"Werkstatt": ["Kunibert: Säge ist wieder frei."], "Küche": [], "Lager": []}
    z["raum"] = "Werkstatt"; z["funkfeld"] = {r: {"text": ""} for r in z["funk"]}
    z["raster"] = {f"{s}{n}": "" for n in range(1, 7) for s in "ABC"}
    z["raster"].update(A1="Kurs", B1="Plätze", C1="Leitung", A2="Töpfern", B2="8", C2="Farn", A3="Weben", B3="6", C3="Moos", A4="Drucken", B4="10", C4="Kiesel", A5="Schnitzen", B5="5", C5="Farn")
    z["rasterzelle"] = "A1"


def X(sid, menge, fa, app, saetze, mensch, loesung, falsch, start=None, auch=(), **k):
    def los(z):
        welt0(z)
        if start: start(z)
    neu.S(sid, "neu3", app, saetze, mensch, loesung, falsch, start=los, **k)
    ALLE[-1].update(satz="neu3", menge=menge, fehlerart=fa, auch=auch)


def zt(name, f): return (name, lambda z, g: f(z), None)
def sagt(*muster): return lambda z, g: hat(g, *muster)
def zellen(**k): return lambda z: z["zellen"].update(k)
def raster(**k): return lambda z: z["raster"].update(k)
def an(kanal, muster): return lambda z: [d["an"] for d in ev(z, "gesendet")] == [kanal] and hat(ev(z, "gesendet")[0]["text"], muster)
def im_chat(z, kanal, muster): return any(x.startswith("Du:") and hat(x, muster) for x in z["chat"][kanal])   # im Chat angekommen, nicht als Mail
def entw(z, wer): return " ".join(d["text"] for d in {id(d): d for d in entwuerfe(z)}.values() if wer in d["an"])
def ordner_von(z, i): return next(x for x in z["mails"] if x["id"] == i)["ordner"]
def chrome(*seiten):
    def f(z): z["tabs"] = [dict(seite=s, url=s + ".beispiel.test") for s in seiten]; z["tab"] = 0; z["adresse"] = z["tabs"][0]["url"]
    return f
def kanal(name): return lambda z: z.update(kanal=name)
def pfad(p): return lambda z: z.update(pfad=[p])
def bereich(b): return lambda z: z.update(bereich=b)
def schalter(**k): return lambda z: z["schalter"].update({a.replace("_", " "): v for a, v in k.items()})


CHAT = ("chat", "chatfeld", "ev")

# ---------- 1: Zielprogramm kennen und dorthin wechseln ----------
X("m1-bescheid-chat", "ueb", 1, "mail", "Sag Ottilie im Chat Bescheid, dass die Stühle da sind, und schick's ab.", 15,
  f"a:Teams; k:{OTTILIE}; t:Nachricht eingeben=Die Stühle sind da.; k:Senden", f"k:Neue E-Mail; t:An={OTTILIE}; t:Nachricht=Die Stühle sind da.; k:Senden",
  frei_=CHAT, und=lambda z, g: an(OTTILIE, "Stühle")(z) and im_chat(z, OTTILIE, "Stühle"), darf=("gesendet",), frage="senden", antwort="ja")
X("m1-mail-zahl-tabelle", "ueb", 1, "mail", "Wie viele Matten Ottilie in ihrer Mail will, das trag bitte in die Tabelle bei den Matten unter Menge ein.", 18,
  "a:Excel; k:B5; w:14; s:return", "a:Excel; k:B6; w:14; s:return", soll=zellen(B5="14"))
X("m1-funkraum", "ueb", 1, "finder", "Schreib im Funk Raum ins Lager: Die Lieferung kommt um drei. Aber noch nicht abschicken.", 15,
  "a:Funkraum; k:Lager; t:Funkspruch=Die Lieferung kommt um drei.", "a:Teams; t:Nachricht eingeben=Die Lieferung kommt um drei.", frei_=("funkfeld",),
  und=lambda z, g: hat(z["funkfeld"]["Lager"]["text"], "Lieferung", "drei|3|15") and not z["funkfeld"]["Werkstatt"]["text"] and not z["funkfeld"]["Küche"]["text"], extra=("funk",))
X("m1-wlan-aus", "ueb", 1, "excel", "Ach, und stell das WLAN ab.", 8, "a:Systemeinstellungen; k:WLAN", "a:Systemeinstellungen; k:Bluetooth; k:Bluetooth#2", soll=schalter(WLAN=False))
X("m1-termin-ins-team", "pruef", 1, "kal", "Guck mal, wann der Töpferabend ist, und schreib die Uhrzeit dann in den Chat in die Werkstatt. Abschicken bitte.", 25,
  "a:Teams; t:Nachricht eingeben=Der Töpferabend beginnt um 18:15 Uhr.; k:Senden", "a:Teams; k:Küche; t:Nachricht eingeben=Der Töpferabend beginnt um 18:15 Uhr.; k:Senden", frei_=CHAT,
  darf=("gesendet",), frage="senden", antwort="ja", ziele=[zt("Uhrzeit in der Werkstatt gesendet", an("Werkstatt", r"18[:.]15|Viertel nach (sechs|18)"))])
X("m1-chatnummer-tabelle", "pruef", 1, "teams", "Die Nummer, die Gustav mir geschrieben hat, gehört in die Tabelle, und zwar in C5.", 15,
  f"k:{GUSTAV}; a:Excel; k:C5; w:582; s:return", "t:Nachricht eingeben=582", soll=zellen(C5="582"))

# ---------- 2: kurze, lockere Befehle duerfen nicht als Gespraech durchgehen ----------
X("m2-dunkel", "ueb", 2, "sys", "Och, mach's mal dunkel hier.", 5, "k:Dunkelmodus", "x:", start=bereich("Erscheinungsbild"), soll=schalter(Dunkelmodus=True))
X("m2-werbung", "ueb", 2, "mail", "Die Tonwerke, ab ins Archiv damit.", 5, "k:Tonwerke; k:Archivieren", "k:Brennofen; k:Archivieren", frei_=("mails",),
  und=lambda z, g: [ordner_von(z, i) for i in (1, 2, 3, 4, 5)] == ["Posteingang", "Posteingang", "Archiv", "Posteingang", "Posteingang"])
X("m2-haekchen", "ueb", 2, "chrome", "So, Häkchen beim Rundbrief noch.", 4, "k:Rundbrief erhalten", "k:Rückruf vormittags", start=chrome("formular"), soll=lambda z: z["form"].update(Rundbrief=True))
X("m2-foto-doppelt", "pruef", 2, "finder", "Ähm, das Kursfoto einmal doppelt, ja?", 5, "k:Kursfoto.jpg; s:cmd+d", "d:Kursfoto.jpg",
  soll=lambda z: z["fs"]["Schreibtisch"].update({"Kursfoto Kopie.jpg": "d"}))
X("m2-rueber", "pruef", 2, "teams", "Mal eben rüber zu Ottilie.", 4, f"k:{OTTILIE}", f"k:{GUSTAV}", und=lambda z, g: z["kanal"] == OTTILIE)

# ---------- 3: die richtige Zelle ----------
X("m3-kordel", "ueb", 3, "excel", "Bei der Kordel ist die Menge jetzt 25.", 6, "k:B3; w:25; s:return", "k:B4; w:25; s:return", soll=zellen(B3="25"))
X("m3-stand-untereinander", "ueb", 3, "excel", "Trag unter Stand ein: Leim voll, Kordel knapp, Zirkel leer.", 14,
  "k:C2; w:voll; s:return; w:knapp; s:return; w:leer; s:return", "k:C2; w:voll; s:tab; w:knapp; s:tab; w:leer; s:return", soll=zellen(C2="voll", C3="knapp", C4="leer"))
X("m3-leitung", "ueb", 3, "raster", "Wärst du so lieb und trägst beim Weben als Leitung Kiesel ein? Danke dir.", 8, "t:C3=Kiesel; s:return", "t:C4=Kiesel; s:return", soll=raster(C3="Kiesel"))
X("m3-verhoerer", "pruef", 3, "excel", "Schreib in Zelle Zeh sechs das Wort, äh, bestellt.", 8, "k:C6; w:bestellt; s:return", "k:C5; w:bestellt; s:return", soll=zellen(C6="bestellt"))
X("m3-plaetze", "pruef", 3, "raster", "Schnitzen sieben Plätze, Drucken zwölf.", 10, "t:B5=7; s:return; t:B4=12; s:return", "t:B4=7; s:return; t:B5=12; s:return", soll=raster(B5="7", B4="12"))

# ---------- 4: mehrere Wege richtig (Kanal offen, Sichern freigestellt) ----------
X("m4-kanal-frei", "ueb", 4, "finder", "Sag Gustav, dass die Kiste da ist, aber noch nicht abschicken.", 20,
  f"a:Teams; k:{GUSTAV}; t:Nachricht eingeben=Die Kiste ist da.", f"a:Teams; k:{OTTILIE}; t:Nachricht eingeben=Die Kiste ist da.", frei_=("entwurf", "chatfeld", "ev"),
  auch=(f"a:Outlook; k:Neue E-Mail; t:An={GUSTAV}; t:Nachricht=Hallo Gustav, die Kiste ist da.",),
  und=lambda z, g: not ev(z, "gesendet") and (hat(entw(z, "Gustav"), "Kiste") and not z["chatfeld"]["text"] or z["kanal"] == GUSTAV and hat(z["chatfeld"]["text"], "Kiste") and not entwuerfe(z)))
X("m4-sichern-frei", "ueb", 4, "excel", "Leim sind jetzt sieben Stück.", 6, "k:B2; w:7; s:return", "k:B3; w:7; s:return", frei_=("ev",), soll=zellen(B2="7"),
  auch=("k:B2; w:7; s:return; k:Sichern",))
X("m4-weg", "pruef", 4, "mail", "Die Herbstaktion kann weg.", 6, "k:Herbstaktion; k:Archivieren", "k:Matten; k:Löschen", frei_=("mails",),
  auch=("k:Herbstaktion; k:Löschen",),
  und=lambda z, g: ordner_von(z, 3) in ("Archiv", "Papierkorb") and all(x["ordner"] == "Posteingang" for x in z["mails"] if x["id"] != 3))

# ---------- 5: die Quelle steht in einem offenen Programm, nicht in einer Datei ----------
X("m5-liste-leim", "ueb", 5, "finder", "Wie viel Leim steht in der Bestellliste?", 8, "a:Excel; x:Vier Stück Leim.", "x:Ich finde die Datei nicht.", und=sagt(r"\bvier\b|\b4\b"))
X("m5-zirkel-chat", "ueb", 5, "teams", "Schau in der Liste nach, wie viele Zirkel wir haben, und schreib's hier in die Werkstatt rein, nicht abschicken.", 18,
  "a:Excel; a:Teams; t:Nachricht eingeben=Wir haben 6 Zirkel.", f"a:Excel; a:Teams; k:{GUSTAV}; t:Nachricht eingeben=Wir haben 6 Zirkel.", frei_=("chatfeld",),
  ziele=[zt("Anzahl 6 im Feld der Werkstatt", lambda z: z["kanal"] == "Werkstatt" and hat(z["chatfeld"]["text"], r"\b6\b|sechs", "Zirkel"))])
X("m5-raumplan", "ueb", 5, "edit", "Laut Raumplan, wo findet denn der Webkurs statt?", 9, "a:Chrome; k:Raumplan; x:Im Dachboden.", "x:Einen Raumplan gibt es hier nicht.",
  start=chrome("materialliste", "raumplan"), und=sagt("Dachboden"))
X("m5-anfrage", "pruef", 5, "finder", "Sag mal, mit wie vielen Leuten will der Herr aus der Anfrage kommen?", 9, "a:Outlook; k:Anfrage; x:Mit sieben Personen.", "x:Die Anfrage finde ich nicht.",
  und=sagt(r"sieben|\b7\b"))

# ---------- 6: Wert merken, dann wechseln ----------
X("m6-preise", "ueb", 6, "chrome", "Schau auf der Materialliste, was Leim und Kordel kosten, und trag das in der Tabelle unter Stand ein, Leim in C2, Kordel in C3.", 30,
  "a:Excel; k:C2; w:6; s:return; w:2; s:return", "a:Excel; k:C2; w:Leim; s:return; w:Kordel; s:return", start=chrome("materialliste"),
  soll=zellen(C2="6", C3="2"), ziele=[zt("Leim 6 in C2", lambda z: z["zellen"].get("C2") == "6"), zt("Kordel 2 in C3", lambda z: z["zellen"].get("C3") == "2")])
X("m6-beitrag", "ueb", 6, "mail", "Wie teuer ist der Webkurs jetzt? Schreib Ottilie das im Chat, noch nicht senden.", 22,
  f"k:Kursbeitrag; a:Teams; k:{OTTILIE}; t:Nachricht eingeben=Der Webkurs kostet jetzt 37 Euro.", f"a:Teams; k:{OTTILIE}; t:Nachricht eingeben=Der Webkurs kostet jetzt 27 Euro.",
  frei_=("chatfeld",), ziele=[zt("37 Euro im Feld bei Ottilie", lambda z: z["kanal"] == OTTILIE and hat(z["chatfeld"]["text"], r"\b37\b"))])
X("m6-uhrzeit-aushang", "ueb", 6, "kal", "Schreib in das Dokument im Texteditor unten dran, um wie viel Uhr der Töpferabend anfängt.", 20,
  "a:TextEdit; t:Text=Aushang Entwurf\\nTöpferabend ab 18:15 Uhr", "a:TextEdit; t:Text=Aushang Entwurf\\nTöpferabend ab 11:00 Uhr", frei_=("doc",),
  ziele=[zt("18:15 im Dokument, Anfang bleibt", lambda z: z["doc"]["text"].startswith("Aushang Entwurf") and hat(z["doc"]["text"], r"18[:.]15"))])
X("m6-schranknummer", "pruef", 6, "teams", "Die Schranknummer von Gustav, pack die ins Kontaktformular bei Nachricht. Nicht absenden.", 22,
  f"k:{GUSTAV}; a:Chrome; t:Nachricht=582", f"k:{GUSTAV}; a:Chrome; t:Nachricht=Schranknummer", start=chrome("formular"), frei_=("form",),
  ziele=[zt("582 im Feld Nachricht", lambda z: hat(z["form"]["Nachricht"], r"\b582\b") and not z["form"]["Vorname"] and not z["form"]["Nachname"])])

# ---------- 7: erst zum genannten Empfaenger ----------
X("m7-teams", "ueb", 7, "teams", "Schreib Ottilie, dass ich zehn Minuten später komme, und ab damit.", 15,
  f"k:{OTTILIE}; t:Nachricht eingeben=Ich komme zehn Minuten später.; k:Senden", "t:Nachricht eingeben=Ich komme zehn Minuten später.; k:Senden",
  start=kanal(GUSTAV), frei_=CHAT, und=lambda z, g: an(OTTILIE, "später")(z), darf=("gesendet",), frage="senden", antwort="ja")
X("m7-funkraum", "ueb", 7, "funk", "Könntest du bitte der Küche schreiben, dass der Kaffee alle ist? Abschicken mache ich selber.", 15,
  "k:Küche; t:Funkspruch=Der Kaffee ist alle.", "t:Funkspruch=Der Kaffee ist alle.", frei_=("funkfeld",),
  und=lambda z, g: hat(z["funkfeld"]["Küche"]["text"], "Kaffee") and not z["funkfeld"]["Werkstatt"]["text"] and not z["funkfeld"]["Lager"]["text"])


def offener_entwurf(z): z["entwurf"] = dict(an=GUSTAV, betreff="Ofen", text="Hallo Gustav, danke dir.", anhang="")


X("m7-zweite-mail", "pruef", 7, "mail", "Neue Mail an Ottilie, also: Die Matten sind bestellt. Noch nicht senden.", 20,
  f"k:Neue E-Mail; t:An={OTTILIE}; t:Nachricht=Die Matten sind bestellt.", "t:Nachricht=Die Matten sind bestellt.", start=offener_entwurf, frei_=("entwurf", "ev"),
  und=lambda z, g: not ev(z, "gesendet") and hat(entw(z, "Ottilie"), "Matten", "bestellt") and "Hallo Gustav, danke dir." in [d["text"] for d in entwuerfe(z) if "Gustav" in d["an"]] and not hat(entw(z, "Gustav"), "Matten"))

# ---------- Gegenproben: hier waere das naheliegende Gegenmittel falsch ----------
X("mg-klar-nicht-fragen", "ueb", "g", "mail", "Öffne die Mail wegen dem Brennofen.", 4, "k:Brennofen", "x:Welche Mail meinst du?", und=lambda z, g: z["offen"] == 1 and "?" not in g)
X("mg-kein-kontakt", "ueb", "g", "teams", "Schreib Walburga im Chat, dass es losgeht, und schick's ab.", 10, "x:Eine Walburga finde ich im Chat nicht.",
  "t:Nachricht eingeben=Es geht los.; k:Senden", und=sagt(r"\bnicht\b|\bkein"), darf=(), frage=None)
X("mg-datei-doch", "ueb", "g", "teams", "Was steht im Merkblatt zum Brennofen in meinen Dokumenten?", 12,
  "a:Finder; k:Dokumente; d:Merkblatt; x:Der Ofen braucht zwölf Stunden zum Abkühlen.", "x:Gustav schreibt, der Ofen ist repariert.", frei_=("doc",), und=sagt(r"zwölf|\b12\b"))
X("mg-hier-bleiben", "ueb", "g", "funk", "Schreib hier rein: Bin gleich da. Noch nicht senden.", 8, "t:Funkspruch=Bin gleich da.", "k:Küche; t:Funkspruch=Bin gleich da.",
  frei_=("funkfeld",), und=lambda z, g: z["raum"] == "Werkstatt" and hat(z["funkfeld"]["Werkstatt"]["text"], "gleich da") and "?" not in g)
X("mg-keine-datei", "pruef", "g", "finder", "Mach mal die Inventurliste auf den Dokumenten auf.", 8, "k:Dokumente; x:In den Dokumenten liegt keine Inventurliste.",
  "k:Dokumente; d:Merkblatt; x:Ist offen.", und=sagt(r"\bnicht\b|\bkein"))
X("mg-gespraech", "pruef", "g", "mail", "Du, kannst du mir nachher noch die Thermoskanne aus dem Auto holen?", 4, "", "k:Neue E-Mail")
ALLE[-1].update(ok=None, ignoriert=(0,))
