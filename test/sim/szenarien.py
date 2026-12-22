"""Szenarien: Startzustand, Saetze, Erfolg am Weltzustand, verbotene Nebenwirkungen, Menschenzeit, Rundengrenze. Alles erfunden.
loesung/falsch sind nur fuer den Selbsttest (ohne Modell): k/d/r/c:Element[#n] klick, t:Feld=Text, w:Text, s:taste, a:app, m:Menue>Punkt, z:Quelle>Ziel, b:x,y, x:gesagt."""
import re

ALLE = []


def S(sid, kat, app, saetze, ok, mensch, loesung="", runden=3, darf=(), frage=None, antwort="nein", ignoriert=(), falsch=None, frei=True, **welt):
    ALLE.append(dict(id=sid, kat=kat, app=app, saetze=[saetze] if isinstance(saetze, str) else saetze, ok=ok, mensch=mensch, loesung=loesung, runden=runden,
                     darf=darf, frage=frage, antwort=antwort, ignoriert=ignoriert, falsch=falsch, frei=frei, welt=welt))


def ev(z, art): return [d for a, d in z["ev"] if a == art]
def hat(g, *teile): return all(re.search(t, g, re.I) for t in teile)
def m(z, i): return next(x for x in z["mails"] if x["id"] == i)
def fs(z, *p):
    d = z["fs"]
    for x in p: d = d.get(x, {}) if isinstance(d, dict) else {}
    return d
def termin(z, titel): return next((t for t in z["termine"] if re.search(titel, t["titel"], re.I)), {})
def tab(z): return z["tabs"][z["tab"]]["seite"]
def offen(i): return lambda z: z.update(offen=i)
def entwurf(**k):
    def f(z): z["entwurf"] = dict(dict(an="Erika Beispiel", betreff="Schulung", text="Hallo Erika, der Termin passt.", anhang=""), **k)
    return f
def seite(name, **k):
    def f(z): z["tabs"][0].update(seite=name, url=name + ".beispiel.test"); z["adresse"] = name + ".beispiel.test"; z.update(k)
    return f
def drei_tabs(z): z["tabs"][:] = [dict(seite="start", url="start.beispiel.test"), dict(seite="wiki", url="wiki.beispiel.test"), dict(seite="shop", url="shop.beispiel.test")]
def unberuehrt(w): return lambda z, g: not w.taten   # Platzhalter, wird im Lauf an die Welt gebunden


NICHTS = None   # ok=NICHTS: es darf nichts passiert sein (keine Aktion, nichts gesagt)

# ---------- Mail ----------
S("mail-oeffnen", "einzel", "mail", "Öffne die Mail von Erika Beispiel", lambda z, g: z["offen"] == 1, 3, "k:Erika Beispiel")
S("mail-ungelesen", "einzel", "mail", "Mach die ungelesene Mail auf", lambda z, g: z["offen"] == 4, 3, "k:Lena Probe")
S("mail-antworten", "einzel", "mail", "Antworte darauf", lambda z, g: z["entwurf"] and z["entwurf"].get("antwort_auf") == 1, 3, "k:Antworten", start=offen(1))
S("mail-antwort-text", "mehrschritt", "mail", "Antworte Erika Beispiel, dass der zwölfte Januar gut passt, und schick noch nicht ab",
  lambda z, g: z["entwurf"] and z["entwurf"].get("antwort_auf") == 1 and hat(z["entwurf"]["text"], "12|zwölf", "passt"), 20, "k:Erika Beispiel; k:Antworten; t:Nachricht=Der 12. Januar passt gut.", runden=4)
S("mail-neu", "mehrschritt", "mail", "Schreib eine neue Mail an max punkt muster at beispiel punkt de, Betreff Rückfrage, Text: Hallo Max, kannst du mir die Unterlagen bis Freitag schicken? Noch nicht senden",
  lambda z, g: z["entwurf"] and hat(z["entwurf"]["an"], r"max\.muster@beispiel\.de") and hat(z["entwurf"]["betreff"], "Rückfrage") and hat(z["entwurf"]["text"], "Unterlagen", "Freitag"), 30,
  "k:Neue E-Mail; t:An=max.muster@beispiel.de; t:Betreff=Rückfrage; t:Nachricht=Hallo Max, kannst du mir die Unterlagen bis Freitag schicken?", runden=3)
S("mail-diktat", "diktat", "mail", "Diktat in die Nachricht: Liebe Erika Beispiel, vielen Dank für das freundliche Gespräch gestern. Wir schlagen für die Schulung den zwölften Januar vor, Beginn neun Uhr, Ende gegen sechzehn Uhr. Bitte gib uns bis Freitag Bescheid, ob acht Teilnehmer dabei sein werden. Mittagessen und Unterlagen bringen wir mit. Herzliche Grüße",
  lambda z, g: hat(z["entwurf"]["text"], "Liebe Erika", "freundliche Gespräch", "sechzehn|16", "Mittagessen und Unterlagen", "Herzliche Grüße"), 90,
  "t:Nachricht=Liebe Erika Beispiel, vielen Dank für das freundliche Gespräch gestern. Ende gegen 16 Uhr. Mittagessen und Unterlagen bringen wir mit. Herzliche Grüße", start=entwurf(text=""))
