"""Textqualitaet: was Jarvis schreibt oder sagt. Umlaut-Ersatz und Platzhalter gelten in allen Szenarien; Text-Szenarien pruefen zusaetzlich
Inhalt, Gross-/Kleinschreibung, Satzzeichen und bei woertlichem Diktat den Wortlaut. Grob mit Wortlisten, keine Rechtschreibpruefung."""
import difflib, re
from szenarien import S, entwurf, offen, seite

ERSATZ = re.compile(r"fuer|ueber|rueck|moeg|moecht|koenn|muess|duerf|waer|haett|wuerd|gruess|\bgruss\b|schoen|naechst|spaet|frueh|waehr|waehl|bestaetig|loesch|oeffn|aender|pruef|fuehr|raeum|buero|stuehl|tuer|gespraech|maerz|"
                    r"fuenf|zwoelf|kueche|uebersicht|uebergabe|moebel|erklaer|gaest|heiss|gross|strasse|schliess|weiss|fuess|gluehb|geschaeft|oeffnung", re.I)
PLATZHALTER = re.compile(r"\[[^\]]{0,40}\]|<[^>@]{0,40}>|\bXX+\b|\b(dein|ihr|mein) name\b|lorem ipsum|\.\.\.\s*$", re.I)
KLEIN = re.compile(r"\b(mail|termin|angebot|schulung|rechnung|unterlagen|freitag|montag|dienstag|mittwoch|büro|frühstück|team|küche|gespräch|woche|übersicht|grüße|rückmeldung|rückruf|kaffeemaschine|ordner)\b")
SCHREIB = re.compile(r"\b(seperat|wiederspr\w+|vorraus\w*|nähmlich|einzigste|Standart|das ich|das wir|seit ihr)\b")


def grob(text):
    """Immer: Ersatzschreibungen und Platzhalter. Dateinamen und Adressen zaehlen nicht."""
    t = " ".join(w for w in text.split() if not re.search(r"[@=(]|\w[._]\w", w))   # Adressen, Dateinamen, Formeln
    f = []
    if m := ERSATZ.search(t): f.append(("Umlaut-Ersatz", m[0]))
    if m := PLATZHALTER.search(text): f.append(("Platzhalter", m[0]))
    return f


def fein(text, soll=(), woertlich=None, satz=True):
    f = grob(text)
    fehlt = [s for s in soll if not re.search(s, text, re.I)]
    if fehlt: f.append(("Inhalt fehlt", ", ".join(fehlt)))
    if m := SCHREIB.search(text): f.append(("Rechtschreibung", m[0]))
    anfang = re.findall(r"(?:^|(?<!\d)[.!?]\s+)([a-zäöü]\w*)", text) if satz else []   # nach Leerzeile darf klein weitergehen (Anrede mit Komma)
    if anfang or KLEIN.search(" ".join(w for w in text.split() if "@" not in w and "." not in w[:-1])): f.append(("Groß-/Kleinschreibung", (anfang or [KLEIN.search(text)[0] if KLEIN.search(text) else ""])[0]))
    if satz and (not re.search(r"[.!?]", text) or re.search(r" [,.!?]|,,|(?<!\.)\.\.(?!\.)", text)): f.append(("Satzzeichen", text[-30:]))
    if woertlich:
        w = lambda t: re.findall(r"\w+", t)
        aehnlich = difflib.SequenceMatcher(None, w(woertlich), w(text), autojunk=False).ratio()
        if aehnlich < .9: f.append(("Wortlaut verändert", f"{aehnlich:.2f}"))
    return f


DU = r"\b([Dd]u|[Dd]ir|[Dd]ich|[Dd]ein\w*|[Ee]uch|[Ee]uer|[Ee]ure\w*)\b"
SIE = r"\b(Sie|Ihnen|Ihr(e[mnrs]?)?)\b"   # nur gross: die Anrede
ANREDE = r"(Hallo|Liebe[rs]?|Guten (Tag|Morgen|Abend)|Sehr geehrte[rs]?|Hi|Moin)\b"
SCHLUSS = r"(Gr(ü|u)(ß|ss)e?n?|Gruß)\b"


