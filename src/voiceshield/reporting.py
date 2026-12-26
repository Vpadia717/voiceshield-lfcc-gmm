"""Write machine-readable results and noninteractive figures."""
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")

def write_csv(path, rows, fields):
    with Path(path).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

SCORE_FIELDS = ["split", "utterance_id", "speaker_id", "attack_id", "label", "score", "prediction"]
ATTACK_FIELDS = ["attack_id", "spoof_trials", "accepted_spoofs", "spoof_acceptance_rate"]

def plots(fpr, tpr, metrics, directory):
    directory = Path(directory)
    fig, ax = plt.subplots()
    ax.plot(fpr, tpr, label=f"AUC = {metrics['roc_auc']:.3f}")
    ax.plot([0, 1], [0, 1], "--", color="gray")
    ax.set(xlabel="Spoof acceptance rate", ylabel="Genuine acceptance rate", title="Evaluation ROC")
    ax.legend()
    fig.tight_layout()
    fig.savefig(directory / "roc.png", dpi=150)
    plt.close(fig)
    fig, ax = plt.subplots()
    matrix = metrics["confusion_matrix"]
    ax.imshow(matrix, cmap="Blues")
    ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["bonafide", "spoof"],
           yticklabels=["bonafide", "spoof"], xlabel="Predicted", ylabel="True",
           title="Evaluation at development threshold")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(matrix[i][j]), ha="center", va="center")
    fig.tight_layout()
    fig.savefig(directory / "confusion_matrix.png", dpi=150)
    plt.close(fig)

def error_report(metrics, attacks):
    ranked = sorted(attacks, key=lambda a: (-a["spoof_acceptance_rate"], -a["spoof_trials"], a["attack_id"]))
    lines = ["# Evaluation error analysis", "",
             f"Evaluation EER was {metrics['eer_percent']:.2f}%. The frozen development threshold was {metrics['threshold']:.6g}.",
             f"Spoof acceptance was {metrics['spoof_acceptance_rate']:.2%} and genuine rejection was {metrics['genuine_rejection_rate']:.2%}.",
             "", "## Highest spoof acceptance rates", ""]
    lines.extend(f"- {a['attack_id']}: {a['accepted_spoofs']}/{a['spoof_trials']} ({a['spoof_acceptance_rate']:.2%})." for a in ranked[:5])
    lines.extend(["", "False accept examples: " + (", ".join(metrics["false_accept_examples"]) or "none"),
                  "", "False reject examples: " + (", ".join(metrics["false_reject_examples"]) or "none"),
                  "", "These results describe the supplied evaluation split. Real calls, channels and unseen attack methods require separate testing.", ""])
    return "\n".join(lines)