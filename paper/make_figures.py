"""Generate the system architecture diagram for the revised manuscript.

This produces a vector PDF using matplotlib only (no AI image generation),
satisfying reviewer requirement 6 (no AI-generated images/diagrams) and
requirement 10 (clear system architecture diagram showing hospitals, local EEG
training, aggregation server, security gateway, and Neuro Vault).

Run:  python paper/make_figures.py
Outputs: paper/figures/architecture.pdf  and  paper/figures/architecture.png
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(parents=True, exist_ok=True)


def box(ax, x, y, w, h, text, fc, ec="#1f2937", fs=8.5, bold=False):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                       linewidth=1.1, edgecolor=ec, facecolor=fc)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, color="#111827",
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, x1, y1, x2, y2, label="", ls="-", color="#374151"):
    a = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=13,
                        linewidth=1.3, color=color, linestyle=ls,
                        shrinkA=2, shrinkB=2)
    ax.add_patch(a)
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.06, label, ha="center",
                va="bottom", fontsize=6.6, color=color, style="italic")


fig, ax = plt.subplots(figsize=(8.4, 5.6))
ax.set_xlim(0, 10)
ax.set_ylim(0, 7)
ax.axis("off")

# ---- Title ----
ax.text(5, 6.75, "Cyber-Secure Federated EEG Analysis System with Neuro Vault",
        ha="center", va="center", fontsize=11, fontweight="bold")

# ---- Hospital clients (left column) ----
ax.text(1.55, 6.15, "Hospital Edge (Local Training)", ha="center", fontsize=8.5, fontweight="bold", color="#0f766e")
box(ax, 0.35, 4.95, 2.4, 0.95, "Hospital A\nEEG epochs (EDF/FIF)\nLocal CNN-LSTM train", "#d1fae5", fs=7.2)
box(ax, 0.35, 3.75, 2.4, 0.95, "Hospital B\nEEG epochs (EDF/FIF)\nLocal CNN-LSTM train", "#d1fae5", fs=7.2)
box(ax, 0.35, 2.55, 2.4, 0.95, "Hospital C\nEEG epochs (EDF/FIF)\nLocal CNN-LSTM train", "#d1fae5", fs=7.2)
ax.text(1.55, 2.25, "Raw EEG never leaves site", ha="center", fontsize=6.3, color="#0f766e", style="italic")

# ---- Security gateway (middle-left) ----
box(ax, 3.25, 3.55, 2.1, 1.55,
    "Security Gateway\n(Zero-Trust)\n\nJWT auth\nAES-256-GCM encrypt\nRSA-PSS sign\nRBAC + audit", "#fef3c7", fs=6.8, bold=False)

# ---- Aggregation server (centre) ----
box(ax, 6.05, 3.55, 2.05, 1.55,
    "Federated\nAggregation Server\n\nWeighted FedAvg\nUpdate validation\nNon-IID aware", "#dbeafe", fs=6.8, bold=True)

# ---- Global model (top centre) ----
box(ax, 6.15, 5.55, 1.85, 0.7, "Global Model\n(round R+1)", "#bfdbfe", fs=7.4, bold=True)

# ---- Neuro Vault (right) ----
box(ax, 8.35, 2.35, 1.5, 2.4,
    "Neuro\nVault\n\nBrain ID\nQR access\nEncrypted\nreport PDF\nKey mgmt", "#ede9fe", fs=6.8, bold=False)
ax.text(9.1, 4.95, "Encrypted\nstorage", ha="center", fontsize=6.2, color="#6b21a8", style="italic")

# ---- EEG Engine / prediction (bottom centre) ----
box(ax, 4.1, 0.45, 3.9, 1.25,
    "EEG Engine:  Ingest \u2192 Preprocess (0.5-40 Hz BP, notch, resample 128 Hz)\n"
    "\u2192 Feature extraction (Hjorth, band power, entropy)\n\u2192 CNN-LSTM / classical predict",
    "#e0e7ff", fs=6.6)

# ---- Arrows: hospitals -> gateway (encrypted model updates) ----
for y in (5.42, 4.22, 3.02):
    arrow(ax, 2.78, y, 3.22, 4.32, color="#0f766e")
ax.text(2.85, 5.7, "Encrypted\nweight update", ha="center", fontsize=6.0, color="#0f766e", style="italic")

# ---- gateway -> aggregation ----
arrow(ax, 5.37, 4.32, 6.03, 4.32, "validated", color="#92400e")

# ---- aggregation -> global model ----
arrow(ax, 7.07, 5.12, 7.07, 5.53, color="#1d4ed8")

# ---- global model -> back to hospitals (broadcast) ----
arrow(ax, 6.15, 5.9, 2.78, 5.42, "global weights", ls="--", color="#1d4ed8")

# ---- aggregation -> neuro vault (store payload) ----
arrow(ax, 8.12, 4.32, 8.33, 4.0, "prediction\npayload", color="#6b21a8")

# ---- EEG engine <-> aggregation (model serving) ----
arrow(ax, 6.05, 3.55, 6.05, 1.7, color="#374151")
arrow(ax, 5.9, 1.7, 5.9, 3.55, ls="--", color="#374151")

# ---- Legend ----
ax.text(0.35, 0.95, "Legend:", fontsize=7, fontweight="bold")
arrow(ax, 1.15, 0.95, 1.75, 0.95, color="#0f766e"); ax.text(1.9, 0.95, "model update", fontsize=6.2, va="center")
arrow(ax, 3.05, 0.95, 3.65, 0.95, ls="--", color="#1d4ed8"); ax.text(3.8, 0.95, "global broadcast", fontsize=6.2, va="center")
arrow(ax, 4.95, 0.95, 5.55, 0.95, color="#6b21a8"); ax.text(5.7, 0.95, "encrypted payload", fontsize=6.2, va="center")

plt.tight_layout()
for ext in ("pdf", "png"):
    fig.savefig(OUT / f"architecture.{ext}", dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"Wrote {OUT}/architecture.pdf and architecture.png")
