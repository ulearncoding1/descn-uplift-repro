# -*- coding: utf-8 -*-
"""生成报告用的静态图（matplotlib 原生图，300 dpi PNG，无动画）。

图 1  复现 AUUC 与论文报告值对比
图 2  复现 ε_ATT 与论文报告值对比
图 3  最后一个 epoch vs best-of-5：同一份结果两种读法
图 4  校准曲线（τ 分箱观测增量 + 保序映射）
图 5  不同成本下的覆盖率：原生阈值 vs 校准后
图 6  不同成本下的每用户净增量：原生 vs 校准
图 7  提升曲线（累计净增量 vs 目标比例）
图 8  PS-ESC 三种加权写法的负结果
"""
import os
import re
import glob

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "report", "figs")
os.makedirs(OUT, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DengXian"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 300
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.alpha"] = 0.28
plt.rcParams["grid.linestyle"] = "--"
plt.rcParams["grid.linewidth"] = 0.6
plt.rcParams["axes.edgecolor"] = "#333333"
plt.rcParams["axes.linewidth"] = 0.8
plt.rcParams["xtick.direction"] = "out"
plt.rcParams["ytick.direction"] = "out"

PCT0 = FuncFormatter(lambda v, p: f"{v*100:.0f}%")
PCT1 = FuncFormatter(lambda v, p: f"{v*100:.1f}%")
PCT2 = FuncFormatter(lambda v, p: f"{v*100:.2f}%")

C_MINE = "#2E5C8A"
C_PAPER = "#C0504D"
C_CAL = "#2E7D32"
C_RAW = "#B26A00"

PAPER = {
    "X_network": (0.032444, 0.004832),
    "TARNet": (0.030861, 0.010581),
    "ES_TARNet": (0.033958, 0.016532),
    "CFR_mmD": (0.032439, 0.025792),
    "CFR_Wass": (0.026086, 0.026643),
    "ES_CFR_mmD": (0.033127, 0.020667),
    "DESCN": (0.033976, 0.003894),
    "ES_CFR_Wass": (0.026419, 0.021172),
}
NICE = {
    "X_network": "X-network", "TARNet": "TARNet", "ES_TARNet": "ES-TARNet",
    "CFR_mmD": "CFR-mmD", "CFR_Wass": "CFR-Wass", "ES_CFR_mmD": "ES-CFR-mmD",
    "DESCN": "DESCN", "ES_CFR_Wass": "ES-CFR-Wass",
}
COLORS = {"DESCN": "#2E5C8A", "X_network": "#C0504D", "CFR_mmD": "#2E7D32",
          "ES_CFR_mmD": "#7B4FA0", "CFR_Wass": "#B26A00", "ES_TARNet": "#00838F",
          "ES_CFR_Wass": "#00897B",
          "TARNet": "#5D4037"}


def load_repro():
    d = pd.read_csv(os.path.join(ROOT, "results", "lzd_real", "eval_result.txt"))
    d["model"] = d.model.str.replace("REPRO_", "", regex=False)
    return pd.DataFrame({"model": d.model, "auuc": d.auuc_last, "auuc_se": d.auuc_last_se,
                         "eatt": d.eatt_last, "eatt_se": d.eatt_last_se})


def fig_bar_compare(df, col, col_se, paper_idx, ylabel, title, fname, ylim, axis_note):
    order = [m for m in PAPER if m in set(df.model)]
    order = sorted(order, key=lambda m: -PAPER[m][paper_idx])
    mine = df.set_index("model").reindex(order)
    x = np.arange(len(order))
    w = 0.36
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    ax.bar(x - w / 2, mine[col], w, yerr=mine[col_se], capsize=3, color=C_MINE,
           edgecolor="white", linewidth=0.6, label="本次复现（5 次重复，误差棒为 1 个标准差）",
           error_kw={"elinewidth": 0.9, "ecolor": "#333333"})
    ax.bar(x + w / 2, [PAPER[m][paper_idx] for m in order], w, color=C_PAPER,
           edgecolor="white", linewidth=0.6, label="论文报告值")
    for i, m in enumerate(order):
        v, e = mine[col].iloc[i], mine[col_se].iloc[i]
        ax.text(i - w / 2, v + e + (ylim[1] - ylim[0]) * 0.015, f"{v:.4f}",
                ha="center", va="bottom", fontsize=7.6, color="#1A3350")
        ax.text(i + w / 2, PAPER[m][paper_idx] + (ylim[1] - ylim[0]) * 0.015, f"{PAPER[m][paper_idx]:.4f}",
                ha="center", va="bottom", fontsize=7.6, color="#7A2E2B")
    ax.set_xticks(x)
    ax.set_xticklabels([NICE[m] for m in order], fontsize=9)
    ax.set_ylabel(ylabel + axis_note, fontsize=9.5)
    ax.set_title(title, fontsize=10.5, pad=12)
    ax.set_ylim(*ylim)
    ax.legend(fontsize=8.2, frameon=False, loc="upper left", ncol=1)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(os.path.join(OUT, fname))
    plt.close(fig)


def fig_epoch(df_ens):
    d = df_ens.copy()
    d["name"] = d.model.str.replace("REPRO_", "", regex=False).map(lambda m: NICE.get(m, m))
    d = d.sort_values("auuc_best")
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(7.2, 3.7))
    for _, r in d.iterrows():
        i = list(d.index).index(_)
    for i, (_, r) in enumerate(d.iterrows()):
        ax.plot([r.auuc_last, r.auuc_best], [i, i], color="#AAAAAA", lw=1.6, zorder=1)
    ax.scatter(d.auuc_last, y, s=48, color=C_RAW, zorder=3, label="最后一个 epoch 的结果")
    ax.scatter(d.auuc_best, y, s=48, color=C_MINE, zorder=3, label="best-of-5（官方评测脚本的选法）")
    for i, (_, r) in enumerate(d.iterrows()):
        gap = (r.auuc_best - r.auuc_last) / r.auuc_last
        ax.text(max(r.auuc_last, r.auuc_best) + 0.0012, i, f"{gap:+.0%}",
                va="center", fontsize=8.2, color="#555555")
    ax.set_yticks(y)
    ax.set_yticklabels(d.name, fontsize=9)
    ax.set_xlim(right=d.auuc_best.max() + 0.008)
    ax.set_xlabel("AUUC", fontsize=9.5)
    ax.set_title("同一份训练结果的两种读法：挑完 epoch，最好与最差能差 83%", fontsize=10.5, pad=12)
    ax.legend(fontsize=8.2, frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(os.path.join(OUT, "fig3_epoch_bias.png"))
    plt.close(fig)


def load_test():
    d = np.load(os.path.join(ROOT, "data", "processed", "real_bin_set_full.5.test.npz"), allow_pickle=True)
    return d["yf"].astype(np.float32), d["t"].astype(np.float32)


def load_tau(model):
    f = os.path.join(ROOT, "results", "lzd_real", f"REPRO_{model}_test_result.test.npz")
    if not os.path.exists(f):
        return None
    p = np.load(f, allow_pickle=True)["p_tau"]
    if p.ndim == 3:
        if p.shape[1] != 5 and p.shape[2] == 5:
            p = np.transpose(p, (0, 2, 1))
        return p[:, :, p.shape[2] - 1]
    return None


def fit_calibrator(tau, y, t, n_bins=10):
    from sklearn.isotonic import IsotonicRegression
    order = np.argsort(tau)
    edges = np.linspace(0, len(tau), n_bins + 1).astype(int)
    xs, ys, ws = [], [], []
    for b in range(n_bins):
        idx = order[edges[b]:edges[b + 1]]
        if len(idx) < 200:
            continue
        tt = t[idx] > 0.5
        if tt.sum() < 20 or (~tt).sum() < 20:
            continue
        xs.append(np.median(tau[idx]))
        ys.append(y[idx][tt].mean() - y[idx][~tt].mean())
        ws.append(len(idx))
    iso = IsotonicRegression(increasing=True, out_of_bounds="clip")
    iso.fit(np.array(xs), np.array(ys), sample_weight=np.array(ws))
    return iso, np.array(xs), np.array(ys)


def fig_calib_curve(yf, tf):
    models = ["DESCN", "ES_CFR_mmD"]
    y, t = yf[:, 0], tf[:, 0]
    rng = np.random.RandomState(7)
    perm = rng.permutation(len(y))
    cal = perm[: len(y) // 2]
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.7))
    for ax, m in zip(axes, models):
        tau = load_tau(m)[:, 0]
        iso, xs, ys = fit_calibrator(tau[cal], y[cal], t[cal])
        ax.scatter(xs, ys, s=44, color=C_RAW, zorder=3, label="该箱观测到的真实增量")
        grid = np.linspace(tau.min(), tau.max(), 500)
        ax.plot(grid, iso.predict(grid), color=C_CAL, lw=1.9, label="保序回归得到的映射 g(τ)")
        ax.plot([tau.min(), tau.max()], [tau.min(), tau.max()], ls=":", color="#666666", lw=1.2,
                label="理想校准 g(τ)=τ")
        ax.axhline(0, color="#999999", lw=0.7)
        ax.set_title(NICE[m], fontsize=10)
        ax.set_xlabel("模型输出的预测增量 τ", fontsize=9.3)
        ax.xaxis.set_major_formatter(PCT1)
        ax.yaxis.set_major_formatter(PCT1)
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("该箱的真实增量（μ1 − μ0）", fontsize=9.3)
    axes[0].legend(fontsize=7.6, frameon=False, loc="upper left")
    fig.suptitle("校准器把预测增量拉回真实量纲：两模型都明显高估（点落在对角线下方）", fontsize=10.2, y=1.03)
    fig.savefig(os.path.join(OUT, "fig4_calib_curve.png"))
    plt.close(fig)


