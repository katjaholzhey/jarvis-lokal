"""Ganze Kette ueber das Dienst-Protokoll am eigenen Testfenster (Chrome, im Hintergrund), ohne Mikrofon und ohne Ton. kette.py"""
import json, queue, subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0, "test")
import aufbau, skydive as S
from cua import Cua

S.tunnel(); aufbau.fenster(Cua(), "Testseite")
p = subprocess.Popen([sys.executable, "-u", "skydive.py", "--dienst", "--echt", "--fenster", "Testseite"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
q = queue.Queue(); threading.Thread(target=lambda: [q.put(json.loads(z)) for z in p.stdout], daemon=True).start()
rein = lambda z: (p.stdin.write(z + "\n"), p.stdin.flush())
erg = []


def bis(schluessel, sek=30):
    da = []; ende = time.time() + sek
    while time.time() < ende:
        try: d = q.get(timeout=max(.01, ende - time.time()))
        except queue.Empty: break
        da.append(d)
        if schluessel in d: break
    return da


def pruefe(name, ok, info=""):
    erg.append(bool(ok)); print(f"{'RICHTIG' if ok else 'FALSCH '} {name} {info}", flush=True)


def satz(text, teil=True, ende="fertig"):
    """Wie die App: start, waehrend des Sprechens teil, dann text."""
    rein("start"); time.sleep(.8)
    if teil: rein("teil " + text); time.sleep(.8)
    t = time.time(); rein("text " + text); da = bis("aktion" if ende == "aktion" else ende); return da, time.time() - t


pruefe("bereit", bis("status")[-1] == {"status": "bereit"})
rein("frei aus")
for n, teil in (("mit teil", True), ("ohne teil", False)):
    da, _ = satz(f"klick auf {'Übersicht' if teil else 'Kalender'}", teil); f = da[-1]
    pruefe(n, "fertig" in f and any("aktion" in d for d in da), f"erste Aktion {f.get('ms_erste_aktion')} ms, gesamt {f.get('ms_gesamt')} ms")
da, _ = satz("kauf jetzt", ende="frage"); pruefe("frage vor Kaufen", "frage" in da[-1])
rein("text nein"); da = bis("fertig"); pruefe("nein -> nicht gekauft", not any(d.get("aktion", "").startswith("klick Jetzt") for d in da))
rein("rueckfrage aus"); da, _ = satz("klick auf Senden", teil=False); pruefe("rueckfrage aus -> ohne Frage", any(d.get("aktion") == "klick Senden" for d in da) and not any("frage" in d for d in da)); rein("rueckfrage an")
rein("frei an"); time.sleep(.2)
rein("text Hast du schon gegessen"); pruefe("Gespraech ignoriert", bis("ignoriert")[-1] == {"ignoriert": True})
da, _ = satz("klick auf den Knopf Hilfe"); pruefe("freies Zuhoeren, gemeint", any(d.get("aktion") == "klick Hilfe" for d in da), f"erste Aktion {da[-1].get('ms_erste_aktion')} ms")
rein("gesprochen")
rein("frei aus"); rein("text Klick nacheinander auf Auftrag Birne, Auftrag Kirsche, Auftrag Pflaume, Übersicht und Kalender"); bis("aktion"); t = time.time(); rein("stopp"); da = bis("fertig")
pruefe("stopp", "fertig" in da[-1] and sum("aktion" in d for d in da) == 0, f"Ende {int((time.time() - t) * 1000)} ms nach stopp")
p.stdin.close(); p.wait(40)
print(sum(erg), "/", len(erg))
