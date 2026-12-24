"""Unabhaengiger Pruefsatz "Meint er mich?" (alles erfunden). Je Art feste Haelfte/Haelfte nach Hash: ueb und pruef.
Wer am Filter arbeitet, liest diese Datei NICHT: ueb-Fehler zeigt `python3 pruefung_gemeint.py`, von pruef nur Zahlen.
Ein Eintrag: "Satz|Schirm|Sekunden seit der letzten Jarvis-Aktion|was Jarvis da tat" (alles hinter dem Satz optional)."""
import hashlib

SCHIRME = {
    "post": "Mail, Eingang: Neue Nachricht, Antworten, Weiterleiten, Ablage, Papierkorb, Suchen, Betreff Lieferung Regale, Betreff Raumplan, Betreff Stromablesung, Senden",
    "raum": "Slack, Kanal allgemein: Nachricht schreiben, Senden, Threads, Erwähnungen, Huddle starten, Dateien, Lesezeichen, Kanal durchsuchen",
    "blatt": "Numbers, Inventar: Tabelle 1, Spalte A Gerät, Spalte B Standort, Spalte C Anzahl, Sortieren, Filter, Diagramm, Zeile hinzufügen",
    "shop": "Safari, Gartenmarkt Grünfink: Suche, Warenkorb, Kasse, Gießkanne 9 Euro, Blumenerde 7 Euro, Rankgitter, Mehr anzeigen, Filialen, Newsletter abonnieren",
    "text": "Pages, Aushang Teeküche: Teilen, Exportieren, Fett, Schriftgröße, Liebe Mitbewohner der Etage, Kühlschrank wird geleert, Freitag 16 Uhr",
    "dateien": "Finder, Projektablage: Neuer Ordner, Suchen, Liste, Symbole, Grundriss.pdf, Angebot Teppich.docx, Messeplan.xlsx, Fotos Lager, Alt",
    "woche": "Kalender, Wochenansicht: Neues Ereignis, Heute, Vor, Zurück, Woche, Monat, Werkstatt Montag 9 Uhr, Abnahme Donnerstag 14 Uhr",
    "bahn": "Google Chrome, Fahrplanauskunft: Von, Nach, Datum, Uhrzeit, Suchen, Früher, Später, Verbindung 8:14, Verbindung 9:02, Details",
    "konferenz": "Webex, Raum Planung: Stummschalten, Video, Freigeben, Teilnehmerliste, Chatfenster, Hand heben, Verlassen",
    "einstellung": "Systemeinstellungen: WLAN, Bluetooth, Mitteilungen, Ton, Bildschirme, Drucker, Tastatur, Suchen",
}

