# VoiceShield

**Detection of AI-generated and voice-converted speech using LFCC–GMM**
Semester 4 dissertation implementation plan for Dharam Bhojani, RK University.

VoiceShield will accept a recorded speech file and return a genuine or spoof decision with a raw score. The research question is: **How well does one LFCC–GMM detector distinguish genuine speech from synthetic or voice-converted speech on the official ASVspoof 2019 Logical Access evaluation split?**

This README specifies the implementation to build. Commands and artifact paths below are the target interface. Benchmark values will come from a completed run.

## 1. Scope

| Decision | Semester 4 scope |
|---|---|
| Input | One recorded speech clip, WAV or FLAC for the prediction CLI |
| Dataset | ASVspoof 2019 Logical Access (LA), using its official train, development and evaluation partitions |
| Method | LFCC feature extraction and one GMM likelihood-ratio classifier |
| Classes | Genuine speech (`bonafide`) and synthetic or voice-converted speech (`spoof`) |
| Output | An utterance score, a decision at a frozen threshold and an evaluation summary |
| Demonstration | A CPU-based command line tool |
| Dissertation context | The wider layered defense remains background. The implementation studies audio spoof detection. |

Speaker identity, live caller verification, replay detection, images, video, other datasets, ensembles and web dashboards are outside this implementation scope. LFCC is the feature representation. The two class-conditional GMMs together form one detector. Describe the result as a **baseline implementation and error analysis**. Use “Python implementation of the LFCC–GMM approach” unless exact parity with the official baseline has been verified.

## 2. Project layout

```text
voiceshield/
├── README.md
├── .gitignore
├── pyproject.toml
├── requirements.txt
├── configs/
│   └── baseline.toml
├── src/
│   └── voiceshield/
│       ├── __init__.py
│       ├── cli.py
│       ├── config.py
│       ├── dataset.py
│       ├── audio.py
│       ├── features.py
│       ├── model.py
│       ├── metrics.py
│       ├── pipeline.py
│       └── reporting.py
├── tests/
│   ├── test_dataset.py
│   ├── test_features.py
│   ├── test_model.py
│   ├── test_metrics.py
│   └── test_cli.py
├── data/                         # Local dataset, ignored
├── cache/                        # Optional LFCC cache, ignored
└── runs/                         # Local run outputs, ignored
```

| File | Implementation contract |
|---|---|
| `pyproject.toml` | Define a Python 3.11+ package with a `voiceshield = voiceshield.cli:main` console entry point and `src` layout. |
| `requirements.txt` | Pin the tested versions of NumPy, SciPy, SoundFile, scikit-learn, joblib, Matplotlib and pytest. Record the Python version used for reported experiments. |
| `configs/baseline.toml` | Hold split directory and protocol paths, feature settings, model settings, frame-sampling policy and seed. Resolve dataset-relative paths from `--data-root`. |
| `config.py` | Load TOML, validate settings, and expose a typed configuration. Store resolved settings with each run. |
| `dataset.py` | Parse protocol rows into records containing split, speaker ID, utterance ID, attack ID, label and audio path. Check that each row resolves to one file. |
| `audio.py` | Read WAV or FLAC as floating-point PCM, convert to mono, resample when needed and reject empty, unreadable or non-finite audio. |
| `features.py` | Produce one finite `float32[frames, coefficients]` LFCC array per clip. Share this function across all commands. |
| `model.py` | Fit the two GMMs, compute the likelihood-ratio score and save/load the fitted detector. |
| `metrics.py` | Calculate ROC, EER, development threshold, fixed-threshold confusion counts and per-attack miss rates. Keep plotting separate. |
| `pipeline.py` | Coordinate split checks, feature extraction, model fitting, threshold calibration, evaluation and prediction. |
| `reporting.py` | Write CSV, JSON and plots from computed values. Keep metrics machine-readable. |
| `cli.py` | Parse commands, call the pipeline and surface actionable failures with a nonzero exit status. |
| `tests/` | Verify behavior using small synthetic audio and protocol fixtures, then run a separate smoke test against real files. |

## 3. Setup and dataset

Download **ASVspoof 2019 Logical Access** from the challenge site. Extract the release locally, keep the files in their original partitions and point `--data-root` to the directory that contains them.