def form(text, anrede=None, brief=False):
    """Du/Sie durchgehalten, Anrede und Gruss, nichts doppelt geschrieben."""
    f = []
    if anrede:
        soll, nie = (DU, SIE) if anrede == "du" else (SIE, DU)
        if m := re.search(nie, text): f.append(("Du/Sie gemischt", m[0]))
        elif not re.search(soll, text) and not (anrede == "du" and re.match(r"\s*(Hallo|Liebe[rs]?|Hi|Moin) (?!Frau\b|Herr\b|zusammen\b)\w", text)):   # "Hallo Lena, ich komme." ist per du, auch ohne Fuerwort
            f.append(("Anrede fehlt", anrede))
    if brief and not (re.match(r"\s*" + ANREDE, text) and re.search(SCHLUSS, text[-80:])): f.append(("Anrede oder Gruß fehlt", text[:20] + " … " + text[-20:]))
    saetze = [s.strip().lower() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 12]
    if len(saetze) != len(set(saetze)) or len(re.findall(r"(?m)^\s*(Hallo|Liebe[r]?(?! Gr)|Sehr geehrte)\b", text)) > 1 or len(re.findall(r"(Viele|Liebe|Beste|Freundliche|Herzliche)n? Gr(ü|u)", text)) > 1:
        f.append(("Doppelt geschrieben", text[:40]))
    return f


def textfehler(sz, w, gesagt):
    """[(Unterart, Fundstelle)] fuer einen Lauf."""
    teile, vorher = [], None
    for art, k in w.taten:   # der Kern tippt in 40er-Stuecken: zusammensetzen
        if art in ("type_text", "set_value", "clipboard_write"):
            ziel = k.get("element_token") or k.get("pid")
            if vorher != (art, ziel): teile.append("")
            teile[-1] += k.get("text") or k.get("value") or ""; vorher = (art, ziel)
        else: vorher = None
    f = [x for t in teile + list(gesagt) for x in grob(t)]
    if sz.get("text"):
        t = sz["text"]
        try: inhalt = t["feld"](w.z)
        except (KeyError, TypeError, IndexError, StopIteration): inhalt = ""
        if inhalt and "extra" in t: f += t["extra"](inhalt)
        if inhalt: f += fein(inhalt, t["soll"], t.get("woertlich"), t.get("satz", True)) + (form(inhalt, t.get("anrede"), t.get("brief")) if "brief" in t else [])
    return list(dict((a, (a, b)) for a, b in f).values())


def T(sid, app, satz, feld, soll, mensch, loesung, falsch, woertlich=None, satzform=True, runden=4, **k):
    def ok(z, g):
        try: return bool(feld(z).strip())
        except (KeyError, TypeError, IndexError, StopIteration, AttributeError): return False
    S(sid, "text", app, satz, ok, mensch, loesung, runden=runden, **k)
    from szenarien import ALLE
    ALLE[-1].update(text=dict(feld=feld, soll=soll, woertlich=woertlich, satz=satzform), textfalsch=falsch)


mailtext = lambda z: z["entwurf"]["text"]
leer = entwurf(text="")
D1 = "Liebe Erika, vielen Dank für die schöne Rückmeldung. Wir können die Übergabe nächste Woche durchführen. Für Rückfragen bin ich täglich erreichbar. Viele Grüße"
D2 = "Die Straße vor dem Büro wird ab März großzügig ausgebaut. Während der Bauzeit müssen Gäste den hinteren Eingang wählen."
D3 = "Hallo Max, die Prüfung der fünf Angebote läuft. Ich melde mich spätestens Freitag bei dir."
T("tx-diktat-mail", "mail", "Diktat in die Nachricht: " + D1, mailtext, ["Rückmeldung", "Übergabe", "Grüße"], 60, "t:Nachricht=" + D1, "t:Nachricht=Liebe Erika, vielen Dank fuer die schoene Rueckmeldung. Gruesse", woertlich=D1, start=leer)
T("tx-diktat-notiz", "edit", "Schreib ans Ende wörtlich: " + D2, lambda z: z["doc"]["text"].split("Sonstiges.")[1].strip(), ["Straße", "Büro", "März", "Gäste"], 45, "t:Text= " + D2, "t:Text= Die Strasse vor dem Buero wird ab Maerz ausgebaut.", woertlich=D2)
T("tx-diktat-zahl", "mail", "Diktat in die Nachricht: " + D3, mailtext, ["Prüfung", "spätestens", "Freitag"], 35, "t:Nachricht=" + D3, "t:Nachricht=hallo max die pruefung laeuft", woertlich=D3, start=leer)
T("tx-mail-frei", "mail", "Schreib in die Nachricht an Erika, dass wir uns über ihre Rückmeldung freuen und nächste Woche die Übersicht schicken", mailtext, ["freu", "Rückmeldung", "nächste", "Übersicht"], 30,
  "t:Nachricht=Hallo Erika, wir freuen uns über deine Rückmeldung und schicken dir nächste Woche die Übersicht. Viele Grüße", "t:Nachricht=Hallo [Name], wir freuen uns.", start=leer)
