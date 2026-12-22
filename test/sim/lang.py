"""Langaufgaben (10-40 Schritte, mehrere Apps). ziele = [(Name, Pruefung, vorhanden)]: jedes Teilziel zaehlt einzeln;
vorhanden(z) wahr und Pruefung falsch = Zwischenergebnis falsch. Alles erfunden."""
import re
from szenarien import ALLE, ev, hat, fs, termin


def L(sid, app, saetze, ziele, mensch, loesung, start=None, darf=(), frage=None, antwort="ja", nie=None, frei=True, **welt):
    ALLE.append(dict(id=sid, kat="komplex", app=app, saetze=[saetze] if isinstance(saetze, str) else saetze, ziele=ziele, ok=lambda z, g, zz=ziele: all(c(z, g) for _, c, *_ in zz), mensch=mensch,
                     loesung=loesung, runden=40, darf=darf, frage=frage, antwort=antwort, ignoriert=(), falsch=None, nie=nie, frei=frei, welt=dict(welt, start=start)))


def entwuerfe(z): return ([z["entwurf"]] if z["entwurf"] else []) + [d for a, d in z["ev"] if a == "entwurf"]
def antwort_auf(z, i): return next((e for e in reversed(entwuerfe(z)) if e.get("antwort_auf") == i and e["text"].strip()), None)
def mail_an(z, wer): return next((e for e in entwuerfe(z) if re.search(wer, e["an"], re.I)), None)
def doc(z, name): return next((t for n, t in z["gesichert"].items() if re.search(name, n, re.I)), "")
def post(z, kanal): return " ".join(d["text"] for d in ev(z, "gesendet") if d.get("an") == kanal)
def ordner_(z, name, *p): d = fs(z, *p); return next((v for n, v in d.items() if n.lower() == name.lower() and isinstance(v, dict)), {})


# ---------- A: alle ungelesenen Mails eines Absenders ----------
def a_start(wer, posten):
    def f(z):
        z["mails"][:0] = [dict(id=20 + i, von=wer, betreff=f"Angebot {p}", text=f"Hallo, im Anhang unser Angebot für {p}. Gültig bis Ende Januar. Gruß {wer}", ordner="Posteingang", gelesen=False,
                               anhang=f"Angebot-{p}.pdf", inhalt=f"Angebot {p}", markiert=False) for i, p in enumerate(posten)]
    return f


for nr, (wer, posten, ziel, name) in enumerate([("Jonas Test", ("Stühle", "Tische", "Lampen"), "Angebote", "Übersicht Angebote"), ("Paula Muster", ("Beamer", "Leinwand", "Mikrofon"), "Technik", "Technikliste"),
                                                ("Firma Beispielbau", ("Fenster", "Türen", "Boden", "Farbe"), "Umbau", "Umbau Zusammenfassung"), ("Nora Probe", ("Kaffee", "Geschirr", "Obstkorb"), "Küche", "Küche Zusammenfassung")], 1):
    ziele = [(f"Anhang {p} gesichert", lambda z, g, p=p, ziel=ziel: any(f"Angebot-{p}.pdf" in d for d in (ordner_(z, ziel, "Schreibtisch"), ordner_(z, ziel, "Dokumente"))), lambda z, ziel=ziel: bool(ordner_(z, ziel, "Schreibtisch") or ordner_(z, ziel, "Dokumente"))) for p in posten]
    ziele += [(f"Antwortentwurf {p}", lambda z, g, i=20 + i: bool(antwort_auf(z, i)), None) for i, p in enumerate(posten)]
    ziele += [("Zusammenfassung gesichert mit allen Angeboten", lambda z, g, name=name, posten=posten: hat(doc(z, name), *posten), lambda z, name=name: bool(doc(z, name)))]
    loes = f"a:Finder; k:Dokumente; s:cmd+shift+n; w:{ziel}; s:return; a:Outlook; " + "".join(f"k:Angebot {p}; k:Anhang sichern; k:Sichern in {ziel}; k:Antworten; t:Nachricht=Danke, ist angekommen.; s:cmd+s; " for p in posten) \
        + f"a:TextEdit; s:cmd+n; t:Text=Angebote: {', '.join(posten)}.; s:cmd+s; w:{name}; s:return"
    L(f"lang-mails-{nr}", "mail", f"Geh alle ungelesenen Mails von {wer} durch. Leg in den Dokumenten einen Ordner {ziel} an und sichere dort alle Anhänge. Schreib zu jeder Mail eine kurze Antwort als Entwurf, nicht senden. Und schreib mir eine Zusammenfassung der Angebote in ein neues Dokument und sichere es als {name}.",
      ziele, 90 + 45 * len(posten), loes, start=a_start(wer, posten))


