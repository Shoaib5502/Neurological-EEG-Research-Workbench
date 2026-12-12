# Dataset validation record

Checked against public dataset records and repository participant metadata on 2026-12-13.

| Source | Verified metadata | Label mapping in example config |
|---|---|---|
| CHB-MIT v1.0.0 | 22 pediatric subjects with intractable seizures; 23 case folders because one subject has a second case; 664 EDF files; 198 seizure events in the current collection; 256 Hz; 23/24/26 channels in most files | Cohort label `Epilepsy` is an exploratory patient-cohort label only; event labels are not diagnoses |
| ds004584 v1.0.0 | 149 participants; 100 PD and 49 controls; `participants.tsv` columns include `participant_id`, `GROUP`; values `PD` and `Control`; 64-channel BrainVision; 2-minute eyes-open rest | `PD` -> Parkinson's; `Control` -> Healthy |
| ds004504 v1.0.9 | 88 participants; `participants.tsv` uses `Group`; values `A`, `C`, `F`; A=36 Alzheimer's, C=29 controls, F=23 FTD; 19-channel eyes-closed EEG at 500 Hz | `A` -> Alzheimer's; `C` -> Healthy; `F` excluded |

Primary references:
- CHB-MIT: https://physionet.org/content/chbmit/1.0.0/ ; DOI 10.13026/C2K01R
- ds004584 participant metadata: https://raw.githubusercontent.com/OpenNeuroDatasets/ds004584/main/participants.tsv
- ds004584 dataset description: https://github.com/OpenNeuroDatasets/ds004584
- ds004504 participant metadata: https://raw.githubusercontent.com/OpenNeuroDatasets/ds004504/main/participants.tsv
- ds004504 dataset description: https://github.com/OpenNeuroDatasets/ds004504/blob/main/README

Important caveats:
- Dataset participant totals sum to 259 (22 + 149 + 88) before excluding FTD; the requested four-class cohort count would be 236 if all records are usable and no participant overlap exists (36 AD + 100 PD + 22 epilepsy + 78 controls). These are source-reported participant counts, not a quality-controlled count in this project.
- The CHB-MIT archive has 23 cases but 22 people; chb21 is a later recording of the same person as chb01. The current manifest keys subjects by case folder and therefore must be manually reconciled for this repeated participant before subject-level splitting. Do not treat chb01 and chb21 as independent people. A corrected identity mapping must be added before final evaluation.
- The cohort protocols differ materially (pediatric prolonged monitoring vs adult brief resting EEG; different montage, acquisition systems and eye conditions). Healthy controls come from two different studies. Cross-cohort disease classification is therefore confounded and not clinically validated.
