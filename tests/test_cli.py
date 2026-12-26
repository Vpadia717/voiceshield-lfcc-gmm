import json
import csv
from pathlib import Path
import pytest
from voiceshield.pipeline import predict
from voiceshield.cli import main
from voiceshield.config import save_config

def test_complete_workflow(dataset, tmp_path, capsys):
    config = tmp_path / "config.toml"
    save_config(dataset, config)
    run = tmp_path / "run"
    root = dataset.dataset.root
    assert main(["validate-data", "--config", str(config), "--data-root", root]) == 0
    assert main(["train", "--config", str(config), "--data-root", root, "--run-dir", str(run), "--run-type", "smoke"]) == 0
    assert main(["evaluate", "--data-root", root, "--run-dir", str(run)]) == 0
    assert main(["evaluate", "--data-root", root, "--run-dir", str(run)]) == 1
    assert main(["evaluate", "--data-root", root, "--run-dir", str(run), "--overwrite"]) == 0
    audio = next((Path(root) / dataset.dataset.eval_audio_dir).glob("*.flac"))
    capsys.readouterr()
    assert main(["predict", "--run-dir", str(run), "--audio", str(audio)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["prediction"] in ("bonafide", "spoof")
    assert main(["predict", "--run-dir", str(run), "--audio", "missing.wav"]) == 1
    metrics = json.loads((run / "metrics.json").read_text())
    assert metrics["trials"] == 8
    assert sum(map(sum, metrics["confusion_matrix"])) == 8
    assert len((run / "eval_scores.csv").read_text().splitlines()) == 9
    for name in ("roc.png", "confusion_matrix.png", "attack_breakdown.csv", "error_analysis.md"):
        assert (run / name).stat().st_size > 0
    with (run / "eval_scores.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    row = next(r for r in rows if r["utterance_id"] == audio.stem)
    assert predict(run, audio)["score"] == pytest.approx(float(row["score"]))
    assert predict(run, audio)["prediction"] == row["prediction"]
