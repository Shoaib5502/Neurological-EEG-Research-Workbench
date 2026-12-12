"""Flower client wrapper; local training data remains inside the hospital process."""
from __future__ import annotations
import os


def build_flower_client(local_train, initial_parameters, *, client_id: str | None = None,
                        client_token: str | None = None):
    """Create a Flower NumPyClient around a caller's local-only training function.

    local_train(parameters, config) -> (updated_parameters, num_examples, metrics).
    The client sends its configured opaque ID and bearer credential in Flower fit-result
    metadata. Use the `start_flower_client` TLS helper for network training.
    """
    try:
        import flwr as fl
    except ImportError as exc:
        raise RuntimeError("Install backend/requirements.txt to use Flower clients") from exc
    client_id = client_id or os.getenv("FLOWER_CLIENT_ID")
    client_token = client_token or os.getenv("FLOWER_CLIENT_TOKEN")

    class LocalEEGClient(fl.client.NumPyClient):
        def get_parameters(self, config):
            return initial_parameters

        def fit(self, parameters, config):
            if not client_id or not client_token or len(client_token) < 32:
                raise RuntimeError("Set FLOWER_CLIENT_ID and a random FLOWER_CLIENT_TOKEN (32+ chars)")
            updated, count, metrics = local_train(parameters, config)
            public_metrics = {key: value for key, value in (metrics or {}).items()
                              if key not in {"fl_client_id", "fl_auth_token"}}
            public_metrics["fl_client_id"] = client_id
            public_metrics["fl_auth_token"] = client_token
            return updated, int(count), public_metrics

        def evaluate(self, parameters, config):
            # No evaluation data leaves the hospital; only explicitly approved aggregate metrics are allowed.
            return 0.0, 0, {}

    return LocalEEGClient()
