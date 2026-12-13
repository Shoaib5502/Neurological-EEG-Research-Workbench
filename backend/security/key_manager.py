"""Explicit key loading/generation helpers. Private keys are never bundled in source."""
from __future__ import annotations
import argparse
import base64
import os
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def load_rsa_public_key(path: str | None = None):
    path = path or os.getenv("RSA_PUBLIC_KEY_PATH")
    if not path:
        return None
    return serialization.load_pem_public_key(Path(path).read_bytes())


def load_rsa_private_key(path: str | None = None, password: bytes | None = None):
    path = path or os.getenv("RSA_PRIVATE_KEY_PATH")
    if not path:
        return None
    password = password or (os.getenv("RSA_PRIVATE_KEY_PASSWORD") or "").encode() or None
    return serialization.load_pem_private_key(Path(path).read_bytes(), password=password)


def generate_rsa_keypair(directory: str, bits: int = 4096) -> tuple[Path, Path]:
    if bits < 3072:
        raise ValueError("RSA keys must be at least 3072 bits; production default is 4096")
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    private_path, public_path = target / "rsa-private.pem", target / "rsa-public.pem"
    if private_path.exists() or public_path.exists():
        raise FileExistsError("Refusing to overwrite existing RSA key material")
    private = rsa.generate_private_key(public_exponent=65537, key_size=bits)
    passphrase = os.getenv("RSA_PRIVATE_KEY_PASSWORD")
    encryption = (serialization.BestAvailableEncryption(passphrase.encode()) if passphrase
                  else serialization.NoEncryption())
    private_bytes = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, encryption)
    public_bytes = private.public_key().public_bytes(serialization.Encoding.PEM,
                                                      serialization.PublicFormat.SubjectPublicKeyInfo)
    # Create private key file with restrictive permissions from the first write.
    descriptor = os.open(private_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as private_file:
        private_file.write(private_bytes)
    public_path.write_bytes(public_bytes)
    return private_path, public_path


def new_master_key() -> str:
    """Return a URL-safe, base64-encoded 256-bit key for DATA_ENCRYPTION_KEY_B64."""
    return base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate local RSA-4096 keypair; keep private key out of Git.")
    parser.add_argument("--generate", action="store_true", required=True)
    parser.add_argument("--directory", default=".secrets")
    parser.add_argument("--bits", type=int, default=4096)
    args = parser.parse_args()
    private, public = generate_rsa_keypair(args.directory, args.bits)
    print(f"Private key: {private}\nPublic key: {public}\nSet RSA_PRIVATE_KEY_PATH and RSA_PUBLIC_KEY_PATH.")
