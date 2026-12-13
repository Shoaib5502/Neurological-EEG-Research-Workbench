"""Opaque random Brain ID generation; never derived from identity or diagnosis."""
import uuid


def new_brain_id() -> str:
    return str(uuid.uuid4())
