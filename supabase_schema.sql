-- Jalankan SQL ini di Supabase SQL Editor
create table if not exists public.signed_documents (
    id text primary key,
    filename text not null,
    file_type text not null,
    mime_type text not null,
    signer text not null,
    timestamp text not null,
    digest text not null,
    signature_b64 text not null,
    key_id text not null,
    storage_path text not null,
    created_at timestamptz default now()
);

-- Buat bucket Storage bernama 'signed-originals' (Private atau Public sesuai kebutuhan).
-- Jika menggunakan anon key tanpa auth, pastikan RLS policy mengizinkan insert & select.

