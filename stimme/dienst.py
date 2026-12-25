"""Sprachdienst auf 127.0.0.1. POST /sag {"text": "..."} -> rohes PCM 16 bit mono (chunked), Header X-Rate, X-Motor.
GET /bereit. Motor: motor.txt (Neustart noetig). Studio-Motor: wird an SKYDIVE_STUDIO_TTS weitergereicht (falls dort
ein Dienst laeuft, siehe STUDIO.md); kommt von dort kein Ton, spricht Piper. Bricht der Ton mittendrin ab, fehlt das
Chunked-Ende (Client: IncompleteRead). Verbindungsabbruch = nach dem laufenden Teilstueck/Block Schluss."""
import glob, http.client, importlib.util, json, os, queue, select, socket, sys, threading, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import motoren
from norm import norm, teile

PORT = int(os.environ.get("SKYDIVE_TTS_PORT", 8791))
STUDIO_URL = urllib.parse.urlsplit(os.environ.get("SKYDIVE_STUDIO_TTS", "http://127.0.0.1:18791"))
VERBINDEN = 2                                    # s: ist der Studio-Dienst ueberhaupt da?
WARTEN = float(os.environ.get("SKYDIVE_STUDIO_WARTEN", 30))   # s: je Lesen, inkl. Warteschlange und Rechnen
sperre = threading.Lock()                       # immer nur eine Synthese, NIE waehrend des Sendens gehalten
stand = {"rechnet": False, "stuecke": 0, "abbrueche": 0}
gemerkt = {}                                     # kurze Saetze ("Erledigt.", Rueckfragen): Text -> (rate, PCM), nur im Speicher

def weg(conn):
    try:
        return bool(select.select([conn], [], [], 0)[0]) and not conn.recv(1, socket.MSG_PEEK)
    except OSError:
        return True

def lokal(stuecke, conn):
    """Quelle: erst die Rate, dann PCM-Bloecke."""
    def quelle(halt, offen):
        yield rate
        with sperre:
            stand["rechnet"] = True
            try:
                for stueck in stuecke:
                    if halt.is_set() or weg(conn): return
                    bloecke = sprich(stueck)
                    for pcm in bloecke:
                        if halt.is_set() or weg(conn): bloecke.close(); return
                        yield pcm
                    stand["stuecke"] += 1
            finally:
                stand["rechnet"] = False
    return quelle

def studio(text):
    """Quelle: derselbe Dienst auf dem Studio. Fehler (auch abgeschnittener Ton) werden geworfen."""
    def quelle(halt, offen):
        c = http.client.HTTPConnection(STUDIO_URL.hostname, STUDIO_URL.port, timeout=VERBINDEN)
        try:
            c.connect(); c.sock.settimeout(WARTEN); offen.append(c.sock)
            if halt.is_set(): return
            c.request("POST", "/sag", json.dumps({"text": text}))
            with c.getresponse() as r:
                if r.status != 200: raise http.client.HTTPException(r.status)
                yield int(r.headers["X-Rate"])
                while pcm := r.read1(8192): yield pcm
        finally:
            c.close()
    return quelle

