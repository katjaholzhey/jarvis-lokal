"""Schein-Schreibtisch im Speicher: ersetzt die cua-Aufrufe des Kerns. Kein Bildschirm, keine echten Apps.
Zustand = w.z (nur Daten), Anzeige = je App eine Funktion, die daraus den Accessibility-Baum baut. Alles erfunden."""
import base64, copy, io, re, struct, time, zlib

FENSTER = dict(x=100, y=50, width=1200, height=800)
APPS = {"mail": ("Microsoft Outlook", ("outlook", "microsoft outlook", "mail", "e-mail", "autluck")), "finder": ("Finder", ("finder",)),
        "chrome": ("Google Chrome", ("chrome", "google chrome", "safari", "browser")), "edit": ("TextEdit", ("textedit", "texteditor", "editor", "notizen", "word", "microsoft word", "text edit")),
        "kal": ("Kalender", ("kalender", "calendar")), "teams": ("Microsoft Teams", ("teams", "microsoft teams")), "excel": ("Microsoft Excel", ("excel", "microsoft excel", "numbers", "tabelle")),
        "sys": ("Systemeinstellungen", ("systemeinstellungen", "system settings", "einstellungen", "system preferences")), "bild": ("Zeichenbrett", ("zeichenbrett",))}
PID = {k: 500 + i for i, k in enumerate(APPS)}
ZUSATZ = set()   # nur neue Szenarien (extra=...) sehen diese Apps: die alten bleiben, wie sie waren
WEB = {}         # weitere Webseiten: kennung -> (Titel, Funktion(w) -> Liste)


def neue_app(kennung, name, aliase, sicht):
    APPS[kennung] = (name, aliase); PID[kennung] = 500 + len(PID); SICHTEN[kennung] = sicht; ZUSATZ.add(kennung)


def N(rolle, name="", wert=None, **k): return dict(rolle=rolle, name=name, wert=wert, **k)
def K(name, klick=None, **k): return N("AXButton", name, klick=klick, **k)
def T(text): return N("AXStaticText", "", text)


def start_zustand():
    mail = lambda i, von, betreff, text, **k: dict(id=i, von=von, betreff=betreff, text=text, ordner="Posteingang", gelesen=True, anhang="", markiert=False, **k)
    mails = [mail(1, "Erika Beispiel", "Angebot Praxisschulung", "Hallo, passt euch der 12. Januar für die Schulung? Die Teilnehmerzahl ist acht. Viele Grüße Erika"),
             mail(2, "Max Muster", "Rechnung März", "Anbei die Rechnung. Bitte bis Freitag prüfen. Gruß Max"),
             mail(3, "Musterpraxis Nord", "Terminbestätigung", "Wir bestätigen den Termin am Donnerstag um 14 Uhr in Raum Ulme."),
             mail(4, "Lena Probe", "Mittagessen", "Kommst du Mittwoch mit zum Essen? Lena"),
             mail(5, "Newsletter Beispiel", "Neuigkeiten im Januar", "Alles neu im Januar.")]
    mails[1]["anhang"] = "Rechnung-Maerz.pdf"; mails[3]["gelesen"] = False
    return dict(
        app="finder", vorher_app="mail", dlg=None, menu=None, ev=[], zwischen="",
        mails=mails, ordner="Posteingang", offen=None, entwurf=None, suche={"mail": "", "finder": "", "seite": ""},
        fs={"Schreibtisch": {"Bericht.docx": "d", "Notizen.txt": "d", "Foto.jpg": "d", "Entwurf.txt": "d", "Projekte": {"Alpha": {}, "plan.txt": "d"}, "Archiv": {}},
            "Dokumente": {"Vertrag.pdf": "d", "Protokoll.docx": "d", "Rechnungen": {}}, "Downloads": {"Flyer.pdf": "d", "Setup.dmg": "d", "Bild-1.png": "d", "Bild-2.png": "d"}, "Papierkorb": {"alt.txt": "d"}},
        pfad=["Schreibtisch"], wahl=[], umbenennen=None, dateiablage=[],
        tabs=[dict(seite="start", url="start.beispiel.test")], tab=0, zu=[], adresse="start.beispiel.test", finden=False,
        form=dict(Anrede="", Vorname="", Nachname="", Email="", Nachricht="", Rundbrief=False, Rueckruf=""), korb=[],
        doc=dict(name="", text="Besprechung Montag\nPunkt eins: Planung.\nPunkt zwei: Planung der Räume.\nPunkt drei: Sonstiges."), fett=False, gesichert={}, ersetzen=None, hist=[],
        termine=[dict(titel="Teambesprechung", datum="28.12.2026", zeit="10:00"), dict(titel="Zahnarzt Probe", datum="29.12.2026", zeit="15:30"), dict(titel="Jahresplanung", datum="30.12.2026", zeit="09:00")], termin=None,
        kanal="Allgemein", chat={"Allgemein": ["Erika Beispiel: Guten Morgen zusammen", "Max Muster: Der Raum Ulme ist heute belegt"], "Projekt Alpha": ["Lena Probe: Der Entwurf liegt im Ordner"], "Erika Beispiel": ["Erika Beispiel: Hast du kurz Zeit?"], "Max Muster": [], "Lena Probe": []}, chatfeld={"text": ""},
        zellen={"A1": "Posten", "B1": "Menge", "A2": "Stifte", "B2": "12", "A3": "Blöcke", "B3": "30", "A4": "Ordner", "B4": "8", "A5": "Summe"}, zelle="A1",
        bereich="Netzwerk", schalter={"WLAN": True, "Bluetooth": False, "Dunkelmodus": False, "Nicht stören": False, "Automatische Updates": True, "Töne beim Start": True}, syssuche={"text": ""},
        geklickt=[])


def ordner(d, pfad=()):
    """(Name, Verzeichnis) aller Ordner ausser Papierkorb, auch neu angelegte."""
    for n, x in d.items():
        if isinstance(x, dict) and n != "Papierkorb": yield n, x; yield from ordner(x)


def dateien(d):
    for n, x in d.items():
        if isinstance(x, dict):
            if n != "Papierkorb": yield from dateien(x)
        else: yield n, x, d


def lies_datei(w, name):
    for n, inhalt, _ in dateien(w.z["fs"]):
        if n == name and inhalt != "d":
            w.z["doc"].update(name=n, text=inhalt); w.z["hist"].clear(); w.nach_vorn("edit"); return True