def fig_coverage(dfc):
    g = dfc.groupby(["model", "cost_ratio"]).agg(
        cov_raw=("cov_thr_raw", "mean"), cov_cal=("cov_thr_cal", "mean")).reset_index()
    keep = ["DESCN", "X_network", "ES_CFR_mmD", "CFR_mmD"]
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    for m in keep:
        s = g[g.model == f"REPRO_{m}"].sort_values("cost_ratio")
        c = COLORS[m]
        ax.plot(s.cost_ratio, s.cov_raw, marker="o", ms=4.5, lw=1.4, color=c, ls="--", alpha=0.7,
                label=f"{NICE[m]}｜原生")
        ax.plot(s.cost_ratio, s.cov_cal, marker="s", ms=4.5, lw=1.9, color=c,
                label=f"{NICE[m]}｜校准后")
    ax.set_xticks(sorted(dfc.cost_ratio.unique()))
    ax.set_xlabel("单次投放成本 / 单次转化价值（c/v）", fontsize=9.5)
    ax.set_ylabel("被投放人群占比", fontsize=9.5)
    ax.yaxis.set_major_formatter(PCT0)
    ax.set_ylim(0, 1.05)
    ax.set_title("成本上升时的投放人群规模：虚线（原生）几乎全投，实线（校准后）才有区分度", fontsize=9.8, pad=12)
    ax.legend(fontsize=7.4, frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(os.path.join(OUT, "fig5_coverage.png"))
    plt.close(fig)


def fig_profit(dfc):
    g = dfc.groupby(["model", "cost_ratio"]).agg(
        p_all=("profit_treat_all", "mean"),
        p_raw=("profit_thr_raw", "mean"), s_raw=("profit_thr_raw", lambda s: s.std(ddof=1) / np.sqrt(len(s))),
        p_cal=("profit_thr_cal", "mean"), s_cal=("profit_thr_cal", lambda s: s.std(ddof=1) / np.sqrt(len(s))),
    ).reset_index()
    models = ["DESCN", "X_network", "CFR_mmD", "ES_CFR_mmD", "CFR_Wass", "ES_TARNet", "TARNet", "ES_CFR_Wass"]
    models = [m for m in models if f"REPRO_{m}" in set(g.model)]
    cvs = sorted(g.cost_ratio.unique())
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.9), sharey=True)
    for ax, (col, se, title) in zip(axes, [("p_raw", "s_raw", "（a）原生阈值：直接用 τ > c/v"),
                                           ("p_cal", "s_cal", "（b）校准后再用同一阈值")]):
        for m in models:
            s = g[g.model == f"REPRO_{m}"].set_index("cost_ratio").reindex(cvs)
            ax.errorbar(cvs, s[col], yerr=s[se], marker="o", ms=4.2, lw=1.7,
                        capsize=2.5, elinewidth=0.8, color=COLORS[m], label=NICE[m])
        s_all = g[g.model == f"REPRO_{models[0]}"].set_index("cost_ratio").reindex(cvs)
        ax.plot(cvs, s_all.p_all, ls="--", lw=1.2, color="#777777", label="全投（对照）")
        ax.axhline(0, color="#333333", lw=1.0)
        ax.set_title(title, fontsize=9.8)
        ax.set_xlabel("成本 / 价值比 c/v", fontsize=9.5)
        ax.set_xticks(cvs)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("每用户净增量（以一次转化为单位）", fontsize=9.5)
    axes[0].legend(fontsize=7.2, frameon=False, ncol=2, loc="lower left")
    fig.suptitle("校准的价值：把「越投越亏」变成「低成本档明确为正」", fontsize=10.5, y=1.02)
    fig.savefig(os.path.join(OUT, "fig6_profit.png"))
    plt.close(fig)


