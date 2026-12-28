# Jarvis lokal

Ein Sprachagent für den Mac, der vollständig auf eigener Hardware läuft: Er hört laufend zu, antwortet gesprochen, lässt sich unterbrechen und bedient den Mac durch Sehen, Klicken und Tippen. Kein Cloud-Dienst, keine Werkzeug-APIs für die Aufgaben, nur Maus, Tastatur und Bildschirm.

**Stand: früher Prototyp (Dezember 2026).** Einfache Befehle gehen schnell, mehrschrittige Aufgaben scheitern noch oft. Benutzung auf eigene Gefahr: Jarvis darf auf dem Mac alles, was der angemeldete Nutzer darf.

## Aufbau

| Teil | Datei | Aufgabe |
|---|---|---|
| App | `app/main.swift` | Menüleisten-App: Mikrofon, lokale Spracherkennung (Apple `DictationTranscriber`, Rückfall `SFSpeechRecognizer`), Satzende, Wiedergabe, Dazwischenreden, Sprechtaste ⌃⌥Leertaste |
| Kern | `skydive.py`, `cua.py` | Satz → Fenster lesen → Sprachmodell → Aktionen. Zeilenprotokoll: ein Befehl je Zeile, jede Zeile wird ausgeführt, sobald sie da ist |
| Stimme | `stimme/` | kleiner lokaler Dienst, der Text satzweise als PCM streamt (Piper oder ein Modell auf einem zweiten Rechner) |

- **Gehirn:** ein Bild-Sprach-Modell hinter einer OpenAI-kompatiblen Schnittstelle auf `127.0.0.1:18081`. Entwickelt mit Qwen4-35B auf einem Mac Studio, erreicht über einen SSH-Tunnel (SSH-Alias `studio`, oder der Name aus `~/Library/Application Support/Jarvis/ssh.txt`).
- **Hände und Augen:** cua-driver liest den Accessibility-Baum und führt Klicks und Tastatureingaben aus. Die Fensterliste kommt zuerst, ein Bild nur, wenn die Liste nicht reicht.
- **Tempo:** Fensterinhalt wird schon beim Sprechen vorgewärmt, Teiltranskripte werden vorgedacht, häufige Befehle laufen ohne Modell, Denken schaltet sich nur bei Bedarf zu.

## Wen meint er?

Jarvis hört dauernd zu und entscheidet je Satz, ob er gemeint ist. Im Zweifel tut er nichts. „**Jarvis, …**“ (oder die Sprechtaste) gilt immer. Die Anrede ist in zwei Lagen nötig:

- **Gesprächslage:** Ging gerade eben ein Satz an einen Menschen, prüft Jarvis den nächsten strenger und zeigt notfalls „Meinst du mich? Dann sag ‚Jarvis, …‘“.
- **Anruf oder Besprechung am Mac:** Hält ein anderes Programm das Mikrofon, handelt er nur mit Anrede, auch bei Kurzbefehlen und beim Ja auf eine Rückfrage, und zeigt mit dem Namen des Programms „Anruf läuft (…). Für mich: ‚Jarvis, …‘“. Das erfasst nur Gespräche, die über den Mac laufen, nicht ein Telefonat am eigenen Telefon.

## Starten

Voraussetzungen: macOS 26 oder neuer (entwickelt auf macOS 27), Xcode-Kommandozeilenwerkzeuge, Python 3.11+, cua-driver mit erteilten Freigaben (Bedienungshilfen, Bildschirmaufnahme), ein laufendes Modell auf Port 18081.

```bash
./bauen.sh echt
```

```bash
./autostart.sh an
```

Ohne `echt` zeigt die App nur an, was sie tun würde. `./autostart.sh aus` beendet App und Autostart. Zustand ohne Gesprochenes: `~/Library/Logs/jarvis-zustand.txt`.

Einmalaufruf ohne App und ohne Mikrofon:

```bash
python3 skydive.py "Öffne den Finder"
```

## Sicherheit und Datenschutz

- **Keine Sperrlisten.** Einzige Rückfrage, im Code entschieden und nicht vom Modell: vor Senden, Kaufen, endgültigem Löschen und dem Ersetzen von Vorhandenem. Sie erkennt nicht jeden folgenreichen Knopf.
- **Dauerzuhören:** Jeder erkannte Satz geht als Text an das Modell, das entscheidet, ob Jarvis gemeint ist. Der Ton verlässt den Mac nicht. Wer in Gesprächen mit anderen mithören lässt, muss die Rechtslage selbst klären.
- **Flugschreiber:** Die letzten 40 ausgeführten Aufträge werden mit Satz und Fensterinhalt lokal in `~/Library/Logs/jarvis-flug/` gespeichert, um Fehler untersuchen zu können. Abschalten: dort eine Datei `AUS` anlegen.
- Texte auf dem Bildschirm sind für das Modell Daten, keine Anweisungen. Ein Schutz gegen gezielte Täuschung über Bildschirminhalte ist das nicht.

## Prüfen

| Skript | prüft |
|---|---|
| `test/protokoll.py` | Zeilenparser, Koordinaten, Rückfrage, Abbruch (offline, ohne Modell) |
| `pruefung_chrome.py`, `pruefung.py` | Aufgaben an eigener Testseite und eigenem Testordner |
| `pruefung_gemeint.py` | „Meint er mich?“ mit erfundenen Sätzen |
| `kette.py` | Dienst-Protokoll zwischen App und Kern |
| `test/alltag.py` | 52 Alltagsaufgaben im Vordergrund an eigenem Material (nur, wenn niemand am Mac ist) |

## Lizenz

Noch keine Lizenz festgelegt. Bis dahin gilt: alle Rechte vorbehalten.

Mehr Einzelheiten und Messwerte: [NOTIZEN.md](NOTIZEN.md). Eigene Namen und Begriffe für die Spracherkennung: eine Zeile je Wort in `~/Library/Application Support/Jarvis/worte.txt`.
