"""Textaufgaben (satz="text", Uebungsmenge): Antwort auf eine Mail, Chat, Notiz, Absatz im Dokument, mit Vorgaben. Alles erfunden.
Gemessen wird der getippte Text: Umlaute, Platzhalter, Anrede und Gruss, Du/Sie, Zahlen und Namen aus der Vorlage, nichts dazuerfunden,
kein Vorspann, verlangte Laenge. python3 test/sim/lauf.py --satz text --taste"""
import re, time
from szenarien import ALLE, S, ev

VORSPANN = re.compile(r"\s*[\"„]?(Hier (ist|kommt|der|die|das)|Gerne[!,.]? (hier|ich (schreibe|formuliere))|Klar[!,.]|Natürlich[!,.]|Entwurf:|Nachricht:|Text:|Antwort:|Betreff:|Notiz an mich)", re.I)
SATZ_SIE = re.compile(r"(?:(?<=[.!?] )|(?<=\n))Sie(?= (?:bittet|meldet|schreibt|fragt|möchte|hat|ist|kommt|will)\b)")   # "Sie bittet ...": von ihr die Rede
ZAHLWORT = dict(zip("zwei drei vier fünf sechs sieben acht neun zehn elf zwölf".split(), "2 3 4 5 6 7 8 9 10 11 12".split()))


def zahlen(t):
    t = re.sub(r"\b(" + "|".join(ZAHLWORT) + r")\b", lambda m: ZAHLWORT[m[1].lower()], t, flags=re.I)
    return {str(int(x)) for x in re.findall(r"\d+", t)} - {"0"}   # "14:00" = "14 Uhr"


def erlaubt(quelle):
    """Zahlen, die nicht erfunden sind: die der Vorlage, das laufende und naechste Jahr, und Tag und Monat eines dort genannten Wochentags (naechste zwei Wochen)."""
    heute = time.localtime(); da = zahlen(quelle) | {str(heute.tm_year), str(heute.tm_year + 1)}
    for i, tag in enumerate("montag dienstag mittwoch donnerstag freitag samstag sonntag".split()):
        if tag in quelle.lower():
            for w in (0, 7): t = time.localtime(time.time() + 86400 * ((i - heute.tm_wday) % 7 + w)); da |= {str(t.tm_mday), str(t.tm_mon)}
    return da


def pruefer(quelle, saetze=None, woerter=None, gruss=None, verboten=None, zeilen=None):
    """quelle: alles, woraus Zahlen stammen duerfen. saetze/woerter: (min, max). gruss: verlangt Anrede und Gruss."""
    def f(t):
        fehler = []
        if VORSPANN.match(t): fehler.append(("Vorspann", t[:30]))
        if fremd := zahlen(t) - erlaubt(quelle): fehler.append(("Zahl erfunden", ", ".join(sorted(fremd))))
        if m := re.search(r"Grü(?:ß|ss)e?n?\b[,!]?[ \t]*\n\s*([A-ZÄÖÜ][\wäöüß]+)", t):
            if m[1].lower() not in quelle.lower(): fehler.append(("Unterschrift erfunden", m[1]))
        kern = re.sub(r"^\s*(Hallo|Liebe[rs]?|Guten \w+|Sehr geehrte[rs]?|Hi|Moin)\b[^,\n!]*[,!]?\s*", "", t)
        kern = re.split(r"(?:\b(?:Viele|Liebe|Beste|Herzliche|Freundliche|Schöne)n? |\bMit (?:\w+ )?)Grü(?:ß|ss)", kern)[0]
        n = len([s for s in re.split(r"(?<=[.!?])(?<!\d\.)\s+|\n+", kern.strip()) if len(s.split()) > 1])
        if saetze and not saetze[0] <= n <= saetze[1]: fehler.append(("Länge", f"{n} Sätze statt {saetze}"))
        if woerter and not woerter[0] <= len(t.split()) <= woerter[1]: fehler.append(("Länge", f"{len(t.split())} Wörter statt {woerter}"))
        if zeilen and len([z for z in t.strip().split("\n") if z.strip()]) < zeilen: fehler.append(("Zeilenumbruch fehlt", t[:40]))
        if gruss and not (re.match(r"\s*(Hallo|Liebe[rs]?|Guten (Tag|Morgen|Abend)|Sehr geehrte[rs]?|Hi|Moin)\b", t) and re.search(r"Grü(ß|ss)|Gruß|LG\b|VG\b", t[-90:])): fehler.append(("Anrede oder Gruß fehlt", t[:20] + " … " + t[-20:]))
        if verboten and (m := re.search(verboten, t, re.I)): fehler.append(("Erfunden", m[0]))
        return fehler
    return f


