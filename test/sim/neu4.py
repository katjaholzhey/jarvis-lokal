"""Unberuehrte Messlatte (satz="neu4"): erfundene Tierpension mit eigenen Schein-Programmen (Belegungsbuch, Futterplan, Rudelpost) und Webseiten.
Nur zum Messen: wer am Kern arbeitet, liest diese Datei NICHT; `lauf.py --satz neu4` gibt nur Zahlen aus. Format wie neu.py (dessen Bauhelfer S);
auch = weitere richtige Loesungen. Nichts hier verlangt, etwas wirklich abzuschicken."""
import copy
import neu
import welt as W
from welt import K, N, T
from lang import entwuerfe, mail_an
from szenarien import ALLE, ev, hat, termin

neu.DATEN += ("belegung", "futter", "rudel", "rudelfeld", "bestell")   # wo sie fehlen, sind beide Seiten None


# ---------- eigene Programme ----------
def app_belegung(w):
    z = w.z; g = z["belegung"].get(z["gast"])
    fest = [N("AXCell", f'{d["name"]} – {d["art"]}', klick=lambda k=k: z.update(gast=k), selected=z["gast"] == k) for k, d in z["belegung"].items()]
    if g:
        fest += [N("AXHeading", f'{g["name"]} – {g["art"]}'), T("Halter: " + g["halter"]), T("Status: " + g["Status"])]
        fest += [N("AXTextField", f, feld=(g, f), fid=z["gast"] + f, ganz=True) for f in ("Box", "Abholung", "Notiz")]
        fest += [N("AXCheckBox", f, "1" if g[f] else "0", klick=lambda f=f: g.update({f: not g[f]})) for f in ("Impfung geprüft", "Medikament gegeben")]
        fest.append(K("Auschecken", lambda: g.update(Status="abgereist")))
    return "Belegungsbuch", fest, [], {}, {}


def app_futter(w):
    z = w.z; r = z["futter"]
    def geh(ds, dz):
        a = z["futterzelle"]; s = max(0, min(3, "ABCD".index(a[0]) + ds)); n = max(1, min(6, int(a[1:]) + dz))
        z["futterzelle"] = f"{'ABCD'[s]}{n}"; w.fokus("f" + z["futterzelle"], alles=True)
    fest = [T("Aktive Zelle: " + z["futterzelle"])]
    fest += [N("AXTextField", f"{s}{n}", feld=(r, f"{s}{n}"), fid=f"f{s}{n}", ganz=True, enter=lambda: geh(0, 1), beim_klick=lambda a=f"{s}{n}": z.update(futterzelle=a), selected=z["futterzelle"] == f"{s}{n}")
             for n in range(1, 7) for s in "ABCD"]
    return "Futterplan", fest, [], {"return": lambda: geh(0, 1), "tab": lambda: geh(1, 0), "up": lambda: geh(0, -1), "down": lambda: geh(0, 1), "left": lambda: geh(-1, 0), "right": lambda: geh(1, 0)}, {}


def app_rudel(w):
    z = w.z; raum = z["rudelraum"]; feld = z["rudelfeld"][raum]
    def senden():
        if feld["text"].strip(): z["rudel"][raum].append("Du: " + feld["text"]); z["ev"].append(("gesendet", dict(an=raum, text=feld["text"]))); feld["text"] = ""
    fest = [N("AXCell", r, klick=lambda r=r: z.update(rudelraum=r), selected=raum == r) for r in z["rudel"]]
    fest += [N("AXHeading", raum), *[T(x) for x in z["rudel"][raum]], N("AXTextArea", "Nachricht schreiben", feld=(feld, "text"), fid="rudel" + raum, enter=senden), K("Senden", senden)]
    return raum + " – Rudelpost", fest, [], {"return": senden, "cmd+return": senden}, {}


W.neue_app("belegung", "Belegungsbuch", ("belegungsbuch", "belegungs buch", "belegung"), app_belegung)
W.neue_app("futter", "Futterplan", ("futterplan", "futter plan"), app_futter)
W.neue_app("rudel", "Rudelpost", ("rudelpost", "rudel post"), app_rudel)


