from pathlib import Path
import pytest
from voiceshield.config import load_config, save_config

def test_round_trip(config, tmp_path):
    path = tmp_path / "snapshot.toml"
    save_config(config, path)
    restored = load_config(path)
    assert restored == config
    assert restored.feature_hash() == config.feature_hash()

def test_invalid_config(config):
    config.lfcc.fft_size = 128
    with pytest.raises(ValueError):
        config.validate()