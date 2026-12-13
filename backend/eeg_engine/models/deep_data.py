"""Helpers for deep-learning sequence data and label encoding."""

from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

import numpy as np


def windows_to_sequences(windows) -> np.ndarray:
    """Convert ``(n_windows, n_channels, n_samples)`` to ``(n, n_samples, n_channels)``."""
    array = np.asarray(windows)
    if array.ndim == 2:
        array = array[None, ...]
    if array.ndim != 3:
        raise ValueError(f"Expected (n_windows, n_channels, n_samples); got {array.shape}")
    return np.transpose(array, (0, 2, 1)).astype("float32")


def encode_labels(labels: Sequence, class_order: Sequence[str] | None = None) -> Tuple[np.ndarray, List[str]]:
    """Encode string labels as integer targets.

    Returns ``(y, class_order)``. For binary tasks ``y`` is 0/1; for multiclass
    ``y`` is the class index (sparse categorical).
    """
    labels = np.asarray(labels).astype(str)
    if class_order is None:
        class_order = sorted(np.unique(labels).tolist())
    class_order = list(class_order)
    mapping = {name: index for index, name in enumerate(class_order)}
    unknown = sorted(set(labels.tolist()) - set(mapping))
    if unknown:
        raise ValueError(f"Labels not present in class_order: {unknown}")
    y = np.array([mapping[label] for label in labels], dtype=np.int64)
    return y, class_order


def class_weights(y: np.ndarray) -> Dict[int, float]:
    """Balanced class weights for ``sparse_categorical_crossentropy``."""
    classes, counts = np.unique(y, return_counts=True)
    total = float(counts.sum())
    n_classes = len(classes)
    return {int(cls): total / (n_classes * float(count)) for cls, count in zip(classes, counts)}


def validation_split(groups: Sequence, test_size: float = 0.2, seed: int = 42):
    """Participant-independent split used for deep-learning validation."""
    from .evaluate import participant_independent_split

    return participant_independent_split(groups, test_size=test_size, seed=seed)