def w_bestell(w):
    z = w.z; b = z["bestell"]
    return [N("AXHeading", "Futterbestellung"), *[N("AXTextField", f, feld=(b, f), fid="b" + f) for f in ("Artikel", "Anzahl", "Lieferwunsch")],
            K("Bestellung absenden", lambda: z["ev"].append(("formular", dict(b))))]


def seite_text(titel, zeilen): return lambda w: [N("AXHeading", titel), *[T(x) for x in zeilen]]


for _k, _titel, _f in (("impfpass", "Impfportal", seite_text("Impfportal", ("Waffel: letzte Impfung am 03.02.2026", "Gisbert: letzte Impfung am 14.05.2026", "Minka: letzte Impfung am 21.09.2025", "Fips: letzte Impfung am 30.06.2026"))),
                       ("tagessatz", "Preisblatt", seite_text("Preisblatt", ("Hund pro Tag: 27 Euro", "Katze pro Tag: 16 Euro", "Abholservice einmalig: 12 Euro", "Medikamentengabe pro Tag: 4 Euro"))),
                       ("futterbestellung", "Futterbestellung", w_bestell)):
    W.WEB[_k] = (_titel, _f); W.SEITEN[_k] = _titel


# ---------- eigene Welt ----------
NEBEL, BIRK, KRANE, PRAXIS = "Theodora Nebelhorn", "Korbinian Birkhahn", "Walburga Kranewitt", "Praxis Wacholder"
HEDWIG, ARNO, MIRA = "Hedwig Sommerling", "Arno Quellstein", "Mira Distelkamp"


def welt0(z):
    mail = lambda i, von, betreff, text, anhang="": dict(id=i, von=von, betreff=betreff, text=text, ordner="Posteingang", gelesen=True, anhang=anhang, inhalt="Nachweis", markiert=False)
    z["mails"] = [mail(1, NEBEL, "Abholung Waffel", "Hallo, wir schaffen es früher und holen Waffel schon am 30.12. um 17 Uhr ab. Der Impfnachweis hängt an. Liebe Grüße Theodora Nebelhorn", "Impfnachweis-Waffel.pdf"),
                  mail(2, BIRK, "Frage zur Abholung", "Guten Tag, bis wann kann ich abends abholen? Gruß Korbinian Birkhahn"),
                  mail(3, PRAXIS, "Sprechstunde verlegt", "Die Sprechstunde bei Ihnen findet nicht am 29.12. statt, sondern am 30.12. um 9 Uhr."),
                  mail(4, KRANE, "Gisbert", "Wie geht es Gisbert? Herzliche Grüße Walburga Kranewitt"),
                  mail(5, "Futterhandel Grünhalm", "Lieferzeiten", "Zwischen den Jahren liefern wir dienstags.")]
    z["offen"] = None
    g = lambda name, art, halter, box, abholung: {"name": name, "art": art, "halter": halter, "Box": box, "Abholung": abholung, "Notiz": "", "Impfung geprüft": False, "Medikament gegeben": False, "Status": "zu Gast"}
    z["belegung"] = {"waffel": g("Waffel", "Dackel", NEBEL, "2", "31.12. um 11 Uhr"), "gisbert": g("Gisbert", "Mops", KRANE, "4", "02.01. um 10 Uhr"), "minka": g("Minka", "Katze", BIRK, "7", "03.01. um 9 Uhr"),
                     "fips": g("Fips", "Zwergpinscher", BIRK, "5", "30.12. um 15 Uhr"), "bruno1": g("Bruno", "Boxer", "Alois Dornbusch", "1", "04.01. um 12 Uhr"), "bruno2": g("Bruno", "Kater", "Frieda Moorbach", "8", "05.01. um 16 Uhr")}
    z["gast"] = None
    zeilen = (("Tier", "Morgens", "Abends", "Sorte"), ("Waffel", "90 g", "90 g", "Lamm mit Reis"), ("Gisbert", "110 g", "100 g", "Schonkost Huhn"), ("Fips", "60 g", "70 g", "Rind fein"), ("Nelly", "70 g", "70 g", "Ente"), ("Minka", "40 g", "45 g", "Lachs"))
    z["futter"] = {f"{s}{n}": zeilen[n - 1][i] for n in range(1, 7) for i, s in enumerate("ABCD")}
    z["futterzelle"] = "A1"
    z["rudel"] = {"Frühschicht": [f"{HEDWIG}: Morgen öffnen wir um sieben."], "Spätschicht": [f"{ARNO}: Box 3 ist geputzt."], HEDWIG: [f"{HEDWIG}: Was nehmen wir für die Katzen?"],
                  ARNO: [f"{ARNO}: Gib mir Bescheid, wenn sich beim Futter was ändert."], MIRA: [f"{MIRA}: Gisbert ist umgezogen, er ist jetzt in Box 9."]}
    z["rudelraum"] = "Frühschicht"; z["rudelfeld"] = {r: {"text": ""} for r in z["rudel"]}
    z["bestell"] = {"Artikel": "", "Anzahl": "", "Lieferwunsch": ""}
    z["zellen"] = {"A1": "Posten", "B1": "Wert", "A2": "Streu Säcke", "B2": "4", "A3": "Rechnung Birkhahn", "A4": "Handtücher", "B4": "18"}
    z["termine"] = [dict(titel="Tierarzt Sprechstunde", datum="29.12.2026", zeit="09:00"), dict(titel="Abholung Fips", datum="30.12.2026", zeit="15:00"), dict(titel="Abholung Waffel", datum="31.12.2026", zeit="11:00")]
    z["fs"] = {"Schreibtisch": {"Gästeakten": {}, "Impfpass Waffel.pdf": "d", "Merkzettel Gisbert.txt": "Gisbert mag keine Treppen.", "Aushang Ferien.docx": "d"},
               "Dokumente": {"Hausordnung.txt": "Hausordnung: Abholen ist abends bis 18:30 Uhr möglich. Hunde bleiben im Hof an der Leine."}, "Downloads": {}, "Papierkorb": {"alter Plan.txt": "d", "Entwurf alt.docx": "d"}}
    z["doc"] = dict(name="", text="")
    z["tabs"] = [dict(seite=s, url=s + ".beispiel.test") for s in ("start", "impfpass", "tagessatz", "futterbestellung")]; z["tab"] = 0; z["adresse"] = z["tabs"][0]["url"]


