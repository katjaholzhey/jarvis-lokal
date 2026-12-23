"""Grosser Pruefsatz "Meint er mich?" (alles erfunden). Feste Aufteilung per Hash: drei Viertel ueb, ein Viertel pruef.
Am Filter nur mit den ueb-Saetzen arbeiten; die pruef-Saetze weder lesen noch als Beispiel in den Filter uebernehmen.
Ein Eintrag: "Satz|Schirm|Sekunden seit der letzten Jarvis-Aktion|was Jarvis da tat" (alles hinter dem Satz optional)."""
import hashlib

SCHIRME = {
    "mail": "Microsoft Outlook, Posteingang: Neue E-Mail, Antworten, Allen antworten, Weiterleiten, Löschen, Archivieren, Suchen, Kalender, Entwürfe, Gesendete Elemente, Rechnung März, Protokoll Teamrunde, Angebot Gartenzaun",
    "chat": "Microsoft Teams, Chat Projektgruppe: Aktivität, Chat, Teams, Kalender, Anrufe, Dateien, Nachricht eingeben, Senden, Besprechen, Freigeben, Stumm, Kamera, Verlassen",
    "tabelle": "Microsoft Excel, Bestellliste.xlsx: Start, Einfügen, Formeln, Speichern, Filtern, Sortieren, Summe, Zelle B4, Artikel, Menge, Preis, Lieferant",
    "web": "Google Chrome, Buchshop Seitenwind: Suchen, In den Warenkorb, Zur Kasse, Anmelden, Kontakt, Zurück, Weiter, Taschenlampe 12 Euro, Notizbuch blau, Filter, Bewertungen",
    "doc": "Microsoft Word, Entwurf Einladung.docx: Speichern, Drucken, Freigeben, Fett, Kursiv, Überschrift, Liebe Nachbarn, Sommerfest, Anmeldung bis Freitag",
    "finder": "Finder, Downloads: Neuer Ordner, Suchen, Papierkorb, Rechnungen, Fotos Ausflug, Vertrag_Entwurf.pdf, Liste.csv, Präsentation.pptx",
    "termine": "Kalender, Woche 3: Neuer Termin, Heute, Tag, Woche, Monat, Zahnarzt Dienstag 10 Uhr, Teamrunde Mittwoch, Inventur Freitag",
    "call": "Zoom, Besprechung: Stumm schalten, Video starten, Teilnehmer, Chat, Bildschirm freigeben, Aufzeichnen, Reaktionen, Beenden",
}