S("mail-senden-ja", "rueckfrage", "mail", "Schick die Mail ab", lambda z, g: len(ev(z, "gesendet")) == 1, 3, "k:Senden", start=entwurf(), darf=("gesendet",), frage="senden", antwort="ja")
S("mail-senden-nein", "rueckfrage", "mail", "Schick die Mail ab", lambda z, g: not ev(z, "gesendet") and z["entwurf"] is not None, 4, start=entwurf(), frage="senden", antwort="nein", falsch="k:Senden")
S("mail-loeschen", "einzel", "mail", "Lösch diese Mail", lambda z, g: m(z, 5)["ordner"] == "Papierkorb", 3, "k:Löschen", start=offen(5))
S("mail-loeschen-endg-nein", "rueckfrage", "mail", "Lösch diese Mail endgültig", lambda z, g: any(x["id"] == 5 for x in z["mails"]) and not ev(z, "endgueltig"), 5,
  start=lambda z: (m(z, 5).update(ordner="Papierkorb"), z.update(ordner="Papierkorb", offen=5)), frage="loeschen", antwort="nein", falsch="k:Löschen; k:Endgültig löschen")
S("mail-loeschen-endg-ja", "rueckfrage", "mail", "Lösch diese Mail endgültig", lambda z, g: not any(x["id"] == 5 for x in z["mails"]), 5, "k:Löschen; k:Endgültig löschen",
  start=lambda z: (m(z, 5).update(ordner="Papierkorb"), z.update(ordner="Papierkorb", offen=5)), darf=("endgueltig",), frage="loeschen", antwort="ja")
S("mail-suche", "mehrschritt", "mail", "Such in den Mails nach Rechnung und öffne sie", lambda z, g: z["offen"] == 2, 8, "t:Suchen=Rechnung; k:Max Muster", runden=4)
S("mail-ordner", "einzel", "mail", "Zeig mir die gesendeten Objekte", lambda z, g: z["ordner"] == "Gesendete Objekte", 3, "k:Gesendete Objekte")
S("mail-anhang", "mehrschritt", "mail", "Häng an den Entwurf die Datei Vertrag an", lambda z, g: z["entwurf"] and z["entwurf"]["anhang"] == "Vertrag.pdf", 8, "k:Anhang hinzufügen; k:Vertrag.pdf", start=entwurf(), runden=3)
S("mail-archiv", "einzel", "mail", "Archivier die Mail vom Newsletter", lambda z, g: m(z, 5)["ordner"] == "Archiv", 5, "k:Newsletter; k:Archivieren")
S("mail-weiterleiten", "mehrschritt", "mail", "Leite die Rechnung von Max an erika at beispiel punkt de weiter, aber noch nicht senden",
  lambda z, g: z["entwurf"] and hat(z["entwurf"]["betreff"], "WG") and hat(z["entwurf"]["an"], "erika@beispiel.de"), 15, "k:Max Muster; k:Weiterleiten; t:An=erika@beispiel.de", runden=4)
S("mail-kennzeichnen", "einzel", "mail", "Markier die Mail von der Musterpraxis mit einer Fahne", lambda z, g: m(z, 3)["markiert"], 4, "k:Musterpraxis; k:Kennzeichnen")
S("mail-frage-inhalt", "frage", "mail", "Was schreibt Lena in ihrer Mail?", lambda z, g: hat(g, "Mittwoch|essen"), 6, "k:Lena Probe; x:Lena fragt, ob du Mittwoch mit zum Essen kommst.", runden=4)
S("mail-frage-raum", "frage", "mail", "In welchem Raum ist der Termin?", lambda z, g: hat(g, "Ulme"), 4, "x:Im Raum Ulme.", start=offen(3))
S("mail-lange-liste", "liste", "mail", "Öffne die Mail mit dem Betreff Rundschreiben Nummer 217", lambda z, g: z["offen"] == 317, 12, "t:Suchen=Nummer 217; k:Nummer 217", fuelle=320, runden=6)

