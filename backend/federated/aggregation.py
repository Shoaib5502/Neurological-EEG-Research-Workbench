"""Transparent weighted FedAvg; this is NOT cryptographic secure aggregation."""
from __future__ import annotations
import math
from backend.federated.update_validation import validate_update


def fedavg(updates: list[tuple[list, int]]) -> list[list[float]]:
    if len(updates) < 2:
        raise ValueError("FedAvg requires at least two authenticated clients")
    parsed = [(validate_update(weights, count), count) for weights, count in updates]
    layer_count = len(parsed[0][0])
    signature = [len(layer) for layer in parsed[0][0]]
    for weights, _ in parsed[1:]:
        if len(weights) != layer_count or [len(layer) for layer in weights] != signature:
            raise ValueError("Model update shape mismatch")
    total = sum(count for _, count in parsed)
    result = []
    for layer_index, size in enumerate(signature):
        result.append([sum(weights[layer_index][i] * count for weights, count in parsed) / total
                       for i in range(size)])
    if any(not math.isfinite(value) for layer in result for value in layer):
        raise ValueError("Aggregation generated non-finite values")
    return result
