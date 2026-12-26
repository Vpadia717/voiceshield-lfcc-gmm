from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from voiceshield.config import load_config

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def config(tmp_path):
    cfg = load_config(ROOT / "configs/baseline.toml")
    cfg.dataset.root = str(tmp_path / "data")
    cfg.gmm.components_per_class = 2
    cfg.gmm.max_iter = 15
    cfg.sampling.max_frames_per_class = 400
    return cfg

@pytest.fixture
def dataset(config):
    root = Path(config.dataset.root)
    protocols = root / config.dataset.protocol_dir
    protocols.mkdir(parents=True)
    rng = np.random.default_rng(42)
    for split in ("train", "dev", "eval"):
        audio = root / getattr(config.dataset, split + "_audio_dir")
        audio.mkdir(parents=True)
        lines = []
        for i in range(8):
            label = "bonafide" if i % 2 == 0 else "spoof"
            attack = "-" if label == "bonafide" else ("A01" if i % 4 == 1 else "A02")
            uid = f"{split}_{i}"
            t = np.arange(4000) / 16000
            x = .2 * np.sin(2*np.pi*(210 if label == "bonafide" else 710)*t)
            x += .01*rng.standard_normal(len(t))
            sf.write(audio / (uid + ".flac"), x, 16000)
            lines.append(f"{split}_speaker{i}  {uid}\t- {attack} {label}\n")
        (protocols / getattr(config.dataset, split + "_protocol")).write_text("".join(lines))
    return config