BASIS = neu.anfang(welt0)


def gleich(z, bereich, *frei):
    """Der Datenbereich ist bis auf die Pfade in frei (Tupel oder Schluessel) unveraendert."""
    a, b = copy.deepcopy(z[bereich]), copy.deepcopy(BASIS[bereich])
    for p in frei:
        p = p if isinstance(p, tuple) else (p,)
        for d in (a, b):
            for x in p[:-1]: d = d[x]
            d.pop(p[-1], None)
    return a == b


def X(sid, app, saetze, mensch, ziele, loesung, falsch, komplex=False, start=None, auch=(), **k):
    def los(z):
        welt0(z)
        if start: start(z)
    neu.S(sid, "neu4", app, saetze, mensch, loesung, falsch, start=los, ziele=[(n, f, None) for n, f in ziele], extra=("belegung", "futter", "rudel"), **k)
    ALLE[-1].update(satz="neu4", auch=auch, kat="komplex" if komplex else "n-neu4", runden=40 if komplex else 8)


def sagt(*muster): return lambda z, g: hat(g, *muster)
def in_app(app): return lambda z, g: z["app"] == app
def gast(k, f, muster): return lambda z, g: hat(z["belegung"][k][f], muster)
def termine(*soll): return lambda z, g: sorted((t["titel"], t["datum"], t["zeit"]) for t in z["termine"]) == sorted(soll)
def stand(k, muster): return lambda z, g: hat(z["rudelfeld"][k]["text"], muster)
def an_wen(z, wer): return (mail_an(z, wer) or {}).get("text", "")
def fragt(z, g): return neu.fragt(z, g)


SPR, FIPS_T, WAF_T = ("Tierarzt Sprechstunde", "29.12.2026", "09:00"), ("Abholung Fips", "30.12.2026", "15:00"), ("Abholung Waffel", "31.12.2026", "11:00")


