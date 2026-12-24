# -*- coding: utf-8 -*-
"""统一评测：把任意预测目录下的 npz 汇总成一张表（AUUC / E_att）。

两张口径都报：
  last —— 固定取第 5 个 epoch 的输出（无选择性偏差，本报告主表用这个）
  best —— 取 5 个 epoch 里 AUUC 最高的那个（官方 eval4real_data.py 的口径，
          会让结果偏乐观；只因要对齐论文表 2 才需要）

用法: python eval_all.py --test <test.npz> --pred_dir <目录> [--out <csv>]
"""
import argparse
import glob
import os

import numpy as np
import pandas as pd
from sklift.metrics import qini_auc_score


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", required=True)
    ap.add_argument("--pred_dir", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    d = np.load(args.test, allow_pickle=True)
    y_all, t_all = d["yf"], d["t"]
    n_exp = y_all.shape[1]

    atts = []
    for i in range(n_exp):
        y, t = y_all[:, i], t_all[:, i] > 0.5
        atts.append(y[t].mean() - y[~t].mean())
    att = np.mean(atts)

    rows = []
    for f in sorted(glob.glob(os.path.join(args.pred_dir, "*_test_result.test.npz"))):
        model = os.path.basename(f).replace("_test_result.test.npz", "")
        p_tau = np.load(f, allow_pickle=True)["p_tau"]
        if p_tau.ndim != 3:
            continue
        # 兼容 (n, n_exp, n_out) 与 (n, n_out, n_exp) 两种存法
        if p_tau.shape[1] != n_exp and p_tau.shape[2] == n_exp:
            p_tau = np.transpose(p_tau, (0, 2, 1))
        if p_tau.shape[1] != n_exp:
            print("[skip] {} shape={}".format(model, p_tau.shape))
            continue
        n_out = p_tau.shape[2]

        auuc_last, eatt_last, auuc_best, eatt_best = [], [], [], []
        for i in range(n_exp):
            y, t = y_all[:, i], t_all[:, i] > 0.5
            best = -9
            for k in range(n_out):
                tau = p_tau[:, i, k]
                a = qini_auc_score(y, tau, t)
                ea = abs(tau[t].mean() - atts[i])
                if a > best:
                    best, ea_b = a, ea
                if k == n_out - 1:
                    auuc_last.append(a)
                    eatt_last.append(ea)
            auuc_best.append(best)
            eatt_best.append(ea_b)

        def ms(v):
            v = np.array(v, dtype=float)
            return v.mean(), v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else 0.0

        m1, s1 = ms(auuc_last)
        m2, s2 = ms(eatt_last)
        m3, s3 = ms(auuc_best)
        rows.append({"model": model, "auuc_last": m1, "auuc_last_se": s1,
                     "eatt_last": m2, "eatt_last_se": s2,
                     "auuc_best": m3, "auuc_best_se": s3})

    df = pd.DataFrame(rows).sort_values("auuc_last", ascending=False)
    txt = df.to_string(index=False, float_format=lambda x: "{:.4f}".format(x))
    print(txt)
    if args.out:
        df.to_csv(args.out, index=False, encoding="utf-8-sig")
        print("saved:", args.out)


if __name__ == "__main__":
    main()
