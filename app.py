"""ECDSA PDF Digital Signature dengan QR Code. Jalankan: python -m streamlit run app.py"""
from pathlib import Path

import streamlit as st

from core import key_manager as km
from core import pdf_processor, workflow
from core.key_manager import KeyManagerError
from core.pdf_processor import PdfError

KEYS_DIR = Path(__file__).resolve().parent / "keys"

st.set_page_config(page_title="ECDSA PDF Signer", page_icon="🔏", layout="centered")
st.title("🔏 ECDSA PDF Digital Signature")
st.caption("SHA-256 → ECDSA (P-256, kunci privat) → QR Code pada PDF  |  Verifikasi: baca QR → cek dengan kunci publik")

tab_keys, tab_sign, tab_verify = st.tabs(["🔑 Manajemen Kunci", "✍️ Tanda Tangani PDF", "✅ Verifikasi PDF"])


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
    st.subheader("Tanda tangani dokumen PDF")
    pdf_file = st.file_uploader("Dokumen PDF", type=["pdf"], key="sign_pdf")
    priv_names = [k["name"] for k in keys if k["has_private"]]
    sel = st.selectbox("Kunci privat tersimpan", priv_names) if priv_names else None
    up_priv = st.file_uploader("…atau unggah kunci privat (.pem)", type=["pem"], key="sign_priv")
    passphrase = st.text_input("Passphrase kunci privat (kosongkan jika tidak ada)", type="password", key="sign_pw")
    signer_name = st.text_input("Nama penanda tangan", value=sel or "", max_chars=60)

    if st.button("Tanda tangani", type="primary"):
        st.session_state.pop("signed", None)
        try:
            if not pdf_file:
                raise PdfError("Pilih file PDF terlebih dahulu.")
            if up_priv:
                pem = up_priv.getvalue()
            elif sel:
                pem = km.key_paths(sel, KEYS_DIR)[0].read_bytes()
            else:
                raise KeyManagerError("Pilih atau unggah kunci privat. Buat kunci dulu di tab Manajemen Kunci.")
            key = km.load_private_key(pem, passphrase or None)
            with st.spinner("Menandatangani…"):
                res = workflow.sign_document(pdf_file.getvalue(), key, signer_name)
            res["filename"] = Path(pdf_file.name).stem + "_signed.pdf"
            st.session_state["signed"] = res
        except (KeyManagerError, PdfError) as e:
            st.error(str(e))

    res = st.session_state.get("signed")
    if res:
        st.success(f"Dokumen ditandatangani oleh **{res['signer']}** pada {res['timestamp']}")
        st.markdown("**1. SHA-256 dokumen asli** (dihitung sebelum QR ditempel)")
        st.code(res["digest"], language=None)
        st.markdown("**2. Tanda tangan ECDSA** (DER, Base64)")
        st.code(res["signature_b64"], language=None)
        st.markdown(f"**3. QR Code** (ditempel di pojok kanan bawah halaman terakhir; batas byte dokumen asli = {res['byte_boundary']})")
        st.image(res["qr_png"], width=220)
        st.download_button("⬇️ Unduh PDF bertanda tangan", res["signed_pdf"], file_name=res["filename"],
                           mime="application/pdf", type="primary")


# ------------------------------------------------------------------ VERIFY
with tab_verify:
    st.subheader("Verifikasi dokumen PDF")
    v_pdf = st.file_uploader("PDF bertanda tangan", type=["pdf"], key="ver_pdf")
    pub_names = [k["name"] for k in keys]
    v_sel = st.selectbox("Kunci publik tersimpan", pub_names) if pub_names else None
    v_up = st.file_uploader("…atau unggah kunci publik penanda tangan (public_key.pem)", type=["pem"], key="ver_pub")
    st.caption("Jika file .pem diunggah, pilihan di atas diabaikan.")

    if st.button("Verifikasi", type="primary"):
        try:
            if not v_pdf:
                raise PdfError("Pilih PDF bertanda tangan terlebih dahulu.")
            if v_up:
                pub = km.load_public_key(v_up.getvalue())
            elif v_sel:
                pub = km.load_public_key(km.key_paths(v_sel, KEYS_DIR)[1].read_bytes())
            else:
                raise KeyManagerError("Pilih atau unggah kunci publik.")
            with st.spinner("Memverifikasi…"):
                r = workflow.verify_document(v_pdf.getvalue(), pub)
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
        except (KeyManagerError, PdfError) as e:
            st.error(str(e))