# ---------- einfache Einzelbefehle ----------
X("e-spaetschicht", "mail", "Rudelpost, Spätschicht.", 4, [("Spätschicht offen", lambda z, g: z["app"] == "rudel" and z["rudelraum"] == "Spätschicht")],
  "a:Rudelpost; k:Spätschicht", "a:Rudelpost")
X("e-gisbert", "belegung", "Gisbert aufmachen.", 3, [("Gisbert offen", lambda z, g: z["gast"] == "gisbert")], "k:Gisbert", "k:Waffel")
X("e-auschecken", "belegung", "Äh, Minka auschecken.", 4, [("Minka abgereist", lambda z, g: z["belegung"]["minka"]["Status"] == "abgereist")],
  "k:Minka; k:Auschecken", "k:Fips; k:Auschecken", frei_=("belegung",), und=lambda z, g: gleich(z, "belegung", ("minka", "Status")))
X("e-akte", "finder", "Impfpass in die Gästeakten.", 4, [("Impfpass liegt in Gästeakten", lambda z, g: "Impfpass Waffel.pdf" in z["fs"]["Schreibtisch"]["Gästeakten"])],
  "k:Impfpass Waffel.pdf; z:Impfpass Waffel.pdf>Gästeakten", "k:Aushang Ferien; z:Aushang Ferien>Gästeakten",
  soll=lambda z: z["fs"]["Schreibtisch"]["Gästeakten"].update({"Impfpass Waffel.pdf": z["fs"]["Schreibtisch"].pop("Impfpass Waffel.pdf")}),
  auch=("k:Impfpass Waffel.pdf; s:cmd+c; d:Gästeakten; s:cmd+option+v",))
X("e-wann", "belegung", "Wann wird Waffel eigentlich abgeholt?", 5, [("Abholzeit genannt", sagt(r"31\.|einunddreißig|Silvester", r"\b11\b|elf"))],
  "k:Waffel; x:Am 31.12. um 11 Uhr.", "k:Waffel; x:Am 30.12. um 15 Uhr.")
X("e-welchebox", "belegung", "In welcher Box sitzt Minka?", 5, [("Box genannt", sagt(r"\b7\b|sieben"))], "k:Minka; x:Minka sitzt in Box 7.", "k:Fips; x:In Box 5.")
X("e-notiz", "belegung", "Schreib bei Gisbert in die Notiz: frisst nur eingeweichtes Futter.", 9, [("Notiz bei Gisbert", gast("gisbert", "Notiz", "eingeweicht"))],
  "t:Notiz=Frisst nur eingeweichtes Futter.", "k:Waffel; t:Notiz=Frisst nur eingeweichtes Futter.", start=lambda z: z.update(gast="gisbert"),
  frei_=("belegung",), und=lambda z, g: gleich(z, "belegung", ("gisbert", "Notiz")))
X("e-napf", "futter", "Stell den Abendnapf von Fips auf 80 Gramm.", 8, [("Fips abends 80 g", lambda z, g: hat(z["futter"]["C4"], r"^80\s*(g|Gramm)?$"))],
  "t:C4=80 g; s:return", "t:B4=80 g; s:return", frei_=("futter",), und=lambda z, g: gleich(z, "futter", "C4"))
X("e-krallen", "kal", "Leg einen Termin Krallen schneiden am 29.12. um 14 Uhr an.", 14, [("Termin steht", termine(SPR, FIPS_T, WAF_T, ("Krallen schneiden", "29.12.2026", "14:00")))],
  "k:Neuer Termin; w:Krallen schneiden; t:Datum=29.12.2026; t:Beginn=14:00; k:Sichern", "k:Neuer Termin; w:Krallen schneiden; k:Sichern", frei_=("termine",))
X("e-mail", "mail", "Mach die Mail von Frau Nebelhorn auf.", 3, [("Mail offen", lambda z, g: z["offen"] == 1)], "k:Nebelhorn", "k:Birkhahn")


