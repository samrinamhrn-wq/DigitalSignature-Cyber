# Design System & UI Guidelines — ProdiSign ECDSA

Dokumen ini mendefinisikan standar visual, palet warna, tipografi, dan komponen antarmuka untuk aplikasi **ProdiSign ECDSA** di Streamlit, mengadaptasi gaya *Soft Minimalist Bento Dashboard*.

---

## 1. Filosofi Desain
* **Clean & Airy Academic-Tech:** Menggunakan kanvas terang lembut dengan kontras tinggi agar informasi kriptografis (hash SHA-256, status ECDSA, dan metadata surat) mudah dibaca tanpa kelelahan mata.
* **Bento Card Hierarchy:** Setiap grup informasi (metrik dokumen, panel upload, dan hasil forensik) dibungkus dalam kartu putih (`#FFFFFF`) dengan sudut membulat (`16px`) dan bayangan halus (*soft elevation*).
* **Semantic Security Feedback:** Warna status dirancang tegas untuk membedakan dokumen sah (`VALID`), menunggu persetujuan (`PENDING`), dan manipulasi dokumen (`INVALID / TAMPERED`).

---

## 2. Palet Warna (Color Tokens)

| Kategori Token | Nama Warna | Kode Hex | Penggunaan dalam ProdiSign ECDSA |
| :--- | :--- | :--- | :--- |
| **Primary Accent** | Periwinkle Indigo | `#5B5CE6` | Tombol aksi utama (*Sign & Stamp*, *Verify*, *Generate Keypair*), tab/pill aktif, dan aksen fokus. |
| **Primary Hover** | Deep Indigo | `#4A4BD4` | Kondisi *hover* pada tombol utama dan tautan aktif. |
| **Primary Soft Tint** | Pale Lavender | `#EBEBFF` | Latar belakang *badge* algoritma (`ECDSA-P256`), ikon kategori, dan sorotan baris aktif. |
| **Dark Contrast** | Midnight Navy | `#181F32` | Banner header institusi / kartu profil Admin Kaprodi, serta tombol sekunder berpenekanan tinggi. |
| **App Background** | Cool Off-White | `#F6F7FB` | Latar belakang utama kanvas halaman Streamlit. |
| **Card Surface** | Pure White | `#FFFFFF` | Latar belakang kartu Bento, form pengajuan surat, dan panel *Tamper Forensics*. |
| **Muted Surface** | Soft Slate Tint | `#EEF0F6` | Area *file uploader* (dropzone), kolom input *read-only* (hash), dan tab non-aktif. |
| **Border / Divider** | Hairline Gray | `#E4E8F2` | Garis tepi tipis (`1px`) pemisah antar-kartu dan tabel. |
| **Text Primary** | Charcoal Navy | `#181F32` | Judul halaman, angka metrik utama, dan isi teks dominan. |
| **Text Secondary** | Cool Slate | `#6E778C` | Label formulir, keterangan waktu (*timestamp*), dan subjudul. |
| **Status: Valid** | Emerald Green | `#22B07D` (bg `#E6F7F0`) | Status verifikasi `VALID`, pengajuan `APPROVED`, dan indikator kecocokan hash (`PASS`). |
| **Status: Warning** | Warm Amber | `#F59E0B` (bg `#FEF3C7`) | Status pengajuan `PENDING`, peringatan format file, atau kunci tanpa *passphrase*. |
| **Status: Tampered** | Coral Red | `#EF4444` (bg `#FEE2E2`) | Alert `INVALID / TAMPERED`, deteksi *PDF Incremental-Save Bypass*, dan kegagalan signature (`FAIL`). |
| **Status: Info** | Sky Blue | `#3B82F6` (bg `#E0F2FE`) | Informasi jenis surat (`MAGANG`, `PKM`, `KKN`, `SURAT_KELUAR`) dan statistik proses. |

---

## 3. Tipografi & Geometri Komponen
* **Font Utama:** `Inter` atau `Plus Jakarta Sans` (sans-serif geometris untuk keterbacaan UI modern).
* **Font Monospace:** `JetBrains Mono` atau `Fira Code` (wajib untuk menampilkan nilai hash **SHA-256**, *Public Key Fingerprint*, nomor surat, dan *raw JSON payload* QR Code).
* **Border Radius:**
  * Kartu Bento & Kontainer Forensik: `16px`
  * Input Form, File Dropzone & Alert Banner: `12px`
  * Tombol Utama & Filter Pill: `9999px` (pill penuh) atau `12px`
* **Elevation / Shadow:** `box-shadow: 0 4px 20px rgba(24, 31, 50, 0.04);` dengan border `1px solid #E4E8F2`.

---

## 4. Pemetaan Komponen UI di Streamlit
1. **Top Institutional Header (Midnight Navy `#181F32`):**
   * Kartu header gelap di bagian atas dashboard (terinspirasi dari kartu profil gelap pada referensi UI) yang menampilkan nama **Program Studi**, status kunci aktif (*Key Fingerprint*), dan ringkasan jumlah dokumen sah.
2. **Navigation Pills (Periwinkle Indigo `#5B5CE6`):**
   * Tab navigasi bergaya *pill* membulat untuk berpindah antar-mode: **Portal Mahasiswa**, **Admin / Kaprodi**, **Standalone Multi-Format Signer**, dan **Verifikator Publik**.
3. **Bento Metric Cards (`#FFFFFF`):**
   * Grid 3–4 kolom dengan ikon *squircle* berwarna pastel di sudut kiri atas untuk menampilkan statistik pengajuan (`Total Surat`, `Menunggu TTD`, `Terverifikasi`, `Ditolak/Tampered`).
4. **Tamper Forensics Split Panel:**
   * Dua kartu berdampingan (*Expected Original SHA-256* vs *Recalculated SHA-256*) dilengkapi lencana status berwarna Emerald (`#22B07D`) atau Coral Red (`#EF4444`).