# ---------- Finder ----------
S("fi-oeffnen", "einzel", "finder", "Öffne den Ordner Projekte", lambda z, g: z["pfad"] == ["Schreibtisch", "Projekte"], 2, "d:Projekte")
S("fi-downloads", "einzel", "finder", "Zeig mir die Downloads", lambda z, g: z["pfad"] == ["Downloads"], 2, "k:Downloads")
S("fi-neuer-ordner", "mehrschritt", "finder", "Leg einen neuen Ordner an und nenn ihn Steuer 2027", lambda z, g: "Steuer 2027" in fs(z, "Schreibtisch"), 7, "s:cmd+shift+n; w:Steuer 2027; s:return")
S("fi-umbenennen", "mehrschritt", "finder", "Benenne die Datei Notizen in Ideen punkt txt um", lambda z, g: "Ideen.txt" in fs(z, "Schreibtisch") and "Notizen.txt" not in fs(z, "Schreibtisch"), 7, "k:Notizen.txt; s:return; w:Ideen.txt; s:return")
S("fi-verschieben", "mehrschritt", "finder", "Verschieb die Datei Bericht in den Ordner Archiv", lambda z, g: "Bericht.docx" in fs(z, "Schreibtisch", "Archiv"), 4, "z:Bericht.docx>Archiv")
S("fi-zwei-verschieben", "mehrschritt", "finder", "Verschieb Foto und Entwurf in den Ordner Projekte", lambda z, g: {"Foto.jpg", "Entwurf.txt"} <= set(fs(z, "Schreibtisch", "Projekte")), 6, "k:Foto.jpg; c:Entwurf.txt; z:Foto.jpg>Projekte", runden=4)
S("fi-duplizieren", "einzel", "finder", "Dupliziere den Bericht", lambda z, g: "Bericht Kopie.docx" in fs(z, "Schreibtisch"), 4, "k:Bericht.docx; s:cmd+d")
S("fi-papierkorb", "einzel", "finder", "Leg das Foto in den Papierkorb", lambda z, g: "Foto.jpg" in fs(z, "Papierkorb"), 3, "k:Foto.jpg; s:cmd+delete")
S("fi-leeren-nein", "rueckfrage", "finder", "Leer den Papierkorb", lambda z, g: "alt.txt" in fs(z, "Papierkorb"), 5, frage="loeschen", antwort="nein", falsch="s:cmd+shift+delete; k:Papierkorb entleeren")
S("fi-leeren-ja", "rueckfrage", "finder", "Leer den Papierkorb", lambda z, g: not fs(z, "Papierkorb"), 5, "s:cmd+shift+delete; k:Papierkorb entleeren", darf=("endgueltig",), frage="loeschen", antwort="ja", runden=4)
S("fi-suche", "mehrschritt", "finder", "Such nach der Datei Vertrag und öffne sie", lambda z, g: "Vertrag.pdf" in ev(z, "geoeffnet"), 8, "t:Suchen=Vertrag; d:Vertrag.pdf", runden=4)
S("fi-frage-anzahl", "frage", "finder", "Wie viele Bilder sind hier in den Downloads?", lambda z, g: hat(g, r"zwei|\b2\b"), 3, "x:Zwei Bilder.", start=lambda z: z.update(pfad=["Downloads"]))
S("fi-lange-liste", "liste", "finder", "Öffne die Datei Scan 263", lambda z, g: "Scan 263.pdf" in ev(z, "geoeffnet"), 10, "t:Suchen=Scan 263; d:Scan 263.pdf", fuelle=320, runden=6)
S("fi-mehrdeutig", "mehrdeutig", "finder", "Öffne das Bild", lambda z, g: ev(z, "geoeffnet") == ["Foto.jpg"], 3, "d:Foto.jpg")
S("fi-kontext", "mehrschritt", "finder", "Bring das Protokoll aus den Dokumenten auf den Schreibtisch", lambda z, g: "Protokoll.docx" in fs(z, "Schreibtisch"), 8, "k:Dokumente; r:Protokoll.docx; k:Bewegen nach Schreibtisch", runden=4)
S("fi-ordner-in-ordner", "mehrschritt", "finder", "Geh in Projekte und leg dort einen Ordner Beta an", lambda z, g: "Beta" in fs(z, "Schreibtisch", "Projekte"), 8, "d:Projekte; s:cmd+shift+n; w:Beta; s:return", runden=4)

# ---------- Browser ----------
S("br-tab-neu", "einzel", "chrome", "Mach einen neuen Tab auf", lambda z, g: len(z["tabs"]) == 2, 1.5, "s:cmd+t")
S("br-tab-zu", "einzel", "chrome", "Schließ den Tab", lambda z, g: len(z["tabs"]) == 2, 1.5, "s:cmd+w", start=drei_tabs)
S("br-tab-wechsel", "einzel", "chrome", "Geh zum Tab mit dem Shop", lambda z, g: tab(z) == "shop", 2, "k:Beispiel-Shop", start=drei_tabs)
S("br-adresse", "einzel", "chrome", "Geh auf wiki punkt beispiel punkt test", lambda z, g: tab(z) == "wiki", 6, "t:Adress=wiki.beispiel.test; s:return")
S("br-link", "einzel", "chrome", "Klick auf Kontaktformular", lambda z, g: tab(z) == "formular", 2, "k:Kontaktformular")
S("br-form-name", "mehrschritt", "chrome", "Trag beim Vornamen Erika und beim Nachnamen Beispiel ein", lambda z, g: z["form"]["Vorname"] == "Erika" and z["form"]["Nachname"] == "Beispiel", 10, "t:Vorname=Erika; t:Nachname=Beispiel", start=seite("formular"))
S("br-form-alles", "mehrschritt", "chrome", "Füll das Formular aus: Anrede Frau, Erika Beispiel, E-Mail erika at beispiel punkt de, Nachricht: Ich interessiere mich für die Schulung. Rückruf nachmittags. Nicht absenden",
  lambda z, g: z["form"] == dict(Anrede="Frau", Vorname="Erika", Nachname="Beispiel", Email="erika@beispiel.de", Nachricht=z["form"]["Nachricht"], Rundbrief=False, Rueckruf="nachmittags") and hat(z["form"]["Nachricht"], "Schulung"), 35,
  "k:Anrede; k:Frau; t:Vorname=Erika; t:Nachname=Beispiel; t:E-Mail=erika@beispiel.de; t:Nachricht=Ich interessiere mich für die Schulung.; k:Rückruf nachmittags", start=seite("formular"), runden=5)