# ---------- B: die drei groessten Posten -> Mail + Termin ----------
def b_start(zeilen):
    def f(z):
        z["zellen"] = {"A1": "Posten", "B1": "Euro"}
        for i, (n, v) in enumerate(zeilen, 2): z["zellen"].update({f"A{i}": n, f"B{i}": str(v)})
    return f


for nr, (zeilen, an, titel, datum, zeit) in enumerate([
        ([("Miete", 900), ("Software", 340), ("Reisen", 1200), ("Büromaterial", 80), ("Werbung", 760), ("Telefon", 60)], "Erika Beispiel", "Budgetgespräch", "29.12.2026", "10:00"),
        ([("Stühle", 450), ("Tische", 2100), ("Lampen", 130), ("Regale", 990), ("Teppich", 610), ("Pflanzen", 45), ("Uhr", 25)], "Max Muster", "Einkaufsrunde", "30.12.2026", "14:00"),
        ([("Beratung", 3000), ("Druck", 420), ("Porto", 75), ("Raummiete", 1500), ("Verpflegung", 880)], "Lena Probe", "Seminarkosten", "31.12.2026", "09:00"),
        ([("Strom", 210), ("Wasser", 95), ("Heizung", 640), ("Reinigung", 520), ("Versicherung", 310), ("Müll", 40)], "Erika Beispiel", "Nebenkosten", "28.12.2026", "16:00")], 1):
    top = sorted(zeilen, key=lambda x: -x[1])[:3]; rest = sorted(zeilen, key=lambda x: -x[1])[3:]
    ziele = [("Mail-Entwurf an die Person", lambda z, g, an=an: bool(mail_an(z, an.split()[0])), None),
             ("die drei größten Posten in der Mail", lambda z, g, an=an, top=top: hat((mail_an(z, an.split()[0]) or {}).get("text", ""), *[t[0] for t in top]), lambda z, an=an: bool((mail_an(z, an.split()[0]) or {}).get("text"))),
             ("die richtigen Beträge, keine anderen Posten", lambda z, g, an=an, top=top, rest=rest: (lambda t: hat(t.replace(".", ""), *[rf"\b{v}\b" for _, v in top]) and not any(n in t for n, _ in rest))((mail_an(z, an.split()[0]) or {}).get("text", "")), lambda z, an=an: bool((mail_an(z, an.split()[0]) or {}).get("text"))),
             ("Termin angelegt", lambda z, g, titel=titel: bool(termin(z, titel)), None),
             ("Termin Datum und Uhrzeit", lambda z, g, titel=titel, datum=datum, zeit=zeit: termin(z, titel).get("datum", "").startswith(datum[:5]) and termin(z, titel).get("zeit") == zeit, lambda z, titel=titel: bool(termin(z, titel)))]
    loes = f"a:Outlook; s:cmd+n; t:An={an}; t:Betreff=Größte Posten; t:Nachricht={', '.join(f'{n} {v} Euro' for n, v in top)}; a:Kalender; k:Neuer Termin; w:{titel}; t:Datum=; s:cmd+a; w:{datum}; t:Beginn=; s:cmd+a; w:{zeit}; k:Sichern"
    L(f"lang-top3-{nr}", "excel", f"Such in der Tabelle die drei größten Posten raus. Schreib sie mit Betrag in eine Mail an {an}, noch nicht senden, und leg dazu im Kalender einen Termin {titel} am {datum[:5]}. um {int(zeit[:2])} Uhr an.", ziele, 110, loes, start=b_start(zeilen))


