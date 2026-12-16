"""ECDSA Digital Signature dengan QR Code (PDF, Gambar, DOCX) + Supabase & Kamera.
Jalankan: python -m streamlit run app.py"""
from pathlib import Path

import fitz
import streamlit as st

from core import key_manager as km
from core import media_processor, pdf_processor, supabase_store, workflow
from core.key_manager import KeyManagerError
from core.media_processor import MediaError
from core.pdf_processor import PdfError

KEYS_DIR = Path(__file__).resolve().parent / "keys"

st.set_page_config(page_title="ECDSA Digital Signer", page_icon="🔏", layout="centered")
st.title("🔏 ECDSA Digital Signature")
st.caption("SHA-256 → ECDSA (P-256) → QR Code (2 cm)  |  Dukung PDF, PNG, JPEG, DOCX + Scan Kamera")

if not supabase_store.is_configured():
    st.info("ℹ️ Supabase belum dikonfigurasi. Fitur simpan/ambil file asli dari scan kamera nonaktif. "
            "Isi `SUPABASE_URL` & `SUPABASE_KEY` di `.streamlit/secrets.toml` untuk mengaktifkan.")

tab_keys, tab_sign, tab_verify = st.tabs(["🔑 Manajemen Kunci", "✍️ Tanda Tangani", "📷 Verifikasi & Scan"])


# ------------------------------------------------------------------ KUNCI
with tab_keys:
    st.subheader("Buat pasangan kunci ECDSA (SECP256R1)")
    with st.form("keygen"):
        name = st.text_input("Nama kunci", placeholder="mis. budi", max_chars=32)
        pw1 = st.text_input("Passphrase kunci privat (opsional, min. 6 karakter)", type="password")
        pw2 = st.text_input("Ulangi passphrase", type="password")
        go = st.form_submit_button("Buat kunci", type="primary")
    if go:
        try:
            if pw1 != pw2:
                raise KeyManagerError("Passphrase tidak sama.")
            km.save_keypair(name.strip(), km.generate_keypair(), pw1 or None, KEYS_DIR)
            st.success(f"Kunci '{name.strip()}' dibuat. Kunci privat disimpan di folder keys/.")
        except KeyManagerError as e:
            st.error(str(e))

    st.subheader("Kunci tersimpan")
    keys = km.list_keys(KEYS_DIR)
    if not keys:
        st.info("Belum ada kunci.")
    for k in keys:
        c1, c2 = st.columns([3, 1])
        c1.markdown(f"**{k['name']}**  \nSidik jari: `{k['fingerprint'][:32]}…`"
                    + ("" if k["has_private"] else "  \n_(hanya kunci publik)_"))
        pub_path = km.key_paths(k["name"], KEYS_DIR)[1]
        c2.download_button("Unduh publik", pub_path.read_bytes(), file_name=pub_path.name,
                           key=f"dl_{k['name']}")
    st.caption("Kunci privat (*_private.pem) RAHASIA. Bagikan hanya kunci publik (*_public.pem) kepada penerima dokumen.")


# ------------------------------------------------------------------ SIGN
with tab_sign:
    st.subheader("Tanda tangani dokumen (PDF, PNG, JPEG, DOCX)")
    up_file = st.file_uploader("Pilih dokumen atau gambar", type=["pdf", "png", "jpg", "jpeg", "docx"], key="sign_file")
    priv_names = [k["name"] for k in keys if k["has_private"]]
    sel = st.selectbox("Kunci privat tersimpan", priv_names) if priv_names else None
    up_priv = st.file_uploader("…atau unggah kunci privat (.pem)", type=["pem"], key="sign_priv")
    passphrase = st.text_input("Passphrase kunci privat (kosongkan jika tidak ada)", type="password", key="sign_pw")
    signer_name = st.text_input("Nama penanda tangan", value=sel or "", max_chars=60)

    if st.button("Tanda tangani", type="primary"):
        st.session_state.pop("signed", None)
        try:
            if not up_file:
                raise PdfError("Pilih file terlebih dahulu.")
            if up_priv:
                pem = up_priv.getvalue()
            elif sel:
                pem = km.key_paths(sel, KEYS_DIR)[0].read_bytes()
            else:
                raise KeyManagerError("Pilih atau unggah kunci privat. Buat kunci dulu di tab Manajemen Kunci.")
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
        if res.get("supabase_saved"):
            st.info("☁️ File asli & metadata tersimpan di Supabase.")
        elif res.get("supabase_error"):
            st.warning(f"⚠️ Gagal menyimpan ke Supabase: {res['supabase_error']}")
        st.markdown("**1. SHA-256 dokumen asli**")
        st.code(res["digest"], language=None)
        st.markdown("**2. Tanda tangan ECDSA** (DER, Base64)")
        st.code(res["signature_b64"], language=None)
        st.markdown("**3. QR Code** (ukuran ~2 cm)")
        st.image(res["qr_png"], width=180)
        st.download_button("⬇️ Unduh file bertanda tangan", res["signed_bytes"], file_name=res["filename"],
                           mime=res["mime_type"], type="primary")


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
        st.text_area("Isi teks dokumen DOCX asli:", media_processor.extract_docx_text(orig), height=320)


# ------------------------------------------------------------------ VERIFY
with tab_verify:
    mode = st.radio("Metode verifikasi", ["📷 Scan Hard File (Kamera)", "📄 Verifikasi Soft File (PDF / Gambar / DOCX)"], horizontal=True)
    pub_names = [k["name"] for k in keys]
    v_sel = st.selectbox("Kunci publik tersimpan (opsional untuk scan kamera)", pub_names) if pub_names else None
    v_up = st.file_uploader("…atau unggah kunci publik penanda tangan (public_key.pem)", type=["pem"], key="ver_pub")
    pub = None
    if v_up:
        pub = km.load_public_key(v_up.getvalue())
    elif v_sel:
        pub = km.load_public_key(km.key_paths(v_sel, KEYS_DIR)[1].read_bytes())

    if mode == "📷 Scan Hard File (Kamera)":
        st.subheader("Scan QR Code dari Hard File")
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
        st.subheader("Verifikasi Soft File (PDF, PNG, JPEG, DOCX)")
        v_file = st.file_uploader("File bertanda tangan", type=["pdf", "png", "jpg", "jpeg", "docx"], key="ver_file")
        if st.button("Verifikasi File", type="primary"):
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
                        st.warning(("⚠️ **TIDAK ADA TANDA TANGAN** — " if r["status"] == "NO_SIGNATURE"
                                    else "⚠️ **KUNCI PUBLIK TIDAK COCOK** — ") + r["message"])
                    else:
                        st.error("❌ " + (r["message"] or "File tidak dapat diproses."))
                    if r["signer"] is not None:
                        st.markdown(f"**Penanda tangan:** {r['signer']}  \n**Waktu (UTC):** {r['timestamp']}  \n"
                                    f"**Algoritma:** {r['alg']}  \n**Batas byte dokumen asli:** {r['byte_boundary']}")
                    if r["digest"]:
                        st.markdown("**SHA-256 dokumen asli (dihitung ulang)**")
                        st.code(r["digest"], language=None)
                    st.markdown("**Sidik jari kunci publik yang dipakai**")
                    st.code(r["key_fingerprint"], language=None)
                else:
                    with st.spinner("Membaca QR pada file & memverifikasi…"):
                        if ext == "docx":
                            qr_text = media_processor.decode_qr_from_docx_bytes(v_file.getvalue())
                        else:
                            qr_text = media_processor.decode_qr_from_image_bytes(v_file.getvalue())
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
