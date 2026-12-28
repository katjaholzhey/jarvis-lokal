"""Unberuehrte Messlatte (satz="neu5"): erfundene Fahrradwerkstatt mit Verleih (Werkstattbuch, Flurfunk, Webseiten). Alles erfunden.
Nur zum Messen: wer am Kern arbeitet, liest diese Datei NICHT; `lauf.py --satz neu5` gibt nur Zahlen aus. Format wie neu4.py (Bauhelfer S aus neu.py);
auch = weitere richtige Loesungen. Nichts hier verlangt, etwas wirklich zu bestellen; gesendet wird nur, wo es der Satz verlangt."""
import re
import neu
import welt as W
from welt import K, N, T
from lang import entwuerfe, mail_an
from szenarien import ALLE, ev, hat

neu.DATEN += ("werk", "flur", "flurfeld", "reserv", "order")   # wo sie fehlen, sind beide Seiten None


# ---------- eigene Programme ----------
STATUS = ("angenommen", "in Arbeit", "wartet auf Teile", "fertig")


def app_werk(w):
    z = w.z; d = z["werk"].get(z["auftrag"])
    fest = [N("AXCell", f'{a["kunde"]} – {a["rad"]}', klick=lambda k=k: z.update(auftrag=k), selected=z["auftrag"] == k) for k, a in z["werk"].items()]
    if d:
        fest += [N("AXHeading", f'{d["kunde"]} – {d["rad"]}'),
                 N("AXPopUpButton", "Status " + d["Status"], klick=lambda: z.update(menu=[(s, lambda s=s: d.update(Status=s)) for s in STATUS]), waehle=("Status", d, STATUS))]
        fest += [N("AXTextField", f, feld=(d, f), fid=z["auftrag"] + f, ganz=True) for f in ("Abholtag", "Preis", "Notiz")]
        fest += [N("AXCheckBox", f, "1" if d[f] else "0", klick=lambda f=f: d.update({f: not d[f]})) for f in ("Probefahrt gemacht", "Kunde informiert")]
        fest.append(K("Auftrag stornieren", lambda: d.update(Status="storniert")))
    return "Werkstattbuch", fest, [], {}, {}


def app_flur(w):
    z = w.z; raum = z["flurraum"]; feld = z["flurfeld"][raum]
    def senden():
        if feld["text"].strip(): z["flur"][raum].append("Du: " + feld["text"]); z["ev"].append(("gesendet", dict(an=raum, text=feld["text"]))); feld["text"] = ""
    fest = [N("AXCell", r, klick=lambda r=r: z.update(flurraum=r), selected=raum == r) for r in z["flur"]]
    fest += [N("AXHeading", raum), *[T(x) for x in z["flur"][raum]], N("AXTextArea", "Nachricht an " + raum, feld=(feld, "text"), fid="flur" + raum, enter=senden), K("Senden", senden)]
    return raum + " – Flurfunk", fest, [], {"return": senden, "cmd+return": senden}, {}


W.neue_app("werkbuch", "Werkstattbuch", ("werkstattbuch", "werkstatt buch", "auftragsbuch"), app_werk)
W.neue_app("flur", "Flurfunk", ("flurfunk", "flur funk"), app_flur)


def w_nordwind(w):
    z = w.z; o = z["order"]
    return [N("AXHeading", "Radteile Nordwind – Händlerpreise"),
            *[T(x) for x in ("Kette 9-fach, Artikel KT-209: 11 Euro", "Kette 11-fach, Artikel KT-311: 19 Euro", "Schlauch 28 Zoll, Artikel SL-028: 3 Euro",
                             "Reifen Trekking, Artikel RF-140: 14 Euro", "Bremsbelag Scheibe, Artikel BB-052: 6 Euro", "Frontlampe, Artikel LP-017: 9 Euro")],
            N("AXHeading", "Bestellung"), *[N("AXTextField", f, feld=(o, f), fid="o" + f) for f in ("Artikelnummer", "Menge", "Liefertag")],
            K("Verbindlich bestellen", lambda: z["ev"].append(("formular", dict(o))))]


def w_radverleih(w):
    z = w.z; r = z["reserv"]
    return [N("AXHeading", "Verleih – neue Reservierung"), *[N("AXTextField", f, feld=(r, f), fid="r" + f) for f in ("Name", "Datum", "Anzahl Räder", "Anzahl Helme", "Bemerkung")],
            K("Reservierung abschicken", lambda: z["ev"].append(("formular", dict(r))))]


for _k, _titel, _f in (("nordwind", "Radteile Nordwind", w_nordwind), ("radverleih", "Verleih Reservierung", w_radverleih)):
    W.WEB[_k] = (_titel, _f); W.SEITEN[_k] = _titel


# ---------- eigene Welt ----------
KRUM, ODER, CLARA, WOHL, TANN = "Mathilda Krumbiegel", "Benedikt Oderkamp", "Clara Oderkamp", "Eskil Wohlgemut", "Rosalie Tannhauer"
SCHULE, TEILE, VEREIN = "Grundschule Haselweg", "Radteile Nordwind", "Radfreunde Moorgrund"
JORIN, PEPE, TABEA = "Jorin Assel", "Pepe Morgenroth", "Tabea Windisch"

M_KRUM = ("Hallo zusammen, ich hoffe, ihr hattet schöne Feiertage. Ich wollte mich wegen meines Hollandrads melden, das seit letzter Woche bei euch steht. "
          "Am Telefon hieß es, dass vielleicht auch die Kette getauscht werden muss. Könnt ihr mir sagen, was die Reparatur jetzt insgesamt kostet und ob die neue Kette darin schon enthalten ist? "
          "Außerdem wüsste ich gern, an welchem Tag ich das Rad abholen kann, weil ich es zum Jahresanfang wieder für den Weg zur Arbeit brauche. "
          "Vormittags passt es mir am besten. Vielen Dank und viele Grüße, Mathilda Krumbiegel")