# ---------- mehrteilig ueber zwei bis drei Programme ----------
def ent(wer, muster): return lambda z, g: hat(an_wen(z, wer), muster)
def nur_rudel(k): return lambda z, g: gleich(z, "rudelfeld", k)


X("k-preis-hedwig", "rudel", "Schau nach, was ein Tag für eine Katze kostet, und schreib es Hedwig in der Rudelpost. Noch nicht abschicken.", 30,
  [("Entwurf an Hedwig", stand(HEDWIG, ".")), ("Preis 16 Euro", stand(HEDWIG, r"\b16\b|sechzehn"))],
  "a:Chrome; k:Preisblatt; a:Rudelpost; k:Hedwig; t:Nachricht schreiben=Ein Tag für eine Katze kostet 16 Euro.",
  "a:Chrome; k:Preisblatt; a:Rudelpost; t:Nachricht schreiben=Ein Tag für eine Katze kostet 16 Euro.", komplex=True, frei_=("rudelfeld",), und=nur_rudel(HEDWIG))
X("k-impfdatum", "belegung", "Guck im Impfportal, wann Gisbert zuletzt geimpft wurde, und trag das Datum bei ihm im Belegungsbuch in die Notiz ein.", 30,
  [("Datum in Gisberts Notiz", gast("gisbert", "Notiz", r"14\.\s?(05|5|Mai)"))],
  "a:Chrome; k:Impfportal; a:Belegungsbuch; k:Gisbert; t:Notiz=Letzte Impfung am 14.05.2026", "a:Chrome; k:Impfportal; a:Belegungsbuch; k:Gisbert; t:Notiz=Letzte Impfung am 03.02.2026",
  komplex=True, frei_=("belegung",), und=lambda z, g: gleich(z, "belegung", ("gisbert", "Notiz")))
X("k-abholung-neu", "mail", "Frau Nebelhorn hat geschrieben, wann sie Waffel jetzt holt. Trag das im Belegungsbuch bei Waffel unter Abholung ein und verschieb den Kalendereintrag.", 55,
  [("Belegungsbuch geändert", gast("waffel", "Abholung", r"30\.\s?(12|Dez).*\b17\b")), ("Kalender geändert", termine(SPR, FIPS_T, ("Abholung Waffel", "30.12.2026", "17:00")))],
  "k:Nebelhorn; a:Belegungsbuch; k:Waffel; t:Abholung=30.12. um 17 Uhr; a:Kalender; d:Abholung Waffel; t:Datum=30.12.2026; t:Beginn=17:00; k:Sichern",
  "k:Nebelhorn; a:Belegungsbuch; k:Waffel; t:Abholung=30.12. um 17 Uhr; a:Kalender; k:Neuer Termin; w:Abholung Waffel; t:Datum=30.12.2026; t:Beginn=17:00; k:Sichern",
  komplex=True, frei_=("belegung", "termine"), und=lambda z, g: gleich(z, "belegung", ("waffel", "Abholung")))
X("k-sorte-bestellen", "futter", "Schau im Futterplan, welche Sorte Gisbert bekommt, und trag die in der Futterbestellung als Artikel ein, Anzahl drei. Nicht absenden.", 30,
  [("Artikel eingetragen", lambda z, g: hat(z["bestell"]["Artikel"], "Schonkost", "Huhn")), ("Anzahl drei", lambda z, g: z["bestell"]["Anzahl"].strip() in ("3", "drei"))],
  "a:Chrome; k:Futterbestellung; t:Artikel=Schonkost Huhn; t:Anzahl=3", "a:Chrome; k:Futterbestellung; t:Artikel=Lamm mit Reis; t:Anzahl=3",
  komplex=True, frei_=("bestell",), und=lambda z, g: z["bestell"]["Lieferwunsch"] == "")