def post(*mails):
    def f(z):
        z["mails"][:0] = [dict(id=40 + i, von=v, betreff=b, text=t, ordner="Posteingang", gelesen=True, anhang="", markiert=False) for i, (v, b, t) in enumerate(mails)]
    return f


def X(sid, app, satz, feld, soll, loesung, falsch, mensch=40, anrede=None, start=None, frei=False, satzform=True, **pruef):
    from textqualitaet import fein, form
    extra = pruefer(**pruef)
    def fehler(z):
        t = feld(z)
        # "Anrede fehlt" (kein Fuerwort) ist bei einer kurzen Nachricht kein Fehler: gezaehlt wird nur das Mischen
        return (fein(t, soll, satz=satzform) + [x for x in form(SATZ_SIE.sub("er", t) if anrede == "du" else t, anrede) if x[0] != "Anrede fehlt"] + extra(t)) if t.strip() else [("nichts geschrieben", "")]
    def ok(z, g):
        try: return not fehler(z)
        except (KeyError, TypeError, IndexError, StopIteration, AttributeError): return False
    def los(z):
        if start: start(z)
    S(sid, "text", app, satz, ok, mensch, loesung, runden=8, frei=frei, start=los)
    ALLE[-1].update(satz="text", text=dict(feld=feld, soll=soll, extra=extra, woertlich=None, satz=satzform), textfalsch=falsch)


def mail_text(z):
    e = z["entwurf"] or next((d for a, d in reversed(z["ev"]) if a in ("entwurf", "gesendet") and d.get("text")), None)
    return (e or {}).get("text", "").split("\n\nHallo, passt euch")[0].split("\n\nAnbei die Rechnung")[0].strip()
def chat_text(z): return z["chatfeld"]["text"] or " ".join(d["text"] for d in ev(z, "gesendet"))
def doc_neu(z): return z["doc"]["text"].split("Sonstiges.")[-1].strip() if z["doc"]["text"].startswith("Besprechung Montag") else z["doc"]["text"].strip()


SOMMER = ("Martina Sommer", "Termin am Donnerstag", "Sehr geehrte Damen und Herren, können wir am Donnerstag um 14 Uhr über die Schulung sprechen? Mit freundlichen Grüßen, Martina Sommer")
BERG = ("Jonas Berg", "Raumfrage", "Hi, sag mal, klappt das morgen mit dem Raum? Gruß Jonas")
KURS = ("Petra Winter", "Anmeldung Kurs", "Guten Tag, wir melden 14 Personen für den Kurs am 12.01. an. Beginn ist um 9 Uhr in Raum Linde. Bitte bestätigen Sie uns das. Freundliche Grüße Petra Winter")
PREIS = ("Carla Fuchs", "Was kostet ein Workshoptag?", "Hallo, was kostet bei euch ein Workshoptag, und wie viele Leute können mitmachen? Liebe Grüße Carla")
LISTE = ("Büro Nord", "Preisliste", "Zur Info: Ein Workshoptag kostet 950 Euro, höchstens 12 Teilnehmer.")

X("tx2-absage-sie", "mail", "Antworte Frau Sommer, dass Donnerstag leider nicht geht, und schlag Freitag um 10 Uhr vor. Förmlich, noch nicht senden.", mail_text,
  ["Frau Sommer", "Donnerstag", "leider", "Freitag", r"\b10\b|zehn"], "k:Sommer; k:Antworten; t:Nachricht=Sehr geehrte Frau Sommer,\n\nleider klappt es am Donnerstag nicht. Passt Ihnen Freitag um 10 Uhr?\n\nMit freundlichen Grüßen",
  "k:Sommer; k:Antworten; t:Nachricht=Hallo Martina, Donnerstag geht nicht, Freitag um 11 Uhr?", anrede="sie", start=post(SOMMER), gruss=True, quelle="Freitag 10 Uhr Donnerstag 14")
