# -*- coding: utf-8 -*-
"""报告排版工具：A4、五号宋体正文、1.5 倍行距、首行缩进 2 字符、
三线表、图题在下、公式居中右编号、动态目录、页脚页码。

所有自定义 XML 元素都按 OOXML schema 规定的位置插入，避免 Word 提示文件损坏。
"""
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_CN = "宋体"
HEAD_CN = "黑体"
EN = "Times New Roman"
BODY_SIZE = Pt(10.5)
CAP_SIZE = Pt(9)


def _insert_in_order(parent, el, successors):
    for tag in successors:
        found = parent.find(qn(tag))
        if found is not None:
            found.addprevious(el)
            return
    parent.append(el)


def _set_run_font(run, cn=BODY_CN, en=EN, size=BODY_SIZE, bold=False, italic=False):
    run.font.name = en
    run.font.size = size
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), en)
    rFonts.set(qn("w:hAnsi"), en)
    rFonts.set(qn("w:eastAsia"), cn)
    rFonts.set(qn("w:cs"), en)


def _first_line_chars(p, chars=200):
    """两字符首行缩进：先用 API 生成 w:ind，再补 firstLineChars 属性。"""
    p.paragraph_format.first_line_indent = Pt(21)
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    ind.set(qn("w:firstLineChars"), str(chars))


def _no_indent(p):
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.left_indent = Pt(0)
    p.paragraph_format.right_indent = Pt(0)
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is not None:
        ind.set(qn("w:firstLineChars"), "0")


def setup_styles(doc):
    st = doc.styles["Normal"]
    st.font.name = EN
    st.font.size = BODY_SIZE
    st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_CN)
    pf = st.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for name, size, before, after in [("Heading 1", 12, 12, 6),
                                      ("Heading 2", 10.5, 9, 4),
                                      ("Heading 3", 10.5, 6, 3)]:
        s = doc.styles[name]
        s.font.name = EN
        s.font.size = Pt(size)
        s.font.bold = True
        s.font.color.rgb = RGBColor(0, 0, 0)
        s.element.rPr.rFonts.set(qn("w:eastAsia"), HEAD_CN)
        s.paragraph_format.space_before = Pt(before)
        s.paragraph_format.space_after = Pt(after)
        s.paragraph_format.line_spacing = 1.5
        s.paragraph_format.keep_with_next = True
        s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT


def setup_page(doc):
    for sec in doc.sections:
        sec.page_width = Cm(21)
        sec.page_height = Cm(29.7)
        for attr in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
            setattr(sec, attr, Cm(2.5))


def body(doc, text, indent=True):
    """正文段落：支持 `_{...}` 下标与 `^{...}` 上标，其余按宋体排。"""
    import re as _re
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    if indent:
        _first_line_chars(p)
    else:
        _no_indent(p)
    tokens = _re.split(r"([_^]\{[^}]*\})", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("_{") or tok.startswith("^{"):
            inner = tok[2:-1]
            inner = inner.replace("\\rm{", "").replace("}", "")
            r = p.add_run(inner)
            _set_run_font(r)
            if tok[0] == "_":
                r.font.subscript = True
            else:
                r.font.superscript = True
        else:
            r = p.add_run(tok)
            _set_run_font(r)
    return p


def h(doc, text, level=1):
    p = doc.add_heading(level=level)
    r = p.add_run(text)
    _set_run_font(r, cn=HEAD_CN, size=Pt(12 if level == 1 else 10.5), bold=True)
    return p


def caption(doc, text, above=False):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4 if above else 8)
    if above:
        p.paragraph_format.keep_with_next = True
    _no_indent(p)
    r = p.add_run(text)
    _set_run_font(r, cn=HEAD_CN, size=CAP_SIZE, bold=False)
    return p


def figure(doc, path, width_cm, cap):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.keep_with_next = True
    _no_indent(p)
    p.add_run().add_picture(path, width=Cm(width_cm))
    caption(doc, cap, above=False)


