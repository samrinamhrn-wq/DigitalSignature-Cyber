# ECDSA PDF Digital Signature dengan QR Code

Aplikasi tanda tangan digital untuk PDF: **SHA-256 + ECDSA (kurva NIST P-256 / SECP256R1)**,
tanda tangan disimpan sebagai **QR Code** di pojok kanan bawah halaman terakhir
(mirip sistem tanda tangan elektronik dokumen kependudukan). Antarmuka memakai **Streamlit**.

## Arsitektur

```
ecdsa-qr-signer/
├── keys/                  kunci hasil generate (di-gitignore)
├── core/
│   ├── key_manager.py     buat/simpan/muat kunci P-256, passphrase opsional, sidik jari
│   ├── signer.py          hash SHA-256, tanda tangan & verifikasi ECDSA
│   ├── qr_handler.py      payload JSON, pembuatan QR (PNG), pembacaan QR (OpenCV)
│   ├── pdf_processor.py   stempel QR (incremental update), ambil byte dokumen asli
│   └── workflow.py        alur utuh sign_document() dan verify_document()
├── app.py                 UI Streamlit (3 tab)
├── tests/                 19 tes otomatis
└── samples/surat_contoh.pdf
```

### Masalah "ayam dan telur" dan solusinya
Jika QR ditempel lalu seluruh file di-hash, hash berubah, padahal QR berisi tanda tangan atas hash itu.
Solusinya:

1. **Sign**: hash SHA-256 dihitung dari `original_pdf_bytes` **sebelum** QR ditempel, lalu ditandatangani ECDSA.
2. QR ditempel lewat **incremental update** PyMuPDF (`save(incremental=True, encryption=PDF_ENCRYPT_KEEP)`).
   Incremental update hanya menambah data di belakang file, jadi byte dokumen asli tetap utuh sebagai awalan file.
   Program memeriksa `signed[:n] == original` sebelum mengembalikan hasil.
3. Panjang dokumen asli `n` disimpan di QR. **Verify**: ambil `signed[:n]`, hitung ulang SHA-256, cek tanda tangan.

### Isi QR (JSON ringkas)
```json
{"signer":"Budi","alg":"ECDSA-P256-SHA256","timestamp":"2026-12-14T06:00:00+00:00",
 "sig":"<DER base64>","n":490973,"kid":"<16 hex sidik jari kunci publik>"}
```
`n` (batas byte) dan `kid` (id kunci) adalah tambahan di luar empat field dasar.
`kid` membuat aplikasi bisa membedakan "kunci publik salah" dari "dokumen diubah".

### Alur verifikasi
1. Render halaman terakhir ke gambar (PyMuPDF), baca QR dengan `cv2.QRCodeDetector` (pojok kanan bawah dulu, lalu seluruh halaman).
2. Parse JSON, decode tanda tangan Base64.
3. Potong `n` byte pertama, hitung SHA-256, verifikasi ECDSA dengan `public_key.pem`.
4. Pemeriksaan tambahan: apakah ada revisi lain setelah tanda tangan yang mengubah halaman/anotasi (selain stempel QR).
5. Tampilkan **VALID** (beserta penanda tangan dan waktu) atau **INVALID / TAMPERED**.

## Instalasi dan menjalankan
Butuh Python 3.10+.

    pip install --default-timeout=120 --retries 10 -r requirements.txt
    python -m streamlit run app.py

Browser terbuka di http://localhost:8501. Jika Streamlit menanyakan *Email* saat pertama kali, cukup tekan Enter.

## Cara pakai
1. Tab **Manajemen Kunci**: buat pasangan kunci (passphrase opsional).
2. Tab **Tanda Tangani PDF**: pilih PDF, kunci, isi nama, lalu unduh PDF bertanda tangan.
3. Tab **Verifikasi PDF**: unggah PDF bertanda tangan dan kunci publik (`*_public.pem`).

## Cara menguji tampering
| Uji | Cara | Hasil |
|---|---|---|
| Dokumen asli | Verifikasi PDF hasil tanda tangan apa adanya | VALID |
| Isi diubah | Edit PDF di editor lalu simpan, verifikasi lagi | INVALID / TAMPERED atau QR tidak ditemukan |
| Satu byte berubah | Ubah 1 byte di bagian awal file dengan hex editor | INVALID / TAMPERED |
| Belum ditandatangani | Verifikasi `samples/surat_contoh.pdf` | TIDAK ADA TANDA TANGAN |
| Kunci salah | Verifikasi dengan kunci publik milik orang lain | KUNCI PUBLIK TIDAK COCOK |

Tes otomatis: `pip install -r requirements-dev.txt` lalu `python -m pytest -v`.

## Batasan (jujur untuk laporan)
- Yang ditandatangani adalah hash dokumen asli. **Nama penanda tangan dan waktu di QR tidak ikut ditandatangani**;
  pemalsu bisa membuat QR baru dengan nama lain tetapi tanda tangan tidak akan cocok dengan dokumen lain.
  Perbaikan lanjutan: tanda tangani juga metadata tersebut.
- Pemeriksaan revisi susulan (langkah 4) bersifat *best-effort*, bukan pengganti standar PAdES (ByteRange penuh).
- Kunci publik dipercaya berdasarkan file yang Anda pegang. Pada sistem nyata identitas pemilik kunci dijamin sertifikat X.509 / CA.
- PDF berpassword/terenkripsi belum didukung. QR menutupi sebagian pojok kanan bawah halaman terakhir.
- Jangan membagikan `*_private.pem`.
