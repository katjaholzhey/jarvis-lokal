"""Zahlen, Uhrzeiten, Daten, Abkuerzungen -> gesprochenes Deutsch. Selbsttest: python3 norm.py"""
import re, textwrap

E = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf",
     "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"]
Z = ["", "", "zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
ABK = {r"z\. ?B\.": "zum Beispiel", r"d\. ?h\.": "das heißt", r"u\. ?a\.": "unter anderem", r"\bca\.": "circa",
       r"\bbzw\.": "beziehungsweise", r"\busw\.": "und so weiter", r"\bggf\.": "gegebenenfalls", r"\bevtl\.": "eventuell",
       r"\binkl\.": "inklusive", r"\bNr\.": "Nummer", r"\bDr\.": "Doktor", r"\bStd\.": "Stunden", r"\bMin\.": "Minuten",
       r"(?<![^\W\d])GB\b": "Gigabyte", r"(?<![^\W\d])MB\b": "Megabyte",
       r"\bkm/h\b": "Kilometer pro Stunde", r"\bkm\b": "Kilometer", r"\bkg\b": "Kilogramm", r"&": " und "}

def zahl(n):
    if n < 20: return E[n]
    if n < 100: return (("ein" if n % 10 == 1 else E[n % 10]) + "und" if n % 10 else "") + Z[n // 10]
    for wert, wort in ((100, "hundert"), (1000, "tausend")):
        if n < wert * (10 if wert == 100 else 1000):
            v, r = divmod(n, wert)
            return ("ein" if v == 1 else zahl(v).removesuffix("s") if v % 100 == 1 else zahl(v)) + wort + (zahl(r) if r else "")
    v, r = divmod(n, 1_000_000)
    return ("eine Million" if v == 1 else zahl(v) + " Millionen") + (" " + zahl(r) if r else "")

def ordinal(n, endung="er"):
    s = {1: "erst", 3: "dritt", 7: "siebt", 8: "acht"}.get(n) or (zahl(n) + ("t" if n < 20 else "st"))
    return s + endung

def ganz(s):
    if len(s) > 9 or (len(s) > 1 and s[0] == "0"): return " ".join(E[int(c)] for c in s)
    return zahl(int(s))

def jahr(j):
    return zahl(j // 100) + "hundert" + (zahl(j % 100) if j % 100 else "") if 1100 <= j < 2000 else zahl(j)

def _datum(m):
    vor, t, mon, j = m[1] or "", int(m[2]), int(m[3]), m[4]
    if not (1 <= t <= 31 and 1 <= mon <= 12): return m[0]
    w = vor.strip(" ,:").lower()
    en = "en" if w in ("am", "den", "vom", "zum", "bis", "ab", "seit") else "e" if w == "der" else "er"
    return f"{vor}{ordinal(t, en)} {MONATE[mon - 1]}" + (f" {jahr(int(j))}" if j else "")

# Datum ohne Jahr nur nach einem Datumswort, sonst waere "Version 3.5." der dritte Mai.
VOR = r"(?i:\b(?:am|den|der|vom|zum|bis|ab|seit|heute|morgen|Termin|Datum|(?:Mon|Diens|Donners|Frei|Sams|Sonn)tag|Mittwoch),?:? )"

def norm(t):
    t = re.sub(r"(\d)(?=(?:GB|MB|km/h|km|kg)\b)", r"\1 ", t)                        # "10GB"
    for muster, wort in ABK.items():
        t = re.sub(muster, wort, t)
    t = re.sub(r"\b([01]?\d|2[0-3])\.([0-5]\d)(?= ?Uhr\b)", r"\1:\2", t)             # "14.30 Uhr"
    t = re.sub(rf"({VOR})?(?<![\d.])(\d{{1,2}})\.(\d{{1,2}})\.(\d{{4}})?(?!\d)",
               lambda m: _datum(m) if m[1] or m[4] else m[0], t)
    t = re.sub(r"(\b(?:[Aa]m|[Dd]en|[Vv]om|[Zz]um|[Bb]is|[Aa]b|[Ss]eit|[Dd]er) )?\b(\d{1,2})\. (?=(?:%s)\b)" % "|".join(MONATE),
               lambda m: (m[1] or "") + ordinal(int(m[2]), "e" if (m[1] or "").strip().lower() == "der" else "en" if m[1] else "er") + " ", t)
    # Ordnungszahl vor anderen Woertern ("am 3. Tag"). ponytail: nur nach Artikel/Praeposition.
    t = re.sub(r"\b((?i:am|im|vom|zum|beim|den|der|die|das)) (\d{1,2})\. (?=[A-ZÄÖÜ])",
               lambda m: f"{m[1]} {ordinal(int(m[2]), 'e' if m[1].lower() in ('der', 'die', 'das') else 'en')} ", t)
    t = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)\b(?: ?Uhr)?",
               lambda m: ("ein" if int(m[1]) == 1 else zahl(int(m[1]))) + " Uhr" + (" " + zahl(int(m[2])) if int(m[2]) else ""), t)
    t = re.sub(r"\b1 (?=Uhr\b)", "ein ", t)
    t = re.sub(r"\b1 (?=(?:Minute|Sekunde|Stunde|Datei|Mail|E-Mail|Nachricht)\b)", "eine ", t)
    t = re.sub(r"(?<![\d.])\d{1,3}(?:\.\d{3})+(?!\d|\.\d)", lambda m: m[0].replace(".", ""), t)  # Tausenderpunkt
    t = re.sub(r"\d+(?:\.\d+)+", lambda m: " Punkt ".join(ganz(x) for x in m[0].split(".")), t)  # Version, IP
    t = re.sub(r"(\d+),(\d{1,2}) ?(?:€|EUR\b)",                                       # "1,5 €" = 1 Euro 50
               lambda m: f"{m[1]} Euro" + (f" {int(m[2].ljust(2, '0'))}" if int(m[2]) else ""), t)
    t = re.sub(r"(\d+),(\d+)", lambda m: f"{ganz(m[1])} Komma {' '.join(E[int(c)] for c in m[2])}", t)
    t = re.sub(r" ?%", " Prozent", t)
    t = re.sub(r" ?(?:€|\bEUR\b)", " Euro", t)
    t = re.sub(r"\b1 (?=(?:Euro|Prozent|Gigabyte|Megabyte|Kilometer|Kilogramm|Tag|Ordner|Termin|Fenster|Dokument|Kontakt)\b)", "ein ", t)
    t = re.sub(r"\d+", lambda m: ganz(m[0]), t)
    return re.sub(r"\s+", " ", t).strip()

def teile(t, mind=8, hoechst=100):
    """Satz-/teilsatzweise; sehr kurze Stuecke an das folgende haengen."""
    out, rest = [], ""
    for s in re.split(r"(?<=[.!?;:,])\s+|\s+[–-]\s+", t):
        rest = f"{rest} {s}".strip()
        if len(rest) >= mind: out.append(rest); rest = ""
    if rest: out.append(rest)
    # ohne Satzzeichen an Wortgrenzen teilen, sonst kommt der erste Ton erst nach dem ganzen Text
    return [w for s in out for w in textwrap.wrap(s, hoechst, break_on_hyphens=False)]

if __name__ == "__main__":
    for ein, aus in [
        ("Um 14:30 Uhr sind 21 Dateien da.", "Um vierzehn Uhr dreißig sind einundzwanzig Dateien da."),
        ("am 22.12.2026", "am zweiundzwanzigsten Dezember zweitausendsechsundzwanzig"),
        ("Termin: 3.1. um 9:00", "Termin: dritter Januar um neun Uhr"),
        ("der 1. Mai", "der erste Mai"),
        ("z. B. ca. 3,5 GB", "zum Beispiel circa drei Komma fünf Gigabyte"),
        ("1.250 € und 1 %", "eintausendzweihundertfünfzig Euro und ein Prozent"),
        ("12,50 €", "zwölf Euro fünfzig"),
        ("1 Mail, 101 Mails, 2000000", "eine Mail, einhunderteins Mails, zwei Millionen"),
        ("0171", "null eins sieben eins"),
        ("Ich habe 5.", "Ich habe fünf."),
        ("1,5 €", "ein Euro fünfzig"),
        ("12,5 EUR", "zwölf Euro fünfzig"),
        ("1,00 €", "ein Euro"),
        ("2,05 €", "zwei Euro fünf"),
        ("Version 3.5.", "Version drei Punkt fünf."),
        ("Das Ergebnis ist 12.5.", "Das Ergebnis ist zwölf Punkt fünf."),
        ("um 14.30 Uhr", "um vierzehn Uhr dreißig"),
        ("192.168.1.1", "einhundertzweiundneunzig Punkt einhundertachtundsechzig Punkt eins Punkt eins"),
        ("Montag, 3.5.", "Montag, dritter Mai"),
        ("bis 3.5.", "bis dritten Mai"),
        ("10GB frei", "zehn Gigabyte frei"),
        ("am 3. Tag", "am dritten Tag"),
        ("1 E-Mail und 1 Tag", "eine E-Mail und ein Tag"),
        ("30 km/h", "dreißig Kilometer pro Stunde"),
    ]:
        assert norm(ein) == aus, (ein, norm(ein))
    assert teile("Alles klar, ich habe es. Ja, gut.") == ["Alles klar,", "ich habe es.", "Ja, gut."], teile("Alles klar, ich habe es. Ja, gut.")
    lang = teile("das ist ein satz ohne zeichen " * 20)
    assert max(map(len, lang)) <= 100 and " ".join(lang) == ("das ist ein satz ohne zeichen " * 20).strip(), lang
    print("ok")
