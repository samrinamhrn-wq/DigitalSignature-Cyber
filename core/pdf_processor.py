"""Pembubuhan QR pada PDF lewat incremental update & pengambilan byte dokumen asli.

Incremental update hanya MENAMBAH data di belakang file. Byte dokumen asli
tetap utuh sebagai awalan (prefix) file, sehingga hash dokumen asli bisa dihitung
ulang saat verifikasi dengan memotong `n` byte pertama (n disimpan di QR).
"""
import os
import tempfile

import numpy as np

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz


class PdfError(Exception):
    """Kesalahan PDF yang pesannya aman ditampilkan ke pengguna."""


def validate_pdf(data: bytes):
    if not data[:1024].lstrip().startswith(b"%PDF"):
        raise PdfError("File bukan PDF.")
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:
        raise PdfError("PDF tidak bisa dibuka (rusak?).")
    if doc.needs_pass or doc.is_encrypted:
        raise PdfError("PDF terenkripsi/berpassword belum didukung.")
    if doc.page_count < 1:
        raise PdfError("PDF tidak memiliki halaman.")
    doc.close()


def stamp_qr_incremental(original: bytes, qr_png: bytes, size: float = 57,
                         margin: float = 20) -> bytes:
    """Tempel QR (~2 cm = 57 pt) di pojok kanan bawah halaman terakhir (incremental update)."""
    validate_pdf(original)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "doc.pdf")
        with open(path, "wb") as f:
            f.write(original)
        doc = fitz.open(path)
        page = doc[doc.page_count - 1]
        r = page.rect  # koordinat visual (sudah memperhitungkan rotasi halaman)
        visual = fitz.Rect(r.x1 - margin - size, r.y1 - margin - size, r.x1 - margin, r.y1 - margin)
        rect = visual * page.derotation_matrix
        rect.normalize()
        page.insert_image(rect, stream=qr_png, rotate=page.rotation, keep_proportion=True)
        try:
            doc.save(path, incremental=True, encryption=fitz.PDF_ENCRYPT_KEEP)
        except Exception:
            raise PdfError("PDF ini tidak mendukung incremental update (struktur rusak/diperbaiki).")
        doc.close()
        with open(path, "rb") as f:
            out = f.read()
    if out[: len(original)] != original:
        raise PdfError("Gagal: byte dokumen asli berubah saat QR ditempel.")
    return out


def render_last_page(signed: bytes, dpi: int = 300) -> np.ndarray:
    """Render halaman terakhir menjadi gambar grayscale (array numpy)."""
    doc = fitz.open(stream=signed, filetype="pdf")
    page = doc[doc.page_count - 1]
    longest = max(page.rect.width, page.rect.height)
    dpi = max(72, min(dpi, int(6000 / longest * 72)))  # batasi ukuran gambar
    pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY, alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)
    return arr[:, : pix.width].copy()


def extract_original(signed: bytes, n: int) -> bytes:
    """Dokumen asli = n byte pertama file bertanda tangan."""
    if not (0 < n < len(signed)):
        raise PdfError("Batas byte dokumen asli pada QR tidak masuk akal.")
    original = signed[:n]
    if not original.lstrip().startswith(b"%PDF"):
        raise PdfError("Byte dokumen asli tidak berformat PDF.")
    return original


def structure_unchanged(original: bytes, signed: bytes) -> tuple[bool, str]:
    """Pemeriksaan tambahan: apakah ada revisi (incremental) lain setelah tanda tangan
    yang mengubah halaman/anotasi selain stempel QR? (best-effort)"""
    tail = signed[len(original):]
    if tail.count(b"%%EOF") != 1:
        return False, "Terdeteksi revisi incremental tambahan setelah dokumen ditandatangani."
    try:
        o = fitz.open(stream=original, filetype="pdf")
        s = fitz.open(stream=signed, filetype="pdf")
    except Exception:
        return True, ""
    if o.page_count != s.page_count:
        return False, "Jumlah halaman berubah setelah ditandatangani."
    last = o.page_count - 1
    for i in range(o.page_count):
        try:
            co, cs = o[i].read_contents(), s[i].read_contents()
            na = len(list(o[i].annots() or []))
            nb = len(list(s[i].annots() or []))
        except Exception:
            continue
        if na != nb:
            return False, f"Anotasi pada halaman {i + 1} berubah setelah ditandatangani."
        if i != last:
            if co != cs:
                return False, f"Isi halaman {i + 1} berubah setelah ditandatangani."
        else:
            if co not in cs:
                return False, f"Isi halaman {i + 1} berubah setelah ditandatangani."
            extra = cs.replace(co, b"", 1)
            if len(extra) > 4096 or b"BT" in extra:
                return False, f"Isi halaman {i + 1} berubah setelah ditandatangani."
    return True, ""
