# Agent — Merged Skills + Dokumen Referensi

Repo ini menggabungkan dua skill humanizer dan menyimpan dokumen referensi.

## Struktur

```
.
├── hardikpandya-main.zip          # Arsip asli Stop Slop
├── humanize-main.zip              # Arsip asli Humanizer
├── skill/
│   ├── stop-slop/                 # Hasil extract hardikpandya-main.zip
│   │   ├── SKILL.md
│   │   └── references/
│   └── humanizer/                 # Hasil extract humanize-main.zip
│       ├── SKILL.md (v3.0.0, 25 patterns)
│       └── AGENTS.md
├── dokumen/
│   ├── README.md                  # Daftar dokumen
│   └── referensi/
│       ├── Dokumen 9 (Surat Menteri Hukum dan HAM RI).pdf  # ← akan ditambahkan setelah upload ulang
│       └── Dokumen 9 (Surat Menteri Hukum dan HAM RI) - PLACEHOLDER.md
└── scripts/
    └── extract_pdf.py             # Helper ekstrak PDF → .md
```

## Status Dokumen 9

**Menunggu upload ulang** — Pada 2026-09-19 file `Dokumen 9 (Surat Menteri Hukum dan HAM RI).pdf` belum tersinkron ke workspace (`/home/user/uploads` tidak ditemukan). Placeholder sudah dibuat di `dokumen/referensi/`. Begitu Anda upload ulang, saya akan:

1. Simpan PDF asli ke `dokumen/referensi/`
2. Ekstrak teks ke `Dokumen_9_Surat_Menkumham_extracted.md`
3. Buat ringkasan (nomor surat, tanggal, perihal, isi penting) dan update `dokumen/README.md`
4. Referensikan di skill jika relevan sebagai contoh teks formal

## Cara pakai skill

Lihat `skill/stop-slop/SKILL.md` dan `skill/humanizer/SKILL.md` masing-masing.
