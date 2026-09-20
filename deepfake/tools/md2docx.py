#!/usr/bin/env python3
"""Membangun .docx dengan catatan kaki Word asli dari berkas markdown sederhana.

Markdown yang didukung:
    # Judul              -> judul (rata tengah, tebal)
    ## Bagian            -> Heading 1
    ### Subbagian        -> Heading 2
    #### Anak subbagian  -> Heading 3
    > kutipan            -> paragraf kutipan (indentasi kiri, cetak miring)
    | a | b |            -> tabel
    paragraf biasa       -> isi (rata kiri-kanan, indentasi baris pertama)
    *teks*               -> cetak miring
    [^12]                -> rujukan catatan kaki (Word)
    [label]: ...         -> definisi catatan kaki
"""

from __future__ import annotations

import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml.ns import qn, nsmap
from docx.shared import Cm, Pt

W_NS = nsmap["w"]

FOOTNOTE_RE = re.compile(r"\[\^([^\]]+)\]")
ITALIC_RE = re.compile(r"\*([^*\n]+)\*")


def esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def runs_xml(text: str, style: str | None = None, rpr_extra: str = "") -> str:
    """Ubah teks markdown inline menjadi deretan run OOXML."""
    out: list[str] = []
    pos = 0
    for m in ITALIC_RE.finditer(text):
        if m.start() > pos:
            out.append(_run(text[pos : m.start()], False, style, rpr_extra))
        out.append(_run(m.group(1), True, style, rpr_extra))
        pos = m.end()
    if pos < len(text):
        out.append(_run(text[pos:], False, style, rpr_extra))
    if not out:
        out.append(_run("", False, style, rpr_extra))
    return "".join(out)


def _run(text: str, italic: bool, style: str | None, rpr_extra: str) -> str:
    rpr = ""
    if style:
        rpr += f'<w:rStyle w:val="{esc(style)}"/>'
    if italic:
        rpr += "<w:i/>"
    rpr += rpr_extra
    rpr = f"<w:rPr>{rpr}</w:rPr>" if rpr else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'


class Footnotes:
    """Mengumpulkan definisi catatan kaki dan membangun bagian footnotes.xml."""

    def __init__(self) -> None:
        self.labels: list[str] = []
        self.texts: dict[str, str] = {}

    def add(self, label: str, text: str) -> None:
        if label not in self.texts:
            self.labels.append(label)
        self.texts[label] = text

    def id_for(self, label: str) -> int:
        return self.labels.index(label) + 1

    def xml(self) -> str:
        parts = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            f'<w:footnotes xmlns:w="{W_NS}">',
            self._special(0, "separator"),
            self._special(1, "continuationSeparator"),
        ]
        for label in self.labels:
            fid = self.id_for(label)
            body = runs_xml(self.texts[label], style="FootnoteText")
            parts.append(
                f'<w:footnote w:id="{fid}">'
                '<w:p>'
                '<w:pPr><w:pStyle w:val="FootnoteText"/></w:pPr>'
                '<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr>'
                '<w:footnoteRef/></w:r>'
                f'<w:r><w:rPr><w:rStyle w:val="FootnoteText"/></w:rPr>'
                '<w:t xml:space="preserve"> </w:t></w:r>'
                f"{body}"
                "</w:p>"
                "</w:footnote>"
            )
        parts.append("</w:footnotes>")
        return "".join(parts)

    @staticmethod
    def _special(fid: int, kind: str) -> str:
        return (
            f'<w:footnote w:type="{kind}" w:id="{fid}">'
            '<w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
            f'<w:r><w:{kind}/></w:r>'
            "</w:p>"
            "</w:footnote>"
        )


def footnote_reference(footnotes: Footnotes, label: str) -> str:
    fid = footnotes.id_for(label)
    return (
        f'<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr>'
        f'<w:footnoteReference w:id="{fid}"/></w:r>'
    )


