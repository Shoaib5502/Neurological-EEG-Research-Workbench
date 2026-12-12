"""LSTM for multichannel EEG sequences.

Input convention: ``(n_timesteps, n_channels)``.
"""

from __future__ import annotations

from typing import Sequence, Tuple


def build_lstm(
    input_shape: Tuple[int, int],
    n_classes: int,
    units: Sequence[int] = (64,),
    dropout: float = 0.3,
    learning_rate: float = 1e-3,
    dense_units: int = 64,
):
    """Build and compile an LSTM classifier.

    Parameters
    ----------
    input_shape:
        ``(n_timesteps, n_channels)``.
    n_classes:
        Number of research classes. ``2`` uses a single sigmoid output.
    """
    if len(input_shape) != 2:
        raise ValueError(f"input_shape must be (n_timesteps, n_channels); got {input_shape}")
    if n_classes < 2:
        raise ValueError("n_classes must be >= 2")

    import tensorflow as tf
    from tensorflow import keras

    inputs = keras.Input(shape=input_shape, name="eeg_sequence")
    x = inputs
    for index, n_units in enumerate(units):
        return_sequences = index < len(units) - 1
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

    model = keras.Model(inputs=inputs, outputs=outputs, name="eeg_lstm")
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=learning_rate),
        loss=loss,
        metrics=metrics,
    )
    return model
