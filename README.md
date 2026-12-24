# DESCN 论文复现、诊断与校准改进

《机器学习》课程期末报告项目：对 KDD 2022 论文 **DESCN: Deep Entire Space Cross Networks for Individual Treatment Effect Estimation** 的阅读、复现与扩展实验（基于 Lazada 优惠券投放公开数据）。

报告正文见 `report/DESCN_阅读复现与改进_课程报告.docx`。

## 主要内容

1. **复现**：在 Lazada 公开数据上重建训练与评测管线，覆盖 8 个模型（DESCN、X-network、TARNet、ES-TARNet、CFR-mmD、CFR-Wass、ES-CFR-mmD、ES-CFR-Wass），每个模型 5 个 epoch × 5 次重复，结果与论文表 2 逐项对齐。ATT 相对误差与论文一致（DESCN 0.0042 对论文 0.0039）；AUUC 系统性偏低 0.002～0.004，DESCN 0.0296 排第六，ES-CFR-mmD 0.0335 最高（论文中 DESCN 以 0.0340 居首）。
2. **诊断**：AUUC 差异定位到三个来源——公开数据规模约为论文的 1/5（92.7 万行对 417 万行）；官方评测脚本「5 个 epoch 取 AUUC 最优」的口径偏差（同一批 npz 改按「最后一个 epoch」统计，DESCN 为 0.0207 对 0.0296）；训练方差与多 epoch 集成对比。
3. **改进（A2）**：分层保序校准 + 成本敏感决策。按 τ̂ 分箱统计观测增量，用保序回归（单调映射）把 τ̂ 校准到真实增量量纲，再按 τ̂ > c/v 做投放决策；单调约束保证 AUUC 不变。未校准时规则退化为「全投」（覆盖率 80% 以上），校准后覆盖率降至 10%～25%，低成本档净增量由约等于零变为明确为正。
4. **负结果**：倾向加权 ESC 损失的三组写法均失败（AUUC 变负，排序结构被破坏），见报告第 6 节。

## 仓库结构

```
.
├── README.md
├── LICENSE                        # MIT（自有代码）
├── requirements.txt
├── .gitignore
├── .gitattributes
├── code/                          # 自有实验脚本
│   ├── run_repro.py               # 批量复现 8 个模型
│   ├── descn_runner.py            # 统一训练入口（调用 DESCN-main 的 train 函数）
│   ├── eval_all.py                # 汇总评测（AUUC / ε_ATT，last 与 best 两种口径）
│   ├── ensemble_eval.py           # 多 epoch 集成对比
│   ├── calib_decision.py          # A2 分层保序校准 + 成本敏感决策（主改进）
│   ├── cost_eval.py               # 成本敏感投放评估（CAUT）
│   ├── pcesc_train.py / run_pcesc.py   # 倾向加权 ESC 损失实验（负结果）
│   ├── verify_table2.py           # 核对报告表 2 的数字
│   ├── make_figs.py / fix_figs12.py    # 生成 report/figs 下的 8 张静态图
│   ├── build_report.py / report_lib.py # 生成报告 docx
│   ├── export_trajectory.py / tidy_toc.py
│   ├── queue_xlearner.ps1 / queue_pcesc_fix.ps1
│   └── DESCN-main/                # 上游作者开源代码（保留原始 LICENSE / README / requirements）
├── report/                        # 课程报告与图
│   ├── DESCN_阅读复现与改进_课程报告.docx
│   └── figs/ fig1_auuc.png … fig8_pcesc.png
├── paper/                         # 参考文献：DESCN_KDD2022.pdf
├── results/                       # 指标表与日志（小文件，入库）
│   ├── lzd_real/                  # eval_result.txt、ensemble_table.csv、run_log.txt、logs/
│   ├── exp_calib/                 # 校准与决策表
│   ├── exp_cost/                  # 成本敏感评估表
│   └── exp_pcesc/                 # 负结果表
├── attachments/                   # 对话记录（已脱敏）、工作流/skill（提交打包 zip 仅本地，不入库）
├── data/                          # 本地数据（不入库）
├── env_wheels/                    # 本地离线安装包（不入库）
└── runs/                          # 训练过程日志（不入库）
```