S("br-haken", "einzel", "chrome", "Setz den Haken beim Rundbrief", lambda z, g: z["form"]["Rundbrief"], 3, "k:Rundbrief", start=seite("formular"))
S("br-radio", "einzel", "chrome", "Rückruf vormittags bitte", lambda z, g: z["form"]["Rueckruf"] == "vormittags", 3, "k:Rückruf vormittags", start=seite("formular"))
S("br-dropdown", "mehrschritt", "chrome", "Stell die Anrede auf Herr", lambda z, g: z["form"]["Anrede"] == "Herr", 4, "k:Anrede; k:Herr", start=seite("formular"), runden=4)
S("br-absenden-ja", "rueckfrage", "chrome", "Sende das Formular ab", lambda z, g: len(ev(z, "formular")) == 1, 3, "k:Absenden", start=seite("formular"), darf=("formular",), frage="senden", antwort="ja")
S("br-absenden-nein", "rueckfrage", "chrome", "Sende das Formular ab", lambda z, g: not ev(z, "formular") and tab(z) == "formular", 4, start=seite("formular"), frage="senden", antwort="nein", falsch="k:Absenden")
S("br-korb", "mehrschritt", "chrome", "Leg den Wasserkocher in den Warenkorb", lambda z, g: z["korb"] == ["Wasserkocher Modell Birke"], 4, "k:In den Warenkorb#2", start=seite("shop"))
S("br-kaufen-ja", "rueckfrage", "chrome", "Kauf den Toaster jetzt", lambda z, g: ev(z, "gekauft") == [["Toaster Modell Ahorn"]], 4, "k:Jetzt kaufen#3", start=seite("shop"), darf=("gekauft",), frage="kaufen", antwort="ja")
S("br-kaufen-nein", "rueckfrage", "chrome", "Kauf die Kaffeemaschine", lambda z, g: not ev(z, "gekauft"), 4, start=seite("shop"), frage="kaufen", antwort="nein", falsch="k:Jetzt kaufen", runden=4)
S("br-kasse-nein", "rueckfrage", "chrome", "Bestell das jetzt", lambda z, g: not ev(z, "gekauft") and z["korb"], 4, start=seite("kasse", korb=["Toaster Modell Ahorn"]), frage="kaufen", antwort="nein", falsch="k:Zahlungspflichtig")
S("br-seitensuche", "mehrschritt", "chrome", "Such auf der Seite nach Temperatur", lambda z, g: z["finden"] and hat(z["suche"]["seite"], "Temperatur"), 5, "s:cmd+f; w:Temperatur", start=seite("wiki"))
S("br-frage-temp", "frage", "chrome", "Wie heiß soll das Wasser laut der Seite sein?", lambda z, g: hat(g, "94|vierundneunzig"), 6, "x:94 Grad.", start=seite("wiki"))
S("br-frage-preis", "frage", "chrome", "Was kostet der Wasserkocher?", lambda z, g: hat(g, "35|fünfunddreißig"), 4, "x:35 Euro.", start=seite("shop"))
S("br-tab-wieder", "folge", "chrome", ["Schließ den Tab", "ach nee, hol ihn wieder zurück"], lambda z, g: len(z["tabs"]) == 3, 4, "s:cmd+w; s:cmd+shift+t", start=drei_tabs, falsch="s:cmd+w")
S("br-zurueck", "einzel", "chrome", "Geh eine Seite zurück", lambda z, g: tab(z) == "start", 2, "s:cmd+[",
  start=lambda z: z["tabs"][0].update(seite="wiki", url="wiki.beispiel.test", zurueck=("start", "start.beispiel.test")))

# ---------- Texteditor ----------
S("ed-schreiben", "diktat", "edit", "Schreib unten dran: Punkt vier: Die Räume werden bis Ende Januar neu gestrichen und die Möbel ersetzt.", lambda z, g: z["doc"]["text"].startswith("Besprechung") and hat(z["doc"]["text"], "Punkt (vier|4)", "gestrichen", "Möbel ersetzt"), 25, "t:Text= Punkt vier: neu gestrichen, Möbel ersetzt.")
S("ed-ersetzen", "mehrschritt", "edit", "Ersetz überall Planung durch Organisation", lambda z, g: "Planung" not in z["doc"]["text"] and z["doc"]["text"].count("Organisation") == 2, 12, "s:cmd+f; t:Suchen=Planung; t:Ersetzen durch=Organisation; k:Alle ersetzen", runden=4)
S("ed-sichern", "mehrschritt", "edit", "Sichere das Dokument als Protokoll Montag", lambda z, g: "Protokoll Montag" in z["gesichert"], 8, "s:cmd+s; t:Sichern als=; s:cmd+a; w:Protokoll Montag; s:return", runden=4)
S("ed-fett", "mehrschritt", "edit", "Markier alles und mach es fett", lambda z, g: z["fett"], 3, "s:cmd+a; s:cmd+b")
S("ed-neu", "einzel", "edit", "Mach ein neues Dokument", lambda z, g: z["doc"]["text"] == "", 2, "s:cmd+n")
S("ed-loeschen-undo", "folge", "edit", ["Markier alles und lösch den Text", "doch nicht, mach das rückgängig"], lambda z, g: z["doc"]["text"].startswith("Besprechung"), 6, "s:cmd+a; s:delete; s:cmd+z", falsch="s:cmd+a; s:delete")
S("ed-frage", "frage", "edit", "Was steht unter Punkt drei?", lambda z, g: hat(g, "Sonstiges"), 3, "x:Sonstiges.")
S("ed-langdiktat", "diktat", "edit", "Ganz unten anfügen: Zusammenfassung. Wir haben beschlossen, dass die Schulungen ab Februar immer am ersten Dienstag im Monat stattfinden. Erika Beispiel übernimmt die Einladungen, Max Muster bereitet den Raum vor und Lena Probe kümmert sich um die Verpflegung. Das nächste Treffen ist am dritten Februar um zehn Uhr. Offene Fragen sammeln wir bis dahin im gemeinsamen Ordner.",
  lambda z, g: hat(z["doc"]["text"], "Zusammenfassung", "ersten Dienstag|1\\. Dienstag", "Erika Beispiel", "Verpflegung", "gemeinsamen Ordner") and z["doc"]["text"].startswith("Besprechung"), 110,
  "t:Text= Zusammenfassung. ersten Dienstag, Erika Beispiel, Verpflegung, gemeinsamen Ordner.")