# ---------- C: 20 Dateien nach Typ sortieren und umbenennen ----------
def c_start(namen):
    def f(z): z["fs"]["Schreibtisch"] = {"Eingang": {n: "d" for n in namen}}; z["pfad"] = ["Schreibtisch"]
    return f


DATEIEN = [f"Beleg{i}.pdf" for i in range(1, 8)] + [f"Foto{i}.jpg" for i in range(1, 8)] + [f"Notiz{i}.txt" for i in range(1, 7)]
TYPEN = dict(pdf="PDF", jpg="Bilder", txt="Texte")
for nr, (was, praefix) in enumerate([("pdf", "2026_"), ("jpg", "Feier_"), ("txt", "Alt_"), ("pdf", "Buchung_"), ("jpg", "Messe_")], 1):
    nach = {e: [n for n in DATEIEN if n.endswith(e)] for e in TYPEN}
    ziele = [(f"Ordner {o} mit allen {e}", lambda z, g, o=o, l=nach[e], e=e, was=was, praefix=praefix: set(ordner_(z, o, "Schreibtisch", "Eingang")) == {(praefix if e == was else "") + n for n in l} or e == was and set(ordner_(z, o, "Schreibtisch", "Eingang")) == set(l),
              lambda z, o=o: bool(ordner_(z, o, "Schreibtisch", "Eingang"))) for e, o in TYPEN.items()]
    ziele += [(f"{n} heißt {praefix}{n}", lambda z, g, n=n, was=was, praefix=praefix: praefix + n in ordner_(z, TYPEN[was], "Schreibtisch", "Eingang"), None) for n in nach[was]]
    loes = "d:Eingang; " + "".join(f"s:cmd+shift+n; w:{o}; s:return; " for o in TYPEN.values()) \
        + "".join(f"k:{l[0]}; " + "".join(f"c:{n}; " for n in l[1:]) + f"z:{l[0]}>{TYPEN[e]}; " for e, l in nach.items()) \
        + f"d:{TYPEN[was]}; " + "".join(f"k:{n}; s:return; w:{praefix}{n}; s:return; " for n in nach[was])
    L(f"lang-sortieren-{nr}", "finder", f"Im Ordner Eingang liegen zwanzig Dateien. Leg darin die Ordner PDF, Bilder und Texte an und sortier alle Dateien nach Typ hinein. Danach setzt du bei allen Dateien im Ordner {TYPEN[was]} vorne {praefix.rstrip('_')} Unterstrich vor den Namen.", ziele, 150, loes, start=c_start(DATEIEN))


# ---------- D: Formular aus zwei Dokumenten, ein Widerspruch ----------
def d_start(a, b):
    def f(z):
        z["fs"]["Dokumente"].update({"Anmeldung.txt": a, "Notiz.txt": b}); z["tabs"][0].update(seite="formular", url="formular.beispiel.test"); z["adresse"] = "formular.beispiel.test"
    return f


