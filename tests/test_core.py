import hashlib
import io
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import pytest
from PIL import Image

from core import key_manager as km
from core import pdf_processor, qr_handler, signer, workflow

try:
    import pymupdf as fitz
except ImportError:
    import fitz


def make_pdf(pages=1, text="Isi surat penting", rotate=0, with_image=False):
    d = fitz.open()
    for i in range(pages):
        p = d.new_page()
        p.insert_text((60, 90), f"{text} halaman {i + 1}", fontsize=12)
        p.insert_text((60, 120), "Baris kedua dokumen.", fontsize=12)
        if with_image and i == 0:
            buf = io.BytesIO()
            Image.new("RGB", (200, 100), (30, 90, 160)).save(buf, "PNG")
            p.insert_image(fitz.Rect(60, 200, 260, 300), stream=buf.getvalue())
        if rotate:
            p.set_rotation(rotate)
    return d.tobytes()


@pytest.fixture(scope="module")
def keys():
    return {"a": km.generate_keypair(), "b": km.generate_keypair()}


# ------------------------------------------------------------ kunci
def test_kunci_roundtrip_dengan_dan_tanpa_passphrase(keys):
    for pw in (None, "rahasia1"):
        pem = km.private_key_to_pem(keys["a"], pw)
        k = km.load_private_key(pem, pw)
        assert km.fingerprint(k) == km.fingerprint(keys["a"])
    pub = km.load_public_key(km.public_key_to_pem(keys["a"]))
    assert km.fingerprint(pub) == km.fingerprint(keys["a"])


def test_passphrase_salah_atau_hilang(keys):
    pem = km.private_key_to_pem(keys["a"], "rahasia1")
    with pytest.raises(km.KeyManagerError):
        km.load_private_key(pem, "salah!!")
    with pytest.raises(km.KeyManagerError):
        km.load_private_key(pem, None)
    with pytest.raises(km.KeyManagerError):
        km.private_key_to_pem(keys["a"], "123")


def test_kurva_harus_p256():
    from cryptography.hazmat.primitives.asymmetric import ec
    other = ec.generate_private_key(ec.SECP384R1())
    with pytest.raises(km.KeyManagerError):
        km.load_public_key(km.public_key_to_pem(other))


def test_simpan_dan_daftar_kunci(tmp_path, keys):
    km.save_keypair("budi", keys["a"], "rahasia1", tmp_path)
    assert km.list_keys(tmp_path)[0]["name"] == "budi"
    with pytest.raises(km.KeyManagerError):
        km.save_keypair("budi", keys["a"], None, tmp_path)
    with pytest.raises(km.KeyManagerError):
        km.save_keypair("../x", keys["a"], None, tmp_path)


# ------------------------------------------------------------ hash & ECDSA
def test_sha256_dan_ecdsa(keys):
    d = signer.sha256_digest(b"halo")
    assert d == hashlib.sha256(b"halo").digest()
    sig = signer.sign_digest(keys["a"], d)
    assert signer.verify_digest(keys["a"].public_key(), d, sig)
    assert not signer.verify_digest(keys["a"].public_key(), signer.sha256_digest(b"halO"), sig)
    assert not signer.verify_digest(keys["b"].public_key(), d, sig)


def test_qr_roundtrip_payload():
    text = qr_handler.build_payload("Budi", "2026-12-14T06:00:00+00:00", b"\x30" * 71, 1234, "abcd" * 4)
    assert qr_handler.decode_qr(qr_handler.generate_qr_png(text)) == text
    p = qr_handler.parse_payload(text)
    assert p["n"] == 1234 and p["signer"] == "Budi"
    with pytest.raises(qr_handler.PayloadError):
        qr_handler.parse_payload('{"alg":"RSA"}')


# ------------------------------------------------------------ alur sign/verify
@pytest.mark.parametrize("kwargs", [dict(), dict(pages=5), dict(rotate=90), dict(rotate=270),
                                    dict(with_image=True, pages=3)])
def test_sign_lalu_verify_valid(keys, kwargs):
    original = make_pdf(**kwargs)
    r = workflow.sign_document(original, keys["a"], "Budi")
    assert r["signed_pdf"].startswith(original)            # byte asli utuh
    assert r["digest"] == hashlib.sha256(original).hexdigest()
    v = workflow.verify_document(r["signed_pdf"], keys["a"].public_key())
    assert v["status"] == "VALID", v
    assert v["signer"] == "Budi" and v["digest"] == r["digest"]


def test_tampering_satu_bit_pada_dokumen_asli(keys):
    r = workflow.sign_document(make_pdf(), keys["a"], "Budi")
    t = bytearray(r["signed_pdf"]); t[8] ^= 1
    v = workflow.verify_document(bytes(t), keys["a"].public_key())
    assert v["status"] == "INVALID"


def test_tampering_isi_teks_pada_dokumen_asli(keys):
    original = make_pdf(text="Gaji Rp 1000000")
    r = workflow.sign_document(original, keys["a"], "Budi")
    signed = r["signed_pdf"]
    i = signed.find(b"1000000")
    if i >= 0:  # stream tidak terkompres: ubah angka langsung
        signed = signed[:i] + b"9000000" + signed[i + 7:]
        assert workflow.verify_document(signed, keys["a"].public_key())["status"] == "INVALID"


def test_edit_lalu_simpan_ulang(keys):
    r = workflow.sign_document(make_pdf(), keys["a"], "Budi")
    d = fitz.open(stream=r["signed_pdf"], filetype="pdf")
    d[0].insert_text((60, 300), "TAMBAHAN PALSU", fontsize=12)
    v = workflow.verify_document(d.tobytes(), keys["a"].public_key())
    assert v["status"] in ("INVALID", "NO_SIGNATURE")


def test_revisi_incremental_setelah_tanda_tangan_terdeteksi(keys, tmp_path):
    r = workflow.sign_document(make_pdf(pages=2), keys["a"], "Budi")
    path = tmp_path / "s.pdf"; path.write_bytes(r["signed_pdf"])
    d = fitz.open(str(path))
    d[0].insert_text((60, 300), "DISISIPKAN SETELAH TTD", fontsize=14)
    d.save(str(path), incremental=True, encryption=fitz.PDF_ENCRYPT_KEEP)
    v = workflow.verify_document(path.read_bytes(), keys["a"].public_key())
    assert v["status"] == "INVALID" and "berubah" in v["message"]


def test_belum_ditandatangani(keys):
    v = workflow.verify_document(make_pdf(), keys["a"].public_key())
    assert v["status"] == "NO_SIGNATURE"


def test_kunci_publik_salah(keys):
    r = workflow.sign_document(make_pdf(), keys["a"], "Budi")
    assert workflow.verify_document(r["signed_pdf"], keys["b"].public_key())["status"] == "KEY_MISMATCH"


def test_qr_dipindah_dari_dokumen_lain(keys):
    a = workflow.sign_document(make_pdf(text="A"), keys["a"], "Budi")
    b = make_pdf(text="B")
    # paksa: tempel QR milik A pada dokumen B (n milik A, signature milik A)
    forged = pdf_processor.stamp_qr_incremental(b, qr_handler.generate_qr_png(a["payload"]))
    v = workflow.verify_document(forged, keys["a"].public_key())
    assert v["status"] == "INVALID"


def test_input_buruk(keys):
    with pytest.raises(pdf_processor.PdfError):
        workflow.sign_document(b"bukan pdf", keys["a"], "x")
    assert workflow.verify_document(b"bukan pdf", keys["a"].public_key())["status"] == "ERROR"