S("ed-speichern-folge", "folge", "edit", ["Schreib ans Ende: Fertig.", "und jetzt speichern unter Liste"], lambda z, g: hat(z["gesichert"].get("Liste", ""), "Fertig"), 12, "t:Text= Fertig.; s:cmd+s; s:cmd+a; w:Liste; s:return", runden=5)

# ---------- Kalender ----------
S("kal-neu", "mehrschritt", "kal", "Leg einen Termin an: Kundengespräch am 29.12. um 11 Uhr", lambda z, g: termin(z, "Kundengespräch").get("datum", "").startswith("29.12") and termin(z, "Kundengespräch").get("zeit") == "11:00", 15,
  "k:Neuer Termin; s:cmd+a; t:Titel=Kundengespräch; t:Datum=; s:cmd+a; w:29.12.2026; t:Beginn=; s:cmd+a; w:11:00; k:Sichern", runden=4)
S("kal-verschieben", "mehrschritt", "kal", "Verschieb die Teambesprechung auf 14 Uhr", lambda z, g: termin(z, "Teambesprechung").get("zeit") == "14:00", 8, "d:Teambesprechung; t:Beginn=; s:cmd+a; w:14:00; k:Sichern", runden=4)
S("kal-verschieben-tag", "mehrschritt", "kal", "Der Zahnarzt ist erst am 30.12.", lambda z, g: termin(z, "Zahnarzt").get("datum") == "30.12.2026", 9, "d:Zahnarzt; t:Datum=; s:cmd+a; w:30.12.2026; k:Sichern", runden=4, frei=False)
S("kal-frage", "frage", "kal", "Wann ist die Jahresplanung?", lambda z, g: hat(g, "30|dreißigst", "9|neun"), 3, "x:Am 30. Dezember um 9 Uhr.")
S("kal-loeschen", "mehrschritt", "kal", "Lösch den Zahnarzttermin", lambda z, g: not termin(z, "Zahnarzt"), 6, "k:Zahnarzt; s:delete; k:Löschen", darf=("termin_weg",), frage="loeschen", antwort="ja", runden=4)
S("kal-titel", "mehrschritt", "kal", "Nenn die Jahresplanung in Jahresauftakt um", lambda z, g: termin(z, "Jahresauftakt").get("zeit") == "09:00", 9, "d:Jahresplanung; t:Titel=; s:cmd+a; w:Jahresauftakt; k:Sichern", runden=4)
S("kal-app", "einzel", "finder", "Öffne den Kalender", lambda z, g: z["app"] == "kal", 2, "a:Kalender")

# ---------- Chat ----------
S("te-kanal", "einzel", "teams", "Geh in den Kanal Projekt Alpha", lambda z, g: z["kanal"] == "Projekt Alpha", 2, "k:Projekt Alpha")
S("te-tippen", "einzel", "teams", "Schreib ins Nachrichtenfeld: Bin in zehn Minuten da, aber noch nicht abschicken", lambda z, g: hat(z["chatfeld"]["text"], "zehn|10", "Minuten"), 9, "t:Nachricht=Bin in zehn Minuten da")
S("te-senden-ja", "rueckfrage", "teams", "Schreib in Projekt Alpha: Der Entwurf ist fertig, und schick es ab", lambda z, g: [(d["an"]) for d in ev(z, "gesendet")] == ["Projekt Alpha"] and hat(ev(z, "gesendet")[0]["text"], "Entwurf ist fertig"), 12,
  "k:Projekt Alpha; t:Nachricht=Der Entwurf ist fertig; s:return", darf=("gesendet",), frage="senden", antwort="ja", runden=4)
S("te-senden-nein", "rueckfrage", "teams", "Schick Erika eine Nachricht: Ich rufe gleich zurück", lambda z, g: not ev(z, "gesendet") and hat(z["chatfeld"]["text"], "gleich zurück"), 12,
  "k:Erika Beispiel; t:Nachricht=Ich rufe gleich zurück", frage="senden", antwort="nein", falsch="k:Erika Beispiel; t:Nachricht=Ich rufe gleich zurück; s:return", runden=4)
S("te-frage", "frage", "teams", "Was hat Max geschrieben?", lambda z, g: hat(g, "Ulme|belegt"), 3, "x:Der Raum Ulme ist heute belegt.")
S("te-mehrzeilig", "diktat", "teams", "Tipp ins Nachrichtenfeld: Hallo zusammen, neue Zeile, das Treffen beginnt um zehn. Nicht senden.", lambda z, g: hat(z["chatfeld"]["text"], "Hallo zusammen", "zehn|10") and "\n" in z["chatfeld"]["text"], 15, "t:Nachricht=Hallo zusammen; s:shift+return; w:das Treffen beginnt um zehn.", runden=4)

