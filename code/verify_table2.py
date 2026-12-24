# -*- coding: utf-8 -*-
"""核对报告 docx 中复现结果表与 results/lzd_real/eval_result.txt 是否一致。"""
import os
import sys

import pandas as pd
from docx import Document

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOCX = os.path.join(ROOT, "report", "DESCN_阅读复现与改进_课程报告.docx")
EVAL = os.path.join(ROOT, "results", "lzd_real", "eval_result.txt")

NAME2KEY = {
    "DESCN": "REPRO_DESCN",
    "X-network": "REPRO_X_network",
    "TARNet": "REPRO_TARNet",
    "ES-TARNet": "REPRO_ES_TARNet",
    "CFR-mmD": "REPRO_CFR_mmD",
    "ES-CFR-mmD": "REPRO_ES_CFR_mmD",
    "CFR-Wass": "REPRO_CFR_Wass",
    "ES-CFR-Wass": "REPRO_ES_CFR_Wass",
}


def load_eval():
    df = pd.read_csv(EVAL)
    df = df[df["model"].astype(str).str.fullmatch(r"REPRO_[A-Za-z_]+")]
    for c in ("auuc_last", "auuc_last_se", "eatt_last", "eatt_last_se", "auuc_best"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["auuc_last", "auuc_best", "eatt_last"])
    return df.set_index("model")


def find_table(doc):
    for i, t in enumerate(doc.tables):
        head = " ".join(c.text.strip() for c in t.rows[0].cells)
        if "AUUC" in head and ("模型" in head or "Model" in head):
            return i, t
    return None, None


def main():
    doc = Document(DOCX)
    idx, t = find_table(doc)
    if t is None:
        print("未找到结果表")
        return 1
    print(f"命中表格 index={idx}，{len(t.rows)} 行 x {len(t.columns)} 列")
    print("表头: " + " | ".join(c.text.strip() for c in t.rows[0].cells))
    ev = load_eval()
    bad = 0
    for row in t.rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        name = cells[0]
        key = NAME2KEY.get(name)
        if key is None or key not in ev.index:
            print(f"  [跳过] {name}")
            continue
        r = ev.loc[key]
        want = [f"{r.auuc_last:.4f}", f"{r.auuc_best:.4f}", f"{r.eatt_last:.4f}"]
        got = [cells[1], cells[2], cells[4]]
        ok = all(w == g for w, g in zip(want, got))
        flag = "OK " if ok else "差异"
        if not ok:
            bad += 1
        print(f"  [{flag}] {name:<12} doc={got} eval={want}")
    print("结论：" + ("全部一致，无需改动" if bad == 0 else f"{bad} 个模型存在差异"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
