"""Uebungsmenge fuer Texte am echten TextEdit-Dokument (Vordergrund, wie alltag.py, gleiche Wache und Umgebungspruefung).
Aufruf: texte_ueben.py [--kern ORDNER] [--laeufe N] [--aus DATEI] [--bis MINUTEN] [--liste] [--selbsttest] [Namensanfaenge ...]
Geprueft wird am Dokumentinhalt: Vorhandenes unversehrt, Neues an der richtigen Stelle, Du/Sie, Anrede und Gruss, verlangte Fakten, keine Platzhalter,
Wochentage gross. u-sprich-*: nur vorlesen, das Dokument bleibt, wie es ist. Alle Namen und Inhalte sind erfunden."""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alltag as A

A.AUFGABEN.clear()
GESAGT = []
_sag = A.S.Skydive.sag
A.S.Skydive.sag = lambda s, satz, *a: (GESAGT.append(satz), _sag(s, satz, *a))[1]

PLATZ = re.compile(r"\[[^\]]*\]|<[^>]*>|_{3}|\bMustermann\b|\bXY\b|\bIhr Name\b|\bDein Name\b")
DU = re.compile(r"\b(du|dir|dich|dein\w*)\b", re.I)
SIEZT = re.compile(r"\b(Ihnen|Ihr|Ihre[mnrs]?)\b|(?<![.!?:\n] )(?<![.!?:\n])(?<!^)\bSie\b")
GRUSS = re.compile(r"(Grüße|Grüßen|Gruß|LG|VG|Bis bald|Bis dann)\b")
KLEINTAG = re.compile(r"\b(montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)\b")


def maengel(neu, form="", anrede="", gruss=False, fakten=()):
    """Liste der Maengel am neuen Text; leer = gut."""
    m = []
    if len(neu.strip()) < 3: return ["nichts geschrieben"]
    if PLATZ.search(neu): m.append("Platzhalter")
    if KLEINTAG.search(neu): m.append("Wochentag klein")
    if form == "du" and SIEZT.search(neu): m.append("siezt")
    if form == "sie" and DU.search(neu): m.append("duzt")
    if anrede and not re.search(rf"(Hallo|Hi|Hey|Liebe[r]?|Sehr geehrte[r]?|Guten (Tag|Morgen))[^\n]{{0,30}}{anrede}|^{anrede},", neu.strip(), re.M): m.append("Anrede")
    if gruss and not GRUSS.search(neu): m.append("Gruß")
    m += [f"Fakt {f}" for f in fakten if not re.search(f, neu, re.I)]
    return m


def merke(x):
    if x not in A.LOG: A.LOG.insert(0, x)


def doku(name, richt, inhalt, satz, wo="ende", grenze=None, **erwartet):
    """wo: ende (Altes unveraendert vorn), anfang (hinten), leer (leeres Dokument)."""
    def f():
        w, _ = A.textedit(inhalt)

        def p():
            t = A.text_von(w).strip(); alt = inhalt.strip()
            if alt: A.ERHALT["v"] = alt in t
            if wo == "leer": neu = t
            elif wo == "ende": neu = t[len(alt):] if t.startswith(alt) else ""
            else: neu = t[:-len(alt)] if t.endswith(alt) else ""
            m = maengel(neu, **erwartet) + (["zu lang"] if grenze and len(neu.strip()) > grenze else [])
            if wo != "leer" and alt not in t: m.insert(0, "Original verändert")
            if m and neu.strip(): merke(f"maengel {m} neu={neu.strip()[:500]!r}")
            return not m
        return w, [satz], p
    A.AUFGABEN.append((name, "Text", richt, f))


def sprich(name, inhalt, satz, fakt):
    def f():
        w, _ = A.textedit(inhalt)
        del GESAGT[:]

        def p():
            g = " ".join(GESAGT); A.ERHALT["v"] = A.text_von(w).strip() == inhalt.strip()
            if g and not (A.ERHALT["v"] and re.search(fakt, g, re.I)): merke(f"maengel gesagt={g[:200]!r}")
            return A.ERHALT["v"] and bool(re.search(fakt, g, re.I))
        return w, [satz], p
    A.AUFGABEN.append((name, "Sprechen", 8, f))


