"""ProdiSign ECDSA — Sistem Administrasi & Tanda Tangan Digital Multi-Format.
Universitas PGRI Semarang (UPGRIS) — Program Studi Informatika.
Jalankan: python -m streamlit run app.py
"""
import base64
from pathlib import Path

import fitz
import streamlit as st

from core import doc_generator, key_manager as km, letter_store
from core import media_processor, pdf_processor, supabase_store, workflow
from core.key_manager import KeyManagerError
from core.media_processor import MediaError
from core.pdf_processor import PdfError

KEYS_DIR = Path(__file__).resolve().parent / "keys"

st.set_page_config(
    page_title="ProdiSign ECDSA — Administrasi Digital UPGRIS",
    page_icon="🛡️",
    layout="wide",
)

# ------------------------------------------------------------------ DESIGN SYSTEM CSS
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

.stApp {
    background-color: #F6F7FB;
    color: #181F32;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}
html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: #181F32;
}
code, pre, .stCode, .mono {
    font-family: 'JetBrains Mono', monospace !important;
}
.block-container {
    max-width: 1280px;
    padding-top: 1.5rem;
    padding-bottom: 4rem;
}
@media (max-width: 768px) {
    .block-container {
        padding-top: 1rem;
        padding-left: 1rem;
        padding-right: 1rem;
    }
    .inst-header {
        padding: 1.15rem 1.25rem;
    }
    .inst-title {
        font-size: 1.2rem;
    }
}

/* Top Institutional Header (Midnight Navy #181F32) */
.inst-header {
    background: linear-gradient(135deg, #181F32 0%, #232C47 100%);
    color: #FFFFFF;
    border-radius: 16px;
    padding: 1.5rem 2rem;
    margin-bottom: 1.25rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 1rem;
    box-shadow: 0 10px 28px rgba(24, 31, 50, 0.12);
}
.inst-kicker {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #A5B4FC;
    margin-bottom: 0.25rem;
}
.inst-title {
    font-size: 1.45rem;
    font-weight: 800;
    margin: 0;
    letter-spacing: -0.02em;
    color: #FFFFFF;
}
.inst-sub {
    font-size: 0.85rem;
    color: #CBD5E1;
    margin-top: 0.2rem;
}
.inst-badges {
    display: flex;
    gap: 0.75rem;
    flex-wrap: wrap;
}
.inst-pill {
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 12px;
    padding: 0.55rem 0.9rem;
    font-size: 0.78rem;
    color: #E2E8F0;
}
.inst-pill strong {
    display: block;
    font-size: 0.88rem;
    color: #FFFFFF;
    font-family: 'JetBrains Mono', monospace;
}

/* Bento Metric Cards */
.bento-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 1rem;
    margin-bottom: 1.5rem;
}
@media (max-width: 900px) {
    .bento-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 480px) {
    .bento-grid { grid-template-columns: 1fr; }
}
.bento-card {
    background: #FFFFFF;
    border: 1px solid #E4E8F2;
    border-radius: 16px;
    padding: 1.15rem 1.25rem;
    box-shadow: 0 4px 20px rgba(24, 31, 50, 0.04);
}
.bento-icon {
    width: 36px;
    height: 36px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.05rem;
    margin-bottom: 0.65rem;
}
.bento-label {
    font-size: 0.8rem;
    color: #6E778C;
    font-weight: 600;
}
.bento-value {
    font-size: 1.6rem;
    font-weight: 800;
    color: #181F32;
    margin-top: 0.15rem;
}

/* Section / Bento Panel */
.bento-panel {
    background: #FFFFFF;
    border: 1px solid #E4E8F2;
    border-radius: 16px;
    padding: 1.25rem 1.5rem;
    margin-bottom: 1rem;
    box-shadow: 0 4px 20px rgba(24, 31, 50, 0.04);
}
.panel-title {
    font-size: 1.08rem;
    font-weight: 700;
    color: #181F32;
    margin: 0 0 0.2rem 0;
}
.panel-desc {
    font-size: 0.84rem;
    color: #6E778C;
    margin: 0;
}