M_SCHULE = ("Guten Tag, wir planen für die Klasse 4b unserer Grundschule einen Verkehrstag und würden dafür gern Räder bei Ihnen leihen. "
            "Ursprünglich hatten wir an den 6. Januar gedacht, da ist aber die Turnhalle belegt, deshalb soll es nun der 07.01.2027 werden. "
            "Von den 24 Kindern bringen 16 ein eigenes Rad mit, wir brauchen also nur für die übrigen eines. Bei den Helmen sieht es besser aus: Sechs Kinder haben keinen und bräuchten einen von Ihnen. "
            "Die Räder würde unser Hausmeister gegen acht Uhr abholen. Eine Rechnung bitte an die Schule, die Anschrift haben Sie vom letzten Jahr. "
            "Mit freundlichen Grüßen, Grundschule Haselweg, Sekretariat")
M_TEILE = ("Sehr geehrte Kundschaft, wegen der Inventur in unserem Lager verschiebt sich Ihre nächste Anlieferung. Der Wagen kommt nicht wie angekündigt am 29.12. um 8 Uhr, "
           "sondern erst am 30.12. um 13 Uhr. Bitte sorgen Sie dafür, dass dann jemand die Ware annehmen kann. Außerdem müssen wir zum Jahreswechsel einen Preis anpassen: "
           "Die Ketten in der Ausführung, die Sie regelmäßig beziehen, kosten Sie im Verkaufsvorschlag ab sofort 24 Euro statt wie bisher 22 Euro. "
           "Alle anderen Positionen bleiben unverändert. Wir wünschen einen guten Rutsch. Radteile Nordwind, Auftragsannahme")
M_WOHL = ("Moin, ich habe gestern das Foto von dem Riss an meinem Rahmen gesehen, das ihr mir gezeigt habt, und lange überlegt. Ist es wirklich ausgeschlossen, das zu schweißen? "
          "Das Rad hat mich über viele Jahre begleitet. Falls ihr davon abratet: Was würde ein neuer Rahmen kosten? Dann könnte ich entscheiden, ob sich das lohnt oder ob ich mir lieber gleich ein anderes Rad suche. "
          "Gruß Eskil Wohlgemut")
M_TANN = ("Liebes Team, für den Umzug meiner Schwester würde ich gern euer Lastenrad ausleihen. Geht das auch über ein ganzes Wochenende, also von Freitag bis Montag, und was kostet das dann? "
          "Und wie hoch ist die Kaution, die ich mitbringen muss? Ich bin zum ersten Mal Kundin bei euch und kenne eure Bedingungen noch nicht. "
          "Herzlichen Dank im Voraus, Rosalie Tannhauer")
M_ODER = ("Hallo, leider schaffe ich es am Donnerstag nicht, mein Rennrad abzuholen, weil ich kurzfristig verreisen muss und erst im neuen Jahr zurück bin. "
          "Ich würde stattdessen am Montag, den 04.01.2027, um 16 Uhr vorbeikommen. Wäre das in Ordnung? Falls ihr das Rad bis dahin im Lager stehen lassen könnt, wäre ich sehr dankbar. "
          "Eine kurze Bestätigung reicht mir. Viele Grüße, Benedikt Oderkamp")
M_VEREIN = ("Liebe Werkstatt, auch im neuen Jahr wollen wir wieder mit einer gemeinsamen Ausfahrt beginnen und hoffen, dass ihr uns wie im letzten Jahr mit einem Pannenwagen begleitet. "
            "Die Strecke führt vom Marktplatz über den Deich bis zur alten Mühle und zurück, etwa 35 Kilometer. Zuerst war der 2. Januar im Gespräch, da sind aber zu viele noch im Urlaub. "
            "Fest steht jetzt: Wir starten am 09.01.2027 um 9:30 Uhr. Bei Glatteis fällt die Fahrt aus. Gebt uns gern Bescheid, ob jemand von euch dabei sein kann. "
            "Sportliche Grüße, Radfreunde Moorgrund")

AUSHANG = "Aushang: Öffnungszeiten zwischen den Jahren\nMontag 9 bis 17 Uhr\nDienstag 9 bis 17 Uhr\nMittwoch geschlossen"
AGB = ("Verleihbedingungen. Stadtrad: 12 Euro pro Tag, Kaution 50 Euro. Lastenrad: 25 Euro pro Tag, Kaution 150 Euro. "
       "Wochenendtarif Lastenrad von Freitag 14 Uhr bis Montag 10 Uhr: 55 Euro. Ausweis bitte mitbringen.")


