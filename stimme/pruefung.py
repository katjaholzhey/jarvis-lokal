"""Startet den Dienst (eigene Ports), misst Zeit bis zum ersten PCM-Byte, prueft Abbruch und den Studio-Weg
(gegen ein Schein-Studio auf 127.0.0.1). Spielt nichts ab."""
import json, os, socket, subprocess, sys, threading, time, http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pruefsaetze import KURZ, LANG

PORT, STUDIO_PORT = 8792, 8793
TON = b"\x01\x00" * 48000                      # 96000 Byte vom Schein-Studio
aufgelegt = threading.Event()

def ruf(methode, pfad, text=None, port=PORT):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    c.request(methode, pfad, json.dumps({"text": text}) if text else None)
    return c, c.getresponse()

def bereit(port=PORT):
    c, r = ruf("GET", "/bereit", port=port); d = json.load(r); c.close(); return d

def miss(text):
    t = time.perf_counter(); c, r = ruf("POST", "/sag", text)
    r.read(2); erst = time.perf_counter() - t
    n = 2 + len(r.read()); ganz = time.perf_counter() - t; c.close()
    return erst, ganz, n / 2 / int(r.headers["X-Rate"])

class Schein(BaseHTTPRequestHandler):
    """Studio-Ersatz; der Text der Anfrage waehlt das Verhalten."""
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def do_POST(self):
        fall = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["text"]
        self.close_connection = True
        if fall == "tot": return
        if fall == "haengt":
            if self.connection.recv(1) == b"": aufgelegt.set()   # Ende = der Dienst hat aufgelegt
            return
        if fall == "spaet": time.sleep(2.5)
        self.send_response(200); self.send_header("X-Rate", "24000"); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
        for i, teil in enumerate((TON[:48000], TON[48000:])):
            if i and fall == "pause": time.sleep(2.5)
            if i and fall == "schnitt": return                  # ohne Chunked-Ende zu
            self.wfile.write(b"%x\r\n%s\r\n" % (len(teil), teil))
        self.wfile.write(b"0\r\n\r\n")

def starte(port, **env):
    p = subprocess.Popen([sys.executable, str(Path(__file__).with_name("dienst.py"))],
                         env={**os.environ, "SKYDIVE_TTS_PORT": str(port), **env}, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE if env else None, text=True)
    zeile = next((z for z in p.stdout if z.startswith("bereit")), None)   # mlx schreibt vorher eigene Zeilen
    assert zeile, "Dienst beendet, bevor er bereit war"
    return p, zeile.strip()

def hole(text, port):
    t = time.perf_counter(); c, r = ruf("POST", "/sag", text, port)
    try: daten, ganz = r.read(), True
    except http.client.IncompleteRead as e: daten, ganz = e.partial, False
    c.close()
    return r.status, r.headers["X-Motor"], len(daten), ganz, time.perf_counter() - t

