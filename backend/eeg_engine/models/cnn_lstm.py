"""Hybrid CNN-LSTM for multichannel EEG sequence input.

The CNN front-end learns local temporal-spatial features from the raw
multichannel sequence; the LSTM back-end models the temporal dynamics of those
features. Input convention: ``(n_timesteps, n_channels)``.

This is a research implementation. Its performance is only claimed when an
actual evaluation supports it; see ``scripts/train_eeg_engine.py``.
"""

from __future__ import annotations

from typing import Sequence, Tuple


def build_cnn_lstm(
    input_shape: Tuple[int, int],
    n_classes: int,
    conv_filters: Sequence[int] = (32, 64),
    kernel_size: int = 5,
    pool_size: int = 2,
    lstm_units: Sequence[int] = (64,),
    dropout: float = 0.3,
    learning_rate: float = 1e-3,
    dense_units: int = 64,
):
    """Build and compile a CNN-LSTM classifier.

    Parameters
    ----------
    input_shape:
        ``(n_timesteps, n_channels)`` — e.g. ``(512, 23)`` for a 4 s window at
        128 Hz with 23 EEG channels.
    n_classes:
        Number of research classes. ``2`` uses a single sigmoid output.
    conv_filters:
        Conv1D filter counts; the last block feeds the LSTM.
    lstm_units:
        LSTM unit counts applied after the CNN features.
    """
    if len(input_shape) != 2:
        raise ValueError(f"input_shape must be (n_timesteps, n_channels); got {input_shape}")
    if n_classes < 2:
        raise ValueError("n_classes must be >= 2")

    import tensorflow as tf
    from tensorflow import keras

    inputs = keras.Input(shape=input_shape, name="eeg_sequence")
    x = inputs
    for index, n_filters in enumerate(conv_filters):
        x = keras.layers.Conv1D(
            filters=int(n_filters),
            kernel_size=int(kernel_size),
            padding="same",
            activation="relu",
            name=f"conv_{index + 1}",
        )(x)
        x = keras.layers.BatchNormalization(name=f"bn_{index + 1}")(x)
        x = keras.layers.MaxPooling1D(pool_size=int(pool_size), name=f"pool_{index + 1}")(x)
        x = keras.layers.Dropout(dropout, name=f"conv_dropout_{index + 1}")(x)

    for index, n_units in enumerate(lstm_units):
        return_sequences = index < len(lstm_units) - 1
        x = keras.layers.LSTM(
            int(n_units),
            return_sequences=return_sequences,
            dropout=dropout,
            name=f"lstm_{index + 1}",
        )(x)

    x = keras.layers.Dense(dense_units, activation="relu", name="dense")(x)
    x = keras.layers.Dropout(dropout, name="dropout_dense")(x)

    if n_classes == 2:
        outputs = keras.layers.Dense(1, activation="sigmoid", name="probability")(x)
        loss = "binary_crossentropy"
        metrics = [keras.metrics.AUC(name="auc"), keras.metrics.BinaryAccuracy(name="accuracy")]
    else:
        outputs = keras.layers.Dense(n_classes, activation="softmax", name="probability")(x)
        loss = "sparse_categorical_crossentropy"
        metrics = [keras.metrics.SparseCategoricalAccuracy(name="accuracy")]

    model = keras.Model(inputs=inputs, outputs=outputs, name="eeg_cnn_lstm")
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=learning_rate),
        loss=loss,
        metrics=metrics,
    )
    return model
