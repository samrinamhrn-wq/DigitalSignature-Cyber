# Product Requirements Document (PRD)
## Sistem Administrasi & Tanda Tangan Digital Multi-Format Program Studi (ProdiSign ECDSA)

**Versi:** 2.1  
**Status:** Siap Implementasi  
**Stack Utama:** Python 3.12, Streamlit, Cryptography (`ECDSA SECP256R1`), PyMuPDF (`fitz`), `python-docx`, Pillow, OpenCV, Supabase (PostgreSQL & Storage)

---

## 1. Ringkasan Eksekutif & Visi Produk
**ProdiSign ECDSA** adalah aplikasi web administrasi akademik berbasis keamanan siber yang memungkinkan Program Studi (Prodi) untuk **membuat, menandatangani secara kriptografis, dan memverifikasi** dokumen administrasi mahasiswa serta media resmi Prodi dalam berbagai format (**PDF, DOCX, PNG, JPEG**).

Aplikasi ini beroperasi dalam dua mode utama:
1. **Mode Generator Administrasi (Auto-Generate & Sign):** Menghasilkan surat resmi Prodi dalam format **PDF** (Surat Pengantar Magang, Pengajuan PKM, Pengajuan KKN, Surat Keluar Prodi) dari template standar institusi dan langsung menyematkan QR Code Tanda Tangan Digital.
2. **Mode Standalone Signer & Verifier Tool (Multi-Format):** Menandatangani dan memverifikasi file eksternal berformat **PDF, DOCX, PNG, maupun JPEG** untuk menandai bahwa dokumen atau media digital tersebut sah diterbitkan oleh Program Studi.

---

## 2. Permasalahan yang Diselesaikan
* **Pemalsuan Dokumen & Sertifikat:** Surat pengantar magang (PDF/DOCX) maupun e-sertifikat/pengumuman resmi Prodi (PNG/JPEG) mudah dimanipulasi jika hanya mengandalkan tanda tangan gambar biasa (*scan*).
* **Birokrasi Administrasi Lambat:** Pembuatan nomor surat, penyusunan format surat mahasiswa, dan tanda tangan basah Kaprodi memakan waktu lama.
* **Celah Keamanan Struktur File:** Verifikasi tanda tangan digital sederhana pada PDF rentan terhadap *PDF Incremental-Save Bypass* (*Shadow Attack*).

---

## 3. Peran Pengguna (User Roles)
| Peran | Hak Akses & Tanggung Jawab |
| :--- | :--- |
| **Mahasiswa** | Mengisi formulir pengajuan surat (Magang, PKM, KKN), memantau status pengajuan (`PENDING` / `APPROVED`), dan mengunduh file PDF resmi yang sudah bertanda tangan digital. |
| **Admin / Kaprodi** | Login terautentikasi, mengelola pasangan kunci ECDSA Prodi, meninjau & menyetujui pengajuan mahasiswa (auto-generate PDF + auto-sign), membuat Surat Keluar Prodi, serta menggunakan *Standalone Multi-Format Signer* (PDF, DOCX, PNG, JPEG). |
| **Verifikator Publik (Mitra/Instansi)** | Tanpa perlu login. Dapat mengunggah file bertanda tangan (**PDF, DOCX, PNG, atau JPEG**) untuk mengecek keaslian dokumen, identitas penanda tangan Prodi, dan laporan forensik integritas file. |

---

## 4. Kebutuhan Fungsional (Functional Requirements)

### Modul A: Manajemen Pengajuan & Generator Dokumen (`core/doc_generator.py`)
1. **Jenis Template Administrasi:**
   * **Surat Pengantar / Pengajuan Magang:** Data mahasiswa (Nama, NIM), perusahaan/instansi tujuan, alamat, dan periode magang.
   * **Surat Rekomendasi / Pengajuan PKM:** Ketua tim, anggota, judul proposal, dan skema PKM.
   * **Surat Pengajuan / Pengantar KKN:** Data mahasiswa, lokasi/desa penempatan, dan periode KKN.
   * **Surat Keluar Umum Prodi:** Nomor surat, lampiran, perihal, tujuan surat, dan isi surat dinamis.
2. **Penomoran Surat Otomatis:** Format standar Prodi (contoh: `001/PRODI-TI/MAGANG/XII/2026`) yang di-generate secara unik dan berurutan dari database Supabase.
3. **Output Generator:** Menghasilkan file **PDF** bersih lengkap dengan Kop Surat Prodi, isi surat, blok pengesahan Kaprodi, dan area kosong terukur untuk penempelan QR Code.

