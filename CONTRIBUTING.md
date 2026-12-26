# Contributing

Keep changes within the audio-only ASVspoof 2019 LA LFCC–GMM scope in [PRD.md](PRD.md).

1. Create a Python 3.11 or 3.12 virtual environment and install the dependencies as shown in the [README](README.md).
2. Run `python -m pytest -q`.
3. Run `python scripts/smoke_test.py --work-dir runs/smoke-check` with a fresh output directory.
4. Update the specification and tests when changing a documented contract.

Keep datasets, recordings, trained models, credentials and experiment outputs out of commits. Never tune on the evaluation split.
