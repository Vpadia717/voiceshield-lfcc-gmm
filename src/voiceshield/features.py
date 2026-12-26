"""Deterministic static linear-frequency cepstral coefficients."""
import numpy as np
from scipy.fft import dct, rfft

class LFCCExtractor:
    def __init__(self, audio_config, lfcc_config):
        self.cfg = lfcc_config
        self.frame_length = round(audio_config.sample_rate * self.cfg.frame_ms / 1000)
        self.hop_length = round(audio_config.sample_rate * self.cfg.hop_ms / 1000)
        edges = np.linspace(self.cfg.min_frequency_hz, self.cfg.max_frequency_hz, self.cfg.filter_count + 2)
        bins = np.fft.rfftfreq(self.cfg.fft_size, 1 / audio_config.sample_rate)
        left, mid, right = edges[:-2, None], edges[1:-1, None], edges[2:, None]
        self.filter_bank = np.maximum(0, np.minimum((bins-left)/(mid-left), (right-bins)/(right-mid)))
        if np.any(self.filter_bank.sum(axis=1) == 0):
            raise ValueError("FFT resolution is too low for the filter bank")
        self.window = np.hamming(self.frame_length)

    def extract(self, waveform):
        x = np.asarray(waveform, dtype=np.float32)
        if x.ndim != 1 or not x.size or not np.isfinite(x).all():
            raise ValueError("Expected nonempty finite mono waveform")
        if len(x) < self.frame_length:
            x = np.pad(x, (0, self.frame_length-len(x)))
        frames = np.lib.stride_tricks.sliding_window_view(x, self.frame_length)[::self.hop_length]
        power = np.abs(rfft(frames * self.window, n=self.cfg.fft_size, axis=1)) ** 2
        energies = power @ self.filter_bank.T
        result = dct(np.log(np.maximum(energies, self.cfg.log_energy_floor)), type=2, norm="ortho", axis=1)
        result = result[:, :self.cfg.static_coefficients].astype(np.float32)
        if not np.isfinite(result).all():
            raise ValueError("LFCC produced non-finite values")
        return result