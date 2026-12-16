"""Pemrosesan gambar (PNG/JPEG) dan dokumen Word (DOCX) untuk penempelan & pembacaan QR."""
import io
import zipfile
import cv2
import numpy as np
from PIL import Image
from docx import Document
from docx.shared import Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

from . import qr_handler


class MediaError(Exception):
    """Kesalahan saat memproses file gambar atau DOCX."""


def stamp_qr_on_image(original: bytes, qr_png: bytes, ext: str = "png") -> bytes:
    """Tempel QR code di pojok kanan bawah gambar (PNG/JPEG)."""
    try:
        base = Image.open(io.BytesIO(original)).convert("RGBA")
        qr = Image.open(io.BytesIO(qr_png)).convert("RGBA")
    except Exception as e:
        raise MediaError(f"Gagal membuka gambar: {e}")

    w, h = base.size
    # Ukuran QR proporsional (~22% sisi terpendek, minimal 160px agar mudah terbaca)
    qr_size = min(min(w, h) - 16, max(160, min(320, int(min(w, h) * 0.22))))
    qr_size = max(64, qr_size)
    qr_resized = qr.resize((qr_size, qr_size), Image.Resampling.NEAREST)
    margin = max(10, int(qr_size * 0.12))
    pos = (max(0, w - qr_size - margin), max(0, h - qr_size - margin))

    base.paste(qr_resized, pos, qr_resized)
    out = io.BytesIO()
    fmt = "JPEG" if ext.lower() in ("jpg", "jpeg") else "PNG"
    if fmt == "JPEG":
        base.convert("RGB").save(out, format="JPEG", quality=95)
    else:
        base.save(out, format="PNG")
    return out.getvalue()


def stamp_qr_on_docx(original: bytes, qr_png: bytes, size_cm: float = 2.0) -> bytes:
    """Tempel QR code (~2 cm) di bagian akhir dokumen DOCX."""
    try:
        doc = Document(io.BytesIO(original))
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run = p.add_run()
        run.add_picture(io.BytesIO(qr_png), width=Cm(size_cm))
        out = io.BytesIO()
        doc.save(out)
        return out.getvalue()
    except Exception as e:
        raise MediaError(f"Gagal memproses file DOCX: {e}")


def extract_docx_text(docx_bytes: bytes) -> str:
    """Ekstrak teks paragraf dari DOCX untuk pratinjau perbandingan."""
    try:
        doc = Document(io.BytesIO(docx_bytes))
        lines = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(lines) if lines else "(Dokumen DOCX kosong atau hanya berisi gambar/tabel)"
    except Exception as e:
        return f"(Gagal membaca teks DOCX: {e})"


def decode_qr_from_image_bytes(image_bytes: bytes) -> str | None:
    """Decode QR code dari bytes gambar (kamera atau unggahan PNG/JPEG)."""
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return None
    h, w = img.shape
    candidates = [
        img,
        img[int(h * 0.5):, int(w * 0.5):],  # pojok kanan bawah
    ]
    for cand in candidates:
        if cand.size == 0:
            continue
        text = qr_handler.decode_qr(cand)
        if text:
            return text
        # Coba upscale 2x dan threshold jika QR berukuran kecil
        up = cv2.resize(cand, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
        text = qr_handler.decode_qr(up)
        if text:
            return text
        _, thresh = cv2.threshold(up, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        text = qr_handler.decode_qr(thresh)
        if text:
            return text
    return None


def decode_qr_from_docx_bytes(docx_bytes: bytes) -> str | None:
    """Ekstrak dan baca QR code dari gambar yang tertanam di dalam file DOCX."""
    try:
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
            media_files = [n for n in zf.namelist() if n.startswith("word/media/")]
            for name in reversed(media_files):
                text = decode_qr_from_image_bytes(zf.read(name))
                if text:
                    return text
    except Exception:
        return None
    return None