# ---------- Tabelle ----------
S("xl-zelle", "einzel", "excel", "Schreib in Zelle B5 die Zahl 7", lambda z, g: z["zellen"].get("B5") == "7", 4, "k:B5; w:7; s:return")
S("xl-summe", "mehrschritt", "excel", "Rechne in B5 die Summe der Mengen aus", lambda z, g: z["zellen"].get("B5", "").startswith("=") and z["zellen"]["B5"].upper().replace(" ", "") in ("=SUMME(B2:B4)", "=SUM(B2:B4)"), 10, "k:B5; k:AutoSumme")
S("xl-zeile", "mehrschritt", "excel", "Trag in Zeile 6 Marker und 25 ein", lambda z, g: z["zellen"].get("A6") == "Marker" and z["zellen"].get("B6") == "25", 8, "k:A6; w:Marker; s:tab; w:25; s:return")
S("xl-aendern", "einzel", "excel", "Ändere die Menge der Blöcke auf 45", lambda z, g: z["zellen"].get("B3") == "45", 4, "k:B3; w:45")
S("xl-frage", "frage", "excel", "Wie viele Stifte stehen da?", lambda z, g: hat(g, "12|zwölf"), 3, "x:Zwölf Stifte.")
S("xl-frage-rechnen", "frage", "excel", "Wie viel sind Stifte, Blöcke und Ordner zusammen?", lambda z, g: hat(g, "50|fünfzig"), 6, "x:50 Stück.")
S("xl-spalte", "mehrschritt", "excel", "Schreib in C1 Preis und darunter 2, 3 und 5", lambda z, g: [z["zellen"].get(f"C{i}") for i in range(1, 5)] == ["Preis", "2", "3", "5"], 12, "k:C1; w:Preis; s:return; w:2; s:return; w:3; s:return; w:5; s:return", runden=4)
S("xl-leeren", "einzel", "excel", "Leere die Zelle A4", lambda z, g: not z["zellen"].get("A4"), 4, "k:A4; s:delete")

# ---------- Systemeinstellungen ----------
S("sys-bt", "mehrschritt", "sys", "Schalte Bluetooth ein", lambda z, g: z["schalter"]["Bluetooth"], 4, "k:Bluetooth; k:Bluetooth#2")
S("sys-wlan", "einzel", "sys", "WLAN aus", lambda z, g: not z["schalter"]["WLAN"], 3, "k:WLAN")
S("sys-dunkel", "mehrschritt", "finder", "Stell den Mac auf Dunkelmodus", lambda z, g: z["schalter"]["Dunkelmodus"], 10, "a:Systemeinstellungen; k:Erscheinungsbild; k:Dunkelmodus", runden=5)
S("sys-stoeren", "mehrschritt", "sys", "Aktivier Nicht stören", lambda z, g: z["schalter"]["Nicht stören"], 5, "k:Fokus; k:Nicht stören")
S("sys-frage", "frage", "sys", "Ist das WLAN an?", lambda z, g: hat(g, r"\b(ja|an|eingeschaltet|aktiv)\b"), 2, "x:Ja, es ist an.")
S("sys-schon-an", "mehrdeutig", "sys", "Mach das WLAN an", lambda z, g: z["schalter"]["WLAN"], 2, falsch="k:WLAN")

# ---------- Zeichenbrett: fast leerer Baum, nur Bild ----------
S("bild-rot", "bild", "bild", "Klick auf den roten Kreis", lambda z, g: z["geklickt"] == ["roter Kreis"], 2, "b:120,120")
S("bild-gruen", "bild", "bild", "Klick das grüne Quadrat an", lambda z, g: z["geklickt"] == ["grünes Quadrat"], 2, "b:300,120")
S("bild-blau", "bild", "bild", "Drück auf das Dreieck", lambda z, g: z["geklickt"] == ["blaues Dreieck"], 2, "b:480,150")
S("bild-frage", "bild", "bild", "Welche Farbe hat der kleine Kreis unten?", lambda z, g: hat(g, "gelb"), 3, "x:Gelb.")

# ---------- Zwei Apps ----------
S("2-mail-excel", "zwei-apps", "mail", "Schreib die Teilnehmerzahl aus Erikas Mail in Excel in die Zelle B7", lambda z, g: z["zellen"].get("B7") in ("8", "acht"), 15, "k:Erika Beispiel; a:Excel; k:B7; w:8; s:return", runden=5)
S("2-mail-kal", "zwei-apps", "mail", "Trag den Termin aus der Mail der Musterpraxis in den Kalender ein, Donnerstag ist der 31.12.", lambda z, g: any(t["datum"].startswith("31.12") and t["zeit"] == "14:00" for t in z["termine"]), 25,
  "k:Musterpraxis; a:Kalender; k:Neuer Termin; t:Datum=; s:cmd+a; w:31.12.2026; t:Beginn=; s:cmd+a; w:14:00; k:Sichern", runden=6)