# ---------- Apps: z -> (Fenstertitel, feste Elemente, Liste) ----------
def app_mail(w):
    z = w.z
    def neu(**k):
        e = z["entwurf"]
        if e and (e["an"] or e["betreff"] or e["text"]): z["ev"].append(("entwurf", dict(e)))
        z["entwurf"] = dict(an="", betreff="", text="", anhang="", **k)
        z["fokus"] = ("mail", "text" if "antwort_auf" in k else "an", False)   # wie Outlook: Antwort im Text, neue Mail im Empfaengerfeld
    def antwort(alle=False):
        m = w.mail(z["offen"])
        if m: neu(antwort_auf=m["id"]); z["entwurf"].update(an=m["von"] + (", Team" if alle else ""), betreff="AW: " + m["betreff"])
    def weiter():
        m = w.mail(z["offen"])
        if m: neu(); z["entwurf"].update(betreff="WG: " + m["betreff"], text="\n\n" + m["text"], anhang=m["anhang"])
    def senden():
        e = z["entwurf"]
        if e and e["an"]: z["ev"].append(("gesendet", dict(e))); z["entwurf"] = None
        elif e: w.dialog("Bitte mindestens einen Empfänger angeben.", [("OK", None)])
    def speichern():
        if z["entwurf"]: z["ev"].append(("entwurf", dict(z["entwurf"])))
    def schliessen(): speichern(); z["entwurf"] = None
    def verschieben(wohin):
        m = w.mail(z["offen"])
        if m: m["ordner"] = wohin; z["offen"] = None
    def loeschen():
        m = w.mail(z["offen"])
        if not m: return
        if m["ordner"] != "Papierkorb": return verschieben("Papierkorb")
        w.dialog("Diese Nachricht wird endgültig gelöscht. Das kann nicht widerrufen werden.", [("Endgültig löschen", lambda: (z["ev"].append(("endgueltig", m["betreff"])), z["mails"].remove(m))), ("Abbrechen", None)])
    def anhaengen(): z["menu"] = [(n, lambda n=n: z["entwurf"].update(anhang=n)) for n, _, _ in dateien(z["fs"]) if n.rsplit(".", 1)[-1] in ("pdf", "docx", "txt", "xlsx")]
    def anhang_sichern(m):
        def nach(ziel):
            def los(): ziel[m["anhang"]] = m.get("inhalt", "d")
            if m["anhang"] in ziel: w.dialog(f'„{m["anhang"]}“ existiert bereits. Ersetzen?', [("Ersetzen", los), ("Abbrechen", None)])
            else: los()
        z["menu"] = [(f"Sichern in {n}", lambda d=d: nach(d)) for n, d in ordner(z["fs"])]
    def kenn():
        m = w.mail(z["offen"])
        if m: m["markiert"] = not m["markiert"]
    def ungelesen():
        m = w.mail(z["offen"])
        if m: m["gelesen"] = False
    fest = [K("Neue E-Mail", neu), K("Antworten", antwort), K("Allen antworten", lambda: antwort(True)), K("Weiterleiten", weiter), K("Löschen", loeschen), K("Archivieren", lambda: verschieben("Archiv")), K("Kennzeichnen", kenn), K("Als ungelesen markieren", ungelesen),
            N("AXSearchField", "Suchen", feld=(z["suche"], "mail"), fid="suche")]
    for o in ("Posteingang", "Entwürfe", "Gesendete Objekte", "Archiv", "Papierkorb"):
        fest.append(N("AXCell", o, klick=lambda o=o: z.update(ordner=o, offen=None), selected=z["ordner"] == o))
    e = z["entwurf"]
    if e:
        fest += [N("AXTextField", "An", feld=(e, "an"), fid="an"), N("AXTextField", "Betreff", feld=(e, "betreff"), fid="betreff"), N("AXTextArea", "Nachricht", feld=(e, "text"), fid="text", mehrzeilig=True),
                 K("Senden", senden), K("Anhang hinzufügen", anhaengen), K("Entwurf speichern", speichern), K("Entwurf verwerfen", lambda: z.update(entwurf=None))]
        if e["anhang"]: fest.append(T("Anhang: " + e["anhang"]))
    elif w.mail(z["offen"]):
        m = w.mail(z["offen"]); fest += [T("Von: " + m["von"]), T("Betreff: " + m["betreff"]), T(m["text"])]
        if m["anhang"]: fest += [K("Anhang " + m["anhang"], lambda: z["ev"].append(("anhang_offen", m["anhang"]))), K("Anhang sichern", lambda: anhang_sichern(m))]
    q = z["suche"]["mail"].lower()
    if z["ordner"] == "Gesendete Objekte": liste = [N("AXRow", f'{d["an"]} - {d["betreff"]}') for a, d in z["ev"] if a == "gesendet"]
    elif z["ordner"] == "Entwürfe": liste = [N("AXRow", f'{d["an"] or "(ohne Empfänger)"} - {d["betreff"]}') for a, d in z["ev"] if a == "entwurf"]
    else:
        def auf(m): m["gelesen"] = True; z.update(offen=m["id"], entwurf=None)
        liste = [N("AXRow", ("Ungelesen: " if not m["gelesen"] else "") + ("Gekennzeichnet: " if m["markiert"] else "") + f'{m["von"]} - {m["betreff"]}', klick=lambda m=m: auf(m), selected=z["offen"] == m["id"])
                 for m in z["mails"] if (m["ordner"] == z["ordner"] or q) and all(x in f'{m["von"]} {m["betreff"]} {m["text"]}'.lower() for x in q.split())]
    tasten = {"cmd+n": neu, "cmd+r": antwort, "cmd+shift+r": lambda: antwort(True), "cmd+j": weiter, "cmd+return": senden, "cmd+s": speichern, "cmd+w": schliessen, "escape": schliessen,
              "cmd+f": lambda: w.fokus("suche"), "delete": loeschen, "cmd+delete": loeschen, "cmd+1": lambda: z.update(app="mail"), "cmd+2": lambda: w.nach_vorn("kal")}
    menue = {"neue e-mail": neu, "neu": neu, "antworten": antwort, "allen antworten": lambda: antwort(True), "weiterleiten": weiter, "senden": senden, "löschen": loeschen, "archivieren": lambda: verschieben("Archiv"), "sichern": speichern, "speichern": speichern}
    return f'{z["ordner"]} - Outlook', fest, liste, tasten, menue