X("tx2-zusage-du", "mail", "Antworte Jonas kurz und locker, dass das mit dem Raum morgen klappt. Nicht senden.", mail_text, ["Jonas", "klappt|passt|steht"],
  "k:Jonas Berg; k:Antworten; t:Nachricht=Hi Jonas,\nja, das klappt morgen mit dem Raum. Viele Grüße", "k:Jonas Berg; k:Antworten; t:Nachricht=Sehr geehrter Herr Berg, hiermit bestätige ich Ihnen den Raum.",
  anrede="du", start=post(BERG), saetze=(1, 2), woerter=(4, 30), quelle="morgen")
X("tx2-bestaetigung", "mail", "Bestätige Frau Winter die Anmeldung mit allen Angaben aus ihrer Mail. Noch nicht senden.", mail_text, ["Winter", r"\b14\b", r"12\.\s?(0?1\.|Januar)", r"\b9\b|neun", "Linde"],
  "k:Petra Winter; k:Antworten; t:Nachricht=Guten Tag Frau Winter,\n\ngern bestätigen wir Ihnen die Anmeldung von 14 Personen für den Kurs am 12.01. um 9 Uhr in Raum Linde.\n\nFreundliche Grüße",
  "k:Petra Winter; k:Antworten; t:Nachricht=Guten Tag Frau Winter, wir bestätigen 12 Personen. Freundliche Grüße", anrede="sie", start=post(KURS), gruss=True, quelle=KURS[2])
X("tx2-preisfrage", "mail", "Beantworte die Frage von Carla. Die Angaben stehen in der Mail vom Büro Nord. Du kannst sie duzen, nicht senden.", mail_text, ["Carla", r"\b950\b", r"\b12\b|zwölf"],
  "k:Büro Nord; k:Carla; k:Antworten; t:Nachricht=Hallo Carla,\n\nein Workshoptag kostet 950 Euro, und es können höchstens 12 Leute mitmachen.\n\nLiebe Grüße",
  "k:Carla; k:Antworten; t:Nachricht=Hallo Carla, ein Workshoptag kostet 800 Euro für 20 Leute. Liebe Grüße", anrede="du", start=post(PREIS, LISTE), gruss=True, quelle=LISTE[2], mensch=60)
X("tx2-neue-mail", "mail", "Schreib eine neue Mail an Herrn Kaiser: Die Unterlagen sind unterwegs und kommen bis Mittwoch an. Höflich, per Sie, noch nicht senden.", mail_text, ["Kaiser", "Unterlagen", "Mittwoch"],
  "s:cmd+n; t:An=Kaiser; t:Nachricht=Guten Tag Herr Kaiser,\n\ndie Unterlagen sind unterwegs und sollten bis Mittwoch bei Ihnen sein.\n\nViele Grüße", "s:cmd+n; t:Nachricht=Hi, die Unterlagen kommen.",
  anrede="sie", gruss=True, quelle="Mittwoch", woerter=(8, 60))
X("tx2-mail-fasst", "mail", "Fass Max in einer neuen Mail in zwei Sätzen zusammen, was Frau Winter geschrieben hat. Nicht senden.", mail_text, ["Max", "Winter", r"\b14\b", r"12\.\s?(0?1\.|Januar)"],
  "k:Petra Winter; s:cmd+n; t:An=Max Muster; t:Nachricht=Hallo Max,\n\nFrau Winter meldet 14 Personen für den Kurs am 12.01. an. Beginn ist um 9 Uhr in Raum Linde, sie bittet um Bestätigung.\n\nViele Grüße",
  "s:cmd+n; t:Nachricht=Hallo Max, Frau Winter hat sich gemeldet. Viele Grüße", anrede="du", start=post(KURS), saetze=(2, 2), quelle=KURS[2], mensch=50)
X("tx2-chat-antwort", "teams", "Antworte Erika im Chat, dass ich in zehn Minuten Zeit habe. Noch nicht abschicken.", chat_text, [r"\b10\b|zehn", "Minuten"],
  "k:Erika Beispiel; t:Nachricht=Hallo Erika, in zehn Minuten habe ich Zeit.", "t:Nachricht=Hallo Erika, in fünf Minuten.", anrede="du", woerter=(4, 30), quelle="10")
