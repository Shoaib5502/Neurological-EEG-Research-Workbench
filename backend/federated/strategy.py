"""Flower FedAvg with per-client bearer-token validation before aggregation."""
from __future__ import annotations
import hashlib
import hmac
import json
import os


def _client_tokens():
    try:
        tokens = json.loads(os.getenv("FLOWER_CLIENT_TOKENS_JSON", "{}"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("FLOWER_CLIENT_TOKENS_JSON must be a JSON object of client IDs to tokens") from exc
    if not isinstance(tokens, dict) or not tokens or any(not isinstance(k, str) or not isinstance(v, str) or len(v) < 32 for k, v in tokens.items()):
        raise RuntimeError("Configure FLOWER_CLIENT_TOKENS_JSON with client IDs and random tokens of at least 32 chars")
    return tokens


def build_flower_strategy(min_clients: int = 2, client_tokens: dict[str, str] | None = None,
                          initial_parameters=None):
    """Build Flower's FedAvg strategy and reject unauthenticated/malformed fit results.

    The client credentials are shared bearer tokens delivered in fit-result metadata over
    the configured TLS channel. They authenticate the reporting client to the server but
    do not conceal model updates from the server or constitute secure aggregation.
    """
    try:
        from flwr.server.strategy import FedAvg
        from flwr.common import parameters_to_ndarrays
        import numpy as np
    except ImportError as exc:
        raise RuntimeError("Install backend/requirements.txt to use Flower adapters") from exc
    tokens = client_tokens if client_tokens is not None else _client_tokens()
    if len(tokens) < min_clients:
        raise RuntimeError("Flower client token allowlist must contain at least min_clients entries")
    hashes = {client_id: hashlib.sha256(token.encode()).hexdigest() for client_id, token in tokens.items()}

    class AuthenticatedFedAvg(FedAvg):
        def aggregate_fit(self, server_round, results, failures):
            from backend.federated.update_validation import validate_update
            accepted, seen_ids, canonical_shapes = [], set(), None
            for client_proxy, fit_res in results:
                metrics = fit_res.metrics or {}
                client_id, token = metrics.get("fl_client_id"), metrics.get("fl_auth_token")
                expected = hashes.get(client_id) if isinstance(client_id, str) else None
                if not expected or client_id in seen_ids or not isinstance(token, str):
                    continue
                if not hmac.compare_digest(expected, hashlib.sha256(token.encode()).hexdigest()):
                    continue
                try:
                    arrays = parameters_to_ndarrays(fit_res.parameters)
                    if not arrays or len(arrays) > 256:
                        continue
                    shapes = [tuple(array.shape) for array in arrays]
                    total_elements = sum(array.size for array in arrays)
                    if total_elements > 5_000_000 or any(array.size > 2_000_000 for array in arrays):
                        continue
                    if canonical_shapes is None:
                        canonical_shapes = shapes
                    if shapes != canonical_shapes or any(not np.issubdtype(a.dtype, np.number)
                            or np.issubdtype(a.dtype, np.complexfloating) or not np.isfinite(a).all()
                            for a in arrays):
                        continue
                    flattened = [array.reshape(-1).astype(float).tolist() for array in arrays]
                    validate_update(flattened, fit_res.num_examples)
                except (ValueError, TypeError, OverflowError):
                    continue
                seen_ids.add(client_id)
                # Remove bearer credentials before passing metrics to Flower's aggregator.
                fit_res.metrics = {k: v for k, v in metrics.items() if k not in {"fl_client_id", "fl_auth_token"}}
                accepted.append((client_proxy, fit_res))
            if len(accepted) < min_clients:
                return None, {"authenticated_clients": len(accepted), "aggregation_rejected": True}
            parameters, metrics = super().aggregate_fit(server_round, accepted, failures)
            metrics = dict(metrics or {})
            metrics["authenticated_clients"] = len(accepted)
            return parameters, metrics

    return AuthenticatedFedAvg(fraction_fit=1.0, fraction_evaluate=0.0, min_fit_clients=min_clients,
                               min_evaluate_clients=0, min_available_clients=min_clients,
                               initial_parameters=initial_parameters)