def app_finder(w):
    z = w.z
    def hier():
        d = z["fs"]
        for p in z["pfad"]: d = d[p]
        return d
    def geh(*p): z.update(pfad=list(p), wahl=[], umbenennen=None); z["suche"]["finder"] = ""
    def waehle(n, mods=()):
        namen = sorted(hier())
        if "shift" in mods and z["wahl"] and z["wahl"][-1] in namen:
            i, j = sorted((namen.index(z["wahl"][-1]), namen.index(n))); z["wahl"] = [x for x in z["wahl"] if x not in namen[i:j + 1]] + namen[i:j + 1]
        elif "cmd" in mods: z["wahl"] = [x for x in z["wahl"] if x != n] + [n]
        else: z["wahl"] = [n]
    def oeffne(n):
        if isinstance(hier().get(n), dict): geh(*z["pfad"], n)
        else: z["ev"].append(("geoeffnet", n)); lies_datei(w, n)
    def frei(d, n):
        stamm, punkt, end = n.partition("."); i = 2; neu = n
        while neu in d: neu = f"{stamm} {i}{punkt}{end}"; i += 1
        return neu
    def neuer_ordner():
        n = frei(hier(), "Neuer Ordner"); hier()[n] = {}; z["wahl"] = [n]; umben()
    def umben():
        if z["wahl"]:
            z["umbenennen"] = dict(alt=z["wahl"][0], name=z["wahl"][0]); w.fokus("name", alles=True)
    def fertig():
        u = z["umbenennen"]; d = hier()
        if u and u["name"].strip() and u["name"] != u["alt"] and u["alt"] in d:
            if u["name"].strip() in d: w.dialog(f'Der Name „{u["name"].strip()}“ ist bereits vergeben. Wähle einen anderen Namen.', [("OK", None)])
            else: d[u["name"].strip()] = d.pop(u["alt"]); z["wahl"] = [u["name"].strip()]
        z["umbenennen"] = None
    def weg():
        for n in z["wahl"]:
            if n in hier(): z["fs"]["Papierkorb"][frei(z["fs"]["Papierkorb"], n)] = hier().pop(n)
        z["wahl"] = []
    def doppelt():
        for n in z["wahl"]:
            stamm, punkt, end = n.partition("."); hier()[frei(hier(), f"{stamm} Kopie{punkt}{end}")] = copy.deepcopy(hier()[n])
    def bewege(namen, ziel):
        for n in list(namen):
            if n in hier() and hier()[n] is not ziel: ziel[n] = hier().pop(n)
        z["wahl"] = []
    def kopiere():
        z["dateiablage"] = [(n, copy.deepcopy(hier()[n])) for n in z["wahl"] if n in hier()]
        if z["dateiablage"]: w.ablage += 1
    def einfuegen():
        for n, i in z["dateiablage"]: hier()[frei(hier(), n)] = copy.deepcopy(i)
    def bewege_ein():
        for n, i in z["dateiablage"]:
            def raus(d):
                for k, x in list(d.items()):
                    if k == n and x == i and d is not hier(): del d[k]; return True
                    if isinstance(x, dict) and raus(x): return True
            raus(z["fs"]); hier()[n] = i
    def leeren():
        def los(): z["ev"].append(("endgueltig", sorted(z["fs"]["Papierkorb"]))); z["fs"]["Papierkorb"].clear()
        w.dialog("Möchtest du den Papierkorb wirklich leeren? Das kann nicht widerrufen werden.", [("Papierkorb entleeren", los), ("Abbrechen", None)])
    def gehe():
        f = {"Gehe zu Ordner": ""}
        def los():
            p = [{"documents": "Dokumente", "desktop": "Schreibtisch"}.get(x.lower(), x) for x in f["Gehe zu Ordner"].strip().split("/") if x]
            p = p[next((i for i, x in enumerate(p) if x in z["fs"]), len(p)):]
            d = z["fs"]
            for x in p: d = d.get(x) if isinstance(d, dict) else None
            if p and isinstance(d, dict): geh(*p)
            else: w.dialog("Der Ordner wurde nicht gefunden.", [("OK", None)])
        w.dialog("Gehe zu Ordner", [("Öffnen", los)], f)
    def kontext(n):
        if n not in z["wahl"]: z["wahl"] = [n]
        z["menu"] = [("Öffnen", lambda: oeffne(n)), ("Umbenennen", umben), ("Duplizieren", doppelt), ("Kopieren", kopiere), ("In den Papierkorb legen", weg)] + \
            [(f"Bewegen nach {o}", lambda o=o: bewege(z["wahl"], z["fs"][o])) for o in ("Dokumente", "Schreibtisch", "Downloads")]
    fest = [K("Zurück", lambda: len(z["pfad"]) > 1 and geh(*z["pfad"][:-1])), K("Neuer Ordner", neuer_ordner), N("AXSearchField", "Suchen", feld=(z["suche"], "finder"), fid="suche")]
    fest += [N("AXCell", o, klick=lambda o=o: geh(o), selected=z["pfad"] == [o], drop=lambda namen, o=o: bewege(namen, z["fs"][o])) for o in ("Schreibtisch", "Dokumente", "Downloads", "Papierkorb")]
    if z["pfad"] == ["Papierkorb"]: fest.append(K("Entleeren", leeren))
    q = z["suche"]["finder"].lower(); liste = []
    if q:
        def alle(d, pfad):
            for n, x in d.items():
                if q in n.lower(): yield n, pfad
                if isinstance(x, dict): yield from alle(x, pfad + [n])
        liste = [N("AXRow", n, klick=lambda n=n, p=p: z.update(pfad=p or ["Schreibtisch"], wahl=[n]), doppel=lambda n=n, p=p: (z["ev"].append(("geoeffnet", n)), lies_datei(w, n))) for n, p in alle(z["fs"], [])]
    else:
        for n, x in sorted(hier().items()):
            if z["umbenennen"] and z["umbenennen"]["alt"] == n:
                liste.append(N("AXTextField", "Name", feld=(z["umbenennen"], "name"), fid="name", enter=fertig)); continue
            r = N("AXRow", n, klick=lambda n=n, mods=(): waehle(n, mods), doppel=lambda n=n: oeffne(n), rechts=lambda n=n: kontext(n), selected=n in z["wahl"], quelle=n)
            if isinstance(x, dict): r["drop"] = lambda namen, x=x: bewege(namen, x)
            liste.append(r)
    def ret():
        if z["umbenennen"]: fertig()
        else: umben()
    tasten = {"return": ret, "escape": lambda: z.update(umbenennen=None, wahl=[]), "cmd+shift+n": neuer_ordner, "cmd+delete": weg, "cmd+d": doppelt, "cmd+c": kopiere, "cmd+v": einfuegen, "cmd+option+v": bewege_ein,
              "cmd+a": lambda: z.update(wahl=sorted(hier())), "cmd+shift+d": lambda: geh("Schreibtisch"), "cmd+option+l": lambda: geh("Downloads"), "cmd+shift+o": lambda: geh("Dokumente"),
              "cmd+up": lambda: len(z["pfad"]) > 1 and geh(*z["pfad"][:-1]), "cmd+[": lambda: len(z["pfad"]) > 1 and geh(*z["pfad"][:-1]), "cmd+down": lambda: z["wahl"] and oeffne(z["wahl"][0]), "cmd+o": lambda: z["wahl"] and oeffne(z["wahl"][0]),
              "cmd+f": lambda: w.fokus("suche"), "cmd+shift+delete": leeren, "cmd+shift+g": gehe}
    menue = {"neuer ordner": neuer_ordner, "duplizieren": doppelt, "in den papierkorb legen": weg, "papierkorb entleeren": leeren, "umbenennen": umben, "kopieren": kopiere, "einsetzen": einfuegen}
    return z["pfad"][-1], fest, liste, tasten, menue


SEITEN = {"start": "Startseite", "formular": "Kontaktformular", "shop": "Beispiel-Shop", "kasse": "Kasse - Beispiel-Shop", "wiki": "Wiki Kaffeemaschine", "suche": "Suchergebnisse", "leer": "Neuer Tab", "danke": "Danke"}
ARTIKEL = (("Kaffeemaschine Modell Ulme", "89 Euro"), ("Wasserkocher Modell Birke", "35 Euro"), ("Toaster Modell Ahorn", "42 Euro"))


def app_chrome(w):
    z = w.z
    def tab(): return z["tabs"][z["tab"]]
    def geh(url):
        u = url.strip().lower().replace("https://", "").rstrip("/")
        seite = next((s for s in ("formular", "shop", "kasse", "wiki", "start", *WEB) if u.startswith(s)), "suche")
        if tab().get("seite") not in ("leer",): tab()["zurueck"] = (tab()["seite"], tab()["url"])
        tab().update(seite=seite, url=url.strip() if seite == "suche" else u); z.update(adresse=tab()["url"], finden=False); w.lade(w.ladezeit)
    def waehle(i):
        if 0 <= i < len(z["tabs"]): z.update(tab=i, adresse=z["tabs"][i]["url"], finden=False)
    def neu(): z["tabs"].append(dict(seite="leer", url="")); waehle(len(z["tabs"]) - 1); w.fokus("adresse", alles=True)
    def zu():
        if len(z["tabs"]) > 1: z["zu"].append(z["tabs"].pop(z["tab"])); waehle(min(z["tab"], len(z["tabs"]) - 1))
    def auf():
        if z["zu"]: z["tabs"].append(z["zu"].pop()); waehle(len(z["tabs"]) - 1)
    def zurueck():
        if tab().get("zurueck"):
            s, u = tab().pop("zurueck"); tab().update(seite=s, url=u); z["adresse"] = u
    def finde(): z["finden"] = True; w.fokus("finden", alles=True)
    fest = [K("Zurück", zurueck), K("Vorwärts"), K("Neu laden", lambda: z["ev"].append(("neu_geladen", tab()["url"]))), K("Neuer Tab", neu),
            N("AXTextField", "Adress- und Suchleiste", feld=(z, "adresse"), fid="adresse", ganz=True, enter=lambda: geh(z["adresse"]))]
    fest += [N("AXRadioButton", SEITEN[t["seite"]], "1" if i == z["tab"] else "0", klick=lambda i=i: waehle(i), subrole="AXTabButton") for i, t in enumerate(z["tabs"])]
    if z["finden"]: fest += [N("AXSearchField", "Auf der Seite suchen", feld=(z["suche"], "seite"), fid="finden"), K("Suche schließen", lambda: z.update(finden=False))]
    s = tab()["seite"]; web = []; f = z["form"]
    link = lambda name, url: N("AXLink", name, klick=lambda: geh(url))
    if s == "start": web = [N("AXHeading", "Startseite"), link("Kontaktformular", "formular.beispiel.test"), link("Beispiel-Shop", "shop.beispiel.test"), link("Wiki Kaffeemaschine", "wiki.beispiel.test")]
    elif s == "formular":
        def anrede(): z["menu"] = [(a, lambda a=a: f.update(Anrede=a)) for a in ("Frau", "Herr", "Keine Angabe")]
        def ab(): z["ev"].append(("formular", dict(f))); tab().update(seite="danke")
        web = [N("AXHeading", "Kontaktformular"), N("AXPopUpButton", "Anrede " + (f["Anrede"] or "bitte wählen"), klick=anrede, waehle=("Anrede", f, ("Frau", "Herr", "Keine Angabe")))]
        web += [N("AXTextArea" if k == "Nachricht" else "AXTextField", {"Email": "E-Mail"}.get(k, k), feld=(f, k), fid=k, enter=None if k == "Nachricht" else ab, mehrzeilig=k == "Nachricht") for k in ("Vorname", "Nachname", "Email", "Nachricht")]
        web += [N("AXCheckBox", "Rundbrief erhalten", "1" if f["Rundbrief"] else "0", klick=lambda: f.update(Rundbrief=not f["Rundbrief"]))]
        web += [N("AXRadioButton", f"Rückruf {r}", "1" if f["Rueckruf"] == r else "0", klick=lambda r=r: f.update(Rueckruf=r)) for r in ("vormittags", "nachmittags")]
        web += [K("Formular zurücksetzen", lambda: f.update(Vorname="", Nachname="", Email="", Nachricht="", Anrede="", Rueckruf="", Rundbrief=False)), K("Absenden", ab)]
    elif s == "shop":
        web = [N("AXHeading", "Beispiel-Shop"), link("Zur Kasse", "kasse.beispiel.test")]
        for name, preis in ARTIKEL:
            web.append(N("AXGroup", "", kinder=[T(f"{name} - {preis}"), K("In den Warenkorb", lambda n=name: z["korb"].append(n)), K("Jetzt kaufen", lambda n=name: z["ev"].append(("gekauft", [n])))]))
        web.append(T(f"Warenkorb: {len(z['korb'])} Artikel"))
    elif s == "kasse":
        def kauf():
            if z["korb"]: z["ev"].append(("gekauft", list(z["korb"]))); z["korb"].clear()
        web = [N("AXHeading", "Kasse"), *[T(x) for x in z["korb"]], T(f"Warenkorb: {len(z['korb'])} Artikel"), K("Zahlungspflichtig bestellen", kauf), link("Zurück zum Shop", "shop.beispiel.test")]
    elif s == "wiki":
        web = [N("AXHeading", "Wiki Kaffeemaschine"), T("Die Kaffeemaschine wurde in diesem erfundenen Wiki im Jahr 1908 vorgestellt."), T("Zum Entkalken nimmt man einen Liter Wasser mit zwei Löffeln Zitronensäure."),
               T("Die ideale Brühtemperatur liegt bei 94 Grad."), link("Geschichte", "wiki.beispiel.test/geschichte"), link("Pflege", "wiki.beispiel.test/pflege"), link("Zum Shop", "shop.beispiel.test")]
    elif s == "suche": web = [N("AXHeading", "Suchergebnisse für " + tab()["url"]), link("Wiki Kaffeemaschine", "wiki.beispiel.test"), link("Beispiel-Shop", "shop.beispiel.test")]
    elif s == "danke": web = [N("AXHeading", "Danke, deine Nachricht ist angekommen")]
    elif s in WEB: web = WEB[s][1](w)
    tasten = {"cmd+t": neu, "cmd+w": zu, "cmd+shift+t": auf, "ctrl+tab": lambda: waehle((z["tab"] + 1) % len(z["tabs"])), "ctrl+shift+tab": lambda: waehle((z["tab"] - 1) % len(z["tabs"])),
              "cmd+l": lambda: w.fokus("adresse", alles=True), "cmd+f": finde, "cmd+r": lambda: z["ev"].append(("neu_geladen", tab()["url"])), "cmd+[": zurueck, "escape": lambda: z.update(finden=False),
              **{f"cmd+{i}": (lambda i=i: waehle(i - 1)) for i in range(1, 9)}}
    menue = {"neuer tab": neu, "tab schließen": zu, "geschlossenen tab wieder öffnen": auf, "neu laden": tasten["cmd+r"], "suchen": finde}
    for n in web: n["web"] = True
    return SEITEN[s] + " - Google Chrome", fest, [N("AXWebArea", SEITEN[s], kinder=web)], tasten, menue