class Builder:
    def __init__(self) -> None:
        self.doc = Document()
        self.footnotes = Footnotes()
        self._prepare_document()
        self._prepare_styles()

    # ---------- penyiapan ----------
    def _prepare_document(self) -> None:
        section = self.doc.sections[0]
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(3.0)
        section.bottom_margin = Cm(3.0)
        section.left_margin = Cm(3.0)
        section.right_margin = Cm(2.5)
        section.footer_distance = Cm(1.5)

    def _prepare_styles(self) -> None:
        styles = self.doc.styles

        normal = styles["Normal"]
        normal.font.name = "Times New Roman"
        normal.font.size = Pt(12)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        normal.element.rPr.rFonts.set(qn("w:cs"), "Times New Roman")
        pf = normal.paragraph_format
        pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        pf.space_after = Pt(0)
        pf.space_before = Pt(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        # bahasa dokumen
        lang = normal.element.rPr.makeelement(qn("w:lang"), {})
        lang.set(qn("w:val"), "id-ID")
        lang.set(qn("w:eastAsia"), "id-ID")
        lang.set(qn("w:bidi"), "ar-SA")
        normal.element.rPr.append(lang)

        self._ensure_styles()

        specs = [
            ("Title", "Title", 14, True, WD_ALIGN_PARAGRAPH.CENTER, 0.0),
            ("Heading 1", None, 12, True, WD_ALIGN_PARAGRAPH.LEFT, 14.0),
            ("Heading 2", None, 12, True, WD_ALIGN_PARAGRAPH.LEFT, 12.0),
            ("Heading 3", None, 12, False, WD_ALIGN_PARAGRAPH.LEFT, 8.0),
            ("Footnote Text", None, 10, False, WD_ALIGN_PARAGRAPH.JUSTIFY, 0.0),
            ("Block Text", None, 12, False, WD_ALIGN_PARAGRAPH.JUSTIFY, 0.0),
        ]
        for name, _alias, size, bold, align, before in specs:
            try:
                st = styles[name]
            except KeyError:
                continue
            st.font.name = "Times New Roman"
            st.font.size = Pt(size)
            st.font.bold = bold
            st.font.color.rgb = None
            rpr = st.element.get_or_add_rPr()
            rfonts = rpr.find(qn("w:rFonts"))
            if rfonts is None:
                rfonts = rpr.makeelement(qn("w:rFonts"), {})
                rpr.insert(0, rfonts)
            rfonts.set(qn("w:ascii"), "Times New Roman")
            rfonts.set(qn("w:hAnsi"), "Times New Roman")
            rfonts.set(qn("w:cs"), "Times New Roman")
            pf = st.paragraph_format
            pf.alignment = align
            pf.space_before = Pt(before)
            pf.space_after = Pt(6.0 if name.startswith("Heading") or name == "Title" else 0.0)
            pf.line_spacing_rule = (
                WD_LINE_SPACING.SINGLE if name == "Footnote Text" else WD_LINE_SPACING.ONE_POINT_FIVE
            )
            pf.first_line_indent = None
            pf.keep_with_next = name.startswith("Heading")


    def _ensure_styles(self) -> None:
        """Buat gaya yang tidak ada pada templat bawaan python-docx."""
        from docx.enum.style import WD_STYLE_TYPE

        existing = {st.name: st for st in self.doc.styles}

        if "Footnote Text" not in existing:
            ft = self.doc.styles.add_style("Footnote Text", WD_STYLE_TYPE.PARAGRAPH)
            ft.base_style = self.doc.styles["Normal"]
            ft.quick_style = True
            ft.font.name = "Times New Roman"
            ft.font.size = Pt(10)
            pf = ft.paragraph_format
            pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
            pf.space_after = Pt(0)
            pf.space_before = Pt(0)
            pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        if "Block Text" not in existing:
            bt = self.doc.styles.add_style("Block Text", WD_STYLE_TYPE.PARAGRAPH)
            bt.base_style = self.doc.styles["Normal"]
            bt.quick_style = True
            bt.font.name = "Times New Roman"
            bt.font.size = Pt(12)

        if "Footnote Reference" not in existing:
            fr = self.doc.styles.add_style("Footnote Reference", WD_STYLE_TYPE.CHARACTER)
            fr.font.superscript = True
            fr.font.name = "Times New Roman"
            fr.font.size = Pt(10)

    # ---------- penulisan ----------
    def title(self, text: str) -> None:
        p = self.doc.add_paragraph(style="Title")
        self._fill(p, text)
        p.paragraph_format.space_after = Pt(18)

    def heading(self, text: str, level: int) -> None:
        p = self.doc.add_paragraph(style=f"Heading {min(level, 3)}")
        self._fill(p, text)

    def body(self, text: str, quote: bool = False) -> None:
        p = self.doc.add_paragraph(style="Block Text" if quote else None)
        self._fill(p, text, quote=quote)
        if not quote:
            p.paragraph_format.first_line_indent = Cm(1.0)
            p.paragraph_format.space_after = Pt(6)
        else:
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.right_indent = Cm(0.5)
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE

    def list_item(self, text: str) -> None:
        p = self.doc.add_paragraph(style="List Bullet")
        self._fill(p, text)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        p.paragraph_format.left_indent = Cm(1.0)

    def table(self, rows: list[list[str]]) -> None:
        if not rows:
            return
        ncols = max(len(r) for r in rows)
        tbl = self.doc.add_table(rows=len(rows), cols=ncols)
        tbl.style = "Table Grid"
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = True
        for i, row in enumerate(rows):
            for j in range(ncols):
                cell = tbl.cell(i, j)
                text = row[j] if j < len(row) else ""
                cell.text = ""
                para = cell.paragraphs[0]
                para.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                para.paragraph_format.space_after = Pt(2)
                para.paragraph_format.space_before = Pt(2)
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER if i == 0 else WD_ALIGN_PARAGRAPH.LEFT
                self._fill(para, text, bold_all=(i == 0), size=10)
        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(0)
        spacer.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE

    def _fill(self, para, text: str, quote: bool = False, bold_all: bool = False,
              size: int | None = None) -> None:
        """Isi paragraf dengan run teks + rujukan catatan kaki."""
        extra = "<w:b/>" if bold_all else ""
        if size:
            extra += f'<w:sz w:val="{size * 2}"/><w:szCs w:val="{size * 2}"/>'

        style = "FootnoteText" if quote else None
        pos = 0
        for m in FOOTNOTE_RE.finditer(text):
            label = m.group(1)
            if label not in self.footnotes.texts:
                continue
            if m.start() > pos:
                self._append_runs(para, text[pos : m.start()], style, extra, quote)
            para._p.append(_xml_nodes(footnote_reference(self.footnotes, label))[0])
            pos = m.end()
        if pos < len(text):
            self._append_runs(para, text[pos:], style, extra, quote)

    def _append_runs(self, para, text: str, style, extra: str, quote: bool) -> None:
        if quote:
            extra = extra + "<w:i/>"
        for node in _xml_nodes(runs_xml(text, style=style, rpr_extra=extra)):
            para._p.append(node)

    def page_number_footer(self) -> None:
        """Nomor halaman di tengah footer."""
        para = self.doc.sections[0].footer.paragraphs[0]
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        para.paragraph_format.space_before = Pt(0)
        para.paragraph_format.space_after = Pt(0)
        for node in _xml_nodes(
            '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
            '<w:sz w:val="20"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r>'
            '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
            '<w:sz w:val="20"/></w:rPr><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
            '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
            '<w:sz w:val="20"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r>'
        ):
            para._p.append(node)

    def word_count(self) -> int:
        body = self.doc.element.body
        return len(" ".join(t.text or "" for t in body.iter(qn("w:t"))).split())

    # ---------- paket ----------
    def save(self, path: str) -> None:
        part = Part(
            PackURI("/word/footnotes.xml"),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml",
            self.footnotes.xml().encode("utf-8"),
            self.doc.part.package,
        )
        self.doc.part.relate_to(part, RT.FOOTNOTES)
        self.doc.save(path)


def _xml_nodes(fragment: str) -> list:
    """Parse fragmen OOXML menjadi daftar elemen, bukan hanya anak pertama."""
    from docx.oxml import parse_xml

    wrapper = parse_xml(f'<w:wrapper xmlns:w="{W_NS}">{fragment}</w:wrapper>')
    return list(wrapper)


# ---------- pembacaan berkas ----------
def parse_footnote_definitions(path: str) -> dict[str, str]:
    text = open(path, encoding="utf-8").read()
    defs: dict[str, str] = {}
    current: str | None = None
    buf: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^\[\^([^\]]+)\]:\s*(.*)$", line)
        if m:
            if current is not None:
                defs[current] = " ".join(buf).strip()
            current = m.group(1)
            buf = [m.group(2)]
        elif current is not None:
            if line.strip() == "":
                defs[current] = " ".join(buf).strip()
                current = None
                buf = []
            else:
                buf.append(line.strip())
    if current is not None:
        defs[current] = " ".join(buf).strip()
    return defs


