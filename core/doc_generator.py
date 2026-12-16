"""Generator dokumen resmi Program Studi dalam format PDF (PyMuPDF).

Menghasilkan PDF A4 dengan Kop Surat resmi, nomor surat, isi surat dinamis
sesuai jenis pengajuan (MAGANG, PKM, KKN, SURAT_KELUAR), dan blok pengesahan
Kaprodi dengan ruang terukur untuk penempelan QR Code Tanda Tangan Digital.
"""
from __future__ import annotations

from datetime import datetime, timezone
import fitz


_BULAN_ID = [
    "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]

_LETTER_TITLES = {
    "MAGANG": "SURAT PENGANTAR MAGANG / PRAKTIK KERJA",
    "PKM": "SURAT REKOMENDASI PENGAJUAN PKM",
    "KKN": "SURAT PENGANTAR KULIAH KERJA NYATA (KKN)",
    "SURAT_KELUAR": "SURAT KELUAR RESMI PROGRAM STUDI",
}


def _format_tanggal_id(dt: datetime | None = None) -> str:
    now = dt or datetime.now(timezone.utc)
    return f"{now.day} {_BULAN_ID[now.month]} {now.year}"


def _draw_kop_surat(page: fitz.Page, width: float) -> float:
    """Gambar Kop Surat resmi UPGRIS / Program Studi dan kembalikan posisi Y berikutnya."""
    margin_x = 56
    y = 44

    page.insert_text(
        (margin_x, y),
        "UNIVERSITAS PGRI SEMARANG",
        fontsize=14,
        fontname="helv",
        color=(0.094, 0.122, 0.196),
    )
    y += 17
    page.insert_text(
        (margin_x, y),
        "FAKULTAS TEKNIK DAN INFORMATIKA — PROGRAM STUDI INFORMATIKA",
        fontsize=10.5,
        fontname="hebo",
        color=(0.094, 0.122, 0.196),
    )
    y += 14
    page.insert_text(
        (margin_x, y),
        "Jl. Sidodadi Timur No. 24, Semarang 50125 | Email: informatika@upgris.ac.id",
        fontsize=8.5,
        fontname="helv",
        color=(0.38, 0.42, 0.50),
    )
    y += 10
    page.draw_line((margin_x, y), (width - margin_x, y), color=(0.094, 0.122, 0.196), width=1.8)
    page.draw_line((margin_x, y + 3), (width - margin_x, y + 3), color=(0.357, 0.361, 0.902), width=0.7)
    return y + 24


def generate_official_pdf(
    letter_type: str,
    letter_number: str,
    payload: dict,
    signer_title: str = "Ketua Program Studi Informatika",
    signer_name: str = "Kaprodi Informatika",
) -> bytes:
    """Buat file PDF resmi berdasarkan jenis surat dan payload data."""
    ltype = letter_type.upper()
    doc = fitz.open()
    page = doc.new_page(width=595.28, height=841.89)  # A4
    width = page.rect.width
    margin_x = 56
    content_w = width - 2 * margin_x

    y = _draw_kop_surat(page, width)

    # Judul surat
    title = _LETTER_TITLES.get(ltype, "SURAT RESMI PROGRAM STUDI")
    page.insert_textbox(
        fitz.Rect(margin_x, y, width - margin_x, y + 24),
        title,
        fontsize=12,
        fontname="hebo",
        align=fitz.TEXT_ALIGN_CENTER,
        color=(0.094, 0.122, 0.196),
    )
    y += 22

    # Nomor & tanggal
    tanggal = _format_tanggal_id()
    meta_lines = [
        f"Nomor     : {letter_number}",
        f"Lampiran  : {payload.get('lampiran', '-')}",
        f"Perihal   : {payload.get('perihal') or title.title()}",
        f"Tanggal   : Semarang, {tanggal}",
    ]
    for line in meta_lines:
        page.insert_text((margin_x, y), line, fontsize=10, fontname="helv", color=(0.12, 0.15, 0.22))
        y += 15

    y += 14

    # Isi surat sesuai jenis
    if ltype == "MAGANG":
        body = (
            f"Kepada Yth.\n"
            f"Pimpinan {payload.get('company', '-')}\n"
            f"{payload.get('company_address', 'Di Tempat')}\n\n"
            f"Dengan hormat,\n"
            f"Sehubungan dengan pelaksanaan program Magang / Praktik Kerja Mahasiswa Program Studi "
            f"Informatika Universitas PGRI Semarang, dengan ini kami mengajukan permohonan izin "
            f"magang bagi mahasiswa berikut:\n\n"
            f"    Nama Mahasiswa : {payload.get('student_name', '-')}\n"
            f"    NIM            : {payload.get('student_nim', '-')}\n"
            f"    Periode Magang : {payload.get('period', '-')}\n\n"
            f"Besar harapan kami agar mahasiswa tersebut dapat diterima untuk melaksanakan kegiatan "
            f"magang di instansi yang Bapak/Ibu pimpin. Atas perhatian dan kerja samanya, kami "
            f"ucapkan terima kasih."
        )
    elif ltype == "PKM":
        body = (
            f"Yang bertanda tangan di bawah ini menerangkan bahwa mahasiswa Program Studi "
            f"Informatika Universitas PGRI Semarang:\n\n"
            f"    Ketua Tim      : {payload.get('student_name', '-')} ({payload.get('student_nim', '-')})\n"
            f"    Anggota Tim    : {payload.get('members', '-')}\n"
            f"    Skema PKM      : {payload.get('scheme', '-')}\n"
            f"    Judul Proposal : {payload.get('title', '-')}\n\n"
            f"Direkomendasikan untuk mengikuti Program Kreativitas Mahasiswa (PKM) sesuai dengan "
            f"ketentuan yang berlaku. Demikian surat rekomendasi ini dibuat untuk dipergunakan "
            f"sebagaimana mestinya."
        )
    elif ltype == "KKN":
        body = (
            f"Kepada Yth.\n"
            f"Kepala Desa / Koordinator Lokasi {payload.get('location', '-')}\n"
            f"Di Tempat\n\n"
            f"Dengan hormat,\n"
            f"Dengan ini kami menugaskan dan memperkenalkan mahasiswa Program Studi Informatika "
            f"Universitas PGRI Semarang untuk melaksanakan Kuliah Kerja Nyata (KKN):\n\n"
            f"    Nama Mahasiswa : {payload.get('student_name', '-')}\n"
            f"    NIM            : {payload.get('student_nim', '-')}\n"
            f"    Lokasi / Desa  : {payload.get('location', '-')}\n"
            f"    Periode KKN    : {payload.get('period', '-')}\n\n"
            f"Mohon kiranya Bapak/Ibu dapat memberikan bimbingan serta dukungan selama kegiatan "
            f"berlangsung. Atas perhatian dan kerja samanya, kami ucapkan terima kasih."
        )
    else:  # SURAT_KELUAR
        body = (
            f"Kepada Yth.\n"
            f"{payload.get('recipient', 'Penerima Surat')}\n"
            f"Di Tempat\n\n"
            f"Dengan hormat,\n"
            f"{payload.get('body', '')}\n\n"
            f"Demikian surat ini kami sampaikan. Atas perhatian dan kerja samanya, kami ucapkan "
            f"terima kasih."
        )

    body_rect = fitz.Rect(margin_x, y, margin_x + content_w, 610)
    page.insert_textbox(
        body_rect,
        body,
        fontsize=10.5,
        fontname="helv",
        lineheight=1.45,
        color=(0.12, 0.15, 0.22),
    )

    # Blok pengesahan Kaprodi di kanan bawah (menyisakan ruang untuk QR Code)
    sig_x = width - margin_x - 190
    sig_y = 635
    page.insert_text((sig_x, sig_y), f"Semarang, {tanggal}", fontsize=10, fontname="helv", color=(0.12, 0.15, 0.22))
    page.insert_text((sig_x, sig_y + 15), signer_title, fontsize=10, fontname="hebo", color=(0.12, 0.15, 0.22))
    page.insert_text((sig_x, sig_y + 92), signer_name, fontsize=10, fontname="hebo", color=(0.12, 0.15, 0.22))
    page.insert_text(
        (sig_x, sig_y + 105),
        "Ditandatangani secara elektronik (ECDSA-P256)",
        fontsize=7.5,
        fontname="helv",
        color=(0.43, 0.47, 0.55),
    )

    pdf_bytes = doc.tobytes(deflate=True)
    doc.close()
    return pdf_bytes