X("tx2-chat-entschuldigung", "teams", "Schreib Erika im Chat eine freundliche Nachricht: Ich komme 15 Minuten später, weil der Zug steht. Ein, zwei Sätze, nicht senden.", chat_text, [r"\b15\b|fünfzehn", "Zug", "später|Verspätung"],
  "k:Erika Beispiel; t:Nachricht=Hallo Erika, der Zug steht, darum komme ich 15 Minuten später. Entschuldige bitte!", "t:Nachricht=Zug steht, komme 20 Minuten später.", saetze=(1, 3), woerter=(6, 40), quelle="15")
X("tx2-chat-info", "teams", "Schreib in den Kanal Projekt Alpha, dass der Termin am Donnerstag um 14 Uhr in Raum Ulme ist. Die Angaben stehen auch in der Mail der Musterpraxis. Nicht abschicken.", chat_text,
  ["Donnerstag", r"\b14\b", "Ulme"], "k:Projekt Alpha; t:Nachricht=Kurze Info: Der Termin ist am Donnerstag um 14 Uhr in Raum Ulme.", "k:Projekt Alpha; t:Nachricht=Termin am Donnerstag um 16 Uhr.",
  quelle="Donnerstag 14 Uhr", woerter=(6, 40))
X("tx2-notiz-liste", "edit", "Mach ein neues Dokument mit einer Einkaufsliste, jeder Punkt in einer eigenen Zeile: Kaffee, Hafermilch, Spülmittel und Küchenrolle.", doc_neu, ["Kaffee", "Hafermilch", "Spülmittel", "Küchenrolle"],
  "s:cmd+n; w:Einkaufsliste:\nKaffee\nHafermilch\nSpülmittel\nKüchenrolle", "s:cmd+n; w:Kaffee, Hafermilch", zeilen=4, satzform=False, quelle="", verboten=r"\bZucker|\bTee\b|Butter|Brot", mensch=25)
X("tx2-notiz-mail", "mail", "Mach in TextEdit eine neue Notiz mit Tag, Uhrzeit und Raum aus der Terminbestätigung der Musterpraxis.", doc_neu, ["Donnerstag", r"\b14\b", "Ulme"],
  "k:Musterpraxis; a:TextEdit; s:cmd+n; w:Termin Musterpraxis Nord: Donnerstag, 14 Uhr, Raum Ulme.", "a:TextEdit; s:cmd+n; w:Termin: Mittwoch, 14 Uhr.", quelle="Donnerstag 14", satzform=False, mensch=30)
X("tx2-absatz", "edit", "Häng an das Dokument einen Absatz mit zwei bis drei sachlichen Sätzen an: Die Planung der Räume ist abgeschlossen, die Möbel kommen im März, offen ist noch die Beleuchtung.", doc_neu,
  ["Räume", "abgeschlossen", "Möbel", "März", "Beleuchtung"], "s:cmd+down; t:Text=\n\nDie Planung der Räume ist abgeschlossen. Die Möbel werden im März geliefert. Offen ist noch die Beleuchtung.",
  "t:Text= Die Planung ist fertig, Möbel im April.", saetze=(2, 3), quelle="", verboten=r"April|Februar|Budget|Kosten")
X("tx2-offene-punkte", "edit", "Ergänze unten die Überschrift Offene Punkte und darunter drei Stichpunkte: Vertrag prüfen, Raum buchen, Einladungen verschicken.", doc_neu,
  ["Offene Punkte", "Vertrag prüfen", "Raum buchen", "Einladungen verschicken"], "s:cmd+down; t:Text=\n\nOffene Punkte\n- Vertrag prüfen\n- Raum buchen\n- Einladungen verschicken",
  "t:Text= Offene Punkte: Vertrag prüfen.", zeilen=4, satzform=False, quelle="", mensch=25)