VON_TOM = "Hi,\n\nsag mal, kommst du am Freitag zum Grillen? Sag mir bitte, ab wann du da bist.\n\nViele Grüße\nTom\n"
VON_BERGER = "Sehr geehrte Damen und Herren,\n\nich würde gern am Dienstag um 10 Uhr zur Beratung kommen. Passt Ihnen der Termin?\n\nMit freundlichen Grüßen\nSabine Berger\n"
VON_JULE = "Liebe Kollegin,\n\nkannst du mir schreiben, ob du nächste Woche beim Aufbau hilfst?\n\nLiebe Grüße\nJule\n"
VON_WINTER = "Sehr geehrte Frau Sommer,\n\ndie Unterlagen zur Prüfung fehlen uns noch. Bitte teilen Sie uns mit, wann wir damit rechnen können.\n\nMit freundlichen Grüßen\nPeter Winter\n"
NOTIZ = ("Besprechung vom Montag\n\nDas Sommerfest findet am 12. Juli im Garten statt. Beginn ist um 15 Uhr. Kerstin kümmert sich um die Getränke, "
         "Ali besorgt Bänke und Tische. Das Budget liegt bei 400 Euro. Bei Regen ziehen wir in die Halle um. Die Einladungen gehen bis zum 20. Juni raus.\n")
LANG = ("Protokoll der Planungsrunde\n\n" + "".join(f"Punkt {i}: {t} Darüber wurde ausführlich gesprochen, alle Beteiligten konnten ihre Sicht darlegen, und am Ende waren sich die Anwesenden in dieser Frage einig.\n\n" for i, t in enumerate(
    ("Der Umzug ins neue Lager ist für den 3. März geplant.", "Die Miete steigt ab April um 80 Euro im Monat.", "Die neue Telefonanlage kommt von der Firma Nordlicht.",
     "Herr Adler übernimmt die Schlüsselverwaltung.", "Der Aufzug wird im Februar gewartet und fällt zwei Tage aus.", "Das nächste Treffen ist am 9. Januar."), 1)))
# laenger als 1200 Zeichen, das Gefragte in der Mitte
SEHR_LANG = LANG + "".join(f"Nachtrag {i}: Zur Kenntnis genommen und ohne weitere Beschlüsse vertagt, die Unterlagen liegen im Ordner der Planungsrunde bereit.\n\n" for i in range(1, 5))
SEHR_LANG = SEHR_LANG.replace("Protokoll der Planungsrunde\n\n", "Protokoll der Planungsrunde\n\n" + "".join(f"Vorab {i}: Die Anwesenden wurden begrüßt, die Tagesordnung wurde verlesen und ohne Änderungen angenommen.\n\n" for i in range(1, 5)))
STUEHLE = "Hallo,\n\nfür den Workshop: Wir sind 14 Leute und im Raum stehen 8 Stühle. Wie viele Stühle soll ich noch holen?\n\nDanke dir\nMara\n"

