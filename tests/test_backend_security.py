import base64
import os
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from backend.security.signatures import sign_bytes
from backend.neuro_vault.report_storage import encrypt_report, decrypt_report

from backend.security.password_hashing import hash_password, verify_password
from backend.security.encryption import encrypt_bytes, decrypt_bytes
from backend.security.signatures import verify_signature
from backend.federated.aggregation import fedavg
from backend.federated.strategy import build_flower_strategy
from backend.federated.update_validation import validate_update


def test_argon2_hash_and_password_mismatch():
    encoded = hash_password("correct horse battery staple")
    assert encoded.startswith("$argon2id$")
    assert verify_password("correct horse battery staple", encoded)
    assert not verify_password("incorrect password", encoded)
    assert "correct horse" not in encoded


def test_aes_gcm_envelope_encrypts_and_rejects_tampering(monkeypatch):
    monkeypatch.setenv("DATA_ENCRYPTION_KEY_B64", base64.urlsafe_b64encode(os.urandom(32)).decode())
    message = b"private report contents"
    encrypted, nonce, wrapped, algorithm = encrypt_bytes(message, b"report-1")
    assert encrypted != message and len(nonce) == 12
    assert decrypt_bytes(encrypted, nonce, wrapped, algorithm, b"report-1") == message
    with pytest.raises(Exception):
        decrypt_bytes(encrypted[:-1] + bytes([encrypted[-1] ^ 1]), nonce, wrapped, algorithm, b"report-1")


def test_rsa_signature_verification_and_invalid_signature(tmp_path, monkeypatch):
    private = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    private_path, public_path = tmp_path / "private.pem", tmp_path / "public.pem"
    private_path.write_bytes(private.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    public_path.write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo))
    monkeypatch.setenv("RSA_PRIVATE_KEY_PATH", str(private_path))
    monkeypatch.setenv("RSA_PUBLIC_KEY_PATH", str(public_path))
    data = b"signed encrypted report"
    signature = sign_bytes(data)
    assert verify_signature(data, signature)
    assert not verify_signature(data + b"tampered", signature)
    from types import SimpleNamespace
    encrypted, nonce, wrapped, algorithm, report_signature, _digest = encrypt_report(data, "report-123")
    report = SimpleNamespace(id="report-123", pdf_ciphertext=encrypted, nonce=nonce,
                             wrapped_key=wrapped, key_wrap_algorithm=algorithm, signature=report_signature)
    assert algorithm == "RSA-OAEP-SHA256"
    assert decrypt_report(report) == data
    report.signature = bytes([report.signature[0] ^ 1]) + report.signature[1:]
    with pytest.raises(ValueError, match="signature"):
        decrypt_report(report)


def test_flower_strategy_requires_client_authentication_and_fedavg():
    import numpy as np
    from flwr.common import Code, FitRes, Status, ndarrays_to_parameters, parameters_to_ndarrays
    strategy = build_flower_strategy(2, {"hospital-a": "a" * 40, "hospital-b": "b" * 40})
    accepted = []
    for client_id, token, weights in (("hospital-a", "a" * 40, [1.0, 3.0]),
                                      ("hospital-b", "b" * 40, [5.0, 7.0])):
        fit = FitRes(status=Status(code=Code.OK, message=""),
                     parameters=ndarrays_to_parameters([np.array(weights, dtype=np.float32)]),
                     num_examples=1, metrics={"fl_client_id": client_id, "fl_auth_token": token})
        accepted.append((object(), fit))
    parameters, metrics = strategy.aggregate_fit(1, accepted, [])
    assert metrics["authenticated_clients"] == 2
    assert "fl_auth_token" not in accepted[0][1].metrics
    assert np.allclose(parameters_to_ndarrays(parameters)[0], [3.0, 5.0])
    forged = FitRes(status=Status(code=Code.OK, message=""),
                    parameters=ndarrays_to_parameters([np.array([99.0], dtype=np.float32)]),
                    num_examples=1, metrics={"fl_client_id": "hospital-a", "fl_auth_token": "wrong"})
    parameters, metrics = strategy.aggregate_fit(2, [(object(), forged)], [])
    assert parameters is None and metrics["aggregation_rejected"]


def test_fedavg_weighted_aggregation_and_update_validation():
    result = fedavg([([[1.0, 3.0]], 1), ([[5.0, 7.0]], 3)])
    assert result == [[4.0, 6.0]]
    assert fedavg([([[1.0], [2.0, 4.0]], 1), ([[3.0], [6.0, 8.0]], 1)]) == [[2.0], [4.0, 6.0]]
    with pytest.raises(ValueError):
        fedavg([([[float("nan")]], 1), ([[1.0]], 1)])
    with pytest.raises(ValueError):
        validate_update([[1.0, float("inf")]], 4)