## 数据准备

数据集来自 Lazada 优惠券投放公开数据（`full_trainset.csv` 约 454 MB、`full_testset.csv` 约 93 MB），因体积原因不随仓库提供，`data/` 已被 `.gitignore` 忽略。

1. 将 `full_trainset.csv`、`full_testset.csv` 放到 `data/lzd_data_public/lzd_data_public/` 下；
2. 运行预处理脚本生成 npz：

```bash
python code/DESCN-main/prepare_lzd.py --csv_dir data/lzd_data_public/lzd_data_public --out_dir data/processed --n_exp 5
```

生成 `data/processed/real_bin_set_full.5.train.npz`（约 1.4 GB）与 `real_bin_set_full.5.test.npz`（约 0.3 GB），无需入库。

## 环境

- Python 3.10；`pip install -r requirements.txt`（torch 装 CPU 版即可）
- 本次实验环境：Windows，CPU 8 线程，torch 2.4.1+cpu

## 复现命令

以下命令均在仓库根目录执行：

```bash
# 1. 复现 8 个模型（5 epoch × 5 次重复）
python code/run_repro.py --pred_dir results/lzd_real \
  --train data/processed/real_bin_set_full.5.train.npz \
  --test  data/processed/real_bin_set_full.5.test.npz \
  --runs_dir runs --epochs 5 --n_exp 5 --threads 8 \
  --only X-network,TARNet,ES-TARNet,CFR-mmD,CFR-Wass,ES-CFR-mmD,ES-CFR-Wass,DESCN

# 2. 汇总评测：AUUC / ε_ATT
python code/eval_all.py --test data/processed/real_bin_set_full.5.test.npz \
  --pred_dir results/lzd_real --out results/lzd_real/eval_result.txt

# 3. 改进实验 A2：分层保序校准 + 成本敏感决策
python code/calib_decision.py --test data/processed/real_bin_set_full.5.test.npz \
  --pred_dir results/lzd_real --out results/exp_calib/calib_decision.csv

# 4. 生成报告用图（图 1～8）
python code/make_figs.py
```

> 注：各脚本的 `ROOT` 已改为相对仓库根目录（`__file__` 的上一级目录），无需再改路径。`code/build_report.py` 封面上的学号/姓名/指导教师默认输出占位符，如需重新生成带真实个人信息的报告，可设置环境变量 `REPORT_STUDENT_ID`、`REPORT_STUDENT_NAME`、`REPORT_ADVISOR` 后再运行。`results/lzd_real/*.npz` 为逐模型预测文件（约 70 MB/个），已被 `.gitignore` 忽略，可用第 1 步重跑生成。

## 结果文件说明

| 文件 | 内容 |
|---|---|
| `results/lzd_real/eval_result.txt` | 8 个模型的 AUUC / ε_ATT（last 与 best 两种口径）及标准误 |
| `results/lzd_real/ensemble_table.csv` | last / best / mean 三种聚合方式对比 |
| `results/exp_calib/calib_decision*.csv` | 各成本档下校准前后覆盖率与每用户净增量 |
| `results/exp_cost/cost_eval*.csv` | 成本敏感投放评估（CAUT） |
| `results/exp_pcesc/eval_table.csv` | 倾向加权 ESC 三组写法的负结果 |

## License

- 本仓库自有代码与文档（`code/` 下除 `DESCN-main/` 外的脚本、`report/` 等）：MIT License，见根目录 `LICENSE`
- `code/DESCN-main/`：上游作者开源代码，遵循其自带 `LICENSE`
- `paper/DESCN_KDD2022.pdf`：论文原文，版权归 ACM 所有，仅作学习参考

## 参考与致谢

- 论文：DESCN: Deep Entire Space Cross Networks for Individual Treatment Effect Estimation, KDD 2022（PDF 见 `paper/`，版权归 ACM 所有）
- 上游代码：`code/DESCN-main/` 为论文作者开源实现，保留其原始 LICENSE、README 与 requirements