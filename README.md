# VoiceShield

A CPU-based research implementation of an **LFCC–GMM speech spoof detector** for ASVspoof 2019 Logical Access (LA). VoiceShield accepts a WAV or FLAC clip and returns a genuine (`bonafide`) or `spoof` decision, a raw log-likelihood difference and a frozen development threshold.

The project includes the complete Python package, CLI, configuration, tests, a synthetic end-to-end demo and dissertation-oriented design documents. It is a research baseline and error-analysis tool. It has not been validated for live calls or production authentication.

## Contents

- [Quick start](#quick-start)
- [Synthetic demo](#synthetic-demo)
- [Official dataset](#official-dataset)
- [Train, evaluate and predict](#train-evaluate-and-predict)
- [Method](#method)
- [Run outputs](#run-outputs)
- [Documentation](#documentation)
- [Testing and development](#testing-and-development)
- [Limitations and safety](#limitations-and-safety)

## Quick start

Use Python 3.11 or newer. Python 3.12 was used for the verified local run.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install --no-deps -e .
python -m pytest -q
voiceshield --help
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install --no-deps -e .
python -m pytest -q
voiceshield --help
```

## Synthetic demo

The demo generates separate train, development and evaluation partitions of synthetic tones. It trains a small detector, evaluates it and runs a prediction. No dataset download is required.

```bash
python scripts/smoke_test.py --work-dir runs/smoke-demo
```

Choose a fresh `--work-dir` on subsequent runs. Predict on the generated evaluation clips using the installed CLI.

```bash
voiceshield predict --run-dir runs/smoke-demo/run --audio runs/smoke-demo/synthetic-data/ASVspoof2019_LA_eval/flac/eval_000.flac
voiceshield predict --run-dir runs/smoke-demo/run --audio runs/smoke-demo/synthetic-data/ASVspoof2019_LA_eval/flac/eval_001.flac
```

Example output from a verified synthetic run, with the file field omitted for brevity.

```json
{
  "prediction": "bonafide",
  "score": 384.703857421875,
  "threshold": 376.8973083496094
}
```

The second clip scored approximately `-342.61` and was classified as `spoof`. Synthetic tone separation does not measure real speech detection accuracy. Exact values can vary across numerical libraries and platforms.

## Official dataset

Obtain [ASVspoof 2019 LA](https://www.asvspoof.org/index2019.html) separately and review the dataset terms. Audio and challenge data are not bundled. The configured root should contain

```text
ASVspoof2019_LA/
├── ASVspoof2019_LA_train/flac/
├── ASVspoof2019_LA_dev/flac/
├── ASVspoof2019_LA_eval/flac/
└── ASVspoof2019_LA_cm_protocols/
    ├── ASVspoof2019.LA.cm.train.trn.txt
    ├── ASVspoof2019.LA.cm.dev.trl.txt
    └── ASVspoof2019.LA.cm.eval.trl.txt
```

Each labeled protocol row has five whitespace-separated fields.

```text
speaker_id utterance_id unused attack_id label
```

Labels must be `bonafide` or `spoof`. Use the labeled evaluation CM key. An unlabeled trial list cannot produce evaluation metrics. If your release has different paths or filenames, update `configs/baseline.toml`. Extra audio files do not create trials.

## Train, evaluate and predict

```bash
voiceshield validate-data --config configs/baseline.toml --data-root data/ASVspoof2019_LA
voiceshield train --config configs/baseline.toml --data-root data/ASVspoof2019_LA --run-dir runs/baseline-001
voiceshield evaluate --data-root data/ASVspoof2019_LA --run-dir runs/baseline-001
voiceshield predict --run-dir runs/baseline-001 --audio sample.wav
```

Training requires a new run directory. Evaluation refuses to replace existing outputs unless `--overwrite` is supplied. Review split counts and speaker overlap before training. The evaluation command checks protocol hashes against the saved manifest and uses the frozen model and threshold.

Prediction returns JSON with `file`, `prediction`, `score` and `threshold`. Higher scores favor genuine speech. A score at or above the threshold is `bonafide`. Scores are not probabilities.

## Method

```mermaid
flowchart LR
    A[WAV or FLAC] --> B[Decode, mono, resample]
    B --> C[Static LFCC]
    C --> D[Bonafide and spoof GMMs]
    D --> E[Mean log-likelihood difference]
    E --> F[Frozen threshold]
    F --> G[Decision and raw score]
```

The baseline uses 16 kHz mono audio, 25 ms Hamming frames, a 10 ms hop, a 512-point FFT, 40 uniformly spaced linear-frequency filters and 20 static DCT coefficients. The energy floor is `1e-10`. Two diagonal GMMs use 16 components per class and seed 42.

At most 100 uniformly spaced frames per training utterance enter a seeded reservoir capped at 200,000 frames per class. All frames are scored during inference. Training fits only the training split. Development scores select the threshold by minimizing the absolute FPR–FNR difference, then mean error, then preferring the higher threshold. Evaluation measures the frozen detector.

Evaluation EER is interpolated on the ROC curve. Fixed-threshold spoof acceptance is FPR and genuine rejection is FNR. These measures answer different questions. The implementation is a Python LFCC–GMM baseline and error analysis. Exact parity with the official baseline has not been established.

## Run outputs

| Artifact | Contents |
| --- | --- |
| `run_config.toml` | Resolved settings |
| `model.joblib` | Both fitted GMMs and feature fingerprint |
| `threshold.json` | Development threshold and selection rule |
| `run_manifest.json` | Split counts, protocol hashes, versions and fit metadata |
| `dev_scores.csv` | Development utterance scores and decisions |
| `eval_scores.csv` | Evaluation utterance scores and decisions |
| `metrics.json` | EER, confusion counts and fixed-threshold rates |
| `attack_breakdown.csv` | Spoof trials and accepted spoofs by attack |
| `roc.png`, `confusion_matrix.png` | Evaluation figures |
| `error_analysis.md` | Frequent false accepts and example error IDs |

Confusion matrix rows are true labels and columns are predictions, ordered bonafide then spoof. Use the saved official-run artifacts for dissertation results.

## Documentation

The [documentation index](docs/README.md) links the complete specification set.

| Document | Description |
| --- | --- |
| [PRD](PRD.md) | Scope and implementation contract |
| [SRS](docs/01_SRS.docx) | Functional requirements, data dictionary and acceptance criteria |
| [System design](docs/02_System_Design_Diagrams.docx) | Context and level 1 DFD, logical ERD and UML use cases |
| [Verification](docs/03_Verification_and_Traceability.docx) | Requirement-to-test mapping and acceptance cases |
| [Operations guide](docs/04_Operations_and_Experiment_Guide.docx) | Setup, experiments and troubleshooting |
| [Use cases](docs/05_Use_Case_Specifications.docx) | Main flows, exceptions and postconditions |
| [Diagram sources](docs/diagrams/) | PNG figures and editable Mermaid/PlantUML sources |

## Project layout

```text
configs/                 Baseline TOML settings
docs/                    Specifications and diagrams
scripts/                 Smoke test and document generators
src/voiceshield/         CLI, audio, LFCC, GMM, metrics and pipeline
tests/                   Synthetic fixture and integration tests
.github/workflows/       Continuous integration
```

## Testing and development

```bash
python -m pytest -q
python scripts/smoke_test.py --work-dir runs/smoke-check
```

The tests cover protocol validation, audio preprocessing, feature shape and finiteness, model serialization, threshold selection, metrics, CLI failures and end-to-end scoring. Small synthetic fits can emit convergence warnings. Check the manifest for convergence in every experiment.

To regenerate the Word documents and figures, install the optional documentation dependencies and run

```bash
python -m pip install -r requirements-docs.txt
python scripts/build_diagrams.py
python scripts/build_documents.py
```

The CI workflow runs the test suite and a synthetic smoke test on Windows and Linux with Python 3.11 and 3.12.

## Limitations and safety

- The official dataset and a fully trained official detector are not included. Benchmark performance remains pending until a complete official run.
- This scope excludes speaker identity, replay detection, live caller verification, images, video, ensembles and web dashboards.
- Load `joblib` artifacts only from trusted local runs. Deserialization can execute code.
- Keep recordings, datasets, models and run outputs private. Test real calls, channels and unseen attacks separately before making deployment claims.
- t-DCF requires appropriate speaker-verification scores and is outside the default workflow.
