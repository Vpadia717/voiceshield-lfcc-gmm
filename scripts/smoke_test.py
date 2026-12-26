"""Create synthetic fixtures and run the complete workflow. No benchmark claims."""
import argparse
from pathlib import Path
import json
import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits
from voiceshield.config import load_config, save_config
from voiceshield.pipeline import train, evaluate, predict

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", default="runs/smoke-demo")
    args = parser.parse_args()
    work = Path(args.work_dir).resolve()
    if work.exists():
        parser.error(f"Directory exists: {work}. Choose a fresh --work-dir.")
    work.mkdir(parents=True)
    cfg = load_config(Path(__file__).resolve().parents[1] / "configs/baseline.toml")
    root = work / "synthetic-data"
    cfg.dataset.root = str(root)
    cfg.gmm.components_per_class = 2
    cfg.gmm.max_iter = 40
    cfg.sampling.max_frames_per_class = 500
    protocols = root / cfg.dataset.protocol_dir
    protocols.mkdir(parents=True)
    rng = np.random.default_rng(42)
    sample = None
    for split in ("train", "dev", "eval"):
        directory = root / getattr(cfg.dataset, split + "_audio_dir")
        directory.mkdir(parents=True)
        lines = []
        for i in range(12):
            label = "bonafide" if i % 2 == 0 else "spoof"
            attack = "-" if label == "bonafide" else ("A01" if i % 4 == 1 else "A02")
            uid = f"{split}_{i:03d}"
            t = np.arange(4800) / cfg.audio.sample_rate
            frequency = (180 if label == "bonafide" else 620) + rng.uniform(-15, 15)
            wave = .2*np.sin(2*np.pi*frequency*t) + .01*rng.standard_normal(len(t))
            audio = directory / (uid + ".flac")
            sf.write(audio, wave, cfg.audio.sample_rate)
            if split == "eval" and sample is None:
                sample = audio
            lines.append(f"{split}_speaker{i} {uid} - {attack} {label}\n")
        (protocols / getattr(cfg.dataset, split + "_protocol")).write_text("".join(lines), encoding="utf-8")
    save_config(cfg, work / "synthetic_config.toml")
    run = work / "run"
    with threadpool_limits(limits=1):
        train(cfg, run, run_type="smoke")
        metrics = evaluate(run, root)
        result = predict(run, sample)
    print(json.dumps({"run": str(run), "synthetic_metrics": metrics, "prediction": result}, indent=2))

if __name__ == "__main__":
    main()