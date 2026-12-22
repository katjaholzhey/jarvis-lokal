"""Sprachmotoren. lade(name) -> (rate, sprich) ; sprich(text) liefert PCM-Bloecke (16 bit mono).
piper laeuft auf dem MacBook, alle anderen auf dem Studio (mlx_audio, Python aus ~/ki-vision/venv)."""
import glob, os
from pathlib import Path

HIER = Path(__file__).parent
MODELLE = Path.home() / ".mtplx/models"
STUDIO = {"chatterbox": "chatterbox-multilingual-v3", "chatterbox-8bit": "chatterbox-8bit",
          "qwen3-0.6b": "Qwen3-TTS-12Hz-0.6B-Base-bf16", "qwen3-1.7b": "Qwen3-TTS-12Hz-1.7B-Base-bf16",
          "voxcpm2": "VoxCPM2-bf16"}
STREAMT = {"qwen3-0.6b", "qwen3-1.7b"}   # nur diese liefern Ton, bevor das Teilstueck fertig ist
# Referenz fuer die Klonmodelle: synthetisch (Piper Thorsten), keine echte Person.
REF_TEXT = ("Guten Tag. Ich bin dein Assistent am Rechner. Ich öffne Programme, lese Fenster "
            "und sage dir kurz, was ich getan habe.")

def lade(name):
    if name == "piper":
        from piper_tts import PiperVoice
        v = PiperVoice.load(Path.home() / ".hermes/cache/piper-voices/de_DE-thorsten-high.onnx")
        # Aussprache: Piper liest "Outlook" deutsch (Whisper verstand "Udo"); weitere Woerter hier ergaenzen.
        return v.config.sample_rate, lambda t: (c.audio_int16_bytes for c in v.synthesize(t.replace("Outlook", "Autluk")))
    os.environ.setdefault("HF_HUB_OFFLINE", "1")   # nichts nachladen
    import numpy as np
    from mlx_audio.tts.utils import load
    from mlx_audio.utils import load_audio
    m = load(MODELLE / f"mlx-community--{STUDIO[name]}")
    ref = str(HIER / "referenz.wav")
    if name == "chatterbox":      # hat keine eingebaute Stimme; 8bit nimmt die Modell-Standardstimme
        c = m.prepare_conditionals(load_audio(ref, sample_rate=m.sample_rate), m.sample_rate, 0.1)
        arg = dict(conds=c, lang_code="de")
    elif name == "chatterbox-8bit":
        arg = dict(lang_code="de")
    elif name in STREAMT:
        arg = dict(ref_audio=ref, ref_text=REF_TEXT, lang_code="german", stream=True, streaming_interval=0.32)
    else:                          # voxcpm2: Design-Stimme (ponytail: Klang kann je Aufruf wechseln; fest = Referenz)
        arg = dict(instruct="A calm, friendly middle-aged man speaking German")

    def sprich(t):
        for r in m.generate(text=t, verbose=False, **arg):
            yield (np.clip(np.array(r.audio, dtype=np.float32), -1, 1) * 32767).astype("<i2").tobytes()
    return m.sample_rate, sprich