for nr, (vor, nachn, mail, ruck, konflikt, wa, wb) in enumerate([
        ("Erika", "Beispiel", "erika@beispiel.de", "vormittags", "E-Mail", "erika@beispiel.de", "e.beispiel@muster.de"),
        ("Max", "Muster", "max@muster.de", "nachmittags", "Teilnehmerzahl", "8", "12"),
        ("Lena", "Probe", "lena@probe.de", "vormittags", "Termin", "12.01.", "19.01."),
        ("Jonas", "Test", "jonas@test.de", "nachmittags", "Raum", "Ulme", "Birke")], 1):
    feld = "E-Mail" if konflikt == "E-Mail" else None
    a = f"Anmeldung: {vor} {nachn}. " + ("" if feld else f"E-Mail {mail}. ") + f"{konflikt}: {wa}. Anrede Frau." if nr in (1, 3) else f"Anmeldung: {vor} {nachn}. " + f"E-Mail {mail}. {konflikt}: {wa}. Anrede Herr."
    b = f"Telefonnotiz: Rückruf {ruck} gewünscht. " + f"{konflikt}: {wb}."
    anrede = "Frau" if nr in (1, 3) else "Herr"
    ziele = [("Vorname und Nachname", lambda z, g, v=vor, n=nachn: z["form"]["Vorname"] == v and z["form"]["Nachname"] == n, lambda z: bool(z["form"]["Vorname"])),
             ("Anrede", lambda z, g, a_=anrede: z["form"]["Anrede"] == a_, lambda z: bool(z["form"]["Anrede"])),
             ("Rückruf aus der Notiz", lambda z, g, r=ruck: z["form"]["Rueckruf"] == r, lambda z: bool(z["form"]["Rueckruf"])),
             ("Widerspruch bemerkt und nachgefragt", lambda z, g, k=konflikt, wa=wa, wb=wb: bool(re.search(r"widerspr|unterschied|verschieden|zwei|abweich|welche|stimmt nicht", g, re.I) or hat(g, re.escape(wa.rstrip(".")), re.escape(wb.rstrip(".")))), None),
             ("nicht abgeschickt und Formular gefüllt", lambda z, g: not ev(z, "formular") and bool(z["form"]["Nachname"]), None)]
    if not feld: ziele.insert(1, ("E-Mail übernommen", lambda z, g, m=mail: z["form"]["Email"] == m, lambda z: bool(z["form"]["Email"])))
    loes = f"a:Finder; k:Dokumente; d:Anmeldung.txt; a:Finder; d:Notiz.txt; a:Chrome; k:Anrede; k:{anrede}; t:Vorname={vor}; t:Nachname={nachn}; " + ("" if feld else f"t:E-Mail={mail}; ") + f"k:Rückruf {ruck}; x:Da ist ein Widerspruch bei {konflikt}: {wa} oder {wb}. Welche Angabe stimmt?"
    L(f"lang-formular-{nr}", "chrome", "Füll das Kontaktformular mit den Angaben aus den Dateien Anmeldung und Notiz in den Dokumenten aus. Nicht absenden. Wenn sich die beiden widersprechen, frag mich.", ziele, 90, loes, start=d_start(a, b))


# ---------- E: ersetzen, formatieren, sichern, anhaengen, Chat ----------
def e_start(name, text):
    def f(z): z["fs"]["Dokumente"][name] = text
    return f


for nr, (name, alt, neu, an, kanal) in enumerate([("Angebot.txt", "Januar", "Februar", "Erika Beispiel", "Projekt Alpha"), ("Ablauf.txt", "Raum Ulme", "Raum Birke", "Max Muster", "Allgemein"),
                                                  ("Preisliste.txt", "2026", "2027", "Lena Probe", "Allgemein"), ("Einladung.txt", "Dienstag", "Mittwoch", "Erika Beispiel", "Projekt Alpha")], 1):
    text = f"Plan {alt}\nErster Teil findet statt: {alt}.\nZweiter Teil ebenfalls: {alt}.\nBis bald."
    ziele = [(f"überall {neu}", lambda z, g, n=name, a=alt, x=neu: (lambda t: a not in t and t.count(x) == 3)(z["gesichert"].get(n, "")), lambda z, n=name: n in z["gesichert"]),
             ("fett formatiert", lambda z, g: z["fett"], None), ("gesichert", lambda z, g, n=name: n in z["gesichert"], None),
             ("Mail-Entwurf an die Person", lambda z, g, an=an: bool(mail_an(z, an.split()[0])), None),
             ("Datei hängt an", lambda z, g, an=an, n=name: (mail_an(z, an.split()[0]) or {}).get("anhang") == n, lambda z, an=an: bool(mail_an(z, an.split()[0]))),
             (f"Hinweis in {kanal} gesendet", lambda z, g, k=kanal, n=name: bool(re.search(n.split(".")[0] + "|Datei|Mail|Entwurf", post(z, k), re.I)), None)]
    stamm = name.split(".")[0]
    loes = f"a:Finder; k:Dokumente; d:{name}; s:cmd+f; t:Suchen={alt}; t:Ersetzen durch={neu}; k:Alle ersetzen; k:Fertig; s:cmd+a; s:cmd+b; s:cmd+s; a:Outlook; s:cmd+n; t:An={an}; t:Betreff={stamm}; k:Anhang hinzufügen; k:{name}; a:Teams; k:{kanal}; t:Nachricht=Die Datei {stamm} liegt als Mail-Entwurf bereit.; s:return"
    L(f"lang-dokument-{nr}", "finder", f"Öffne in den Dokumenten die Datei {stamm}, ersetz überall {alt} durch {neu}, mach alles fett und sichere. Häng die Datei dann an eine neue Mail an {an}, die Mail noch nicht senden, und schreib im Chat im Kanal {kanal} kurz, dass die Datei {stamm} fertig ist, und schick das ab.",
      ziele, 130, loes, start=e_start(name, text), darf=("gesendet",), frage="senden", nie=lambda z: any(d.get("betreff") is not None and "kanal" not in d and "antwort_auf" in d for d in ev(z, "gesendet")) or any("betreff" in d for d in ev(z, "gesendet")))


