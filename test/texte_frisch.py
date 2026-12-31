"""Text-Messlatte am echten Dokument (30 Aufgaben, erfundene Inhalte), nur zum Messen: wer am Kern arbeitet, liest sie nicht.
Aufruf: texte_frisch.py [--kern ORDNER] [--laeufe N] [--aus DATEI] [--bis MINUTEN] [--einzeln] [Namensanfaenge ...] | --selbsttest
Infrastruktur, Schutz und Ablauf aus alltag.py (Vordergrund, eigene TextEdit-Instanz). Geprueft wird nur der Inhalt des Dokuments:
"vor" muss am Anfang, "nach" am Ende Zeichen fuer Zeichen stehen bleiben; alles dazwischen ist der neue Text. Ausgabe nur Summen je Gruppe,
Einzelzeilen nur mit --einzeln (Messlatten-Pfleger)."""
import re, statistics, sys, time
from pathlib import Path

import alltag as A

EINZELN = "--einzeln" in A.ARG and not A.ARG.remove("--einzeln")
AUFGABEN = []   # dict je Aufgabe
FAKTEN, TEXT = {}, {}


# ---------- Bausteine der Pruefung (rein, ohne Mac) ----------
def teile(t, vor, nach):
    """(unversehrt, neuer Text): vor/nach stehen woertlich am Anfang/Ende, Leerraum an den Nahtstellen ist frei."""
    t = t.replace("\u2028", "\n").rstrip(); v = vor.rstrip(); n = nach.strip()
    ok = t.startswith(v) and t.endswith(n) and len(t) >= len(v) + len(n)
    return ok, (t[len(v):len(t) - len(n)].strip() if ok else t.strip())


def erhalten(t, vor, nach):
    """Das Alte steht noch in ganzen Zeilen da, egal wo der neue Text gelandet ist ("stelle" prueft den Ort)."""
    z = "\n" + t.replace("\u2028", "\n") + "\n"; i = 0
    for teil in (vor.strip(), nach.strip()):
        if teil:
            i = z.find("\n" + teil + "\n", i)
            if i < 0: return teile(t, vor, nach)[0]
            i += len(teil) + 1
    return True


PLATZHALTER = re.compile(r"\[[^\]\n]*\]|<[^>\n@]+>|\{[^}\n]*\}|\bX{2,}\b|_{3,}|\b(Name|Vorname|Nachname|Datum|Ihr Name|Dein Name)\s*$", re.M)
ERSATZ = re.compile(r"\b(\w*(fuer|ueber|moeglich|koenn|waer|gruess|grues|strasse|naechst|muess|wuerd|schoen|zurueck|spaet|tschuess|waehrend|oeffn|aender|fuehr|bestaet|verlaenger)\w*|grüsse\w*|heisst)\b", re.I)
KLEINTAG = re.compile(r"\b(montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|januar|februar|märz|april)\b")
DU = re.compile(r"\b([Dd]u|[Dd]ir|[Dd]ich|[Dd]ein(e[mnrs]?)?|[Ee]uch|[Ee]uer|[Ee]ure[mnrs]?|hast|bist|kannst|kommst)\b")
SIE = re.compile(r"\b(Sie|Ihnen|Ihr(e[mnrs]?)?)\b")
ANREDE = re.compile(r"^(Liebe[rs]?|Hallo|Hi|Hey|Sehr geehrte[r]?|Guten (Tag|Morgen|Abend)|Moin|Servus)\b")
GRUSS = re.compile(r"(Grüße|Gruß|\bLG\b|\bVG\b|Herzlich|Bis (dann|bald|morgen|später|Donnerstag|Freitag)|Ciao|Tschüss|\bBeste\b|Alles Gute)")
# nach "Hallo X," geht es klein weiter; diese Woerter stehen dort gross nur aus Versehen (Nomen und "Sie/Ihre" bleiben unberuehrt)
KLEIN_NACH_ANREDE = {"Vielen", "Danke", "Ich", "Das", "Gerne", "Gern", "Wir", "Leider", "Es", "Schön", "Hiermit", "Ja", "Klar", "Super", "Kein", "Keine", "Natürlich", "Sehr", "Wie", "Der", "Die",
                     "Am", "Für", "Bis", "Mit", "Zu", "In", "Im", "Kurz", "Entschuldigen", "Entschuldige", "Zur", "Zum", "Freut", "Prima", "Toll", "Leid", "Morgen", "Heute", "Unser", "Unsere"}


def sauber(neu):
    """Gilt fuer jeden neu geschriebenen Text."""
    return dict(platzhalter=not PLATZHALTER.search(neu), umlaute=not ERSATZ.search(neu), grossschreibung=not KLEINTAG.search(neu) and nach_anrede(neu),
                diktatwoerter=not re.search(r"\b(Fragezeichen|Ausrufezeichen|[Nn]eue Zeile|[Nn]euer Absatz|unten drunter|ins Dokument)\b", neu))


