"""TLS-protected Flower server startup helper with allowlisted client-token checks."""
from __future__ import annotations
import os
from pathlib import Path


def _read_required(name: str) -> bytes:
    path = os.getenv(name)
    if not path:
        raise RuntimeError(f"Set {name} to a TLS certificate/key file; Flower refuses insecure startup")
    return Path(path).read_bytes()


def start_flower_server(address: str = "0.0.0.0:8080", min_clients: int = 2, rounds: int = 3):
    try:
        import flwr as fl
    except ImportError as exc:
        raise RuntimeError("Install backend/requirements.txt to use the Flower server") from exc
    from backend.federated.strategy import build_flower_strategy
    root_ca = _read_required("FLOWER_ROOT_CA_PATH")
    server_cert = _read_required("FLOWER_SERVER_CERT_PATH")
    server_key = _read_required("FLOWER_SERVER_KEY_PATH")
    initial_path = os.getenv("FLOWER_INITIAL_PARAMETERS_PATH")
    if not initial_path:
        raise RuntimeError("Set FLOWER_INITIAL_PARAMETERS_PATH to a trusted .npz model-parameter bundle")
    import numpy as np
    from flwr.common import ndarrays_to_parameters
    with np.load(initial_path, allow_pickle=False) as archive:
        keys = sorted(archive.files)
        if not keys:
            raise RuntimeError("FLOWER_INITIAL_PARAMETERS_PATH contains no arrays")
        initial_parameters = ndarrays_to_parameters([archive[key] for key in keys])
    strategy = build_flower_strategy(min_clients, initial_parameters=initial_parameters)
    fl.server.start_server(server_address=address,
                           config=fl.server.ServerConfig(num_rounds=rounds),
                           strategy=strategy,
                           certificates=(root_ca, server_cert, server_key))


def start_flower_client(local_train, initial_parameters, server_address: str):
    """Connect one local client over TLS; server authenticates it using its allowlisted token."""
    try:
        import flwr as fl
    except ImportError as exc:
        raise RuntimeError("Install backend/requirements.txt to use Flower clients") from exc
    from backend.federated.client import build_flower_client
    client = build_flower_client(local_train, initial_parameters)
    root_ca = _read_required("FLOWER_ROOT_CA_PATH")
    fl.client.start_client(server_address=server_address, client=client.to_client(),
                           root_certificates=root_ca, insecure=False)


if __name__ == "__main__":
    start_flower_server()
