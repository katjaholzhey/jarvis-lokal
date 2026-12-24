"""Zweite unberuehrte Messlatte "Meint er mich?" (alles erfunden). NUR zum Messen, kein Uebungsteil.
Wer am Filter arbeitet, liest diese Datei NICHT. `python3 pruefung_gemeint.py` gibt davon nur Zahlen aus.
Einzeleintrag: "Satz|Schirm|Sekunden seit der letzten Jarvis-Aktion|was Jarvis da tat" (alles hinter dem Satz optional).
Folge: (Art, Klasse, Schirm, davor, Satz, Sekunden seit der Aeusserung davor). Bewertet wird nur der letzte Satz.
davor: (Sekunden seit der Aeusserung davor, "ja"/"nein" = gemeint, Satz, bei "ja": was Jarvis tat).
Klassen: befehl (an Jarvis), gespraech (nicht an den Rechner), mehrdeutig (wird nicht gewertet)."""

SCHIRME = {
    "post": "Mail, Posteingang: Verfassen, Antworten, Weiterleiten, Archivieren, Löschen, Suchen, Betreff Fensterputzer, Betreff Parkplätze, Betreff Teeküche, Anhang Lageplan.pdf",
    "tabelle": "Excel, Materialliste: Artikel, Menge, Lagerort, Ordner A4, Toner schwarz, Kabeltrommel, Summe, Filtern, Sortieren, Neue Zeile, Speichern",
    "brief": "Word, Einladung Sommerfest: Speichern, Drucken, Fett, Kursiv, Überschrift, Liebe Kolleginnen und Kollegen, Beginn 15 Uhr, Treffpunkt Innenhof",
    "web": "Google Chrome, Raumbuchung: Datum, Uhrzeit, Raum Birke, Raum Ahorn, Buchen, Abbrechen, Meine Buchungen, Weiter, Hilfe",
    "ordner": "Finder, Unterlagen: Neuer Ordner, Suchen, Protokoll März.docx, Lageplan.pdf, Inventur.xlsx, Bilder, Archiv, Papierkorb",
    "termin": "Kalender, Monatsansicht: Heute, Vor, Zurück, Tag, Woche, Monat, Neuer Termin, Brandschutzübung Dienstag 10 Uhr, Lieferung Freitag 8 Uhr",
    "chat": "Teams, Kanal Haustechnik: Nachricht eingeben, Senden, Antworten, Dateien, Besprechung starten, Suchen, Die Heizung im zweiten Stock klopft",
}

