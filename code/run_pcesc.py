# -*- coding: utf-8 -*-
"""批量跑 PS-ESC 的对照组与消融组。

三组：
  official  —— 用同一套训练框架复跑官方 DESCN 损失，作为"框架对齐"的对照
  snip c=0.05 —— 逆倾向权重，截断到 [0.05, 0.95]
  snip c=0.20 —— 截断更保守，检验权重方差的敏感性

用法: python run_pcesc.py --train ... --test ... --pred_dir ... --threads 4
"""
import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

RUNS = [
    ("PSESC_official", "official", 0.05),
    ("PSESC_snip_c05", "snip", 0.05),
    ("PSESC_snip_c20", "snip", 0.20),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--pred_dir", required=True)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--n_exp", type=int, default=5)
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args()

    os.makedirs(args.pred_dir, exist_ok=True)
    for name, loss, clip in RUNS:
        target = os.path.join(args.pred_dir, "{}_test_result.test.npz".format(name))
        if os.path.exists(target):
            print("[skip]", name, flush=True)
            continue
        t0 = time.time()
        cmd = [sys.executable, os.path.join(HERE, "pcesc_train.py"),
               "--loss", loss, "--pi_clip", str(clip), "--model_name", name,
               "--train", args.train, "--test", args.test, "--pred_dir", args.pred_dir,
               "--epochs", str(args.epochs), "--n_exp", str(args.n_exp),
               "--threads", str(args.threads)]
        print("[run]", name, flush=True)
        r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            print("[fail]", name, r.returncode)
            print(r.stdout[-2000:])
            print(r.stderr[-2000:])
            continue
        print("[done] {} in {:.1f} min".format(name, (time.time() - t0) / 60), flush=True)


if __name__ == "__main__":
    main()
