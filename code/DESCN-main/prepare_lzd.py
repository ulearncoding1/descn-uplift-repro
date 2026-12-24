# -*- coding: utf-8 -*-
"""Lazada 原始 CSV -> DESCN 官方代码所需的 .npz 格式。

对应官方 notebook `DeepModels_real_data.ipynb` 第 2 个 cell 的逻辑，改动只有两处，
都是为了在 16G 内存的机器上跑得动，数值上等价：
  1. 全流程用 float32 存盘（原始 notebook 用 float64，特征本身是整数/小数，精度无实质影响）；
  2. 分实验逐块构造，避免一次性 stack 出 3.4G 的临时数组。

用法:
    python prepare_lzd.py --csv_dir <lzd_data_public 目录> --out_dir <输出目录> --n_exp 5
"""
import argparse
import os

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split


def group_stats(name, df):
    """打印 README 里给的对照组/实验组规模，便于核对数据是否完整。"""
    g = df.groupby("is_treat")["label"].agg(["count", "sum", "mean"])
    print(f"[{name}] n={len(df)}")
    for t, row in g.iterrows():
        tag = "treatment" if t == 1 else "control  "
        print(f"  {tag}: n={int(row['count'])}, sum(label)={int(row['sum'])}, E(label=1)={row['mean']:.4%}")


def to_xy(df):
    y = df["label"].values.astype(np.float32)
    t = df["is_treat"].values.astype(np.float32)
    x = df.iloc[:, 3:].values.astype(np.float32)  # 跳过 data_id / label / is_treat
    return x, y, t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv_dir", required=True)
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--n_exp", type=int, default=5)
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)

    print("loading csv ...")
    df_train = pd.read_csv(os.path.join(args.csv_dir, "full_trainset.csv"))
    df_test = pd.read_csv(os.path.join(args.csv_dir, "full_testset.csv"))
    print(f"train shape={df_train.shape}, test shape={df_test.shape}")
    group_stats("full_trainset", df_train)
    group_stats("full_testset", df_test)

    n_exp = args.n_exp
    test_x, test_y, test_t = to_xy(df_test)
    test_x_all = np.repeat(test_x[:, :, None], n_exp, axis=2)   # (n_test, dim, n_exp)
    test_y_all = np.repeat(test_y[:, None], n_exp, axis=1)      # (n_test, n_exp)
    test_t_all = np.repeat(test_t[:, None], n_exp, axis=1)
    test_e_all = np.ones_like(test_y_all, dtype=np.float32)     # 测试集是随机化实验，e=1

    dim = test_x_all.shape[1]
    xs, ys, ts = [], [], []

    for exp_i in range(n_exp):
        # 与官方 notebook 一致: train_test_split(test_size=0.9) 取第二份（占 90%）
        _, df_sub = train_test_split(df_train, test_size=0.9, random_state=exp_i)
        x, y, t = to_xy(df_sub)
        xs.append(x)
        ys.append(y)
        ts.append(t)
        print(f"exp {exp_i}: train sample n={x.shape[0]}, mean(t)={t.mean():.4f}, mean(y)={y.mean():.4f}")

    # (n, n_exp) 与 (n, dim, n_exp)，与官方 np.swapaxes 两次的结果一致
    train_x_all = np.stack(xs, axis=2)
    train_y_all = np.stack(ys, axis=1)
    train_t_all = np.stack(ts, axis=1)
    train_e_all = np.zeros_like(train_y_all, dtype=np.float32)  # 训练集是有偏观测，e=0
    del xs, ys, ts

    train_path = os.path.join(args.out_dir, f"real_bin_set_full.{n_exp}.train.npz")
    test_path = os.path.join(args.out_dir, f"real_bin_set_full.{n_exp}.test.npz")
    np.savez(train_path, x=train_x_all, yf=train_y_all, t=train_t_all, e=train_e_all)
    np.savez(test_path, x=test_x_all, yf=test_y_all, t=test_t_all, e=test_e_all)

    print(f"saved: {train_path}")
    print(f"saved: {test_path}")
    print(f"train x shape={train_x_all.shape}, test x shape={test_x_all.shape}, dim={dim}")


if __name__ == "__main__":
    main()
