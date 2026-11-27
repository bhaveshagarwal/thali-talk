"""Produce bounded local Indian English speech using the pinned ONNX model."""

import io
import re
import sys
import wave
from functools import lru_cache
from pathlib import Path

VOICE_DIR = Path("/opt/indic-voice")


@lru_cache(maxsize=1)
def load_voice():
    if not (VOICE_DIR / "config.json").is_file():
        raise RuntimeError("The Indian English voice is not installed.")
    sys.path.insert(0, str(VOICE_DIR))
    from indic_tiny_tts import TinyTTSOnnx

    return TinyTTSOnnx.from_pretrained(VOICE_DIR, threads=2)


def speak(text):
    import numpy as np

    text = re.sub(r"[^\w\s.,!?()'’]+", " ", text, flags=re.ASCII).strip()
    if not any(character.isalnum() for character in text):
        raise ValueError("There is no text to read aloud.")
    # The Indian English model sometimes drops the final vowel with standard spelling.
    spoken = re.sub(r"\brecipes?\b", lambda word: "ressipees" if word[0].lower().endswith("s") else "ressipee", text, flags=re.IGNORECASE)
    voice = load_voice()
    waveform = voice.synthesize(spoken, voice="female", speed=1.02, seed=7)
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, voice.sample_rate, 0, "NONE", "not compressed"))
        wav.writeframes((np.clip(waveform, -1, 1) * 32767).astype("<i2").tobytes())
    return output.getvalue()
