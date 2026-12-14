"""Hashing SHA-256 serta penandatanganan & verifikasi ECDSA (P-256)."""
import base64
import hashlib

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils

ALG = "ECDSA-P256-SHA256"
_ALGO = ec.ECDSA(utils.Prehashed(hashes.SHA256()))


def sha256_digest(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def sign_digest(private_key, digest: bytes) -> bytes:
    """Tanda tangani digest SHA-256. Hasil: signature DER (raw bytes)."""
    if len(digest) != 32:
        raise ValueError("Digest SHA-256 harus 32 byte.")
    return private_key.sign(digest, _ALGO)


def verify_digest(public_key, digest: bytes, signature_der: bytes) -> bool:
    try:
        public_key.verify(signature_der, digest, _ALGO)
        return True
    except (InvalidSignature, ValueError):
        return False


def b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64decode(text: str) -> bytes:
    return base64.b64decode(text, validate=True)