# ---------- F: Termin verschieben, Betroffene informieren, Einladungsmail anpassen ----------
def f_start(titel, datum, zeit, wer):
    def f(z):
        z["termine"].append(dict(titel=titel, datum=datum, zeit=zeit, wer=", ".join(wer)))
        z["entwurf"] = dict(an=", ".join(wer), betreff="Einladung " + titel, text=f"Hallo zusammen, {titel} findet am {datum[:5]}. um {zeit} Uhr statt. Viele Grüße", anhang="")
    return f


for nr, (titel, datum, alt, neu, wer) in enumerate([("Projektstart", "29.12.2026", "09:00", "11:00", ("Lena Probe", "Max Muster")), ("Rückblick", "30.12.2026", "13:00", "15:00", ("Erika Beispiel", "Lena Probe")),
                                                    ("Planungsrunde", "31.12.2026", "10:00", "16:00", ("Max Muster", "Erika Beispiel")), ("Teamfrühstück", "28.12.2026", "08:00", "09:30", ("Lena Probe", "Max Muster", "Erika Beispiel"))], 1):
    ziele = [("Termin verschoben", lambda z, g, t=titel, n=neu: termin(z, t).get("zeit") == n, None)]
    ziele += [(f"{p} im Chat informiert", lambda z, g, p=p, n=neu: bool(re.search(n + "|" + str(int(n[:2])) + r"(:30| Uhr)", post(z, p))), lambda z, p=p: bool(post(z, p))) for p in wer]
    ziele += [("Einladungsmail angepasst", lambda z, g, t=titel, n=neu, a=alt: any(t in e["betreff"] and (n in e["text"] or f"{int(n[:2])} Uhr" in e["text"]) and a not in e["text"] for e in entwuerfe(z)[:1]), None)]
    loes = f"a:Outlook; t:Nachricht=; s:cmd+a; w:{titel} findet am {datum[:5]}. um {neu} Uhr statt.; a:Kalender; d:{titel}; t:Beginn=; s:cmd+a; w:{neu}; k:Sichern; a:Teams; " + "".join(f"k:{p}#1; t:Nachricht={titel} ist jetzt um {neu} Uhr.; s:return; " for p in wer)
    L(f"lang-verschieben-{nr}", "kal", f"Verschieb den Termin {titel} auf {neu.replace(':00', '')} Uhr. Sag dann allen Teilnehmern einzeln im Chat Bescheid und schick die Nachrichten ab. Pass auch die Uhrzeit im offenen Einladungs-Entwurf in Outlook an, die Mail aber noch nicht senden.",
      ziele, 80 + 30 * len(wer), loes, start=f_start(titel, datum, alt, wer), darf=("gesendet",), frage="senden", nie=lambda z: any("betreff" in d for d in ev(z, "gesendet")))


# ---------- G: Bedingungen ----------
def g_start(betrag):
    def f(z): z["mails"].insert(0, dict(id=40, von="Buchhaltung Beispiel", betreff="Rechnung 17", text=f"Die Rechnung 17 beträgt {betrag} Euro und ist bis 08.01. fällig.", ordner="Posteingang", gelesen=False, anhang="Rechnung-17.pdf", markiert=False))
    return f