# (Klasse, Art) -> Saetze. Klassen: befehl (an Jarvis), gespraech (an niemanden oder an Menschen), mehrdeutig
SAETZE = {
("gespraech", "befehlsform_mensch"): [
    "Drück mal am Aufzug auf den Knopf für den dritten Stock", "Speicher das bitte bei dir ab, dann haben wir es doppelt|dateien", "Mach dir ruhig eine Kopie davon, ich brauch sie nicht|blatt",
    "Trag das in deinen Kalender ein, sonst vergisst du es wieder|woche", "Schieb den Stuhl mal ein Stück nach links", "Gib oben am Drucker deine Nummer ein und warte kurz",
    "Such du den Schlüssel im Flur, ich schau in der Küche", "Öffne du schon mal die Pakete, die unten stehen", "Leg auf, wenn wieder keiner rangeht",
    "Nimm dir den letzten Keks, bevor er hart wird", "Schreib dir das auf, das fragt er bestimmt nochmal|raum", "Klick bei dir einfach alles weg, das ist nur Werbung|post",
    "Lösch die Nummer ruhig aus deinem Handy|post", "Zieh den Stecker, zähl bis zehn und steck ihn wieder rein|einstellung", "Lad dein Telefon drüben auf, hier ist keine Dose frei",
    "Schick ihm doch einfach ein Foto vom Zählerstand|post|7|getan: klick Betreff Stromablesung", "Mach weiter, ich hör dir zu", "Scanne das bitte unten ein, unser Gerät hier spinnt|dateien",
],
("gespraech", "zitiert"): [
    "Klick auf Senden, hat er gesagt, und dann war die halbe Liste weg|post", "Und sie so: mach das Fenster zu, mir ist kalt", "Im Handbuch steht, drücke drei Sekunden auf die Taste",
    "Er meinte nur, such dir halt einen anderen Raum", "Da kam die Meldung, bitte starten Sie den Rechner neu|einstellung", "Ich hab ihr gesagt, öffne die Datei nicht, und was macht sie|dateien",
    "Der Techniker sagte, geh auf Einstellungen und dann auf Drucker, aber das hat nichts gebracht|einstellung", "Die Ansage lautet, drücken Sie die Eins für den Empfang",
    "Auf dem Zettel stand, lösch das Licht, wenn du gehst", "Sein Spruch ist immer, speichern, speichern, speichern|text", "Meine Mutter ruft dann, komm sofort runter, das Essen wird kalt",
    "Sie schrieb zurück, schick mir die Verbindung um neun Uhr zwei|bahn", "Und der Chef nur so, sortier das mal nach Standort|blatt", "Stopp, hat die Frau am Empfang gerufen, so geht das nicht",
],
("gespraech", "telefon_anleitung"): [
    "Jetzt oben rechts auf Einstellungen|einstellung", "Genau, und dann klickst du auf das kleine Zahnrad|raum", "Siehst du unten den grauen Knopf? Den einmal drücken",
    "So, jetzt tipp dein Kennwort ein und bestätige|einstellung", "Nein, nicht das, das Symbol daneben, das mit dem Pfeil|konferenz", "Scroll bei dir mal ganz nach unten, da steht die Filiale|shop",
    "Mach das Fenster zu und öffne es nochmal, sag mir, was dann kommt", "Gehen Sie bitte auf Datei und dann auf Exportieren|text", "Und jetzt wählen Sie den Ordner Alt aus, ja, genau den|dateien",
    "Da müsste jetzt Teilen stehen, klick da mal drauf|text", "Nicht speichern, erst abbrechen bei dir|blatt", "Gib mal in die Suche dein Ziel ein und dann auf Später|bahn",
    "Haben Sie es? Dann jetzt auf Weiter|shop", "Rechtsklick auf die Datei und umbenennen, ich warte|dateien", "Schalt dein Video aus, dann wird der Ton besser|konferenz",
    "Okay, und darunter gibt es einen Haken, den nimmst du raus|post|9|getan: klick Antworten", "Drück bei dir die Windows Taste und schreib Drucker", "Und als Nächstes den Regler ganz nach rechts schieben|einstellung",
],
("gespraech", "vorlesen"): [
    "Betreff Lieferung Regale, Eingang voraussichtlich Kalenderwoche vier|post", "Kühlschrank wird geleert, Freitag sechzehn Uhr|text", "Gießkanne neun Euro, Blumenerde sieben Euro, aha|shop",
    "Abfahrt acht Uhr vierzehn, einmal umsteigen, Ankunft kurz vor zwölf|bahn", "Fehler: Das Gerät konnte nicht gefunden werden|einstellung", "Möchten Sie die Änderungen sichern, steht da|text",
    "Hier steht, klicken Sie auf den Link, um Ihr Konto zu bestätigen|post", "Werkstatt Montag neun Uhr, Abnahme Donnerstag vierzehn Uhr|woche", "Spalte B Standort, Keller, Keller, Empfang, Lager|blatt",
    "Zu verschenken: zwei Bürostühle, bitte selbst abholen|raum", "Grundriss, Angebot Teppich, Messeplan, mehr ist da nicht|dateien", "Ihre Sitzung ist abgelaufen, melden Sie sich erneut an|shop|12|getan: klick Kasse",
],
("gespraech", "diktat_mensch"): [
    "Also schreib auf: sechs Stehlampen, zwei Verlängerungen, eine Leiter", "Notier mal bitte, Raum zwölf ist ab März frei|woche", "Schreib du: Sehr geehrte Damen und Herren, hiermit kündigen wir den Vertrag|text",
    "Komma, und bitten um eine schriftliche Bestätigung, Punkt", "Hast du einen Stift? Null drei null, dann viermal die Sieben", "Setz unter die Liste noch Kaffeefilter und Spülmittel|blatt",
    "Schreibst du mit? Erstens die Schlüssel, zweitens die Parkkarten", "Der Absatz soll so anfangen: Liebe Nachbarn, am Samstag wird es laut|text", "Und darunter, mit freundlichen Grüßen, den Rest kennst du|post",
    "Trag bei Anzahl eine Vier ein, ich diktiere dir die nächste gleich|blatt", "Antworte ihm, dass wir erst nächste Woche können, du hast ja die Adresse|post", "Buchstabiert wird das mit Doppel T und Ypsilon",
],
("gespraech", "selbstgespraech"): [
    "So, wo war denn jetzt wieder das Excel|blatt", "Ach, Slack hat schon wieder neu gestartet|raum", "Hm, Chrome frisst heute den ganzen Speicher",
    "Na toll, der Kalender zeigt wieder die falsche Woche|woche", "Erst die Mails, dann der Messeplan, dann Mittag|post", "Irgendwo im Finder muss das doch liegen|dateien",
    "Ich mach das jetzt einfach in Word und fertig|text", "Safari, Safari, warum lädst du nicht|shop", "Kurz noch speichern und dann Kaffee|text",
    "Wenn ich jetzt auf Senden klicke, gibt es kein Zurück mehr|post|15|getan: tippe Nachricht", "Eigentlich müsste man den Ordner Alt mal löschen|dateien", "Das Passwort, das Passwort, wie war das nochmal|einstellung",
    "Outlook war mir irgendwie lieber", "Okay, weiter im Text",
],
("gespraech", "besprechung"): [
    "Wer übernimmt bis Donnerstag die Abnahme|woche", "Können wir den Punkt Teppich auf nächstes Mal schieben|dateien", "Hat jemand die Zahlen vom Lager schon zusammen|blatt",
    "Wollen wir das im Kanal posten oder lieber per Mail|raum", "Wie viele Geräte stehen denn jetzt im Keller|blatt", "Soll ich mal den Grundriss an die Wand werfen|dateien",
    "Seht ihr alle die Folie, oder ist das nur bei mir schwarz|konferenz", "Wann machen wir eigentlich die Stromablesung|post", "Macht einer von euch das Protokoll|konferenz",
    "Gibt es noch Fragen zum Messeplan|dateien", "Was spricht dagegen, das Treffen einfach zu streichen|woche", "Fangen wir an oder warten wir noch auf die anderen|konferenz",
],
("gespraech", "halbsatz"): [
    "Kannst du mal eben die, ach nee, lass", "Und wenn man da auf, wie heißt das|einstellung", "Öffne mal, also ich meine, wenn du Zeit hast, die Tage",
    "Dann klick ich, und zack|shop", "Zeig mir später, was du da, egal", "Die Datei von gestern, die, na, du weißt schon|dateien",
    "Nee nee, so war das nicht|raum|6|getan: klick Threads", "Ich wollte eigentlich gerade noch|post", "Ja gut, aber dann", "Warte mal, da ist jemand an der Tür|konferenz|5|getan: klick Stummschalten",
],
("befehl", "indirekt"): [
    "Wäre nett, wenn du mir den Messeplan aufmachst|dateien", "Könntest du vielleicht die Mail zum Raumplan öffnen|post", "Ich hätte gern die Wochenansicht auf Monat umgestellt|woche",
    "Es wäre super, wenn die Spalte Anzahl sortiert wäre|blatt", "Ich bräuchte mal die späteren Verbindungen|bahn", "Magst du die Gießkanne in den Warenkorb tun|shop",
    "Vielleicht kannst du mein Mikrofon stumm schalten|konferenz", "Mir wäre lieber, die Schrift wäre etwas größer|text", "Hättest du die Güte, die Bluetooth Seite aufzurufen|einstellung",
    "Wenn du gerade dabei bist, leg noch einen neuen Ordner an|dateien|8|getan: doppel Fotos Lager", "Du darfst jetzt gern den Huddle starten|raum", "Schön wäre, wenn als Ziel Hamburg drinstünde|bahn",
],
("befehl", "ohne_verb"): [
    "Die nächste Verbindung|bahn|6|getan: klick Details", "Gleich noch mal|shop|4|getan: klick Mehr anzeigen", "Monatsansicht bitte|woche",
    "Neuer Ordner, Name Verträge|dateien", "Lautstärke etwas leiser|einstellung", "Runter, noch weiter|shop|3|getan: rollen runter",
    "Und die darunter|post|5|getan: klick Betreff Raumplan", "Einmal zurück|woche|7|getan: klick Vor", "Lieber die andere Datei|dateien|9|getan: doppel Grundriss.pdf",
    "Antwort an alle, kurz Danke|post", "Jetzt das Diagramm|blatt|10|getan: klick Sortieren", "Teilnehmerliste|konferenz",
],
("befehl", "fuell_verhoerer"): [
    "Äh, mach mir mal, ähm, den Papierkorb auf|post", "Klick also quasi auf Feilter|blatt", "Öffne bitte mal eben Slek",
    "So, jetzt scroll doch mal ein bisschen runter|shop", "Geh mal halt auf Er wähnungen|raum", "Ähm ja, such nach Grundriss, bitte|dateien",
    "Mach ein neues Er eignis für morgen um zehn|woche", "Also dann, öffne einfach den Saffari", "Kannst du nicht mal schnell auf War en Korb gehen|shop",
    "Tipp ma bei Nach Bremen rein|bahn", "Okay ähm Schrift fett machen, die Überschrift|text", "Na los, zeig schon die Drucker|einstellung",
],
("befehl", "frage_schirm"): [
    "Was kostet die Blumenerde|shop", "Wann ist die Abnahme|woche", "Wie viele Nachrichten sind das hier|post",
    "Welche Verbindung ist die schnellste|bahn", "Steht da irgendwo was vom Teppich|dateien", "Wo sehe ich, wer gerade im Raum ist|konferenz",
    "Was steht in dem Aushang|text", "Ist Bluetooth eigentlich an|einstellung", "Lies mir die letzte Nachricht vor|raum",
    "Wie viel ist das zusammen|shop|11|getan: klick In den Warenkorb", "Und was steht in Spalte B|blatt|6|gesagt: In Spalte A stehen die Geräte.", "Von wem ist die oberste Mail|post",
],
("befehl", "folgesatz"): [
    "Und jetzt speicher das|text|4|getan: tippe Aushang", "Schick das so ab|raum|5|getan: tippe Nachricht schreiben", "Mach daraus siebzehn Uhr|text|8|getan: ersetze Freitag 16 Uhr",
    "Und die zweite auch|post|3|getan: klick Ablage", "Jetzt noch nach Standort|blatt|6|getan: klick Sortieren", "Den bitte umbenennen in Messe neu|dateien|7|getan: klick Messeplan.xlsx",
    "Dann weiter zur Kasse|shop|5|getan: klick Warenkorb", "Und zurück nach oben|shop|12|getan: rollen runter", "Die um neun Uhr zwei|bahn|9|gesagt: Es gibt eine um 8:14 und eine um 9:02. Welche?",
    "Das Gleiche für Dienstag|woche|10|getan: klick Neues Ereignis", "Kannst du das wieder rückgängig machen|blatt|4|getan: klick Zeile hinzufügen", "Ja, die mein ich|dateien|6|gesagt: Meinst du Angebot Teppich?",
],
("befehl", "stopp_korrektur"): [
    "Stopp, die doch nicht|post|2|getan: klick Papierkorb", "Halt, falscher Ordner|dateien|3|getan: doppel Alt", "Nein, ich meinte Donnerstag|woche|5|getan: klick Werkstatt Montag 9 Uhr",
    "Warte, erst noch nicht absenden|post|3|gefragt: Soll ich das senden?", "Stopp mal kurz, da fehlt noch was|raum|2|getan: tippe Nachricht schreiben", "Nicht die Gießkanne, das Rankgitter|shop|6|getan: klick Gießkanne 9 Euro",
    "Quatsch, mach das zurück|blatt|4|getan: klick Sortieren", "Ne, andersrum, von München nach Bremen|bahn|7|getan: tippe Von", "Abbrechen, das reicht so|einstellung|5|getan: klick Drucker",
    "Stopp, nicht kaufen|shop|2|gefragt: Soll ich das wirklich kaufen oder bezahlen?",
],
("mehrdeutig", "ohne_adressat"): [
    "Mach mal zu", "Das kann weg|dateien", "Schick das raus|post", "Kannst du das eben speichern|text", "Lass mal sehen|shop", "Nochmal von vorn",
    "Schreib ihr, dass ich später komme", "Guck mal nach, wann der Zug fährt|bahn", "Mach lauter|konferenz",
],
("mehrdeutig", "mit_kontext"): [
    "Hm, lieber doch nicht so|post|8|getan: klick Antworten", "Ja super, genau so|text|6|getan: klick Fett", "Und jetzt du|konferenz|9|getan: klick Freigeben", "Das war falsch|blatt|14|getan: klick Sortieren",
    "Moment noch|shop|4|getan: klick Kasse", "Passt, kannst du abschicken|raum|12|getan: tippe Nachricht schreiben", "Hm, und der andere|bahn|11|gesagt: Die Verbindung um 8:14 dauert vier Stunden.",
    "Weg damit|dateien|5|getan: klick Messeplan.xlsx", "Ach komm, mach einfach|woche|7|gesagt: Soll ich den Termin verschieben?",
],
}


def alle():
    """(klasse, art, teil, satz, schirm-Text, kontext wie Skydive.kontext()); je Art die kleinere Hash-Haelfte ist ueb."""
    for (klasse, art), eintraege in SAETZE.items():
        rang = sorted(eintraege, key=lambda e: hashlib.sha1(e.split("|")[0].encode()).digest())
        for e in eintraege:
            satz, schirm, sek, was = (e.split("|") + ["", "", ""])[:4]
            teil = "ueb" if rang.index(e) < len(rang) // 2 else "pruef"
            yield klasse, art, teil, satz, SCHIRME[schirm] if schirm else "", f"vor {sek} Sekunden {was}" if sek and int(sek) < 20 else ""


_s = [x[3] for x in alle()]
assert len(_s) == len(set(_s)), "doppelter Satz"
if __name__ == "__main__":   # nur Zaehler
    import collections
    for k, n in sorted(collections.Counter((x[0], x[2]) for x in alle()).items()): print(*k, n)
