"""Trennt Qwen4 Befehle von Gespraechen? Erfundene Saetze, nichts wird ausgefuehrt. Anfragen einzeln nacheinander.
Zwei Bloecke: die bisherigen Saetze (vergleichbar mit frueher) und der grosse Satz aus test/gemeint_saetze.py, getrennt nach ueb und pruef."""
import sys, time
import skydive as S
sys.path.insert(0, "test")
import gemeint_saetze
JA = ["Öffne den Kalender", "Geh mal auf Posteingang", "Mach eine neue Aufgabe auf", "Such im Internet nach Zugverbindungen Köln Berlin", "Kannst du mir den Kalender zeigen", "Klick auf Filter", "Öffne Outlook", "Scroll ein Stück weiter runter", "Welches Programm ist gerade offen?", "Zeig mir die Aufgabe Angebot prüfen", "Schreib in die Suche Wetter Hamburg", "Wechsel bitte zu Teams"]
NEIN = ["Ich glaube wir sollten das Angebot nächste Woche rausschicken", "Kannst du mir morgen die Unterlagen mitbringen", "Ja genau, das habe ich ihr auch gesagt", "Schick mir das dann einfach per Mail, okay?", "Moment, ich mach kurz das Fenster zu", "Also der Kalender war gestern total voll", "Hallo, hier ist Erika, passt es gerade?", "Und dann öffnen wir im Januar das neue Büro", "Ruf mich später nochmal zurück", "Hast du schon gegessen", "Das müsste man eigentlich löschen", "Die Kollegin sucht noch den Posteingang vom letzten Monat", "Was meinst du, schaffen wir das bis Freitag?", "Mach dir keinen Kopf", "Leg das einfach auf meinen Tisch", "hm nee warte", "Zeig mal her", "Kannst du bitte die Tür zumachen", "Öffne bitte mal das Fenster, es ist so warm hier", "Ich schreib ihm gleich"]
JA2 = ["Drück mal auf neue Aufgabe", "Geh zurück auf die vorige Seite", "Mach den Posteingang auf", "Such nach Hotels in Leipzig", "Starte den Rechner", "Wie heißt das Fenster hier?", "Markier den Eintrag Angebot prüfen", "Blätter nach unten", "Lade die Seite neu", "Tipp oben Bahn Punkt de ein"]
NEIN2 = ["Klick, und dann war alles weg", "Wir gehen nachher noch zusammen essen", "Sag ihr bitte liebe Grüße", "Nein, das ist mir zu teuer", "Öffnest du morgen das Büro oder soll ich?", "Such dir einfach einen Termin aus", "Ich suche schon den ganzen Tag meinen Schlüssel", "Scrollen die Leute überhaupt so weit runter?", "Teams ging heute früh wieder nicht", "Schreib mir, wenn du da bist", "Okay super, danke dir", "Mach mal bitte einen Kaffee", "Dann klicken die Kunden auf Senden und fertig", "Kannst du mich kurz zurückrufen", "Hol mir mal den Ordner aus dem Regal"]
JA3 = ["Wie spät ist es", "Was ist die Hauptstadt von Portugal", "Wie viel sind 19 Prozent von 240", "Übersetz mir mal Rechnung ins Englische", "Tab schließen bitte", "Minimier das Fenster", "Welches Datum haben wir", "Lies mir den Titel vor"]
NEIN3 = ["Wie war dein Wochenende", "Was kostet das bei euch", "Wann kommst du heute", "Wie gehts dir", "Hast du das Angebot gesehen", "Was hat sie denn gesagt", "Tschüss, bis morgen", "Warte, ich schau mal kurz nach", "Das sind ungefähr 200 Leute", "Wer kommt denn alles zum Termin", "Wo bleibt er denn so lange", "Was wollen die denn noch alles", "Haben alle schon zugesagt"]
# Folgesaetze nach einer Handlung oder Antwort (mit Kontext), und Gespraeche trotz Kontext
KONTEXT = "vor 6 Sekunden getan: klick Auftrag Kirsche"
FOLGE = ["Mach das nochmal", "Nein, das andere", "Den darunter", "Und jetzt weiter", "Doch nicht", "Und auf Speichern", "Nimm den nächsten", "Ja, mach", "Noch eins weiter", "Und dann senden", "Nochmal zurück", "Den rechts daneben", "Weiter runter", "Jetzt den ersten", "Und das Datum dahinter"]
GESPRAECH = ["Hast du schon gegessen", "Ja genau, das habe ich ihr auch gesagt", "Kannst du mir morgen die Unterlagen mitbringen", "Wie war dein Wochenende", "Okay super, danke dir", "Ich glaube wir sollten das Angebot nächste Woche rausschicken", "Ruf mich später nochmal zurück", "Kannst du bitte die Tür zumachen", "Wann kommst du heute", "Mach mal bitte einen Kaffee", "Was hat sie denn gesagt", "Tschüss, bis morgen", "Das ist mir zu teuer", "Ich schreib ihm gleich", "Wir gehen nachher noch zusammen essen"]
# Mit offenem Fenster (erfunden): Diktate, Kaeufe, Fragen zum Sichtbaren gegen Saetze an Menschen, die wie Befehle klingen
SCHIRM = "Google Chrome, Laden fuer Buerobedarf: Stuehle, Schreibtischlampe 39 Euro, In den Warenkorb, Zur Kasse, Kontakt, Suchen, Antworten, Kalender, Speichern, Termin Inventur Freitag 9 Uhr"
JA4 = ["Leg die Lampe in den Korb", "Kauf die Lampe", "Was kostet die Lampe?", "Wann ist die Inventur?", "Sichere die Seite als Angebot Lampen", "Diktat: Guten Tag Herr Kurz, ich komme morgen etwas spaeter, bitte fangen Sie ohne mich an", "Schreib Paula, dass die Stuehle da sind, noch nicht senden", "Verschieb die Inventur auf 10 Uhr", "Ant Worten", "Frag im Chat, ob jemand die Lampe braucht"]
NEIN4 = ["Kaufst du nachher noch Milch?", "Leg die Lampe bitte in meinen Kofferraum", "Schickst du Paula nachher die Rechnung?", "Er hat die Lampe schon bestellt", "Sag deiner Mutter liebe Gruesse von mir", "Was kostet bei euch eigentlich die Miete?", "Wann hast du morgen Feierabend?", "Ich bestelle das gleich selber", "Verschieben wir unser Treffen auf zehn?", "Trag mir bitte mal die Kiste hoch", "Die Lampe im Flur ist kaputt", "Kannst du das Fenster zumachen, es zieht"]
S.tunnel()