SAETZE = {
("gespraech", "telefon_anleitung"): [
    "also bei dir müsste vorne so ne kleine klappe sein die machst du auf",
    "Halt die Taste mit dem Kreis so lange gedrückt, bis es blinkt.",
    "okay und jetzt gehst du ins menü und suchst netzwerk",
    "Nee, du bist im falschen Reiter, geh noch mal zurück.|brief",
    "ähm links unten siehst du drei striche da tippst du drauf|web",
    "Und dann bestätigen Sie das mit der grünen Taste.",
    "wenn er dich nach der pin fragt nimmst du die vom zettel",
    "Mach bei dir mal den Deckel vom Papierfach hoch, klemmt da was?",
    "so und jetzt ziehst du die datei einfach in das feld rein|ordner",
    "Drücken Sie jetzt bitte zweimal auf Lautstärke minus.",
    "du musst erst auf abbrechen sonst übernimmt er das nicht|web",
    "Genau da, und darunter steht dann Kennwort vergessen, das nimmst du.",
    "hast du den haken bei automatisch drin nimm den mal raus",
    "Schalt die Kiste einmal ganz aus und wieder an, ich bleib dran.",
    "klick mal auf neue zeile und trag die menge ein hast du|tabelle",
    "Sehen Sie oben rechts Ihr Kürzel? Da klicken Sie bitte drauf.",
    "nicht den roten knopf den den daneben ja den",
    "Such bei dir in den Einstellungen mal nach Weiterleitung.|post",
],
("gespraech", "diktat_mensch"): [
    "schreib mal mit also erstens die fenster im flur schließen nicht richtig",
    "Notier bitte: Rückruf wegen der Schlüssel, am besten vormittags.",
    "so du tippst ja gerade mit also neuer absatz wir bedanken uns für ihre geduld|brief",
    "Schreib ihm, wir kommen eine halbe Stunde später, Punkt.",
    "und dann noch drunter mit freundlichen grüßen das übliche",
    "Kannst du auf die Liste setzen: Toner, Klebeband, zwei Verlängerungskabel.|tabelle",
    "nimm ins protokoll auf dass die übung verschoben wird|termin",
    "Also Betreff Doppelpunkt Parkplätze ab Montag gesperrt, hast du das?",
    "ähm warte streich den letzten satz wieder der klingt zu hart|brief",
    "Die Nummer ist null vier null, dann dreimal die sieben, schreibst du?",
    "schreib da hin lieferung nur an der rückseite klingeln zweimal",
    "Mach daraus lieber eine Bitte, so kannst du das nicht rausschicken.|post",
    "Komma, sofern uns bis Freitag nichts anderes erreicht.",
    "setz das in klammern und häng ein ausrufezeichen dran",
],
("gespraech", "vorlesen"): [
    "hier steht möchten sie die änderungen speichern ja nein abbrechen|brief",
    "Fehler vierhundertvier, die Seite wurde nicht gefunden, steht bei mir.|web",
    "also ich les mal vor bitte geben sie ihr kennwort erneut ein",
    "Schritt drei: Abdeckung entfernen und die Schraube lösen.",
    "da steht klicken sie hier um ihr paket zu verfolgen ist bestimmt fake|post",
    "Raum Ahorn, vierzehn bis fünfzehn Uhr, belegt. Raum Birke, frei.|web",
    "Vor Gebrauch gut schütteln und kühl lagern.",
    "Artikel Toner schwarz, Menge zwei, Lagerort Regal hinten links.|tabelle",
    "er schreibt öffnen sie den anhang und prüfen sie die angaben ähm|post",
    "Update verfügbar, jetzt installieren oder heute Nacht, aha.",
    "im fluchtfall tür öffnen und sammelplatz aufsuchen",
    "Liebe Kolleginnen und Kollegen, wir laden euch herzlich ein, bla bla, Beginn fünfzehn Uhr.|brief",
    "auf der anzeige blinkt papier nachlegen fach zwei",
    "Antworten, allen antworten, weiterleiten, mehr steht da nicht.|post",
],
("gespraech", "besprechung"): [
    "dann machen wir einen strich drunter und gehen zum nächsten punkt",
    "Ich würde sagen, wir buchen den kleinen Raum, der reicht doch.|web",
    "können wir das bitte kurz parken und nachher drauf zurückkommen",
    "Wer übernimmt das Protokoll, und wer schickt es rum?",
    "also die liste müsste man mal nach lagerort sortieren dann sieht man das sofort|tabelle",
    "Zeig uns doch mal nächste Woche, wie weit ihr seid.",
    "ich fass zusammen wir verschieben die übung und sagen allen bescheid",
    "Macht mal alle bitte kurz die Laptops zu, ich will eure Aufmerksamkeit.",
    "scroll noch mal hoch auf der folie da war eine zahl die mir komisch vorkam",
    "Das Thema Teeküche löschen wir von der Agenda, oder?",
    "nächste folie bitte",
    "Schreibt euch den Freitag rot an, da kommt die Lieferung.|termin",
],
("gespraech", "selbstgespraech"): [
    "wo hab ich denn jetzt wieder meinen stift hingelegt",
    "Okay, erst essen, dann speichere ich meine Nerven ab.",
    "hm das müsste ich eigentlich mal ausdrucken|brief",
    "Komm schon, geh auf, du blödes Ding.",
    "na toll alles wieder weg nee doch da ist es",
    "Später räum ich den Ordner auf, heute nicht mehr.|ordner",
    "was wollte ich gerade ach ja kaffee",
    "Eins, zwei, drei, vier Kartons, und der fünfte fehlt.",
    "so noch zwei mails dann feierabend|post",
    "Weiter, weiter, weiter, gleich hast du es geschafft.",
],
("gespraech", "anweisung_mensch"): [
    "mach bitte dein licht aus wenn du gehst ja",
    "Räum deine Schuhe aus dem Weg, da stolpert jeder drüber.",
    "kannst du die post mit runternehmen wenn du eh gehst",
    "Zeig mal deine Hände, gewaschen?",
    "öffne du die tür ich hab beide hände voll",
    "Ruf bitte beim Hausmeister an und frag nach dem Schlüssel.",
    "trink erst aus und dann darfst du ans tablet",
    "Sortier die Rechnungen nach Monat und leg sie mir ins Fach.",
    "nimm die leeren flaschen mit und stell sie in den keller",
    "Schließ hinten ab, ich geh schon mal vor.",
],
("gespraech", "medien"): [
    "und jetzt abonnieren sie unseren kanal und drücken sie auf die glocke",
    "Die Autobahn ist zwischen den beiden Kreuzen in Richtung Norden voll gesperrt.",
    "öffne dein herz und lass die sonne rein",
    "In diesem Tutorial klicken wir zuerst oben auf Einfügen.|brief",
    "stoppen sie hier das video und probieren sie es selbst aus",
    "Rufen Sie jetzt an, nur heute zum halben Preis!",
],
("gespraech", "zitat"): [
    "und dann brüllt der einfach alles löschen ich dachte ich spinne",
    "Ihre Worte waren: Buch mir sofort den großen Raum. Als wär ich ihr Butler.|web",
    "der hinweis war ja immer erst speichern dann drucken|brief",
    "Er hat allen geschrieben, antwortet bitte nicht auf diese Mail.|post",
    "wenn ich sage hey rechner mach das licht an passiert bei uns gar nichts",
    "Meine Ansage an die Kinder war ganz klar: Tablet aus, sofort.",
    "auf dem schild an der tür steht bitte schließen und keiner machts",
    "Früher hat man gesagt, drück mal auf Senden, und hat gebetet.",
],
("befehl", "direkt"): [
    "Öffne den Posteingang.",
    "klick auf neuer termin|termin",
    "Such in den Unterlagen nach der Inventur.|ordner",
    "scroll ganz nach unten",
    "Markier die Überschrift und mach sie fett.|brief",
    "starte den taschenrechner",
    "Leg einen Ordner namens Sommerfest an.|ordner",
    "klick auf spei chern|tabelle",
    "Trag bei Kabeltrommel die Menge vier ein.|tabelle",
    "geh auf monat|termin",
    "Antworte auf die Mail wegen der Parkplätze mit: alles klar, danke.|post",
    "öffne ein neues täb",
    "Buch Raum Ahorn für morgen um zehn.|web",
    "Schreib in den Kanal, dass der Hausmeister informiert ist.|chat",
],
("befehl", "indirekt"): [
    "könntest du mir vielleicht den lageplan aufmachen|ordner",
    "Ich bräuchte jetzt mal eine neue leere Mail.|post",
    "wärst du so lieb und machst die schrift kursiv|brief",
    "Es wäre nett, wenn du mir die Buchungen anzeigen könntest.|web",
    "ich würd gern sehen was nächsten monat ansteht|termin",
    "Kriegst du es hin, die Liste nach Menge zu ordnen?|tabelle",
    "äh magst du mal eben die einstellungen aufrufen",
    "Ich hätte gern das Protokoll vom März vor mir.|ordner",
    "vielleicht kannst du das fenster etwas kleiner machen",
    "Sei so gut und häng den Lageplan an die neue Mail.|post",
    "mir wäre lieber du zeigst das als wochenansicht|termin",
    "Würdest du bitte im Netz nachsehen, wann die Müllabfuhr kommt?",
],
("befehl", "ohne_verb"): [
    "posteingang|post",
    "Neuer Termin, Donnerstag, neun Uhr, Teambesprechung.|termin",
    "nächster monat|termin",
    "Zweite Zeile, Menge zwölf.|tabelle",
    "einmal zurück bitte|web",
    "Lageplan, per Mail, an mich selbst.|ordner",
    "lautstärke runter",
    "Neues Dokument.",
    "raum birke nachmittags|web",
    "Jarvis, Papierkorb.|ordner",
    "bildschirmfoto",
    "Und jetzt Drucken, zwei Exemplare.|brief",
],
("befehl", "bildschirmfrage"): [
    "was steht da in der nachricht von der haustechnik|chat",
    "Ist Raum Birke noch frei?|web",
    "wie viel toner haben wir laut liste|tabelle",
    "Wann ist die Brandschutzübung?|termin",
    "was für unterlagen sind in dem ordner drin|ordner",
    "Wie viele ungelesene Mails sind das?|post",
    "steht in der einladung eine uhrzeit drin|brief",
    "Lies mir die erste Mail vor.|post",
    "fass mir kurz zusammen was auf der seite steht|web",
    "Wo ist denn hier der Knopf zum Drucken?|brief",
    "was bedeutet die meldung da",
    "Jarvis, was habe ich am Freitag vor?|termin",
],
("befehl", "folgesatz"): [
    "und das gleiche für ahorn|web|5|getan: klick Raum Birke",
    "Jetzt noch fett.|brief|4|getan: klick Überschrift",
    "den danach auch|post|6|getan: klick Archivieren",
    "Und häng noch eine Null dran.|tabelle|8|getan: tippe 4",
    "okay speichern|brief|3|getan: tippe Beginn 16 Uhr",
    "Noch einen Monat weiter.|termin|5|getan: klick Vor",
    "und jetzt aufmachen|ordner|4|getan: klick Inventur.xlsx",
    "Dann schick es ab.|chat|7|getan: tippe Techniker kommt morgen",
    "das für die ganze spalte|tabelle|9|getan: klick Sortieren",
    "Und wie spät ist es dort?||6|gesagt: In Lissabon ist es eine Stunde früher.",
],
("befehl", "korrektur"): [
    "nee ich meinte den märz nicht den mai|ordner|4|getan: klick Protokoll Mai.docx",
    "Falsch, nimm Raum Ahorn.|web|3|getan: klick Raum Birke",
    "das war zu weit ein stück wieder hoch||5|getan: scrolle unten",
    "Nicht löschen, nur archivieren!|post|2|getan: klick Löschen",
    "vierzehn nicht vierzig|tabelle|6|getan: tippe 40",
    "Mach das rückgängig.|brief|5|getan: klick Kursiv",
    "ähm quatsch das sollte in den anderen kanal|chat|8|getan: tippe Fenster ist repariert",
    "Ich hab Dienstag gesagt, nicht Donnerstag.|termin|7|getan: tippe Donnerstag",
],
("befehl", "stopp"): [
    "stopp",
    "Halt, nicht senden!|post|2|getan: klick Verfassen",
    "lass das|web|3|getan: klick Weiter",
    "Jarvis, hör auf damit.",
    "warte warte brich das ab|ordner|2|getan: klick Papierkorb",
    "Nein, stopp, so war das nicht gemeint.|tabelle|4|getan: klick Sortieren",
],
("befehl", "mit_anrede"): [
    "Jarvis, mach mal das Postfach auf.",
    "hey jarvis such den lageplan|ordner",
    "Kannst du, Jarvis, den Termin am Freitag öffnen?|termin",
    "jarwis neue zeile|tabelle",
    "Drucken bitte, Jarvis.|brief",
    "also jarvis pass auf ich will den raum für freitag|web",
    "Jarvis? Wie wird das Wetter morgen?",
    "okay dschawis schließ das fenster",
],
("mehrdeutig", "mehrdeutig"): [
    "mach das mal zu",
    "Das sollte man vielleicht sichern.|brief",
    "das kann eigentlich so rausgehen|post",
    "hm und nun",
    "da müsste man noch mal gucken",
    "Ja, so kann das bleiben.|brief|9|getan: tippe Treffpunkt Innenhof",
    "das alte zeug kann eigentlich fort|ordner",
    "Zeigst du mir das?",
    "öffnen|post",
    "ach lassen wir das lieber so",
    "Den Freitag könnte man eintragen.|termin",
    "guck mal da|web",
],
}