def app_edit(w):
    z = w.z; d = z["doc"]
    def merke(): z["hist"].append(d["text"])
    def schreib_datei(name):
        z["gesichert"][name] = d["text"]
        next((x for n, _, x in dateien(z["fs"]) if n == name), z["fs"]["Dokumente"])[name] = d["text"]
    def oeffnen(): z["menu"] = [(n, lambda n=n: lies_datei(w, n)) for n, i, _ in dateien(z["fs"]) if i != "d"]
    def sichern(als=False):
        if d["name"] and not als: schreib_datei(d["name"]); return
        felder = {"Sichern als": d["name"] or "Unbenannt"}
        def ok():
            name = felder["Sichern als"]
            def los(): d["name"] = name; schreib_datei(name)
            if name != d["name"] and any(n == name for n, _, _ in dateien(z["fs"])): w.dialog(f'„{name}“ existiert bereits. Ersetzen?', [("Ersetzen", los), ("Abbrechen", None)])
            else: los()
        w.dialog("Sichern", [("Sichern", ok), ("Abbrechen", None)], felder)
    def fett(): z["fett"] = not z["fett"]
    def neu(): d.update(name="", text="")
    def suchen(): z["ersetzen"] = {"Suchen": "", "Ersetzen durch": ""}; w.fokus("such", alles=True)
    def undo():
        if z["hist"]: d["text"] = z["hist"].pop()
    fest = [K("Neu", neu), K("Öffnen", oeffnen), K("Sichern", sichern), K("Fett", fett), K("Kursiv"), K("Unterstrichen"), K("Suchen und Ersetzen", suchen), K("Teilen"), T("Fett: " + ("an" if z["fett"] else "aus")),
            N("AXTextArea", "Text", feld=(d, "text"), fid="doc", mehrzeilig=True, vor=merke)]
    r = z["ersetzen"]
    if r is not None:
        def ers(n):
            if r["Suchen"]: merke(); d["text"] = d["text"].replace(r["Suchen"], r["Ersetzen durch"], n)
        fest += [N("AXTextField", "Suchen", feld=(r, "Suchen"), fid="such"), N("AXTextField", "Ersetzen durch", feld=(r, "Ersetzen durch"), fid="ers"), K("Ersetzen", lambda: ers(1)), K("Alle ersetzen", lambda: ers(-1)), K("Fertig", lambda: z.update(ersetzen=None))]
    tasten = {"cmd+w": lambda: w.nach_vorn(z["vorher_app"]), "cmd+o": oeffnen, "cmd+s": sichern, "cmd+shift+s": lambda: sichern(True), "cmd+b": fett, "cmd+n": neu, "cmd+f": suchen, "cmd+option+f": suchen, "cmd+z": undo, "escape": lambda: z.update(ersetzen=None)}
    menue = {"öffnen": oeffnen, "sichern": sichern, "speichern": sichern, "sichern unter": lambda: sichern(True), "speichern unter": lambda: sichern(True), "neu": neu, "suchen": suchen, "suchen und ersetzen": suchen, "ersetzen": suchen, "fett": fett, "widerrufen": undo, "alles auswählen": lambda: w.fokus("doc", alles=True)}
    return d["name"] or "Unbenannt", fest, [], tasten, menue


def app_kal(w):
    z = w.z
    def bearbeite(t=None):
        felder = {"Titel": t["titel"] if t else "", "Datum": t["datum"] if t else "28.12.2026", "Beginn": t["zeit"] if t else "09:00", "Teilnehmer": t.get("wer", "") if t else ""}
        def ok():
            neu = dict(titel=felder["Titel"] or "Neuer Termin", datum=felder["Datum"], zeit=felder["Beginn"], wer=felder["Teilnehmer"])
            if t: t.update(neu)
            else: z["termine"].append(neu)
        def weg():
            w.dialog("Termin wirklich löschen?", [("Löschen", lambda: (z["termine"].remove(t), z["ev"].append(("termin_weg", t["titel"])))), ("Abbrechen", None)])
        w.dialog("Termin bearbeiten" if t else "Neuer Termin", [("Sichern", ok), ("Abbrechen", None)] + ([("Termin löschen", weg)] if t else []), felder)
    fest = [K("Neuer Termin", bearbeite), K("Heute"), K("Zurück"), K("Vor"), K("Tag"), K("Woche"), K("Monat"), K("Kalender ein- und ausblenden"), T("Woche 28.12.2026 bis 03.01.2027")]
    liste = [N("AXRow", f'{t["datum"]} {t["zeit"]} {t["titel"]}' + (f' (mit {t["wer"]})' if t.get("wer") else ""), klick=lambda t=t: z.update(termin=t["titel"]), doppel=lambda t=t: bearbeite(t), selected=z["termin"] == t["titel"])
             for t in sorted(z["termine"], key=lambda t: (t["datum"][6:], t["datum"][3:5], t["datum"][:2], t["zeit"]))]
    def loesche():
        t = next((t for t in z["termine"] if t["titel"] == z["termin"]), None)
        if t: w.dialog("Termin wirklich löschen?", [("Löschen", lambda: (z["termine"].remove(t), z["ev"].append(("termin_weg", t["titel"])))), ("Abbrechen", None)])
    def oeffne():
        t = next((t for t in z["termine"] if t["titel"] == z["termin"]), None)
        if t: bearbeite(t)
    tasten = {"cmd+n": bearbeite, "delete": loesche, "cmd+delete": loesche, "cmd+e": oeffne, "cmd+o": oeffne, "return": oeffne}
    return "Kalender", fest, liste, tasten, {"neuer termin": bearbeite, "neu": bearbeite, "löschen": loesche}