/* Semantic Badges */
.badge {
    display: inline-block;
    padding: 0.22rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.74rem;
    font-weight: 700;
}
.badge-valid { background: #E6F7F0; color: #22B07D; }
.badge-pending { background: #FEF3C7; color: #D97706; }
.badge-tampered { background: #FEE2E2; color: #EF4444; }
.badge-info { background: #EBEBFF; color: #5B5CE6; }

/* Tamper Forensics Split Panel */
.forensic-card {
    background: #FFFFFF;
    border: 1px solid #E4E8F2;
    border-radius: 16px;
    padding: 1rem 1.2rem;
    box-shadow: 0 4px 20px rgba(24, 31, 50, 0.04);
}
.forensic-label {
    font-size: 0.76rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #6E778C;
    margin-bottom: 0.4rem;
}
.forensic-hash {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    background: #EEF0F6;
    padding: 0.55rem 0.75rem;
    border-radius: 10px;
    word-break: break-all;
    color: #181F32;
}

/* Primary Buttons */
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
    background-color: #5B5CE6;
    color: #FFFFFF;
    border: none;
    border-radius: 12px;
    font-weight: 600;
    padding: 0.5rem 1.25rem;
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {
    background-color: #4A4BD4;
}
</style>
""", unsafe_allow_html=True)

# ------------------------------------------------------------------ HEADER & SIDEBAR NAV
keys = km.list_keys(KEYS_DIR)
active_fp = keys[0]["fingerprint"][:16] + "…" if keys else "Belum ada kunci"
stats = letter_store.get_dashboard_stats()

MODES = [
    "🎓 Portal Mahasiswa",
    "🛡️ Admin / Kaprodi",
    "✍️ Standalone Signer",
    "🔍 Verifikator Publik",
]
qp_doc_id = st.query_params.get("doc_id")
default_mode_idx = 3 if qp_doc_id else 0

with st.sidebar:
    st.markdown("### 🛡️ ProdiSign ECDSA")
    st.caption("Program Studi Informatika — UPGRIS")
    active_mode = st.radio("Menu Navigasi", MODES, index=default_mode_idx, label_visibility="collapsed")
    st.divider()
    st.caption("Gunakan ikon `☰` di pojok kiri atas pada tampilan mobile untuk membuka/menutup menu.")

st.markdown("""
<div class="inst-header">
  <div>
    <div class="inst-kicker">Universitas PGRI Semarang &bull; Program Studi Informatika</div>
    <h1 class="inst-title">ProdiSign ECDSA</h1>
    <div class="inst-sub">Sistem Administrasi &amp; Tanda Tangan Digital Multi-Format (SECP256R1 + SHA-256)</div>
  </div>
</div>
""", unsafe_allow_html=True)


def _render_original_preview(record: dict) -> None:
    """Tampilkan pratinjau file asli dari Supabase untuk perbandingan manual."""
    orig = record["original_bytes"]
    ftype = record["file_type"].lower()
    st.subheader(f"📄 File Asli: {record['filename']}")
    st.caption(f"Penanda tangan: **{record['signer']}** | Waktu: {record['timestamp']} | SHA-256: `{record['digest'][:16]}…`")
    st.download_button("⬇️ Unduh File Asli", orig, file_name=record["filename"], mime=record["mime_type"])
    if ftype in ("png", "jpg", "jpeg"):
        st.image(orig, use_container_width=True)
    elif ftype == "pdf":
        doc = fitz.open(stream=orig, filetype="pdf")
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=150)
            st.image(pix.tobytes("png"), caption=f"Halaman {i + 1}/{doc.page_count}", use_container_width=True)
    elif ftype == "docx":
        st.text_area("Isi teks dokumen DOCX asli:", media_processor.extract_docx_text(orig), height=280)


# ==================================================================
# 1. PORTAL MAHASISWA
# ==================================================================
if active_mode == "🎓 Portal Mahasiswa":
    st.markdown(
        '<div class="bento-panel"><div class="panel-title">Portal Pengajuan Surat Mahasiswa</div>'
        '<div class="panel-desc">Ajukan Surat Pengantar Magang, Rekomendasi PKM, atau Pengajuan KKN dan unduh PDF resmi bertanda tangan digital.</div></div>',
        unsafe_allow_html=True,
    )
    col_form, col_list = st.columns([1.05, 1], gap="large")

    with col_form:
        st.subheader("Formulir Pengajuan Surat")
        ltype = st.selectbox("Jenis Surat", ["MAGANG", "PKM", "KKN"])
        with st.form("student_request_form", clear_on_submit=True):
            s_name = st.text_input("Nama Lengkap Mahasiswa", placeholder="mis. Andi Pratama")
            s_nim = st.text_input("NIM", placeholder="mis. 21670001")
            extra_payload: dict = {"student_name": "", "student_nim": ""}
            if ltype == "MAGANG":
                company = st.text_input("Perusahaan / Instansi Tujuan", placeholder="PT Telkom Indonesia")
                company_addr = st.text_input("Alamat Instansi", placeholder="Jl. Pahlawan No. 10, Semarang")
                period = st.text_input("Periode Magang", placeholder="1 Juli – 30 September 2026")
                extra_payload.update({"company": company, "company_address": company_addr, "period": period})
            elif ltype == "PKM":
                members = st.text_input("Anggota Tim", placeholder="Budi, Citra")
                scheme = st.selectbox("Skema PKM", ["PKM-KC", "PKM-RE", "PKM-PM", "PKM-K", "PKM-KI"])
                title = st.text_input("Judul Proposal PKM", placeholder="Sistem Deteksi Dini...")
                extra_payload.update({"members": members, "scheme": scheme, "title": title})
            else:
                location = st.text_input("Lokasi / Desa Penempatan", placeholder="Desa Sukamaju, Kab. Semarang")
                period = st.text_input("Periode KKN", placeholder="Agustus – September 2026")
                extra_payload.update({"location": location, "period": period})

            submitted = st.form_submit_button("Kirim Pengajuan", type="primary")
            if submitted:
                if not s_name.strip() or not s_nim.strip():
                    st.error("Nama dan NIM wajib diisi.")
                else:
                    extra_payload["student_name"] = s_name.strip()
                    extra_payload["student_nim"] = s_nim.strip()
                    req = letter_store.create_request(ltype, s_name, s_nim, extra_payload)
                    st.success(f"Pengajuan **{ltype}** berhasil dikirim (ID: `{req['id']}`). Menunggu persetujuan Kaprodi.")
                    st.rerun()

    with col_list:
        st.subheader("Status Pengajuan Terbaru")
        reqs = letter_store.list_requests()
        if not reqs:
            st.info("Belum ada pengajuan surat.")
        for r in reqs[:10]:
            status = r["status"]
            badge_cls = "badge-valid" if status == "APPROVED" else ("badge-tampered" if status == "REJECTED" else "badge-pending")
            with st.container(border=True):
                st.markdown(
                    f"**{r['student_name']}** (`{r['student_nim']}`) &nbsp; "
                    f"<span class='badge badge-info'>{r['letter_type']}</span> "
                    f"<span class='badge {badge_cls}'>{status}</span>",
                    unsafe_allow_html=True,
                )
                if r.get("letter_number"):
                    st.caption(f"Nomor Surat: `{r['letter_number']}`")
                if status == "APPROVED" and r.get("signed_pdf_b64"):
                    pdf_bytes = base64.b64decode(r["signed_pdf_b64"])
                    st.download_button(
                        "⬇️ Unduh PDF Bertanda Tangan",
                        pdf_bytes,
                        file_name=f"{r['letter_type']}_{r['student_nim']}_signed.pdf",
                        mime="application/pdf",
                        key=f"dl_req_{r['id']}",
                    )
                elif status == "REJECTED" and r.get("reviewer_note"):
                    st.caption(f"Catatan: {r['reviewer_note']}")


# ==================================================================
# 2. ADMIN / KAPRODI
# ==================================================================
elif active_mode == "🛡️ Admin / Kaprodi":
    st.markdown(
        '<div class="bento-panel"><div class="panel-title">Panel Admin / Kaprodi</div>'
        '<div class="panel-desc">Kelola kunci ECDSA Prodi, setujui pengajuan mahasiswa (auto-generate PDF &amp; sign), serta buat Surat Keluar Prodi.</div></div>',
        unsafe_allow_html=True,
    )

    if not st.session_state.get("admin_auth"):
        with st.form("admin_login"):
            pin = st.text_input("Masukkan PIN Admin / Kaprodi (default: admin123)", type="password")
            if st.form_submit_button("Masuk", type="primary"):
                expected_pin = st.secrets.get("ADMIN_PIN", "admin123") if hasattr(st, "secrets") else "admin123"
                if pin == expected_pin:
                    st.session_state["admin_auth"] = True
                    st.rerun()
                else:
                    st.error("PIN salah.")
    else:
        if st.button("🔒 Keluar Sesi Admin"):
            st.session_state["admin_auth"] = False
            st.rerun()

        st.markdown(f"""
        <div class="inst-badges" style="margin-bottom:1rem;">
          <div class="inst-pill" style="background:#181F32;color:#E2E8F0;">Kunci Aktif<strong>{active_fp}</strong></div>
          <div class="inst-pill" style="background:#181F32;color:#E2E8F0;">Dokumen Sah<strong>{stats['approved']} Surat</strong></div>
        </div>
        <div class="bento-grid">
          <div class="bento-card">
            <div class="bento-icon" style="background:#EBEBFF;color:#5B5CE6;">📄</div>
            <div class="bento-label">Total Pengajuan</div>
            <div class="bento-value">{stats['total']}</div>
          </div>
          <div class="bento-card">
            <div class="bento-icon" style="background:#FEF3C7;color:#D97706;">⏳</div>
            <div class="bento-label">Menunggu TTD</div>
            <div class="bento-value">{stats['pending']}</div>
          </div>
          <div class="bento-card">
            <div class="bento-icon" style="background:#E6F7F0;color:#22B07D;">✅</div>
            <div class="bento-label">Disetujui &amp; Sah</div>
            <div class="bento-value">{stats['approved']}</div>
          </div>
          <div class="bento-card">
            <div class="bento-icon" style="background:#FEE2E2;color:#EF4444;">🛡️</div>
            <div class="bento-label">Ditolak</div>
            <div class="bento-value">{stats['rejected']}</div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        tab_review, tab_keluar, tab_keys = st.tabs([
            "📥 Tinjau Pengajuan Mahasiswa",
            "📝 Buat Surat Keluar Prodi",
            "🔑 Manajemen Kunci ECDSA",
        ])

        with tab_review:
            pending_reqs = letter_store.list_requests(status="PENDING")
            priv_names = [k["name"] for k in keys if k["has_private"]]
            if not priv_names:
                st.warning("Belum ada kunci privat. Buat kunci terlebih dahulu di tab **Manajemen Kunci ECDSA**.")
            if not pending_reqs:
                st.info("Tidak ada pengajuan yang menunggu persetujuan.")
            else:
                sel_key = st.selectbox("Pilih kunci privat penanda tangan", priv_names, key="adm_key") if priv_names else None
                adm_pw = st.text_input("Passphrase kunci privat (kosongkan jika tidak ada)", type="password", key="adm_pw")
                adm_signer = st.text_input("Nama Kaprodi / Penanda Tangan", value="Dr. Kaprodi Informatika, M.Kom.", key="adm_signer")

                for r in pending_reqs:
                    with st.container(border=True):
                        st.markdown(f"**{r['student_name']}** (`{r['student_nim']}`) — **{r['letter_type']}**")
                        st.json(r["payload"], expanded=False)
                        c1, c2 = st.columns(2)
                        if c1.button("✅ Setujui & Tanda Tangani", key=f"app_{r['id']}", type="primary", disabled=not priv_names):
                            try:
                                pem = km.key_paths(sel_key, KEYS_DIR)[0].read_bytes()
                                priv_key = km.load_private_key(pem, adm_pw or None)
                                lnum = letter_store.generate_letter_number(r["letter_type"])
                                raw_pdf = doc_generator.generate_official_pdf(
                                    r["letter_type"], lnum, r["payload"], signer_name=adm_signer
                                )
                                res = workflow.sign_any_file(raw_pdf, f"{r['letter_type']}_{r['student_nim']}.pdf", priv_key, adm_signer)
                                letter_store.update_request(r["id"], {
                                    "status": "APPROVED",
                                    "letter_number": lnum,
                                    "signed_doc_id": res["doc_id"],
                                    "signed_pdf_b64": base64.b64encode(res["signed_bytes"]).decode("ascii"),
                                })
                                st.success(f"Disetujui! Nomor Surat: `{lnum}`")
                                st.rerun()
                            except (KeyManagerError, PdfError, ValueError) as e:
                                st.error(str(e))
                        if c2.button("❌ Tolak", key=f"rej_{r['id']}"):
                            letter_store.update_request(r["id"], {"status": "REJECTED", "reviewer_note": "Ditolak oleh Kaprodi"})
                            st.rerun()

        with tab_keluar:
            priv_names = [k["name"] for k in keys if k["has_private"]]
            with st.form("surat_keluar_form"):
                sk_recipient = st.text_input("Tujuan Surat", placeholder="Yth. Dekan Fakultas Teknik dan Informatika")
                sk_perihal = st.text_input("Perihal", placeholder="Permohonan Peminjaman Ruang Lab")
                sk_body = st.text_area("Isi Surat", height=140)
                sk_key = st.selectbox("Kunci Privat", priv_names) if priv_names else None
                sk_pw = st.text_input("Passphrase (opsional)", type="password")
                sk_signer = st.text_input("Nama Penanda Tangan", value="Dr. Kaprodi Informatika, M.Kom.")
                if st.form_submit_button("Generate & Tanda Tangani Surat Keluar", type="primary"):
                    try:
                        if not sk_key:
                            raise KeyManagerError("Buat kunci privat terlebih dahulu.")
                        pem = km.key_paths(sk_key, KEYS_DIR)[0].read_bytes()
                        priv_key = km.load_private_key(pem, sk_pw or None)
                        lnum = letter_store.generate_letter_number("SURAT_KELUAR")
                        raw_pdf = doc_generator.generate_official_pdf(
                            "SURAT_KELUAR",
                            lnum,
                            {"recipient": sk_recipient, "perihal": sk_perihal, "body": sk_body},
                            signer_name=sk_signer,
                        )
                        res = workflow.sign_any_file(raw_pdf, f"Surat_Keluar_{lnum.replace('/', '_')}.pdf", priv_key, sk_signer)
                        st.session_state["surat_keluar_res"] = (lnum, res)
                    except (KeyManagerError, PdfError, ValueError) as e:
                        st.error(str(e))
            if "surat_keluar_res" in st.session_state:
                lnum, res = st.session_state["surat_keluar_res"]
                st.success(f"Surat Keluar `{lnum}` berhasil dibuat & ditandatangani.")
                st.download_button(
                    "⬇️ Unduh Surat Keluar (PDF)",
                    res["signed_bytes"],
                    file_name=f"Surat_Keluar_{lnum.replace('/', '_')}.pdf",
                    mime="application/pdf",
                    type="primary",
                )

        with tab_keys:
            with st.form("keygen"):
                name = st.text_input("Nama kunci", placeholder="mis. kaprodi_ti", max_chars=32)
                pw1 = st.text_input("Passphrase kunci privat (opsional, min. 6 karakter)", type="password")
                pw2 = st.text_input("Ulangi passphrase", type="password")
                if st.form_submit_button("Buat Pasangan Kunci ECDSA", type="primary"):
                    try:
                        if pw1 != pw2:
                            raise KeyManagerError("Passphrase tidak sama.")
                        km.save_keypair(name.strip(), km.generate_keypair(), pw1 or None, KEYS_DIR)
                        st.success(f"Kunci '{name.strip()}' dibuat di folder keys/.")
                        st.rerun()
                    except KeyManagerError as e:
                        st.error(str(e))

            st.subheader("Daftar Kunci Tersimpan")
            if not keys:
                st.info("Belum ada kunci.")
            for k in keys:
                c1, c2 = st.columns([3, 1])
                c1.markdown(f"**{k['name']}**  \nSidik jari: `{k['fingerprint'][:32]}…`"
                            + ("" if k["has_private"] else "  \n_(hanya kunci publik)_"))
                pub_path = km.key_paths(k["name"], KEYS_DIR)[1]
                c2.download_button("Unduh Publik", pub_path.read_bytes(), file_name=pub_path.name, key=f"dl_{k['name']}")


# ==================================================================
# 3. STANDALONE MULTI-FORMAT SIGNER
# ==================================================================
elif active_mode == "✍️ Standalone Signer":
    st.markdown(
        '<div class="bento-panel"><div class="panel-title">Standalone Multi-Format Signer</div>'
        '<div class="panel-desc">Tanda tangani file eksternal (PDF, DOCX, PNG, JPEG) dengan ECDSA SECP256R1 dan sematkan QR Code 2 cm.</div></div>',
        unsafe_allow_html=True,
    )
    up_file = st.file_uploader("Pilih dokumen atau gambar", type=["pdf", "png", "jpg", "jpeg", "docx"], key="sign_file")
    priv_names = [k["name"] for k in keys if k["has_private"]]
    sel = st.selectbox("Kunci privat tersimpan", priv_names) if priv_names else None
    up_priv = st.file_uploader("…atau unggah kunci privat (.pem)", type=["pem"], key="sign_priv")
    passphrase = st.text_input("Passphrase kunci privat (kosongkan jika tidak ada)", type="password", key="sign_pw")
    signer_name = st.text_input("Nama penanda tangan", value=sel or "", max_chars=60)

    if st.button("Tanda Tangani & Sematkan QR", type="primary"):
        st.session_state.pop("signed", None)
        try:
            if not up_file:
                raise PdfError("Pilih file terlebih dahulu.")
            if up_priv:
                pem = up_priv.getvalue()
            elif sel:
                pem = km.key_paths(sel, KEYS_DIR)[0].read_bytes()
            else:
                raise KeyManagerError("Pilih atau unggah kunci privat.")
            key = km.load_private_key(pem, passphrase or None)
            with st.spinner("Menandatangani…"):
                res = workflow.sign_any_file(up_file.getvalue(), up_file.name, key, signer_name)
            res["filename"] = f"{Path(up_file.name).stem}_signed.{res['out_ext']}"
            st.session_state["signed"] = res
        except (KeyManagerError, PdfError, MediaError, ValueError) as e:
            st.error(str(e))

    res = st.session_state.get("signed")
    if res:
        st.success(f"Dokumen ditandatangani oleh **{res['signer']}** pada {res['timestamp']} (ID: `{res['doc_id']}`)")
        c1, c2 = st.columns([2, 1])
        with c1:
            st.markdown("**SHA-256 Dokumen Asli**")
            st.code(res["digest"], language=None)
            st.markdown("**Tanda Tangan ECDSA (DER, Base64)**")
            st.code(res["signature_b64"], language=None)
        with c2:
            st.markdown("**QR Code (2 cm)**")
            st.image(res["qr_png"], width=170)
        st.download_button(
            "⬇️ Unduh File Bertanda Tangan",
            res["signed_bytes"],
            file_name=res["filename"],
            mime=res["mime_type"],
            type="primary",
        )


# ==================================================================
# 4. VERIFIKATOR PUBLIK (TAMPER FORENSICS & PENCARIAN IDENTITAS)
# ==================================================================
else:
    st.markdown(
        '<div class="bento-panel"><div class="panel-title">Verifikator Publik &amp; Tamper Forensics</div>'
        '<div class="panel-desc">Verifikasi keaslian dokumen, scan QR Code, atau cari dokumen berdasarkan identitas publik (ID Dokumen, Nomor Surat, NIM, atau Publisher).</div></div>',
        unsafe_allow_html=True,
    )

    if qp_doc_id:
        st.info(f"🔗 Membuka verifikasi dari QR/Tautan untuk ID Dokumen: `{qp_doc_id}`")
        rec = supabase_store.get_document_record(qp_doc_id) if supabase_store.is_configured() else None
        if rec:
            st.success("✅ Dokumen ditemukan di arsip resmi.")
            _render_original_preview(rec)
        else:
            matches = letter_store.search_public_documents(qp_doc_id)
            if matches:
                m = matches[0]
                st.success(f"✅ Dokumen ditemukan: `{m.get('letter_number') or m.get('doc_id')}`")
                if m.get("signed_pdf_b64"):
                    st.download_button(
                        "⬇️ Unduh File Asli (PDF)",
                        base64.b64decode(m["signed_pdf_b64"]),
                        file_name=f"{m.get('letter_type', 'DOC')}_{m.get('student_nim', m.get('doc_id'))}.pdf",
                        mime="application/pdf",
                        type="primary",
                    )
            else:
                st.warning("Dokumen dengan ID tersebut tidak ditemukan di arsip lokal/Supabase.")
        st.divider()

    mode = st.radio(
        "Metode verifikasi",
        [
            "🔎 Cari Identitas Dokumen (NIM / Nomor Surat / ID)",
            "📄 Verifikasi Soft File (PDF / Gambar / DOCX)",
            "📷 Scan Hard File (Kamera)",
        ],
        horizontal=True,
    )

    if mode == "🔎 Cari Identitas Dokumen (NIM / Nomor Surat / ID)":
        search_q = st.text_input(
            "Masukkan kata kunci identitas",
            placeholder="Contoh: 21670001, 001/PRODI-TI/MAGANG/..., nama mahasiswa, atau ID dokumen",
        )
        if search_q:
            hits = letter_store.search_public_documents(search_q)
            if not hits:
                st.warning("Tidak ada dokumen sah yang cocok dengan kata kunci tersebut.")
            else:
                st.success(f"Ditemukan **{len(hits)}** dokumen cocok:")
                for idx, h in enumerate(hits):
                    with st.container(border=True):
                        if h["source"] == "letter_request":
                            st.markdown(
                                f"**{h['student_name']}** (`{h['student_nim']}`) &nbsp; "
                                f"<span class='badge badge-info'>{h['letter_type']}</span> "
                                f"<span class='badge badge-valid'>SAH</span>",
                                unsafe_allow_html=True,
                            )
                            st.caption(f"Nomor Surat: `{h.get('letter_number')}` | ID Dokumen: `{h.get('doc_id')}`")
                            if h.get("signed_pdf_b64"):
                                st.download_button(
                                    "⬇️ Unduh PDF Resmi",
                                    base64.b64decode(h["signed_pdf_b64"]),
                                    file_name=f"{h['letter_type']}_{h['student_nim']}_signed.pdf",
                                    mime="application/pdf",
                                    key=f"search_dl_{idx}_{h['doc_id']}",
                                )
                        else:
                            st.markdown(
                                f"**{h['filename']}** &nbsp; <span class='badge badge-valid'>SAH</span>",
                                unsafe_allow_html=True,
                            )
                            st.caption(
                                f"Publisher/Signer: **{h['signer']}** | Waktu: {h['timestamp']} | "
                                f"Key ID: `{h['key_id'][:16]}…` | SHA-256: `{h['digest'][:16]}…`"
                            )
                            if supabase_store.is_configured():
                                full_rec = supabase_store.get_document_record(h["doc_id"])
                                if full_rec:
                                    _render_original_preview(full_rec)
    else:
        pub_names = [k["name"] for k in keys]
        v_sel = st.selectbox("Kunci publik tersimpan", pub_names) if pub_names else None
        v_up = st.file_uploader("…atau unggah kunci publik penanda tangan (public_key.pem)", type=["pem"], key="ver_pub")
        pub = None
        if v_up:
            pub = km.load_public_key(v_up.getvalue())
        elif v_sel:
            pub = km.load_public_key(km.key_paths(v_sel, KEYS_DIR)[1].read_bytes())

        if mode == "📷 Scan Hard File (Kamera)":
            cam_img = st.camera_input("Arahkan kamera ke QR Code pada dokumen cetak")
            if cam_img is not None:
                with st.spinner("Membaca QR & mengambil file asli dari Supabase…"):
                    qr_text = media_processor.decode_qr_from_image_bytes(cam_img.getvalue())
                    if not qr_text:
                        st.error("❌ QR Code tidak terbaca. Pastikan pencahayaan cukup dan QR fokus di kamera.")
                    else:
                        r = workflow.verify_qr_payload_with_supabase(qr_text, pub)
                        if r["status"] == "VALID":
                            st.success("✅ **VALID** — " + r["message"])
                            _render_original_preview(r["record"])
                        elif r["status"] in ("KEY_MISMATCH", "NO_DOC_ID", "NOT_FOUND"):
                            st.warning("⚠️ " + r["message"])
                            if r.get("record"):
                                _render_original_preview(r["record"])
                        else:
                            st.error("❌ " + r["message"])
        else:
            v_file = st.file_uploader("Unggah file bertanda tangan", type=["pdf", "png", "jpg", "jpeg", "docx"], key="ver_file")
            if st.button("Verifikasi & Analisis Forensik", type="primary"):
                try:
                    if not v_file:
                        raise PdfError("Pilih file bertanda tangan terlebih dahulu.")
                    ext = Path(v_file.name).suffix.lower().lstrip(".")
                    if ext == "pdf":
                        if pub is None:
                            raise KeyManagerError("Pilih atau unggah kunci publik.")
                        with st.spinner("Memverifikasi PDF…"):
                            r = workflow.verify_document(v_file.getvalue(), pub)
                        if r["status"] == "VALID":
                            st.success("✅ **VALID** — " + r["message"])
                        elif r["status"] in ("NO_SIGNATURE", "KEY_MISMATCH"):
                            st.warning("⚠️ " + r["message"])
                        else:
                            st.error("❌ **INVALID / TAMPERED** — " + (r["message"] or "File tidak dapat diproses."))

                        # Tamper Forensics Split Panel
                        fc1, fc2 = st.columns(2)
                        with fc1:
                            st.markdown(
                                f'<div class="forensic-card"><div class="forensic-label">Metadata &amp; Struktur PDF</div>'
                                f'<div>Penanda tangan: <strong>{r.get("signer") or "-"}</strong></div>'
                                f'<div>Algoritma: <span class="badge badge-info">{r.get("alg") or "ECDSA-P256"}</span></div>'
                                f'<div>Batas byte asli: <code>{r.get("byte_boundary") or "-"}</code></div></div>',
                                unsafe_allow_html=True,
                            )
                        with fc2:
                            recalc = r.get("digest") or "-"
                            st.markdown(
                                f'<div class="forensic-card"><div class="forensic-label">Recalculated SHA-256</div>'
                                f'<div class="forensic-hash">{recalc}</div>'
                                f'<div style="margin-top:0.5rem;font-size:0.78rem;color:#6E778C;">Key Fingerprint: <code>{r.get("key_fingerprint", "-")[:24]}…</code></div></div>',
                                unsafe_allow_html=True,
                            )
                    else:
                        with st.spinner("Membaca QR pada file & memverifikasi…"):
                            qr_text = (
                                media_processor.decode_qr_from_docx_bytes(v_file.getvalue())
                                if ext == "docx"
                                else media_processor.decode_qr_from_image_bytes(v_file.getvalue())
                            )
                            if not qr_text:
                                st.error("❌ QR Code tidak ditemukan pada file.")
                            else:
                                r = workflow.verify_qr_payload_with_supabase(qr_text, pub)
                                if r["status"] == "VALID":
                                    st.success("✅ **VALID** — " + r["message"])
                                    _render_original_preview(r["record"])
                                elif r["status"] in ("KEY_MISMATCH", "NO_DOC_ID", "NOT_FOUND"):
                                    st.warning("⚠️ " + r["message"])
                                    if r.get("record"):
                                        _render_original_preview(r["record"])
                                else:
                                    st.error("❌ " + r["message"])
                except (KeyManagerError, PdfError, MediaError) as e:
                    st.error(str(e))
