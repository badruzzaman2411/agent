# Laporan: menghilangkan gaya tulisan AI dari dokumen `.md`

Semua **162 file Markdown** di dalam 8 arsip zip pada repositori ini disunting supaya tidak lagi memakai pola tulisan khas AI, **tanpa mengubah isi, fakta, angka, kode, maupun tautan**. Hasil akhirnya diserahkan sebagai **file `.docx`** (satu dokumen per file `.md`, struktur folder sama seperti di dalam zip).

## Isi folder `humanized/`

| Path | Isi |
|---|---|
| `docx/<proyek>/…/*.docx` | 162 dokumen Word hasil akhir (deliverable utama) |
| `humanized-docx.zip` | Semua `.docx` di atas dalam satu arsip, untuk diunduh sekaligus |
| `md/<proyek>/…/*.md` | Versi Markdown yang sudah disunting (sumber dari `.docx`; berguna untuk `diff` dengan aslinya) |
| `report.json` | Hitungan perubahan per file dan per aturan |
| `REPORT.md` | Laporan ini |

Arsip zip asli di root repositori **tidak disentuh**. Pipeline-nya ada di `tools/humanize/` dan bisa dijalankan ulang dengan `./tools/humanize/run.sh` (lihat bagian akhir).

## Apa yang dimaksud "unsur AI" di sini

Acuannya adalah daftar tanda tulisan AI (Wikipedia *Signs of AI writing*) yang juga dipakai oleh `humanize-main/SKILL.md` di repositori ini. Yang dibersihkan:

| Pola | Contoh nyata dari dokumen (sebelum → sesudah) |
|---|---|
| Em dash / en dash / `--` sebagai perekat kalimat | `Your job is to check their claims against empirical evidence — not to agree…` → `…against empirical evidence, not to agree…` |
| Dash di judul | `## Step 1 — Load the Analysis` → `## Step 1: Load the Analysis` |
| Label bold di setiap butir daftar | `- **Multi-Provider** — 60 listed OpenRouter models…` → `- Multi-Provider: 60 listed OpenRouter models…` |
| Kontras "bukan X, melainkan Y" yang hanya dramatis | `G0DM0D3 is not just a chat UI — it's scaffolding for cognitive liberation.` → `G0DM0D3 is scaffolding for cognitive liberation.` |
| Fragmen / penutup satu baris yang dramatis | `Claude writes code confidently. Too confidently.` → `Claude writes code with more confidence than it has earned.`; `G0DM0D3 is free for you. Full stop.` → `G0DM0D3 is free for you.` |
| Judul Title Case | `## Reporting a Vulnerability` → `## Reporting a vulnerability` (hanya bila semua kata di judul aman untuk diturunkan; nama produk/istilah tetap) |
| Emoji dekoratif di judul/butir | `## ✨ Features` → `## Features` (emoji yang bermakna, mis. "Made with 🖤", dibiarkan) |
| Garis pemisah `---` di antara setiap bagian | dihapus bila dipakai sebagai dekorasi berulang (≥4 kali dalam satu dokumen) |
| Kosakata klise / bahasa iklan | `battle-tested` → `tested`, `in order to` → `to`, `Streamlines` → `Simplifies`, `contributes to this landscape` → `contributes to this field`, `Seamless coordination` → `coordination`, `truly optional` → `optional` |
| Sisa gaya chat | mis. `Let's build the future 🚀`, kalimat pembuka `Welcome to …!` |
| Tanda kutip keriting `“ ”` | diseragamkan ke `" "` |

Dash diganti berdasarkan konteks: koma (sisipan/ekor kalimat), titik dua (label, daftar contoh, kalimat pengantar pendek), titik (bila ekornya kalimat lengkap), atau tanda kurung (sisipan berpasangan).

## Yang sengaja **tidak** diubah

- **Isi dan fakta**: tidak ada kalimat yang ditambah; angka, nama, versi, klaim tetap sama.
- **Kode**: blok kode, `inline code`, perintah, path, YAML front matter, tabel data, dan target tautan tidak disentuh (dash di dalam `` `PLAUSIBLE — UNVERIFIED` `` misalnya tetap ada karena itu literal).
- **Kutipan langsung** (teks di dalam tanda kutip) dan **daftar pustaka/sitasi** (`PAPER.md` bagian *References*) dibiarkan apa adanya.
- **`humanize-main` dan `hardikpandya-main`** adalah *rulebook* tentang tanda tulisan AI; contoh-contoh "sebelum/sesudah" di dalamnya adalah materi, bukan gaya penulisnya, jadi hanya kutip keriting dan dash di prosa naratif yang disesuaikan (praktis tidak berubah).
- **CHANGELOG** berisi pesan commit hasil tooling; hanya dash/tipografi yang dirapikan, judul dan label `**scope**:` dibiarkan.
- **Fixture uji** (`devils-advocate-main/plugin/tests/fixtures/*`) hanya dirapikan dashnya karena isinya adalah bahan uji.
- Gaya tulisan penulis yang memang manusiawi (humor, opini, kalimat pendek yang membawa informasi) dipertahankan.

## Statistik perubahan

"Baris berubah" dihitung per paragraf/butir/judul (bukan per baris fisik).

| Proyek | File .md | Baris berubah | Label bold dihapus | Judul → sentence case | Dash diganti | Garis `---` dihapus | Emoji dekoratif | Kata klise diganti |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G0DM0D3-main | 7 | 275 | 92 | 66 | 109 | 39 | 34 | 3 |
| OpenAdapt-main | 42 | 514 | 197 | 286 | 8 | 49 | 4 | 11 |
| SciBot-main | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| claude-obsidian-main | 85 | 106 | 36 | 26 | 40 | 21 | 0 | 1 |
| devils-advocate-main | 13 | 145 | 66 | 21 | 118 | 0 | 0 | 1 |
| hardikpandya-main | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| humanize-main | 3 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| steelman-skill-main | 5 | 195 | 70 | 36 | 155 | 5 | 0 | 0 |
| **Total** | **162** | **1237** | **461** | **435** | **431** | **114** | **38** | **16** |