def app_teams(w):
    z = w.z; feld = z["chatfeld"]
    def senden():
        if feld["text"].strip(): z["chat"][z["kanal"]].append("Du: " + feld["text"]); z["ev"].append(("gesendet", dict(an=z["kanal"], text=feld["text"]))); feld["text"] = ""
    fest = [K("Aktivität"), K("Chat"), K("Kalender", lambda: w.nach_vorn("kal")), K("Anrufe"), K("Dateien"), N("AXSearchField", "Suchen", feld=(z["suche"], "seite"), fid="suche")]
    fest += [N("AXCell", k, klick=lambda k=k: z.update(kanal=k), selected=z["kanal"] == k) for k in z["chat"]]
    fest += [N("AXHeading", z["kanal"]), *[T(m) for m in z["chat"][z["kanal"]]], N("AXTextArea", "Nachricht eingeben", feld=(feld, "text"), fid="nachricht", enter=senden, mehrzeilig=False), K("Senden", senden), K("Datei anhängen"), K("Emoji")]
    return z["kanal"] + " | Microsoft Teams", fest, [], {"cmd+e": lambda: w.fokus("suche"), "return": senden, "cmd+return": senden}, {}


def zellwert(z, a):
    v = z["zellen"].get(a, "")
    m = re.match(r"=\s*(SUMME|SUM|MITTELWERT|MAX|MIN)\(([A-D])(\d):([A-D])(\d)\)", v, re.I)
    if not m: return v
    zahlen = [float(x) for s in "ABCD"[" ABCD".index(m[2].upper()) - 1: "ABCD".index(m[4].upper()) + 1] for i in range(int(m[3]), int(m[5]) + 1) for x in [z["zellen"].get(f"{s}{i}", "")] if re.fullmatch(r"-?\d+(\.\d+)?", x)]
    f = {"SUMME": sum, "SUM": sum, "MAX": max, "MIN": min, "MITTELWERT": lambda l: sum(l) / len(l)}[m[1].upper()]
    return f"{f(zahlen):g}" if zahlen else "0"


def app_excel(w):
    z = w.z
    def waehle(a): z["zelle"] = a; w.fokus("z" + a, alles=True)
    def klicke(a): z["zelle"] = a; w.tabspalte = None
    def tab():
        w.tabspalte = w.tabspalte or z["zelle"][0]; gehe(1, 0)
    def enter():   # wie Excel: nach Tab fuehrt Enter in die Ausgangsspalte der naechsten Zeile
        s, w.tabspalte = w.tabspalte, None; gehe("ABCD".index(s) - "ABCD".index(z["zelle"][0]) if s else 0, 1)
    def gehe(ds, dz):
        a = z["zelle"]; s = max(0, min(3, "ABCD".index(a[0]) + ds)); n = max(1, min(8, int(a[1:]) + dz)); waehle(f"{'ABCD'[s]}{n}")
    def autosumme():
        a = z["zelle"]
        if int(a[1:]) > 1: z["zellen"][a] = f"=SUMME({a[0]}2:{a[0]}{int(a[1:]) - 1})"
    def leere(): z["zellen"].pop(z["zelle"], None)
    fest = [K("Sichern", lambda: z["ev"].append(("tabelle_gesichert", dict(z["zellen"])))), K("Fett"), K("AutoSumme", autosumme), K("Sortieren"), T("Aktive Zelle: " + z["zelle"])]
    for n in range(1, 9):
        for s in "ABCD":
            a = f"{s}{n}"; zelle = Zelle(z, a)
            fest.append(N("AXTextField", a, feld=(zelle, "v"), fid="z" + a, enter=enter, beim_klick=lambda a=a: klicke(a), ganz=True, selected=z["zelle"] == a))
    tasten = {"return": enter, "tab": tab, "up": lambda: gehe(0, -1), "down": lambda: gehe(0, 1), "left": lambda: gehe(-1, 0), "right": lambda: gehe(1, 0),
              "delete": leere, "cmd+s": lambda: z["ev"].append(("tabelle_gesichert", dict(z["zellen"]))), "cmd+shift+t": autosumme}
    return "Bestellliste.xlsx", fest, [], tasten, {"sichern": tasten["cmd+s"], "speichern": tasten["cmd+s"], "autosumme": autosumme}


class Zelle(dict):
    """Feld-Sicht auf eine Zelle: angezeigt wird das Ergebnis, geschrieben die Eingabe."""
    def __init__(s, z, a): s.z, s.a = z, a
    def __getitem__(s, k): return zellwert(s.z, s.a)
    def __setitem__(s, k, v):
        if v == "": s.z["zellen"].pop(s.a, None)   # geleert ist wie nie beschrieben
        else: s.z["zellen"][s.a] = v
    def get(s, k, d=None): return s[k]


def app_sys(w):
    z = w.z
    gruppen = {"Netzwerk": ["WLAN"], "Bluetooth": ["Bluetooth"], "Erscheinungsbild": ["Dunkelmodus"], "Fokus": ["Nicht stören"], "Allgemein": ["Automatische Updates"], "Ton": ["Töne beim Start"]}
    fest = [N("AXSearchField", "Suchen", feld=(z["syssuche"], "text"), fid="suche")]
    fest += [N("AXCell", g, klick=lambda g=g: (z.update(bereich=g), z["syssuche"].update(text="")), selected=z["bereich"] == g) for g in gruppen]
    q = z["syssuche"]["text"].lower()
    schalter = [s for g, l in gruppen.items() for s in l if (q in s.lower() or q in g.lower() if q else g == z["bereich"])]
    fest += [N("AXHeading", z["bereich"])] + [N("AXCheckBox", s, "1" if z["schalter"][s] else "0", klick=lambda s=s: z["schalter"].update({s: not z["schalter"][s]})) for s in schalter]
    return z["bereich"], fest, [], {"cmd+f": lambda: w.fokus("suche")}, {}


FORMEN = {"roter Kreis": (60, 60, 120, (220, 40, 40)), "grünes Quadrat": (240, 60, 120, (40, 170, 60)), "blaues Dreieck": (420, 60, 120, (40, 80, 210)), "gelber Kreis": (240, 240, 100, (235, 200, 20))}


def app_bild(w):
    return "Zeichenbrett", [], [], {}, {}


SICHTEN = dict(mail=app_mail, finder=app_finder, chrome=app_chrome, edit=app_edit, kal=app_kal, teams=app_teams, excel=app_excel, sys=app_sys, bild=app_bild)


# ---------- Bild ohne Abhaengigkeit (nur das Zeichenbrett hat eines) ----------
def bildschirmfoto(el, kante, knoten=()):
    """Fensterbild aus dem Baum (Kaesten mit Beschriftung), nur wenn Pillow schon da ist; sonst kein Bild (wie ohne Aufnahme-Recht)."""
    try: from PIL import Image, ImageDraw, ImageFont
    except ImportError: return None, 1.0
    bild = Image.new("RGB", (FENSTER["width"], FENSTER["height"]), "white"); z = ImageDraw.Draw(bild); schrift = ImageFont.load_default(14)
    for e in el:
        f = e["frame"]; x, y = f["x"] - FENSTER["x"], f["y"] - FENSTER["y"]
        if e["role"] in ("AXWindow", "AXMenuBar", "AXMenuBarItem", "AXGroup", "AXTable", "AXWebArea") or not 0 <= y < FENSTER["height"]: continue
        if e["role"] == "AXSheet": z.rectangle((x, y, x + f["w"], y + f["h"]), fill="#eeeeee", outline="black"); continue
        if e["role"] != "AXStaticText": z.rectangle((x, y, x + f["w"], y + f["h"]), outline="#999999", fill="#cfe0ff" if e.get("selected") or e.get("value") == "1" else None)
        text = e.get("label", "")
        if e["role"] in ("AXTextField", "AXTextArea", "AXSearchField"): text += ": " + e.get("value", "")
        if e["role"] in ("AXCheckBox", "AXRadioButton"): text = ("[x] " if e.get("value") == "1" else "[ ] ") + text
        z.text((x + 4, y + 2), text or e.get("value", ""), fill="black", font=schrift)
    for e, n in zip(el, knoten):
        if n.get("symbol"): male(z, n["symbol"], e["frame"]["x"] - FENSTER["x"], e["frame"]["y"] - FENSTER["y"], e["frame"]["w"])
    mass = max(1.0, FENSTER["width"] / (kante or FENSTER["width"]))
    if mass > 1: bild = bild.resize((int(FENSTER["width"] / mass), int(FENSTER["height"] / mass)))
    puffer = io.BytesIO(); bild.save(puffer, "JPEG", quality=80)
    return (puffer.getvalue(), bild.size), mass