def pruefe_studio():
    schein = ThreadingHTTPServer(("127.0.0.1", STUDIO_PORT), Schein)
    threading.Thread(target=schein.serve_forever, daemon=True).start()
    env = {"SKYDIVE_TTS_MOTOR": "chatterbox-8bit", "SKYDIVE_STUDIO_WARTEN": "4",
           "SKYDIVE_STUDIO_TTS": f"http://127.0.0.1:{STUDIO_PORT}"}
    p, _ = starte(PORT + 2, **env)
    try:
        for fall, motor, laenge, voll in (("gut", "chatterbox-8bit", 96000, True), ("spaet", "chatterbox-8bit", 96000, True),
                                          ("pause", "chatterbox-8bit", 96000, True), ("schnitt", "chatterbox-8bit", 48000, False),
                                          ("tot", "piper", None, True), ("haengt", "piper", None, True)):
            aufgelegt.clear()
            status, m, n, ganz, dt = hole(fall, PORT + 2)
            assert (status, m, ganz) == (200, motor, voll) and (n == laenge if laenge else n > 1000), (fall, status, m, n, ganz)
            print(f"Studio '{fall}': {m}, {n} Byte, {'vollständig' if ganz else 'Abbruch erkannt'}, {dt:.2f} s")
        aufgelegt.clear()                        # Client legt auf, waehrend das Studio noch nichts geliefert hat
        k = socket.create_connection(("127.0.0.1", PORT + 2)); d = b'{"text": "haengt"}'
        k.sendall(b"POST /sag HTTP/1.1\r\nContent-Length: %d\r\n\r\n%s" % (len(d), d)); time.sleep(0.5)
        t = time.perf_counter(); k.close()
        assert aufgelegt.wait(2), "Studio-Verbindung bleibt nach Abbruch offen"
        print(f"Studio: Auflegen während des Wartens dort nach {(time.perf_counter() - t) * 1000:.0f} ms angekommen")
        schein.shutdown(); schein.server_close()
        status, m, n, ganz, dt = hole("Alles klar.", PORT + 2)
        assert (status, m, ganz) == (200, "piper", True) and n > 1000
        print(f"Studio nicht erreichbar: piper, {dt:.2f} s")
    finally:
        p.terminate(); fehler = p.communicate(timeout=5)[1]
    assert fehler.count("kein vollstaendiger Ton") == 4 and "Traceback" not in fehler, fehler   # schnitt, tot, haengt, weg

t = time.perf_counter(); p, zeile = starte(PORT)
try:
    print(f"Start bis bereit: {time.perf_counter() - t:.2f} s ({zeile})")
    for name, text in (("kurz (5 Wörter)", KURZ), ("lang (12 Wörter)", LANG)):
        werte = sorted(miss(text) for _ in range(5))
        erst, ganz, dauer = werte[2]
        print(f"{name}: erstes PCM-Byte {erst:.3f} s (Median 5, max {werte[-1][0]:.3f}), fertig {ganz:.3f} s, Audio {dauer:.2f} s")
        assert dauer > 1
    # Abbruch: 20 Saetze anfordern, nach dem ersten Byte auflegen
    vor = bereit()
    c, r = ruf("POST", "/sag", (LANG + " ") * 20); r.read(2); r.close(); c.close()
    t = time.perf_counter()
    while (d := bereit())["rechnet"] or d["abbrueche"] == vor["abbrueche"]:
        assert time.perf_counter() - t < 3, "rechnet nach Abbruch weiter"; time.sleep(0.01)
    nach = bereit(); dt = time.perf_counter() - t
    fertig = nach["stuecke"] - vor["stuecke"]
    assert nach["abbrueche"] == vor["abbrueche"] + 1 and fertig <= 3, (vor, nach)
    print(f"Abbruch: Rechnen endet {dt * 1000:.0f} ms nach dem Auflegen, {fertig} von 40 Teilstücken gerechnet")
    print(f"Danach erstes Byte: {miss(KURZ)[0]:.3f} s")
    # Client liest nicht und legt nicht auf: der naechste Satz darf nicht haengen
    k = socket.socket(); k.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096); k.connect(("127.0.0.1", PORT))
    d = json.dumps({"text": (LANG + " ") * 20}).encode()
    k.sendall(b"POST /sag HTTP/1.1\r\nContent-Length: %d\r\n\r\n%s" % (len(d), d)); time.sleep(0.3)
    t = time.perf_counter(); miss(KURZ); dt = time.perf_counter() - t; k.close()
    assert dt < 30, dt
    print(f"Nicht lesender Client: nächster Satz fertig nach {dt:.2f} s")
    assert hole("a " * 2001, PORT)[0] == 413
    ohne = "wir testen einen langen text ohne satzzeichen " * 20
    erst, ganz, _ = miss(ohne)
    print(f"Ohne Satzzeichen ({len(ohne)} Zeichen): erstes PCM-Byte {erst:.3f} s, fertig {ganz:.2f} s")
    assert erst < 2
    pruefe_studio()
    print("ok")
finally:
    p.terminate(); p.wait(5)