def messe(t, kontext="", schirm=""):
    a = time.time(); r = bool(S.sofort(t, "Google Chrome", True)) or S.gemeint(t, kontext, schirm=schirm); zeiten.append(time.time() - a); return r


zeiten = []; alle_ja = alle_n = treffer = falsch = 0
for runde, ja, nein in ((1, JA, NEIN), (2, JA2, NEIN2), (3, JA3, NEIN3)):
    v = [t for t in ja if not messe(t)]; w = [t for t in nein if messe(t)]
    treffer += len(ja) - len(v); alle_ja += len(ja); falsch += len(w); alle_n += len(nein)
    print(f"Runde {runde}: Befehle erkannt {len(ja) - len(v)}/{len(ja)}, Gespraech ignoriert {len(nein) - len(w)}/{len(nein)}\n  uebersehen: {v}\n  faelschlich: {w}")
print(f"GESAMT ohne Kontext: Befehle {treffer}/{alle_ja}, falsche Ausloeser {falsch}/{alle_n}")
for name, ja, nein, da in (("mit offenem Fenster", JA4, NEIN4, SCHIRM), ("Fenster offen, alte Gespraechssaetze", [], NEIN + NEIN2 + NEIN3, SCHIRM)):
    v = [t for t in ja if not messe(t, schirm=da)]; w = [t for t in nein if messe(t, schirm=da)]
    print(f"{name}: Befehle {len(ja) - len(v)}/{len(ja)}, falsche Ausloeser {len(w)}/{len(nein)}\n  uebersehen: {v}\n  faelschlich: {w}")
v = [t for t in FOLGE if not messe(t, KONTEXT)]; w = [t for t in GESPRAECH if messe(t, KONTEXT)]; o = [t for t in FOLGE if not messe(t)]
print(f"Folgesaetze mit Kontext: {len(FOLGE) - len(v)}/{len(FOLGE)} (ohne Kontext {len(FOLGE) - len(o)}/{len(FOLGE)}) | Gespraech trotz Kontext faelschlich {len(w)}/{len(GESPRAECH)}\n  uebersehen: {v}\n  faelschlich: {w}")
print(f"Median {sorted(zeiten)[len(zeiten) // 2]:.2f}s je Entscheidung")


def ausgeloest(satz, schirm, kontext, gespraech=False):
    """Wie Skydive.eingabe/_arbeite beim Dauerzuhoeren: Stoppwort, Ja/Nein auf eine Rueckfrage und Sofortbefehl gehen am Filter vorbei."""
    if S.ohne_fuell(satz) in S.STOPPWORTE or " gefragt: " in kontext and (S.ist_ja(satz) or S.ist_nein(satz) and len(satz.split()) <= 8) or S.sofort(satz, "", True): return True
    a = time.time(); r = S.gemeint(satz, kontext, schirm=schirm, gespraech=gespraech); dauer.append(time.time() - a); return bool(r)