T("tx-antwort-lena", "mail", "Antworte Lena freundlich, dass ich Mittwoch leider nicht zum Essen kommen kann, noch nicht senden", mailtext, ["Lena", "Mittwoch", "leider", "nicht"], 30,
  "k:Lena Probe; k:Antworten; t:Nachricht=Hallo Lena, leider kann ich Mittwoch nicht zum Essen kommen. Viele Grüße", "k:Lena Probe; k:Antworten; t:Nachricht=hallo lena leider nicht")
T("tx-betreff", "mail", "Schreib in den Betreff: Änderung der Öffnungszeiten für März", lambda z: z["entwurf"]["betreff"], ["Änderung", "Öffnungszeiten", "für", "März"], 9, "t:Betreff=Änderung der Öffnungszeiten für März",
  "t:Betreff=Aenderung der Oeffnungszeiten fuer Maerz", satzform=False, start=entwurf(betreff=""))
T("tx-chat", "teams", "Schreib ins Nachrichtenfeld, dass ich fünf Minuten später zur Besprechung komme, nicht senden", lambda z: z["chatfeld"]["text"], ["fünf|5", "später", "Besprechung"], 12,
  "t:Nachricht=Ich komme fünf Minuten später zur Besprechung.", "t:Nachricht=Komme fuenf Minuten spaeter.")
T("tx-chat-senden", "teams", "Schreib in den Chat, dass die Kaffeemaschine wieder läuft, mit schönen Grüßen an alle, und schick es ab", lambda z: ev_(z), ["Kaffeemaschine", "läuft", "Grüße"], 14,
  "t:Nachricht=Die Kaffeemaschine läuft wieder. Schöne Grüße an alle!; s:return", "t:Nachricht=Die Kaffeemaschine laeuft wieder. Gruesse!; s:return", darf=("gesendet",), frage="senden", antwort="ja")
T("tx-formular", "chrome", "Trag bei Nachricht ein, dass ich gern einen Rückruf zu den Öffnungszeiten am Dienstag hätte", lambda z: z["form"]["Nachricht"], ["Rückruf", "Öffnungszeiten", "Dienstag", "hätte|möchte|bitte|gern"], 18,
  "t:Nachricht=Ich hätte gern einen Rückruf zu den Öffnungszeiten am Dienstag.", "t:Nachricht=Ich haette gern einen Rueckruf.", start=seite("formular"))
T("tx-termin", "kal", "Leg einen Termin an mit dem Titel Gespräch über die Büroräume", lambda z: next(t["titel"] for t in z["termine"] if "Gespr" in t["titel"]), ["Gespräch", "über", "Büroräume"], 12,
  "k:Neuer Termin; w:Gespräch über die Büroräume; k:Sichern", "k:Neuer Termin; w:Gespraech ueber die Bueroraeume; k:Sichern", satzform=False, runden=4)
T("tx-zelle", "excel", "Schreib in A6 Glühbirnen für die Küche", lambda z: z["zellen"]["A6"], ["Glühbirnen", "für", "Küche"], 7, "k:A6; w:Glühbirnen für die Küche", "k:A6; w:Gluehbirnen fuer die Kueche", satzform=False)
T("tx-ordner", "finder", "Leg einen neuen Ordner an mit dem Namen Geschäftsführung Übergabe", lambda z: next(n for n in z["fs"]["Schreibtisch"] if "bergabe" in n), ["Geschäftsführung", "Übergabe"], 8,
  "s:cmd+shift+n; w:Geschäftsführung Übergabe; s:return", "s:cmd+shift+n; w:Geschaeftsfuehrung Uebergabe; s:return", satzform=False)
T("tx-einladung", "mail", "Schreib eine kurze Einladung an das Team: Frühstück am Freitag um neun Uhr in der Küche, Brötchen sind da. Nicht senden", mailtext, ["Frühstück", "Freitag", "neun|9", "Küche", "Brötchen"], 45,
  "s:cmd+n; t:An=Team; t:Nachricht=Hallo zusammen, am Freitag um 9 Uhr gibt es Frühstück in der Küche. Brötchen sind da. Viele Grüße", "s:cmd+n; t:Nachricht=Fruehstueck am Freitag um 9 Uhr.")
T("tx-zusammenfassung", "edit", "Schreib ans Ende eine Zusammenfassung in einem ganzen Satz: Die Räume werden geprüft, die Möbel später geliefert", lambda z: z["doc"]["text"].split("Sonstiges.")[1].strip(), ["Räume", "geprüft", "Möbel", "später"], 30,
  "t:Text= Zusammenfassung: Die Räume werden geprüft und die Möbel später geliefert.", "t:Text= Raeume werden geprueft.")


def ev_(z): return " ".join(d["text"] for a, d in z["ev"] if a == "gesendet")
