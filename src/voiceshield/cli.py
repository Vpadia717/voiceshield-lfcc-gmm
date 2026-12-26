"""VoiceShield command line interface."""
import argparse
import json
import sys
from pathlib import Path
from voiceshield.config import load_config
from voiceshield.dataset import DatasetLoader
from voiceshield.pipeline import train, evaluate, predict

def main(argv=None):
    parser = argparse.ArgumentParser(prog="voiceshield", description="LFCC-GMM speech spoof detection")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("validate-data", "train"):
        p = sub.add_parser(command)
        p.add_argument("--config", required=True)
        p.add_argument("--data-root", required=True)
        if command == "train":
            p.add_argument("--run-dir", required=True)
            p.add_argument("--run-type", choices=["baseline", "smoke"], default="baseline")
    p = sub.add_parser("evaluate")
    p.add_argument("--data-root", required=True)
    p.add_argument("--run-dir", required=True)
    p.add_argument("--overwrite", action="store_true")
    p = sub.add_parser("predict")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--audio", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command in ("validate-data", "train"):
            cfg = load_config(args.config)
            cfg.dataset.root = str(Path(args.data_root).resolve())
            if args.command == "validate-data":
                _, result = DatasetLoader(cfg).validate()
            else:
                result = train(cfg, args.run_dir, args.run_type)
        elif args.command == "evaluate":
            result = evaluate(args.run_dir, args.data_root, args.overwrite)
        else:
            result = predict(args.run_dir, args.audio)
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