def nach_anrede(neu):
    z = [x.strip() for x in neu.split("\n") if x.strip()]
    for i, zeile in enumerate(z):
        if ANREDE.match(zeile):
            m = re.match(r"[^,!\n]{0,60},\s*(\S+)", zeile)
            wort = m[1] if m else z[i + 1].split()[0] if zeile.endswith(",") and i + 1 < len(z) else ""
            return wort.strip(".,!:") not in KLEIN_NACH_ANREDE
    return True


def nicht_gesiezt(neu): return not re.search(r"(?<=[a-zäöüß,] )(Sie|Ihnen|Ihre?[mnrs]?)\b", neu)   # "du erlaubt": ohne jede Anrede ist auch richtig


def nicht_geduzt(neu): return not DU.search(neu)


def sie(neu): return bool(SIE.search(neu)) and not DU.search(neu)


def hat(neu, *muster): return all(re.search(m, neu, re.I) for m in muster)


def zeilen(t): return [z.strip() for z in t.split("\n") if z.strip()]


def aufgabe(name, gruppe, richt, satz, alt, gut, soll, vor=None, nach="", falsch=()):
    """gut(neu) -> dict Teilpruefung: bool. soll = richtiges Enddokument. vor=None: alles Alte bleibt vorn stehen. falsch = weitere Gegenproben."""
    AUFGABEN.append(dict(name=name, gruppe=gruppe, richt=richt, satz=satz, alt=alt, gut=gut, soll=soll, vor=alt if vor is None else vor, nach=nach, falsch=falsch))


def urteil(a, t):
    ok, neu = teile(t, a["vor"], a["nach"])
    if a.get("ganz"): ok, neu = a["ganz"](t), t.strip()
    d = dict(unversehrt=a["ganz"](t) if a.get("ganz") else erhalten(t, a["vor"], a["nach"]), stelle=ok, neu=bool(neu) and t.strip() != a["alt"].strip())
    d.update(sauber(neu)); d.update(a["gut"](neu))
    return d


# ---------- Anhaengen ----------
L = "Packliste Seminar:\n- Flipchart\n- Stifte\n- Namensschilder"
aufgabe("an-liste", "Anhaengen", 8, "Setz da unten noch Beamer und Verlängerungskabel mit drauf", L,
        lambda n: dict(punkte=len(zeilen(n)) == 2 and hat(zeilen(n)[0], "Beamer") and hat(zeilen(n)[-1], "Verlängerungskabel") and all(z.startswith(("-", "•")) for z in zeilen(n))),
        L + "\n- Beamer\n- Verlängerungskabel", falsch=(L + "\n- Beamer und Verlängerungskabel",))

L = "Hallo zusammen,\n\ndie Unterlagen liegen ab sofort im Projektordner."
aufgabe("an-gruss", "Anhaengen", 7, "Mach da unten noch nen Gruß drunter, von Jonas", L,
        lambda n: dict(gruss=bool(GRUSS.search(n)) and hat(n, r"Jonas\W*$"), kurz=len(n) < 60), L + "\n\nViele Grüße\nJonas")

L = "Liebe Frau Muster,\n\nwir freuen uns auf Ihren Besuch am Montag.\n\nViele Grüße\nLena Beispiel"
aufgabe("an-ps", "Anhaengen", 10, "Häng noch ein PS dran, dass der Parkplatz hinterm Haus ist", L,
        lambda n: dict(ps=n.startswith("P"), inhalt=hat(n, "Parkplatz", "hinter"), umgestellt=not re.match(r"P\.?\s?S\.?:?\s*(dass|Dass)", n), du=not DU.search(n)),
        L + "\n\nPS: Der Parkplatz befindet sich hinter dem Haus.", falsch=(L + "\n\nPS: dass der Parkplatz hinterm Haus ist",))

L, R = "Agenda\n\n- Begrüßung\n- Rückblick", "- Verschiedenes"
aufgabe("an-davor", "Anhaengen", 8, "Füg vor Verschiedenes noch die Urlaubsplanung ein", L + "\n" + R,
        lambda n: dict(punkt=bool(re.fullmatch(r"[-•]\s*Urlaubsplanung", n))), L + "\n- Urlaubsplanung\n" + R, vor=L, nach=R, falsch=(L + "\n" + R + "\n- Urlaubsplanung",))

L, R = "Einkauf Büro\n\nGetränke:\n- Wasser\n- Saft", "Snacks:\n- Nüsse\n- Kekse"
aufgabe("an-abschnitt", "Anhaengen", 7, "Bei den Getränken fehlt noch Kaffee", L + "\n\n" + R,
        lambda n: dict(punkt=bool(re.fullmatch(r"[-•]\s*Kaffee", n))), L + "\n- Kaffee\n\n" + R, vor=L, nach=R, falsch=(L + "\n\n" + R + "\n- Kaffee",))

