"""Train on train, calibrate on dev, and evaluate the frozen detector."""
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
import json
import platform
import numpy as np
from threadpoolctl import threadpool_limits
from voiceshield.audio import load_audio
from voiceshield.config import load_config, save_config
from voiceshield.dataset import DatasetLoader
from voiceshield.features import LFCCExtractor
from voiceshield.model import GMMModel
from voiceshield.metrics import select_threshold, evaluate_scores
from voiceshield.reporting import write_json, write_csv, plots, error_report, SCORE_FIELDS, ATTACK_FIELDS

class FrameReservoir:
    """Uniform priority sample of all retained candidate frames, bounded by capacity."""
    def __init__(self, capacity, rng):
        self.capacity, self.rng = capacity, rng
        self.frames = None
        self.keys = np.empty(0)
        self.pending = []
        self.pending_keys = []

    def add(self, frames):
        self.pending.append(frames)
        self.pending_keys.append(self.rng.random(len(frames)))
        if len(self.pending) >= 64:
            self.flush()

    def flush(self):
        if not self.pending:
            return
        x = np.concatenate(self.pending)
        k = np.concatenate(self.pending_keys)
        if self.frames is not None:
            x = np.concatenate((self.frames, x))
            k = np.concatenate((self.keys, k))
        if len(k) > self.capacity:
            keep = np.argpartition(k, self.capacity-1)[:self.capacity]
            x, k = x[keep], k[keep]
        self.frames, self.keys = x, k
        self.pending.clear()
        self.pending_keys.clear()

    def result(self):
        self.flush()
        if self.frames is None:
            raise ValueError("No training frames for a class")
        return self.frames

def extract_record(record, cfg, extractor):
    try:
        return extractor.extract(load_audio(record.audio_path, cfg.audio.sample_rate))
    except (ValueError, OSError, RuntimeError) as exc:
        raise ValueError(f"Failed to process {record.utterance_id}: {exc}") from exc

def score_records(records, cfg, model):
    extractor = LFCCExtractor(cfg.audio, cfg.lfcc)
    rows = []
    for record in records:
        score = model.score(extract_record(record, cfg, extractor))
        rows.append({"split": record.split, "utterance_id": record.utterance_id,
                     "speaker_id": record.speaker_id, "attack_id": record.attack_id,
                     "label": record.label, "score": score,
                     "prediction": "bonafide" if model.threshold is not None and score >= model.threshold else "spoof"})
    return rows

@threadpool_limits.wrap(limits=1)
def train(cfg, run_dir, run_type="baseline"):
    directory = Path(run_dir)
    if directory.exists():
        raise FileExistsError(f"Run directory already exists: {directory}")
    splits, summary = DatasetLoader(cfg).validate()
    extractor = LFCCExtractor(cfg.audio, cfg.lfcc)
    seeds = np.random.SeedSequence(cfg.sampling.random_seed).spawn(2)
    reservoirs = {label: FrameReservoir(cfg.sampling.max_frames_per_class, np.random.default_rng(seed))
                  for label, seed in zip(("bonafide", "spoof"), seeds)}
    for record in splits["train"]:
        x = extract_record(record, cfg, extractor)
        if len(x) > cfg.sampling.frames_per_utterance:
            x = x[np.linspace(0, len(x)-1, cfg.sampling.frames_per_utterance, dtype=int)]
        reservoirs[record.label].add(x)
    model = GMMModel(cfg)
    fit_report = model.train(reservoirs["bonafide"].result(), reservoirs["spoof"].result())
    dev = score_records(splits["dev"], cfg, model)
    threshold = select_threshold(np.array([r["score"] for r in dev]), [r["label"] for r in dev])
    model.threshold = threshold["threshold"]
    for row in dev:
        row["prediction"] = "bonafide" if row["score"] >= model.threshold else "spoof"
    directory.mkdir(parents=True, exist_ok=False)
    save_config(cfg, directory / "run_config.toml")
    model.save(directory / "model.joblib")
    write_json(directory / "threshold.json", threshold)
    write_csv(directory / "dev_scores.csv", dev, SCORE_FIELDS)
    deps = {name: version(name) for name in ("numpy", "scipy", "soundfile", "scikit-learn", "joblib", "matplotlib", "threadpoolctl")}
    write_json(directory / "run_manifest.json", {**summary, "run_type": run_type,
               "python": platform.python_version(), "dependencies": deps, "seed": cfg.sampling.random_seed,
               "feature_hash": cfg.feature_hash(), "training": fit_report})
    return threshold

def load_run(run_dir):
    directory = Path(run_dir)
    cfg = load_config(directory / "run_config.toml")
    model = GMMModel.load(directory, cfg)
    threshold = json.loads((directory / "threshold.json").read_text(encoding="utf-8"))
    if not isinstance(threshold, dict) or model.threshold != threshold.get("threshold"):
        raise ValueError("Saved model and threshold disagree")
    return cfg, model

@threadpool_limits.wrap(limits=1)
def evaluate(run_dir, data_root, overwrite=False):
    directory = Path(run_dir)
    outputs = ["eval_scores.csv", "metrics.json", "attack_breakdown.csv", "roc.png",
               "confusion_matrix.png", "error_analysis.md"]
    if not overwrite and any((directory / p).exists() for p in outputs):
        raise FileExistsError("Evaluation outputs exist; use --overwrite to replace them")
    cfg, model = load_run(directory)
    cfg.dataset.root = str(Path(data_root).resolve())
    splits, summary = DatasetLoader(cfg).validate()
    manifest = json.loads((directory / "run_manifest.json").read_text(encoding="utf-8"))
    for split in splits:
        if summary["splits"][split]["protocol_sha256"] != manifest["splits"][split]["protocol_sha256"]:
            raise ValueError(f"{split} protocol differs from the training run")
    rows = score_records(splits["eval"], cfg, model)
    metrics, attacks, (fpr, tpr) = evaluate_scores([r["score"] for r in rows], [r["label"] for r in rows],
        [r["attack_id"] for r in rows], [r["utterance_id"] for r in rows], model.threshold)
    write_csv(directory / "eval_scores.csv", rows, SCORE_FIELDS)
    write_csv(directory / "attack_breakdown.csv", attacks, ATTACK_FIELDS)
    write_json(directory / "metrics.json", metrics)
    plots(fpr, tpr, metrics, directory)
    (directory / "error_analysis.md").write_text(error_report(metrics, attacks), encoding="utf-8")
    return metrics

@threadpool_limits.wrap(limits=1)
def predict(run_dir, audio):
    cfg, model = load_run(run_dir)
    x = extract_record_audio(audio, cfg)
    prediction, score = model.predict(x)
    return {"file": str(audio), "prediction": prediction, "score": score, "threshold": model.threshold}

def extract_record_audio(audio, cfg):
    return LFCCExtractor(cfg.audio, cfg.lfcc).extract(load_audio(audio, cfg.audio.sample_rate))
