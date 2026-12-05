"""Optional voice input for the Associate: local Whisper speech-to-text (faster-whisper).

Runs on the CPU with no API key; the model (~150 MB) is downloaded once from the
Hugging Face Hub, then works offline. If anything is missing, `available()` is
False and the app falls back to text input, as the spec requires.

Audio is decoded with the standard-library `wave` module rather than PyAV: the
browser recorder (st.audio_input) produces WAV, and PyAV 19 is incompatible with
faster-whisper 1.2's decoder.
"""
from __future__ import annotations

import io
import logging
import wave
from functools import lru_cache

log = logging.getLogger(__name__)

MODEL_NAME = "base.en"  # ~1 s per answer on a laptop CPU; small.en was slower and no more accurate here
SAMPLE_RATE = 16000

# Whisper biases its spelling toward words it has "just seen": without this, "TRL 5"
# comes out as "a real sunk" and "pilot" as "pillow".
VOCABULARY = (
    "Founder answering an investor about TerraVolt, a perovskite-silicon tandem solar startup in Sousse. "
    "Terms: TRL 4, TRL 5, TRL 7, technology readiness level, laboratory validation, six-month industrial pilot, "
    "prospective customers, letters of intent, Sfax, IEC 61215 certification, damp-heat testing, "
    "use of funds, cap table, revenue, €80k, €120k, €800k."
)


@lru_cache(maxsize=1)
def _model():
    from faster_whisper import WhisperModel
    return WhisperModel(MODEL_NAME, device="cpu", compute_type="int8")


def available() -> bool:
    """True if the package imports and the model loads (downloads it on first use)."""
    try:
        _model()
        return True
    except Exception as e:  # noqa: BLE001 - any failure means: use text input
        log.warning("Voice input unavailable (%s); text input only", e)
        return False


def _wav_to_float32(data: bytes):
    import numpy as np

    with wave.open(io.BytesIO(data), "rb") as w:
        sr, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    dtype = {1: np.uint8, 2: np.int16, 4: np.int32}[width]
    audio = np.frombuffer(raw, dtype=dtype).astype(np.float32)
    if width == 1:
        audio -= 128.0  # 8-bit WAV is unsigned
    audio = audio.reshape(-1, ch).mean(axis=1) / float(2 ** (8 * width - 1))
    if sr != SAMPLE_RATE:  # linear resampling is plenty for speech
        audio = np.interp(np.arange(0, len(audio), sr / SAMPLE_RATE), np.arange(len(audio)), audio)
    return audio.astype(np.float32)


def generic_vocabulary(startup: str) -> str:
    """Prompt for a founder's own startup, whose jargon isn't known in advance."""
    return (f"Founder answering an investor about {startup}. Terms: revenue, pilot, customers, "
            "letters of intent, use of funds, cap table, pre-seed, seed, runway, TRL, €, TND.")


def transcribe(wav_bytes: bytes, vocabulary: str = VOCABULARY) -> str:
    """WAV bytes -> text. Raises on unreadable audio; returns '' if no speech was heard."""
    segments, _ = _model().transcribe(_wav_to_float32(wav_bytes), beam_size=5, vad_filter=True,
                                      initial_prompt=vocabulary)
    return " ".join(s.text.strip() for s in segments).strip()