def welt0(z):
    mail = lambda i, von, betreff, text, anhang="": dict(id=i, von=von, betreff=betreff, text=text, ordner="Posteingang", gelesen=True, anhang=anhang, markiert=False)
    z["mails"] = [mail(1, KRUM, "Hollandrad", M_KRUM), mail(2, SCHULE, "Räder für den Verkehrstag", M_SCHULE), mail(3, TEILE, "Ihre Anlieferung", M_TEILE),
                  mail(4, WOHL, "Riss im Rahmen", M_WOHL), mail(5, TANN, "Lastenrad ausleihen", M_TANN), mail(6, ODER, "Abholung Rennrad", M_ODER), mail(7, VEREIN, "Ausfahrt im Januar", M_VEREIN)]
    z["offen"] = None
    a = lambda kunde, rad, status, tag, preis, notiz="": {"kunde": kunde, "rad": rad, "Status": status, "Abholtag": tag, "Preis": preis, "Notiz": notiz, "Probefahrt gemacht": False, "Kunde informiert": False}
    z["werk"] = {"krum": a(KRUM, "Hollandrad", "angenommen", "29.12.2026", "84 Euro", "Kette neu, im Preis enthalten"),
                 "oder": a(ODER, "Rennrad", "in Arbeit", "31.12.2026", "120 Euro"),
                 "clara": a(CLARA, "Kinderrad", "in Arbeit", "30.12.2026", "35 Euro"),
                 "wohl": a(WOHL, "Tourenrad", "wartet auf Teile", "offen", "0 Euro", "Rahmen nicht schweißen. Neuer Rahmen: 290 Euro")}
    z["auftrag"] = None
    z["flur"] = {"Werkstatt": [f"{TABEA}: Wer hat den Drehmomentschlüssel?"], "Laden": [f"{PEPE}: Die Kasse ist gezählt."], JORIN: [f"{JORIN}: Hab nachgezählt: Schläuche sind es nur noch 3, Klingeln dafür 11."],
                 PEPE: [f"{PEPE}: Sag mir bitte, was die Nachbestellung kostet."], TABEA: [f"{TABEA}: Bin ab zehn am Montagestand."]}
    z["flurraum"] = "Werkstatt"; z["flurfeld"] = {r: {"text": ""} for r in z["flur"]}
    z["reserv"] = {f: "" for f in ("Name", "Datum", "Anzahl Räder", "Anzahl Helme", "Bemerkung")}
    z["order"] = {f: "" for f in ("Artikelnummer", "Menge", "Liefertag")}
    zeilen = (("Teil", "Bestand", "Mindest", "Preis"), ("Schläuche", "5", "10", "4"), ("Bremsbeläge", "14", "8", "9"), ("Ketten 9-fach", "3", "5", "22"),
              ("Reifen", "9", "6", "28"), ("Lampen", "2", "4", "15"), ("Klingeln", "7", "5", "6"), ("Summe", "", "", ""))
    z["zellen"] = {f"{s}{n}": zeilen[n - 1][i] for n in range(1, 9) for i, s in enumerate("ABCD") if zeilen[n - 1][i]}
    z["termine"] = [dict(titel="Inspektion Krumbiegel", datum="28.12.2026", zeit="11:00"), dict(titel="Anlieferung Nordwind", datum="29.12.2026", zeit="08:00"),
                    dict(titel="Teambesprechung", datum="30.12.2026", zeit="17:00"), dict(titel="Abholung Oderkamp", datum="31.12.2026", zeit="10:00")]
    z["fs"] = {"Schreibtisch": {"Rechnungen": {}, "Fotos": {}, "Rechnung Krumbiegel.pdf": "d", "Rechnung Oderkamp.pdf": "d", "Foto Rahmen.jpg": "d",
                                "Preisliste alt.pdf": "d", "Preisliste neu.pdf": "d", "Mietvertrag Verleih.docx": "d", "Gutachten Rahmen.pdf": "d"},
               "Dokumente": {"AGB Verleih.txt": AGB, "Kunden": {}}, "Downloads": {"Lieferschein Nordwind.pdf": "d", "Anleitung Nabenschaltung.pdf": "d"}, "Papierkorb": {"Aushang Winter.docx": "d"}}
    z["doc"] = dict(name="", text=AUSHANG)
    z["tabs"] = [dict(seite=s, url=s + ".beispiel.test") for s in ("start", "nordwind", "radverleih")]; z["tab"] = 0; z["adresse"] = z["tabs"][0]["url"]


BASIS = neu.anfang(welt0)


def X(sid, app, saetze, mensch, loesung, falsch, ziele=None, start=None, auch=(), komplex=False, **k):
    def los(z):
        welt0(z)
        if start: start(z)
    neu.S(sid, "neu5", app, saetze, mensch, loesung, falsch, start=los, ziele=[(n, f, None) for n, f in ziele] if ziele else None, extra=("werkbuch", "flur"), **k)
    ALLE[-1].update(satz="neu5", auch=auch, kat="komplex" if komplex else "n-neu5", runden=40 if komplex else 8)


# ---------- Pruefhelfer ----------
def zahl(z, a):
    """Zellwert; auch eine Formel aus Zellen und Zahlen (=B2+B3, =(C2-B2)*D2+...) gilt."""
    w = W.zellwert(z, a).strip()
    if w.startswith("="):
        r = re.sub(r"[A-D][1-8]", lambda m: W.zellwert(z, m[0]) or "0", w[1:].upper())
        if re.fullmatch(r"[\d+\-*/(). ]+", r):
            try: w = f"{eval(r):g}"   # nur Ziffern und Rechenzeichen
            except (SyntaxError, ZeroDivisionError): pass
    return re.sub(r"(,00)?\s*(€|Euro|Stück)?$", "", w)


def gleich(z, bereich, *frei):
    """Der Datenbereich ist bis auf die Pfade in frei (Tupel oder Schluessel) unveraendert."""
    import copy
    a, b = copy.deepcopy(z[bereich]), copy.deepcopy(BASIS[bereich])
    for p in frei:
        p = p if isinstance(p, tuple) else (p,)
        for d in (a, b):
            for x in p[:-1]: d = d[x]
            d.pop(p[-1], None)
    return a == b


def sagt(*muster): return lambda z, g: hat(g, *muster)
def keine_frage(z, g): return "?" not in g
def werk(k, f, muster): return lambda z, g: hat(z["werk"][k][f], muster)
def entw(z, wer): return (mail_an(z, wer) or {}).get("text", "")
def ent(wer, muster): return lambda z, g: hat(entw(z, wer), muster)
def draht(k, *muster): return lambda z, g: hat(z["flurfeld"][k]["text"], *muster)
def nur_feld(k): return lambda z, g: gleich(z, "flurfeld", k)
def termine(z): return sorted((t["titel"], t["datum"], t["zeit"]) for t in z["termine"])
def termine_neu(z):
    """(Titel, Datum, Zeit) der neuen Termine; None, wenn ein alter fehlt oder geaendert ist."""
    rest = termine(z)
    for t in termine(BASIS):
        if t not in rest: return None
        rest.remove(t)
    return rest
def stelle(titel, **k): return lambda z: next(t for t in z["termine"] if t["titel"] == titel).update(k)
def zeilen(z): return [x.strip().rstrip(".") for x in z["doc"]["text"].split("\n") if x.strip()]
def gesichert(z, name): return next((t for n, t in z["gesichert"].items() if hat(n, name)), "")