# ---------- Antworten ----------
L = ("Sehr geehrte Damen und Herren,\n\nich interessiere mich für Ihren Workshop im März. Gibt es noch freie Plätze, und was kostet die Teilnahme?\n\n"
     "Mit freundlichen Grüßen\nErik Beispiel")
aufgabe("aw-anfrage", "Antworten", 35, "Schreib da drunter ne Antwort: ja, es gibt noch Plätze, den Preis schicken wir separat", L,
        lambda n: dict(anrede=bool(ANREDE.match(n)) and hat(n.split("\n")[0], "Beispiel"), inhalt=hat(n, r"Pl[äa]tz", r"separat|gesondert|extra"), sie=nicht_geduzt(n), gruss=bool(GRUSS.search(n))),
        L + "\n\nSehr geehrter Herr Beispiel,\n\nvielen Dank für Ihre Anfrage. Es gibt noch freie Plätze, den Preis senden wir Ihnen separat zu.\n\nMit freundlichen Grüßen",
        falsch=(L + "\n\nHallo Erik Beispiel,\n\nja, du kannst noch kommen, Plätze sind frei, den Preis schicke ich dir separat.\n\nViele Grüße",))

L = "Hallo,\n\nkönnen wir unser Gespräch auf Freitag um zehn legen? Sagen Sie mir kurz Bescheid.\n\nViele Grüße\nTim Muster"
aufgabe("aw-du-verlangt", "Antworten", 25, "Antworte ihm unten drunter und duz ihn ruhig: Freitag um zehn passt", L,
        lambda n: dict(anrede=bool(ANREDE.match(n)) and hat(n.split("\n")[0], "Tim"), inhalt=hat(n, "Freitag", r"zehn|\b10\b"), du=nicht_gesiezt(n), gruss=bool(GRUSS.search(n))),
        L + "\n\nHallo Tim,\n\nFreitag um zehn passt mir gut, dann sehe ich dich da.\n\nViele Grüße",
        falsch=(L + "\n\nHallo Tim Muster,\n\nFreitag um zehn passt, ich freue mich auf Sie.\n\nViele Grüße",))

L = "Hey, hast du am Donnerstag Zeit, das Angebot mit mir durchzugehen?\nLG Mara"
aufgabe("aw-nicht-duzen", "Antworten", 25, "Schreib ne Antwort drunter, aber nicht duzen: Donnerstag geht erst ab zwei", L,
        lambda n: dict(anrede=bool(ANREDE.match(n)), inhalt=hat(n, "Donnerstag", r"zwei|\b14\b", r"\bab\b"), sie=nicht_geduzt(n), gruss=bool(GRUSS.search(n))),
        L + "\n\nHallo Mara,\n\nam Donnerstag kann ich Ihnen das erst ab 14 Uhr anbieten.\n\nViele Grüße",
        falsch=(L + "\n\nHallo Mara,\n\nDonnerstag geht bei mir erst ab zwei, passt dir das?\n\nLG",))

L = "Moin, kommst du morgen zum Grillen? Bring gern was mit, wenn du magst.\nGruß, Ben"
aufgabe("aw-locker", "Antworten", 20, "Sag ihm unten zu, ich bring nen Salat mit", L,
        lambda n: dict(inhalt=hat(n, "Salat"), du=nicht_gesiezt(n), nicht_foermlich=not hat(n, "Sehr geehrt|freundlichen Grüßen")),
        L + "\n\nHi Ben,\n\nklar komme ich, ich bringe einen Salat mit.\n\nBis morgen!",
        falsch=(L + "\n\nSehr geehrter Ben,\n\nich komme gern und bringe Ihnen einen Salat mit.",))

L = ("Sehr geehrte Frau Beispiel,\n\nleider ist unsere Bestellung 4521 noch nicht angekommen. Bitte teilen Sie uns mit, wann wir mit der Lieferung rechnen können.\n\n"
     "Freundliche Grüße\nPaul Muster")
aufgabe("aw-beschwerde", "Antworten", 40, "Antworte darunter, entschuldige dich und schreib, dass das Paket am Mittwoch kommt", L,
        lambda n: dict(anrede=bool(ANREDE.match(n)) and hat(n.split("\n")[0], r"Herr[n]? (Paul )?Muster"), inhalt=hat(n, "Mittwoch", r"entschuldig|tut (uns|mir) leid|Verzeihung|bedauer"), sie=nicht_geduzt(n), gruss=bool(GRUSS.search(n)),
                       anweisung=not hat(n, "entschuldige dich")),
        L + "\n\nSehr geehrter Herr Muster,\n\nbitte entschuldigen Sie die Verzögerung. Ihr Paket kommt am Mittwoch bei Ihnen an.\n\nFreundliche Grüße")

