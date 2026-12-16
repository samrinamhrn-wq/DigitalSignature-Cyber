"""Manajemen pengajuan surat mahasiswa & penomoran surat otomatis.

Menggunakan Supabase (tabel `letter_requests`) jika terkonfigurasi, dengan
fallback otomatis ke penyimpanan JSON lokal (`data/letter_requests.json`)
agar aplikasi tetap berjalan penuh secara lokal.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from core import supabase_store

_LOCAL_DB = Path(__file__).resolve().parent.parent / "data" / "letter_requests.json"

_ROMAN_MONTHS = [
    "", "I", "II", "III", "IV", "V", "VI",
    "VII", "VIII", "IX", "X", "XI", "XII",
]


def _load_local() -> list[dict]:
    if not _LOCAL_DB.exists():
        return []
    try:
        return json.loads(_LOCAL_DB.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_local(items: list[dict]) -> None:
    _LOCAL_DB.parent.mkdir(parents=True, exist_ok=True)
    _LOCAL_DB.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def list_requests(status: str | None = None) -> list[dict]:
    """Ambil daftar pengajuan surat, diurutkan dari yang terbaru."""
    items: list[dict] | None = None
    if supabase_store.is_configured():
        try:
            client = supabase_store._client()
            q = client.table("letter_requests").select("*").order("created_at", desc=True)
            if status:
                q = q.eq("status", status)
            res = q.execute()
            items = res.data or []
        except Exception:
            items = None

    if items is None:
        items = _load_local()
        if status:
            items = [x for x in items if x.get("status") == status]
        items = sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)
    return items


def create_request(letter_type: str, student_name: str, student_nim: str, payload: dict) -> dict:
    """Buat pengajuan surat baru dengan status PENDING."""
    now = datetime.now(timezone.utc).isoformat()
    record = {
        "id": uuid.uuid4().hex[:12],
        "letter_type": letter_type.upper(),
        "student_name": student_name.strip(),
        "student_nim": student_nim.strip(),
        "status": "PENDING",
        "payload": payload,
        "letter_number": None,
        "signed_doc_id": None,
        "signed_pdf_b64": None,
        "reviewer_note": None,
        "created_at": now,
        "updated_at": now,
    }
    if supabase_store.is_configured():
        try:
            client = supabase_store._client()
            client.table("letter_requests").insert(record).execute()
            return record
        except Exception:
            pass

    items = _load_local()
    items.append(record)
    _save_local(items)
    return record


def update_request(req_id: str, updates: dict) -> dict | None:
    """Perbarui status/hasil pengajuan surat."""
    updates = {**updates, "updated_at": datetime.now(timezone.utc).isoformat()}
    if supabase_store.is_configured():
        try:
            client = supabase_store._client()
            res = client.table("letter_requests").update(updates).eq("id", req_id).execute()
            if res.data:
                return res.data[0]
        except Exception:
            pass

    items = _load_local()
    for item in items:
        if item["id"] == req_id:
            item.update(updates)
            _save_local(items)
            return item
    return None


def generate_letter_number(letter_type: str) -> str:
    """Generate nomor surat unik berurutan, mis. 001/PRODI-TI/MAGANG/XII/2026."""
    now = datetime.now(timezone.utc)
    all_reqs = list_requests()
    approved_count = sum(1 for r in all_reqs if r.get("letter_number"))
    seq = approved_count + 1
    roman = _ROMAN_MONTHS[now.month]
    return f"{seq:03d}/PRODI-TI/{letter_type.upper()}/{roman}/{now.year}"


def get_dashboard_stats() -> dict:
    """Hitung statistik ringkas untuk Bento Metric Cards."""
    reqs = list_requests()
    total = len(reqs)
    pending = sum(1 for r in reqs if r.get("status") == "PENDING")
    approved = sum(1 for r in reqs if r.get("status") == "APPROVED")
    rejected = sum(1 for r in reqs if r.get("status") == "REJECTED")
    return {
        "total": total,
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
    }


def search_public_documents(query: str) -> list[dict]:
    """Cari dokumen publik berdasarkan ID dokumen, nomor surat, NIM, atau nama."""
    q = (query or "").strip().lower()
    if not q:
        return []

    results: list[dict] = []
    seen_ids: set[str] = set()

    # 1. Cari di letter_requests (NIM, nama mahasiswa, nomor surat, signed_doc_id)
    for r in list_requests():
        if r.get("status") != "APPROVED":
            continue
        haystack = " ".join([
            str(r.get("signed_doc_id") or ""),
            str(r.get("letter_number") or ""),
            str(r.get("student_nim") or ""),
            str(r.get("student_name") or ""),
            str(r.get("letter_type") or ""),
        ]).lower()
        if q in haystack:
            doc_id = r.get("signed_doc_id") or r.get("id")
            if doc_id not in seen_ids:
                seen_ids.add(doc_id)
                results.append({
                    "source": "letter_request",
                    "doc_id": r.get("signed_doc_id"),
                    "letter_number": r.get("letter_number"),
                    "letter_type": r.get("letter_type"),
                    "student_name": r.get("student_name"),
                    "student_nim": r.get("student_nim"),
                    "signed_pdf_b64": r.get("signed_pdf_b64"),
                    "updated_at": r.get("updated_at"),
                })

    # 2. Cari di Supabase signed_documents (doc_id, signer, filename, letter_number)
    if supabase_store.is_configured():
        try:
            client = supabase_store._client()
            rows = client.table("signed_documents").select(
                "id,filename,file_type,mime_type,signer,timestamp,digest,key_id,letter_number"
            ).order("created_at", desc=True).limit(100).execute().data or []
            for row in rows:
                haystack = " ".join([
                    str(row.get("id") or ""),
                    str(row.get("filename") or ""),
                    str(row.get("signer") or ""),
                    str(row.get("letter_number") or ""),
                ]).lower()
                if q in haystack and row["id"] not in seen_ids:
                    seen_ids.add(row["id"])
                    results.append({
                        "source": "signed_documents",
                        "doc_id": row["id"],
                        "filename": row["filename"],
                        "file_type": row["file_type"],
                        "signer": row["signer"],
                        "timestamp": row["timestamp"],
                        "digest": row["digest"],
                        "key_id": row["key_id"],
                        "letter_number": row.get("letter_number"),
                    })
        except Exception:
            pass

    return results
