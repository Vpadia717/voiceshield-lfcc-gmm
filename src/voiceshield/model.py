"""Two diagonal GMMs forming one likelihood-ratio detector."""
from dataclasses import asdict
from time import perf_counter
from pathlib import Path
import joblib
import numpy as np
import pickle
from sklearn.mixture import GaussianMixture

class GMMModel:
    def __init__(self, config):
        self.config = config
        self.models = {}
        self.threshold = None

    def train(self, bonafide, spoof):
        cfg = self.config.gmm
        report = {}
        for label, x in (("bonafide", bonafide), ("spoof", spoof)):
            if x.ndim != 2 or len(x) <= cfg.components_per_class or not np.isfinite(x).all():
                raise ValueError(f"{label}: need finite frames exceeding component count {cfg.components_per_class}")
            start = perf_counter()
            model = GaussianMixture(n_components=cfg.components_per_class, covariance_type="diag",
                                    reg_covar=cfg.reg_covar, max_iter=cfg.max_iter,
                                    tol=cfg.tol, random_state=cfg.random_seed).fit(x)
            self.models[label] = model
            report[label] = {"frames": len(x), "components": cfg.components_per_class,
                             "seed": cfg.random_seed, "converged": bool(model.converged_),
                             "iterations": int(model.n_iter_), "fit_seconds": perf_counter()-start}
        return report

    def score(self, features):
        x = np.asarray(features)
        if x.ndim != 2 or not len(x) or not np.isfinite(x).all():
            raise ValueError("Expected a nonempty finite feature matrix")
        if len(self.models) != 2:
            raise ValueError("Detector has not been fitted")
        score = self.models["bonafide"].score_samples(x).mean() - self.models["spoof"].score_samples(x).mean()
        if not np.isfinite(score):
            raise ValueError("Non-finite detector score")
        return float(score)

    def predict(self, features):
        if self.threshold is None:
            raise ValueError("Detector has no calibrated threshold")
        score = self.score(features)
        return ("bonafide" if score >= self.threshold else "spoof"), score

    def save(self, path):
        joblib.dump({"models": self.models, "feature_hash": self.config.feature_hash(),
                     "threshold": self.threshold, "format_version": 1}, Path(path))

    @classmethod
    def load(cls, run_dir, config):
        # joblib uses pickle. Load only artifacts from trusted local runs.
        path = Path(run_dir) / "model.joblib"
        try:
            artifact = joblib.load(path)
        except (EOFError, pickle.UnpicklingError, ImportError, AttributeError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"Cannot load model artifact {path}: {exc}") from exc
        if not isinstance(artifact, dict) or artifact.get("format_version") != 1 or artifact.get("feature_hash") != config.feature_hash():
            raise ValueError("Model format or feature configuration mismatch")
        models = artifact.get("models")
        if not isinstance(models, dict) or set(models) != {"bonafide", "spoof"} or not all(isinstance(m, GaussianMixture) for m in models.values()):
            raise ValueError("Invalid class models in saved artifact")
        if not isinstance(artifact.get("threshold"), (float, int)) or not np.isfinite(artifact["threshold"]):
            raise ValueError("Invalid saved threshold")
        model = cls(config)
        model.models = models
        model.threshold = float(artifact["threshold"])
        if not np.isfinite(model.threshold):
            raise ValueError("Invalid saved threshold")
        return model
