"""Threshold selection and evaluation with bonafide as positive."""
import numpy as np
from sklearn.metrics import roc_curve, auc

def validate_scores(scores, labels):
    x = np.asarray(scores, dtype=float)
    y = np.asarray(labels)
    if x.ndim != 1 or y.shape != x.shape or not np.isfinite(x).all():
        raise ValueError("Expected matching finite score and label vectors")
    if set(y.tolist()) != {"bonafide", "spoof"}:
        raise ValueError("Both bonafide and spoof labels are required")
    return x, (y == "bonafide").astype(int)

def roc_points(scores, labels):
    x, y = validate_scores(scores, labels)
    return roc_curve(y, x, drop_intermediate=False)

def select_threshold(scores, labels):
    x, y = validate_scores(scores, labels)
    fpr, tpr, thresholds = roc_points(x, labels)
    fnr = 1 - tpr
    # Only observed finite scores are candidates, including the maximum score.
    candidates = np.flatnonzero(np.isfinite(thresholds))
    positives, negatives = int(y.sum()), int((1-y).sum())
    def rank(j):
        fp = round(fpr[j] * negatives)
        fn = round(fnr[j] * positives)
        a, b = fp * positives, fn * negatives
        return abs(a-b), a+b, -thresholds[j]
    i = min(candidates, key=rank)
    return {"threshold": float(thresholds[i]), "fpr": float(fpr[i]), "fnr": float(fnr[i]),
            "rule": "minimize abs(FPR-FNR), then mean error, then prefer higher threshold",
            "score_direction": "higher_is_bonafide", "decision": "score >= threshold"}

def compute_eer(fpr, tpr):
    # Linear interpolation along the empirical ROC, including tied-score segments.
    fnr = 1 - np.asarray(tpr)
    diff = np.asarray(fpr) - fnr
    i = int(np.flatnonzero(diff >= 0)[0])
    if diff[i] == 0 or i == 0:
        return float(fpr[i])
    weight = -diff[i-1] / (diff[i] - diff[i-1])
    return float(fpr[i-1] + weight * (fpr[i] - fpr[i-1]))

def evaluate_scores(scores, labels, attack_ids, utterance_ids, threshold):
    x, y = validate_scores(scores, labels)
    if len(attack_ids) != len(x) or len(utterance_ids) != len(x):
        raise ValueError("Metadata length mismatch")
    pred = x >= threshold
    tp = int(np.sum((y == 1) & pred))
    fn = int(np.sum((y == 1) & ~pred))
    fp = int(np.sum((y == 0) & pred))
    tn = int(np.sum((y == 0) & ~pred))
    fpr, tpr, _ = roc_points(x, labels)
    eer = compute_eer(fpr, tpr)
    attacks = []
    for attack in sorted(set(a for a, label in zip(attack_ids, labels) if label == "spoof")):
        mask = (np.asarray(attack_ids) == attack) & (y == 0)
        n = int(mask.sum())
        accepted = int(np.sum(mask & pred))
        attacks.append({"attack_id": attack, "spoof_trials": n, "accepted_spoofs": accepted,
                        "spoof_acceptance_rate": accepted/n})
    result = {"eer": eer, "eer_percent": 100*eer, "roc_auc": float(auc(fpr, tpr)),
              "threshold": float(threshold), "threshold_source": "development",
              "trials": len(x), "confusion_matrix": [[tp, fn], [fp, tn]],
              "matrix_rows_true_columns_predicted": ["bonafide", "spoof"],
              "spoof_recall": tn/(tn+fp), "spoof_acceptance_rate": fp/(tn+fp),
              "genuine_rejection_rate": fn/(tp+fn),
              "false_accept_examples": [u for u, a, b in zip(utterance_ids, y, pred) if a == 0 and b][:5],
              "false_reject_examples": [u for u, a, b in zip(utterance_ids, y, pred) if a == 1 and not b][:5]}
    return result, attacks, (fpr, tpr)
