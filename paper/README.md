# Revised Manuscript — ICSCIS 2027 (PID 370)

This directory contains the revised manuscript, response sheet, and figure
sources for the paper *"Cyber-Secure EEG Analysis System for Neurological
Disorder Detection Using Federated Learning with Neuro Vault."*

All reported numbers are computed from the **real implemented system and its
trained-model artifacts** in this repository (`outputs/`, `backend/`).

## Contents

| Path | Purpose |
|---|---|
| `main.tex` | Revised manuscript (IEEEtran / IET-accepted LaTeX template) |
| `response/Response_Sheet.md` | Point-by-point response to Reviewers 1–3 |
| `figures/architecture.pdf` | System architecture diagram (Fig. 1) |
| `figures/cm_*.pdf` | Confusion matrices (Fig. 2) from real holdout results |
| `make_figures.py` | Matplotlib script that generates the architecture diagram (code-generated, not an AI image — complies with rule 6) |
| `make_confusion_figures.py` | Matplotlib script that generates the confusion matrices from the trained-model outputs |

## How to compile the manuscript

1. Install a LaTeX distribution (TeX Live / MiKTeX) or use Overleaf.
2. Upload `main.tex` plus the `figures/*.pdf` files (keep the `figures/` folder
   structure, or adjust `\graphicspath` in `main.tex`).
3. Compile:
   ```
   pdflatex main
   bibtex main
   pdflatex main
   pdflatex main
   ```
   (The bibliography is inline with `thebibliography`, so `bibtex` is optional.)

## How to regenerate the figures

```
pip install matplotlib pillow
python make_figures.py
python make_confusion_figures.py
```

## Reviewer coverage

Every comment from Reviewers 1, 2, and 3 is addressed. See
`response/Response_Sheet.md` for the complete point-by-point map, including the
two requested Nasar et al. references, the dataset detail table, the reformatted
equations, the actual experimental results, the federated-learning evaluation,
the security mechanism composition, the architecture diagram, the comparison
table with recent work, and the rewritten abstract/conclusion.

> Research prototype only — not a medical device. The implemented system and its
> metrics are the basis for all reported numbers. Authors should verify
> plagiarism (Turnitin <10%) and AI content with the venue tools before CMT
> upload.
