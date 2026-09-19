#!/usr/bin/env python3
"""Extract text from PDF to markdown for reference."""
import sys
from pathlib import Path

def extract(pdf_path: Path):
    out_path = pdf_path.with_name(pdf_path.stem + "_extracted.md")
    text = ""
    try:
        import PyPDF2
        reader = PyPDF2.PdfReader(str(pdf_path))
        for i, page in enumerate(reader.pages, 1):
            t = page.extract_text() or ""
            text += f"\n\n--- Halaman {i} ---\n\n{t}"
    except ImportError:
        print("PyPDF2 belum terinstall, install dengan: pip install PyPDF2")
        sys.exit(1)
    except Exception as e:
        print(f"Gagal baca PDF: {e}")
        sys.exit(1)

    out_path.write_text(f"# Ekstraksi: {pdf_path.name}\n\nSumber: `{pdf_path}`\n\n{text}\n", encoding="utf-8")
    print(f"Berhasil ekstrak ke: {out_path}")
    print(f"Total halaman: {len(reader.pages)}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <path-to-pdf>")
        sys.exit(1)
    extract(Path(sys.argv[1]))
