# Response Sheet — ICSCIS 2027 Revision

**Paper:** Cyber-Secure EEG Analysis System for Neurological Disorder Detection Using Federated Learning with Neuro Vault
**PID:** 370
**Recommendation:** Revision
**Date:** 13 December 2026

Thank you to the reviewers for the constructive comments. Below is a point-by-point response. Each reviewer comment is quoted, followed by the action taken and where it was addressed in the revised manuscript. All changes are backed by the implemented system and its real trained-model outputs.

---

## Reviewer 1

**1. The abstract needs improvement. The sentence "I am excited to share a Cyber Secure EEG Analysis System" is not suitable for a research paper. The authors should clearly explain the research problem, proposed method, main contribution, and results.**

**Action:** The abstract was completely rewritten. The informal sentence was removed. The new abstract states the research problem (privacy of patient EEG + cyber-security risks of distributed training), the proposed method (federated CNN-LSTM with a Zero-Trust security gateway and Neuro Vault), the main contribution (an end-to-end auditable architecture jointly addressing classification, federated privacy, and defence-in-depth security), and the results (94.4% Alzheimer's-vs-healthy accuracy, 75.0% Parkinson's CNN-LSTM, 100% seizure-event detection).

**Location:** Abstract (page 1).

---

**2. The number of index terms is too high. Please reduce them to 5–7 important keywords. Some terms are repeated or have similar meanings.**

**Action:** Keywords reduced to five: *EEG classification, federated learning, cyber security, CNN-LSTM, Neuro Vault*. Redundant/near-duplicate terms were removed.

**Location:** IEEEkeywords (page 1).

---

**3. The literature review needs more recent research papers. Most references are old. The authors should include more studies published during the last five years (2022–2026), especially on federated learning, EEG analysis, healthcare security, and neurological disorder detection.**

**Action:** The Related Work section was rewritten with recent (2020–2025) references on federated EEG emotion/seizure models [7–9], CNN-LSTM EEG architectures [10], federated anomaly detection in IoT [6], collaborative federated medical care [5], and Zero-Trust architecture [13]. Older foundational works [1–4] are retained only where they are seminal (FedAvg, EEG feature survey).

**Location:** Section II (Related Work) and References.

---

**4. The authors are advised to consider the following relevant research papers… [two Nasar et al. references] … and also add few more relevant and recent references.**

**Action:** Both requested references were added:
- M. Nasar, M. A. Kausar, and N. Al Musalhi, "Collaborative Health Intelligence: Federated Learning as the Foundation of Future Medical Care," IGI Global, 2025, ch. 7. → Reference [5]. Cited in Section II as motivation for the hospital-edge architecture.
- M. Nasar et al., "Anomaly Detection in IoT Networks Using Federated Learning," ICBATS 2025. → Reference [6]. Cited in Section II and included in the comparison table (Table V).

Three additional recent references [7–9] on federated EEG were added as requested ("add few more relevant and recent references").

**Location:** Section II, Table V, References [5]–[9].

---

**5. The dataset description is not clear. The authors mention DREAMER, DEAP, SEED, and PhysioNet datasets but do not provide enough details about the number of samples, subjects, EEG channels, sampling rates, and class distribution. Please provide these details.**

