# -*- coding: utf-8 -*-
"""实验二（应用层改进）：成本敏感投放决策评估 CAUT。

背景：论文只用 AUUC 评价"排序好不好"，但真实发券要付成本，真正要回答的是
"这一批人该不该投"。给定单位投放成本 c 与单次转化价值 v，若 τ̂_i > c/v 就投，
期望净收益为正。这要求 τ̂ 是**校准过的概率差**，而不只是排序分数——
排序指标（AUUC/Qini）对 τ̂ 的单调变换不敏感，因此看不出校准误差。

评测在随机化测试集上做（t 独立于 x），于是
    E[μ1 | S] = Σ_{i∈S} t_i·y_i / Σ_{i∈S} t_i
是 E[y|do(t=1), x∈S] 的无偏估计，据此可直接算选中人群的真实期望收益。

用法:
    python cost_eval.py --test <test.npz> --pred_dir <结果目录> --out <输出csv>
"""
import argparse
import glob
import os

import numpy as np
import pandas as pd


def load_pred(path):
    d = np.load(path, allow_pickle=True)
    return d["p_tau"]          # (n, n_exp, n_output)


def profit_per_user(y, t, idx, cost_ratio):
    """选中人群 S 的期望净收益（价值归一化为 1）。"""
    if len(idx) == 0:
        return 0.0
    tt = t[idx] > 0.5
    if tt.sum() == 0:
        return 0.0
    p1 = y[idx][tt].mean()     # E[μ1 | S] 的无偏估计
    return p1 - cost_ratio


def qini_curve(y, t, score, n_bins=100):
    """标准化 Qini 曲线，用于和论文口径对齐。"""
    order = np.argsort(-score)
    y, t = y[order], t[order]
    n = len(y)
    edges = np.linspace(0, n, n_bins + 1).astype(int)
    xs, ys = [0.0], [0.0]
    for e in edges[1:]:
        yy, tt = y[:e], t[:e] > 0.5
        n1, n0 = tt.sum(), (1 - tt).sum()
        if n1 == 0 or n0 == 0:
            continue
        gains = yy[tt].sum() / n1 - yy[~tt].sum() / n0
        xs.append(e / n)
        ys.append(gains * e / n)      # 累计增量
    xs, ys = np.array(xs), np.array(ys)
    xs = np.append(xs, 1.0)
    ys = np.append(ys, ys[-1])
    return xs, ys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", required=True)
    ap.add_argument("--pred_dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cost_ratios", default="0.01,0.02,0.05")
    ap.add_argument("--coverages", default="0.1,0.2,0.3,0.5")
    args = ap.parse_args()

    d = np.load(args.test, allow_pickle=True)
    y_all, t_all = d["yf"], d["t"]

    cost_ratios = [float(x) for x in args.cost_ratios.split(",")]
    coverages = [float(x) for x in args.coverages.split(",")]

    rows = []
    files = sorted(glob.glob(os.path.join(args.pred_dir, "*_test_result.test.npz")))
    for f in files:
        model = os.path.basename(f).replace("_test_result.test.npz", "")
        p_tau = load_pred(f)
        n_exp, n_out = p_tau.shape[1], p_tau.shape[2]
        for i_exp in range(n_exp):
            y = y_all[:, i_exp]
            t = t_all[:, i_exp]
            tau = p_tau[:, i_exp, n_out - 1]     # 最后一个 epoch 的输出，不使用 epoch 选择

            # 基线：不投 / 全投
            base_none = 0.0
            base_all = profit_per_user(y, t, np.arange(len(y)), 0.0)

            for cr in cost_ratios:
                thr = cr
                idx_thr = np.where(tau > thr)[0]

                row = {
                    "model": model, "exp": i_exp, "cost_ratio": cr,
                    "n_selected_thr": len(idx_thr),
                    "coverage_thr": len(idx_thr) / len(y),
                    "profit_thr": profit_per_user(y, t, idx_thr, cr),
                    "profit_none": base_none,
                    "profit_all": base_all - cr,
                }
                # 全投但不做定向（用于对比"随便投"）
                row["mu1_all"] = base_all

                # 排序口径：按 tau 排序取前 q 比例（不考虑校准）
                order = np.argsort(-tau)
                for q in coverages:
                    k = max(1, int(q * len(y)))
                    row[f"profit_top{int(q*100)}"] = profit_per_user(y, t, order[:k], cr)

                xs, ys_ = qini_curve(y, t, tau)
                row["qini_auc"] = np.trapezoid(ys_, xs) if hasattr(np, "trapezoid") else np.trapz(ys_, xs)
                rows.append(row)

    df = pd.DataFrame(rows)
    df.to_csv(args.out, index=False, encoding="utf-8-sig")

    # 汇总：均值 ± 标准误（跨 5 次重复实验）
    grp = df.groupby(["model", "cost_ratio"])
    summary = grp.agg(
        coverage=("coverage_thr", "mean"),
        profit_thr=("profit_thr", "mean"),
        profit_thr_se=("profit_thr", lambda s: s.std(ddof=1) / np.sqrt(len(s))),
        profit_all=("profit_all", "mean"),
        profit_top20=("profit_top20", "mean"),
        qini=("qini_auc", "mean"),
    ).reset_index()
    summary.to_csv(args.out.replace(".csv", "_summary.csv"), index=False, encoding="utf-8-sig")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
