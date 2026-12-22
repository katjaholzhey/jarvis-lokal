"""Misst EINEN Studio-Kandidaten (ein Prozess je Modell = danach entladen). Aufruf auf dem Studio: probe.py <name> <nr>"""
import json, subprocess, sys, time, wave, os
import motoren
from norm import norm
from pruefsaetze import PROBE, KURZ, LANG

name, nr = sys.argv[1], sys.argv[2]
import mlx.core as mx
t = time.perf_counter(); rate, sprich = motoren.lade(name); laden = time.perf_counter() - t
for _ in sprich("Bereit."): pass
erg = {"name": name, "nr": nr, "laden": round(laden, 2), "rate": rate}
for schluessel, text in (("kurz", KURZ), ("lang", LANG), ("probe", PROBE)):
    mx.random.seed(1)
    t = time.perf_counter(); erst = None; pcm = b""; n = 0
    for b in sprich(norm(text)):
        erst = erst or time.perf_counter() - t; pcm += b; n += 1
    ganz = time.perf_counter() - t; dauer = len(pcm) / 2 / rate
    erg[schluessel] = {"erst": round(erst, 3), "ganz": round(ganz, 3), "audio": round(dauer, 2), "rtf": round(ganz / dauer, 2), "bloecke": n}
    if schluessel == "probe":
        with wave.open(f"{nr}-{name}.wav", "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
erg["mlx_spitze_gb"] = round(mx.get_peak_memory() / 1e9, 2)
erg["prozess_top"] = subprocess.run(["top", "-l", "1", "-pid", str(os.getpid()), "-stats", "mem"], capture_output=True, text=True).stdout.split()[-1]
print("ERG " + json.dumps(erg))