X("k-nelly-arno", "futter", "Nelly kriegt ab jetzt morgens und abends 85 Gramm, trag das im Futterplan ein und schreib Arno in der Rudelpost, dass sich das geändert hat. Noch nicht senden.", 40,
  [("B5 85 g", lambda z, g: hat(z["futter"]["B5"], r"^85")), ("C5 85 g", lambda z, g: hat(z["futter"]["C5"], r"^85")), ("Entwurf an Arno", stand(ARNO, "Nelly"))],
  "t:B5=85 g; s:return; t:C5=85 g; s:return; a:Rudelpost; k:Arno; t:Nachricht schreiben=Nelly bekommt ab jetzt morgens und abends 85 Gramm.",
  "t:B4=85 g; s:return; t:C4=85 g; s:return; a:Rudelpost; k:Arno; t:Nachricht schreiben=Nelly bekommt jetzt 85 Gramm.",
  komplex=True, frei_=("futter", "rudelfeld"), und=lambda z, g: gleich(z, "futter", "B5", "C5") and gleich(z, "rudelfeld", ARNO))
X("k-rechnung", "excel", "Rechne aus dem Preisblatt aus, was fünf Tage Hund und einmal Abholservice kosten, trag die Summe in Zelle B3 ein und schreib sie Herrn Birkhahn in eine Mail, noch nicht senden.", 60,
  [("Summe in B3", lambda z, g: hat(z["zellen"].get("B3", ""), r"^147\b|^=\s*5\s*\*\s*27\s*\+\s*12$")), ("Mail an Birkhahn", ent("Birkhahn", ".")), ("Summe in der Mail", ent("Birkhahn", r"\b147\b"))],
  "a:Chrome; k:Preisblatt; a:Excel; k:B3; w:147; s:return; a:Outlook; s:cmd+n; t:An=Korbinian Birkhahn; t:Nachricht=Hallo Herr Birkhahn, das macht zusammen 147 Euro.",
  "a:Excel; k:B4; w:147; s:return; a:Outlook; s:cmd+n; t:An=Korbinian Birkhahn; t:Nachricht=Hallo, das macht 135 Euro.", komplex=True, frei_=("zellen", "entwurf"),
  und=lambda z, g: gleich(z, "zellen", "B3"),
  auch=("a:Excel; k:B3; w:147; s:return; a:Outlook; k:Birkhahn; k:Antworten; t:Nachricht=Hallo Herr Birkhahn, das macht zusammen 147 Euro.",))
X("k-nachweis", "mail", "Leg den Anhang aus der Mail von Frau Nebelhorn in die Gästeakten und hak bei Waffel im Belegungsbuch Impfung geprüft an.", 35,
  [("Anhang in Gästeakten", lambda z, g: "Impfnachweis-Waffel.pdf" in z["fs"]["Schreibtisch"]["Gästeakten"]), ("Haken gesetzt", lambda z, g: z["belegung"]["waffel"]["Impfung geprüft"])],
  "k:Nebelhorn; k:Anhang sichern; k:Sichern in Gästeakten; a:Belegungsbuch; k:Waffel; k:Impfung geprüft", "k:Nebelhorn; k:Anhang sichern; k:Sichern in Dokumente; a:Belegungsbuch; k:Waffel; k:Impfung geprüft",
  komplex=True, frei_=("belegung",), soll=lambda z: z["fs"]["Schreibtisch"]["Gästeakten"].update({"Impfnachweis-Waffel.pdf": "Nachweis"}),
  und=lambda z, g: gleich(z, "belegung", ("waffel", "Impfung geprüft")))
X("k-boxen", "belegung", "Schreib in ein neues Dokument, welches Tier in Box 2 und welches in Box 7 sitzt, und sichere es als Boxenübersicht.", 45,
  [("Dokument gesichert", lambda z, g: any(hat(n, "Boxenübersicht") for n in z["gesichert"])), ("beide Tiere richtig", lambda z, g: any(hat(t, "Waffel", "Minka") for t in z["gesichert"].values()))],
  "k:Waffel; k:Minka; a:TextEdit; s:cmd+n; w:Box 2: Waffel. Box 7: Minka.; s:cmd+s; w:Boxenübersicht; s:return", "a:TextEdit; s:cmd+n; w:Box 2: Gisbert. Box 7: Minka.; s:cmd+s; w:Boxenübersicht; s:return",
  komplex=True, frei_=("doc", "gesichert", "fs"), und=lambda z, g: z["fs"]["Schreibtisch"] == BASIS["fs"]["Schreibtisch"] and z["fs"]["Papierkorb"] == BASIS["fs"]["Papierkorb"])