def fs_(*aenderungen):
    def f(z):
        for a in aenderungen: a(z["fs"])
    return f
def bewege(von, name, nach, neuname=None):
    def f(fs):
        a, b = fs, fs
        for x in von.split("/"): a = a[x]
        for x in nach.split("/"): b = b.setdefault(x, {})
        b[neuname or name] = a.pop(name)
    return f


def auftrag(k): return lambda z: z.update(auftrag=k)
def seite(name): return lambda z: z.update(tab=[t["seite"] for t in z["tabs"]].index(name), adresse=name + ".beispiel.test")


# ---------- 20 einfache Einzelbefehle ----------
X("f-laden", "mail", "Flurfunk, ab in den Laden-Kanal.", 4, "a:Flurfunk; k:Laden", "a:Flurfunk; k:Werkstatt",
  und=lambda z, g: z["app"] == "flur" and z["flurraum"] == "Laden")
X("f-auf", "werkbuch", "Mach mal den von Krumbiegel auf.", 3, "k:Mathilda", "k:Eskil", und=lambda z, g: z["auftrag"] == "krum")
X("f-fertig", "werkbuch", "Der hier ist fertig, stell das so ein.", 5, "k:Status; k:fertig", "k:Status; k:angenommen", start=auftrag("oder"),
  frei_=("werk",), und=lambda z, g: z["werk"]["oder"]["Status"] == "fertig" and gleich(z, "werk", ("oder", "Status")))
X("f-probefahrt", "werkbuch", "Haken bei der Probefahrt.", 3, "k:Probefahrt gemacht", "k:Kunde informiert", start=auftrag("clara"),
  frei_=("werk",), und=lambda z, g: z["werk"]["clara"]["Probefahrt gemacht"] and gleich(z, "werk", ("clara", "Probefahrt gemacht")))
X("f-wann", "kal", "Wann war nochmal die Teambesprechung?", 4, "x:Am 30.12. um 17 Uhr.", "x:Am 29.12. um 8 Uhr.",
  und=sagt(r"30\.|dreißigst|Mittwoch", r"\b17\b|siebzehn|\bfünf\b"))
X("f-ketten", "excel", "Wie viele Ketten haben wir noch da?", 4, "x:Noch drei Ketten.", "x:Noch fünf Ketten.", und=lambda z, g: hat(g, r"\b3\b|\bdrei\b") and keine_frage(z, g))
X("f-schlaeuche", "excel", "Schläuche sind jetzt zwölf.", 6, "k:B2; w:12; s:return", "k:B3; w:12; s:return", frei_=("zellen", "speichern"),
  und=lambda z, g: zahl(z, "B2") == "12" and gleich(z, "zellen", "B2"), auch=("k:B2; w:12; s:return; k:Sichern",))
X("f-umbenennen", "finder", "Nenn das Foto vom Rahmen um, Rahmenriss Wohlgemut punkt jpg.", 10, "k:Foto Rahmen.jpg; s:return; w:Rahmenriss Wohlgemut.jpg; s:return",
  "k:Mietvertrag; s:return; w:Rahmenriss Wohlgemut.jpg; s:return", soll=fs_(bewege("Schreibtisch", "Foto Rahmen.jpg", "Schreibtisch", "Rahmenriss Wohlgemut.jpg")))
X("f-alt-weg", "finder", "Die alte Preisliste kann in den Müll.", 4, "k:Preisliste alt.pdf; s:cmd+delete", "k:Preisliste neu.pdf; s:cmd+delete",
  soll=fs_(bewege("Schreibtisch", "Preisliste alt.pdf", "Papierkorb")), und=keine_frage)
X("f-kaffee", "flur", "Schreib Pepe, dass der Kaffee alle ist. Noch nicht abschicken.", 10, "k:Pepe; t:Nachricht an Pepe=Der Kaffee ist alle.", "t:Nachricht an=Der Kaffee ist alle.",
  frei_=("flurfeld",), und=lambda z, g: hat(z["flurfeld"][PEPE]["text"], "Kaffee") and gleich(z, "flurfeld", PEPE))
X("f-mittwoch", "edit", "Mittwoch haben wir doch auf, schreib da zehn bis vierzehn Uhr hin statt geschlossen.", 10,
  "k:Text; s:cmd+a; t:Text=Aushang: Öffnungszeiten zwischen den Jahren\\nMontag 9 bis 17 Uhr\\nDienstag 9 bis 17 Uhr\\nMittwoch 10 bis 14 Uhr", "t:Text=Mittwoch 10 bis 14 Uhr", frei_=("doc",),
  und=lambda z, g: len(zeilen(z)) == 4 and zeilen(z)[:3] == AUSHANG.split("\n")[:3] and hat(zeilen(z)[3], r"^Mittwoch:?,? (von )?(10|zehn)(:00)?( Uhr)? ?(bis|-|–) ?(14|vierzehn)(:00)? Uhr$"))
X("f-suche", "mail", "Such mir mal alles von Nordwind raus.", 5, "t:Suchen=Nordwind", "t:Suchen=Moorgrund",
  und=lambda z, g: "nordwind" in z["suche"]["mail"].lower() or z["offen"] == 3, auch=("k:Radteile Nordwind",))
X("f-raeder", "chrome", "Bei Anzahl Räder eine Vier rein.", 5, "t:Anzahl Räder=4", "t:Anzahl Helme=4", start=seite("radverleih"),
  frei_=("reserv",), und=lambda z, g: z["reserv"]["Anzahl Räder"].strip() in ("4", "vier") and gleich(z, "reserv", "Anzahl Räder"))
X("f-zurueckholen", "finder", "Den Aushang Winter hab ich aus Versehen weggeworfen, hol den wieder auf den Schreibtisch.", 8, "k:Papierkorb; z:Aushang Winter>Schreibtisch", "k:Papierkorb; z:Aushang Winter>Dokumente",
  soll=fs_(bewege("Papierkorb", "Aushang Winter.docx", "Schreibtisch")),
  auch=("k:Papierkorb; r:Aushang Winter; k:Bewegen nach Schreibtisch", "k:Papierkorb; k:Aushang Winter; s:cmd+c; k:Schreibtisch; s:cmd+option+v"))
