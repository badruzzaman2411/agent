#!/usr/bin/env python3
"""
Convert a tree of Markdown files to .docx (one .docx per .md, same relative path).

Usage: md2docx.py SRC_ROOT DST_ROOT [ASSET_ROOT]
ASSET_ROOT is where relative image paths are resolved (defaults to SRC_ROOT).
"""
import html
import os
import re
import sys
from html.parser import HTMLParser

import mistune
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

MONO = "Consolas"
BODY = "Calibri"
CODE_BG = "F2F2F2"
QUOTE_COLOR = RGBColor(0x40, 0x40, 0x40)
LINK_COLOR = RGBColor(0x0B, 0x5C, 0xAD)

markdown = mistune.create_markdown(
    renderer=None,
    plugins=["table", "strikethrough", "task_lists", "footnotes", "url"],
)


# --------------------------------------------------------------------------- #
# low-level docx helpers
# --------------------------------------------------------------------------- #

def shade(paragraph, fill=CODE_BG):
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def left_border(paragraph, color="BFBFBF", size=18):
    pPr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), str(size))
    left.set(qn("w:space"), "8")
    left.set(qn("w:color"), color)
    pbdr.append(left)
    pPr.append(pbdr)


def bottom_border(paragraph, color="BFBFBF", size=6):
    pPr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    b.set(qn("w:val"), "single")
    b.set(qn("w:sz"), str(size))
    b.set(qn("w:space"), "1")
    b.set(qn("w:color"), color)
    pbdr.append(b)
    pPr.append(pbdr)


def set_cell_shading(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def add_hyperlink(paragraph, url, text, fmt):
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rStyle = OxmlElement("w:rStyle")
    rStyle.set(qn("w:val"), "Hyperlink")
    rPr.append(rStyle)
    if fmt.get("code"):
        rFonts = OxmlElement("w:rFonts")
        for a in ("w:ascii", "w:hAnsi", "w:cs"):
            rFonts.set(qn(a), MONO)
        rPr.append(rFonts)
    if fmt.get("bold"):
        rPr.append(OxmlElement("w:b"))
    if fmt.get("italic"):
        rPr.append(OxmlElement("w:i"))
    new_run.append(rPr)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def style_run(run, fmt):
    if fmt.get("bold"):
        run.bold = True
    if fmt.get("italic"):
        run.italic = True
    if fmt.get("strike"):
        run.font.strike = True
    if fmt.get("code"):
        run.font.name = MONO
        run._element.rPr.rFonts.set(qn("w:eastAsia"), MONO)
        run.font.size = Pt(9.5)
        rPr = run._element.get_or_add_rPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), CODE_BG)
        rPr.append(shd)
    if fmt.get("sup"):
        run.font.superscript = True
    if fmt.get("color"):
        run.font.color.rgb = fmt["color"]


# --------------------------------------------------------------------------- #
# minimal HTML -> runs (for html blocks / inline html in READMEs)
# --------------------------------------------------------------------------- #