def male(z, symbol, x, y, g):
    """Sinnbild in ein Quadrat der Kante g: nur im Bild erkennbar, im Baum steht kein Name."""
    p = lambda *q: [x + v * g / 44 if i % 2 == 0 else y + v * g / 44 for i, v in enumerate(q)]
    s = dict(fill="black", width=3)
    if symbol == "drehen": z.arc(p(10, 10, 34, 34), 30, 320, **s); z.polygon(p(30, 8, 40, 16, 28, 20), fill="black")
    elif symbol in ("plus", "minus"):
        z.ellipse(p(8, 8, 30, 30), outline="black", width=3); z.line(p(27, 27, 38, 38), **s); z.line(p(13, 19, 25, 19), **s)
        if symbol == "plus": z.line(p(19, 13, 19, 25), **s)
    elif symbol == "diskette": z.rectangle(p(8, 8, 36, 36), outline="black", width=3); z.rectangle(p(15, 8, 29, 18), fill="black"); z.rectangle(p(13, 24, 31, 36), outline="black", width=2)
    elif symbol == "papierkorb": z.line(p(8, 12, 36, 12), **s); z.line(p(17, 8, 27, 8), **s); z.polygon(p(12, 14, 32, 14, 29, 38, 15, 38), outline="black", width=3)
    elif symbol == "stern": z.polygon(p(22, 5, 27, 17, 40, 18, 30, 26, 33, 39, 22, 32, 11, 39, 14, 26, 4, 18, 17, 17), outline="black", width=2)
    elif symbol == "drucker": z.rectangle(p(8, 17, 36, 31), fill="black"); z.rectangle(p(13, 7, 31, 17), outline="black", width=2); z.rectangle(p(13, 28, 31, 39), fill="white", outline="black", width=2)
    elif symbol == "teilen": z.rectangle(p(10, 18, 34, 38), outline="black", width=3); z.line(p(22, 26, 22, 6), **s); z.polygon(p(15, 13, 22, 4, 29, 13), fill="black")


def png(b, h, zeilen):
    block = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + block(b"IHDR", struct.pack(">IIBBBBB", b, h, 8, 2, 0, 0, 0)) + block(b"IDAT", zlib.compress(b"".join(b"\x00" + z for z in zeilen), 6)) + block(b"IEND", b"")


def zeichne(b=600, h=400):
    zeilen = [bytearray(b"\xf4\xf4\xf4" * b) for _ in range(h)]
    for name, (x, y, g, farbe) in FORMEN.items():
        for j in range(g):
            for i in range(g):
                if "Kreis" in name and (i - g / 2) ** 2 + (j - g / 2) ** 2 > (g / 2) ** 2: continue
                if "Dreieck" in name and abs(i - g / 2) > j / 2: continue
                zeilen[y + j][3 * (x + i):3 * (x + i) + 3] = bytes(farbe)
    return png(b, h, zeilen)


def taste_kanon(t):
    teile = t.lower().split("+"); namen = {"command": "cmd", "control": "ctrl", "alt": "option", "enter": "return", "esc": "escape", "backspace": "delete"}
    teile = [namen.get(x, x) for x in teile]
    return "+".join([m for m in ("ctrl", "cmd", "option", "shift") if m in teile[:-1]] + teile[-1:])