**86 file tidak berubah sama sekali** karena memang tidak mengandung pola di atas (antara lain sebagian besar `OpenAdapt-main/docs/*`, `CODE_OF_CONDUCT.md`, template issue, dan banyak `SKILL.md` kecil di `claude-obsidian-main`). File-file itu tetap dikonversi ke `.docx` supaya setnya lengkap.

15 file dengan perubahan terbanyak:

| File | Baris berubah |
|---|---:|
| `G0DM0D3-main/PAPER.md` | 110 |
| `OpenAdapt-main/docs/architecture-evolution.md` | 70 |
| `steelman-skill-main/SKILL.md` | 65 |
| `G0DM0D3-main/README.md` | 58 |
| `G0DM0D3-main/TERMS.md` | 57 |
| `OpenAdapt-main/docs/design/telemetry-design.md` | 56 |
| `OpenAdapt-main/docs/design/tray-logging.md` | 51 |
| `OpenAdapt-main/docs/packages/viewer.md` | 51 |
| `OpenAdapt-main/docs/design/openadapt-tray.md` | 44 |
| `OpenAdapt-main/legacy/README.md` | 42 |
| `steelman-skill-main/references/examples.md` | 39 |
| `devils-advocate-main/README.md` | 38 |
| `devils-advocate-main/plugin/skills/critique/SKILL.md` | 37 |
| `steelman-skill-main/README.md` | 34 |
| `devils-advocate-main/plugin/CLAUDE.md` | 33 |

## Penyuntingan manual

Pola struktural yang tidak bisa dinilai regex (kontras dramatis, fragmen, penutup satu baris, pembuka basa-basi) disunting tangan. Semuanya tercatat di `tools/humanize/manual_edits.py` (11 suntingan):

| File | Sebelum | Sesudah |
|---|---|---|
| `devils-advocate-main/README.md` | Claude writes code confidently. Too confidently. | Claude writes code with more confidence than it has earned. |
| `devils-advocate-main/README.md` | …either passes or fails, no percentage scores, no wiggle room. | …either passes or fails, with no percentage scores and no wiggle room. |
| `devils-advocate-main/README.md` | …and a fix suggestion, no hand-waving, no vibes-based reviews. | …and a fix suggestion, which rules out hand-waving and vibes-based reviews. |
| `steelman-skill-main/README.md` | More counterarguments doesn't mean better critique. It means the model is padding. | A long list of counterarguments usually means the model is padding. |
| `steelman-skill-main/README.md` | …a failure mode, same as sycophancy. | …a failure mode, the same as sycophancy. |
| `G0DM0D3-main/README.md` | G0DM0D3 is not just a chat UI — it's scaffolding for cognitive liberation. | G0DM0D3 is scaffolding for cognitive liberation. |
| `G0DM0D3-main/API.md` | Point any OpenAI SDK at it and it just works: | Point any OpenAI SDK at it: |
| `G0DM0D3-main/TERMS.md` | G0DM0D3 is free for you. Full stop. | G0DM0D3 is free for you. |
| `OpenAdapt-main/legacy/README.md` | …are powerful automation tools. | …are automation tools. |
| `OpenAdapt-main/legacy/README.md` | Welcome to OpenAdapt! This Python library implements … with the power of Large Multimodal Modals (LMMs) by: | OpenAdapt is a Python library that implements … with Large Multimodal Models (LMMs) by: |
| `OpenAdapt-main/docs/architecture-evolution.md` | synthesizing state-of-the-art GUI agent research | synthesizing recent GUI agent research |

## Catatan dan batasan

- Penyuntingan sebagian besar otomatis dan konservatif: kalau ragu, kalimat dibiarkan. Beberapa kalimat hasil penggantian dash dengan koma memang jadi lebih panjang; itu disengaja supaya makna tidak bergeser.
- Sentence case di judul diterapkan per judul secara "semua atau tidak sama sekali", jadi dalam satu dokumen masih bisa ada judul yang tetap Title Case (biasanya karena memuat nama produk/istilah, mis. *Run with Local Models*).
- Sisa kontras "not X but Y" yang dibiarkan adalah yang kedua sisinya membawa informasi (mis. *the full published corpus, not just the current in-memory buffer*), sesuai aturan rulebook.
- Di `.docx`: tautan relatif antar dokumen `.md` diarahkan ke `.docx` padanannya; gambar PNG/JPG lokal disematkan, gambar SVG/remote ditulis sebagai teks `[Image: …]`; badge CI/versi dihilangkan; YAML front matter ditampilkan sebagai blok abu-abu di awal dokumen.
- Untuk README utama (G0DM0D3, steelman, devils-advocate, OpenAdapt) tetap disarankan dibaca ulang sekali oleh manusia sebelum dipublikasikan.

## Menjalankan ulang

```bash
pip install -r tools/humanize/requirements.txt   # python-docx, mistune, english-words
./tools/humanize/run.sh                           # ekstrak zip -> humanize -> edit manual -> docx
```

Tahapannya: `humanize_md.py` (aturan otomatis, per file, dengan laporan JSON) → `manual_edits.py` (11 suntingan tangan) → `md2docx.py` (Markdown → Word). Hasil build sementara ada di `build/` (di-ignore git).
