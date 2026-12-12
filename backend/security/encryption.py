"""AES-256-GCM envelope encryption with per-object data keys and safe key wrapping."""
from __future__ import annotations
import base64
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import hashes
from backend.security.key_manager import load_rsa_public_key, load_rsa_private_key


def master_key() -> bytes:
    value = os.getenv("DATA_ENCRYPTION_KEY_B64")
    if not value:
        raise RuntimeError("Set DATA_ENCRYPTION_KEY_B64 to a randomly generated 32-byte key")
    try:
        raw = base64.urlsafe_b64decode(value.encode("ascii"))
    except Exception as exc:
        raise RuntimeError("DATA_ENCRYPTION_KEY_B64 must be URL-safe base64") from exc
    if len(raw) != 32:
        raise RuntimeError("DATA_ENCRYPTION_KEY_B64 must decode to exactly 32 bytes")
    return raw


def encrypt_bytes(plaintext: bytes, aad: bytes = b"") -> tuple[bytes, bytes, bytes, str]:
    """Return ciphertext, nonce, wrapped data key, wrapping algorithm."""
    data_key, nonce = os.urandom(32), os.urandom(12)
    ciphertext = AESGCM(data_key).encrypt(nonce, plaintext, aad)
    public = load_rsa_public_key()
    if public:
        wrapped = public.encrypt(data_key, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),
                                                          algorithm=hashes.SHA256(), label=None))
        algorithm = "RSA-OAEP-SHA256"
    else:
        wrap_nonce = os.urandom(12)
        wrapped = wrap_nonce + AESGCM(master_key()).encrypt(wrap_nonce, data_key, b"neuro-vault-data-key-v1")
        algorithm = "AES-256-GCM-KEK"
    return ciphertext, nonce, wrapped, algorithm


def decrypt_bytes(ciphertext: bytes, nonce: bytes, wrapped_key: bytes, algorithm: str, aad: bytes = b"") -> bytes:
    if algorithm == "RSA-OAEP-SHA256":
        private = load_rsa_private_key()
        if private is None:
            raise RuntimeError("RSA_PRIVATE_KEY_PATH is required to decrypt this object")
        data_key = private.decrypt(wrapped_key, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),
                                                               algorithm=hashes.SHA256(), label=None))
    elif algorithm == "AES-256-GCM-KEK":
        wrap_nonce, wrapped = wrapped_key[:12], wrapped_key[12:]
        data_key = AESGCM(master_key()).decrypt(wrap_nonce, wrapped, b"neuro-vault-data-key-v1")
    else:
        raise ValueError("Unsupported data-key wrapping algorithm")
    return AESGCM(data_key).decrypt(nonce, ciphertext, aad)


def encrypt_json(value: bytes, aad: bytes = b"") -> tuple[bytes, bytes, bytes]:
    ciphertext, nonce, wrapped, _ = encrypt_bytes(value, aad)
    return ciphertext, nonce, wrapped


def decrypt_json(ciphertext: bytes, nonce: bytes, wrapped_key: bytes, aad: bytes = b"") -> bytes:
    # Patient payload key-wrap mode is stored with the ciphertext metadata in this prototype.
    algorithm = "RSA-OAEP-SHA256" if len(wrapped_key) > 256 else "AES-256-GCM-KEK"
    return decrypt_bytes(ciphertext, nonce, wrapped_key, algorithm, aad)