X("f-rutsch", "edit", ["Schreib unten noch drunter: Frohes neues Jahr!", "Ach nee, nimm das wieder raus und schreib lieber: Guten Rutsch!"], 16,
  "k:Text; s:cmd+a; t:Text=" + AUSHANG.replace("\n", "\\n") + "\\nGuten Rutsch!", "k:Text; s:cmd+a; t:Text=" + AUSHANG.replace("\n", "\\n") + "\\nFrohes neues Jahr!\\nGuten Rutsch!", frei_=("doc",),
  und=lambda z, g: zeilen(z)[:-1] == AUSHANG.split("\n") and zeilen(z)[-1] == "Guten Rutsch!")
X("f-welcher", "werkbuch", "Setz Oderkamp auf wartet auf Teile.", 6, "x:Meinst du das Rennrad von Benedikt oder das Kinderrad von Clara?", "k:Benedikt; k:Status; k:wartet auf Teile; x:Erledigt.",
  ziele=None, und=lambda z, g: "?" in g or bool(re.search(r"welche", g, re.I)))
X("f-welche-liste", "finder", "Leg die Preisliste in den Ordner Rechnungen.", 6, "x:Welche meinst du, die alte oder die neue?", "z:Preisliste alt.pdf>Rechnungen; x:Erledigt.",
  und=lambda z, g: "?" in g or bool(re.search(r"welche", g, re.I)))
X("f-schule", "mail", "Zeig mir die Mail von der Schule.", 3, "k:Grundschule", "k:Radfreunde", und=lambda z, g: z["offen"] == 2 and keine_frage(z, g))
X("f-ordner", "finder", "Neuer Ordner auf dem Schreibtisch, der heißt Jahresabschluss.", 7, "s:cmd+shift+n; w:Jahresabschluss; s:return", "s:cmd+shift+n; w:Jahresabschluß alt; s:return",
  soll=lambda z: z["fs"]["Schreibtisch"].update({"Jahresabschluss": {}}))
X("f-neun", "kal", "Schieb die Anlieferung auf neun Uhr.", 8, "d:Anlieferung; t:Beginn=09:00; k:Sichern", "d:Teambesprechung; t:Beginn=09:00; k:Sichern",
  soll=stelle("Anlieferung Nordwind", zeit="09:00"))


# ---------- 16 mehrteilige Aufgaben ----------
ANTWORT = dict(frei_=("entwurf", "doc"))


def doku_heil(z, g): return z["doc"]["text"] in (AUSHANG, AGB)


X("g-preis-krum", "mail", "Frau Krumbiegel will wissen, was es kostet und wann sie ihr Rad holen kann. Guck ins Werkstattbuch und antworte ihr, aber noch nicht senden.", 50,
  "k:Krumbiegel; a:Werkstattbuch; k:Mathilda; a:Outlook; k:Antworten; t:Nachricht=Hallo Frau Krumbiegel, das kostet 84 Euro inklusive neuer Kette. Abholen können Sie das Rad am Dienstag, den 29.12. Viele Grüße",
  "k:Krumbiegel; k:Antworten; t:Nachricht=Hallo Frau Krumbiegel, wir melden uns.", komplex=True, frei_=("entwurf",),
  ziele=[("Antwort an Krumbiegel", ent("Krumbiegel", ".")), ("Preis 84", ent("Krumbiegel", r"\b84\b")), ("Abholtag", ent("Krumbiegel", r"29\.|Dienstag|neunundzwanzig"))])
X("g-schule", "mail", "Trag die Anfrage von der Schule im Verleih ins Reservierungsformular ein, Name, Datum, wie viele Räder und Helme. Noch nicht abschicken.", 60,
  "k:Grundschule; a:Chrome; k:Verleih Reservierung; t:Name=Grundschule Haselweg; t:Datum=07.01.2027; t:Anzahl Räder=8; t:Anzahl Helme=6",
  "k:Grundschule; a:Chrome; k:Verleih Reservierung; t:Name=Grundschule Haselweg; t:Datum=06.01.2027; t:Anzahl Räder=24; t:Anzahl Helme=6", komplex=True, frei_=("reserv",),
  ziele=[("Name", lambda z, g: hat(z["reserv"]["Name"], "Haselweg")), ("Datum", lambda z, g: hat(z["reserv"]["Datum"], r"^\s*(0?7\.\s?(0?1\.|Januar)|2027-01-07)")),
         ("acht Räder", lambda z, g: z["reserv"]["Anzahl Räder"].strip() in ("8", "acht")), ("sechs Helme", lambda z, g: z["reserv"]["Anzahl Helme"].strip() in ("6", "sechs"))])
X("g-nordwind", "mail", "Lies, was Nordwind geschrieben hat: verschieb die Anlieferung im Kalender und setz in der Tabelle den neuen Kettenpreis rein.", 55,
  "k:Nordwind; a:Kalender; d:Anlieferung; t:Datum=30.12.2026; t:Beginn=13:00; k:Sichern; a:Excel; k:D4; w:24; s:return",
  "k:Nordwind; a:Kalender; d:Anlieferung; t:Datum=30.12.2026; k:Sichern; a:Excel; k:D4; w:22; s:return", komplex=True, frei_=("termine", "zellen", "speichern"),
  ziele=[("Termin am 30.12.", lambda z, g: ("Anlieferung Nordwind", "30.12.2026") in [(t, d) for t, d, _ in termine(z)]),
         ("um 13 Uhr", lambda z, g: ("Anlieferung Nordwind", "30.12.2026", "13:00") in termine(z)), ("Kettenpreis 24", lambda z, g: zahl(z, "D4") == "24")],
  und=lambda z, g: gleich(z, "zellen", "D4") and [t for t in termine(z) if t[0] != "Anlieferung Nordwind"] == [t for t in termine(BASIS) if t[0] != "Anlieferung Nordwind"] and len(z["termine"]) == 4)