class Anfrage(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"               # fuer chunked
    timeout = 120                               # s: ein Client, der gar nicht mehr liest, wird getrennt

    def log_message(self, *a): pass             # nichts Gesprochenes protokollieren

    def antworte(self, code, obj):
        d = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(d))); self.send_header("Connection", "close")
        self.end_headers(); self.wfile.write(d)

    def kopf(self, rate, motor):
        self.send_response(200); self.send_header("Content-Type", "audio/L16")
        self.send_header("X-Rate", str(rate)); self.send_header("X-Motor", motor)
        self.send_header("Transfer-Encoding", "chunked"); self.send_header("Connection", "close")
        self.end_headers()

    def do_GET(self):
        if self.path != "/bereit": return self.antworte(404, {})
        self.antworte(200, {"motor": MOTOR, "laeuft": laeuft, "rate": rate, **stand})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            assert self.path == "/sag" and 0 < n <= 20000
            text = str(json.loads(self.rfile.read(n))["text"])
            stuecke = teile(norm(text))
            assert stuecke
        except Exception:
            return self.antworte(400, {"fehler": 'POST /sag {"text": "..."}'})
        if len(text) > 4000: return self.antworte(413, {"fehler": "Text laenger als 4000 Zeichen"})
        if text in gemerkt: self.liefere(lambda halt, offen: iter(gemerkt[text]), MOTOR); return
        if MOTOR != laeuft and self.liefere(studio(text), MOTOR, text): return
        if not self.liefere(lokal(stuecke, self.connection), laeuft, text):
            self.antworte(500, {"fehler": "Synthese fehlgeschlagen"})

    def liefere(self, quelle, motor, neu=None):
        """Quelle in eigenem Thread rechnen/lesen, hier senden. False = kein Ton und nichts gesendet."""
        block, halt, offen = queue.Queue(), threading.Event(), []   # ponytail: unbegrenzt, Text ist auf 4000 begrenzt

        def fuelle():
            try:
                for x in quelle(halt, offen): block.put(x)
                block.put(None)
            except Exception as e:
                block.put(e)

        def schluss():
            stand["abbrueche"] += 1; halt.set()
            for s in offen:                      # weckt ein haengendes Lesen; dort hoert damit auch das Rechnen auf
                try: s.shutdown(socket.SHUT_RDWR)
                except OSError: pass

        threading.Thread(target=fuelle, daemon=True).start()
        rate_, gesendet, ton = None, False, []
        try:
            while True:
                try: x = block.get(timeout=0.1)
                except queue.Empty: x = b""
                if weg(self.connection): schluss(); return True
                if isinstance(x, Exception) or (x is None and not gesendet):   # nur die Fehlerart, nie den Text
                    print(f"{motor}: kein vollstaendiger Ton ({type(x).__name__})", file=sys.stderr, flush=True)
                    return gesendet              # ohne Chunked-Ende: Client sieht den Abbruch
                if x is None:
                    self.wfile.write(b"0\r\n\r\n")
                    if neu and len(neu) <= 60 and motor == MOTOR:   # den Rueckfall nie behalten, sonst bliebe es bei Piper
                        if len(gemerkt) >= 32: gemerkt.pop(next(iter(gemerkt)))
                        gemerkt[neu] = (rate_, b"".join(ton))
                    return True
                if rate_ is None and x: rate_ = x; continue
                if not x: continue
                if not gesendet: self.kopf(rate_, motor); gesendet = True
                self.wfile.write(b"%x\r\n%s\r\n" % (len(x), x)); ton.append(x)
        except OSError:                          # aufgelegt oder liest nicht mehr
            schluss(); return True

if __name__ == "__main__":
    MOTOR = os.environ.get("SKYDIVE_TTS_MOTOR") or (motoren.HIER / "motor.txt").read_text().strip()
    mlx = importlib.util.find_spec("mlx_audio") is not None
    assert MOTOR == "piper" or MOTOR in motoren.STUDIO, f"unbekannter Motor in motor.txt: {MOTOR}"
    laeuft = MOTOR if (mlx and MOTOR != "piper") else "piper"
    if laeuft == "piper" and importlib.util.find_spec("piper_tts") is None:
        py = [p for p in glob.glob(os.path.expanduser("~/.hermes/installs/*/environments/*/venv/bin/python"))
              if glob.glob(p.rsplit("/bin/", 1)[0] + "/lib/python*/site-packages/piper_tts")]
        assert py and sys.executable != py[0], "kein Python mit piper_tts gefunden"
        os.execv(py[0], [py[0], *sys.argv])
    rate, sprich = motoren.lade(laeuft)
    for _ in sprich("Bereit."): pass             # stumm vorwaermen
    print(f"bereit: {laeuft} auf 127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Anfrage).serve_forever()