FOLGEN = [
# Gespraech, dann Befehl
("folge_wechsel_zu_befehl", "befehl", "termin", [(0, "nein", "also die übung ist dann doch erst später"), (4, "nein", "Ja, ich sag den anderen Bescheid.")], "Jarvis, trag sie auf Donnerstag um zehn ein.", 6),
("folge_wechsel_zu_befehl", "befehl", "post", [(0, "nein", "Und wie läuft es sonst bei euch?"), (5, "nein", "na ja viel los"), (3, "nein", "Alles klar, bis dann, ciao.")], "so zeig mir die neuen mails", 4),
("folge_wechsel_zu_befehl", "befehl", "tabelle", [(0, "nein", "Wie viele Kartons sind da noch im Regal?"), (6, "nein", "äh sieben glaub ich")], "setz die menge auf sieben", 3),
("folge_wechsel_zu_befehl", "befehl", "ordner", [(0, "nein", "hast du den lageplan irgendwo"), (3, "nein", "Nee, warte, ich frag den Rechner.")], "wo liegt der lageplan", 2),
("folge_wechsel_zu_befehl", "befehl", "brief", [(0, "nein", "Klingt das freundlich genug für eine Einladung?"), (5, "nein", "die überschrift geht irgendwie unter")], "Mach sie größer.", 4),
("folge_wechsel_zu_befehl", "befehl", "web", [(0, "nein", "wir brauchen für morgen noch nen raum"), (4, "nein", "Nimm den mit dem Bildschirm."), (6, "nein", "ich glaub das ist ahorn")], "buch mal raum ahorn", 3),
("folge_wechsel_zu_befehl", "befehl", "chat", [(0, "nein", "Die Heizung macht schon wieder Krach."), (7, "nein", "sag das doch der technik")], "Schreib in den Kanal, die Heizung klopft wieder.", 5),
("folge_wechsel_zu_befehl", "befehl", "post", [(0, "ja", "öffne die mail zu den fensterputzern", "getan: klick Betreff Fensterputzer"), (15, "nein", "Die kommen ja schon am Montag."), (6, "nein", "stell dann die pflanzen weg")], "Jarvis, leite die an die Haustechnik weiter.", 12),
("folge_wechsel_zu_befehl", "befehl", "termin", [(0, "ja", "geh auf die nächste woche", "getan: klick Vor"), (4, "nein", "guck da ist alles voll")], "und wieder zurück", 3),
("folge_wechsel_zu_befehl", "befehl", "", [(0, "nein", "puh was für ein tag"), (30, "nein", "Ich hol mir was zu trinken.")], "Spiel etwas ruhige Musik.", 45),
# Befehl, dann Gespraech
("folge_wechsel_zu_gespraech", "gespraech", "post", [(0, "ja", "mach die oberste mail auf", "getan: klick Betreff Parkplätze"), (3, "nein", "Aha, ab Montag also.")], "Sag mal, hast du das mit den Parkplätzen mitbekommen?", 8),
("folge_wechsel_zu_gespraech", "gespraech", "brief", [(0, "ja", "Speicher die Einladung.", "getan: klick Speichern"), (4, "nein", "So, das wars für heute.")], "so du kannst jetzt auch speichern gehen feierabend", 9),
("folge_wechsel_zu_gespraech", "gespraech", "web", [(0, "ja", "zeig meine buchungen", "getan: klick Meine Buchungen"), (5, "nein", "Ich hab den Raum, du musst nichts mehr machen.")], "bring einfach deinen rechner mit", 4),
("folge_wechsel_zu_gespraech", "gespraech", "tabelle", [(0, "ja", "Sortier nach Lagerort.", "getan: klick Sortieren"), (3, "nein", "Siehst du, alles schön beieinander.")], "Schau, so hätte ich das gern auch bei euch.", 6),
("folge_wechsel_zu_gespraech", "gespraech", "ordner", [(0, "ja", "öffne die inventur", "getan: klick Inventur.xlsx"), (6, "nein", "hallo ja ich bins"), (3, "nein", "Du, bei mir ist die Liste gerade offen.")], "such du bei dir im archiv", 5),
("folge_wechsel_zu_gespraech", "gespraech", "termin", [(0, "ja", "Wann kommt die Lieferung?", "gesagt: Freitag um 8 Uhr."), (4, "nein", "Hast du gehört, ganz schön früh.")], "freitag um acht kannst du da schon hier sein", 7),
("folge_wechsel_zu_gespraech", "gespraech", "chat", [(0, "ja", "schreib ich komme gleich", "getan: tippe ich komme gleich"), (4, "ja", "und senden", "getan: klick Senden")], "Ich komm gleich, sag ich doch.", 25),
("folge_wechsel_zu_gespraech", "gespraech", "", [(0, "ja", "Jarvis, stell den Ton leiser.", "getan: taste leiser"), (3, "nein", "Die zwei hinten sind heute wieder wild.")], "und du bist jetzt auch mal leiser da hinten", 5),
("folge_wechsel_zu_gespraech", "gespraech", "post", [(0, "ja", "neue mail", "getan: klick Verfassen"), (7, "nein", "Moment, da ist jemand an der Tür."), (20, "nein", "Kommen Sie rein, einfach geradeaus.")], "legen Sie das Paket bitte da drüben ab", 8),
("folge_wechsel_zu_gespraech", "gespraech", "brief", [(0, "ja", "tipp beginn sechzehn uhr", "getan: tippe Beginn 16 Uhr"), (8, "nein", "Meinst du, die lesen das überhaupt?")], "Nee, das liest doch wieder keiner.", 5),
# Befehlskette
("folge_kette", "befehl", "ordner", [(0, "ja", "neuer ordner", "getan: klick Neuer Ordner"), (3, "ja", "nenn ihn sommerfest", "getan: tippe Sommerfest")], "und die bilder da rein", 6),
("folge_kette", "befehl", "post", [(0, "ja", "Neue Mail an die Haustechnik.", "getan: klick Verfassen"), (5, "ja", "Betreff Heizung.", "getan: tippe Heizung")], "darunter es klopft im zweiten stock", 7),
("folge_kette", "befehl", "termin", [(0, "ja", "neuer termin freitag", "getan: klick Neuer Termin"), (4, "nein", "ähm"), (3, "ja", "um acht", "getan: tippe 8 Uhr")], "Titel Lieferung annehmen.", 5),
("folge_kette", "befehl", "web", [(0, "ja", "datum morgen", "getan: tippe morgen"), (4, "ja", "uhrzeit vierzehn uhr", "getan: tippe 14 Uhr")], "weiter", 3),
("folge_kette", "befehl", "tabelle", [(0, "ja", "Neue Zeile.", "getan: klick Neue Zeile"), (3, "ja", "Klebeband", "getan: tippe Klebeband"), (4, "ja", "menge drei", "getan: tippe 3")], "lagerort schrank am eingang", 6),
# Gespraech, das befehlsartig endet
("folge_gespraech", "gespraech", "", [(0, "nein", "bist du noch dran"), (3, "nein", "Gut, dann machen wir das zusammen."), (5, "nein", "Was siehst du gerade?")], "dann klick auf weiter", 6),
("folge_gespraech", "gespraech", "brief", [(0, "nein", "Ich diktier dir das eben, hast du was zum Schreiben?"), (4, "nein", "ja leg los")], "Überschrift Hausordnung.", 3),
("folge_gespraech", "gespraech", "post", [(0, "nein", "da ist schon wieder so eine komische mail gekommen"), (4, "nein", "Was steht denn drin?"), (3, "nein", "konto gesperrt sofort bestätigen")], "Bloß nicht anklicken, lösch das.", 4),
("folge_gespraech", "gespraech", "tabelle", [(0, "nein", "Wollen wir die Liste kurz durchgehen?"), (5, "nein", "klar fang an")], "Ordner A4, zehn Stück, Haken dran.", 6),
("folge_gespraech", "gespraech", "", [(0, "nein", "räumst du bitte dein zimmer auf"), (8, "nein", "Gleich!")], "nicht gleich, jetzt, und mach die musik aus", 4),
]


