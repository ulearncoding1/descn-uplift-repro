# -*- coding: utf-8 -*-
"""用已有的多 epoch 预测做集成，检验"取平均"是否优于"取最后一个/取最好一个"。

不需要重训：官方代码在训练过程中每个 epoch 都存了一次测试集预测（第 3 维 n_out）。
本脚本把三种聚合方式放在一起比：
  last  —— 固定取最后一个 epoch
  best  —— 5 个 epoch 里挑 AUUC 最高的（官方 eval4real_data.py 口径，带选择偏差）
  mean  —— 5 个 epoch 的 τ̂ 取平均（集成，不用挑，无选择偏差）
"""
import argparse
import glob
import os

import numpy as np
import pandas as pd
from sklift.metrics import qini_auc_score


def ms(v):
    v = np.asarray(v, dtype=float)
    return v.mean(), (v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else 0.0)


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

    rows = []
    for f in sorted(glob.glob(os.path.join(args.pred_dir, "*_test_result.test.npz"))):
        model = os.path.basename(f).replace("_test_result.test.npz", "")
        p = np.load(f, allow_pickle=True)["p_tau"]
        if p.ndim != 3:
            continue
        if p.shape[1] != n_exp and p.shape[2] == n_exp:
            p = np.transpose(p, (0, 2, 1))
        if p.shape[1] != n_exp:
            continue

        last, best, mean_, eatt_mean = [], [], [], []
        for i in range(n_exp):
            y, t = y_all[:, i], t_all[:, i] > 0.5
            aucs = [qini_auc_score(y, p[:, i, k], t) for k in range(p.shape[2])]
            last.append(aucs[-1])
            best.append(max(aucs))
            tau_mean = p[:, i, :].mean(axis=1)
            mean_.append(qini_auc_score(y, tau_mean, t))
            eatt_mean.append(abs(tau_mean[t].mean() - atts[i]))

        r = {"model": model}
        for tag, v in [("last", last), ("best", best), ("mean", mean_)]:
            m, s = ms(v)
            r[f"auuc_{tag}"] = m
            r[f"se_{tag}"] = s
        m, s = ms(eatt_mean)
        r["eatt_mean_ens"] = m
        r["se_eatt"] = s
        r["gain_mean_vs_last"] = r["auuc_mean"] - r["auuc_last"]
        rows.append(r)

    df = pd.DataFrame(rows).sort_values("auuc_mean", ascending=False)
    print(df.to_string(index=False, float_format=lambda x: "{:.4f}".format(x)))
    if args.out:
        df.to_csv(args.out, index=False, encoding="utf-8-sig")
        print("saved:", args.out)


if __name__ == "__main__":
    main()
