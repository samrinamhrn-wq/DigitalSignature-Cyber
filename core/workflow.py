"""Alur lengkap Sign & Verify yang menggabungkan seluruh modul inti."""
from datetime import datetime, timezone

from . import key_manager, pdf_processor, qr_handler, signer


def sign_document(pdf_bytes: bytes, private_key, signer_name: str) -> dict:
    """SIGN: hash(asli) -> ECDSA -> payload JSON -> QR -> tempel (incremental)."""
    pdf_processor.validate_pdf(pdf_bytes)
    signer_name = (signer_name or "").strip()[:60] or "Tanpa nama"
    n = len(pdf_bytes)
    digest = signer.sha256_digest(pdf_bytes)            # hash SEBELUM QR ditempel
    signature = signer.sign_digest(private_key, digest)  # DER
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    kid = key_manager.fingerprint(private_key)[:16]
    payload = qr_handler.build_payload(signer_name, timestamp, signature, n, kid)
    qr_png = qr_handler.generate_qr_png(payload)
    signed_pdf = pdf_processor.stamp_qr_incremental(pdf_bytes, qr_png)
    return {"signed_pdf": signed_pdf, "digest": digest.hex(), "signature_b64": signer.b64encode(signature),
            "payload": payload, "qr_png": qr_png, "signer": signer_name, "timestamp": timestamp,
            "byte_boundary": n, "key_id": kid}


def find_signature_qr(signed_pdf: bytes) -> str | None:
    """Render halaman terakhir lalu baca QR (pojok kanan-bawah dulu, lalu seluruh halaman)."""
    for dpi in (300, 400):
        img = pdf_processor.render_last_page(signed_pdf, dpi)
        h, w = img.shape
        for region in (img[int(h * 0.55):, int(w * 0.45):], img):
            text = qr_handler.decode_qr(region)
            if text and text.startswith("{"):
                return text
    return None


def verify_document(signed_pdf: bytes, public_key) -> dict:
    """VERIFY. status: VALID | INVALID | NO_SIGNATURE | KEY_MISMATCH | ERROR"""
    res = {"status": "ERROR", "message": "", "signer": None, "timestamp": None, "alg": signer.ALG,
           "byte_boundary": None, "digest": None, "key_fingerprint": key_manager.fingerprint(public_key)}
    try:
        pdf_processor.validate_pdf(signed_pdf)
        text = find_signature_qr(signed_pdf)
    except pdf_processor.PdfError as e:
        res["message"] = str(e)
        return res
    if not text:
        res.update(status="NO_SIGNATURE",
                   message="QR tanda tangan tidak ditemukan pada halaman terakhir. Dokumen belum "
                           "ditandatangani, atau QR sudah dihapus/diubah.")
        return res
    try:
        p = qr_handler.parse_payload(text)
        original = pdf_processor.extract_original(signed_pdf, p["n"])
    except (qr_handler.PayloadError, pdf_processor.PdfError) as e:
        res.update(status="INVALID", message=f"INVALID / TAMPERED: {e}")
        return res
    res.update(signer=p["signer"], timestamp=p["timestamp"], byte_boundary=p["n"])
    digest = signer.sha256_digest(original)               # hash ulang dokumen asli
    res["digest"] = digest.hex()
    if p["kid"] and p["kid"] != res["key_fingerprint"][:16]:
        res.update(status="KEY_MISMATCH",
                   message="Kunci publik yang dipakai bukan pasangan kunci penanda tangan dokumen ini.")
        return res
    if not signer.verify_digest(public_key, digest, p["sig_bytes"]):
        res.update(status="INVALID",
                   message="INVALID / TAMPERED: isi dokumen asli berbeda dengan saat ditandatangani.")
        return res
    ok, why = pdf_processor.structure_unchanged(original, signed_pdf)
    if not ok:
        res.update(status="INVALID", message=f"INVALID / TAMPERED: {why}")
        return res
    res.update(status="VALID", message="Tanda tangan valid. Dokumen asli dan tidak berubah sejak ditandatangani.")
    return res
