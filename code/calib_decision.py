# -*- coding: utf-8 -*-
"""A2：分层校准 + 成本敏感决策（本报告的主改进）。

要解决的问题
------------
论文（以及绝大多数 uplift 工作）只用 AUUC 评价"排序好不好"。但真正落地要回答
"这一批人该不该投"：给定单次投放成本 c 与单次转化价值 v，只有当 τ̂_i > c/v 时才划算。
这个规则对 τ̂ 的**绝对水平**敏感，而 AUUC 对单调变换完全不敏感——也就是说，
最常用的评价指标恰好看不见最关键的误差（校准误差）。

做法（三步，全部不需要重训）
---------------------------
1. 把随机化测试集按固定种子对半分：calib（拟合校准与选阈值）/ eval（报告收益）。
2. 校准：在 calib 上按 τ̂ 分 K 箱，统计每箱的观测增量
        uplift_b = mean(y | t=1, b) - mean(y | t=0, b)
   再对 (τ̂ 箱中位数 → uplift_b) 做保序回归（isotonic），得到单调映射 g。
   用 g 把 eval 上的 τ̂ 校准成与真实增量同量纲的 τ̃。
3. 在 calib 上按利润最大化选阈值 τ*，搬到 eval 上度量收益：
        profit(S) = mean(y | t=1, S) - c/v
   价值归一化为 1，因此 profit 就是"每个被投放用户的净收益（以转化为单位）"。

对照：全投、不投、按 τ̂ 排序取前 q 比例、未校准的阈值规则。

用法
----
python calib_decision.py --test <test.npz> --pred_dir <目录> --out <csv>
"""
import argparse
import glob
import os

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression


def profit(y, t, mask, cv):
    """mask 为选中集合；返回每用户净增量收益（价值归一化）。

    净增量 = 被投放者里的转化率 − 同批人若不投放时的转化率 − 单次投放成本 c/v。
    测试集是随机化的，所以同一批人里控制组的转化率就是"不投放"的无偏参照。
    空集合记为 0（"放弃投放"这个选项的价值）。
    """
    n = mask.sum()
    if n == 0:
        return 0.0, 0.0
    tt = t[mask] > 0.5
    if tt.sum() < 5 or (~tt).sum() < 5:
        return np.nan, n / len(y)
    uplift = y[mask][tt].mean() - y[mask][~tt].mean()
    return float(uplift - cv), n / len(y)


def fit_calibrator(tau, y, t, cv, n_bins=10):
    """在 calib 上拟合 (τ̂ → 观测增量) 的保序映射。"""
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
        up = y[idx][tt].mean() - y[idx][~tt].mean()   # 该箱的观测增量
        xs.append(np.median(tau[idx]))
        ys.append(up)
        ws.append(len(idx))
    if len(xs) < 3:
        return None
    iso = IsotonicRegression(increasing=True, out_of_bounds="clip")
    iso.fit(np.array(xs), np.array(ys), sample_weight=np.array(ws))
    return iso