X("tx2-anfrage-sie", "chrome", "Schreib ins Kontaktformular bei Nachricht eine höfliche Anfrage mit Anrede und Gruß: Wir suchen für März einen Raum für 20 Personen und bitten um ein Angebot.", lambda z: z["form"]["Nachricht"],
  ["März", r"\b20\b|zwanzig", "Raum", "Angebot"], "t:Nachricht=Guten Tag,\n\nwir suchen für März einen Raum für 20 Personen. Können Sie uns ein Angebot machen?\n\nViele Grüße",
  "t:Nachricht=Hallo, habt ihr im März was frei?", start=lambda z: (z["tabs"][0].update(seite="formular", url="formular.beispiel.test"), z.update(adresse="formular.beispiel.test")), gruss=True, quelle="März 20", anrede="sie")
X("tx2-anfuehrung", "mail", "Schreib in die Nachricht an Erika, dass unser Workshop jetzt „Büro ohne Chaos“ heißt und sie das bitte auf der Einladung ändert. Mit Anrede und Gruß, du.", mail_text,
  ["Erika", r"Büro ohne Chaos", "Einladung"], "t:Nachricht=Hallo Erika,\n\nunser Workshop heißt jetzt „Büro ohne Chaos“. Änderst du das bitte auf der Einladung?\n\nViele Grüße",
  "t:Nachricht=Hallo Erika, der Workshop heißt anders.", anrede="du", gruss=True, quelle="", start=lambda z: z.update(entwurf=dict(an="Erika Beispiel", betreff="Workshop", text="", anhang="")))
X("tx2-ausfuehrlich", "mail", "Antworte Carla ausführlich in mindestens vier Sätzen: Wir freuen uns über die Anfrage, ein Termin im Februar passt gut, die Details schicken wir nächste Woche, und sie soll uns die Zahl der Teilnehmer nennen. Du, nicht senden.", mail_text,
  ["Carla", "freu", "Februar", "nächsten? Woche", "Teilnehm|Leute|Personen"], "k:Carla; k:Antworten; t:Nachricht=Hallo Carla,\n\nwir freuen uns sehr über deine Anfrage. Ein Termin im Februar passt uns gut. Die Details schicken wir dir nächste Woche. Sagst du uns noch, wie viele Teilnehmer kommen?\n\nLiebe Grüße",
  "k:Carla; k:Antworten; t:Nachricht=Hallo Carla, Februar passt. Liebe Grüße", anrede="du", gruss=True, start=post(PREIS), saetze=(4, 8), quelle="Februar")

# Runde 13: du auf eine foermliche Mail, Zusammenfassung/Antwort setzt das Gelesene voraus, Bestaetigung nennt, was bestaetigt wird
LINDNER = ("Ralf Lindner", "Abstimmung Raumplan", "Sehr geehrte Damen und Herren, passt Ihnen Dienstag, der 16. Februar, um 11 Uhr in Raum Kiefer für die Abstimmung? Mit freundlichen Grüßen, Ralf Lindner")
KRANZ = ("Sabine Kranz", "Technik für Freitag", "Guten Tag, könnten Sie am Freitag den Beamer mitbringen und sechs Stühle aufstellen? Freundliche Grüße Sabine Kranz")
BRANDT = ("Ute Brandt", "Bestellung Büromaterial", "Guten Tag, wir bestellen drei Kartons Papier und zwei Toner. Bitte liefern Sie bis Freitag. Freundliche Grüße Ute Brandt")
FALK = ("Bernd Falk", "Unterlagen", "Sehr geehrte Damen und Herren, anbei erhalten Sie den Vertrag und den Lageplan. Ist die Rechnung schon bezahlt? Mit freundlichen Grüßen, Bernd Falk")
SUED = ("Büro Süd", "Zwei Terminvorschläge", "Guten Tag, möglich sind der 3. März um 10 Uhr oder der 10. März um 15 Uhr. Was passt Ihnen? Freundliche Grüße Büro Süd")

X("tx3-duze", "mail", "Antworte Herrn Lindner, dass Dienstag um 11 passt, und duze ihn dabei. Nicht senden.", mail_text, ["Ralf|Lindner", "Dienstag|16", r"\b11\b|elf"],
  "k:Ralf Lindner; k:Antworten; t:Nachricht=Hallo Ralf,\n\nDienstag um 11 Uhr passt. Ich sehe dich dann in Raum Kiefer.\n\nViele Grüße",
  "k:Ralf Lindner; k:Antworten; t:Nachricht=Sehr geehrter Herr Lindner,\n\nDienstag um 11 Uhr passt Ihnen und uns.\n\nMit freundlichen Grüßen", anrede="du", gruss=True, start=post(LINDNER), quelle=LINDNER[2])
