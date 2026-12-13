"""Generate confusion-matrix figures for the revised manuscript from the real
trained-model outputs. Code-generated (matplotlib), not an AI image.

Run:  python paper/make_confusion_figures.py
Outputs: paper/figures/cm_*.pdf
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

FIG = Path(__file__).resolve().parent / "figures"
FIG.mkdir(parents=True, exist_ok=True)

# Real confusion matrices pulled from outputs/synthetic_models/*/confusion_matrix.csv
# and outputs/eeg_engine/models/*/metrics.json (holdout predictions).
CASES = [
    {
        "key": "dementia3",
        "title": "Dementia (AD / FTD / Healthy)",
        "labels": ["Alzheimer's", "FTD", "Healthy"],
        "cm": [[12, 4, 2], [5, 12, 1], [1, 0, 17]],
    },
    {
        "key": "pd",
        "title": "Parkinson's vs Healthy (CNN-LSTM)",
        "labels": ["Healthy", "Parkinson's"],
        "cm": [[7, 1], [2, 2]],
    },
    {
        "key": "seizure",
        "title": "Seizure Event (Ictal vs Non-ictal)",
        "labels": ["Non-ictal", "Ictal"],
        "cm": [[18, 0], [0, 18]],
    },
]

for case in CASES:
    cm = np.array(case["cm"])
    labels = case["labels"]
    fig, ax = plt.subplots(figsize=(3.4, 3.0))
    im = ax.imshow(cm, cmap="Blues", vmin=0, vmax=cm.max() or 1)
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=7, rotation=30, ha="right")
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlabel("Predicted", fontsize=8)
    ax.set_ylabel("True", fontsize=8)
    ax.set_title(case["title"], fontsize=8.5, fontweight="bold")
    thresh = cm.max() / 2.0 if cm.max() else 1
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center",
                    fontsize=9, color="white" if cm[i, j] > thresh else "#111827")
    plt.tight_layout()
    fig.savefig(FIG / f"cm_{case['key']}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"cm_{case['key']}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote cm_{case['key']}.pdf")
print("done")