class HtmlToDoc(HTMLParser):
    def __init__(self, conv, paragraph=None):
        super().__init__(convert_charrefs=True)
        self.conv = conv
        self.p = paragraph
        self.fmt_stack = []
        self.href = None
        self.pending_heading = None
        self.in_summary = False
        self.skip = 0
        self.center = False

    def fmt(self):
        f = {}
        for d in self.fmt_stack:
            f.update(d)
        return f

    def ensure_p(self):
        if self.p is None:
            self.p = self.conv.doc.add_paragraph()
            if self.center:
                self.p.alignment = 1
        return self.p

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in ("strong", "b"):
            self.fmt_stack.append({"bold": True})
        elif tag in ("em", "i"):
            self.fmt_stack.append({"italic": True})
        elif tag in ("code", "kbd", "tt"):
            self.fmt_stack.append({"code": True})
        elif tag == "sup":
            self.fmt_stack.append({"sup": True})
        elif tag == "a":
            self.href = a.get("href")
        elif tag == "br":
            self.ensure_p().add_run().add_break()
        elif tag == "img":
            self.conv.render_image(a.get("src", ""), a.get("alt", ""), self.p)
        elif tag in ("p", "div", "li", "tr", "blockquote", "figure", "figcaption", "section"):
            if tag == "li":
                self.p = self.conv.doc.add_paragraph(style="List Bullet")
            else:
                self.p = None
            self.center = a.get("align") == "center"
        elif re.match(r"h[1-6]$", tag):
            self.p = self.conv.doc.add_heading(level=int(tag[1]))
        elif tag == "summary":
            self.p = self.conv.doc.add_paragraph()
            self.fmt_stack.append({"bold": True})
            self.in_summary = True
        elif tag == "details":
            self.p = None
        elif tag == "hr":
            self.conv.render_rule()
            self.p = None

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        elif tag in ("strong", "b", "em", "i", "code", "kbd", "tt", "sup"):
            if self.fmt_stack:
                self.fmt_stack.pop()
        elif tag == "a":
            self.href = None
        elif tag in ("p", "div", "li", "tr", "blockquote", "summary", "details", "figure", "section") or re.match(r"h[1-6]$", tag):
            if tag == "summary" and self.fmt_stack:
                self.fmt_stack.pop()
            self.p = None
            self.center = False

    def handle_data(self, data):
        if self.skip:
            return
        text = re.sub(r"\s+", " ", data)
        if not text.strip():
            return
        if self.p is None:
            text = text.lstrip()
        p = self.ensure_p()
        if self.href:
            self.conv.add_link(p, self.href, text, self.fmt())
        else:
            r = p.add_run(text)
            style_run(r, self.fmt())


# --------------------------------------------------------------------------- #
# converter
# --------------------------------------------------------------------------- #

