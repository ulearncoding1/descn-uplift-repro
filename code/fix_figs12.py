# -*- coding: utf-8 -*-
"""重绘图 1（AUUC）与图 2（ε_ATT）：横向分组条形图。

原图为纵向分组柱状图，横轴 8 个模型名挤在一起互相覆盖，
纵轴标签里还混进了 mathtext 残片，纵轴截断到 0.024 导致低值柱子被裁掉。
这里改成横向条形：模型名放在纵轴，数值从 0 起，标签贴在条端，不会互相压住。
"""
import os

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "report", "figs")

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DengXian"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["savefig.dpi"] = 300
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.alpha"] = 0.28
plt.rcParams["grid.linestyle"] = "--"
plt.rcParams["grid.linewidth"] = 0.6
plt.rcParams["axes.edgecolor"] = "#333333"
plt.rcParams["axes.linewidth"] = 0.8

PAPER = {
    "DESCN": (0.033976, 0.003894),
    "X_network": (0.032444, 0.004832),
    "TARNet": (0.030861, 0.010581),
    "ES_TARNet": (0.033958, 0.016532),
    "CFR_mmD": (0.032439, 0.025792),
    "CFR_Wass": (0.026086, 0.026643),
    "ES_CFR_mmD": (0.033127, 0.020667),
    "ES_CFR_Wass": (0.026419, 0.021172),
}
NICE = {
    "X_network": "X-network", "TARNet": "TARNet", "ES_TARNet": "ES-TARNet",
    "CFR_mmD": "CFR-mmD", "CFR_Wass": "CFR-Wass", "ES_CFR_mmD": "ES-CFR-mmD",
    "DESCN": "DESCN", "ES_CFR_Wass": "ES-CFR-Wass",
}
C_MINE = "#2E5C8A"
C_PAPER = "#C0504D"

d = pd.read_csv(os.path.join(ROOT, "results", "lzd_real", "eval_result.txt"))
d["name"] = d.model.str.replace("REPRO_", "", regex=False)
MINE = {r["name"]: r for _, r in d.iterrows()}

# 按论文值从高到低排序，读者一眼看到“谁高谁低”
ORDER = sorted(PAPER, key=lambda k: -PAPER[k][0])
LABELS = [NICE[k] for k in ORDER]


def draw(key_mine, key_paper, key_se, xlabel, title, fname, fmt="{:.4f}"):
    n = len(ORDER)
    y = np.arange(n)
    mine = np.array([MINE[k][key_mine] for k in ORDER], dtype=float)
    se = np.array([MINE[k][key_se] for k in ORDER], dtype=float)
    paper = np.array([PAPER[k][key_paper] for k in ORDER], dtype=float)

    fig, ax = plt.subplots(figsize=(7.1, 4.15))
    h = 0.36
    ax.barh(y + h / 2, mine, height=h, color=C_MINE, xerr=se,
            error_kw=dict(ecolor="#333333", lw=0.9, capsize=2.4), zorder=3)
    ax.barh(y - h / 2, paper, height=h, color=C_PAPER, zorder=3)

    for yi, v, s in zip(y + h / 2, mine, se):
        ax.text(v + s + 0.0004, yi, fmt.format(v), va="center", ha="left",
                fontsize=8, color=C_MINE)
    for yi, v in zip(y - h / 2, paper):
        ax.text(v + 0.0004, yi, fmt.format(v), va="center", ha="left",
                fontsize=8, color=C_PAPER)

    ax.set_yticks(y)
    ax.set_yticklabels(LABELS, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, max(mine.max() + se.max(), paper.max()) * 1.20)
    ax.set_ylim(n - 0.45, -0.55)
    ax.set_xlabel(xlabel, fontsize=9, labelpad=6)
    ax.tick_params(axis="x", labelsize=9)
    ax.set_title(title, fontsize=11, pad=10)
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[Patch(color=C_MINE, label="本次复现（5 次重复，误差棒为 1 个标准误）"),
                       Patch(color=C_PAPER, label="论文报告值")],
              loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=2,
              fontsize=8, frameon=False, handlelength=1.2, columnspacing=1.4,
              borderaxespad=0.0)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, fname))
    plt.close(fig)
    print("saved", fname)


draw("auuc_last", 0, "auuc_last_se",
     "AUUC（以随机投放为基线，越大越好）",
     "复现 AUUC 与论文报告值：全部低于论文，差距集中在 0.002～0.004",
     "fig1_auuc.png")

draw("eatt_last", 1, "eatt_last_se",
     "ATT 相对误差 ε_ATT（越小越好）",
     "复现 ε_ATT 与论文报告值：DESCN 与 X-network 处于最低一档",
     "fig2_eatt.png")