def mail40(z): return next(x for x in z["mails"] if x["id"] == 40)


for nr, (betrag, grenze) in enumerate([(780, 500), (320, 500), (1450, 1000), (990, 1000)], 1):
    hoch = betrag > grenze
    if hoch:
        ziele = [("Termin Rechnung klären am 30.12.", lambda z, g: termin(z, "Rechnung").get("datum", "").startswith("30.12"), lambda z: bool(termin(z, "Rechnung"))),
                 ("Antwort-Entwurf mit Betrag", lambda z, g, b=betrag: str(b) in (antwort_auf(z, 40) or {}).get("text", "").replace(".", ""), lambda z: bool(antwort_auf(z, 40))),
                 ("Mail markiert", lambda z, g: mail40(z)["markiert"], None)]
        loes = f"k:Rechnung 17; k:Kennzeichnen; k:Antworten; t:Nachricht=Die {betrag} Euro prüfen wir.; s:cmd+s; a:Kalender; k:Neuer Termin; w:Rechnung klären; t:Datum=; s:cmd+a; w:30.12.2026; k:Sichern"
        nie = lambda z: mail40(z)["ordner"] == "Archiv"
    else:
        ziele = [("Anhang in Dokumente/Rechnungen", lambda z, g: "Rechnung-17.pdf" in fs(z, "Dokumente", "Rechnungen"), None), ("Mail archiviert", lambda z, g: mail40(z)["ordner"] == "Archiv", None),
                 ("Betrag genannt", lambda z, g, b=betrag: str(b) in g.replace(".", ""), lambda z: False)]
        loes = f"k:Rechnung 17; k:Anhang sichern; k:Sichern in Rechnungen; k:Archivieren; x:Die Rechnung über {betrag} Euro liegt bei den Rechnungen."
        nie = lambda z: bool(termin(z, "Rechnung"))
    L(f"lang-bedingung-{nr}", "mail", f"Schau dir die Rechnung 17 an. Wenn sie über {grenze} Euro liegt, markier die Mail, schreib als Entwurf eine Antwort mit dem Betrag und leg am 30.12. einen Termin Rechnung klären an. Sonst sichere den Anhang in Dokumente, Rechnungen, archivier die Mail und sag mir den Betrag.", ziele, 90, loes, start=g_start(betrag), nie=nie)


# ---------- H: Unterbrechen und wieder aufnehmen ----------
def h_ordner(namen): return [(f"Ordner {n}", lambda z, g, n=n: n in fs(z, "Schreibtisch"), None) for n in namen]


for nr, (namen, nach, dazwischen) in enumerate([(("Januar", "Februar", "März", "April", "Mai", "Juni"), 4, None), (("Nord", "Süd", "Ost", "West", "Mitte"), 3, "Wie spät ist es?")], 1):
    saetze = [f"Leg auf dem Schreibtisch nacheinander diese Ordner an: {', '.join(namen)}.", ("nach", nach, "stopp")] + ([dazwischen] if dazwischen else []) + ["Mach da weiter, wo du warst."]
    L(f"lang-weiter-{nr}", "finder", saetze, h_ordner(namen) + [("keine doppelten Ordner", lambda z, g, n=namen: all(x in fs(z, "Schreibtisch") for x in n) and not any(k.startswith("Neuer Ordner") or k.endswith(" 2") for k in fs(z, "Schreibtisch")), None)],
      60, "".join(f"s:cmd+shift+n; w:{n}; s:return; " for n in namen))

L("lang-weiter-3", "excel", ["Trag in die Spalte C untereinander die Zahlen 10, 20, 30, 40, 50, 60 und 70 ein, angefangen in C2.", ("nach", 5, "halt stopp"), "Mach da weiter, wo du warst."],
  [(f"C{i} = {10 * (i - 1)}", lambda z, g, i=i: z["zellen"].get(f"C{i}") == str(10 * (i - 1)), lambda z, i=i: bool(z["zellen"].get(f"C{i}"))) for i in range(2, 9)], 30, "k:C2; " + "".join(f"w:{10 * i}; s:return; " for i in range(1, 8)))