- [ASVspoof 2019 challenge and downloads](https://www.asvspoof.org/index2019.html)
- [ASVspoof 2019 evaluation plan and LFCC–GMM baseline](https://www.asvspoof.org/asvspoof2019/asvspoof2019_evaluation_plan.pdf)

Expected layout for the standard LA release:

```text
data/ASVspoof2019_LA/
├── ASVspoof2019_LA_train/flac/
├── ASVspoof2019_LA_dev/flac/
├── ASVspoof2019_LA_eval/flac/
└── ASVspoof2019_LA_cm_protocols/
    ├── ASVspoof2019.LA.cm.train.trn.txt
    ├── ASVspoof2019.LA.cm.dev.trl.txt
    └── ASVspoof2019.LA.cm.eval.trl.txt
```

If the archive puts these folders one level deeper, change the data-root argument. If your release names them differently, map its actual paths in TOML. Use the labeled LA countermeasure evaluation key for scoring. An unlabeled trial list cannot produce evaluation metrics. Keep the dataset, fitted models, feature caches and experiment outputs out of Git.

The parser should split on arbitrary whitespace and validate the five fields for the standard labeled LA protocol:

```text
speaker_id  utterance_id  unused  attack_id  label
```

Use the protocol as the source of truth. Build each FLAC path from the utterance ID and the split's audio directory. Reject unknown labels, duplicate utterance IDs, missing files and overlapping split utterance IDs. Report speaker overlap for review and check it against the official partition design. Report the number of protocol rows and label/attack counts for each split. Extra files on disk do not become extra trials.

### Local commands after implementation

PowerShell setup:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install --no-deps -e .
python -m pytest -q
```

On macOS or Linux, activate with `source .venv/bin/activate`. The following commands work from the project root after activation:

```sh
voiceshield validate-data --config configs/baseline.toml --data-root data/ASVspoof2019_LA
voiceshield train --config configs/baseline.toml --data-root data/ASVspoof2019_LA --run-dir runs/baseline-001
voiceshield evaluate --data-root data/ASVspoof2019_LA --run-dir runs/baseline-001
voiceshield predict --run-dir runs/baseline-001 --audio sample.wav
```

Training fits on train and calibrates on development. Evaluation and prediction load the saved configuration, models and threshold. Use a fresh run directory for each experiment. Require an explicit overwrite option before replacing an existing evaluation output.

## 4. Detection logic

```mermaid
flowchart LR
    A[Recorded speech] --> B[Decode and preprocess]
    B --> C[Extract LFCC frames]
    C --> D[Score both GMMs]
    D --> E[Compare score with frozen threshold]
```

### Audio and LFCC

Start with the following project settings. Record any change in the run configuration. These defaults define a reproducible starting implementation.

| Setting | Starting value |
|---|---|
| Sample rate | 16 kHz |
| Audio channels | Average channels to mono |
| Frame and hop | 25 ms frame, 10 ms hop |
| FFT, window | 512 points, Hamming |
| Filter bank | 40 uniformly spaced triangular filters from 0 Hz to Nyquist |
| Cepstral transform | Orthonormal type-II DCT of log filter-bank energies |
| Output | First 20 static coefficients including c0 |
| Numerical floor | Clip filter energies to at least `1e-10` before applying natural log |
| GMM | 16 diagonal components per class, fixed seed 42, `reg_covar=1e-6`, up to 100 iterations |
| Training frame budget | At most 100 uniformly spaced frames per utterance and a seeded cap of 200,000 retained frames per class |

1. Decode using SoundFile and average channels before resampling. Use a consistent resampling method such as SciPy polyphase resampling.
2. Reject files that decode to zero samples. Zero-pad clips shorter than one frame. Use only full frames thereafter so the framing rule is deterministic.
3. Apply the Hamming window and calculate each frame's one-sided power spectrum.
4. Apply the **linear-frequency** filter bank, take the log of the floored energy values, run the DCT, and retain c0 through c19.
5. Use the same extractor with the same settings everywhere. Score every available feature frame at inference. Frame caps apply only to fitting the GMMs.

Build feature matrices in batches. A bounded, seeded per-class reservoir avoids loading more frames than the training budget into memory and avoids selecting only the first speakers in protocol order. If you add caching, include the utterance ID, split, source file fingerprint and feature-configuration hash in the cache identity. Cache complete features before selecting training frames.

### Fit and score

Fit the genuine GMM on genuine training frames and the spoof GMM on spoof training frames. Log the per-class frame counts, component counts, seed, convergence state and fit time. Component count must be smaller than the number of training frames available for each class. A tiny smoke-test configuration may use fewer components and must be kept apart from official evaluation runs.

For a clip with LFCC frame matrix `X`:

```text
genuine_score = mean(genuine_gmm.score_samples(X))
spoof_score   = mean(spoof_gmm.score_samples(X))
score         = genuine_score - spoof_score
prediction    = bonafide if score >= threshold else spoof
```

A higher score favors genuine speech. Averaging gives one score per clip and keeps utterance length from mechanically scaling it. A raw score is a log-likelihood difference, with no probability or confidence percentage attached. Load serialized model artifacts only from your own trusted runs.

## 5. Evaluation protocol and outputs

| Split | Allowed use |
|---|---|
| Train | Fit the GMMs and any fitted preprocessing. |
| Development | Compare limited configurations and choose the threshold. |
| Evaluation | Score the frozen detector and report final performance. Keep this split out of tuning. |

Use `bonafide` as the positive class when calculating ROC with the raw score. At each threshold, **FPR** is the share of spoof clips accepted as genuine and **FNR** is the share of genuine clips rejected as spoof.

- For the development threshold, sweep the distinct finite development scores using the published `score >= threshold` rule. Pick the finite threshold minimizing `abs(FPR - FNR)`. Break ties by the lower average of FPR and FNR, then the higher threshold. Save the rule and threshold in the run.
- For evaluation EER, compute a ROC from evaluation scores, interpolate where FPR and FNR cross and report the intersection as a percentage. Document the implementation and test ties and crossing edge cases. This curve-based figure is distinct from the frozen-threshold operating results.
- At the frozen threshold, report the confusion matrix, spoof recall, spoof acceptance rate and genuine rejection rate. Use explicit labels in tables. Compute attack-wise spoof acceptance with the evaluation protocol attack ID and include the number of trials per attack.
- Write a short error analysis from actual outputs. Show which attack types had frequent false accepts and name a few false-accept and false-reject utterance IDs. State what the evidence shows about this dataset and where testing on real calls would still be needed.
- Keep t-DCF outside the default workflow. It requires the appropriate speaker-verification scores and evaluation protocol.

Each completed full run should create:

| Artifact | Contents |
|---|---|
| `run_config.toml` | Frozen settings used for training and scoring. |
| `model.joblib` | Genuine and spoof GMMs plus feature-config fingerprint. |
| `threshold.json` | Development threshold, score direction and selection rule. |
| `run_manifest.json` | Split counts, protocol digests, seed, dependency versions, training frame counts and run type. |
| `dev_scores.csv`, `eval_scores.csv` | One row per utterance, with split, utterance ID, speaker ID, attack ID, true label, raw score and prediction. |
| `metrics.json` | Evaluation EER, frozen-threshold rates, confusion counts and trial totals. |
| `attack_breakdown.csv` | Attack ID, spoof trial count, accepted spoof count and spoof acceptance rate. |
| `roc.png`, `confusion_matrix.png` | Figures from the evaluation scores. Label the operating threshold source on the confusion matrix. |

Prediction output contract:

```json
{
  "file": "sample.wav",
  "prediction": "spoof",
  "score": -1.2,
  "threshold": 0.1
}
```

Values above are illustrative. Keep smoke-test scores and official results in separate directories and label their run types in the manifest.

## 6. Copy-paste prompts for vibe coding

Use the kickoff prompt once, then send one stage at a time. Keep the README in the project root so the agent can reread the contracts after each change.

**Kickoff**

> Read README.md end to end. Inspect the repository first. If a VoiceShield implementation already exists, reuse compatible code and tell me which requirements it meets. Build only the audio-only ASVspoof 2019 LA LFCC–GMM project in this specification. Keep the official splits and config-driven paths. Implement the current stage, run its checks and report the changed files, commands run and verified results. If the dataset is absent, use temporary synthetic fixtures to test behavior and state which benchmark steps are pending. Do not invent dataset results.

| Stage | Prompt to send |
|---|---|
| 1. Scaffold and data | “Build package setup, config parsing, LA protocol parsing and the validate-data command. Test valid rows, missing FLAC files, invalid labels, duplicate IDs and split overlap. Report counts only from files you can inspect.” |
| 2. Audio and features | “Implement one shared LFCC extractor with the README defaults. Test mono and stereo, resampling, short clips, deterministic shape and finite output. Verify the bank uses uniform linear-frequency spacing.” |
| 3. Train and save | “Implement train-only fitting, seeded per-class frame sampling and the likelihood-ratio detector. Use development scores to freeze the threshold. Save model, config, scores and manifest. Test save/load score parity.” |
| 4. Evaluate and predict | “Implement the frozen evaluation and prediction commands. Produce score CSV, EER, fixed-threshold metrics, attack breakdown and figures. Confirm every evaluation protocol row receives exactly one score. Test threshold ties, positive-class direction and missing inputs.” |
| 5. Run and verify | “Run the fixture tests and a small local smoke test. If the official dataset is available, run validation, full training and full evaluation in a fresh run directory. Compare artifact trial counts to protocol counts and summarize verified results. Report pending steps with the exact blocker.” |

## 7. Definition of done

- [ ] Dataset validation reports all official partitions and the intended label counts.
- [ ] Tests confirm one shared LFCC configuration and consistent train/evaluation/prediction scoring.
- [ ] Evaluation data never enter model fitting, preprocessing fit or threshold selection.
- [ ] A clean run saves one detector and one development threshold.
- [ ] Every official evaluation utterance has one score, and per-attack counts reconcile with the overall spoof count.
- [ ] One local audio file runs through the prediction CLI with clear errors for invalid files.
- [ ] The dissertation uses metrics copied from the verified full-run artifacts and states evaluation limits.

## 8. What to show the guide

Show the scoped problem statement, the dataset split counts and the five-stage detection pipeline. Run the prediction command on an available sample, then open the confusion matrix and attack breakdown from the full evaluation. In the methodology, explain how the two class GMMs produce one score and how the development split fixes the threshold. In the results, report the actual EER and explain the errors that matter for this task.
