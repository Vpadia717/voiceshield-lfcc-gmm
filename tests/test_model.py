import numpy as np
import pytest
from voiceshield.model import GMMModel
from voiceshield.pipeline import FrameReservoir

def test_model_roundtrip(config, tmp_path):
    rng = np.random.default_rng(3)
    a, b = rng.normal(2, 1, (80, 20)), rng.normal(-2, 1, (80, 20))
    model = GMMModel(config)
    model.train(a, b)
    model.threshold = 0.0
    assert model.score(a) > model.score(b)
    model.save(tmp_path / "model.joblib")
    restored = GMMModel.load(tmp_path, config)
    assert restored.predict(a) == model.predict(a)

def test_reservoir_seed_and_cap():
    def sample():
        r = FrameReservoir(5, np.random.default_rng(4))
        for i in range(100):
            r.add(np.array([[i]], dtype=np.float32))
        return r.result()
    assert len(sample()) == 5
    np.testing.assert_array_equal(sample(), sample())

def test_corrupt_model_is_rejected(config, tmp_path):
    (tmp_path / "model.joblib").write_bytes(b"not a valid model")
    with pytest.raises(ValueError):
        GMMModel.load(tmp_path, config)
