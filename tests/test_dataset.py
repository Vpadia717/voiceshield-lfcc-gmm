import pytest
from voiceshield.dataset import DatasetLoader

def test_validate(dataset):
    splits, report = DatasetLoader(dataset).validate()
    assert len(splits["eval"]) == 8
    assert report["splits"]["train"]["labels"] == {"bonafide": 4, "spoof": 4}
    assert not any(report["speaker_overlap"].values())

@pytest.mark.parametrize("problem", ["label", "duplicate", "missing", "overlap"])
def test_invalid_protocol(dataset, problem):
    loader = DatasetLoader(dataset)
    path = loader.protocol_path("dev")
    lines = path.read_text().splitlines()
    if problem == "label":
        lines[0] = lines[0].replace("bonafide", "unknown")
    elif problem == "duplicate":
        lines.append(lines[0])
    elif problem == "missing":
        lines[0] = lines[0].replace("dev_0", "absent")
    else:
        lines[0] = lines[0].replace("dev_0", "train_0")
        source = next((loader.root / dataset.dataset.train_audio_dir).glob("train_0.flac"))
        (loader.root / dataset.dataset.dev_audio_dir / "train_0.flac").write_bytes(source.read_bytes())
    path.write_text("\n".join(lines))
    with pytest.raises((ValueError, FileNotFoundError)):
        loader.validate()