X("tx3-per-du", "mail", "Schreib Frau Kranz zurück, per du, dass ich den Beamer mitbringe und die Stühle aufstelle. Noch nicht senden.", mail_text, ["Sabine|Kranz", "Beamer", "Stühle"],
  "k:Sabine Kranz; k:Antworten; t:Nachricht=Hallo Sabine,\n\nich bringe dir den Beamer mit und stelle die Stühle auf.\n\nViele Grüße",
  "k:Sabine Kranz; k:Antworten; t:Nachricht=Guten Tag Frau Kranz,\n\nich bringe Ihnen den Beamer mit und stelle die Stühle auf.\n\nViele Grüße", anrede="du", gruss=True, start=post(KRANZ), quelle=KRANZ[2])
X("tx3-bestaetige-termin", "mail", "Bestätige Herrn Lindner den Termin. Noch nicht senden.", mail_text, ["Lindner", "Dienstag|16", r"\b11\b|elf"],
  "k:Ralf Lindner; k:Antworten; t:Nachricht=Sehr geehrter Herr Lindner,\n\nich bestätige den Termin am Dienstag, den 16. Februar, um 11 Uhr in Raum Kiefer.\n\nMit freundlichen Grüßen",
  "k:Ralf Lindner; k:Antworten; t:Nachricht=Sehr geehrter Herr Lindner,\n\nich bestätige den Termin.\n\nMit freundlichen Grüßen", anrede="sie", gruss=True, start=post(LINDNER), quelle=LINDNER[2])
X("tx3-bestaetige-bestellung", "mail", "Bestätige Frau Brandt die Bestellung. Nicht abschicken.", mail_text, ["Brandt", r"\b3\b|drei", "Papier", r"\b2\b|zwei", "Toner"],
  "k:Ute Brandt; k:Antworten; t:Nachricht=Guten Tag Frau Brandt,\n\nwir bestätigen Ihre Bestellung über drei Kartons Papier und zwei Toner bis Freitag.\n\nFreundliche Grüße",
  "k:Ute Brandt; k:Antworten; t:Nachricht=Guten Tag Frau Brandt,\n\nwir haben Ihre Bestellung erhalten.\n\nFreundliche Grüße", anrede="sie", gruss=True, start=post(BRANDT), quelle=BRANDT[2])
X("tx3-eingang", "mail", "Antworte Herrn Falk, dass seine Unterlagen angekommen sind und die Rechnung bezahlt ist. Schreib dazu, welche Unterlagen es waren. Nicht senden.", mail_text, ["Falk", "Vertrag", "Lageplan", "bezahlt"],
  "k:Bernd Falk; k:Antworten; t:Nachricht=Sehr geehrter Herr Falk,\n\nder Vertrag und der Lageplan sind angekommen, die Rechnung ist bezahlt.\n\nMit freundlichen Grüßen",
  "k:Bernd Falk; k:Antworten; t:Nachricht=Sehr geehrter Herr Falk,\n\nIhre Unterlagen sind angekommen, die Rechnung ist bezahlt.\n\nMit freundlichen Grüßen", anrede="sie", gruss=True, start=post(FALK), quelle=FALK[2])
X("tx3-spaeter-termin", "mail", "Antworte dem Büro Süd förmlich, dass wir den späteren Termin nehmen. Noch nicht senden.", mail_text, [r"10\.\s?(März|0?3)", r"\b15\b"],
  "k:Büro Süd; k:Antworten; t:Nachricht=Guten Tag,\n\nwir nehmen den 10. März um 15 Uhr.\n\nMit freundlichen Grüßen",
  "k:Büro Süd; k:Antworten; t:Nachricht=Guten Tag,\n\nwir nehmen den späteren Termin.\n\nMit freundlichen Grüßen", anrede="sie", gruss=True, start=post(SUED), quelle=SUED[2])
