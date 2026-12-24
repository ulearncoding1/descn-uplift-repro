# -*- coding: utf-8 -*-
"""压缩目录行距，让两级目录压在一页内。

WPS 更新目录域时会自己新建 toc 1 / toc 2 样式（沿用 Normal 的 1.5 倍行距），
所以这里在域更新完成后，逐段把目录条目的段落格式改紧凑，避免出现只排了
五行条目的第二页目录。
"""
import os

from docx import Document
from docx.shared import Cm, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "report", "DESCN_阅读复现与改进_课程报告.docx")

doc = Document(DOC)
n = 0
for p in doc.paragraphs:
    name = p.style.name.strip().lower()
    if name not in ("toc 1", "toc 2"):
        continue
    pf = p.paragraph_format
    pf.line_spacing = 1.0
    pf.space_before = Pt(0)
    pf.space_after = Pt(1.5)
    pf.left_indent = Cm(0 if name == "toc 1" else 0.74)
    for r in p.runs:
        r.font.size = Pt(10.5)
    n += 1
doc.save(DOC)
print("toc paragraphs:", n)
