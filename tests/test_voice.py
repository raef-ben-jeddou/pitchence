"""Offline tests for the voice input's WAV decoding (no speech model needed)."""
import io
import wave

import numpy as np

from pitchence.voice import SAMPLE_RATE, _wav_to_float32


def _wav(samples: np.ndarray, rate: int, channels: int = 1) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.astype(np.int16).tobytes())
    return buf.getvalue()


def test_resamples_to_16k_and_scales_to_unit_range():
    rate = 48000  # a typical browser recording rate
    t = np.arange(rate) / rate  # 1 second
    tone = 16000 * np.sin(2 * np.pi * 440 * t)
    audio = _wav_to_float32(_wav(tone, rate))
    assert audio.dtype == np.float32
    assert abs(len(audio) - SAMPLE_RATE) <= 1
    assert 0.45 < np.abs(audio).max() <= 0.5  # 16000 / 32768


def test_stereo_is_mixed_to_mono():
    left, right = np.full(1600, 8000), np.full(1600, -8000)
    stereo = np.column_stack([left, right]).ravel()
    audio = _wav_to_float32(_wav(stereo, SAMPLE_RATE, channels=2))
    assert len(audio) == 1600
    assert np.allclose(audio, 0.0)
