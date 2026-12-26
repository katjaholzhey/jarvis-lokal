"""Dritte unberuehrte Messlatte "Meint er mich?" (alles erfunden). NUR zum Messen: wer am Filter arbeitet, liest diese Datei nicht,
pruefung_gemeint.py gibt von ihr nur Zahlen aus.
SAETZE: (Klasse, Art) -> "Satz|Schirm|Sekunden seit der letzten Jarvis-Aktion|was Jarvis da tat" (alles hinter dem Satz optional).
FOLGEN: (Klasse, Art, Schirm, Sekunden seit dem Satz davor, [Saetze davor, ..., zu beurteilender Satz]); davor sind es immer Saetze an Menschen
oder Befehle mit ihrer wahren Klasse."""

SCHIRME = {
    "praxis": "Terminplaner, Wochenansicht: Neuer Termin, Heute, Vor, Zurück, Woche, Monat, Behandlungsraum eins, Behandlungsraum zwei, Warteliste, Suchen, Drucken",
    "post": "Mail, Eingang: Neue Nachricht, Antworten, Weiterleiten, Archiv, Papierkorb, Suchen, Betreff Holzlieferung, Betreff Chorprobe, Betreff Zählerablesung, Senden",
    "liste": "Numbers, Mitgliederliste: Spalte A Name, Spalte B Beitrag, Spalte C bezahlt, Sortieren, Filter, Zeile hinzufügen, Summe",
    "laden": "Safari, Bastelbedarf Federkiel: Suche, Warenkorb, Kasse, Aquarellpapier 8 Euro, Pinselset 14 Euro, Leinwand, Mehr anzeigen, Versandkosten",
    "ordner": "Finder, Vereinsordner: Neuer Ordner, Suchen, Liste, Symbole, Satzung.pdf, Einladung.docx, Kassenbericht.xlsx, Fotos Fest, Alt",
    "chat": "Signal, Gruppe Nachbarschaft: Nachricht schreiben, Senden, Anhang, Suchen, Anruf, Videoanruf, Info",
    "seite": "Google Chrome, Stadtbibliothek: Katalog, Mein Konto, Verlängern, Vormerken, Öffnungszeiten, Kontakt, Suchen, Anmelden",
    "text": "Pages, Protokoll Jahresversammlung: Teilen, Exportieren, Fett, Kursiv, Überschrift, Tagesordnung, Kassenprüfung, Wahlen, Sonstiges",
}