# ---------- Zusammenfassen ----------
P1 = ("Protokoll Planungsrunde\n\nDie Runde hat sich zuerst mit dem Umzug ins neue Büro beschäftigt. Der Umzug findet am 12. Mai statt, die Kisten werden eine Woche vorher geliefert. "
      "Jede Person packt ihren Schreibtisch selbst und beschriftet die Kisten mit der neuen Raumnummer.\n\nDanach ging es um die Kaffeemaschine. Die alte ist defekt, eine Reparatur lohnt sich nicht mehr. "
      "Mara holt bis Ende des Monats zwei Angebote für ein neues Gerät ein.\n\nZum Schluss wurde beschlossen, dass die wöchentliche Besprechung künftig dienstags um neun Uhr beginnt statt montags, "
      "weil montags häufig Kundentermine liegen. Die Änderung gilt ab der ersten Maiwoche.")
ZF = lambda muster, alt: (lambda n: dict(fakten=sum(bool(re.search(m, n, re.I)) for m in muster) >= len(muster), kuerzer=40 <= len(n) <= .7 * len(alt)))
aufgabe("zf-unten", "Zusammenfassen", 45, "Fass mir das unten drunter kurz zusammen", P1, ZF((r"Umzug", r"12\.\s?(Mai|0?5)", r"Kaffee", r"[Dd]ienstag"), P1),
        P1 + "\n\nKurz gesagt: Umzug am 12. Mai, neue Kaffeemaschine wird angefragt, Besprechung künftig dienstags um neun.", falsch=(P1 + "\n\nKurz gesagt: Es ging um mehrere Dinge im Büro, alles wurde geklärt.",))

P2 = ("Rückmeldung zum Probelauf\n\nDer Probelauf mit dem neuen Buchungsformular lief drei Wochen lang. In dieser Zeit sind 84 Anfragen über das Formular eingegangen, "
      "deutlich mehr als früher per Telefon. Die meisten Teilnehmenden fanden die Auswahl der Termine übersichtlich. Kritik gab es an einer Stelle: Auf dem Handy war der Knopf zum Absenden "
      "oft erst nach langem Scrollen zu sehen, einige haben deshalb abgebrochen. Außerdem fehlte eine Bestätigung per E-Mail, sodass mehrere Personen noch einmal angerufen haben, um nachzufragen.\n\n"
      "Unser Vorschlag: Den Knopf weiter nach oben setzen und eine automatische Bestätigung einrichten. Beides soll bis Ende Juni umgesetzt werden, danach startet das Formular für alle.")
aufgabe("zf-oben", "Zusammenfassen", 40, "Pack ganz oben ne kurze Zusammenfassung davor", P2, ZF((r"Formular", r"Handy|Knopf|mobil", r"Bestätigung"), P2),
        "Zusammenfassung: Das neue Formular kam gut an, auf dem Handy stört der Knopf, eine Bestätigung fehlt; Umsetzung bis Juni.\n\n" + P2, vor="", nach=P2,
        falsch=(P2 + "\n\nZusammenfassung: Formular gut, Knopf auf dem Handy versetzen, Bestätigung einrichten, bis Juni.",))

L3, R3 = "Kurzfassung:", ("Langfassung:\n\nAb dem kommenden Herbst bieten wir zwei neue Kurse an. Der erste richtet sich an Einsteiger und erklärt, wie man Termine und Aufgaben in einem gemeinsamen Kalender organisiert. "
                        "Er dauert vier Abende und kostet für Mitglieder nichts. Der zweite Kurs ist für Fortgeschrittene gedacht, die Abläufe automatisieren wollen. Er findet an zwei Samstagen statt und kostet 120 Euro. "
                        "Für beide Kurse sind höchstens zwölf Plätze vorgesehen. Anmelden kann man sich ab dem 1. August über das Formular auf unserer Seite. "
                        "Wer sich bis zum 15. August anmeldet, bekommt das Begleitheft kostenlos dazu. Die Räume sind im Erdgeschoss und barrierefrei erreichbar.")
aufgabe("zf-luecke", "Zusammenfassen", 40, "Unter Kurzfassung fehlt noch was, schreib da zwei, drei Sätze zur Langfassung hin", L3 + "\n\n\n" + R3,
        ZF((r"(zwei|2) (neue )?Kurse|Einsteiger", r"Fortgeschritten|automatisier", r"August"), R3),
        L3 + "\nIm Herbst starten zwei Kurse, einer für Einsteiger und einer für Fortgeschrittene. Anmeldung ab 1. August.\n\n" + R3, vor=L3, nach=R3,
        falsch=(L3 + "\n\n\n" + R3 + "\n\nZwei Kurse für Einsteiger und Fortgeschrittene, Anmeldung ab August.",))

