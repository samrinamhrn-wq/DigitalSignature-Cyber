"""Integrasi Supabase (Database + Storage) untuk menyimpan & mengambil file asli."""
import os
from typing import Optional

try:
    import streamlit as st
except ImportError:
    st = None

try:
    from supabase import create_client, Client
except ImportError:
    create_client = None
    Client = None

DEFAULT_BUCKET = "signed-originals"
TABLE_NAME = "signed_documents"


class SupabaseError(Exception):
    """Kesalahan saat berkomunikasi dengan Supabase."""


def _get_credentials() -> tuple[str, str, str]:
    url = os.environ.get("SUPABASE_URL", "")
    key = os.environ.get("SUPABASE_KEY", "")
    bucket = os.environ.get("SUPABASE_BUCKET", DEFAULT_BUCKET)
    if st is not None:
        try:
            url = url or st.secrets.get("SUPABASE_URL", "")
            key = key or st.secrets.get("SUPABASE_KEY", "")
            bucket = st.secrets.get("SUPABASE_BUCKET", bucket)
        except Exception:
            pass
    return url.strip(), key.strip(), bucket.strip()


def is_configured() -> bool:
    url, key, _ = _get_credentials()
    return bool(url and key and create_client is not None)


def _client() -> "Client":
    if create_client is None:
        raise SupabaseError("Library 'supabase' belum terpasang. Jalankan: pip install supabase")
    url, key, _ = _get_credentials()
    if not url or not key:
        raise SupabaseError("SUPABASE_URL dan SUPABASE_KEY belum dikonfigurasi di .streamlit/secrets.toml atau environment.")
    return create_client(url, key)


def save_document_record(
    doc_id: str,
    filename: str,
    file_type: str,
    mime_type: str,
    signer: str,
    timestamp: str,
    digest_hex: str,
    signature_b64: str,
    key_id: str,
    original_bytes: bytes,
) -> None:
    """Unggah file asli ke Supabase Storage dan simpan metadata ke tabel signed_documents."""
    client = _client()
    _, _, bucket = _get_credentials()
    storage_path = f"{doc_id}/{filename}"
    try:
        client.storage.from_(bucket).upload(
            path=storage_path,
            file=original_bytes,
            file_options={"content-type": mime_type, "upsert": "true"},
        )
        client.table(TABLE_NAME).insert({
            "id": doc_id,
            "filename": filename,
            "file_type": file_type,
            "mime_type": mime_type,
            "signer": signer,
            "timestamp": timestamp,
            "digest": digest_hex,
            "signature_b64": signature_b64,
            "key_id": key_id,
            "storage_path": storage_path,
        }).execute()
    except Exception as e:
        raise SupabaseError(f"Gagal menyimpan ke Supabase: {e}")


def get_document_record(doc_id: str) -> Optional[dict]:
    """Ambil metadata dan bytes file asli dari Supabase berdasarkan doc_id."""
    client = _client()
    _, _, bucket = _get_credentials()
    try:
        resp = client.table(TABLE_NAME).select("*").eq("id", doc_id).limit(1).execute()
        rows = resp.data or []
        if not rows:
            return None
        row = rows[0]
        original_bytes = client.storage.from_(bucket).download(row["storage_path"])
        return {**row, "original_bytes": original_bytes}
    except Exception as e:
        raise SupabaseError(f"Gagal mengambil data dari Supabase: {e}")

