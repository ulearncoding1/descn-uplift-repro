# -*- coding: utf-8 -*-
"""批量复现论文表 2（Lazada 真实数据）的全部 10 个模型。

对应官方 notebook `DeepModels_real_data.ipynb` 里依次执行的 10 条命令，
顺序、超参、epoch、重复次数（5 次）都与论文一致，只把「python」换成当前解释器，
并在每个模型训练完后调用官方 eval4real_data.py 计算 AUUC / E_att。

用法:
    python run_repro.py --pred_dir <结果目录> [--only DESCN] [--epochs 5] [--n_exp 5]
"""
import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DESCN_DIR = os.path.join(HERE, "DESCN-main")

# (显示名, conf 文件, 入口, base yaml)
MODELS = [
    ("X-learner",       "conf4models/lzd_real_data/Xlearner.txt",         "x_learner_main", "conf_lzd_real_x_learner.yaml"),
    ("X-learner+PS",    "conf4models/lzd_real_data/Xlearner_with_PS.txt", "x_learner_main", "conf_lzd_real_x_learner.yaml"),
    ("TARNet",          "conf4models/lzd_real_data/TARNet.txt",           "main", "conf_lzd_real_bin_v0_full.yaml"),
    ("CFR-mmD",         "conf4models/lzd_real_data/CFRmmd.txt",           "main", "conf_lzd_real_bin_v0_full.yaml"),
    ("CFR-Wass",        "conf4models/lzd_real_data/CFRwass.txt",          "main", "conf_lzd_real_bin_v0_full.yaml"),
    ("ES-TARNet",       "conf4models/lzd_real_data/ES_TARNet.txt",        "main", "conf_lzd_real_bin_v0_full.yaml"),
    ("ES-CFR-mmD",      "conf4models/lzd_real_data/ES_CFRmmd.txt",        "main", "conf_lzd_real_bin_v0_full.yaml"),
    ("ES-CFR-Wass",     "conf4models/lzd_real_data/ES_CFRwass.txt",       "main", "conf_lzd_real_bin_v0_full.yaml"),
    ("X-network",       "conf4models/lzd_real_data/Xnetwork.txt",         "main", "conf_lzd_real_bin_v0_full.yaml"),
    ("DESCN",           "conf4models/lzd_real_data/DESCN.txt",            "main", "conf_lzd_real_bin_v0_full.yaml"),
]


def safe_name(name):
    return name.replace("+", "_plus").replace("-", "_").replace(" ", "_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred_dir", required=True, help="预测结果与 eval_result.txt 的输出目录")
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--runs_dir", required=True)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--n_exp", type=int, default=5)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--only", default=None, help="只跑指定显示名，逗号分隔")
    ap.add_argument("--order", default=None, help="指定执行顺序，逗号分隔（默认按论文表顺序）")
    args = ap.parse_args()

    order = [x.strip() for x in args.order.split(",")] if args.order else None
    models = MODELS
    if order:
        table = {m[0]: m for m in MODELS}
        models = [table[n] for n in order if n in table]

    pred_dir = os.path.abspath(args.pred_dir)
    os.makedirs(pred_dir, exist_ok=True)
    log_path = os.path.join(pred_dir, "run_log.txt")
    only = set(x.strip() for x in args.only.split(",")) if args.only else None

    for name, conf, entry, base_conf in models:
        if only and name not in only:
            continue
        model_name = "REPRO_" + safe_name(name)
        result_file = os.path.join(pred_dir, "{}_test_result.test.npz".format(model_name))
        if os.path.exists(result_file):
            print("[skip] {} 已有结果".format(name))
            continue

        t0 = time.time()
        train_cmd = [
            sys.executable, os.path.join(HERE, "descn_runner.py"),
            "--conf", conf, "--base_conf", base_conf, "--entry", entry,
            "--train", args.train, "--test", args.test,
            "--pred_dir", pred_dir, "--runs_dir", args.runs_dir,
            "--model_name", model_name, "--epochs", str(args.epochs),
            "--n_exp", str(args.n_exp), "--device", args.device,
            "--threads", str(args.threads),
        ]
        print("[train] {} ...".format(name), flush=True)
        log_dir = os.path.join(pred_dir, "logs")
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "{}.log".format(safe_name(name))), "w", encoding="utf-8") as lf:
            r = subprocess.run(train_cmd, cwd=HERE, stdout=lf, stderr=subprocess.STDOUT, text=True,
                               encoding="utf-8", errors="replace")
        if r.returncode == -9:
            print("[killed] {}".format(name))
            continue
        if r.returncode != 0:
            print("[fail] {} returncode={}".format(name, r.returncode))
            continue

        eval_cmd = [sys.executable, os.path.join(DESCN_DIR, "eval4real_data.py"),
                    pred_dir, args.test, model_name, "false"]
        r2 = subprocess.run(eval_cmd, cwd=DESCN_DIR, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
        cost = (time.time() - t0) / 60
        line = "{} done in {:.1f} min -> {}".format(name, cost, r2.stdout.strip().splitlines()[-3:-1])
        print(line, flush=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("[{}] {}\n".format(time.strftime("%Y-%m-%d %H:%M:%S"), line))
            f.write(r2.stdout[-2000:] + "\n")


if __name__ == "__main__":
    main()
