"""Alur lengkap Sign & Verify yang menggabungkan seluruh modul inti."""
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

from . import key_manager, media_processor, pdf_processor, qr_handler, signer, supabase_store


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


_MIME_MAP = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

_SIGNED_HASHES_PATH = Path(__file__).resolve().parent.parent / "data" / "signed_hashes.json"


def _save_signed_hash(doc_id: str, signed_bytes: bytes) -> None:
    try:
        _SIGNED_HASHES_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(_SIGNED_HASHES_PATH.read_text(encoding="utf-8")) if _SIGNED_HASHES_PATH.exists() else {}
        data[doc_id] = signer.sha256_digest(signed_bytes).hex()
        _SIGNED_HASHES_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def _get_signed_hash(doc_id: str) -> str | None:
    try:
        if not _SIGNED_HASHES_PATH.exists():
            return None
        data = json.loads(_SIGNED_HASHES_PATH.read_text(encoding="utf-8"))
        return data.get(doc_id)
    except Exception:
        return None


def sign_any_file(file_bytes: bytes, filename: str, private_key, signer_name: str,
                  save_to_supabase: bool = True) -> dict:
    """SIGN multi-format (PDF, PNG, JPEG, DOCX) + simpan file asli ke Supabase jika aktif."""
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in _MIME_MAP:
        raise ValueError(f"Format '.{ext}' belum didukung. Gunakan PDF, PNG, JPEG, atau DOCX.")

    signer_name = (signer_name or "").strip()[:60] or "Tanpa nama"
    n = len(file_bytes)
    digest = signer.sha256_digest(file_bytes)
    signature = signer.sign_digest(private_key, digest)
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    kid = key_manager.fingerprint(private_key)[:16]
    doc_id = uuid.uuid4().hex[:12]

    payload = qr_handler.build_payload(signer_name, timestamp, signature, n, kid, doc_id=doc_id)
    qr_png = qr_handler.generate_qr_png(payload)

    if ext == "pdf":
        pdf_processor.validate_pdf(file_bytes)
        signed_bytes = pdf_processor.stamp_qr_incremental(file_bytes, qr_png, size=57)
        out_ext = "pdf"
    elif ext in ("png", "jpg", "jpeg"):
        signed_bytes = media_processor.stamp_qr_on_image(file_bytes, qr_png, ext=ext)
        out_ext = ext
    else:  # docx
        signed_bytes = media_processor.stamp_qr_on_docx(file_bytes, qr_png, size_cm=2.0)
        out_ext = "docx"

    _save_signed_hash(doc_id, signed_bytes)

    supa_saved = False
    supa_error = None
    if save_to_supabase and supabase_store.is_configured():
        try:
            supabase_store.save_document_record(
                doc_id=doc_id,
                filename=filename,
                file_type=ext,
                mime_type=_MIME_MAP[ext],
                signer=signer_name,
                timestamp=timestamp,
                digest_hex=digest.hex(),
                signature_b64=signer.b64encode(signature),
                key_id=kid,
                original_bytes=file_bytes,
            )
            supa_saved = True
        except supabase_store.SupabaseError as e:
            supa_error = str(e)

    return {
        "signed_bytes": signed_bytes,
        "signed_pdf": signed_bytes if ext == "pdf" else None,
        "out_ext": out_ext,
        "mime_type": _MIME_MAP[out_ext],
        "digest": digest.hex(),
        "signature_b64": signer.b64encode(signature),
        "payload": payload,
        "qr_png": qr_png,
        "signer": signer_name,
        "timestamp": timestamp,
        "byte_boundary": n,
        "key_id": kid,
        "doc_id": doc_id,
        "supabase_saved": supa_saved,
        "supabase_error": supa_error,
    }


def verify_qr_payload_with_supabase(qr_text: str, public_key=None, uploaded_bytes: bytes | None = None) -> dict:
    """Verifikasi QR hasil scan kamera/gambar & ambil file asli dari Supabase."""
    res = {"status": "ERROR", "message": "", "signer": None, "timestamp": None,
           "doc_id": None, "record": None}
    try:
        p = qr_handler.parse_payload(qr_text)
    except qr_handler.PayloadError as e:
        res["message"] = str(e)
        return res

    res.update(signer=p["signer"], timestamp=p["timestamp"], doc_id=p["doc_id"])
    if not p["doc_id"]:
        res.update(status="NO_DOC_ID",
                   message="QR ini tidak memiliki ID dokumen (dibuat sebelum fitur Supabase aktif).")
        return res

    if not supabase_store.is_configured():
        res.update(status="ERROR", message="Supabase belum dikonfigurasi.")
        return res

    try:
        record = supabase_store.get_document_record(p["doc_id"])
    except supabase_store.SupabaseError as e:
        res["message"] = str(e)
        return res

    if not record:
        res.update(status="NOT_FOUND", message=f"Dokumen dengan ID '{p['doc_id']}' tidak ditemukan di Supabase.")
        return res

    res["record"] = record
    if public_key is not None:
        digest = signer.sha256_digest(record["original_bytes"])
        if p["kid"] and p["kid"] != key_manager.fingerprint(public_key)[:16]:
            res.update(status="KEY_MISMATCH",
                       message="Kunci publik tidak cocok dengan penanda tangan dokumen.")
            return res
        if not signer.verify_digest(public_key, digest, p["sig_bytes"]):
            res.update(status="INVALID", message="Tanda tangan ECDSA tidak valid terhadap file asli.")
            return res

    if uploaded_bytes is not None:
        expected_signed_hash = _get_signed_hash(p["doc_id"])
        if expected_signed_hash and signer.sha256_digest(uploaded_bytes).hex() != expected_signed_hash:
            res.update(
                status="INVALID",
                message="INVALID / TAMPERED: Isi atau byte file telah berubah setelah ditandatangani (hash SHA-256 tidak cocok).",
            )
            return res

    res.update(status="VALID", message="QR valid dan file asli berhasil diambil dari Supabase.")
    return res