def fig_qini(yf, tf):
    models = ["DESCN", "X_network", "CFR_mmD", "ES_CFR_mmD"]
    y, t = yf[:, 0], tf[:, 0]
    n = len(y)
    fracs = np.linspace(0.02, 1.0, 50)
    fig, ax = plt.subplots(figsize=(6.8, 4.1))
    for m in models:
        tau_all = load_tau(m)
        if tau_all is None:
            continue
        order = np.argsort(-tau_all[:, 0])
        ys, ts = y[order], t[order]
        curve = []
        for f in fracs:
            k = max(200, int(f * n))
            yy, tt = ys[:k], ts[:k]
            if (tt > .5).sum() < 5 or (tt <= .5).sum() < 5:
                curve.append(np.nan)
            else:
                curve.append((yy[tt > .5].mean() - yy[tt <= .5].mean()) * f)
        ax.plot(fracs, curve, lw=1.8, color=COLORS[m], label=NICE[m])
    base = y[t > .5].mean() - y[t <= .5].mean()
    ax.plot(fracs, base * fracs, ls="--", color="#888888", lw=1.3, label="随机投放（理论下界）")
    ax.set_xlabel("按预测增量 τ 降序投放的人群比例", fontsize=9.5)
    ax.set_ylabel("累计增量（每个用户）", fontsize=9.5)
    ax.xaxis.set_major_formatter(PCT0)
    ax.yaxis.set_major_formatter(PCT2)
    ax.set_title("提升曲线：前 20% 的人拿到约七成增量，四个模型之间差距不大", fontsize=10.2, pad=12)
    ax.legend(fontsize=8.4, frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(os.path.join(OUT, "fig7_qini.png"))
    plt.close(fig)


def fig_pcesc():
    f = os.path.join(ROOT, "results", "exp_pcesc", "eval_table.csv")
    if not os.path.exists(f):
        return
    d = pd.read_csv(f)
    label = {"PSESC_official": "原版 ESC 损失\n（论文式 4）",
             "PSESC_naive_c05": "v1：全样本\n1/π 加权",
             "PSESC_naive_c20": "v1'：再乘\n类别比 c0/c1",
             "PSESC_snip_c05": "v2：组内 IPW\n（保总权重）"}
    d = d[d.model.isin(label)].copy()
    d["lab"] = d.model.map(label)
    d = d.sort_values("auuc_best")
    x = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(7.0, 3.8))
    colors = [C_CAL if v >= 0 else C_PAPER for v in d.auuc_best]
    bars = ax.bar(x, d.auuc_best, 0.52, yerr=d.auuc_best_se, capsize=3.5, color=colors,
                  edgecolor="white", linewidth=0.6,
                  error_kw={"elinewidth": 0.9, "ecolor": "#333333"})
    for r, v in zip(bars, d.auuc_best):
        ax.text(r.get_x() + r.get_width() / 2, v + (0.0025 if v >= 0 else -0.0025),
                f"{v:+.4f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8.4)
    ax.axhline(0, color="#333333", lw=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels(d.lab, fontsize=8.4)
    ax.set_ylabel("AUUC（best-of-5）", fontsize=9.5)
    ax.set_ylim(-0.036, 0.038)
    ax.set_title("一条走不通的路：给 ESC 损失加倾向加权，AUUC 直接转负", fontsize=10.5, pad=12)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(os.path.join(OUT, "fig8_pcesc.png"))
    plt.close(fig)


if __name__ == "__main__":
    df = load_repro()
    print(df.to_string(index=False))
    fig_bar_compare(df, "auuc", "auuc_se", 0, "AUUC",
                    "复现 AUUC 与论文报告值（Lazada 测试集，5 次重复）",
                    "fig1_auuc.png", (0.024, 0.041), "\\n（纵轴自 0.024 起，非零基线）")
    fig_bar_compare(df, "eatt", "eatt_se", 1, "ε_ATT（越低越好）",
                    "复现 ε_ATT 与论文报告值：误差项的复现比 AUUC 更稳",
                    "fig2_eatt.png", (0, 0.034), "\\n（ATT 估计的相对误差）")

    ens = pd.read_csv(os.path.join(ROOT, "results", "lzd_real", "ensemble_table.csv"))
    fig_epoch(ens)

    yf, tf = load_test()
    fig_calib_curve(yf, tf)

    dfc = pd.read_csv(os.path.join(ROOT, "results", "exp_calib", "calib_decision.csv"))
    fig_coverage(dfc)
    fig_profit(dfc)
    fig_qini(yf, tf)
    fig_pcesc()
    print("figs ->", OUT)
    for f in sorted(glob.glob(os.path.join(OUT, "*.png"))):
        print(" ", os.path.basename(f), round(os.path.getsize(f) / 1024), "KB")
