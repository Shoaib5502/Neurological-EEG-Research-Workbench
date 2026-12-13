"""1-D CNN for multichannel EEG windows.

Input convention: ``(n_timesteps, n_channels)`` — Conv1D slides over time and
mixes channels via 1x1-like channel combinations learned by the filters. Use
:func:`backend.eeg_engine.models.deep_data.windows_to_sequences` to convert
``(n_channels, n_timesteps)`` arrays.
"""

from __future__ import annotations

from typing import Sequence, Tuple


def build_cnn(
    input_shape: Tuple[int, int],
    n_classes: int,
    filters: Sequence[int] = (32, 64),
    kernel_size: int = 5,
    dropout: float = 0.3,
    learning_rate: float = 1e-3,
    dense_units: int = 64,
):
    """Build and compile a 1-D CNN.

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
    for index, n_filters in enumerate(filters):
        x = keras.layers.Conv1D(
            filters=int(n_filters),
            kernel_size=int(kernel_size),
            padding="same",
            activation="relu",
            name=f"conv_{index + 1}",
        )(x)
        x = keras.layers.BatchNormalization(name=f"bn_{index + 1}")(x)
        x = keras.layers.MaxPooling1D(pool_size=2, name=f"pool_{index + 1}")(x)
        x = keras.layers.Dropout(dropout, name=f"dropout_{index + 1}")(x)
    x = keras.layers.GlobalAveragePooling1D(name="global_avg_pool")(x)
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

    model = keras.Model(inputs=inputs, outputs=outputs, name="eeg_cnn")
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=learning_rate),
        loss=loss,
        metrics=metrics,
    )
    return model
