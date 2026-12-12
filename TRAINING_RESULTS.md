# Training run summary — synthetic / exploratory only

Run seed: `20261213` for generated data; model split seed: `42`.

## Reference-informed synthetic EEG models

| Task | Synthetic participants | Holdout participants | Selected model | Holdout accuracy | Balanced accuracy | Macro F1 | ROC-AUC OVR |
|---|---:|---:|---|---:|---:|---:|---:|
| Healthy / Alzheimer's / FTD | 216 | 54 | Logistic Regression | 75.93% | 75.93% | 75.58% | 87.71% |
| Healthy / Parkinson's | 144 | 36 | Random Forest | 94.44% | 94.44% | 94.44% | 93.52% |
| Ictal-like / non-ictal-like | 144 | 36 | Logistic Regression | 100.00% | 100.00% | 100.00% | 100.00% |

All three results are **synthetic holdout diagnostics only**. The same hand-authored simulator family produced training and holdout data. In particular, the perfect seizure-event result indicates that the simulated event signature is readily separable under this simulator; it does not establish seizure detection performance on EEG recordings.

## User-provided four-class feature table

| Item | Result |
|---|---:|
| Original rows | 500 |
| Exact duplicate feature rows removed | 59 |
| Distinct feature vectors retained | 441 |
| Train / holdout rows | 330 / 111 |
| Selected model | HistGradientBoosting |
| Holdout accuracy | 90.99% |
| Balanced accuracy | 90.68% |
| Macro F1 | 90.42% |
| Macro ROC-AUC OVR | 98.66% |

These are feature-row results on a table with unverified provenance, unknown feature meanings and no participant IDs. They cannot be called patient-level results or clinical accuracy. See `data/provided/SOURCE_AUDIT.md`.