class Converter:
    def __init__(self, src_path, asset_dir):
        self.src_path = src_path
        self.asset_dir = asset_dir
        self.doc = Document()
        self.footnotes = {}
        self._setup_styles()

    # ---- styles --------------------------------------------------------- #
    def _setup_styles(self):
        doc = self.doc
        sec = doc.sections[0]
        sec.page_height = Cm(29.7)
        sec.page_width = Cm(21.0)
        sec.left_margin = sec.right_margin = Cm(2.3)
        sec.top_margin = sec.bottom_margin = Cm(2.0)
        normal = doc.styles["Normal"]
        normal.font.name = BODY
        normal.font.size = Pt(11)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY)
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.08
        for i in range(1, 7):
            st = doc.styles[f"Heading {i}"]
            st.font.name = BODY
            st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY)
            st.font.color.rgb = RGBColor(0x1F, 0x1F, 0x1F)
            st.font.bold = True
            st.font.size = Pt({1: 20, 2: 15, 3: 13, 4: 12, 5: 11, 6: 11}[i])
            st.paragraph_format.space_before = Pt({1: 18, 2: 14, 3: 12, 4: 10, 5: 8, 6: 8}[i])
            st.paragraph_format.space_after = Pt(4)
            st.paragraph_format.keep_with_next = True
        from docx.enum.style import WD_STYLE_TYPE
        if "Hyperlink" not in [s.name for s in doc.styles]:
            hs = doc.styles.add_style("Hyperlink", WD_STYLE_TYPE.CHARACTER)
            hs.font.color.rgb = LINK_COLOR
            hs.font.underline = True
        for name in ("List Bullet", "List Bullet 2", "List Bullet 3", "List Number", "List Number 2", "List Number 3"):
            try:
                doc.styles[name].paragraph_format.space_after = Pt(2)
            except KeyError:
                pass

    # ---- inline --------------------------------------------------------- #
    def add_link(self, p, url, text, fmt):
        target = self.resolve_link(url)
        if target:
            add_hyperlink(p, target, text, fmt)
        else:
            r = p.add_run(text)
            style_run(r, dict(fmt, color=LINK_COLOR))

    def resolve_link(self, url):
        if not url:
            return None
        if re.match(r"^(https?:|mailto:|ftp:)", url):
            return url
        if url.startswith("#"):
            return None
        base = url.split("#", 1)[0]
        if base.lower().endswith(".md"):
            return base[:-3] + ".docx"
        return None

    def render_inline(self, p, children, fmt=None):
        fmt = dict(fmt or {})
        for tok in children or []:
            t = tok["type"]
            if t == "text":
                r = p.add_run(tok.get("raw", ""))
                style_run(r, fmt)
            elif t == "strong":
                self.render_inline(p, tok.get("children"), dict(fmt, bold=True))
            elif t == "emphasis":
                self.render_inline(p, tok.get("children"), dict(fmt, italic=True))
            elif t == "strikethrough":
                self.render_inline(p, tok.get("children"), dict(fmt, strike=True))
            elif t == "codespan":
                r = p.add_run(tok.get("raw", ""))
                style_run(r, dict(fmt, code=True))
            elif t == "link":
                url = tok.get("attrs", {}).get("url", "")
                text = self.plain_text(tok.get("children")) or url
                # inline code inside link text keeps its look
                inner = tok.get("children") or []
                code = len(inner) == 1 and inner[0]["type"] == "codespan"
                self.add_link(p, url, text, dict(fmt, code=code))
            elif t == "image":
                self.render_image(tok.get("attrs", {}).get("url", ""), self.plain_text(tok.get("children")), p)
            elif t == "softbreak":
                r = p.add_run(" ")
            elif t == "linebreak":
                p.add_run().add_break()
            elif t == "inline_html":
                raw = tok.get("raw", "")
                if re.match(r"<br\s*/?>", raw, re.I):
                    p.add_run().add_break()
                elif re.match(r"<img", raw, re.I):
                    m = re.search(r'src="([^"]*)"', raw)
                    a = re.search(r'alt="([^"]*)"', raw)
                    self.render_image(m.group(1) if m else "", a.group(1) if a else "", p)
                elif re.match(r"<(kbd|code)>", raw, re.I):
                    fmt["code"] = True
                elif re.match(r"</(kbd|code)>", raw, re.I):
                    fmt.pop("code", None)
                elif re.match(r"<(b|strong)>", raw, re.I):
                    fmt["bold"] = True
                elif re.match(r"</(b|strong)>", raw, re.I):
                    fmt.pop("bold", None)
                elif re.match(r"<(i|em)>", raw, re.I):
                    fmt["italic"] = True
                elif re.match(r"</(i|em)>", raw, re.I):
                    fmt.pop("italic", None)
                elif re.match(r"<sup>", raw, re.I):
                    fmt["sup"] = True
                elif re.match(r"</sup>", raw, re.I):
                    fmt.pop("sup", None)
                elif re.match(r"<a\s", raw, re.I):
                    m = re.search(r'href="([^"]*)"', raw)
                    fmt["_href"] = m.group(1) if m else None
                elif re.match(r"</a>", raw, re.I):
                    fmt.pop("_href", None)
                else:
                    pass  # other tags are dropped
            elif t == "footnote_ref":
                r = p.add_run(f"[{tok.get('attrs', {}).get('index', '?')}]")
                style_run(r, dict(fmt, sup=True))
            elif t == "task_list_item":
                pass
            elif "children" in tok:
                self.render_inline(p, tok["children"], fmt)
            elif "raw" in tok:
                r = p.add_run(tok["raw"])
                style_run(r, fmt)

    def plain_text(self, children):
        out = []
        for tok in children or []:
            if "raw" in tok and tok["type"] in ("text", "codespan", "inline_html"):
                if tok["type"] != "inline_html":
                    out.append(tok["raw"])
            elif "children" in tok:
                out.append(self.plain_text(tok["children"]))
        return "".join(out)

    # ---- images --------------------------------------------------------- #
    def render_image(self, url, alt, p=None):
        if not url:
            return
        if re.search(r"shields\.io|badge|/actions/workflows/.*badge", url):
            return  # CI/version badges are noise in a document
        local = None
        if not re.match(r"^https?:", url):
            cand = os.path.normpath(os.path.join(os.path.dirname(self.src_path), url.split("?")[0]))
            if os.path.isfile(cand) and cand.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp")):
                local = cand
        if local:
            para = p if p is not None else self.doc.add_paragraph()
            try:
                run = para.add_run()
                run.add_picture(local, width=Cm(16))
                return
            except Exception:
                pass
        if alt:
            para = p if p is not None else self.doc.add_paragraph()
            r = para.add_run(f"[Image: {alt}]")
            r.italic = True
            r.font.color.rgb = RGBColor(0x60, 0x60, 0x60)

    # ---- blocks --------------------------------------------------------- #
    def render_rule(self):
        p = self.doc.add_paragraph()
        bottom_border(p)
        p.paragraph_format.space_after = Pt(8)

    def render_code(self, raw, info=None):
        lines = raw.rstrip("\n").split("\n")
        p = self.doc.add_paragraph()
        shade(p)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.left_indent = Cm(0.3)
        for i, line in enumerate(lines):
            r = p.add_run(line)
            r.font.name = MONO
            r._element.rPr.rFonts.set(qn("w:eastAsia"), MONO)
            r.font.size = Pt(9)
            if i < len(lines) - 1:
                r.add_break()

    def render_front_matter(self, yaml_text):
        p = self.doc.add_paragraph()
        shade(p, "F7F7F7")
        left_border(p, "D0D0D0")
        p.paragraph_format.space_after = Pt(10)
        lines = yaml_text.rstrip("\n").split("\n")
        for i, line in enumerate(lines):
            r = p.add_run(line)
            r.font.name = MONO
            r._element.rPr.rFonts.set(qn("w:eastAsia"), MONO)
            r.font.size = Pt(8.5)
            r.font.color.rgb = RGBColor(0x50, 0x50, 0x50)
            if i < len(lines) - 1:
                r.add_break()

    def render_blocks(self, tokens, ctx=None):
        ctx = ctx or {"depth": 0, "quote": 0}
        for tok in tokens:
            t = tok["type"]
            if t == "blank_line":
                continue
            if t == "heading":
                level = min(tok["attrs"]["level"], 6)
                p = self.doc.add_heading(level=level)
                self.render_inline(p, tok.get("children"))
            elif t == "paragraph":
                p = self.new_paragraph(ctx)
                self.render_inline(p, tok.get("children"))
                self.drop_if_empty(p)
            elif t == "block_text":
                p = self.new_paragraph(ctx)
                self.render_inline(p, tok.get("children"))
            elif t == "block_code":
                self.render_code(tok.get("raw", ""), tok.get("attrs", {}).get("info"))
            elif t == "block_quote":
                self.render_blocks(tok.get("children", []), dict(ctx, quote=ctx["quote"] + 1))
            elif t == "list":
                self.render_list(tok, ctx)
            elif t == "thematic_break":
                self.render_rule()
            elif t == "table":
                self.render_table(tok)
            elif t == "block_html":
                HtmlToDoc(self).feed(tok.get("raw", ""))
            elif t == "footnotes":
                self.render_footnotes(tok)
            elif t == "footnote_item":
                pass
            elif t in ("linebreak", "softbreak"):
                continue
            elif "children" in tok:
                self.render_blocks(tok["children"], ctx)
            elif "raw" in tok:
                p = self.new_paragraph(ctx)
                p.add_run(tok["raw"])

    def drop_if_empty(self, p):
        if not p.text.strip() and "<w:drawing" not in p._p.xml and "<w:hyperlink" not in p._p.xml:
            p._p.getparent().remove(p._p)

    def new_paragraph(self, ctx, style=None):
        p = self.doc.add_paragraph(style=style) if style else self.doc.add_paragraph()
        if ctx.get("quote"):
            p.paragraph_format.left_indent = Cm(0.6 * ctx["quote"] + 0.6 * ctx.get("depth", 0))
            left_border(p)
            for r in p.runs:
                r.font.color.rgb = QUOTE_COLOR
            p._quote = True
        elif ctx.get("depth"):
            # continuation paragraph inside a list item
            p.paragraph_format.left_indent = Cm(0.63 * ctx["depth"])
        return p

    def render_list(self, tok, ctx):
        ordered = tok["attrs"].get("ordered", False)
        start = tok["attrs"].get("start") or 1
        depth = ctx.get("depth", 0)
        n = start
        for item in tok.get("children", []):
            if item["type"] not in ("list_item", "task_list_item"):
                continue
            checked = item.get("attrs", {}).get("checked")
            children = item.get("children", [])
            first = True
            for child in children:
                if child["type"] in ("paragraph", "block_text") and first:
                    first = False
                    if ordered:
                        p = self.doc.add_paragraph()
                        p.paragraph_format.left_indent = Cm(0.63 * (depth + 1))
                        p.paragraph_format.first_line_indent = Cm(-0.63)
                        p.paragraph_format.space_after = Pt(2)
                        p.add_run(f"{n}.\t")
                        tabs = p.paragraph_format.tab_stops
                        tabs.add_tab_stop(Cm(0.63 * (depth + 1)))
                    else:
                        style = "List Bullet" if depth == 0 else f"List Bullet {min(depth + 1, 3)}"
                        p = self.doc.add_paragraph(style=style)
                    if ctx.get("quote"):
                        left_border(p)
                    if checked is not None:
                        p.add_run("\u2611 " if checked else "\u2610 ")
                    self.render_inline(p, child.get("children"))
                elif child["type"] == "list":
                    self.render_list(child, dict(ctx, depth=depth + 1))
                elif child["type"] == "block_code":
                    self.render_code(child.get("raw", ""))
                else:
                    self.render_blocks([child], dict(ctx, depth=depth + 1))
            if first:  # empty item
                p = self.doc.add_paragraph(style="List Bullet")
            n += 1

    def render_table(self, tok):
        head = None
        rows = []
        for part in tok.get("children", []):
            if part["type"] == "table_head":
                head = part.get("children", [])
            elif part["type"] == "table_body":
                for row in part.get("children", []):
                    rows.append(row.get("children", []))
        ncols = max([len(head or [])] + [len(r) for r in rows]) if (head or rows) else 0
        if ncols == 0:
            return
        table = self.doc.add_table(rows=0, cols=ncols)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        if head:
            cells = table.add_row().cells
            for i, cell_tok in enumerate(head):
                para = cells[i].paragraphs[0]
                self.render_inline(para, cell_tok.get("children"), {"bold": True})
                set_cell_shading(cells[i], "E8E8E8")
        for row in rows:
            cells = table.add_row().cells
            for i, cell_tok in enumerate(row[:ncols]):
                para = cells[i].paragraphs[0]
                self.render_inline(para, cell_tok.get("children"))
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    para.paragraph_format.space_after = Pt(1)
                    for r in para.runs:
                        if r.font.size is None:
                            r.font.size = Pt(9.5)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def render_footnotes(self, tok):
        self.doc.add_heading("Notes", level=3)
        for item in tok.get("children", []):
            idx = item.get("attrs", {}).get("index", "")
            p = self.doc.add_paragraph()
            r = p.add_run(f"[{idx}] ")
            r.font.superscript = True
            for child in item.get("children", []):
                if child["type"] in ("paragraph", "block_text"):
                    self.render_inline(p, child.get("children"))

    # ---- entry ---------------------------------------------------------- #
    def convert(self, text, out_path):
        text = text.replace("\r\n", "\n")
        fm = None
        m = re.match(r"^---\n(.*?)\n(?:---|\.\.\.)\n", text, re.S)
        if m:
            fm = m.group(1)
            text = text[m.end():]
        if fm:
            self.render_front_matter(fm)
        tokens = markdown(text)
        self.render_blocks(tokens)
        # title metadata
        for tok in tokens:
            if tok["type"] == "heading":
                self.doc.core_properties.title = self.plain_text(tok.get("children"))[:250]
                break
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        self.doc.save(out_path)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    asset_root = sys.argv[3] if len(sys.argv) > 3 else src
    n = 0
    for dp, dn, fn in os.walk(src):
        dn[:] = sorted(dn)
        for f in sorted(fn):
            if not f.lower().endswith(".md"):
                continue
            sp = os.path.join(dp, f)
            rel = os.path.relpath(sp, src)
            asset_path = os.path.join(asset_root, rel)
            with open(sp, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            out = os.path.join(dst, rel[:-3] + ".docx")
            try:
                Converter(asset_path, os.path.dirname(asset_path)).convert(text, out)
                n += 1
            except Exception as e:  # keep going, report at the end
                print(f"FAILED {rel}: {type(e).__name__}: {e}", file=sys.stderr)
    print(f"converted {n} files -> {dst}")


if __name__ == "__main__":
    main()
