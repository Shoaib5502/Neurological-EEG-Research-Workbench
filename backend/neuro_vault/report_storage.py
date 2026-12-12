"""Authenticated encryption, key wrapping, and detached signatures for report bytes."""
import hashlib
from backend.security.encryption import encrypt_bytes, decrypt_bytes
from backend.security.signatures import sign_bytes, verify_signature


def encrypt_report(pdf: bytes, report_id: str):
    aad = report_id.encode("utf-8")
    ciphertext, nonce, wrapped, algorithm = encrypt_bytes(pdf, aad)
    signed_bytes = report_id.encode("utf-8") + b"\0" + algorithm.encode("ascii") + b"\0" + nonce + wrapped + ciphertext
    signature = sign_bytes(signed_bytes)
    digest = hashlib.sha256(ciphertext).hexdigest()
    return ciphertext, nonce, wrapped, algorithm, signature, digest


def decrypt_report(report, *, verify: bool = True) -> bytes:
    signed = (report.id.encode("utf-8") + b"\0" + report.key_wrap_algorithm.encode("ascii") + b"\0"
              + report.nonce + report.wrapped_key + report.pdf_ciphertext)
    if verify and report.signature is not None and not verify_signature(signed, report.signature):
        raise ValueError("Report signature verification failed")
    return decrypt_bytes(report.pdf_ciphertext, report.nonce, report.wrapped_key,
                         report.key_wrap_algorithm, report.id.encode("utf-8"))