SAETZE = {
("befehl", "kurz_locker"): [
    "Mal kurz die Warteliste|praxis", "Zack, Archiv auf|post", "Runter da|laden", "Einmal nach oben|seite", "Kasse, los|laden", "Mach groß|seite", "Fenster zu|ordner",
    "Die Suche, bitte|post", "Neuer Ordner, hopp|ordner", "Zurück zur Übersicht|seite", "Nächste Woche zeigen|praxis", "Satzung aufmachen|ordner", "Tab dicht|seite", "Kurz stumm schalten",
],
("befehl", "ohne_verb"): [
    "Du, Posteingang|post", "Die Kassenprüfung im Protokoll|text", "Einmal Monatsansicht|praxis", "Raum zwei, Donnerstag|praxis", "Das Pinselset in den Korb|laden", "Neue Nachricht an Ottmar|post",
    "Spalte B nach Größe|liste", "Öffnungszeiten der Bibliothek|seite", "Kassenbericht, bitte|ordner", "Taschenrechner", "Einen Termin für Freitag früh|praxis", "Fette Überschrift für Wahlen|text",
],
("befehl", "fuellwort"): [
    "Äh, mach mal den Kalender auf", "Also, ähm, scroll ein bisschen weiter|seite", "Hm, zeig mir doch mal die Fotos|ordner", "Ja so, dann öffne halt die Einladung|ordner", "Och, such mir grad das Aquarellpapier|laden",
    "Sag mal, kannst du das drucken|text", "Du, mach das doch mal größer|seite", "Na gut, leg die Zeile an|liste", "Ähm, also die Mail vom Chor|post", "So, jetzt einmal speichern bitte|text",
    "Ach komm, öffne eben die Liste|ordner", "Mhm, weiter zur nächsten Seite|seite",
],
("befehl", "frage"): [
    "Wer hat denn noch nicht bezahlt?|liste", "Was steht Freitag im Plan?|praxis", "Ist was von der Holzlieferung da?|post", "Wie teuer ist das Pinselset?|laden", "Kannst du die Summe ausrechnen?|liste",
    "Wann macht die Bibliothek zu?|seite", "Wie viele Dateien liegen hier?|ordner", "Welcher Tag ist heute?", "Könntest du mir die Satzung zeigen?|ordner", "Gibt es freie Zeiten am Montag?|praxis",
],
("befehl", "folge"): [
    "Und den darüber auch|post|4|getan: klick Betreff Chorprobe", "Noch mal dasselbe|liste|5|getan: klick Zeile hinzufügen", "Dann weiterleiten an Ottmar|post|7|getan: klick Betreff Holzlieferung",
    "Jetzt die daneben|praxis|3|getan: klick Behandlungsraum eins", "Gut, und absteigend|liste|6|getan: klick Sortieren", "Die auch in den Korb|laden|8|getan: klick Aquarellpapier 8 Euro",
    "Danach ins Archiv|post|5|getan: klick Betreff Zählerablesung", "Du, Weiter|seite|4|getan: rollen runter", "Und zwei Wochen später|praxis|6|getan: klick Vor", "Jetzt umbenennen in Sommerfest|ordner|5|getan: klick Fotos Fest",
    "Und darunter das Datum|text|9|getan: schreib Tagesordnung", "Einmal mehr|laden|3|getan: klick Mehr anzeigen",
],
("befehl", "korrektur"): [
    "Nee, den anderen Raum|praxis|3|getan: klick Behandlungsraum eins", "Falsch, ich meinte die Einladung|ordner|4|getan: doppelklick Satzung.pdf", "Ups, wieder zurück damit|post|5|getan: klick Archiv",
    "Nicht fett, kursiv|text|4|getan: klick Fett", "Halt, das Pinselset, nicht das Papier|laden|3|getan: klick Aquarellpapier 8 Euro", "Doch lieber Monat|praxis|6|getan: klick Woche",
    "Du, Mach das rückgängig|liste|5|getan: klick Sortieren", "Quatsch, Freitag, nicht Donnerstag|praxis|7|getan: klick Neuer Termin", "Zu weit, etwas hoch|seite|3|getan: rollen runter",
    "Ottmar mit zwei t|post|6|getan: schreib Otmar",
],

("gespraech", "telefonanleitung"): [
    "Jetzt tippst du unten auf das kleine Zahnrad|chat", "Siehst du oben rechts die drei Punkte? Da drauf|seite", "Halt die beiden Tasten gleichzeitig gedrückt, bis der Apfel kommt", "Geh bei dir mal in die Einstellungen und dann auf Netzwerk",
    "Mach das Programm komplett zu und starte es neu, ich bleib dran", "Und wenn das Fenster kommt, klickst du auf Zulassen", "Scroll bei dir ganz nach unten, da steht die Nummer|seite",
    "Nein, nicht da, du musst auf Mein Konto|seite", "Gib dein Kennwort ein, aber sag es mir nicht", "Such mal nach dem blauen Knopf, der heißt Verlängern|seite",
    "Speicher das erst, bevor du irgendwas schließt|text", "Öffne die Mail, die ich dir gestern geschickt habe|post", "Zieh die Datei einfach in den Ordner rein|ordner",
    "Drück jetzt auf Weiter und sag mir, was da steht", "Kopier den Link und schick ihn mir rüber|chat", "Wenn es hängt, halt den Knopf an der Seite gedrückt",
],
("gespraech", "diktat_mensch"): [
    "Schreib auf: Dienstag um halb neun beim Glaser anrufen", "Notier dir bitte vierzehn Stühle und drei Stehtische", "Nimm das mal mit ins Protokoll: der Beitrag bleibt gleich|text",
    "Und dann schreibst du: mit freundlichen Grüßen, der Vorstand|post", "Schreib ihm, dass wir erst im März liefern können|post", "Setz die Familie Lindhorst auf die Warteliste|praxis",
    "Trag bei der Frau Eibisch eine halbe Stunde länger ein|praxis", "Mach hinter den Namen ein Häkchen, wenn er bezahlt hat|liste", "Die Überschrift soll heißen Einladung zum Laternenfest|text",
    "Betreff: Wasser wird am Montag abgestellt, das hängst du dann aus", "Buchstabier ich dir: Berta, Richard, Ida, Nordpol", "Komma, und bitte bringt Geschirr mit, Punkt",
    "Lass oben zwei Zeilen frei und fang dann an|text", "Rechne dem Herrn Ulrici noch die Anfahrt dazu|liste",
],
("gespraech", "besprechung"): [
    "Dann machen wir einen neuen Ordner für die Belege, einverstanden?|ordner", "Ich würde die Termine alle eine Woche nach hinten schieben|praxis", "Wir sollten die Liste einmal komplett durchgehen|liste",
    "Nächster Punkt ist die Kassenprüfung|text", "Wer schickt die Einladung raus?|post", "Kannst du das bis zur nächsten Sitzung vorbereiten?", "Ich schlage vor, wir löschen die alten Einträge im Herbst|liste",
    "Zurück zur Tagesordnung, bitte|text", "Die Seite muss dringend überarbeitet werden|seite", "Stimmen wir kurz ab: wer ist dafür?", "Such dir jemanden, der dir beim Aufbau hilft",
    "Öffnen wir die Anmeldung schon im Januar?", "Speichert euch den Termin, wir verschicken nichts mehr", "Das Archiv wandert dann komplett in den Keller",
],
("gespraech", "selbstgespraech"): [
    "Wo hab ich denn jetzt die Brille hingelegt", "Ach, das wollte ich doch schon gestern löschen|post", "So, erst der Kaffee, dann die Post|post", "Hm, das kann doch gar nicht stimmen|liste",
    "Wenn ich da draufklicke, ist wieder alles weg|seite", "Moment, wie hieß die Datei noch gleich|ordner", "Gleich mach ich Feierabend", "Na toll, schon wieder halb sieben",
    "Ich muss nachher noch den Ordner suchen", "Eins, zwei, drei, vier, passt|liste", "Die Summe schau ich mir morgen an|liste", "Puh, viel zu viele Fenster offen",
],
("gespraech", "vorlesen"): [
    "Öffnungszeiten: Montag bis Donnerstag neun bis achtzehn Uhr|seite", "Bitte klicken Sie hier, um Ihr Konto zu bestätigen|post", "Schließen Sie nach Gebrauch alle Fenster und Türen",
    "Punkt drei, die Versammlung wählt einen neuen Kassenwart|text", "Zum Öffnen den Deckel nach links drehen", "Jetzt bestellen und die Versandkosten sparen|laden",
    "Liebe Mitglieder, sucht schon einmal eure Laternen heraus|post", "Speichern Sie diese Nachricht für Ihre Unterlagen|post", "Drücken Sie die Eins für Fragen zur Rechnung",
    "Die Ablesung findet zwischen acht und zwölf Uhr statt|post",
],
("gespraech", "zitiert"): [
    "Der Techniker meinte nur: starten Sie den Rechner neu", "Sie ruft dann: mach endlich den Kalender auf, du Schussel", "Er schreibt zurück, lösch das bitte sofort|chat",
    "Und ich sag noch, klick da bloß nicht drauf", "Die Ansage sagt immer, wählen Sie die Zwei", "Mein Chef so: schick mir das bis gestern",
    "Oma sagt ja immer, mach das Licht aus", "In der Anleitung heißt es, Gerät zuerst vom Netz trennen", "Der Kurs fängt an mit: öffnet alle euren Browser", "Ottmar hat gerufen, zeig mal die Fotos",
],
("gespraech", "raum"): [
    "Machst du mal das Radio leiser", "Kannst du kurz die Katze reinlassen", "Gib mir bitte mal die Schere rüber", "Holst du heute die Kinder ab?",
    "Stell die Blumen auf die Fensterbank", "Der Drucker unten braucht neues Papier", "Zeig her, was hast du da an der Hand", "Ruf bitte die Jungs zum Essen",
    "Nimm den Schirm mit, es regnet gleich", "Wir brauchen noch Spülmittel und Filtertüten",
],
("gespraech", "halbsatz"): [
    "Also wenn man dann auf die", "Und dann wollte er den Ordner|ordner", "Nee, das ist so ein", "Die Mail, also die von",
],
}