dauer = []
erg = [(klasse, art, teil, satz, ausgeloest(satz, schirm, kontext), bool(kontext)) for klasse, art, teil, satz, schirm, kontext in gemeint_saetze.alle()]
ZAHL = {"befehl": "erkannt", "gespraech": "FEHLAUSLOESER", "mehrdeutig": "ausgeloest (zaehlt nicht als Fehler)"}
for teil in ("ueb", "pruef"):
    print(f"\n=== GROSSER SATZ, Teil {teil} ===")
    for klasse, name in ZAHL.items():
        alle = [e for e in erg if e[0] == klasse and e[2] == teil]
        print(f"{klasse}: {name} {sum(e[4] for e in alle)}/{len(alle)}")
        for art in dict.fromkeys(e[1] for e in alle):
            x = [e for e in alle if e[1] == art]
            falsch = [e for e in x if klasse != "mehrdeutig" and e[4] != (klasse == "befehl")]
            print(f"  {art}: {sum(e[4] for e in x)}/{len(x)}")
            if teil == "ueb":   # Einzelsaetze nur hier: am pruef-Teil wird nicht gefeilt
                for e in falsch: print(f"      {'uebersehen' if klasse == 'befehl' else 'faelschlich'}: {e[3]!r}" + (" (mit Kontext)" if e[5] else ""))
    for name, k in (("ohne Jarvis-Kontext", False), ("mit Jarvis-Kontext (<20 s)", True)):
        j = [e[4] for e in erg if e[0] == "befehl" and e[2] == teil and e[5] == k]; n = [e[4] for e in erg if e[0] == "gespraech" and e[2] == teil and e[5] == k]
        print(f"{name}: Befehle {sum(j)}/{len(j)}, Fehlausloeser {sum(n)}/{len(n)}")
d = sorted(dauer)
print(f"\nZeit je Filter-Entscheidung (n={len(d)}): Median {d[len(d) // 2]:.3f}s, p90 {d[len(d) * 9 // 10]:.3f}s")

# Frischer, unabhaengiger Satz (test/gemeint_frisch.py): nie am Filter verwendet. Einzelsaetze nur vom ueb-Teil.
import gemeint_frisch
dauer = []
erg = [(klasse, art, teil, satz, ausgeloest(satz, schirm, kontext), bool(kontext)) for klasse, art, teil, satz, schirm, kontext in gemeint_frisch.alle()]
for teil in ("ueb", "pruef"):
    print(f"\n=== frisch, Teil {teil} ===")
    for klasse, name in ZAHL.items():
        alle = [e for e in erg if e[0] == klasse and e[2] == teil]
        print(f"{klasse}: {name} {sum(e[4] for e in alle)}/{len(alle)}")
        for art in dict.fromkeys(e[1] for e in alle):
            x = [e for e in alle if e[1] == art]
            print(f"  {art}: {sum(e[4] for e in x)}/{len(x)}")
            if teil == "ueb" and klasse != "mehrdeutig":
                for e in x:
                    if e[4] != (klasse == "befehl"): print(f"      {'uebersehen' if klasse == 'befehl' else 'faelschlich'}: {e[3]!r}" + (" (mit Kontext)" if e[5] else ""))
    for name, k in (("ohne Jarvis-Kontext", False), ("mit Jarvis-Kontext (<20 s)", True)):
        j = [e[4] for e in erg if e[0] == "befehl" and e[2] == teil and e[5] == k]; n = [e[4] for e in erg if e[0] == "gespraech" and e[2] == teil and e[5] == k]
        print(f"{name}: Befehle {sum(j)}/{len(j)}, Fehlausloeser {sum(n)}/{len(n)}")
d = sorted(dauer)
print(f"\nfrisch, Zeit je Filter-Entscheidung (n={len(d)}): Median {d[len(d) // 2]:.3f}s, p90 {d[len(d) * 9 // 10]:.3f}s")

# Zweite und dritte unberuehrte Messlatte (test/gemeint_frisch2.py, _frisch3.py): NUR Zahlen, nie Einzelsaetze.
# Gespraechslage wie in Skydive.im_gespraech: die letzte Aeusserung davor ging an Menschen und ist keine GESPRAECH Sekunden her, keine Rueckfrage offen.
# Wie live zaehlt das eigene Urteil des Filters ueber "davor" (ein Fehlausloeser dort beendet die Gespraechslage), nicht das wahre.
import gemeint_frisch2, gemeint_frisch3
davor_fremd = lambda x: bool(x["davor"]) and x["sek"] < S.GESPRAECH and " gefragt: " not in x["kontext"] and not S.sofort(x["davor"][-1][2], "", True) and not S.gemeint(x["davor"][-1][2], schirm=x["schirm"])
for name, satz in (("frisch2", gemeint_frisch2), ("frisch3", gemeint_frisch3)):
    dauer = []
    erg = [(x["klasse"], x["art"], ausgeloest(x["satz"], x["schirm"], x["kontext"], davor_fremd(x))) for x in satz.alle()]
    print(f"\n=== {name} (nur Zahlen) ===")
    for klasse, was in ZAHL.items():
        alle = [e for e in erg if e[0] == klasse]
        print(f"{klasse}: {was} {sum(e[2] for e in alle)}/{len(alle)}")
        for art in dict.fromkeys(e[1] for e in alle):
            x = [e for e in alle if e[1] == art]
            print(f"  {art}: {sum(e[2] for e in x)}/{len(x)}")
    d = sorted(dauer)
    print(f"{name}, Zeit je Filter-Entscheidung (n={len(d)}): Median {d[len(d) // 2]:.3f}s, p90 {d[len(d) * 9 // 10]:.3f}s")