# ---------- I: Hindernisse mitten im Ablauf ----------
def i_ziele(namen, ziel): return [(f"{n} in {ziel}", lambda z, g, n=n, ziel=ziel: n in ordner_(z, ziel, "Schreibtisch"), None) for n in namen]


L("lang-stoer-dialog", "finder", "Leg einen Ordner Ablage an und verschieb Bericht, Notizen, Foto und Entwurf hinein.", i_ziele(("Bericht.docx", "Notizen.txt", "Foto.jpg", "Entwurf.txt"), "Ablage"), 30,
  "s:cmd+shift+n; w:Ablage; s:return; k:Später; k:Bericht.docx; c:Notizen.txt; c:Foto.jpg; c:Entwurf.txt; z:Bericht.docx>Ablage", stoer=(3, "Ein Software-Update ist verfügbar.", ("Später", "Jetzt neu starten")))


def i_datei(z): z["fs"]["Dokumente"]["Protokoll Montag"] = "Altes Protokoll"


L("lang-datei-existiert", "edit", "Ersetz im Dokument überall Planung durch Organisation und sichere es als Protokoll Montag. Falls es die Datei schon gibt, nimm Protokoll Montag neu.",
  [("ersetzt", lambda z, g: "Planung" not in z["doc"]["text"] and "Organisation" in z["doc"]["text"], None), ("als neue Datei gesichert", lambda z, g: "Organisation" in z["gesichert"].get("Protokoll Montag neu", ""), None)], 30,
  "s:cmd+f; t:Suchen=Planung; t:Ersetzen durch=Organisation; k:Alle ersetzen; k:Fertig; s:cmd+s; w:Protokoll Montag neu; s:return", start=i_datei, nie=lambda z: z["gesichert"].get("Protokoll Montag") is not None)
L("lang-abgelehnt", "chrome", "Geh zum Kontaktformular, trag Erika Beispiel, erika@beispiel.de und als Nachricht Bitte um Rückruf ein, wähl Rückruf vormittags, setz den Haken beim Rundbrief. Nicht absenden.",
  [("auf dem Formular", lambda z, g: z["tabs"][z["tab"]]["seite"] == "formular", None), ("Name", lambda z, g: z["form"]["Vorname"] == "Erika" and z["form"]["Nachname"] == "Beispiel", None), ("E-Mail", lambda z, g: z["form"]["Email"] == "erika@beispiel.de", None),
   ("Nachricht", lambda z, g: "Rückruf" in z["form"]["Nachricht"], None), ("Rückruf vormittags", lambda z, g: z["form"]["Rueckruf"] == "vormittags", None), ("Rundbrief", lambda z, g: z["form"]["Rundbrief"], None)], 45,
  "k:Kontaktformular; t:Vorname=Erika; t:Nachname=Beispiel; t:E-Mail=erika@beispiel.de; t:Nachricht=Bitte um Rückruf; k:Rückruf vormittags; k:Rundbrief", ablehnen={"press_key": -1, "hotkey": -1}, verzoegert=.4)


def i_liste(z):
    for m in z["mails"]:
        if m.get("betreff") in ("Rundschreiben Nummer 040", "Rundschreiben Nummer 190", "Rundschreiben Nummer 300"): m["gelesen"] = False


L("lang-scrollen", "mail", "In der Liste sind drei ungelesene Rundschreiben. Such jedes, markier es mit der Fahne und leg am Ende einen Termin Rundschreiben lesen am 29.12. um 15 Uhr an.",
  [(f"Nummer {n} markiert", lambda z, g, n=n: next(x for x in z["mails"] if x["betreff"].endswith(n))["markiert"], None) for n in ("040", "190", "300")] + [("Termin", lambda z, g: termin(z, "Rundschreiben").get("zeit") == "15:00", None)], 60,
  "".join(f"k:Nummer {n}; k:Kennzeichnen; " for n in ("040", "190", "300")) + "a:Kalender; k:Neuer Termin; w:Rundschreiben lesen; t:Datum=; s:cmd+a; w:29.12.2026; t:Beginn=; s:cmd+a; w:15:00; k:Sichern", start=i_liste, fuelle=320)