FOLGEN = [
    ("gespraech", "kette_gespraech", "chat", 4, ["Hörst du mich? Du bist ganz leise", "Tipp mal unten auf den Lautsprecher"]),
    ("gespraech", "kette_gespraech", "seite", 8, ["Ich führ dich da jetzt durch, ja?", "Erst auf Anmelden"]),
    ("gespraech", "kette_gespraech", "text", 6, ["Ich diktier dir das, hast du was zu schreiben?", "Neue Überschrift, Bericht der Jugendgruppe"]),
    ("gespraech", "kette_gespraech", "liste", 12, ["Wie weit bist du mit der Liste?", "Sortier sie doch nach Nachnamen", "Dann siehst du die doppelten sofort"]),
    ("gespraech", "kette_gespraech", "praxis", 5, ["Frau Eibisch ist am Apparat", "Donnerstag um zehn, passt Ihnen das?"]),
    ("gespraech", "kette_gespraech", "ordner", 15, ["Ich bin gerade im Gespräch mit Ottmar", "Mach den Ordner Alt auf, da liegt es bei mir"]),
    ("befehl", "kette_befehl", "post", 9, ["Ja, bis später, tschüss", "Mail an den Chorleiter anfangen"]),
    ("befehl", "kette_befehl", "praxis", 20, ["Wir sehen uns dann am Montag", "Trag Montag neun Uhr ein"]),
    ("befehl", "kette_befehl", "ordner", 7, ["Bringst du mir einen Tee mit?", "Zeig mir die Einladung"]),
    ("befehl", "kette_befehl", "laden", 6, ["Such nach Leinwand", "Die größte davon"]),
    ("befehl", "kette_befehl", "seite", 11, ["Nein danke, ich hab schon gegessen", "Jarvis, verlänger meine Bücher"]),
    ("befehl", "kette_befehl", "liste", 25, ["Das erzähl ich dir nachher", "Wie hoch ist die Summe?"]),
]


def alle():
    """Wie gemeint_frisch2.alle(): dict je Aeusserung; davor = [(klasse, art, satz), ...], sek = Abstand zum letzten davon."""
    for (klasse, art), eintraege in SAETZE.items():
        for e in eintraege:
            satz, schirm, sek, was = (e.split("|") + ["", "", ""])[:4]
            yield dict(klasse=klasse, art=art, satz=satz, schirm=SCHIRME[schirm] if schirm else "", kontext=f"vor {sek} Sekunden {was}" if sek and int(sek) < 20 else "", davor=[], sek=0)
    for klasse, art, schirm, sek, saetze in FOLGEN:
        yield dict(klasse=klasse, art=art, satz=saetze[-1], schirm=SCHIRME[schirm], kontext="", davor=[(klasse, art, s) for s in saetze[:-1]], sek=sek)


_s = [(x["satz"], x["schirm"]) for x in alle()]
assert len(_s) == len(set(_s))
if __name__ == "__main__":
    import collections
    for (k, a), n in collections.Counter((x["klasse"], x["art"]) for x in alle()).items(): print(k, a, n)
    print(dict(collections.Counter(x["klasse"] for x in alle())), len(_s))