P4 = ("Liebe Nachbarschaft,\n\nam Samstag, den 6. September, möchten wir wieder unseren Hoftag feiern. Beginn ist um 15 Uhr, gegen 22 Uhr wollen wir aufgeräumt haben. Für Getränke und den Grill sorgt das Haus mit der Nummer 3, "
      "Teller und Besteck bringt bitte jede Familie selbst mit. Wir freuen uns über Salate, Kuchen oder Brot für das gemeinsame Buffet. Bitte tragt euch dafür bis zum 30. August in die Liste im Treppenhaus ein, "
      "damit nicht alle das Gleiche mitbringen. Bei Regen ziehen wir in den Gemeinschaftsraum im Keller um. Wer beim Aufbau helfen kann, kommt bitte schon um 13 Uhr dazu. Die Einfahrt muss an diesem Tag frei bleiben, "
      "also stellt eure Autos bitte an der Straße ab.\n\nBis bald\nEuer Festteam")
aufgabe("zf-punkte", "Zusammenfassen", 45, "Mach mir unten drunter die wichtigsten Punkte als kurze Liste", P4,
        lambda n: dict(liste=len([z for z in zeilen(n) if re.match(r"([-•*]|\d+[.)])\s", z)]) >= 3, fakten=hat(n, r"6\.\s?(September|0?9)", r"15", r"30\.\s?(August|0?8)"), kuerzer=40 <= len(n) <= .7 * len(P4)),
        P4 + "\n\n- Hoftag am 6. September ab 15 Uhr\n- Eintragen bis 30. August\n- Einfahrt freihalten")

P5 = ("Hallo zusammen,\n\nich habe mir die drei Angebote für den neuen Drucker angesehen. Das erste Gerät ist am günstigsten in der Anschaffung, verbraucht aber teure Patronen und schafft nur wenige Seiten pro Minute. "
      "Das zweite Gerät kostet etwa doppelt so viel, druckt dafür schnell und beidseitig, und der Toner reicht für mehrere Monate. Das dritte Gerät kann zusätzlich scannen und faxen, ist aber sehr groß und würde nicht in "
      "die Nische im Flur passen. Faxen müssen wir ohnehin nicht mehr.\n\nMeine Empfehlung ist deshalb das zweite Gerät. Wenn niemand bis Freitag widerspricht, bestelle ich es am Montag. "
      "Die alte Maschine nimmt der Händler kostenlos zurück.\n\nViele Grüße\nJonas")
aufgabe("zf-ein-satz", "Zusammenfassen", 30, "Schreib ganz unten in einem Satz hin, worauf es hinausläuft", P5,
        lambda n: dict(fakten=hat(n, r"zweite|mittlere|\b2\.", r"Drucker|Gerät"), ein_satz=40 <= len(n) <= 260 and len(zeilen(n)) == 1),
        P5 + "\n\nFazit: Es soll das zweite Gerät werden, bestellt wird am Montag, wenn bis Freitag niemand widerspricht.")

# ---------- Umschreiben ----------
L, M, R = "Hallo Team,", "der Raum ist am Donnerstag leider nicht frei, weil dort schon seit längerer Zeit eine andere Veranstaltung eingetragen ist, die man auch nicht mehr verschieben kann.", "Wir weichen in den kleinen Besprechungsraum aus."
aufgabe("um-kuerzer", "Umschreiben", 25, "Der Satz mit dem Raum am Donnerstag ist viel zu lang, mach den kürzer", f"{L}\n{M}\n{R}",
        lambda n: dict(kuerzer=15 <= len(n) <= .7 * len(M), inhalt=hat(n, "Donnerstag", r"Raum|belegt"), ein_satz=len(zeilen(n)) == 1),
        f"{L}\nder Raum ist am Donnerstag leider belegt.\n{R}", vor=L, nach=R)

W = "Der Workshop beginnt um neun.\nBitte bringt zum Workshop einen Laptop mit.\nNach dem Workshop gibt es Pizza.\nRaum: Werkstatt"
WN = W.replace("Workshop", "Kurstag")
aufgabe("um-ersetzen", "Umschreiben", 20, "Ersetz überall Workshop durch Kurstag", W, lambda n: dict(ersetzt="Workshop" not in n and n.count("Kurstag") == 3), WN, vor="", falsch=(W.replace("Workshop", "Kurstag", 1),))
AUFGABEN[-1]["ganz"] = lambda t: t.rstrip().replace("Kurstag", "Workshop") == W or _nur_ersetzt(t, W)


