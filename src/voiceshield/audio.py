"""Decode, validate and resample speech."""
from math import gcd
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

def load_audio(path, sample_rate=16000):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Audio file not found: {path}")
    if path.suffix.lower() not in {".wav", ".flac"}:
        raise ValueError(f"Expected WAV or FLAC: {path}")
    try:
        x, sr = sf.read(path, dtype="float32", always_2d=True)
    except (RuntimeError, OSError) as exc:
        raise ValueError(f"Cannot decode {path}: {exc}") from exc
    if x.size == 0 or not np.isfinite(x).all() or sr <= 0:
        raise ValueError(f"Empty or non-finite audio: {path}")
    x = x.mean(axis=1)
    if sr != sample_rate:
        d = gcd(sr, sample_rate)
        x = resample_poly(x, sample_rate // d, sr // d)
    if not np.isfinite(x).all():
        raise ValueError(f"Non-finite resampled audio: {path}")
    return x.astype(np.float32)