def build(markdown_path: str, footnotes_path: str | None, out_path: str) -> None:
    lines = open(markdown_path, encoding="utf-8").read().splitlines()
    builder = Builder()

    if footnotes_path:
        for label, text in parse_footnote_definitions(footnotes_path).items():
            builder.footnotes.add(label, text)

    used: list[str] = []
    table_buf: list[list[str]] = []

    def flush_table() -> None:
        nonlocal table_buf
        if table_buf:
            builder.table(table_buf)
            table_buf = []

    for raw in lines:
        line = raw.rstrip()
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            table_buf.append(cells)
            continue
        flush_table()

        if not line.strip():
            continue
        if line.startswith("# "):
            builder.title(line[2:].strip())
            continue
        if line.startswith("#### "):
            builder.heading(line[5:].strip(), 3)
            continue
        if line.startswith("### "):
            builder.heading(line[4:].strip(), 2)
            continue
        if line.startswith("## "):
            builder.heading(line[3:].strip(), 1)
            continue
        if line.startswith("> "):
            builder.body(line[2:].strip(), quote=True)
            continue
        if re.match(r"^[-*]\s+", line.strip()):
            builder.list_item(re.sub(r"^[-*]\s+", "", line.strip()))
            continue
        if re.match(r"^\[\^[^\]]+\]:", line.strip()):
            continue
        builder.body(line.strip())
        for m in FOOTNOTE_RE.finditer(line):
            if m.group(1) not in used:
                used.append(m.group(1))

    flush_table()
    builder.page_number_footer()
    builder.save(out_path)
    print(f"jumlah kata isi: {builder.word_count()}")

    if footnotes_path:
        missing = [l for l in used if l not in builder.footnotes.texts]
        unused = [l for l in builder.footnotes.labels if l not in used]
        print(f"catatan kaki terpakai: {len(used)} dari {len(builder.footnotes.labels)}")
        if missing:
            print("  RUJUKAN TANPA DEFINISI:", missing)
        if unused:
            print("  DEFINISI TANPA RUJUKAN:", unused)
        # cek urutan
        order_ok = all(
            builder.footnotes.id_for(a) < builder.footnotes.id_for(b)
            for a, b in zip(used, used[1:])
        )
        print("  urutan naik:", "ya" if order_ok else "TIDAK")


if __name__ == "__main__":
    src, fn, out = sys.argv[1], sys.argv[2], sys.argv[3]
    build(src, fn if fn != "-" else None, out)
    print("ditulis:", out)
