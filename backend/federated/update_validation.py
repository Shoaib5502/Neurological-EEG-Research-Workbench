"""Strict bounds/schema validation for client model updates."""
import math

MAX_TENSORS = 256
MAX_TENSOR_ELEMENTS = 2_000_000
MAX_TOTAL_ELEMENTS = 5_000_000
MAX_EXAMPLES = 10_000_000


def validate_update(weights, num_examples: int):
    if not isinstance(weights, list) or not weights or len(weights) > MAX_TENSORS:
        raise ValueError("weights must be a non-empty list with at most 256 tensors")
    if not isinstance(num_examples, int) or isinstance(num_examples, bool) or not 1 <= num_examples <= MAX_EXAMPLES:
        raise ValueError("num_examples must be between 1 and 10000000")
    normalized, total = [], 0
    for tensor in weights:
        if not isinstance(tensor, list) or not tensor or len(tensor) > MAX_TENSOR_ELEMENTS:
            raise ValueError("each model tensor must be a non-empty flat list within size limits")
        # Layer lengths may differ across a neural model; FedAvg checks that corresponding
        # layers match between clients, not that every layer has the same shape.
        total += len(tensor)
        if total > MAX_TOTAL_ELEMENTS:
            raise ValueError("update exceeds total element limit")
        row = []
        for value in tensor:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("model weights must be finite numeric values")
            if abs(value) > 1e12:
                raise ValueError("model weight magnitude exceeds limit")
            row.append(float(value))
        normalized.append(row)
    return normalized