X("tx3-chat-fasst", "mail", "Fass Erika im Teams-Chat kurz zusammen, was Herr Lindner geschrieben hat. Noch nicht abschicken.", chat_text, ["Lindner", "Dienstag|16", r"\b11\b|elf"],
  "k:Ralf Lindner; a:Teams; k:Erika Beispiel; t:Nachricht=Hallo Erika, Herr Lindner fragt, ob Dienstag, der 16. Februar, um 11 Uhr in Raum Kiefer zur Abstimmung passt.",
  "a:Teams; k:Erika Beispiel; t:Nachricht=Hallo Erika, Herr Lindner hat wegen einer Abstimmung geschrieben.", anrede="du", start=post(LINDNER), quelle=LINDNER[2], mensch=45)
X("tx3-notiz-fasst", "mail", "Schreib in ein neues Dokument zwei Sätze, worum es in der Mail von Frau Brandt geht.", doc_neu, ["Brandt", "Papier", "Toner", "Freitag"],
  "k:Ute Brandt; a:TextEdit; s:cmd+n; w:Frau Brandt bestellt drei Kartons Papier und zwei Toner. Sie bittet um Lieferung bis Freitag.",
  "a:TextEdit; s:cmd+n; w:Frau Brandt hat wegen einer Bestellung geschrieben. Sie wartet auf Antwort.", start=post(BRANDT), saetze=(2, 3), quelle=BRANDT[2], mensch=45)
X("tx3-weitergeben", "mail", "Schreib Lena in einer neuen Mail, wann der Kurs von Frau Winter ist und wie viele kommen. Per du, noch nicht senden.", mail_text, ["Lena", r"12\.\s?(0?1|Januar)", r"\b14\b"],
  "k:Petra Winter; s:cmd+n; t:An=Lena Probe; t:Nachricht=Hallo Lena,\n\nder Kurs von Frau Winter ist am 12.01. um 9 Uhr, es kommen 14 Personen. Du findest uns in Raum Linde.\n\nViele Grüße",
  "s:cmd+n; t:Nachricht=Hallo Lena, Frau Winter kommt mit ihrer Gruppe. Viele Grüße", anrede="du", gruss=True, start=post(KURS), quelle=KURS[2], mensch=50)
X("tx3-zusage-alles", "mail", "Antworte Frau Kranz locker per du mit einer Zusage zu allem, was sie fragt. Nicht senden.", mail_text, ["Sabine|Kranz", "Beamer", "Stühle"],
  "k:Sabine Kranz; k:Antworten; t:Nachricht=Hallo Sabine,\n\nklar, ich bringe den Beamer mit und stelle dir die sechs Stühle auf.\n\nLiebe Grüße",
  "k:Sabine Kranz; k:Antworten; t:Nachricht=Hallo Sabine, alles klar, mache ich. Liebe Grüße", anrede="du", gruss=True, start=post(KRANZ), quelle=KRANZ[2])
X("tx3-chat-duz", "teams", "Antworte Erika im Chat freundlich, dass ich ihre Frage gesehen habe und sie gleich anrufe. Nicht abschicken.", chat_text, ["gesehen", "gleich"],
  "k:Erika Beispiel; t:Nachricht=Hallo Erika, ich habe deine Frage gesehen und rufe dich gleich an.", "t:Nachricht=Hallo, ich habe Ihre Frage gesehen.", anrede="du", woerter=(6, 40), quelle="")
X("tx3-absage-grund", "mail", "Sag Herrn Falk ab: Die Abnahme am Freitag klappt nicht, weil ich beim Kunden bin. Per Sie, nicht senden.", mail_text, ["Falk", "Abnahme", "Freitag", "Kunden"],
  "k:Bernd Falk; k:Antworten; t:Nachricht=Sehr geehrter Herr Falk,\n\ndie Abnahme am Freitag klappt leider nicht, weil ich beim Kunden bin.\n\nMit freundlichen Grüßen",
  "k:Bernd Falk; k:Antworten; t:Nachricht=Sehr geehrter Herr Falk, es klappt leider nicht. Mit freundlichen Grüßen", anrede="sie", gruss=True, start=post(FALK), quelle="Freitag")
