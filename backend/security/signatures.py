"""RSA-PSS signatures for integrity/authenticity (separate from encryption)."""
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from backend.security.key_manager import load_rsa_private_key, load_rsa_public_key


def sign_bytes(data: bytes) -> bytes | None:
    key = load_rsa_private_key()
    if key is None:
        return None
    return key.sign(data, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH), hashes.SHA256())


def verify_signature(data: bytes, signature: bytes, public_key=None) -> bool:
    key = public_key or load_rsa_public_key()
    if key is None:
        return False
    try:
        key.verify(signature, data, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH), hashes.SHA256())
        return True
    except Exception:
        return False
