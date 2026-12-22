"""Nur Zaehler und Zeiten, keine Inhalte, kein Modell, nichts wird angefasst: Wie gut und wie schnell sind offene Apps lesbar?"""
import time
import skydive as S

s = S.Skydive(False, aus=lambda d: None)
for app in ("Microsoft Outlook", "Microsoft Teams", "Claude", "Finder"):
    f = [w for w in s.fensterliste(on_screen_only=False) if w["app_name"] == app and w["layer"] == 0 and w["bounds"]["height"] > 300]
    if not f: print(f"{app:18} kein Fenster offen"); continue
    w = max(f, key=lambda w: w["bounds"]["width"] * w["bounds"]["height"]); s.fenster = lambda w=w: w; s.ids.clear()
    try:
        t = time.time(); v = s.blick()
        print(f"{app:18} {len(v.zeilen)} Zeilen, {len(v.text)} Zeichen, lesen {time.time() - t:.2f}s, {'mit Bild' if v.bild else 'nur Liste'}{', Dialog' if v.dialog is not None else ''}")
    except Exception as e: print(f"{app:18} {type(e).__name__}")