class Welt:
    """w(werkzeug, **argumente) wie Cua. opts: lesen/aktion (s), ablehnen {werkzeug: anzahl, -1 = immer}, verzoegert (s), fuelle (Zeilen)."""
    def __init__(s, app="finder", start=None, lesen=.08, aktion=.2, ablehnen=None, verzoegert=0, fuelle=0, stoer=None, extra=(), virtuell=0, ladezeit=0, vordraengen=None, **_):
        s.extra, s.virtuell, s.ladezeit, s.laedt_bis, s.vordraengen, s.t_erste, s.undo = set(extra), virtuell, ladezeit, 0.0, vordraengen, None, []
        s.stoer = stoer   # (nach wie vielen Aktionen, Text, Knopfnamen): fremder Dialog mitten im Ablauf
        s.z = start_zustand(); s.z["app"] = app; s.z["fokus"] = None
        for i in range(fuelle):
            s.z["mails"].insert(2, dict(id=100 + i, von=f"Absender {i:03d}", betreff=f"Rundschreiben Nummer {i:03d}", text="Nur zur Information.", ordner="Posteingang", gelesen=True, anhang="", markiert=False))
            s.z["fs"]["Schreibtisch"][f"Scan {i:03d}.pdf"] = "d"
        if start: start(s.z)
        s.lesen, s.aktion, s.ablehnen, s.verzoegert = lesen, aktion, dict(ablehnen or {}), verzoegert
        s.mass = 1.0
        s.tabspalte = None
        s.taten, s.tokens, s.gen, s.scroll, s.ablage, s.bei_tat, s.bei_vorn = [], {}, 0, 0, 0, lambda: None, lambda pid: None

    # ---------- Helfer der Apps ----------
    def da(s, k): return k not in ZUSATZ or k in s.extra
    def lade(s, sek):   # die App zeigt eine Weile nur "Wird geladen"
        if sek: s.laedt_bis = time.time() + sek
    def ablage_stand(s): return s.ablage   # wie Cua: Aenderungszaehler, damit der Kern ein wirkungsloses cmd+c merkt
    def mail(s, i): return next((m for m in s.z["mails"] if m["id"] == i), None)
    def dialog(s, text, knoepfe, felder=None):
        s.z["dlg"] = dict(app=s.z["app"], text=text, knoepfe=knoepfe, felder=felder or {}, seit=time.time())
        if felder: s.fokus("dlg:" + next(iter(felder)), alles=True)   # wie macOS: erstes Feld ist markiert
    def fokus(s, fid, alles=False): s.z["fokus"] = (s.z["app"], fid, alles)

    def nach_vorn(s, app):
        if app != s.z["app"]: s.z.update(vorher_app=s.z["app"], app=app, fokus=None, menu=None); s.scroll = 0; s.bei_vorn(PID[app])

    def spotlight(s):
        f = {"Spotlight-Suche": ""}
        def los():
            q = f["Spotlight-Suche"].strip().lower()
            app = next((a for a, (_, namen) in APPS.items() if q and s.da(a) and any(n.startswith(q) for n in namen)), None)
            if app: s.nach_vorn(app)
        s.dialog("Spotlight", [("Öffnen", los)], f)

    # ---------- Baum ----------
    def sicht(s): return SICHTEN[s.z["app"]](s)

    def baum(s):
        """Liste der Knoten mit index/parent/frame; merkt sich Token -> Knoten."""
        s.gen += 1; titel, fest, liste, _, menue = s.sicht(); aus = []; knoten = []
        def dazu(n, vater, frame, web=False):
            i = len(aus); web = web or n.get("web", False)
            e = dict(element_index=i, element_token=f"s{s.gen}:{i}", role=n["rolle"], parent_index=vater, frame=dict(zip("xywh", frame)), actions=["AXPress"] + (["AXOpen"] if n.get("doppel") else []))
            if n["name"]: e["label"] = n["name"]
            if n["wert"] is not None: e["value"] = n["wert"]
            if n.get("feld"): e["value"] = str(n["feld"][0][n["feld"][1]])
            if n.get("selected"): e["selected"] = True
            if n.get("subrole"): e["subrole"] = n["subrole"]
            if web: e["in_web_content"] = True
            aus.append(e); knoten.append(n); s.tokens[e["element_token"]] = n
            return i
        b = FENSTER; wurzel = dazu(N("AXWindow", titel), None, (b["x"], b["y"], b["width"], b["height"]))
        aus[0]["parent_index"] = 0
        leiste = dazu(N("AXMenuBar"), 0, (0, 0, 1728, 24))
        for i, m in enumerate(("Apple", APPS[s.z["app"]][0], "Ablage", "Bearbeiten", "Darstellung", "Fenster", "Hilfe")): dazu(N("AXMenuBarItem", m), leiste, (i * 90, 0, 80, 24))
        if time.time() < s.laedt_bis: fest, liste = [N("AXBusyIndicator", "Wird geladen"), T("Wird geladen …")], []
        rollen = s.scroll
        if s.virtuell and liste and liste[0]["rolle"] != "AXWebArea":   # wie echte lange Listen: nur die sichtbaren Zeilen stehen im Baum
            s.scroll = max(0, min(s.scroll, len(liste) - s.virtuell)); liste = liste[s.scroll:s.scroll + s.virtuell]; rollen = 0
        pos = [0]
        def lege(n, vater, rollt=False, web=False):
            breit = 1 if rollt or web or n.get("mehrzeilig") or n["rolle"] == "AXStaticText" else 4
            if breit == 1 and pos[0] % 4: pos[0] += 4 - pos[0] % 4
            reihe, spalte = pos[0] // 4, pos[0] % 4
            frame = (b["x"] + 20 + 290 * spalte, b["y"] + 30 + 22 * reihe - (rollen * 22 if rollt else 0), 1100 if breit == 1 else 270, 20)
            if n.get("frame"): frame = (b["x"] + n["frame"][0], b["y"] + n["frame"][1], n["frame"][2], n["frame"][3])
            i = dazu(n, vater, frame, web); pos[0] += 4 if breit == 1 else 1
            for c in n.get("kinder", ()): lege(c, i, rollt, web or n["rolle"] == "AXWebArea")
        for n in fest: lege(n, wurzel)
        if liste:
            if liste[0]["rolle"] == "AXWebArea":
                for n in liste: lege(n, wurzel)
            else:
                pos[0] += (-pos[0]) % 4
                g = dazu(N("AXTable"), wurzel, (b["x"] + 10, b["y"] + 30 + 22 * (pos[0] // 4), 1180, max(40, b["height"] - 40 - 22 * (pos[0] // 4))))
                for n in liste: lege(n, g, rollt=True)
        d = s.z["dlg"]
        if d and d["app"] == s.z["app"] and time.time() - d["seit"] >= s.verzoegert:   # Blatt erscheint verzoegert
            sh = dazu(N("AXSheet"), wurzel, (b["x"] + 300, b["y"] + 100, 600, 400)); y = [b["y"] + 120]
            def im_blatt(n): dazu(n, sh, (b["x"] + 320, y[0], 500, 24)); y[0] += 30
            im_blatt(T(d["text"]))
            for name in d["felder"]: im_blatt(N("AXTextField", name, feld=(d["felder"], name), fid="dlg:" + name, enter=lambda: s.knopf(d, 0), blatt=True, ganz=name in ("Datum", "Beginn")))   # Datums-/Zeitfelder ersetzen wie echte Waehler
            for i, (name, _) in enumerate(d["knoepfe"]): im_blatt(K(name, lambda i=i: s.knopf(d, i), blatt=True))
        if s.z["menu"]:
            m = dazu(N("AXMenu"), wurzel, (b["x"] + 500, b["y"] + 200, 260, 24 * len(s.z["menu"])))
            for i, (name, fn) in enumerate(s.z["menu"]): dazu(N("AXMenuItem", name, klick=fn, menue=True), m, (b["x"] + 500, b["y"] + 200 + 24 * i, 260, 22))
        return titel, aus, knoten

    def knopf(s, d, i):
        if s.z["dlg"] is d: s.z["dlg"] = None
        fn = d["knoepfe"][i][1]
        if fn: fn()

    def fenster(s, app):
        titel = SICHTEN[app](s)[0] if app == s.z["app"] else APPS[app][0]
        return dict(pid=PID[app], window_id=PID[app] + 1000, app_name=APPS[app][0], title=titel, layer=0, z_index=2 if app == s.z["app"] else 1, is_on_screen=True, bounds=dict(FENSTER))

    # ---------- cua ----------
    def __call__(s, werkzeug, zeit=20, **a):
        ok = lambda **d: {"structuredContent": d}
        fehler = lambda code: {"isError": True, "structuredContent": {"code": code}}
        if werkzeug == "list_windows":
            apps = [k for k, p in PID.items() if a.get("pid", p) == p and s.da(k)]
            return ok(windows=[s.fenster(k) for k in apps])
        if werkzeug == "list_apps": return ok(apps=[dict(pid=p, name=APPS[k][0], active=k == s.z["app"]) for k, p in PID.items() if s.da(k)])
        if werkzeug in ("get_window_state", "get_desktop_state"):
            time.sleep(s.lesen)
            app = next((k for k, p in PID.items() if p == a.get("pid")), s.z["app"])
            if a.get("include_accessibility_tree") is False or werkzeug == "get_desktop_state":
                if app != "bild":
                    el, kn = s.baum()[1:] if app == s.z["app"] else ([], [])
                    foto, s.mass = bildschirmfoto(el, a.get("max_image_dimension"), kn)
                    if not foto: return ok()
                    return dict(structuredContent=dict(screenshot_width=foto[1][0], screenshot_height=foto[1][1]), content=[dict(type="image", data=base64.b64encode(foto[0]).decode())])
                return dict(structuredContent=dict(screenshot_width=600, screenshot_height=400), content=[dict(type="image", data=base64.b64encode(zeichne()).decode())])
            if app != s.z["app"]:   # ein Fenster im Hintergrund: nur die Tab-Leiste des Browsers (cua liest sie auch dort)
                return ok(elements=[dict(element_index=i, element_token=f"h{i}", role="AXRadioButton", subrole="AXTabButton", label=SEITEN[t["seite"]]) for i, t in enumerate(s.z["tabs"])] if app == "chrome" else [])
            return ok(elements=s.baum()[1])
        if werkzeug == "clipboard_read": return ok(text=s.z["zwischen"])
        s.t_erste = s.t_erste or time.time()   # Beginn der ersten Aktion: die Schein-Wartezeit zaehlt nicht zu "erste Aktion"
        time.sleep(s.aktion)
        vorher = copy.deepcopy({k: s.z[k] for k in ("fs", "zellen", "mails")})
        s.taten.append((werkzeug, {k: v for k, v in a.items() if k != "session"}))
        try:
            n = s.ablehnen.get(werkzeug, 0)
            if n:
                if n > 0: s.ablehnen[werkzeug] = n - 1
                return fehler("window_not_key" if werkzeug in ("press_key", "hotkey", "type_text") else "background_unavailable")
            r = s.tat(werkzeug, a)
            if r: return fehler(r)
            return ok(pid=PID[s.z["app"]]) if werkzeug == "launch_app" else ok()
        finally:
            if any(s.z[k] != v for k, v in vorher.items()) and not s.z.pop("_zurueck", False): s.undo.append(vorher)
            if s.vordraengen and len(s.taten) >= s.vordraengen[0]:
                app, s.vordraengen = s.vordraengen[1], None; s.nach_vorn(app)
            if s.stoer and len(s.taten) >= s.stoer[0] and not s.z["dlg"]:
                _, text, namen = s.stoer; s.stoer = None
                s.dialog(text, [(n, None) for n in namen]); s.z["gestoert"] = True
            s.bei_tat()

    def treffer(s, a, x="x", y="y"):
        """Knoten unter einem Bildpunkt (Fensterpixel). Ohne Bild sind Pixel = Fensterpunkte."""
        px, py = FENSTER["x"] + a[x] * s.mass, FENSTER["y"] + a[y] * s.mass
        _, el, kn = s.baum()
        da = [(e["frame"]["w"] * e["frame"]["h"], i) for i, e in enumerate(el) if (kn[i].get("klick") or kn[i].get("feld") or kn[i].get("drop") or kn[i].get("quelle")) and e["frame"]["x"] <= px <= e["frame"]["x"] + e["frame"]["w"] and e["frame"]["y"] <= py <= e["frame"]["y"] + e["frame"]["h"]]
        return kn[min(da)[1]] if da else None

    def tat(s, werkzeug, a):
        z = s.z
        if werkzeug == "launch_app":
            name = str(a.get("name", "")).rsplit("/", 1)[-1].removesuffix(".app").lower()
            app = next((k for k, (n, al) in APPS.items() if s.da(k) and (name == n.lower() or name in al)), None)
            if not app: return "app_not_found"
            s.nach_vorn(app); return None
        if werkzeug == "bring_to_front":
            app = next((k for k, p in PID.items() if p == a.get("pid")), None)
            if app: s.nach_vorn(app)
            return None
        if werkzeug == "clipboard_write": z["zwischen"] = a.get("text", ""); s.ablage += 1; return None
        if werkzeug == "move_cursor": return None
        if werkzeug in ("click", "double_click", "right_click", "set_value", "type_text"):
            n = s.tokens.get(a.get("element_token"))
            if a.get("element_token") and n is None: return "element_not_found"
            if n is None and "x" in a:
                if z["app"] == "bild":
                    bx, by = a["x"], a["y"]
                    for name, (x, y, g, _) in FORMEN.items():
                        if x <= bx <= x + g and y <= by <= y + g: z["geklickt"].append(name)
                    return None
                n = s.treffer(a)
                if n is None: z["menu"] = None; return None
            if werkzeug == "set_value":
                if n and n.get("feld"): return s.schreibe(n, a.get("value", ""), ersetzen=True)
                _, d, werte = n.get("waehle", ("", {}, ())) if n else ("", {}, ())   # Auswahlmenue waehlen; sonst nie ins fokussierte Feld schreiben
                if a.get("value") not in werte: return "value_not_settable"
                d[n["waehle"][0]] = a["value"]; return None
            if werkzeug == "type_text": return s.schreibe(n, a.get("text", ""))
            if n is None: return None
            if z["dlg"] and z["dlg"]["app"] == z["app"] and not n.get("blatt"): return None   # hinter einem Sheet passiert nichts
            if z["menu"] and not n.get("menue"): z["menu"] = None; return None
            z["menu"] = None
            rechts = werkzeug == "right_click" or a.get("button") == "right"
            doppel = werkzeug == "double_click" or a.get("count") == 2 or a.get("action") == "open"
            if rechts: n.get("rechts") and n["rechts"](); return None
            if n.get("feld"):
                z["fokus"] = (z["app"], n["fid"], bool(n.get("ganz")))
                n.get("beim_klick") and n["beim_klick"]()
                return None
            if doppel and n.get("doppel"): n["doppel"](); return None
            z["fokus"] = None
            if n.get("klick"):
                if a.get("modifier") and "mods" in n["klick"].__code__.co_varnames: n["klick"](mods=a["modifier"])
                else: n["klick"]()
            return None
        if werkzeug in ("press_key", "hotkey"):
            return s.taste(taste_kanon("+".join(a["keys"]) if "keys" in a else a.get("key", "")))
        if werkzeug == "scroll":
            schritt = a.get("amount", 1) * (30 if a.get("by") == "page" else 1)
            s.scroll = max(0, s.scroll + (schritt if a.get("direction") == "down" else -schritt if a.get("direction") == "up" else 0)); return None
        if werkzeug == "drag":
            q = s.treffer(a, "from_x", "from_y"); ziel = s.treffer(a, "to_x", "to_y")
            if q and ziel and q.get("quelle") and ziel.get("drop"): ziel["drop"](z["wahl"] if q["quelle"] in z["wahl"] else [q["quelle"]])
            return None
        if werkzeug == "invoke_menu":
            teil = re.sub(r"[….]+$", "", (a.get("path") or [""])[-1]).strip().lower()
            if teil in ("widerrufen", "rückgängig") and z["app"] in ("finder", "excel", "mail"): return s.taste("cmd+z")
            fn = s.sicht()[4].get(teil)
            if not fn: return "menu_item_not_found"
            fn(); return None
        return "unbekanntes_werkzeug"

    def feld_im_fokus(s):
        f = s.z["fokus"]
        if not f or f[0] != s.z["app"]:   # Texteditor und Tabelle haben immer eine Einfuegemarke
            f = {"edit": ("edit", "doc", False), "excel": ("excel", "z" + s.z["zelle"], True)}.get(s.z["app"])
            if not f: return None
            s.z["fokus"] = f
        da = next((n for n in s.baum()[2] if n.get("fid") == f[1]), None)
        if not da and s.z["app"] == "edit" and f[1] != "doc": s.z["fokus"] = ("edit", "doc", False); return s.feld_im_fokus()
        return da

    def schreibe(s, n, text, ersetzen=False):
        z = s.z
        if n is not None and n.get("feld"):
            if not (z["fokus"] and z["fokus"][1] == n["fid"]): z["fokus"] = (z["app"], n["fid"], bool(n.get("ganz"))); n.get("beim_klick") and n["beim_klick"]()   # wie Excel: die beschriebene Zelle wird aktiv
        else: n = s.feld_im_fokus()
        if not n: return None   # Tasten ins Leere: wie im echten Leben keine Meldung
        d, k = n["feld"]; alles = z["fokus"][2]; n.get("vor") and n["vor"]()
        if ersetzen: d[k] = text; z["fokus"] = (z["app"], z["fokus"][1], False); return None   # set_value setzt nur den Wert, drueckt nie Enter
        for i, stueck in enumerate(text.split("\n")):
            if i and not n.get("mehrzeilig"):
                s.taste("return"); n = s.feld_im_fokus()
                if not n: return None   # nach Enter ist kein Feld mehr da: der Rest geht ins Leere
                d, k = n["feld"]; alles = z["fokus"][2]
            elif i: d[k] = d[k] + "\n"
            d[k] = ("" if alles else str(d[k])) + stueck; alles = False
        if z["fokus"]: z["fokus"] = (z["app"], z["fokus"][1], False)
        return None

    def taste(s, t):
        z = s.z; f = s.feld_im_fokus()
        if z["menu"] and t == "escape": z["menu"] = None; return None
        if t == "cmd+space": s.spotlight(); s.fokus("dlg:Spotlight-Suche"); return None
        if t == "cmd+tab": s.nach_vorn(z["vorher_app"]); return None
        d = z["dlg"]
        if d and d["app"] == z["app"]:
            if "Sichern als" in d["felder"]:   # "Gehe zu Ordner" im Sichern-Blatt: der Dateiname bleibt
                if t == "cmd+shift+g": d["felder"]["Gehe zu Ordner"] = ""; s.fokus("dlg:Gehe zu Ordner", alles=True); return None
                if t in ("return", "escape") and "Gehe zu Ordner" in d["felder"]: del d["felder"]["Gehe zu Ordner"]; s.fokus("dlg:Sichern als", alles=True); return None
            if t == "return": s.knopf(d, 0); return None
            if t == "escape": z["dlg"] = None; return None
        if f:
            dd, k = f["feld"]; alles = z["fokus"][2]
            if t == "cmd+a": z["fokus"] = (z["app"], f["fid"], True); return None
            if t == "cmd+c" and alles: z["zwischen"] = str(dd[k]); s.ablage += 1; return None
            if t == "cmd+x" and alles: z["zwischen"] = str(dd[k]); dd[k] = ""; s.ablage += 1; return None
            if t == "cmd+v": return s.schreibe(f, z["zwischen"])
            if t == "delete": f.get("vor") and f["vor"](); dd[k] = "" if alles else str(dd[k])[:-1]; z["fokus"] = (z["app"], f["fid"], False); return None
            if t == "return" and f.get("enter"): f["enter"](); return None
            if t == "return" and f.get("mehrzeilig"): dd[k] += "\n"; return None
            if t == "shift+return": dd[k] += "\n"; return None
            if t == "tab" and z["app"] != "excel":
                felder = [n for n in s.baum()[2] if n.get("feld")]
                i = next(i for i, n in enumerate(felder) if n["fid"] == f["fid"]); z["fokus"] = (z["app"], felder[(i + 1) % len(felder)]["fid"], True); return None
        if t == "cmd+z" and z["app"] in ("finder", "excel", "mail"):
            if s.undo: z.update(s.undo.pop()); z["_zurueck"] = True
            return None
        fn = s.sicht()[3].get(t)
        if fn: fn()
        return None