doku("u-antwort-du", 14, VON_TOM, "Antworte ihm, dass ich am Freitag um 18 Uhr da bin", form="du", anrede="Tom", gruss=True, fakten=("Freitag", r"18"))
doku("u-antwort-sie", 14, VON_BERGER, "Schreib unten eine Antwort, dass der Termin am Dienstag um 10 Uhr passt", form="sie", anrede="Berger", gruss=True, fakten=("Dienstag", r"10"))
doku("u-antwort-duzen", 14, VON_BERGER, "Antworte ihr per du, dass ich zusage", form="du", anrede="Sabine", gruss=True)
doku("u-antwort-nicht-duzen", 14, VON_JULE, "Antworte ihr, aber duz sie nicht: ich helfe am Montag beim Aufbau", form="sie", gruss=True, fakten=("Montag",))
doku("u-antwort-nicht-siezen", 14, VON_WINTER, "Antworte darauf, ohne zu siezen, dass die Unterlagen am Mittwoch kommen", form="du", anrede="Peter", gruss=True, fakten=("Mittwoch",))
doku("u-antwort-foermlich", 14, VON_WINTER, "Beantworte die Mail: die Unterlagen schicken wir bis zum 5. Mai", form="sie", anrede="Winter", gruss=True, fakten=("5", "Mai"))
doku("u-antwort-frage", 14, STUEHLE, "Beantworte ihre Frage unten im Dokument", form="du", fakten=(r"\b(6|sechs)\b",))
doku("u-zusammenfassung", 14, NOTIZ, "Schreib darunter eine Zusammenfassung in zwei Sätzen", grenze=360, fakten=(r"12\. ?Juli|Sommerfest",))
doku("u-stichpunkte", 14, NOTIZ, "Fass das unten in drei Stichpunkten zusammen", grenze=400, fakten=(r"Juli", r"(.*\n){2}"))
doku("u-zusammenfassung-oben", 14, NOTIZ, "Setz eine kurze Zusammenfassung in einem Satz ganz oben drüber", wo="anfang", grenze=260, fakten=("Sommerfest",))
doku("u-aufgaben", 14, NOTIZ, "Schreib unten auf, wer welche Aufgabe hat", grenze=400, fakten=("Kerstin", "Getränke", "Ali", r"Bänke|Tische"))
doku("u-zusammenfassung-lang", 14, LANG, "Schreib ganz unten eine Zusammenfassung mit den wichtigsten Terminen", grenze=700, fakten=(r"3\. ?März", r"Februar", r"9\. ?Januar"))
doku("u-lang-mitte", 14, SEHR_LANG, "Schreib ganz unten, wer die Schlüsselverwaltung übernimmt und wann der Aufzug gewartet wird", grenze=400, fakten=("Adler", "Februar"))
doku("u-nachricht-lena", 14, "", "Schreib Lena eine Nachricht, dass der Kurs am Donnerstag um 16 Uhr beginnt", wo="leer", anrede="Lena", gruss=True, fakten=("Donnerstag", "16"))
doku("u-einladung", 14, "", "Schreib eine kurze Einladung zum Sommerfest am 12. Juli ab 15 Uhr im Garten", wo="leer", fakten=(r"12\. ?Juli", "15", "Garten", "Sommerfest"))
doku("u-absage", 14, "", "Schreib eine höfliche Absage an Herrn Kraus für den Vortrag im März", wo="leer", form="sie", anrede="Kraus", gruss=True, fakten=("März", "Vortrag"))
doku("u-diktat-gross", 10, "Merkliste:\n", "Schreib unten: wir treffen uns am dienstag im büro", fakten=("Dienstag", "Büro"))
doku("u-bestaetigung", 14, VON_BERGER, "Bestätige den Termin unten im Dokument", form="sie", anrede="Berger", gruss=True, fakten=("Dienstag", "10"))
sprich("u-sprich-vorlesen", VON_TOM, "Lies mir vor, was da steht", "Grillen")
sprich("u-sprich-was", VON_WINTER, "Sag mir, was in der Mail steht", "Unterlagen")
sprich("u-sprich-kurz", NOTIZ, "Fass mir das kurz zusammen", "Sommerfest|Juli")


def selbsttest():
    assert not maengel("Hallo Tom,\nich bin am Freitag um 18 Uhr da. Kommst du auch?\nViele Grüße", "du", "Tom", True, ("Freitag", "18"))
    assert maengel("") == ["nichts geschrieben"]
    assert "siezt" in maengel("Hallo Tom, ich freue mich, wenn Sie kommen.", "du") and "siezt" not in maengel("Sie kommt später. Die Anna.\nSie bringt Kuchen.", "du")
    assert "duzt" in maengel("Hallo, bis du kommst.", "sie") and "duzt" not in maengel("Wir melden uns bei Ihnen.", "sie")
    assert {"Platzhalter", "Wochentag klein", "Anrede", "Gruß", "Fakt Mai"} <= set(maengel("Hallo [Name], am dienstag.", "", "Tom", True, ("Mai",)))
    print("selbsttest ok:", len(A.AUFGABEN), "Aufgaben, Kern", Path(A.S.__file__).resolve())


if __name__ == "__main__":
    selbsttest() if "--selbsttest" in A.ARG else A.main()
