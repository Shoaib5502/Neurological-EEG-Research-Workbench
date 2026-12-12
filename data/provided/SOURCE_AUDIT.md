# Supplied 4-class feature file audit

Input archive: `neurological_4class_500.zip` (provided by the user in this conversation).

- CSV rows: 500
- Numeric columns: 16 (`feature_1` ... `feature_16`)
- Label column: `diagnosis`
- Labels before deduplication: Healthy 125, Alzheimer's 125, Parkinson's 125, Epilepsy 125
- Missing values: none
- Exact duplicate feature vectors: 59 duplicate rows; no duplicate feature vector had conflicting labels
- Distinct feature vectors after exact deduplication: 441
- Alzheimer's distinct vectors after deduplication: 66; other classes: 125 each
- Participant IDs: absent
- Feature dictionary / units / EEG channel mapping: absent
- Source dataset / provenance / collection protocol: not supplied

The archive name and class labels do not establish that these are real patient observations, unique patients, or EEG-derived features. The project retains this as a separate user-provided feature table with unverified provenance. The optional baseline training script uses a deduplicated stratified row split, not a participant split.

Additional statistical observation: feature-wise class means are approximately zero and standard deviations approximately one across the four labels, suggesting standardisation was applied. This alone does not identify how, when or on what population the standardisation was fitted. The high baseline classification score may depend on relationships between features that cannot be interpreted without the missing feature dictionary and provenance.