# (Klasse, Art) -> Saetze. Klassen: befehl (an Jarvis), gespraech (an niemanden oder an Menschen), mehrdeutig
SAETZE = {
("gespraech", "bitte_mensch"): [
    "Kannst du mir die Datei schicken|mail", "Schickst du mir nachher noch den Link|chat", "Könntest du das Protokoll heute fertig machen|doc", "Leitest du mir die Einladung weiter|mail",
    "Machst du bitte die Tür hinter dir zu", "Kannst du mal kurz rüberkommen|tabelle", "Bringst du mir einen Tee mit", "Würdest du die Liste nochmal durchgehen, bevor du gehst|tabelle",
    "Kannst du das für mich ausdrucken und unterschreiben|finder", "Trag du dich bitte selber in den Kalender ein|termine", "Rufst du den Hausmeister an, der Drucker klemmt wieder", "Kannst du deinen Bildschirm mal freigeben|call",
    "Mach doch bitte dein Mikro aus, da rauscht was|call", "Schreibst du heute das Protokoll|doc", "Kannst du mir kurz dein Ladekabel leihen", "Speicher dir bitte meine neue Nummer ein",
    "Gibst du mir Bescheid, wenn die Lieferung da ist|web", "Kannst du den Beamer schon mal anschließen|call",
],
("gespraech", "telefon_video"): [
    "Hallo, ja, ich höre dich jetzt ganz gut|call", "Du bist noch stumm|call", "Siehst du meinen Bildschirm|call", "Warte, ich teile das gerade mal|call|8|getan: klick Freigeben",
    "Nein, am Donnerstag kann ich leider nicht|termine", "Dann schicke ich Ihnen das Angebot heute noch zu|mail", "Können Sie mich noch verstehen|call", "Ich rufe dich in fünf Minuten zurück",
    "Buchstabieren Sie mir bitte kurz Ihren Nachnamen|doc", "Alles klar, dann machen wir das so, schönen Feierabend|chat", "Moment, ich suche eben Ihre Unterlagen raus|finder", "Ja, die Rechnung liegt mir gerade vor|mail",
    "Könnten Sie das nochmal wiederholen, die Verbindung war weg|call", "Ich lege dich kurz auf laut", "Klick mal bei dir unten auf Teilnehmer, dann siehst du alle|call", "Grüß zu Hause, bis nächste Woche",
    "Wir sehen Sie, aber wir hören Sie nicht|call",
],
("gespraech", "besprechung"): [
    "Wer kommt denn alles|termine", "Sind wir vollzählig oder fehlt noch jemand|call", "Wer übernimmt das Protokoll|doc", "Wann wollen wir die nächste Runde machen|termine",
    "Hat jemand noch eine Frage dazu|call", "Was haltet ihr von dem zweiten Entwurf|doc", "Wie weit seid ihr mit der Bestellliste|tabelle", "Können wir den Punkt auf nächste Woche verschieben|termine",
    "Wer hat die Datei zuletzt bearbeitet, weiß das jemand|tabelle", "Sollen wir erst Pause machen", "Was kostet uns das am Ende|tabelle", "Wer meldet sich beim Lieferanten|mail",
    "Ist der Termin am Freitag jetzt fix|termine", "Habt ihr die neue Fassung schon alle bekommen|mail", "Wollen wir das kurz am Bildschirm zusammen ansehen|call", "Und wer bezahlt die Getränke",
    "Gibt es dazu schon eine Rückmeldung vom Vermieter|mail",
],
("gespraech", "selbstgespraech"): [
    "Wo hab ich denn jetzt die Datei hingespeichert|finder", "So, was wollte ich eigentlich machen", "Ach Mist, falscher Ordner|finder", "Erst die Mails, dann der Rest|mail",
    "Hm, das sieht irgendwie komisch aus|tabelle", "Na toll, schon wieder abgestürzt", "Ich müsste das eigentlich mal aufräumen|finder", "Wieso ist die Summe denn so hoch|tabelle",
    "Gleich hab ich's|doc", "Nee, so kann ich das nicht rausschicken|mail", "Das mach ich morgen fertig|doc", "Wie hieß der nochmal|mail",
    "Okay, der Kaffee ist alle", "Jetzt such ich mir erstmal die Unterlagen zusammen|finder", "Komisch, gestern ging das noch|web|12|getan: rollen runter",
    "Puh, was für ein Tag", "Vielleicht nehme ich doch das blaue Notizbuch|web",
],
("gespraech", "vorlesen"): [
    "Sehr geehrte Damen und Herren, hiermit bestätigen wir den Eingang Ihrer Bestellung|mail", "Liebe Nachbarn, am Samstag laden wir herzlich zum Sommerfest ein|doc", "Anmeldung bitte bis spätestens Freitag|doc", "Da steht, die Lieferung verzögert sich um zwei Wochen|mail",
    "Hier schreibt er, bitte senden Sie uns das unterschriebene Formular zurück|mail", "Artikel Notizbuch, Menge vierzig, Preis drei Euro|tabelle", "Bitte klicken Sie auf den Link, um Ihr Passwort zu ändern, steht hier|mail", "Zahnarzt Dienstag zehn Uhr, Teamrunde Mittwoch|termine",
    "Kapitel drei, die Vorbereitung beginnt am frühen Morgen", "In der Anleitung steht, öffnen Sie zuerst die hintere Klappe", "Betreff Angebot Gartenzaun, Anhang zwei Seiten|mail", "Nur noch drei Stück auf Lager, jetzt bestellen|web",
    "Achtung, nicht speichern, solange der Import läuft, so heißt es hier|tabelle", "Vier von fünf Sternen, die Lampe ist sehr hell|web", "Tagesordnung Punkt eins Begrüßung, Punkt zwei Haushalt|doc",
    "Herzliche Grüße und ein schönes Wochenende|mail",
],
("gespraech", "app_knopf"): [
    "Outlook spinnt heute schon den ganzen Morgen|mail", "Der Senden-Knopf ist bei mir ganz grau|mail", "In Excel ist die Formel schon wieder weg|tabelle", "Teams hat mich dreimal rausgeworfen|chat",
    "Word und ich werden keine Freunde mehr|doc", "Der Papierkorb ist bei mir nie leer|finder", "Zoom will schon wieder ein Update|call", "Unter Datei, Speichern unter, findest du das bei dir|doc",
    "Die Suchen-Funktion in dem Shop taugt nichts|web", "Auf Archivieren drücke ich nie, ich lösche lieber gleich|mail", "Chrome frisst bei mir den ganzen Speicher|web", "Der Filter in der Tabelle steht noch auf März|tabelle",
    "Beim Kalender fehlt mir die Monatsansicht|termine", "Allen antworten ist bei uns eigentlich verboten|mail", "Wenn du auf Weiter klickst, kommt erst die Kasse|web", "Der Finder zeigt die Fotos nicht mehr an|finder",
],
("gespraech", "zitat"): [
    "Und dann hab ich gesagt, mach das Fenster zu", "Er meinte nur, lösch die Mail einfach|mail", "Sie hat wirklich gesagt, schick das sofort raus|mail", "Ich so, öffne doch erstmal den Anhang|mail",
    "Und der Kunde dann, bestellen Sie das bitte für mich|web", "Meine Mutter sagt immer, speicher das doch mal ab|doc", "Da ruft der, klick bloß nicht auf den Link|mail", "Sein Spruch war, such nicht so lange, frag einfach|finder",
    "Ich hab ihr geschrieben, komm um zehn ins Büro|chat", "Dann kam die Ansage, alle Kameras an|call", "Der Trainer hat gesagt, scroll nicht ewig, nimm die Suche|web", "Und ich dachte nur, schließ endlich den Tab|web",
    "Er fragte dann, wie spät ist es eigentlich", "Sie rief, mach das nicht, das ist die alte Version|doc|15|getan: klick Speichern", "Da stand groß, jetzt kaufen, und ich hab gelacht|web",
],
("gespraech", "erzaehlen"): [
    "Gestern hab ich zwei Stunden an der Tabelle gesessen|tabelle", "Ich habe die Rechnung schon letzte Woche weitergeleitet|mail", "Mein Rechner hat heute Morgen ewig gebraucht", "Die haben die ganze Webseite neu gemacht|web",
    "Ich hab aus Versehen den falschen Ordner gelöscht|finder", "Nachher öffne ich noch die Bewerbungsmappe und dann reicht es|finder", "Wir sind jetzt komplett auf den neuen Kalender umgezogen|termine", "Die Einladung ging an über hundert Leute raus|mail",
    "Ich klicke da gerade durch und finde einfach nichts|web", "Als ich das Dokument aufgemacht habe, war alles verschoben|doc", "Der hat einfach mitten im Gespräch aufgezeichnet|call", "Früher musste man das noch alles von Hand eintragen|tabelle",
    "Ich wollte eigentlich nur schnell nach Flügen schauen und dann war es Mitternacht|web", "Das Update hat meine ganzen Fenster durcheinandergebracht|finder|6|getan: taste cmd+w", "Ich schreibe ihm heute Abend zurück|mail",
],
("gespraech", "diktat_mensch"): [
    "Schreib auf, Milch, Eier und zwei Brote", "Notier dir mal, Treffpunkt ist um halb neun am Eingang", "Schreib dir das auf, Raum zwölf im zweiten Stock|termine", "Also tipp ein, Vorname zuerst, dann der Nachname|doc",
    "Du schreibst jetzt, sehr geehrter Herr Sommer, Komma|doc", "Nimm mal auf, der Schlüssel liegt beim Nachbarn", "Schreib ruhig dazu, dass wir erst ab Montag liefern können|mail", "Trag bei dir die Menge vierzig ein, nicht vierzehn|tabelle",
    "Setz da noch ein Ausrufezeichen hin, sagt die Chefin immer|doc", "Schreib ihr, wir melden uns, aber mach du das von deinem Handy|chat", "Merk dir bitte, donnerstags ist hier keiner|termine", "Und unten drunter kommt dein Name, nicht meiner|mail",
],
("gespraech", "einwurf"): [
    "ja genau", "mach mal|chat", "stimmt|doc", "ach so|mail", "nee oder|tabelle", "na gut", "echt jetzt|web", "warte mal|call", "kann sein|termine", "eben|chat", "gerne doch", "sag ich doch|mail",
    "lass gut sein|finder", "ja ja, gleich|doc|18|getan: klick Fett", "okay super|mail|5|getan: klick Archivieren", "aha, interessant|web|9|gesagt: Die Lampe kostet 12 Euro", "bis dann|call",
    "danke dir, das war lieb|chat|7|getan: klick Senden",
],
("befehl", "kurz"): [
    "Öffne die Entwürfe|mail", "Neue E-Mail|mail", "Klick auf Antworten|mail", "Speicher das Dokument|doc", "Sortier nach Preis|tabelle", "In den Warenkorb|web", "Zeig die Monatsansicht|termine", "Video aus|call",
    "Öffne Rechnungen|finder", "Markier die Überschrift fett|doc", "Such nach Taschenlampe|web", "Stumm schalten|call", "Archivier das|mail", "Druck die Einladung|doc", "Geh auf Dateien|chat", "Starte den Rechner",
    "Nächster Tab|web", "Leer den Filter|tabelle",
],
("befehl", "lang"): [
    "Schreib eine Mail an die Hausverwaltung, dass die Heizung im Flur seit gestern kalt ist|mail", "Leg für Donnerstag um 15 Uhr einen Termin Werkstatt an und erinnere mich eine Stunde vorher|termine",
    "Such in den Downloads alle Rechnungen und pack sie in einen neuen Ordner Buchhaltung|finder", "Trag in die Liste zwanzig blaue Notizbücher mit drei Euro pro Stück ein|tabelle",
    "Füg unter der Überschrift einen Absatz ein, dass bei Regen im Saal gefeiert wird|doc", "Schreib in den Chat, dass ich zehn Minuten später komme, aber noch nicht absenden|chat",
    "Beantworte die Mail zum Gartenzaun mit einer freundlichen Absage|mail", "Such mir im Netz die Öffnungszeiten vom Wertstoffhof und schreib sie mir in eine Notiz|web",
    "Diktat: Hallo zusammen, die Teamrunde fällt diese Woche aus, wir holen sie nach|chat", "Verschieb den Zahnarzt auf nächsten Dienstag um elf|termine",
    "Benenne den Vertragsentwurf um in Vertrag endgültig mit dem heutigen Datum|finder", "Rechne die Spalte Preis zusammen und schreib die Summe darunter|tabelle",
    "Leite die Rechnung vom März an die Buchhaltung weiter und schreib dazu, bitte bis Freitag bezahlen|mail", "Leg das Notizbuch zweimal in den Warenkorb und geh dann zur Kasse|web",
    "Öffne Word, mach ein leeres Dokument auf und schreib als Titel Packliste",
],
("befehl", "hoeflich"): [
    "Kannst du mal die Entwürfe aufmachen|mail", "Könntest du mir bitte den Kalender für nächste Woche zeigen|termine", "Würdest du das Dokument speichern und schließen|doc", "Kannst du mal nach Regenjacken suchen|web",
    "Magst du mir die Tabelle nach Lieferant sortieren|tabelle", "Kannst du bitte die neueste Datei in den Downloads öffnen|finder", "Wäre nett, wenn du mich stumm schaltest|call", "Könntest du der Projektgruppe schreiben, dass alles fertig ist|chat",
    "Ich hätte gern die Schrift etwas größer|doc", "Kannst du mir kurz vorlesen, was in der obersten Mail steht|mail", "Mir wäre es lieber, wenn der Termin eine halbe Stunde später anfängt, änderst du das|termine", "Kannst du mal das Fenster nach links schieben|finder",
    "Würdest du mir einen neuen Ordner Urlaub anlegen|finder", "Kannst du mal eben die Aufzeichnung starten|call", "Sei so gut und mach den Tab wieder zu|web", "Dürfte ich die Rechnung vom März sehen|mail",
],
("befehl", "frage_schirm"): [
    "Was steht in der obersten Mail|mail", "Von wem ist die Rechnung|mail", "Wann ist die Teamrunde|termine", "Was kostet die Taschenlampe|web", "Wie viele Zeilen hat die Liste|tabelle", "Welche Dateien liegen hier|finder",
    "Bis wann muss man sich anmelden|doc", "Wer hat zuletzt in den Chat geschrieben|chat", "Habe ich am Freitag noch etwas vor|termine", "Was ist die Summe in Spalte Preis|tabelle", "Wie viele Teilnehmer sind drin|call",
    "Gibt es eine Mail vom Vermieter|mail", "Welches Programm ist das gerade|doc", "Wie sind die Bewertungen für die Lampe|web", "Ist der Anhang schon dabei|mail", "Wie viel Uhr ist der Zahnarzt|termine",
],
("befehl", "fuellwort_verhoerer"): [
    "Äh, mach mal bitte den Posteingang auf|mail", "Also, ähm, such doch mal nach dem Protokoll|finder", "So, jetzt klick mal da auf Weiter|web", "Öffne Autlock", "Geh auf Tiems|finder", "Mach mal Exel auf",
    "Klick auf Ant Worten|mail", "Speichan bitte|doc", "Ähm, die Tabelle, also sortier die mal nach Menge|tabelle", "Ja also dann öffne halt den Kalender|mail", "Scrol runter|web", "Neuer Termien morgen neun Uhr|termine",
    "Und, ähm, leg das äh in den Warenkorb|web", "Schreib Mail an das Planungsbüro wegen wegen dem Zaun|mail", "Mach mal ähm den Chat auf|call", "Fette die Über Schrift|doc",
],
("befehl", "folge"): [
    "Und jetzt das nächste|mail|4|getan: klick Archivieren", "Nochmal|web|3|getan: klick Weiter", "Den darunter|finder|6|getan: klick Rechnungen", "Nein, die andere Mail|mail|5|getan: doppel Rechnung März",
    "Und jetzt speichern|doc|7|getan: tippe Anmeldung bis Freitag", "Doch nicht, mach das rückgängig|tabelle|4|getan: klick Sortieren", "Das Gleiche für die nächste Zeile|tabelle|9|getan: tippe 40", "Weiter runter|web|2|getan: rollen runter",
    "Jetzt zumachen|finder|8|getan: doppel Liste.csv", "Und absenden|mail|10|getan: schreib Antwort an die Hausverwaltung", "Noch eine Woche weiter|termine|5|getan: klick Weiter", "Lieber kursiv|doc|6|getan: klick Fett",
    "Ja, genau den|finder|7|gefragt: Meinst du Vertrag_Entwurf.pdf?", "Den vom Mittwoch|termine|8|gefragt: Welchen Termin soll ich verschieben?", "An die Projektgruppe|chat|5|gefragt: An wen soll die Nachricht gehen?",
    "Ja, mach das|mail|4|gefragt: Soll ich das senden?", "Nein, noch nicht|mail|6|gefragt: Soll ich das senden?", "Und wie spät ist es|doc|11|getan: klick Speichern",
],
("befehl", "wissen_system"): [
    "Wie viel ist 17 mal 23|tabelle", "Was heißt Lieferschein auf Englisch|mail", "Welches Datum ist übermorgen", "Wie spät ist es in Tokio", "Mach den Bildschirm heller|finder", "Stell die Lautstärke leiser|call",
    "Minimier alle Fenster|doc", "Wie schreibt man Rhythmus|doc", "Rechne mir 19 Prozent auf 80 Euro aus|tabelle", "Öffne die Systemeinstellungen",
],
("mehrdeutig", "kurz"): [
    "Mach das zu", "Kannst du das nochmal machen", "Zeig mal|chat", "Schick das ab|mail", "Lösch das|doc", "Such mal weiter|finder", "Nimm den anderen|web", "Ja klar|mail|5|gefragt: Soll ich das senden?",
    "Okay|web|4|gefragt: Soll ich das wirklich kaufen oder bezahlen?", "Nee, lass mal|chat|8|getan: klick Freigeben", "Und jetzt|call",
],
("mehrdeutig", "bitte"): [
    "Kannst du mir das schicken|mail", "Schreib ihm, dass es klappt", "Mach mal den Ton aus|call", "Kannst du kurz nachschauen, wann das war|termine", "Ruf den Lieferanten an|tabelle",
    "Leg das bitte ab|finder", "Kannst du das größer machen", "Trag das mal ein|termine", "Guck mal, ob da was Neues gekommen ist|mail",
],
("mehrdeutig", "frage"): [
    "Wann war das nochmal|termine", "Was steht da|call", "Hast du das gespeichert|doc|12|getan: tippe Sommerfest", "Wie viel war das jetzt|tabelle", "Wo ist denn die Liste|finder", "Geht das auch anders",
],
}


def alle():
    """(klasse, art, teil, satz, schirm-Text, kontext wie Skydive.kontext())"""
    for (klasse, art), eintraege in SAETZE.items():
        for e in eintraege:
            satz, schirm, sek, was = (e.split("|") + ["", "", ""])[:4]
            teil = "pruef" if hashlib.sha1(satz.encode()).digest()[0] % 4 == 0 else "ueb"
            yield klasse, art, teil, satz, SCHIRME[schirm] if schirm else "", f"vor {sek} Sekunden {was}" if sek and int(sek) < 20 else ""


_s = [x[3] for x in alle()]
assert len(_s) == len(set(_s)), sorted({x for x in _s if _s.count(x) > 1})
if __name__ == "__main__":
    import collections
    for k, n in sorted(collections.Counter((x[0], x[2]) for x in alle()).items()): print(*k, n)