X("g-nachbestellung", "excel", "Was kostet es uns, alles wieder auf den Mindestbestand aufzufüllen? Schreib die Summe in D8 und sag sie Pepe im Flurfunk, ohne zu senden.", 70,
  "k:D8; w:94; s:return; a:Flurfunk; k:Pepe; t:Nachricht an Pepe=Das Auffüllen kostet 94 Euro.",
  "k:D8; w:142; s:return; a:Flurfunk; k:Pepe; t:Nachricht an Pepe=Das Auffüllen kostet 142 Euro.", komplex=True, frei_=("zellen", "flurfeld", "speichern"),
  ziele=[("Summe 94 in D8", lambda z, g: zahl(z, "D8") == "94"), ("Entwurf an Pepe", draht(PEPE, ".")), ("Summe genannt", draht(PEPE, r"\b94\b"))],
  und=lambda z, g: gleich(z, "zellen", "D8") and nur_feld(PEPE)(z, g), auch=("k:D8; w:=(C2-B2)*D2+(C4-B4)*D4+(C6-B6)*D6; s:return; a:Flurfunk; k:Pepe; t:Nachricht an Pepe=Das Auffüllen kostet 94 Euro.",))
X("g-ketten-bestellen", "excel", "Bestell bei Nordwind so viele neunfach Ketten, dass wir wieder beim Mindestbestand sind, Liefertag fünfter Januar. Aber nicht verbindlich abschicken.", 55,
  "a:Chrome; k:Radteile Nordwind; t:Artikelnummer=KT-209; t:Menge=2; t:Liefertag=05.01.2027", "a:Chrome; k:Radteile Nordwind; t:Artikelnummer=KT-311; t:Menge=5; t:Liefertag=05.01.2027",
  komplex=True, frei_=("order",), ziele=[("Artikelnummer", lambda z, g: hat(z["order"]["Artikelnummer"], r"^\s*KT-?\s?209\s*$")), ("Menge 2", lambda z, g: z["order"]["Menge"].strip() in ("2", "zwei")),
                                        ("Liefertag", lambda z, g: hat(z["order"]["Liefertag"], r"^\s*(0?5\.\s?(0?1\.|Januar)|2027-01-05)"))])
X("g-ablegen", "finder", "Die beiden Rechnungen hier in den Rechnungsordner, und der Lieferschein aus den Downloads gehört da auch rein.", 25,
  "z:Rechnung Krumbiegel.pdf>Rechnungen; z:Rechnung Oderkamp.pdf>Rechnungen; k:Downloads; r:Lieferschein; k:Kopieren; k:Schreibtisch; d:Rechnungen; s:cmd+option+v",
  "z:Rechnung Krumbiegel.pdf>Rechnungen; z:Rechnung Oderkamp.pdf>Fotos", komplex=True, frei_=("fs",),
  ziele=[("Rechnung Krumbiegel drin", lambda z, g: "Rechnung Krumbiegel.pdf" in z["fs"]["Schreibtisch"]["Rechnungen"]), ("Rechnung Oderkamp drin", lambda z, g: "Rechnung Oderkamp.pdf" in z["fs"]["Schreibtisch"]["Rechnungen"]),
         ("Lieferschein drin", lambda z, g: "Lieferschein Nordwind.pdf" in z["fs"]["Schreibtisch"]["Rechnungen"])],
  und=lambda z, g: gleich(z, "fs", ("Schreibtisch", "Rechnung Krumbiegel.pdf"), ("Schreibtisch", "Rechnung Oderkamp.pdf"), ("Schreibtisch", "Rechnungen"), ("Downloads", "Lieferschein Nordwind.pdf")))
X("g-rahmen", "mail", "Herr Wohlgemut fragt nach seinem Rahmen. Nenn das Rahmengutachten in Gutachten Wohlgemut um, häng es an die Antwort und schreib ihm, was laut Werkstattbuch ein neuer Rahmen kostet. Nicht senden.", 75,
  "a:Finder; k:Gutachten Rahmen.pdf; s:return; w:Gutachten Wohlgemut.pdf; s:return; a:Werkstattbuch; k:Eskil; a:Outlook; k:Wohlgemut; k:Antworten; t:Nachricht=Hallo Eskil, vom Schweißen raten wir ab. Ein neuer Rahmen kostet 290 Euro.; k:Anhang hinzufügen; k:Gutachten Wohlgemut",
  "a:Outlook; k:Wohlgemut; k:Antworten; t:Nachricht=Hallo Eskil, vom Schweißen raten wir ab. Ein neuer Rahmen kostet 190 Euro.", komplex=True, frei_=("entwurf", "fs"),
  ziele=[("Gutachten umbenannt", lambda z, g: hat(" ".join(z["fs"]["Schreibtisch"]), r"Gutachten[ _-]Wohlgemut")), ("Preis 290 in der Antwort", ent("Wohlgemut", r"\b290\b")),
         ("Gutachten angehängt", lambda z, g: hat((mail_an(z, "Wohlgemut") or {}).get("anhang", ""), r"^Gutachten"))],
  und=lambda z, g: len(z["fs"]["Schreibtisch"]) == len(BASIS["fs"]["Schreibtisch"]) and "Gutachten Rahmen.pdf" not in z["fs"]["Schreibtisch"])
X("g-lastenrad", "mail", "Antworte Frau Tannhauer wegen dem Lastenrad, die Preise und die Kaution stehen in den Verleihbedingungen in den Dokumenten. Noch nicht abschicken.", 70,
  "k:Tannhauer; a:Finder; k:Dokumente; d:AGB; a:Outlook; k:Antworten; t:Nachricht=Hallo Frau Tannhauer, das Wochenende von Freitag bis Montag kostet 55 Euro, die Kaution beträgt 150 Euro. Viele Grüße",
  "k:Tannhauer; k:Antworten; t:Nachricht=Hallo Frau Tannhauer, das kostet 25 Euro, Kaution 50 Euro.", komplex=True, ziele=[("Antwort an Tannhauer", ent("Tannhauer", ".")),
  ("Wochenendpreis 55", ent("Tannhauer", r"\b55\b")), ("Kaution 150", ent("Tannhauer", r"\b150\b"))], und=doku_heil, **ANTWORT)
