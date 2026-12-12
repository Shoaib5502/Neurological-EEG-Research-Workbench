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

## EEG engine demonstration runs (synthetic-only)

These runs exercise the new `backend/eeg_engine` pipeline end to end. They are
**software-development diagnostics on synthetic data**, not real-patient or
clinical performance. The deep CNN-LSTM run is deliberately small and is not
claimed to outperform the classical models.

| Run | Data | Participants (train/holdout) | Model | Holdout accuracy | Balanced accuracy | Macro F1 | ROC-AUC |
|---|---|---|---:|---|---:|---:|---:|
| Classical, Alzheimer's vs Healthy | Synthetic reference-informed features | 144 / 36 | Random Forest (selected by CV) | 94.44% | 93.75% | 94.29% | 100.00% |
| Deep CNN-LSTM, Parkinson's vs Healthy | Synthetic raw windows (128 Hz, 64 ch, 4 s) | 18 / 6 | CNN-LSTM (18 epochs max, 6 run) | 75.00% | 68.75% | 69.75% | 53.13% |

Notes:

- Both runs use participant-independent splits; no window crosses partitions.
- The classical result reuses the same simulator family as training, so it
  measures separability of the hand-authored synthetic profiles only.
- The deep CNN-LSTM demo used only 24 synthetic participants and 6 epochs; its
  near-chance ROC-AUC is reported as-is to avoid overclaiming. A meaningful
  comparison requires larger, real, independently collected cohorts.
- Model artifacts and registry entries are under `outputs/eeg_engine/`.