def best_threshold_profit(tau, y, t, cv, grid=None):
    """在 calib 上按利润最大化选阈值；允许选"谁都不投"（收益 0）。"""
    if grid is None:
        grid = np.quantile(tau, np.linspace(0.001, 0.999, 199))
    best_t, best_p = np.inf, 0.0     # 默认放弃投放
    for th in grid:
        m = tau > th
        if m.sum() < 200:
            continue
        p, _ = profit(y, t, m, cv)
        if np.isnan(p):
            continue
        if p > best_p:
            best_p, best_t = p, th
    return best_t, best_p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", required=True)
    ap.add_argument("--pred_dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cost_ratios", default="0.01,0.02,0.03,0.035")
    ap.add_argument("--calib_frac", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--n_bins", type=int, default=10)
    args = ap.parse_args()

    d = np.load(args.test, allow_pickle=True)
    y_all, t_all = d["yf"], d["t"]
    n_exp = y_all.shape[1]
    n = y_all.shape[0]

    rng = np.random.RandomState(args.seed)
    perm = rng.permutation(n)
    n_cal = int(args.calib_frac * n)
    cal_idx, eva_idx = perm[:n_cal], perm[n_cal:]

    cvs = [float(x) for x in args.cost_ratios.split(",")]
    rows = []

    for f in sorted(glob.glob(os.path.join(args.pred_dir, "*_test_result.test.npz"))):
        model = os.path.basename(f).replace("_test_result.test.npz", "")
        p_tau = np.load(f, allow_pickle=True)["p_tau"]
        if p_tau.ndim != 3:
            continue
        if p_tau.shape[1] != n_exp and p_tau.shape[2] == n_exp:
            p_tau = np.transpose(p_tau, (0, 2, 1))
        if p_tau.shape[1] != n_exp:
            continue

        for i_exp in range(n_exp):
            y, t = y_all[:, i_exp], t_all[:, i_exp]
            tau = p_tau[:, i_exp, p_tau.shape[2] - 1]

            tau_c, y_c, t_c = tau[cal_idx], y[cal_idx], t[cal_idx]
            tau_e, y_e, t_e = tau[eva_idx], y[eva_idx], t[eva_idx]

            for cv in cvs:
                base_all, _ = profit(y_e, t_e, np.ones(len(y_e), bool), cv)

                # (a) 未校准的阈值规则：阈值直接用 c/v
                p_raw, cov_raw = profit(y_e, t_e, tau_e > cv, cv)

                # (b) 校准后再用同一阈值 c/v
                iso = fit_calibrator(tau_c, y_c, t_c, cv, n_bins=args.n_bins)
                if iso is not None:
                    tau_e_cal = iso.predict(tau_e)
                    p_cal, cov_cal = profit(y_e, t_e, tau_e_cal > cv, cv)
                else:
                    tau_e_cal, p_cal, cov_cal = None, np.nan, np.nan

                # (c) 在 calib 上选阈值（校准前后各一套），搬到 eval
                th_raw, _ = best_threshold_profit(tau_c, y_c, t_c, cv)
                p_sel_raw, cov_sel_raw = profit(y_e, t_e, tau_e > th_raw, cv)
                if tau_e_cal is not None:
                    th_cal, _ = best_threshold_profit(iso.predict(tau_c), y_c, t_c, cv)
                    p_sel_cal, cov_sel_cal = profit(y_e, t_e, tau_e_cal > th_cal, cv)
                else:
                    p_sel_cal, cov_sel_cal = np.nan, np.nan

                # (d) 排序口径：取前 10%（不看校准）
                k = max(1, int(0.10 * len(y_e)))
                top = np.argsort(-tau_e)[:k]
                p_top10, _ = profit(y_e, t_e, np.isin(np.arange(len(y_e)), top), cv)

                rows.append({
                    "model": model, "exp": i_exp, "cost_ratio": cv,
                    "profit_treat_all": base_all,
                    "profit_thr_raw": p_raw, "cov_thr_raw": cov_raw,
                    "profit_thr_cal": p_cal, "cov_thr_cal": cov_cal,
                    "profit_sel_raw": p_sel_raw, "cov_sel_raw": cov_sel_raw,
                    "profit_sel_cal": p_sel_cal, "cov_sel_cal": cov_sel_cal,
                    "profit_top10": p_top10,
                })

    df = pd.DataFrame(rows)
    df.to_csv(args.out, index=False, encoding="utf-8-sig")

    def agg(col):
        return df.groupby(["model", "cost_ratio"])[col].agg(["mean", "std", "count"])

    g = df.groupby(["model", "cost_ratio"])
    summ = pd.DataFrame({
        "profit_all": g["profit_treat_all"].mean(),
        "thr_raw": g["profit_thr_raw"].mean(),
        "sel_raw": g["profit_sel_raw"].mean(),
        "sel_cal": g["profit_sel_cal"].mean(),
        "cov_raw": g["cov_thr_raw"].mean(),
        "cov_cal": g["cov_thr_cal"].mean(),
        "top10": g["profit_top10"].mean(),
        "gain_cal_vs_raw": g["profit_thr_cal"].mean() - g["profit_thr_raw"].mean(),
    }).reset_index()
    print(summ.to_string(index=False, float_format=lambda x: "{:.4f}".format(x)))
    out2 = args.out.replace(".csv", "_summary.csv")
    summ.to_csv(out2, index=False, encoding="utf-8-sig")
    print("saved:", args.out, "and", out2)


if __name__ == "__main__":
    main()
