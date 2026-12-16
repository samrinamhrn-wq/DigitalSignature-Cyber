"""Payload JSON, pembuatan QR PNG (BytesIO) dan pembacaan QR dengan OpenCV."""
import io
import json

import cv2
import numpy as np
import qrcode

from .signer import ALG, b64decode, b64encode


class PayloadError(Exception):
    pass


def build_payload(signer: str, timestamp: str, signature_der: bytes,
                  byte_length: int, key_id: str, doc_id: str = "") -> str:
    """JSON ringkas. `n` = batas byte dokumen asli, `kid` = id kunci publik, `did` = id dokumen."""
    data = {"signer": signer, "alg": ALG, "timestamp": timestamp,
            "sig": b64encode(signature_der), "n": byte_length, "kid": key_id}
    if doc_id:
        data["did"] = doc_id
    return json.dumps(data, separators=(",", ":"))


def parse_payload(text: str) -> dict:
    try:
        p = json.loads(text)
        if not isinstance(p, dict) or p.get("alg") != ALG:
            raise ValueError
        sig = b64decode(p["sig"])
        n = int(p["n"])
        if n <= 0 or not (8 <= len(sig) <= 80):
            raise ValueError
        return {"signer": str(p.get("signer", ""))[:100], "timestamp": str(p.get("timestamp", "")),
                "alg": p["alg"], "sig_bytes": sig, "sig_b64": p["sig"], "n": n,
                "kid": str(p.get("kid", "")), "doc_id": str(p.get("did", ""))}
    except (ValueError, KeyError, TypeError):
        raise PayloadError("Isi QR bukan tanda tangan yang dikenali.")


def generate_qr_png(text: str, box_size: int = 10, border: int = 4) -> bytes:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,
                       box_size=box_size, border=border)
    qr.add_data(text)
    qr.make(fit=True)
    buf = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").convert("L").save(buf, format="PNG")
    return buf.getvalue()


def decode_qr(image) -> str | None:
    """Baca QR dari gambar (bytes PNG/JPG atau array numpy). None jika tidak ada."""
    if isinstance(image, (bytes, bytearray)):
        image = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None or image.size == 0:
        return None
    if image.ndim == 3:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    detector = cv2.QRCodeDetector()
    text, _, _ = detector.detectAndDecode(image)
    if text:
        return text
    _, bw = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    text, _, _ = detector.detectAndDecode(bw)
    return text or None
