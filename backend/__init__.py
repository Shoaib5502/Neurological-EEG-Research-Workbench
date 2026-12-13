"""Neurological EEG Research Workbench backend packages.

EEG acquisition, processing and model-serving components live in :mod:`backend.eeg_engine`.
Security, account, Neuro Vault and federated-learning services are registered by
:mod:`backend.main` and documented in ``docs/MEMBER2_BACKEND.md``.
"""

__all__ = ["eeg_engine"]