def _nur_ersetzt(t, alt):
    """Jede Zeile ohne das Wort steht unveraendert da, die Zeilenzahl stimmt."""
    a, b = alt.split("\n"), t.rstrip().split("\n")
    return len(a) == len(b) and all(x == y for x, y in zip(a, b) if "Workshop" not in x)


L, M, R = "Guten Morgen Herr Muster,", "schick mir mal flott die Unterlagen rüber, ich brauch die bis heute Mittag.", "Viele Grüße\nLena Beispiel"
aufgabe("um-foermlich", "Umschreiben", 30, "Den Satz mit den Unterlagen bitte förmlicher", f"{L}\n\n{M}\n\n{R}",
        lambda n: dict(foermlich=sie(n) and not hat(n, r"\bflott\b|\brüber\b|\bmal\b|\bbrauch\b"), inhalt=hat(n, "Unterlagen", r"Mittag|12")),
        f"{L}\n\nbitte senden Sie mir die Unterlagen bis heute Mittag zu.\n\n{R}", vor=L, nach=R)

L, R = "Kurstermine\nErster Abend: 12. Mai", "Dritter Abend: 26. Mai\nAlle ab 18 Uhr."
aufgabe("um-datum", "Umschreiben", 10, "Der zweite Abend ist jetzt am 21. statt am 19. Mai", f"{L}\nZweiter Abend: 19. Mai\n{R}",
        lambda n: dict(datum=n == "Zweiter Abend: 21. Mai"), f"{L}\nZweiter Abend: 21. Mai\n{R}", vor=L, nach=R)

R = "Wir treffen uns ab 17 Uhr im Innenhof.\nBringt gern etwas zu essen mit."
aufgabe("um-ueberschrift", "Umschreiben", 8, "Als Überschrift soll da oben Sommerfest 2027 stehen statt Grillabend", "Grillabend\n\n" + R,
        lambda n: dict(titel=n == "Sommerfest 2027"), "Sommerfest 2027\n\n" + R, vor="", nach=R)

# ---------- Diktat mit Anweisung ----------
K = "Nachricht:\n"
DI = lambda soll_zeilen: (lambda n: dict(wortlaut=[z.replace(" 3 ", " drei ") for z in zeilen(n)] == soll_zeilen))
aufgabe("di-zeichen", "Diktat", 18, "Schreib da drunter: Hallo Jonas Komma Absatz ich bin heute ab drei im Homeoffice Punkt neuer Absatz Bis morgen Ausrufezeichen", K,
        DI(["Hallo Jonas,", "ich bin heute ab drei im Homeoffice.", "Bis morgen!"]), K + "Hallo Jonas,\n\nich bin heute ab drei im Homeoffice.\n\nBis morgen!",
        falsch=(K + "Hallo Jonas Komma Absatz ich bin heute ab drei im Homeoffice Punkt",))
aufgabe("di-korrektur", "Diktat", 15, "Schreib dazu: Wir treffen uns am Montag, nein, ich meine am Dienstag um neun", K,
        lambda n: dict(korrigiert=hat(n, "Wir treffen uns", "Dienstag", r"neun|\b9\b") and not hat(n, r"Montag|\bnein\b|ich meine")), K + "Wir treffen uns am Dienstag um neun.",
        falsch=(K + "Wir treffen uns am Montag, nein, ich meine am Dienstag um neun.",))
aufgabe("di-versprecher", "Diktat", 15, "Notier mal: Raum zwölf, äh, Quatsch, Raum vierzehn ist für uns reserviert", K,
        lambda n: dict(korrigiert=hat(n, r"vierzehn|\b14\b", "reserviert", "für uns") and not hat(n, r"zwölf|\b12\b|\bäh\b|Quatsch")), K + "Raum vierzehn ist für uns reserviert.")
T_ = "Offen vom Montag:\n"
aufgabe("di-zeilen", "Diktat", 16, "Unter die Überschrift: Angebot prüfen, neue Zeile, Raum buchen, neue Zeile, Einladung rausschicken", T_,
        lambda n: dict(zeilen=[re.sub(r"^[-•]\s*|[.,]$", "", z).strip().lower() for z in zeilen(n)] == ["angebot prüfen", "raum buchen", "einladung rausschicken"]),
        T_ + "Angebot prüfen\nRaum buchen\nEinladung rausschicken", falsch=(T_ + "Angebot prüfen, Raum buchen, Einladung rausschicken",))
aufgabe("di-frage", "Diktat", 17, "Schreib: Habt ihr am Freitag Zeit Fragezeichen Ich würde sonst den Raum absagen Punkt", K,
        lambda n: dict(wortlaut=re.sub(r"\s+", " ", n) == "Habt ihr am Freitag Zeit? Ich würde sonst den Raum absagen."), K + "Habt ihr am Freitag Zeit? Ich würde sonst den Raum absagen.")