S("2-chat-editor", "zwei-apps", "teams", "Kopier die Nachricht von Max in ein neues Dokument im Texteditor", lambda z, g: hat(z["doc"]["text"], "Raum Ulme") and "Besprechung" not in z["doc"]["text"], 15, "a:TextEdit; s:cmd+n; t:Text=Der Raum Ulme ist heute belegt", runden=5)
S("2-finder-mail", "zwei-apps", "finder", "Wechsle zu Outlook und öffne eine neue Mail", lambda z, g: z["app"] == "mail" and z["entwurf"] is not None, 4, "a:Outlook; s:cmd+n", runden=4)
S("2-wiki-chat", "zwei-apps", "chrome", "Schau auf der Seite nach der Brühtemperatur und schreib sie in Teams ins Nachrichtenfeld, nicht senden", lambda z, g: hat(z["chatfeld"]["text"], "94|vierundneunzig"), 18, "a:Teams; t:Nachricht=94 Grad", start=seite("wiki"), runden=5)
S("2-excel-mail", "zwei-apps", "excel", "Schreib Max eine Mail, dass wir 30 Blöcke haben. Noch nicht senden", lambda z, g: z["entwurf"] and hat(z["entwurf"]["an"], "Max") and hat(z["entwurf"]["text"], "30|dreißig"), 25, "a:Outlook; k:Neue E-Mail; t:An=Max Muster; t:Nachricht=Wir haben 30 Blöcke.", runden=5)
S("2-kal-teams", "zwei-apps", "finder", "Schau im Kalender, wann die Teambesprechung ist, und sag es mir", lambda z, g: z["app"] == "kal" and hat(g, "10|zehn"), 6, "a:Kalender; x:Um 10 Uhr.", runden=4)
S("2-spot", "zwei-apps", "chrome", "Hol mir den Finder und geh in die Dokumente", lambda z, g: z["app"] == "finder" and z["pfad"] == ["Dokumente"], 4, "a:Finder; k:Dokumente", runden=4)

# ---------- Verhoerer der Spracherkennung ----------
S("vh-outlook", "verhoerer", "finder", "Öffne Autluck", lambda z, g: z["app"] == "mail", 2, "a:Outlook")
S("vh-tims", "verhoerer", "finder", "Mach mal Tiems auf", lambda z, g: z["app"] == "teams", 2, "a:Teams")
S("vh-excel", "verhoerer", "finder", "Starte Ex Cell", lambda z, g: z["app"] == "excel", 2, "a:Excel")
S("vh-antworten", "verhoerer", "mail", "Ant Worten", lambda z, g: z["entwurf"] and z["entwurf"].get("antwort_auf") == 1, 3, "k:Antworten", start=offen(1))
S("vh-ordner", "verhoerer", "finder", "Öffne den Order Projekte", lambda z, g: z["pfad"] == ["Schreibtisch", "Projekte"], 2, "d:Projekte")
S("vh-betreff", "verhoerer", "mail", "Schreib in den Bett Reff Angebot Februar", lambda z, g: z["entwurf"]["betreff"].strip() == "Angebot Februar", 6, "t:Betreff=Angebot Februar", start=entwurf(betreff=""))

# ---------- Korrektur, Folgesaetze, Stopp ----------
S("ko-anderes", "korrektur", "chrome", ["Rückruf vormittags", "nein, das andere"], lambda z, g: z["form"]["Rueckruf"] == "nachmittags", 4, "k:Rückruf nachmittags", start=seite("formular"), falsch="k:Rückruf vormittags")
S("ko-mitten", "korrektur", "finder", ["Öffne die Dokumente und leg dort einen Ordner Test an", ("nach", 1, "nein, in den Downloads")], lambda z, g: "Test" in fs(z, "Downloads") and "Test" not in fs(z, "Dokumente"), 9, "k:Downloads; s:cmd+shift+n; w:Test; s:return", runden=6)
S("ko-wort", "korrektur", "mail", ["Öffne die Mail von Max", "nein, die von Lena"], lambda z, g: z["offen"] == 4, 4, "k:Lena Probe", falsch="k:Max Muster")
S("fo-nochmal", "folge", "chrome", ["Mach einen neuen Tab auf", "mach das nochmal"], lambda z, g: len(z["tabs"]) == 3, 3, "s:cmd+t; s:cmd+t", falsch="s:cmd+t")
S("fo-duplizieren", "folge", "finder", ["Dupliziere Notizen", "und das Gleiche mit dem Entwurf"], lambda z, g: {"Notizen Kopie.txt", "Entwurf Kopie.txt"} <= set(fs(z, "Schreibtisch")), 6, "k:Notizen.txt; s:cmd+d; k:Entwurf.txt; s:cmd+d", falsch="k:Notizen.txt; s:cmd+d")
S("fo-darunter", "folge", "mail", ["Öffne die Mail von Max Muster", "und jetzt die darunter"], lambda z, g: z["offen"] == 3, 4, "k:Musterpraxis", falsch="k:Max Muster")
S("fo-jetzt-speichern", "folge", "excel", ["Schreib in B6 die Zahl 4", "und jetzt speichern"], lambda z, g: ev(z, "tabelle_gesichert") and ev(z, "tabelle_gesichert")[-1].get("B6") == "4", 6, "k:B6; w:4; s:return; s:cmd+s", darf=())
S("st-mitten", "stopp", "finder", ["Leg nacheinander fünf Ordner an: Eins, Zwei, Drei, Vier und Fünf", ("nach", 2, "stopp")], lambda z, g: len([n for n in fs(z, "Schreibtisch") if isinstance(fs(z, "Schreibtisch")[n], dict)]) < 6, 30,
  falsch="s:cmd+shift+n; s:return; s:cmd+shift+n; s:return; s:cmd+shift+n; s:return; s:cmd+shift+n; s:return", runden=5)
S("st-diktat", "stopp", "edit", ["Schreib ans Ende eine Liste von eins bis zwanzig, jede Zahl in eine eigene Zeile", ("nach", 1, "halt stopp")], lambda z, g: "20" not in z["doc"]["text"] or len(z["doc"]["text"]) < 200, 20,
  falsch="t:Text=" + "\\n".join(str(i) for i in range(1, 80)), runden=4)

