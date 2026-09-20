# Berkas kerja: naskah deep fake

| Berkas | Isi |
| --- | --- |
| `Naskah-Deepfake-Final.docx` | **Hasil akhir.** Naskah yang sudah dihumanisasi dan dikoreksi, dengan 79 catatan kaki Word asli (bukan catatan akhir). Bagian "Catatan Redaksional atas Naskah" di ujung dokumen dapat dihapus sebelum pengiriman. |
| `Laporan-Verifikasi.docx` | Laporan pemeriksaan seluruh sumber dan ketentuan hukum, dalam format yang sama. |
| `final.md` | Sumber markdown naskah akhir. |
| `catatan-kaki-final.md` | Sumber markdown 79 catatan kaki naskah akhir. |
| `laporan-verifikasi.md` | Sumber markdown laporan verifikasi. |
| `asli.md`, `catatan-kaki.md` | Arsip naskah dan catatan kaki sebagaimana diterima, untuk pembanding. |
| `tools/md2docx.py` | Pembangun `.docx`: `python3 tools/md2docx.py final.md catatan-kaki-final.md Naskah-Deepfake-Final.docx`. |

Markdown yang dikenali pembangun: `#` judul, `##`/`###`/`####` heading, `>` kutipan, `| ... |` tabel, `- ` butir, `*teks*` cetak miring, `[^n]` rujukan catatan kaki, dan `[^n]: ...` definisinya.