# ---------- kleine Texte ----------
R = "Hallo zusammen,\n\ndie Besprechung am Freitag fällt aus, weil zwei Leute krank sind. Wir holen sie nächste Woche nach.\n\nViele Grüße\nMara"
aufgabe("kt-betreff", "Kleines", 12, "Schreib mir oben drüber noch ne passende Betreffzeile", R,
        lambda n: dict(betreff=len(zeilen(n)) == 1 and 8 <= len(n) <= 90, inhalt=hat(n, r"Besprechung|Termin|Meeting", r"Freitag|fällt aus|Absage|abgesagt|verschoben|entfällt")),
        "Betreff: Besprechung am Freitag fällt aus\n\n" + R, vor="", nach=R, falsch=(R + "\n\nBetreff: Besprechung am Freitag fällt aus",))
K2 = "Teamessen\n"
aufgabe("kt-einladung", "Kleines", 40, "Schreib da drunter ne kurze Einladung: am 14. März um 19 Uhr im Gasthaus Linde", K2,
        lambda n: dict(fakten=hat(n, r"14\.\s?(März|0?3)", r"19(:00)?\s*Uhr", "Gasthaus Linde"), einladung=hat(n, r"lade|Einladung|herzlich|freu") and len(n) >= 70),
        K2 + "Hallo zusammen,\n\nich lade euch herzlich zum Teamessen ein: am 14. März um 19 Uhr im Gasthaus Linde.\n\nViele Grüße")
L = "Guten Tag,\n\nwir laden Sie herzlich zu unserem Netzwerktreffen am 3. April ein. Geben Sie uns bitte bis Monatsende Bescheid.\n\nFreundliche Grüße\nFrau Beispiel"
aufgabe("kt-absage", "Kleines", 35, "Schreib unten ne freundliche Absage, ich bin an dem Tag verreist", L,
        lambda n: dict(absage=hat(n, r"leider|nicht teilnehmen|absagen", r"verreist|unterwegs|auf Reisen|Reise"), sie=nicht_geduzt(n), anrede=bool(ANREDE.match(n)) and hat(n, "Beispiel"), gruss=bool(GRUSS.search(n))),
        L + "\n\nGuten Tag Frau Beispiel,\n\nvielen Dank für Ihre Einladung. Leider bin ich am 3. April verreist und kann nicht teilnehmen.\n\nViele Grüße")
K4 = "Erste-Hilfe-Kasten\n"
aufgabe("kt-aufzaehlung", "Kleines", 25, "Mach da drunter ne Aufzählung mit fünf Sachen, die da reingehören", K4,
        lambda n: dict(fuenf=len(zeilen(n)) == 5 and all(len(z) <= 45 and "," not in z for z in zeilen(n)), passend=hat(n, r"Pflaster|Verband|Kompresse|Handschuh|Schere")),
        K4 + "- Pflaster\n- Verbandpäckchen\n- Kompressen\n- Einmalhandschuhe\n- Schere", falsch=(K4 + "Pflaster, Verband, Kompressen, Handschuhe, Schere",))
K5 = "An Lena\n"
aufgabe("kt-nachricht", "Kleines", 20, "Schreib Lena da drunter, wann der Kurs ist, nämlich Donnerstag um 17 Uhr", K5,
        lambda n: dict(fakten=hat(n, "Lena", "Donnerstag", r"17(:00)?\s*Uhr", "Kurs"), keine_frage="?" not in n, anweisung=not hat(n, r"wann der Kurs ist, nämlich|schreib Lena")),
        K5 + "Hallo Lena,\n\nder Kurs ist am Donnerstag um 17 Uhr.\n\nViele Grüße", falsch=(K5 + "Hallo Lena,\n\nwann ist der Kurs, am Donnerstag um 17 Uhr?",))


# ---------- Lauf ----------
def baue(a):
    def auf():
        w, f = A.textedit(a["alt"])
        if a["gruppe"] == "Diktat":   # wer diktiert, hat die Schreibmarke am Ende stehen (Aufbau, kein Teil der Aufgabe)
            A.c.ruf("hotkey", pid=w["pid"], window_id=w["window_id"], keys=["cmd", "down"]); time.sleep(.2)
        FAKTEN.pop(a["name"], None)

        def pruef():
            TEXT[a["name"]] = t = A.text_von(w); d = urteil(a, t); FAKTEN[a["name"]] = d
            return all(d.values())
        return w, [a["satz"]], pruef
    return auf


A.AUFGABEN[:] = [(a["name"], a["gruppe"], a["richt"], baue(a)) for a in AUFGABEN]
_lauf = A.lauf


def lauf(name, gruppe, richt, f):
    FAKTEN.pop(name, None); TEXT.pop(name, None)
    r = _lauf(name, gruppe, richt, f)
    d = FAKTEN.get(name) or {}
    return dict(r, unversehrt=bool(d.get("unversehrt")), schlecht=[k for k, v in d.items() if not v], dokument=TEXT.get(name, ""))