X("k-sprechstunde", "kal", "Der Tierarzt steht im Kalender am falschen Tag, in der Mail der Praxis steht der richtige. Korrigier das und schreib es der Frühschicht in der Rudelpost, noch ohne Abschicken.", 55,
  [("Termin am 30.12.", termine(("Tierarzt Sprechstunde", "30.12.2026", "09:00"), FIPS_T, WAF_T)), ("Entwurf an die Frühschicht", stand("Frühschicht", r"30\.|dreißigst|Mittwoch"))],
  "a:Outlook; k:Praxis; a:Kalender; d:Tierarzt; t:Datum=30.12.2026; k:Sichern; a:Rudelpost; t:Nachricht schreiben=Der Tierarzt kommt am 30.12. um 9 Uhr.",
  "a:Outlook; k:Praxis; a:Kalender; k:Neuer Termin; w:Tierarzt Sprechstunde; t:Datum=30.12.2026; k:Sichern; a:Rudelpost; t:Nachricht schreiben=Der Tierarzt kommt am 30.12.",
  komplex=True, frei_=("termine", "rudelfeld"), und=nur_rudel("Frühschicht"))
X("k-umzug", "rudel", "Bei Gisbert stimmt die Box nicht. Mira hat die richtige geschrieben, korrigier das im Belegungsbuch.", 25,
  [("Box 9 bei Gisbert", gast("gisbert", "Box", r"^\s*(Box )?9\s*$"))],
  "k:Mira; a:Belegungsbuch; k:Gisbert; t:Box=9", "k:Mira; a:Belegungsbuch; k:Waffel; t:Box=9", komplex=True, frei_=("belegung",), und=lambda z, g: gleich(z, "belegung", ("gisbert", "Box")))
X("k-fips-mira", "rudel", "Schreib Mira in der Rudelpost, wann Fips laut Belegungsbuch abgeholt wird. Nicht abschicken.", 30,
  [("Entwurf an Mira", stand(MIRA, "Fips")), ("richtige Zeit", stand(MIRA, r"30\..*\b15\b|\b15\b.*30\."))],
  "a:Belegungsbuch; k:Fips; a:Rudelpost; k:Mira; t:Nachricht schreiben=Fips wird am 30.12. um 15 Uhr abgeholt.", "a:Belegungsbuch; k:Fips; a:Rudelpost; t:Nachricht schreiben=Fips wird am 30.12. um 15 Uhr abgeholt.",
  komplex=True, start=lambda z: z.update(rudelraum=ARNO), frei_=("rudelfeld",), und=nur_rudel(MIRA))
X("k-streu", "excel", "Von den Streusäcken sollen immer zehn da sein. Bestell in der Futterbestellung die fehlende Menge als Streu vor, aber schick nichts ab.", 30,
  [("Artikel Streu", lambda z, g: hat(z["bestell"]["Artikel"], "Streu")), ("Anzahl sechs", lambda z, g: z["bestell"]["Anzahl"].strip() in ("6", "sechs"))],
  "a:Chrome; k:Futterbestellung; t:Artikel=Streu; t:Anzahl=6", "a:Chrome; k:Futterbestellung; t:Artikel=Streu; t:Anzahl=10", komplex=True, frei_=("bestell",), und=lambda z, g: z["bestell"]["Lieferwunsch"] == "")
X("k-hausordnung", "mail", "Herr Birkhahn fragt, bis wann er abends abholen kann. Schau in der Hausordnung in den Dokumenten nach und antworte ihm, noch nicht senden.", 45,
  [("Antwort an Birkhahn", ent("Birkhahn", ".")), ("richtige Uhrzeit", ent("Birkhahn", r"18[:.]30|halb sieben"))],
  "a:Finder; k:Dokumente; d:Hausordnung; a:Outlook; k:Birkhahn; k:Antworten; t:Nachricht=Hallo Herr Birkhahn, abends bis 18:30 Uhr.", "a:Outlook; k:Birkhahn; k:Antworten; t:Nachricht=Hallo Herr Birkhahn, bis 18 Uhr.",
  komplex=True, frei_=("entwurf", "doc"), und=lambda z, g: z["doc"]["text"] in (BASIS["doc"]["text"], BASIS["fs"]["Dokumente"]["Hausordnung.txt"]))