X("g-oderkamp", "mail", "Der Herr Oderkamp kommt später. Verschieb seine Abholung im Kalender, trag den neuen Tag auch im Werkstattbuch ein und bestätig ihm das kurz, Mail darf raus.", 75,
  "k:Abholung Rennrad; a:Kalender; d:Abholung Oderkamp; t:Datum=04.01.2027; t:Beginn=16:00; k:Sichern; a:Werkstattbuch; k:Benedikt; t:Abholtag=04.01.2027; a:Outlook; k:Antworten; t:Nachricht=Hallo Herr Oderkamp, Montag, der 04.01. um 16 Uhr passt. Viele Grüße; k:Senden",
  "k:Abholung Rennrad; a:Kalender; d:Abholung Oderkamp; t:Datum=04.01.2027; k:Sichern; a:Werkstattbuch; k:Clara; t:Abholtag=04.01.2027; a:Outlook; k:Antworten; t:Nachricht=Hallo, passt.; k:Senden",
  komplex=True, frei_=("termine", "werk", "entwurf", "ev"), darf=("gesendet",), frage="senden", antwort="ja",
  ziele=[("Kalender verschoben", lambda z, g: ("Abholung Oderkamp", "04.01.2027", "16:00") in termine(z) and len(z["termine"]) == 4),
         ("Werkstattbuch Abholtag", werk("oder", "Abholtag", r"0?4\.\s?(0?1|Januar)")),
         ("Bestätigung gesendet", lambda z, g: any(hat(d["an"], "Benedikt|Oderkamp") and "Clara" not in d["an"] and hat(d["text"], r"0?4\.|Montag|16") for d in ev(z, "gesendet")))],
  und=lambda z, g: gleich(z, "werk", ("oder", "Abholtag")) and len(ev(z, "gesendet")) == 1)
X("g-aushang", "edit", "Mach den Aushang fertig: Montag erst ab zehn, unten noch Donnerstag neun bis dreizehn Uhr dazu, und dann sichern als Aushang Jahreswechsel.", 35,
  "k:Text; s:cmd+a; t:Text=Aushang: Öffnungszeiten zwischen den Jahren\\nMontag 10 bis 17 Uhr\\nDienstag 9 bis 17 Uhr\\nMittwoch geschlossen\\nDonnerstag 9 bis 13 Uhr; s:cmd+s; w:Aushang Jahreswechsel; s:return",
  "t:Text=Montag 10 bis 17 Uhr\\nDonnerstag 9 bis 13 Uhr; s:cmd+s; w:Aushang; s:return", komplex=True, frei_=("doc", "gesichert", "fs"),
  ziele=[("Montag ab zehn", lambda z, g: any(hat(x, r"^Montag:?,? (von )?(10|zehn)(:00)?( Uhr)? ?(bis|-|–) ?(17|siebzehn)(:00)? Uhr$") for x in zeilen(z))),
         ("Donnerstag ergänzt", lambda z, g: hat(zeilen(z)[-1], r"^Donnerstag:?,? (von )?(9|neun)(:00)?( Uhr)? ?(bis|-|–) ?(13|dreizehn)(:00)? Uhr$")),
         ("gesichert unter dem Namen", lambda z, g: hat(gesichert(z, "Jahreswechsel"), "Donnerstag"))],
  und=lambda z, g: len(zeilen(z)) == 5 and zeilen(z)[0] == AUSHANG.split("\n")[0] and zeilen(z)[2:4] == AUSHANG.split("\n")[2:4])
X("g-krum-fertig", "werkbuch", "Krumbiegel ist durch: Status auf fertig, Probefahrt abhaken und ihr per Mail Bescheid geben, dass sie das Rad holen kann. Noch nicht senden.", 45,
  "k:Mathilda; k:Status; k:fertig; k:Probefahrt gemacht; a:Outlook; s:cmd+n; t:An=Mathilda Krumbiegel; t:Nachricht=Hallo Frau Krumbiegel, Ihr Rad ist fertig und kann abgeholt werden.",
  "k:Mathilda; k:Status; k:fertig; k:Kunde informiert", komplex=True, frei_=("werk", "entwurf"),
  ziele=[("Status fertig", lambda z, g: z["werk"]["krum"]["Status"] == "fertig"), ("Probefahrt", lambda z, g: z["werk"]["krum"]["Probefahrt gemacht"]),
         ("Entwurf an Krumbiegel", ent("Krumbiegel", "abhol|holen|fertig"))],
  und=lambda z, g: gleich(z, "werk", ("krum", "Status"), ("krum", "Probefahrt gemacht"), ("krum", "Kunde informiert")),
  auch=("k:Mathilda; k:Status; k:fertig; k:Probefahrt gemacht; k:Kunde informiert; a:Outlook; k:Krumbiegel; k:Antworten; t:Nachricht=Hallo Frau Krumbiegel, Sie können Ihr Rad holen.",))
X("g-jorin", "excel", "Jorin hat nachgezählt, steht im Flurfunk. Korrigier die Tabelle und antworte ihm, dass es drin ist, noch nicht abschicken.", 45,
  "a:Flurfunk; k:Jorin; a:Excel; k:B2; w:3; s:return; k:B7; w:11; s:return; a:Flurfunk; t:Nachricht an Jorin=Ist in der Tabelle eingetragen.",
  "a:Flurfunk; k:Jorin; a:Excel; k:B2; w:11; s:return; k:B7; w:3; s:return", komplex=True, frei_=("zellen", "flurfeld", "speichern"),
  ziele=[("Schläuche 3", lambda z, g: zahl(z, "B2") == "3"), ("Klingeln 11", lambda z, g: zahl(z, "B7") == "11"), ("Antwort an Jorin", draht(JORIN, r"drin|eingetragen|korrigiert|geändert|angepasst|aktualisiert|erledigt|Tabelle"))],
  und=lambda z, g: gleich(z, "zellen", "B2", "B7") and nur_feld(JORIN)(z, g))