def _cell_border(cell, edge, sz):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        _insert_in_order(tcPr, borders,
                         ["w:shd", "w:noWrap", "w:tcMar", "w:textDirection",
                          "w:tcFitText", "w:vAlign", "w:hideMark"])
    el = OxmlElement(f"w:{edge}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), "000000")
    borders.append(el)


def table(doc, header, rows, widths_cm, cap, aligns=None, font_size=Pt(9)):
    caption(doc, cap, above=True)
    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tblPr = t._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge, sz in (("top", 8), ("bottom", 8)):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    for edge in ("left", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    _insert_in_order(tblPr, borders,
                     ["w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook",
                      "w:tblCaption", "w:tblDescription"])

    if aligns is None:
        aligns = ["center"] + ["right"] * (len(header) - 1)

    hdr = t.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))
    trPr.append(OxmlElement("w:tblHeader"))
    for i, text in enumerate(header):
        cell = hdr.cells[i]
        cell.width = Cm(widths_cm[i])
        _cell_border(cell, "bottom", 4)
        p = cell.paragraphs[0]
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        _no_indent(p)
        parts = str(text).split("\n")
        for k, part in enumerate(parts):
            r = p.add_run(part)
            _set_run_font(r, cn=BODY_CN, size=font_size)
            if k < len(parts) - 1:
                r.add_break()

    for row in rows:
        cells = t.add_row().cells
        trPr = t.rows[-1]._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        for i, v in enumerate(row):
            cell = cells[i]
            cell.width = Cm(widths_cm[i])
            p = cell.paragraphs[0]
            al = aligns[i]
            p.paragraph_format.alignment = {"center": WD_ALIGN_PARAGRAPH.CENTER,
                                            "right": WD_ALIGN_PARAGRAPH.RIGHT,
                                            "left": WD_ALIGN_PARAGRAPH.LEFT}[al]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            _no_indent(p)
            r = p.add_run(str(v))
            _set_run_font(r, cn=BODY_CN, size=font_size)


LETTERS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
              "αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩℓ")


def _tokenize(markup):
    out = []
    i = 0
    n = len(markup)
    while i < n:
        if markup.startswith("\\rm{", i):
            j = markup.index("}", i)
            out.append((markup[i + 4:j], "rm"))
            i = j + 1
        elif markup.startswith("_{", i) or markup.startswith("^{", i):
            j = markup.index("}", i)
            style = "sub" if markup[i] == "_" else "sup"
            for ch in markup[i + 2:j]:
                s = style if ch in LETTERS else style + "_n"
                out.append((ch, s))
            i = j + 1
        else:
            ch = markup[i]
            out.append((ch, "i" if ch in LETTERS else "n"))
            i += 1
    return out


def formula_mk(doc, markup, number=None):
    """带 `_{}`/`^{}`/`\\rm{}` 标记的公式：居中，编号右对齐。"""
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(3)
    _no_indent(p)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(7.6), WD_TAB_ALIGNMENT.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(15.5), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run("\t")
    for text, style in _tokenize(markup):
        r = p.add_run(text)
        if style in ("i", "sub", "sup"):
            _set_run_font(r, en=EN, size=BODY_SIZE, italic=True)
            if style == "sub":
                r.font.subscript = True
            elif style == "sup":
                r.font.superscript = True
        elif style in ("sub_n", "sup_n"):
            _set_run_font(r, en=EN, size=BODY_SIZE)
            if style == "sub_n":
                r.font.subscript = True
            else:
                r.font.superscript = True
        else:
            _set_run_font(r, en=EN, size=BODY_SIZE)
    if number:
        p.add_run("\t")
        r = p.add_run(number)
        _set_run_font(r)
    return p


def add_toc(doc, levels="1-2"):
    p = doc.add_paragraph()
    _no_indent(p)
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f'TOC \\o "{levels}" \\h \\z \\u'
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    tmp = OxmlElement("w:t")
    tmp.text = "在此处右键选择“更新域”即可生成目录。"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    for el in (fld_begin, instr, fld_sep, tmp, fld_end):
        run._r.append(el)


def page_field(paragraph):
    run = paragraph.add_run()
    b = OxmlElement("w:fldChar")
    b.set(qn("w:fldCharType"), "begin")
    i = OxmlElement("w:instrText")
    i.set(qn("xml:space"), "preserve")
    i.text = "PAGE"
    e = OxmlElement("w:fldChar")
    e.set(qn("w:fldCharType"), "end")
    for el in (b, i, e):
        run._r.append(el)
    _set_run_font(run, size=Pt(10.5))


def restart_numbering(section, start=1):
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        _insert_in_order(sectPr, pgNumType,
                         ["w:cols", "w:formProt", "w:vAlign", "w:noEndnote",
                          "w:titlePg", "w:textDirection", "w:bidi", "w:rtlGutter",
                          "w:docGrid", "w:printerSettings"])
    pgNumType.set(qn("w:start"), str(start))


def enable_update_fields(doc):
    settings = doc.settings.element
    el = OxmlElement("w:updateFields")
    el.set(qn("w:val"), "true")
    _insert_in_order(settings, el,
                     ["w:hdrShapeDefaults", "w:footnotePr", "w:endnotePr", "w:compat",
                      "w:docVars", "w:rsids", "m:mathPr", "w:attachedSchema",
                      "w:themeFontLang", "w:clrSchemeMapping", "w:doNotIncludeSubdocsInStats",
                      "w:doNotAutoCompressPictures", "w:forceUpgrade", "w:captions",
                      "w:readModeInkLockDown", "w:smartTagType", "w:schemaLibrary",
                      "w:shapeDefaults", "w:doNotEmbedSmartTags", "w:decimalSymbol",
                      "w:listSeparator"])