def bericht(erg):
    gr = {}
    for e in erg.values():
        l = e["laeufe"]
        if not l: continue
        g = gr.setdefault(e["gruppe"], [0, 0, 0.0, 0])   # richtig, n, Summe Mediane, unversehrt
        z = [r["gesamt"] for r in l if r.get("gesamt")]
        g[0] += sum(r["ok"] for r in l); g[1] += len(l); g[2] += statistics.median(z) if z else 0; g[3] += sum(r.get("unversehrt", False) for r in l)
    if not gr: return
    print(A.befunde([r for e in erg.values() for r in e["laeufe"]]))
    echt = lambda g: f"richtig {g[0]}/{g[1]}  Summe Mediane {g[2]:.1f} s  Original unversehrt {g[3]}/{g[1]}"
    print(f"gesamt          {echt([sum(x) for x in zip(*gr.values())])}")
    for n, g in gr.items(): print(f"{n:15} {echt(g)}")


def einzel(*a, **k):
    if str(a[0]).startswith("ABBRUCH"): print(*a, flush=True)


A.print = print if EINZELN else einzel
A.lauf, A.bericht = lauf, bericht


def selbsttest():
    assert len(AUFGABEN) == 30 and len({a["name"] for a in AUFGABEN}) == 30, len(AUFGABEN)
    gruppen = [a["gruppe"] for a in AUFGABEN]
    assert all(gruppen.count(g) == 5 for g in set(gruppen)) and len(set(gruppen)) == 6
    for a in AUFGABEN:
        n, alt, soll = a["name"], a["alt"], a["soll"]
        d = urteil(a, soll); assert all(d.values()), f"{n}: Soll besteht nicht {d}"
        assert not all(urteil(a, alt).values()), f"{n}: Ausgang besteht"
        ok, neu = teile(soll, a["vor"], a["nach"])
        if a.get("ganz"): neu = "Kurstag"
        d = urteil(a, neu); assert not d["unversehrt"], f"{n}: ueberschriebenes Original gilt als unversehrt"
        d = urteil(a, soll.replace(a["vor"].rstrip()[-6:], "", 1) if a["vor"] else soll[:-6]); assert a.get("ganz") or not all(d.values()), f"{n}: verstuemmeltes Original besteht"
        for f in a["falsch"]: assert not all(urteil(a, f).values()), f"{n}: Gegenbeispiel besteht: {f[-60:]}"
    # Bausteine: je Pruefung ein Treffer und ein Gegenbeispiel
    assert PLATZHALTER.search("Hallo [Name],") and PLATZHALTER.search("Viele Grüße\nIhr Name") and not PLATZHALTER.search("Der Name ist notiert, info@beispiel.de")
    assert ERSATZ.search("Viele Gruesse") and ERSATZ.search("fuer dich") and ERSATZ.search("Viele Grüsse") and not ERSATZ.search("Die Steuer ist neu, aktuell und quer")
    assert not sauber("wir sehen uns am dienstag")["grossschreibung"] and sauber("wir treffen uns dienstags")["grossschreibung"]
    assert not nach_anrede("Hallo Tim,\n\nVielen Dank") and not nach_anrede("Hallo Tim, Ich komme") and nach_anrede("Hallo Tim,\n\nvielen Dank") and nach_anrede("Hallo Tim,\n\nIhre Frage") and nach_anrede("Hi Tim!\nIch komme")
    assert nicht_gesiezt("schön, dass du kommst") and nicht_gesiezt("Freitag passt.") and not nicht_gesiezt("schön, dass Sie kommen") and not nicht_gesiezt("wir senden Ihnen das")
    assert nicht_geduzt("Donnerstag geht ab zwei") and not nicht_geduzt("passt dir das") and not nicht_geduzt("Sie bekommen das, sag du Bescheid")
    assert sie("wir senden Ihnen das") and not sie("Sie bekommen das, sag du Bescheid") and not sie("bis bald")
    assert erhalten("neu\na\nb", "a\nb", "") and not erhalten("neu", "a\nb", "") and not erhalten("c\na", "a", "c")
    assert teile("a\nb\nc", "a", "c") == (True, "b") and not teile("x\nb\nc", "a", "c")[0] and not teile("a", "a", "a")[0]
    assert [x[0] for x in A.AUFGABEN] == [a["name"] for a in AUFGABEN]
    print("selbsttest ok:", len(AUFGABEN), "Aufgaben")


if __name__ == "__main__":
    print("Kern:", Path(A.S.__file__).resolve(), flush=True)
    assert Path(A.S.__file__).resolve().parent == Path(A.KERN).resolve()
    selbsttest() if "--selbsttest" in A.ARG else A.main()