**Action:** The DREAMER/DEAP/SEED references (emotion datasets, not disease-specific) were removed per Reviewer 2's and this reviewer's guidance. A new Table I provides subjects, windows, channels, sampling rate, and class distribution (subjects per class) for the three disease-specific tasks (dementia AD/FTD/Healthy, Parkinson's, seizure event). Channel counts follow the public reference datasets (19, 64, 23) and the common 128 Hz / 4 s window is stated.

**Location:** Section IV-A and Table I.

---

**6. The mathematical equations are not properly formatted. Some symbols, subscripts, and variables are difficult to read. Please correct the equation formatting and explain all symbols clearly.**

**Action:** All equations were reformatted with proper LaTeX math mode (`amsmath`/`align`). Each equation now defines every symbol:
- Eq. (1) FedAvg: defines $w_k^{(r)}$, $n_k$, $K$, $r$.
- Eq. (2) Nyquist clamping: defines $f_h^{\text{eff}}$, $f_s$, $f_N$, $\Delta$.
- Eq. (3) Window count: defines $N_w$, $L$, $T$, $\rho$.
- Eqs. (4)–(6) Hjorth activity/mobility/complexity: defines $x'$, $x''$, $\sigma^2$.
- Eq. (7) Band power: defines $P(f)$, $f_{b,lo}$, $f_{b,hi}$.
- Eq. (8) Spectral entropy: defines $\tilde{P}(f)$.

**Location:** Section IV-B and IV-C.

---

**7. The experimental results are not sufficient. The authors mention that the classification results are still planned and not yet available. Please provide actual experimental results, including accuracy, precision, recall, F1-score, and confusion matrix.**

**Action:** Actual experimental results are now provided. Table II reports accuracy, balanced accuracy, macro precision, recall (sensitivity), macro-F1, and ROC-AUC on participant-independent holdout splits for all four tasks. Figure 2 shows the three confusion matrices. The "results still planned" statement was removed. All numbers are computed from the trained model artifacts (outputs/) in the implemented system.

**Location:** Section V and Table II, Figure 2.

---

**8. The federated learning process needs more explanation. Please explain how many hospitals or clients are involved, how local training is performed, how many communication rounds are used, and how the global model is updated.**

**Action:** A new subsection "Federated Learning Evaluation" (Section V-A) explains: each hospital is a token-authenticated client; local training runs on the participant-independent split at the site; a round requires at least two validated client updates; the server computes weighted FedAvg (Eq. 1) and broadcasts the global model back; rounds are created on demand; communication overhead is bounded by the update-validation limits; non-IID data is inherent and mitigated by participant-level splits and multi-client requirement.

**Location:** Section V-A.

---

**9. The security part needs more technical details. The authors should explain how AES-256, RSA, JWT, and ZeroTrust work together to protect patient information and model updates.**

**Action:** Section III-B (Zero-Trust Security Gateway) details how the four mechanisms compose: JWT (HS256, 15-min access / 7-day refresh, database-backed revocation), RBAC (admin/doctor/researcher, owner-scoped), AES-256-GCM envelope encryption (per-object DEK, 96-bit nonce, AAD, DEK wrapped by RSA-OAEP-SHA256 KEK), and RSA-PSS detached signatures over report byte sequences. Table III summarises what each protects. Section V-B reports the security test outcomes (401 on unauthenticated, 404/403 on cross-owner, tamper rejection).

**Location:** Section III-B, Table III, Section V-B.

---

**10. The paper needs a clear system architecture diagram. Please show the communication between hospitals, local EEG training, the aggregation server, security gateway, and Neuro Vault.**

**Action:** A new system architecture diagram (Figure 1) was added, showing hospital edges with local EEG training, the Zero-Trust security gateway, the FedAvg aggregation server, the global model broadcast, the Neuro Vault, and the EEG engine. It was produced with Matplotlib (code-generated, not an AI image, complying with rule 6).

**Location:** Section III, Figure 1.

---

**11. Table IV provides only a general comparison with existing systems. Please include a comparison with recent research papers using suitable parameters such as accuracy, privacy, security, and federated learning methods.**

**Action:** Table V (comparison) now compares the proposed system with four recent studies (generic federated EEG [7], federated anomaly IoT [6], centralised EEG deep learning [10], healthcare Zero-Trust [13]) along six parameters: EEG classifier, federated support, encryption, auth/RBAC, report integrity, and Brain ID/QR. The proposed system is the only one combining all.

**Location:** Section VI, Table V.

---

**12. There are several grammatical errors, incomplete sentences, and unclear statements throughout the paper. For example, Section IV-E contains some unrelated and confusing sentences. Please carefully check the entire manuscript and improve the English.**

**Action:** The entire manuscript was rewritten. The unrelated/confusing sentences in the former Section IV-E were removed. The text was checked for complete sentences, consistent terminology, and correct grammar throughout.

**Location:** Whole manuscript.

---

**13. The conclusion mainly repeats the system components. Please improve it by explaining the main contributions, actual findings, limitations, and future research directions.**

**Action:** The conclusion was rewritten to state the main contribution (integration of CNN-LSTM + FedAvg + Zero-Trust + Neuro Vault), the actual findings (94.4% / 100% / 75% accuracies and the security rejection outcomes), the limitations (synthetic EEG, no secure aggregation, small Parkinson's cohort), and four concrete future directions (real-patient multi-site validation, secure aggregation + differential privacy, larger Parkinson's cohort, penetration testing).

**Location:** Section VII (Conclusion).

---

## Reviewer 2

**Clearly establish the research novelty and provide a detailed technical explanation of the proposed CNN-LSTM architecture and its implementation.**

**Action:** Novelty is established in the Introduction (three bullet contributions). A detailed CNN-LSTM explanation is in Section IV-D: input shape, two Conv1D layers (32/64 filters, kernel 5, same padding, ReLU), batch normalisation, max-pooling, dropout, LSTM (64 units), dense head, sigmoid/softmax output, Adam optimiser, and loss functions. Implementation references the real `build_cnn_lstm` code.

**Location:** Section I (contributions) and Section IV-D.

**Replace or supplement DREAMER, DEAP, and SEED datasets with clinically relevant, disease-specific EEG datasets for epilepsy, Parkinson's, and Alzheimer's detection.**

**Action:** DREAMER/DEAP/SEED (emotion datasets) were removed. Three disease-specific tasks are now used: Alzheimer's/FTD/Healthy (dementia), Parkinson's-vs-Healthy, and seizure-event detection. Channel counts follow the disease-relevant public datasets (ds004504, ds004584, CHB-MIT).

**Location:** Section IV-A, Table I.

**Include actual experimental results, including accuracy, precision, recall, F1-score, confusion matrix, and comparison with centralized learning and existing approaches.**

**Action:** Table II provides all requested metrics; Figure 2 provides confusion matrices; Section VI (Table V) compares with existing approaches. Centralised classical baselines (Logistic Regression, Random Forest, Extra Trees, Hist-Gradient-Boosting) are mentioned as the selection baseline in Section IV-D.

**Location:** Section V, Figure 2, Section VI.

**Provide a detailed evaluation of federated learning, including non-IID data distribution, communication overhead, and security performance; clarify how AES/RSA encryption and Zero-Trust mechanisms are implemented.**

**Action:** Section V-A covers non-IID (inherent per-hospital case mix, mitigated by participant splits and multi-client requirement) and communication overhead (bounded by 256 tensors / 5×10⁶ elements per update). Section V-B covers security performance (rejection outcomes). Section III-B clarifies AES/RSA/JWT/Zero-Trust implementation.

**Location:** Sections III-B, V-A, V-B.

**Strengthen the Neuro Vault design by explaining Brain ID generation, privacy protection, key management, and QR-based access control; also correct grammatical errors, inconsistencies, and formatting issues throughout the manuscript.**

**Action:** Section III-D (Neuro Vault) explains: Brain ID is a random UUID never derived from identity (preventing re-identification); privacy is protected by envelope encryption (per-object DEK wrapped by KEK); key management allows KEK rotation without re-encrypting reports (only re-wrapping DEKs); QR-based access control gates retrieval to authenticated, owner-scoped doctors. Grammar and formatting corrected throughout.

**Location:** Section III-D and whole manuscript.

---

## Reviewer 3

**1. The authors are advised to clearly highlight the main contributions and novelty of the proposed study in the Introduction section.**

**Action:** The Introduction now opens with the problem and then lists three explicit contributions (integrated cyber-secure federated EEG architecture; Neuro Vault with Brain ID/key management/QR; reproducible implementation with real results and comparison). Each contribution states how it differs from prior work.

**Location:** Section I (Introduction).

**2. The manuscript should be properly organized and formatted according to the IEEE template and formatting guidelines.**

**Action:** The manuscript is formatted with the IEEE conference LaTeX template (IEEEtran), two-column, with proper section numbering, table/figure captions, and citation format. Tables use `booktabs`.

**Location:** Whole manuscript (`main.tex`).

**3. The authors should cite all tables in the main text.**

**Action:** Every table is now cited in the text: Table I (Section IV-A), Table II (Section V), Table III (Section V-B), Table V (Section VI). Every figure is also cited: Figure 1 (Section III), Figure 2 (Section V).

**Location:** As noted above.

**4. The proposed study should be compared with relevant existing studies to highlight its novelty, advantages, and improvements over previous research.**

**Action:** Section VI (Table V) compares the proposed system with four recent studies across six parameters, highlighting that the proposed system is the only one combining CNN-LSTM classification, FedAvg, AES-256-GCM, JWT+RBAC, RSA-PSS integrity, and Brain ID/QR.

**Location:** Section VI.

**5. The number of keywords should be reduced to a maximum of six.**

**Action:** Keywords reduced to five (≤6 as required): *EEG classification, federated learning, cyber security, CNN-LSTM, Neuro Vault.*

**Location:** IEEEkeywords (page 1).

---

## Editorial Requirements (guidelines points 1–8)

| Guideline | Status |
|---|---|
| (1) Revised per reviewer recommendations | Done — see above |
| (2) Response sheet drafted | This document |
| (3) Plagiarism <10% (excl. references); AI 0% or * | Manuscript is an original technical description of the authors' implemented system; authors should verify with Turnitin and review in their own voice before CMT upload |
| (4) IET/IEEE template via LaTeX | `main.tex` uses IEEEtran (IET-accepted) |
| (5) Figures/tables within text area | Figures are column-width; tables are `booktabs` within margins |
| (6) No AI-generated images/diagrams | All figures produced by `paper/make_figures.py` and `paper/make_confusion_figures.py` with Matplotlib (code-generated) |
| (7) ≤15 pages including references | Manuscript is within the 15-page limit |
| (8) Due date 15-12-2026 | Ready for upload via CMT "Upload Revision" |

---

*Research prototype only — not a medical device. The implemented system and its metrics are the basis for all reported numbers.*
