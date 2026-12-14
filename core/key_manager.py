"""Manajemen kunci ECDSA SECP256R1 (NIST P-256): buat, simpan, muat, sidik jari."""
import hashlib
import os
import re
from pathlib import Path

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
MIN_PASSPHRASE = 6


class KeyManagerError(Exception):
    """Kesalahan yang pesannya aman ditampilkan ke pengguna."""


def generate_keypair() -> ec.EllipticCurvePrivateKey:
    return ec.generate_private_key(ec.SECP256R1())


def private_key_to_pem(key, passphrase: str | None = None) -> bytes:
    if passphrase:
        if len(passphrase) < MIN_PASSPHRASE:
            raise KeyManagerError(f"Passphrase minimal {MIN_PASSPHRASE} karakter (atau kosongkan).")
        enc = serialization.BestAvailableEncryption(passphrase.encode())
    else:
        enc = serialization.NoEncryption()
    return key.private_bytes(serialization.Encoding.PEM,
                             serialization.PrivateFormat.PKCS8, enc)


def public_key_to_pem(key) -> bytes:
    pub = key.public_key() if hasattr(key, "public_key") else key
    return pub.public_bytes(serialization.Encoding.PEM,
                            serialization.PublicFormat.SubjectPublicKeyInfo)


def _check_curve(key):
    if not isinstance(key, (ec.EllipticCurvePrivateKey, ec.EllipticCurvePublicKey)) \
            or key.curve.name != "secp256r1":
        raise KeyManagerError("Kunci harus ECDSA kurva SECP256R1 (NIST P-256).")


def load_private_key(data: bytes, passphrase: str | None = None):
    try:
        key = serialization.load_pem_private_key(
            data, password=passphrase.encode() if passphrase else None)
    except TypeError:
        raise KeyManagerError("Kunci privat ini dilindungi passphrase. Masukkan passphrase-nya.")
    except (ValueError, UnsupportedAlgorithm):
        raise KeyManagerError("Passphrase salah atau file kunci privat tidak valid.")
    _check_curve(key)
    return key


def load_public_key(data: bytes):
    try:
        key = serialization.load_pem_public_key(data)
    except (ValueError, UnsupportedAlgorithm):
        raise KeyManagerError("File kunci publik tidak valid (harus berformat PEM).")
    _check_curve(key)
    return key


def fingerprint(key) -> str:
    """SHA-256 dari DER kunci publik (hex, 64 karakter)."""
    pub = key.public_key() if hasattr(key, "public_key") else key
    der = pub.public_bytes(serialization.Encoding.DER,
                           serialization.PublicFormat.SubjectPublicKeyInfo)
    return hashlib.sha256(der).hexdigest()


# ---------------------------------------------------------------- penyimpanan
def key_paths(name: str, keys_dir) -> tuple[Path, Path]:
    if not NAME_RE.match(name or ""):
        raise KeyManagerError("Nama kunci hanya boleh huruf, angka, '-' dan '_' (maks 32 karakter).")
    d = Path(keys_dir)
    return d / f"{name}_private.pem", d / f"{name}_public.pem"


def save_keypair(name: str, key, passphrase: str | None, keys_dir) -> tuple[Path, Path]:
    priv, pub = key_paths(name, keys_dir)
    if priv.exists() or pub.exists():
        raise KeyManagerError("Nama kunci sudah dipakai. Pilih nama lain.")
    Path(keys_dir).mkdir(parents=True, exist_ok=True)
    priv.write_bytes(private_key_to_pem(key, passphrase))
    try:
        os.chmod(priv, 0o600)
    except OSError:
        pass
    pub.write_bytes(public_key_to_pem(key))
    return priv, pub


def list_keys(keys_dir) -> list[dict]:
    items = []
    d = Path(keys_dir)
    if not d.exists():
        return items
    for pub in sorted(d.glob("*_public.pem")):
        name = pub.name[: -len("_public.pem")]
        try:
            fp = fingerprint(load_public_key(pub.read_bytes()))
        except KeyManagerError:
            continue
        items.append({"name": name, "fingerprint": fp,
                      "has_private": (d / f"{name}_private.pem").exists()})
    return items
