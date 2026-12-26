import numpy as np
import soundfile as sf
import pytest
from voiceshield.audio import load_audio
from voiceshield.features import LFCCExtractor

def test_audio_and_features(config, tmp_path):
    path = tmp_path / "stereo.wav"
    x = np.linspace(-.5, .5, 100)
    sf.write(path, np.column_stack((x, x)), 8000, subtype="FLOAT")
    y = load_audio(path, 16000)
    assert y.ndim == 1 and len(y) == 200
    ext = LFCCExtractor(config.audio, config.lfcc)
    f = ext.extract(y)
    assert f.shape == (1, 20) and f.dtype == np.float32
    assert np.isfinite(f).all()
    np.testing.assert_array_equal(f, ext.extract(y))
    assert ext.filter_bank.shape == (40, 257)
    assert np.all(ext.filter_bank >= 0)
    assert ext.extract(np.zeros(1600)).shape == (8, 20)

def test_invalid_audio(config, tmp_path):
    with pytest.raises(FileNotFoundError):
        load_audio(tmp_path / "missing.wav")
    ext = LFCCExtractor(config.audio, config.lfcc)
    for x in (np.array([]), np.array([np.nan])):
        with pytest.raises(ValueError):
            ext.extract(x)