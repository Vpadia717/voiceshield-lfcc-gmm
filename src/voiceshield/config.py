"""Typed configuration and reproducible TOML snapshots."""
from dataclasses import dataclass, asdict
from pathlib import Path
import hashlib
import json
import math
try:
    import tomllib
except ModuleNotFoundError:  # allows development tests on Python 3.10
    import tomli as tomllib

@dataclass
class DatasetConfig:
    root: str
    train_audio_dir: str
    dev_audio_dir: str
    eval_audio_dir: str
    protocol_dir: str
    train_protocol: str
    dev_protocol: str
    eval_protocol: str

@dataclass
class AudioConfig:
    sample_rate: int
    channels: int

@dataclass
class LFCCConfig:
    frame_ms: float
    hop_ms: float
    fft_size: int
    window: str
    filter_count: int
    min_frequency_hz: float
    max_frequency_hz: float
    static_coefficients: int
    include_delta: bool
    include_delta_delta: bool
    log_energy_floor: float

@dataclass
class GMMConfig:
    components_per_class: int
    covariance_type: str
    random_seed: int
    reg_covar: float
    max_iter: int
    tol: float

@dataclass
class SamplingConfig:
    frames_per_utterance: int
    max_frames_per_class: int
    random_seed: int

@dataclass
class EvaluationConfig:
    positive_class: str
    score_direction: str
    threshold_rule: str

@dataclass
class Config:
    dataset: DatasetConfig
    audio: AudioConfig
    lfcc: LFCCConfig
    gmm: GMMConfig
    sampling: SamplingConfig
    evaluation: EvaluationConfig

    def validate(self):
        a, f, g, s, e = self.audio, self.lfcc, self.gmm, self.sampling, self.evaluation
        if a.sample_rate <= 0 or a.channels != 1:
            raise ValueError("Expected positive sample rate and mono output")
        if not all(math.isfinite(v) and v > 0 for v in (f.frame_ms, f.hop_ms, f.log_energy_floor, g.reg_covar, g.tol)):
            raise ValueError("Frame, hop, energy floor and GMM tolerances must be positive and finite")
        frame = round(a.sample_rate * f.frame_ms / 1000)
        if frame < 1 or round(a.sample_rate * f.hop_ms / 1000) < 1 or f.fft_size < frame or f.fft_size % 2:
            raise ValueError("Invalid frame/hop or even FFT size smaller than frame")
        if f.window != "hamming" or not 0 <= f.min_frequency_hz < f.max_frequency_hz <= a.sample_rate / 2:
            raise ValueError("Invalid Hamming window or frequency range")
        if not 1 <= f.static_coefficients <= f.filter_count:
            raise ValueError("Coefficient count must be within filter count")
        if f.include_delta or f.include_delta_delta:
            raise ValueError("This implementation uses static LFCC coefficients only")
        if g.covariance_type != "diag" or min(g.components_per_class, g.max_iter, s.frames_per_utterance, s.max_frames_per_class) < 1:
            raise ValueError("Invalid GMM or sampling settings")
        if (e.positive_class, e.score_direction, e.threshold_rule) != ("bonafide", "higher_is_bonafide", "minimize_absolute_fpr_minus_fnr_on_development"):
            raise ValueError("Unsupported evaluation rule")
        return self

    def feature_hash(self):
        payload = {"audio": asdict(self.audio), "lfcc": asdict(self.lfcc)}
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

def load_config(path, base_path=None):
    with Path(path).open("rb") as stream:
        data = tomllib.load(stream)
    try:
        cfg = Config(DatasetConfig(**data["dataset"]), AudioConfig(**data["audio"]),
                     LFCCConfig(**data["lfcc"]), GMMConfig(**data["gmm"]),
                     SamplingConfig(**data["sampling"]), EvaluationConfig(**data["evaluation"]))
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid configuration: {exc}") from exc
    if base_path is not None:
        cfg.dataset.root = str((Path(base_path) / cfg.dataset.root).resolve())
    return cfg.validate()

def save_config(cfg, path):
    # All settings are scalar strings, numbers or booleans.
    lines = []
    for section, values in asdict(cfg).items():
        lines.append(f"[{section}]")
        lines.extend(f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in values.items())
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")