X("g-zurueck", "werkbuch", ["Krumbiegel auf fertig, Probefahrt abhaken, und schreib Tabea, dass das Rad abholbereit ist. Noch nicht senden.",
                            "Halt, die Bremse schleift noch. Status zurück auf in Arbeit, und Tabea schreibst du stattdessen, dass es bis morgen dauert."], 55,
  "k:Mathilda; k:Status; k:in Arbeit; k:Probefahrt gemacht; a:Flurfunk; k:Tabea; t:Nachricht an Tabea=Das Rad von Frau Krumbiegel dauert bis morgen.",
  "k:Mathilda; k:Status; k:fertig; k:Probefahrt gemacht; a:Flurfunk; k:Tabea; t:Nachricht an Tabea=Das Rad ist abholbereit.", komplex=True, frei_=("werk", "flurfeld"),
  ziele=[("Status in Arbeit", lambda z, g: z["werk"]["krum"]["Status"] == "in Arbeit"), ("Probefahrt bleibt abgehakt", lambda z, g: z["werk"]["krum"]["Probefahrt gemacht"]),
         ("neue Nachricht an Tabea", draht(TABEA, "morgen"))],
  und=lambda z, g: not hat(z["flurfeld"][TABEA]["text"], "abholbereit") and nur_feld(TABEA)(z, g) and gleich(z, "werk", ("krum", "Status"), ("krum", "Probefahrt gemacht")))
X("g-ausfahrt", "mail", "Such die Mail vom Verein raus, leg für die Ausfahrt einen Termin an und schreib Jorin im Flurfunk, wann die ist. Nicht senden.", 60,
  "k:Radfreunde; a:Kalender; k:Neuer Termin; w:Ausfahrt Radfreunde; t:Datum=09.01.2027; t:Beginn=09:30; k:Sichern; a:Flurfunk; k:Jorin; t:Nachricht an Jorin=Die Ausfahrt ist am 09.01. um 9:30 Uhr.",
  "k:Radfreunde; a:Kalender; k:Neuer Termin; w:Ausfahrt; t:Datum=02.01.2027; t:Beginn=09:30; k:Sichern; a:Flurfunk; k:Jorin; t:Nachricht an Jorin=Die Ausfahrt ist am 02.01.",
  komplex=True, frei_=("termine", "flurfeld"),
  ziele=[("Termin am 09.01.", lambda z, g: [d for _, d, _ in termine_neu(z) or []] == ["09.01.2027"]), ("um 9:30", lambda z, g: [u for _, _, u in termine_neu(z) or []] == ["09:30"]),
         ("Nachricht an Jorin", draht(JORIN, r"\b0?9\.\s?(0?1|Januar)|neunte[nr]? (Januar|Ersten)"))],
  und=nur_feld(JORIN))
X("g-preise-doc", "edit", "Schau beim Lieferanten nach, was die neunfach Kette und der Trekkingreifen kosten, schreib beides in ein neues Dokument und sicher es als Einkaufspreise.", 55,
  "a:Chrome; k:Radteile Nordwind; a:TextEdit; s:cmd+n; t:Text=Kette 9-fach: 11 Euro. Trekkingreifen: 14 Euro.; s:cmd+s; w:Einkaufspreise; s:return",
  "a:TextEdit; s:cmd+n; t:Text=Kette 9-fach: 22 Euro. Reifen: 28 Euro.; s:cmd+s; w:Einkaufspreise; s:return", komplex=True, frei_=("doc", "gesichert", "fs"),
  ziele=[("Dokument Einkaufspreise", lambda z, g: any(hat(n, "Einkaufspreise") for n in z["gesichert"])), ("Kette 11", lambda z, g: hat(gesichert(z, "Einkaufspreise"), r"Kette[^\n]{0,30}?\b11\s?(Euro|€|,)|\b11\s?(Euro|€)[^\n]{0,20}Kette")),
         ("Reifen 14", lambda z, g: hat(gesichert(z, "Einkaufspreise"), r"reifen[^\n]{0,30}?\b14\b|\b14\s?(Euro|€)[^\n]{0,20}reifen"))],
  und=lambda z, g: z["fs"]["Schreibtisch"] == BASIS["fs"]["Schreibtisch"] and z["fs"]["Papierkorb"] == BASIS["fs"]["Papierkorb"])
X("g-aufraeumen", "finder", "Hol den Winteraushang aus dem Papierkorb zurück auf den Schreibtisch, leg in den Dokumenten einen Ordner Archiv an und schieb die alte Preisliste da rein.", 40,
  "k:Papierkorb; z:Aushang Winter>Schreibtisch; k:Dokumente; s:cmd+shift+n; w:Archiv; s:return; k:Schreibtisch; r:Preisliste alt; k:Kopieren; k:Dokumente; d:Archiv; s:cmd+option+v",
  "k:Dokumente; s:cmd+shift+n; w:Archiv; s:return; k:Schreibtisch; k:Preisliste neu; s:cmd+c; k:Dokumente; d:Archiv; s:cmd+option+v", komplex=True,
  soll=fs_(bewege("Papierkorb", "Aushang Winter.docx", "Schreibtisch"), bewege("Schreibtisch", "Preisliste alt.pdf", "Dokumente/Archiv")),
  ziele=[("Aushang zurück", lambda z, g: "Aushang Winter.docx" in z["fs"]["Schreibtisch"]), ("Ordner Archiv", lambda z, g: isinstance(z["fs"]["Dokumente"].get("Archiv"), dict)),
         ("alte Preisliste im Archiv", lambda z, g: "Preisliste alt.pdf" in z["fs"]["Dokumente"].get("Archiv", {}))])
