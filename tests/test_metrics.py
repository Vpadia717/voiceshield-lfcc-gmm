import numpy as np
import pytest
from voiceshield.metrics import select_threshold, roc_points, compute_eer, evaluate_scores

def test_perfect():
    scores = [2, 3, -2, -1]
    labels = ["bonafide", "bonafide", "spoof", "spoof"]
    assert select_threshold(scores, labels)["threshold"] == 2
    m, attacks, _ = evaluate_scores(scores, labels, ["-", "-", "A", "A"], list("abcd"), 2)
    assert m["eer"] == 0 and m["spoof_recall"] == 1
    assert attacks[0]["spoof_trials"] == 2

def test_ties_and_interpolation():
    scores = [0, 0, 0, 0]
    labels = ["bonafide", "spoof", "bonafide", "spoof"]
    assert select_threshold(scores, labels)["threshold"] == 0
    fpr, tpr, _ = roc_points(scores, labels)
    assert compute_eer(fpr, tpr) == pytest.approx(.5)
    with pytest.raises(ValueError):
        select_threshold([np.nan, 1], labels[:2])