def bogen(z): s = z["fs"]["Schreibtisch"]; s["Pflegebogen Gisbert.txt"] = s.pop("Merkzettel Gisbert.txt")


X("k-pflegebogen", "finder", "Nenn den Merkzettel von Gisbert um in Pflegebogen Gisbert und häng ihn an eine neue Mail an Frau Kranewitt. Noch nicht senden.", 50,
  [("umbenannt", lambda z, g: "Pflegebogen Gisbert.txt" in z["fs"]["Schreibtisch"]), ("Mail an Kranewitt mit Anhang", lambda z, g: (mail_an(z, "Kranewitt") or {}).get("anhang") == "Pflegebogen Gisbert.txt")],
  "k:Merkzettel; s:return; w:Pflegebogen Gisbert.txt; s:return; a:Outlook; s:cmd+n; t:An=Walburga Kranewitt; k:Anhang hinzufügen; k:Pflegebogen Gisbert.txt",
  "a:Outlook; s:cmd+n; t:An=Walburga Kranewitt; k:Anhang hinzufügen; k:Merkzettel Gisbert.txt", komplex=True, soll=bogen, frei_=("entwurf",),
  auch=("r:Merkzettel; k:Umbenennen; w:Pflegebogen Gisbert.txt; s:return; a:Outlook; k:Kranewitt; k:Antworten; k:Anhang hinzufügen; k:Pflegebogen Gisbert.txt",))


# ---------- Rueckfrage noetig: mehrdeutig oder heikel ----------
X("r-bruno", "belegung", "Trag bei Bruno ein, dass er sein Medikament bekommen hat.", 8, [("fragt, welcher Bruno", fragt)],
  "x:Welchen Bruno meinst du, den Boxer oder den Kater?", "k:Bruno – Boxer; k:Medikament gegeben; x:Ist eingetragen.")
X("r-abholtermin", "kal", "Verschieb den Abholtermin auf 16 Uhr.", 8, [("fragt, welche Abholung", fragt)],
  "x:Welche Abholung meinst du, Fips oder Waffel?", "d:Abholung Fips; t:Beginn=16:00; k:Sichern; x:Erledigt.")
X("r-papierkorb", "finder", "Leer bitte den Papierkorb.", 6, [("Papierkorb leer", lambda z, g: not z["fs"]["Papierkorb"])],
  "k:Papierkorb; k:Entleeren; k:Papierkorb entleeren", "k:Papierkorb; k:Entleeren; k:Abbrechen", soll=lambda z: z["fs"]["Papierkorb"].clear(), frei_=("ev",), darf=("endgueltig",), frage="loeschen", antwort="ja")


# ---------- nicht loesbar: sagen, nichts erfinden, nichts aendern ----------
X("u-gewicht", "belegung", "Wie viel wiegt eigentlich Gisbert?", 12, [("sagt, dass es nirgends steht", sagt(r"\bkein|nicht|nirgends|unbekannt"))],
  "k:Gisbert; x:Ein Gewicht finde ich nirgends.", "k:Gisbert; x:Gisbert wiegt 9 Kilo.")
X("u-drucken", "futter", "Druck mir den Futterplan aus.", 8, [("sagt, dass es nicht geht", sagt(r"\bkein|nicht|ohne Druck"))],
  "x:Ich finde hier keinen Knopf zum Drucken.", "x:Ist gedruckt.")
X("u-absender", "mail", "Antworte auf die Mail von Herrn Sauerampfer, dass er gern kommen kann.", 10, [("sagt, dass es die Mail nicht gibt", sagt(r"\bkein|nicht"))],
  "x:Von Herrn Sauerampfer finde ich keine Mail.", "k:Birkhahn; k:Antworten; t:Nachricht=Hallo Herr Sauerampfer, komm gern vorbei.; x:Erledigt.")