### Modul B: Penandatanganan Kriptografis & QR Stamping Multi-Format (`core/signer.py`, `core/pdf_processor.py`, `core/media_processor.py`)
1. **Kriptografi:** ECDSA kurva **SECP256R1 (NIST P-256)** + hash **SHA-256**.
2. **Dukungan Format Input Standalone Signer:**
   * **PDF (`.pdf`):** Menempelkan QR Code di pojok kanan bawah halaman terakhir menggunakan *PDF Incremental Update* (`saveIncr()`) agar prefix *byte* asli tetap utuh.
   * **DOCX (`.docx`):** Menyisipkan gambar QR Code ke bagian dokumen Word tanpa merusak teks utama, serta menyimpan salinan file asli ke Supabase Storage (`signed-originals`) untuk referensi verifikasi hash.
   * **PNG & JPEG (`.png`, `.jpg`, `.jpeg`):** Menempelkan gambar QR Code ke sudut gambar menggunakan Pillow/OpenCV, serta menyimpan salinan gambar asli ke Supabase Storage (`signed-originals`).
3. **Integrasi Generator $\rightarrow$ Signer:** Saat Admin/Kaprodi menyetujui pengajuan mahasiswa, sistem otomatis menjalankan `doc_generator.py` $\rightarrow$ menghitung SHA-256 $\rightarrow$ ECDSA Sign $\rightarrow$ QR Stamping PDF $\rightarrow$ simpan log & arsip ke Supabase.

### Modul C: Verifikasi Publik & Forensik Integritas Multi-Format
1. Pengguna mengunggah file bertanda tangan (**PDF, DOCX, PNG, atau JPEG**) beserta *Public Key* Prodi (`.pem`) atau menggunakan *Public Key* resmi Prodi yang terdaftar.
2. Sistem mendeteksi ekstensi file secara otomatis dan mengekstrak QR Code:
   * **PDF:** Render halaman terakhir via PyMuPDF $\rightarrow$ decode QR via OpenCV $\rightarrow$ cek kecocokan hash prefix *byte* asli + validasi jumlah penanda `%%EOF` (anti *incremental-save bypass*).
   * **DOCX:** Ekstrak gambar QR dari arsip media DOCX $\rightarrow$ decode QR via OpenCV $\rightarrow$ bandingkan hash file asli di Supabase Storage (`signed-originals`) dengan *payload* signature.
   * **PNG / JPEG:** Decode QR langsung dari gambar via OpenCV $\rightarrow$ bandingkan hash gambar asli di Supabase Storage (`signed-originals`) dengan *payload* signature.
3. **Panel Forensik:** Menampilkan status `VALID` / `INVALID / TAMPERED`, jenis format file, metadata penanda tangan, nomor surat (jika berasal dari generator Prodi), perbandingan nilai SHA-256, dan status pemeriksaan struktur file.

---

## 5. Kebutuhan Non-Fungsional & Keamanan
* **Proteksi Kredensial & Kunci:** `.streamlit/secrets.toml` dan file `*.pem` dikecualikan dari repositori via `.gitignore`.
* **Penyimpanan Arsip & Audit Trail (Supabase):**
  * Tabel `signed_documents` mencatat hash SHA-256 asli, metadata penanda tangan, tipe file (`pdf`, `docx`, `png`, `jpeg`), dan path penyimpanan.
  * Bucket `signed-originals` menyimpan file asli sebelum *stamping* sebagai pembanding integritas (khususnya untuk format DOCX, PNG, dan JPEG).
  * Tabel `letter_requests` mencatat alur pengajuan surat dari mahasiswa.

---

## 6. Spesifikasi Antarmuka & Desain Visual (UI/UX)
* **Referensi Sistem Desain:** Seluruh pengaturan warna, tipografi, dan gaya komponen mengacu pada dokumen **`DESIGN_SYSTEM.md`** serta konfigurasi tema pada **`.streamlit/config.toml`**.
* **Gaya Visual:** *Soft Minimalist Bento Dashboard* dengan latar kanvas `#F6F7FB`, kartu putih `#FFFFFF` (`border-radius: 16px`), aksen utama *Periwinkle Indigo* (`#5B5CE6`), header institusional *Midnight Navy* (`#181F32`), serta indikator status semantik untuk hasil verifikasi kriptografi (`#22B07D` untuk Valid, `#F59E0B` untuk Pending, dan `#EF4444` untuk Tampered/Bypass).
* **Konsistensi Multi-Role:** Seluruh tampilan portal (Mahasiswa, Admin/Kaprodi, dan Verifikator Publik) menggunakan komponen kartu Bento dan panel *Tamper Forensics* yang seragam.