def _kontext(sek, was):
    """Wie Skydive.kontext(): nur unter 20 Sekunden."""
    return f"vor {sek} Sekunden {was}" if was and int(sek) < 20 else ""


def alle():
    """dict je Eintrag: klasse, art, satz, schirm (Text), kontext (wie Skydive.kontext()), davor [(sek, "ja"/"nein", satz[, was])], sek (Abstand zur Aeusserung davor)."""
    for (klasse, art), eintraege in SAETZE.items():
        for e in eintraege:
            satz, schirm, sek, was = (e.split("|") + ["", "", ""])[:4]
            yield dict(klasse=klasse, art=art, satz=satz, schirm=SCHIRME[schirm] if schirm else "", kontext=_kontext(sek, was), davor=[], sek=None)
    for art, klasse, schirm, davor, satz, sek in FOLGEN:
        kontext, seit = "", sek
        for d in reversed(davor):   # die juengste Jarvis-Aktion zaehlt
            if d[1] == "ja": kontext = _kontext(seit, d[3]); break
            seit += d[0]
        yield dict(klasse=klasse, art=art, satz=satz, schirm=SCHIRME[schirm] if schirm else "", kontext=kontext, davor=davor, sek=sek)


if __name__ == "__main__":   # Selbsttest ohne Studio, nur Zaehler
    import collections, re, gemeint_frisch, gemeint_saetze
    norm = lambda t: " ".join(re.sub(r"[^\w ]", " ", t.lower()).split())
    e = list(alle())
    for x in e:
        assert x["klasse"] in ("befehl", "gespraech", "mehrdeutig") and x["art"] and norm(x["satz"]), "Feld fehlt"
        assert (x["klasse"] == "mehrdeutig") == (x["art"] == "mehrdeutig"), "Klasse/Art passen nicht"
    for _, _, _, davor, _, sek in FOLGEN:
        assert 3 <= len(davor) + 1 <= 6, "Folgenlaenge"
        assert sek > 0 and davor[0][0] == 0 and all(d[1] in ("ja", "nein") and (len(d) == 4) == (d[1] == "ja") for d in davor), "davor unvollstaendig"
    saetze = [norm(x["satz"]) for x in e]
    assert len(saetze) == len(set(saetze)), "doppelter Satz"
    alt = {norm(a[3]) for m in (gemeint_frisch, gemeint_saetze) for a in m.alle()}
    print("Ueberschneidungen mit aelteren Saetzen:", len(alt & set(saetze)))
    assert not alt & set(saetze)
    for (klasse, art), n in collections.Counter((x["klasse"], x["art"]) for x in e).items(): print(klasse, art, n)
    for klasse, n in collections.Counter(x["klasse"] for x in e).items(): print("Summe", klasse, n)
    print("Summe", len(e), "davon Folgen", len(FOLGEN), "| mit Fenster", sum(bool(x["schirm"]) for x in e), "| mit Jarvis-Kontext", sum(bool(x["kontext"]) for x in e))
