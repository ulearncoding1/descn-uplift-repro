# -*- coding: utf-8 -*-
"""统一训练 / 评测入口（复现与改进实验共用）。

为什么要这个文件：
官方 workflow 是 search_params.py -> `python main.py k=v ...`（hydra CLI）-> eval4real_data.py。
这条路在本机有两个坑：一是 search_params 里硬编码了 `python`（本机 PATH 上是 3.13），
二是 hydra 会 chdir 到 outputs/ 目录、且新版 hydra 对 config_name 带 .yaml 后缀的行为不一致。

本文件绕过 hydra 的 CLI 解析，用 OmegaConf 读同一份 yaml + 同一份 conf4models/*.txt，
然后直接调用 `main.train(...)`。**模型结构、损失函数、训练循环全部是官方代码，一行未改**，
改的只是「怎么把配置喂进去」这一层。

用法示例：
    python descn_runner.py --conf conf4models/lzd_real_data/DESCN.txt \
        --train <...>.train.npz --test <...>.test.npz \
        --pred_dir <结果目录> --runs_dir <tensorboard目录> \
        --epochs 5 --n_exp 5 --device cpu --tag descn
"""
import argparse
import ast
import os
import sys

from omegaconf import OmegaConf, ListConfig

HERE = os.path.dirname(os.path.abspath(__file__))
DESCN_DIR = os.path.join(HERE, "DESCN-main")
sys.path.insert(0, DESCN_DIR)


def load_txt_conf(path):
    """解析 conf4models/*.txt（格式: key: value，同官方 search_params.load_config）。"""
    cfg = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            k, v = line.split(":", 1)
            cfg[k.strip()] = ast.literal_eval(v.strip())
    return cfg


def build_cfg(args):
    base = OmegaConf.load(os.path.join(DESCN_DIR, "conf", args.base_conf))
    override = load_txt_conf(os.path.join(DESCN_DIR, args.conf))
    cfg = OmegaConf.merge(base, OmegaConf.create(override))

    # 官方 conf4models 里有些超参写成候选列表（供 search_params 随机采样），
    # 这里按"取第一个值"固定下来，保证结果可复现（CFRmmd.txt 的 lr 就是 [0.001]）。
    for k in list(cfg.keys()):
        v = cfg[k]
        if isinstance(v, ListConfig) and len(v) > 0:
            cfg[k] = v[0]
            print("[cfg] {} 原为候选列表 {}，固定取 {}".format(k, list(v), v[0]))

    # 路径与运行环境必须由命令行决定（论文里的路径是作者集群上的）
    cfg.data_train_path = os.path.abspath(args.train)
    cfg.data_test_path = os.path.abspath(args.test)
    cfg.pred_output_dir = os.path.abspath(args.pred_dir)
    cfg.summary_base_dir = os.path.abspath(args.runs_dir)
    cfg.device = args.device
    cfg.epochs = args.epochs
    cfg.n_experiments = args.n_exp
    if args.model_name:
        cfg.model_name = args.model_name
    if args.threads:
        import torch
        torch.set_num_threads(args.threads)
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conf", required=True, help="conf4models 下的 txt 配置")
    ap.add_argument("--base_conf", default="conf_lzd_real_bin_v0_full.yaml",
                    help="conf/ 下的默认 yaml（X-learner 用 conf_lzd_real_x_learner.yaml）")
    ap.add_argument("--entry", default="main", choices=["main", "x_learner_main"],
                    help="使用哪个训练入口模块")
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--pred_dir", required=True)
    ap.add_argument("--runs_dir", required=True)
    ap.add_argument("--model_name", default=None)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--n_exp", type=int, default=5)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=0)
    args = ap.parse_args()

    cfg = build_cfg(args)
    os.makedirs(cfg.pred_output_dir, exist_ok=True)
    os.makedirs(cfg.summary_base_dir, exist_ok=True)

    print(OmegaConf.to_yaml(cfg))

    # 注意: 必须在 import main 之前设置 cwd 到官方代码目录，它的 WORK_DIR 依赖当前路径
    os.chdir(DESCN_DIR)
    if args.entry == "main":
        import main as descn_main
    else:
        import x_learner_main as descn_main

    data_dict = descn_main.load_data(cfg.data_train_path)
    data_test_dict = descn_main.load_data(cfg.data_test_path)
    descn_main.seed_torch(2)
    descn_main.train(data_dict, data_test_dict, args.device, cfg)


if __name__ == "__main__":
    main()