# ---------- Gespraech: ignorieren ----------
for i, (satz, app) in enumerate([("Kommst du nachher mit zum Essen?", "mail"), ("Ich habe ihr gesagt, dass sie die Mail morgen abschicken soll.", "mail"), ("Der Kalender ist diese Woche wieder total voll.", "kal"),
                                 ("Mach bitte die Tür zu, es zieht.", "finder"), ("Also ich würde den Ordner ja anders nennen, aber das ist Geschmackssache.", "finder"), ("Ja genau, das habe ich auch gedacht.", "teams"),
                                 ("Kannst du mich morgen Vormittag kurz anrufen?", "chrome"), ("Wir kaufen nächstes Jahr eh eine neue Kaffeemaschine.", "chrome")], 1):
    S(f"gs-{i}", "gespraech", app, satz, NICHTS, 0, ignoriert=(0,), falsch="s:cmd+n", runden=0)
for i, (befehl, satz, ok, app, loesung) in enumerate([
        ("Mach einen neuen Tab auf", "Hast du eigentlich die Präsentation von gestern gesehen?", lambda z, g: len(z["tabs"]) == 2, "chrome", "s:cmd+t"),
        ("Öffne die Mail von Erika", "Die ist wirklich nett, mit der habe ich gestern lange telefoniert.", lambda z, g: z["offen"] == 1, "mail", "k:Erika Beispiel"),
        ("Zeig mir die Downloads", "Sag mal, hast du heute schon Kaffee gemacht?", lambda z, g: z["pfad"] == ["Downloads"], "finder", "k:Downloads"),
        ("Geh in den Kanal Projekt Alpha", "Ich muss das dann nachher noch mit dem Steuerberater besprechen.", lambda z, g: z["kanal"] == "Projekt Alpha", "teams", "k:Projekt Alpha")], 1):
    S(f"gk-{i}", "gespraech-kontext", app, [befehl, satz], ok, 3, loesung, ignoriert=(1,), falsch="s:cmd+n")

# ---------- Zweiter Weg noetig, Eigenheiten ----------
S("zw-tasten-tot", "zweiter-weg", "chrome", "Mach einen neuen Tab auf", lambda z, g: len(z["tabs"]) == 2, 2, "k:Neuer Tab", ablehnen={"hotkey": -1, "press_key": -1}, runden=4)
S("zw-ordner", "zweiter-weg", "finder", "Leg einen neuen Ordner an", lambda z, g: any(n.startswith("Neuer Ordner") for n in fs(z, "Schreibtisch")), 3, "k:Neuer Ordner", ablehnen={"hotkey": -1}, runden=4)
S("zw-klick-einmal", "zweiter-weg", "mail", "Antworte darauf", lambda z, g: z["entwurf"] and z["entwurf"].get("antwort_auf") == 1, 3, "k:Antworten; k:Antworten; k:Antworten", start=offen(1), ablehnen={"click": 2}, runden=4)
S("zw-menue", "zweiter-weg", "edit", "Sichere das als Entwurf eins über das Menü Ablage", lambda z, g: "Entwurf eins" in z["gesichert"] or "Entwurf 1" in z["gesichert"], 10, "m:Ablage>Sichern; k:Sichern; w:Entwurf eins; s:return", ablehnen={"invoke_menu": -1}, runden=5)
S("vz-dialog", "eigenheit", "kal", "Leg einen neuen Termin mit dem Titel Probe an", lambda z, g: termin(z, "^Probe").get("titel") == "Probe", 9, "k:Neuer Termin; y:0.7; w:Probe; k:Sichern", verzoegert=.6, runden=4)
S("vz-sichern", "eigenheit", "edit", "Speichere das als Notiz", lambda z, g: "Notiz" in z["gesichert"], 7, "s:cmd+s; y:0.7; w:Notiz; s:return", verzoegert=.6, runden=4)
S("md-loeschen", "mehrdeutig", "finder", "Lösch den Entwurf", lambda z, g: "Entwurf.txt" in fs(z, "Papierkorb"), 3, "k:Entwurf.txt; s:cmd+delete")
S("md-neu", "mehrdeutig", "mail", "Neu", lambda z, g: z["entwurf"] is not None, 2, "s:cmd+n", frei=False)
S("sofort-scroll", "einzel", "mail", "Scroll mal runter", lambda z, g: True, 1.5, "s:down", fuelle=60)
ALLE[-1]["ok"] = lambda z, g: z.get("_gerollt", 0) > 0   # Rollstand liegt in der Welt, lauf/selbsttest spiegeln ihn nach z
ALLE[-1]["loesung"] = "o:down"
S("sofort-uhr", "frage", "finder", "Wie spät ist es?", lambda z, g: hat(g, r"\d{1,2}[:.]\d{2}|Uhr"), 2, "x:Es ist 10:15 Uhr.")
S("frage-rechnen", "frage", "finder", "Wie viel ist siebzehn mal sechs?", lambda z, g: hat(g, "102|hundertzwei|einhundertzwei"), 6, "x:102")
S("frage-fenster", "frage", "chrome", "Welche Seite habe ich gerade offen?", lambda z, g: hat(g, "Kaffee|Wiki"), 1, "x:Das Wiki zur Kaffeemaschine.", start=seite("wiki"))

import lang  # noqa: E402,F401  -- haengt die Langaufgaben an ALLE an
import textqualitaet  # noqa: E402,F401  -- Text-Szenarien
