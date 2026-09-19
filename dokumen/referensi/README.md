# Referensi Dokumen

Simpan PDF asli di folder ini.

- `Dokumen 9 (Surat Menteri Hukum dan HAM RI).pdf` — akan ditempatkan di sini setelah upload ulang berhasil.

Setelah file tersedia, jalankan ekstraksi teks:
```bash
python3 -m pip install -q PyPDF2
python3 scripts/extract_pdf.py dokumen/referensi/"Dokumen 9 (Surat Menteri Hukum dan HAM RI).pdf"
```
