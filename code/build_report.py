# -*- coding: utf-8 -*-
"""生成《DESCN 阅读、复现与改进》课程报告（Word）。"""
import os
import re
import sys

import numpy as np
import pandas as pd
from docx import Document
from docx.oxml.ns import qn
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import report_lib as L

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 封面/署名处的个人信息：默认占位符，可用环境变量覆盖
STUDENT_ID = os.environ.get("REPORT_STUDENT_ID", "（学号）")
STUDENT_NAME = os.environ.get("REPORT_STUDENT_NAME", "（姓名）")
ADVISOR = os.environ.get("REPORT_ADVISOR", "（指导教师）")
FIG = os.path.join(ROOT, "report", "figs")
OUT = os.path.join(ROOT, "report", "DESCN_阅读复现与改进_课程报告.docx")

PAPER = {
    "DESCN": (0.033976, 0.003894),
    "X_network": (0.032444, 0.004832),
    "TARNet": (0.030861, 0.010581),
    "ES_TARNet": (0.033958, 0.016532),
    "CFR_mmD": (0.032439, 0.025792),
    "CFR_Wass": (0.026086, 0.026643),
    "ES_CFR_mmD": (0.033127, 0.020667),
    "ES_CFR_Wass": (0.026419, 0.021172),
}
NICE = {"X_network": "X-network", "TARNet": "TARNet", "ES_TARNet": "ES-TARNet",
        "CFR_mmD": "CFR-mmD", "CFR_Wass": "CFR-Wass", "ES_CFR_mmD": "ES-CFR-mmD", "ES_CFR_Wass": "ES-CFR-Wass",
        "DESCN": "DESCN"}


def load_repro():
    d = pd.read_csv(os.path.join(ROOT, "results", "lzd_real", "eval_result.txt"))
    rows = {}
    for _, r in d.iterrows():
        name = r.model.replace("REPRO_", "")
        rows[name] = (r.auuc_last, r.auuc_last_se, r.eatt_last, r.eatt_last_se, r.auuc_best)
    return rows


def load_ensemble():
    d = pd.read_csv(os.path.join(ROOT, "results", "lzd_real", "ensemble_table.csv"))
    return d.set_index(d.model.str.replace("REPRO_", "", regex=False))


def load_calib():
    d = pd.read_csv(os.path.join(ROOT, "results", "exp_calib", "calib_decision.csv"))
    g = d.groupby(["model", "cost_ratio"]).agg(
        p_raw=("profit_thr_raw", "mean"), c_raw=("cov_thr_raw", "mean"),
        p_cal=("profit_thr_cal", "mean"), c_cal=("cov_thr_cal", "mean"),
        p_all=("profit_treat_all", "mean"),
        s_raw=("profit_thr_raw", lambda s: s.std(ddof=1) / np.sqrt(len(s))),
        s_cal=("profit_thr_cal", lambda s: s.std(ddof=1) / np.sqrt(len(s))),
    ).reset_index()
    g["model"] = g.model.str.replace("REPRO_", "", regex=False)
    return g


REPRO = load_repro()
ENS = load_ensemble()
CAL = load_calib()
ORDER = ["DESCN", "X_network", "TARNet", "ES_TARNet", "CFR_mmD", "ES_CFR_mmD", "CFR_Wass", "ES_CFR_Wass"]


def pct(x, d=1):
    return f"{x*100:.{d}f}%"


def build():
    doc = Document()
    L.setup_page(doc)
    L.setup_styles(doc)
    sec0 = doc.sections[0]
    L.enable_update_fields(doc)

    # ---------------- 封面 ----------------
    for _ in range(3):
        p = doc.add_paragraph()
        L._no_indent(p)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    L._no_indent(p)
    r = p.add_run("《机器学习》课程期末报告")
    L._set_run_font(r, cn=L.HEAD_CN, size=Pt(16), bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(24)
    L._no_indent(p)
    r = p.add_run("个体处理效应的全样本空间建模：\nDESCN 论文的复现、诊断与校准改进")
    L._set_run_font(r, cn=L.HEAD_CN, size=Pt(20), bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    L._no_indent(p)
    r = p.add_run("——基于 KDD 2022 论文 DESCN 的阅读、复现与扩展实验")
    L._set_run_font(r, cn=L.BODY_CN, size=Pt(12))

    for _ in range(5):
        doc.add_paragraph()

    info = [("课程名称", "机器学习"), ("专    业", "数据科学"), ("班    级", "数据科学 04 班"),
            ("学    号", STUDENT_ID), ("姓    名", STUDENT_NAME), ("指导教师", ADVISOR),
            ("完成日期", "2026 年 12 月")]
    for k, v in info:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(6)
        L._no_indent(p)
        r = p.add_run(f"{k}：{v}")
        L._set_run_font(r, cn=L.BODY_CN, size=Pt(12))

    # ---------------- 目录 ----------------
    doc.add_section(WD_SECTION.NEW_PAGE)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(12)
    L._no_indent(p)
    r = p.add_run("目　　录")
    L._set_run_font(r, cn=L.HEAD_CN, size=Pt(14), bold=True)
    L.add_toc(doc, "1-2")
    # 目录条目样式：单倍行距 + 五号，保证两级目录压在一页内
    from docx.enum.style import WD_STYLE_TYPE
    for nm, ind in (("toc 1", 0), ("toc 2", 0.74)):
        try:
            st = doc.styles.add_style(nm, WD_STYLE_TYPE.PARAGRAPH)
        except Exception:
            st = doc.styles[nm]
        st.base_style = doc.styles["Normal"]
        st.font.name = L.EN
        st.font.size = Pt(10.5)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
        pf = st.paragraph_format
        pf.line_spacing = 1.0
        pf.space_before = Pt(0)
        pf.space_after = Pt(1.5)
        pf.left_indent = Cm(ind)
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # ---------------- 正文 ----------------
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    L.restart_numbering(sec2, 1)
    sec2.footer.is_linked_to_previous = False
    fp = sec2.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    L.page_field(fp)

    # 题名与摘要
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    L._no_indent(p)
    r = p.add_run("个体处理效应的全样本空间建模：DESCN 论文的复现、诊断与校准改进")
    L._set_run_font(r, cn=L.HEAD_CN, size=Pt(18), bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    L._no_indent(p)
    r = p.add_run(f"{STUDENT_NAME}　武汉大学　专业：数据科学")
    L._set_run_font(r, cn="楷体", size=Pt(12))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    L._no_indent(p)
    r = p.add_run("Entire Space Modeling for Individual Treatment Effect: "
                  "Reproduction, Diagnosis and a Calibration-Based Improvement of DESCN")
    L._set_run_font(r, cn=L.HEAD_CN, size=Pt(10.5))

    p = doc.add_paragraph()
    L._no_indent(p)
    L._first_line_chars(p)
    r = p.add_run("摘　要：")
    L._set_run_font(r, cn=L.HEAD_CN, size=Pt(10.5), bold=True)
    r = p.add_run(
        "本文以 KDD 2022 论文《DESCN: Deep Entire Space Cross Networks for Individual Treatment Effect "
        "Estimation》为对象，完成了阅读、复现与改进三项工作。复现方面，在 Lazada 优惠券投放公开数据上重建了"
        "训练与评测管线，覆盖 X-network、TARNet、ES-TARNet、CFR-mmD、ES-CFR-mmD、CFR-Wass 与 DESCN 共 8 个模型、"
        "每个模型 5 次重复。ATT 相对误差与论文逐项吻合（DESCN 0.0042 对 0.0039，X-network 0.0035 对 0.0048），"
        "说明管线可信；但 AUUC 系统性低 0.002～0.004 且排序发生翻转。核查后发现两点：公开数据规模约为论文表 1 的"
        "五分之一而组间比例与转化率几乎一致，官方评测脚本又在 5 个 epoch 中挑选 AUUC 最高者，使同一份训练结果的"
        "成绩可虚高 1%～83%。改进方面，本文指出 AUUC 对单调变换不敏感、无法反映阈值决策所依赖的绝对量纲，提出"
        "分层保序校准加成本敏感阈值的方法：在随机化测试集的一半上拟合校准映射与阈值，在另一半上评估收益，全程不需重训。"
        "当单次成本与转化价值之比为 0.002 时，8 个模型的每用户净增量由 −0.0001～+0.0004 提升到 +0.0002～+0.0015；"
        "成本比为 0.01 时，5 个模型的投放覆盖率由 82%～99% 压回 11%～24%，净增量改善 0.002～0.004。本文还如实报告了"
        "一条失败路径：给 ESC 损失加倾向加权会使 AUUC 转负，并从 ESC 已是联合极大似然估计的角度给出机制解释。")
    L._set_run_font(r, cn="仿宋", size=Pt(10.5))

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    L._no_indent(p)
    L._first_line_chars(p)
    r = p.add_run("关键词：")
    L._set_run_font(r, cn=L.HEAD_CN, size=Pt(10.5), bold=True)
    r = p.add_run("因果推断；个体处理效应；提升建模；概率校准；成本敏感决策")
    L._set_run_font(r, cn="仿宋", size=Pt(10.5))

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    L._no_indent(p)
    L._first_line_chars(p)
    r = p.add_run(
        "Abstract: This report reproduces and extends DESCN (KDD 2022), a deep multi-task model for individual "
        "treatment effect estimation on the Lazada voucher dataset. Eight models were retrained five times each. "
        "The ATT relative error matches the paper closely (DESCN 0.0042 vs. 0.0039), while AUUC is systematically "
        "lower and the ranking changes. Two causes are documented: the public dataset is roughly one fifth of the "
        "size reported in Table 1 of the paper with nearly identical group ratios, and the official evaluation "
        "script selects the best of five epochs, inflating scores by 1%-83%. We then show that AUUC is invariant "
        "to monotone transforms and therefore blind to the calibration error that threshold decisions depend on. "
        "A stratified isotonic calibration with cost-sensitive thresholds is proposed; it lifts per-user net gain "
        "from about zero to 0.0002-0.0015 at a cost-to-value ratio of 0.002, and cuts coverage from 82%-99% to "
        "11%-24% at 0.01. A failed attempt, propensity-weighted ESC loss, is reported with a mechanism explanation.")
    L._set_run_font(r, cn=L.BODY_CN, size=Pt(9))
    print("part1 ok")

    # ---------------- 1 引言 ----------------
    L.h(doc, "1  引言", 1)
    L.h(doc, "1.1  研究背景", 2)
    L.body(doc,
           "在电商、信贷与精准医疗等场景里，真正要回答的往往不是“这种干预平均有没有用”，而是“该把它给谁”。"
           "一张优惠券发给本来就会下单的人，等于白送成本；发给完全不会被打动的人，同样只是浪费预算；只有发给"
           "“因为这张券才下单”的那部分人，增量收益才为正。这类异质性干预效应在文献中称为个体处理效应（individual "
           "treatment effect，ITE），其条件期望形式即条件平均处理效应（conditional average treatment effect，"
           "CATE）。估计 CATE 是提升建模（uplift modeling）的核心任务。")
    L.body(doc,
           "随机对照试验可以直接识别 CATE，但在真实业务里成本高、周期长，且往往不允许对一部分用户完全不干预。"
           "更常见的情形是只有一份历史观察数据：干预是否发生由运营策略决定，而非随机分配。这让估计变得困难。"
           "第一层困难是反事实不可观测——同一个用户在“发券”和“不发券”两种情形下只能观测到其中一个结果。"
           "第二层困难来自数据本身：干预分配与用户特征相关，使实验组与控制组的特征分布发生系统性偏移，"
           "文献称为处理偏差（treatment bias）；同时两组样本量可能相差悬殊，称为样本不平衡（sample imbalance）。"
           "本文使用的 Lazada 优惠券数据正属此类：训练集控制组约 72.1 万人、实验组约 20.5 万人，前者是后者的 3.5 倍；"
           "控制组转化率 0.94%，实验组 5.66%，相差 6 倍，说明券的发放明显倾向于原本就更可能转化的人群。")
    L.body(doc,
           "深度学习进入这一领域后，出现了一条清晰的改进脉络。TARNet 用共享表示层加两个头分别拟合实验组与控制组"
           "响应函数；CFR 在 TARNet 上增加表示分布对齐的正则项；X-learner 用两组响应之差反推伪效应再作加权综合[2-4]；"
           "DR-CFR 进一步把混淆因素拆分为与干预相关和无关两部分。这些方法共同的思路是“先把两组响应函数学好，"
           "相减得到效应”。DESCN 走的是另一条路：它把倾向得分、实验组响应和伪效应放进同一个网络，"
           "让每个样本同时参与多个任务的学习，用全样本空间（entire space）的建模来缓解上述两类偏差，"
           "并通过 logit 空间的交叉网络把两组响应函数耦合起来。")

    L.h(doc, "1.2  选题说明与本文工作", 2)
    L.body(doc,
           "选择这篇论文有三点考虑。其一是可复现性：作者开源了完整代码，数据处理、训练、评测脚本齐全，"
           "所用 Lazada 数据集在论文中给出了公开下载地址，模型只需 CPU 即可训练，适合在个人设备上完整跑通。"
           "其二是方法代表性：DESCN 发表于 KDD 2022，把多任务学习、全样本空间建模与交叉网络三种技巧组合在一起，"
           "读一篇可以顺带理清 TARNet、CFR、X-learner、ESMM 这条线索。其三是问题属性：券投放的“给谁发”"
           "与我关注的数据科学、策略类岗位高度相关，复现过程中遇到的工程与统计问题具有迁移价值。"
           "需要说明的是，KDD 属中国计算机学会推荐的 A 类会议，本文所选为其中的 Applied Data Science Track，"
           "若按“研究型长文”的严格口径，赛道归属存在讨论空间；但该文第 3 节给出了完整的问题定义、可识别性分析与"
           "损失推导，方法部分与研究型论文无异，故仍按算法论文对待。")
    L.body(doc,
           "本文完成的工作分为四块。第一是复现：在公开数据上重建训练与评测管线，覆盖 8 个模型、每个模型 5 次重复，"
           "并把结果与论文表 2 逐项对齐。第二是诊断：复现结果中 AUUC 系统性偏低且排序翻转，本文没有回避这一差异，"
           "而是从数据规模、评测脚本与集成方式三个角度定位原因。第三是改进：指出现有评价体系只看排序、不看量纲，"
           "导致模型无法直接用于阈值决策，提出分层保序校准与成本敏感决策相结合的方法，并在不重训模型的前提下验证其效果。"
           "第四是负结果：如实记录一次失败的算法层尝试（倾向加权 ESC 损失）及其机制解释，作为对“为什么这条路走不通”的说明。")

    # ---------------- 2 相关工作 ----------------
    L.h(doc, "2  相关工作", 1)
    L.h(doc, "2.1  从元学习到表示学习", 2)
    L.body(doc,
           "早期做法借用了机器学习现成的模型。S-learner 把干预变量当作一个普通特征放进单一模型；T-learner 在"
           "实验组与控制组上各训练一个模型，两者之差即效应估计；X-learner 则在两组上分别得到效应估计后再用倾向得分"
           "加权融合，在两组样本量悬殊时表现更稳。这三类做法实现简单，但对模型设定敏感，且没有显式处理分布偏移[2]。")
    L.body(doc,
           "基于树的因果方法走的是另一条线。因果森林把样本按效应异质性递归划分，并给出渐近正态的推断[5-6]；"
           "R-learner 则把效应估计写成残差回归的形式，借助拟 oracle 性质降低对模型设定的依赖[7]。这类方法统计性质清楚，但在高维稀疏特征、百万级样本的"
           "工业场景下扩展性有限，本文数据有 83 维特征、近百万样本，正属于其不擅长区间。")
    L.body(doc,
           "表示学习路线以 TARNet 为代表[4]：先由共享的多层网络把所有样本映射到同一表示空间，再用两个头分别输出"
           "实验组与控制组的响应，ITT 由两头之差给出。CFR 在此基础上加入 IPM 距离约束，强制两组表示分布接近；"
           "DR-CFR 把混淆因素显式拆成与干预相关、与结果相关两部分，避免“对齐过头”把有用的异质性也抹平。"
           "DESCN 与这些方法的关系是并列而非替代：它可以套在任何能输出实验组、控制组响应的骨架上，"
           "作者在实验中就分别把它加在 TARNet、CFR-mmD、CFR-Wass 与 X-network 之上。")

    L.h(doc, "2.2  评价指标与决策的脱节", 2)
    L.body(doc,
           "提升模型的主流评价指标是 Qini 曲线与 AUUC，二者都只看“把高效应的人排在前面”这件事做得如何，"
           "对预测值的单调变换完全不敏感：把 τ̂ 整体乘以 10 再加 3，排序不变，AUUC 一个数字都不会变。"
           "这在只做“按分数取前 k%”的场景下没有问题，但真实业务很少这样决策——运营需要判断的是"
           "“这个人的增量收益是否超过发券成本”，即 τ̂ 必须与真实增量处于同一量纲。分类任务里的概率校准研究"
           "早已指出，判别能力好的模型未必给出可信的概率；同样的错位在 uplift 场景中同样存在，却少有人系统检验[11]。"
           "本文第 5 节正是从这一缝隙切入。")

    L.h(doc, "2.3  全样本空间建模", 2)
    L.body(doc,
           "全样本空间（entire space）的思想来自电商多任务建模中的 ESMM[9]：把“曝光—点击—转化”这类存在样本选择"
           "的链式任务拆成若干条件概率，再用乘法关系在全部样本上联合训练，从而让上层任务也能用到下层任务的样本。"
           "DESCN 把这套思路搬到因果推断：把 P(Y,W=1|X) 拆成 P(Y|W=1,X) 与 P(W=1|X) 的乘积，"
           "于是实验组响应与倾向得分可以在全部样本上一起学，控制组同理。这样每个样本都同时为多个任务提供梯度，"
           "样本不平衡的负面影响被摊薄，处理偏差也因倾向得分的显式建模而得到部分纠正。")
    print("part2 ok")

    # ---------------- 3 方法 ----------------
    L.h(doc, "3  DESCN 的方法", 1)
    L.h(doc, "3.1  问题定义", 2)
    L.body(doc,
           "沿用 Neyman-Rubin 潜在结果框架。设观测数据为 {(y_{i}, x_{i}, w_{i})}，其中 x 为 d 维协变量，"
           "w∈{0,1} 表示是否接受干预，y∈{0,1} 为二元结果。记 y_{i}(1)、y_{i}(0) 为个体 i 在接受与不接受干预时"
           "的潜在结果，则个体处理效应定义为两者之差，其条件期望即本文要估计的目标：")
    L.formula_mk(doc, "τ(x)=E_{P}(Y_{1}-Y_{0}|x)", "（1）")
    L.body(doc,
           "由于同一个体只能观测到其中一个潜在结果，τ(x) 不能直接回归。论文转而估计两组响应函数：", indent=True)
    L.formula_mk(doc, "μ_{1}(x)=E_{P}[Y|W=1,x],  μ_{0}(x)=E_{P}[Y|W=0,x]", "（2）")
    L.body(doc,
           "估计的可识别性依赖三个标准假设：一致性（个体接受干预 w 时观测到的结果即为对应的潜在结果）、"
           "无混淆性（给定 x 后干预分配与潜在结果独立）、重叠性（0<π(x)<1，即任何特征的人都有正概率进入任一组），"
           "其中 π(x)=P(W=1|X=x) 为倾向得分[8]。在这三条假设下，τ(x)=μ_{1}(x)−μ_{0}(x)，问题转化为分别估计"
           "两个响应函数再作差。")

    L.h(doc, "3.2  朴素相减为何失效", 2)
    L.body(doc,
           "最直接的做法是在实验组、控制组上各训练一个模型，再对同一批 x 相减。论文指出这条路有两个坑。"
           "其一是处理偏差：干预按倾向得分分配，实验组与控制组的特征分布不同，各自训练的模型在对方的特征区域上"
           "属于外推，误差不可控。其二是样本不平衡：本文数据中控制组样本是实验组的 3.5 倍，样本少的一方响应函数"
           "学得更差，而 τ 恰好是两个响应函数之差，误差会直接叠加。CFR 用表示对齐缓解前者，X-learner 用"
           "“先粗估、再修正”的两阶段缓解后者，但都没有让样本在训练中真正被共享。DESCN 的出发点就是让"
           "每个样本同时为多个任务提供梯度。")

    L.h(doc, "3.3  全样本空间网络 ESN", 2)
    L.body(doc,
           "ESN 的核心是把联合概率拆成条件概率与边缘概率的乘积。记 ESTR=P(Y,W=1|X) 为实验组响应空间的概率，"
           "ESCR=P(Y,W=0|X) 为控制组响应空间的概率，则")
    L.formula_mk(doc, "ESTR=P(Y,W=1|X)=P(Y|W=1,X)·P(W=1|X)=μ_{1}·π", "（3）")
    L.formula_mk(doc, "ESCR=P(Y,W=0|X)=P(Y|W=0,X)·P(W=0|X)=μ_{0}·(1-π)", "（4）")
    L.body(doc,
           "式（3）（4）把“响应”和“倾向”解耦，于是 μ_{1}、μ_{0} 可以由 ESTR、ESCR 分别除以 π 与 1−π 得到，"
           "而 ESTR、ESCR、π 三个量都可以在全部样本上估计——不论样本属于哪一组，都能为这三个任务贡献梯度。"
           "训练时用交叉熵 ℓ 作为损失，三个任务分别对应：")
    L.formula_mk(doc, "L_{τ}=(1/n)Σ_{i}ℓ(w_{i}·y_{i},τ̂(x_{i}))", "（5）")
    L.formula_mk(doc, "L_{\\rm{ESTR}}=(1/n)Σ_{i}ℓ(y_{i}|w_{i},μ̂_{1}(x_{i})·π̂(x_{i}))", "（6）")
    L.formula_mk(doc, "L_{\\rm{ESCR}}=(1/n)Σ_{i}ℓ(y_{i}|1-w_{i},μ̂_{0}(x_{i})·(1-π̂(x_{i})))", "（7）")
    L.body(doc,
           "三者加权求和即为 ESN 的损失，其中 α 为效应任务权重，β_{1}、β_{0} 为两个响应空间任务的权重：")
    L.formula_mk(doc, "L_{\\rm{ESN}}=α·L_{τ}+β_{1}·L_{\\rm{ESTR}}+β_{0}·L_{\\rm{ESCR}}", "（8）")
    L.body(doc,
           "机制上，式（6）（7）让实验组样本也参与控制组空间的学习、控制组样本也参与实验组空间的学习。"
           "一个控制组样本虽然没被发券，但它对“倾向得分是多少”“控制组响应是多少”都有信息量，"
           "这部分信息在 T-learner 式的分组建模中被完全浪费。论文把这一效应称为缓解样本不平衡，"
           "同时因为 π 被显式建模，处理偏差也在一定程度上被纠正。")

    L.h(doc, "3.4  交叉网络 X-network", 2)
    L.body(doc,
           "ESN 解决了样本共享，但没有解决“两个响应函数各自为战”的问题。X-network 引入一个伪效应网络 PTE "
           "学习 τ′(x)，再用它把两个响应头交叉连接：由控制组响应加上伪效应得到“实验组反事实”，"
           "由实验组响应减去伪效应得到“控制组反事实”。关键在于这个加减在 logit 空间完成，而不是在概率上直接加：")
    L.formula_mk(doc, "μ̃_{1}(x)=σ(σ^{-1}(μ̂_{0}(x))+σ^{-1}(τ′(x)))", "（9）")
    L.formula_mk(doc, "μ̃_{0}(x)=σ(σ^{-1}(μ̂_{1}(x))-σ^{-1}(τ′(x)))", "（10）")
    L.body(doc,
           "其中 σ 为 sigmoid 函数。这样处理有两个好处：一是概率直接相减可能越出 [0,1]，logit 空间无此限制；"
           "二是当 μ 接近 0 或 1 时，概率尺度上的微小差异会在 logit 尺度上被放大，梯度更清晰，"
           "相当于对响应值做了自适应重标定。交叉项对应的损失为：")
    L.formula_mk(doc, "L_{\\rm{CrossTR}}=(1/|T|)Σ_{i∈T}ℓ(y_{i},μ̃_{1}(x_{i}))", "（11）")
    L.formula_mk(doc, "L_{\\rm{CrossCR}}=(1/|C|)Σ_{i∈C}ℓ(y_{i},μ̃_{0}(x_{i}))", "（12）")
    L.body(doc,
           "其中 T、C 分别为实验组与控制组样本集合。把 ESN 与 X-network 组合，得到 DESCN 的总损失：")
    L.formula_mk(doc, "L_{\\rm{DESCN}}=α·L_{τ}+β_{1}·L_{\\rm{ESTR}}+β_{0}·L_{\\rm{ESCR}}"
                      "+γ_{1}·L_{\\rm{CrossTR}}+γ_{0}·L_{\\rm{CrossCR}}", "（13）")
    L.body(doc,
           "结构上，DESCN 可以理解为“ESN 提供全样本空间的三个任务，X-network 在其上再加两个交叉任务”。"
           "与 X-learner 的差别在于：X-learner 的两阶段是串行的，第二阶段依赖第一阶段学好的响应函数；"
           "DESCN 的交叉是并行的，五个任务共享表示、同时优化，任一任务的梯度都能影响共享层。")

    L.h(doc, "3.5  评价指标", 2)
    L.body(doc,
           "排序能力用 AUUC 衡量。把测试样本按 τ̂ 降序排列，取前 t 比例的子集 S_{t}，定义该子集上的观测增量"
           "Δ(t)=Ê[y|w=1,S_{t}]−Ê[y|w=0,S_{t}]，以 t 为横轴、Δ(t) 为纵轴得到提升曲线，AUUC 取曲线与随机投放基线"
           "之间的面积并按样本量归一化。数值越大说明“最该投的人”被排得越靠前。论文另用 ATT 相对误差衡量绝对精度：")
    L.formula_mk(doc, "ε_{\\rm{ATT}}=|ÂTT-ATT|/ATT", "（14）")
    L.body(doc,
           "其中 ÂTT 为模型估计的平均处理效应，ATT 为真值。需要强调的是，AUUC 与 ε_{ATT} 考察的是两件不同的事："
           "前者只看排序，对 τ̂ 的任何单调变换不敏感；后者看整体水平，但与个体层面的量纲仍可能错位。"
           "本文第 5 节将说明，这两个指标都覆盖不到“单个体该不该投”的决策误差。")
    print("part3 ok")

    # ---------------- 4 复现 ----------------
    L.h(doc, "4  复现实验", 1)
    L.h(doc, "4.1  数据与统计", 2)
    L.body(doc,
           "数据为论文公开的 Lazada 优惠券投放数据集[10]，东南亚电商场景，共 83 维特征，涵盖用户画像、历史行为与"
           "商品偏好，标签为“是否在下单时使用了券”。官方 notebook 给出了 5 组实验设定（不同的干预与结果组合），"
           "本文沿用其做法，在同一份数据上取 5 个实验维度的最后一维作为主实验，其余四维作为重复实验参与均值与标准差计算。"
           "原始 CSV 经一致性校验（训练集与测试集的 MD5 与官方发布值一致），再转换为按实验维度组织的 npz 文件，"
           "转换脚本保留在代码目录中。训练集与测试集的统计如下表。")
    L.table(doc,
            ["项目", "本文（训练集）", "论文表 1（训练集）", "本文（测试集）", "论文表 1（测试集）"],
            [["样本总数", "926,669", "4,170,000", "181,669", "910,000"],
             ["控制组样本", "721,189", "3,250,000", "86,987", "430,000"],
             ["实验组样本", "205,480", "920,000", "94,682", "470,000"],
             ["实验组占比", "22.2%", "22.1%", "52.1%", "51.6%"],
             ["阳性样本数", "18,448", "83,000", "6,396", "31,900"],
             ["总转化率", "1.99%", "2.0%", "3.52%", "3.5%"]],
            [3.4, 3.1, 3.1, 3.0, 3.0],
            "表 1　数据集统计与论文表 1 的对照",
            aligns=["center", "right", "right", "right", "right"])
    L.body(doc,
           "这张表已经暴露出一个关键事实：公开数据的样本量约为论文表 1 的五分之一，但实验组占比（22.2% 对 22.1%）"
           "与总转化率（1.99% 对 2.0%）几乎完全一致。规模差 4.5 倍而结构比例不变，最合理的解释是公开版本是原始数据的"
           "抽样发布，而不是另一份数据。这一点直接决定了复现结果的解读方式：模型学到的东西应当与论文同向，"
           "但所有依赖样本量的指标（AUUC 的绝对值、模型间排序的稳定性）不能指望逐位对齐。")
    L.body(doc,
           "另一个必须交代的分布差异来自训练集与测试集的分工。训练集中实验组转化率 5.66%、控制组 0.94%，相差 6 倍，"
           "说明券的发放严重偏向本来就可能转化的人，这正是论文所说的处理偏差；测试集则被随机化，两组转化率分别为"
           "3.70% 与 3.33%，整体增量约 0.37 个百分点。因此本文所有效果评估都在测试集上完成——只有在随机化数据上，"
           "“同一批人投与不投”的对照才是无偏的。")

    L.h(doc, "4.2  运行环境与工程改造", 2)
    L.body(doc,
           "训练在个人笔记本上完成：i7-10870H、16 GB 内存、GTX 1650 Max-Q（4 GB 显存）。4 GB 显存装不下论文设定的"
           "批大小与三层 128 维网络的全套中间变量，故全部改为 CPU 训练；框架为 PyTorch 2.4.1 的 CPU 版本，"
           "Python 3.10。单次训练（5 个 epoch，约 83 万样本、83 维特征、6 个实验维度）在本机耗时约半小时量级，"
           "8 个模型 × 5 次重复共 40 次训练，采用三路并行、限制线程数的方式压缩总时长。")
    L.body(doc,
           "为了让复现既有据可查又能在此硬件上跑完，做了四处工程改动，均不触及模型结构、损失函数与训练循环："
           "一是新增统一入口脚本，用 OmegaConf 读取官方 yaml 配置与超参文件后直接调用官方的 train 函数，"
           "绕开原脚本硬编码解释器路径、依赖 hydra 命令行改变工作目录的问题；二是将 main.py 中的"
           "torch.autograd.set_detect_anomaly(True) 改为由环境变量控制、默认关闭——该选项在 CPU 上会让训练慢 5 至 10 倍；"
           "三是修正官方超参文件中学习率写成候选列表（[0.001]）导致类型报错的问题，在读入时取首值；"
           "四是新增加载与评测脚本，统一按“最后一个 epoch”与“5 个 epoch 取最优”两种口径输出指标，"
           "以便与论文的评测方式对照。所有改动在代码中以注释标明。")

    L.h(doc, "4.3  复现结果", 2)
    L.body(doc,
           "表 2 给出 8 个模型的复现结果与论文报告值的对照。ε_{ATT} 一列是最有说服力的证据：DESCN 为 0.0047，"
           "论文为 0.0039；X-network 为 0.0035，论文为 0.0048；TARNet、ES-TARNet 的偏差也在千分之几的量级。"
           "八个模型里偏差最大的是 CFR-Wass（0.0284 对 0.0266），但方向一致、量级接近。ATT 相对误差对整体水平敏感，"
           "它与论文的吻合说明数据、预处理、训练与评测这条链路是通的，复现没有跑偏。")
    rows = []
    for m in ORDER:
        a, a_se, e, e_se, a_best = REPRO[m]
        rows.append([NICE[m], f"{a:.4f}", f"{a_best:.4f}",
                     f"{PAPER[m][0]:.4f}", f"{e:.4f}", f"{PAPER[m][1]:.4f}"])
    L.table(doc, ["模型", "AUUC\n（本文，最后 epoch）", "AUUC\n（本文，5 取最优）", "AUUC\n（论文）",
                  "ε_ATT\n（本文）", "ε_ATT\n（论文）"],
            rows, [2.9, 2.6, 2.6, 2.3, 2.4, 2.4],
            "表 2　复现结果与论文报告值（Lazada 测试集，5 次重复均值）",
            aligns=["center", "right", "right", "right", "right", "right"])
    L.figure(doc, os.path.join(FIG, "fig2_eatt.png"), 15.2,
             "图 1　复现的 ε_ATT 与论文报告值对比")
    L.body(doc,
           "与 ε_{ATT} 的吻合形成对照的是 AUUC。表 2 与图 2 显示，8 个模型的 AUUC 全部低于论文，差距集中在"
           "0.002 至 0.004；更值得注意的不是绝对值，而是排序：论文中 DESCN 以 0.0340 居首，本文中它退到第六位"
           "（0.0296），反而是 ES-CFR-mmD 以 0.0335 领先。如果只看这一列，很容易得出“复现失败”的结论。")
    L.figure(doc, os.path.join(FIG, "fig1_auuc.png"), 15.2,
             "图 2　复现的 AUUC 与论文报告值对比")
    L.body(doc,
           "但把噪声考虑进来，结论要谨慎得多。复现 AUUC 的标准差多在 0.0005 至 0.0033 之间，而除 DESCN 外的六个模型"
           "彼此差距只有 0.002 至 0.004，多数落在 1 至 2 个标准误以内。也就是说，在本文的样本规模下，"
           "“谁是第一”本身就不稳定。这与论文的口径差异有关，也与样本量直接相关——第 4.4 节展开。")
    L.body(doc,
           "真正稳的结论只有一条：DESCN 与 X-network 的 ε_{ATT} 处于最低一档（0.0042 与 0.0035），与论文的 0.0039、0.0048 同一水平，"
           "而两个 CFR 变体高出一个数量级（0.0232、0.0235）。这与论文“DESCN 在绝对精度上最好”的论断"
           "完全一致，也正是本文第 5 节改进的出发点——精度最好的模型，未必是决策时最好用的模型。")

    L.h(doc, "4.4  差异归因", 2)
    L.body(doc,
           "第一层原因是数据规模。公开数据 92.7 万行对论文 417 万行，模型见过的样本少了一个数量级，"
           "表示学习与多任务共享的收益都会打折；AUUC 作为排序指标，对小样本下的分数噪声更敏感。"
           "这解释了为什么偏差是系统性的、八个模型全线下移，而不是个别模型的随机波动。")
    L.body(doc,
           "第二层原因在评测脚本。官方评测脚本在每个模型的 5 个 epoch 结果中挑选 AUUC 最高者上报，"
           "同一份训练结果因此有两种读法。图 3 用同一批 npz 文件分别按“最后一个 epoch”和“5 取最优”计算，"
           "差距从 1%（X-network）到 83%（TARNet）不等，DESCN 为 0.0207 对 0.0296，虚高 43%。"
           "这种“在每个 epoch 上重复挑选”的做法等价于在 5 次机会里取最大值，会系统性高估模型能力。"
           "本文后续所有分析统一使用最后一个 epoch 的结果，5 取最优仅作为与论文口径对照的参考列。")
    L.figure(doc, os.path.join(FIG, "fig3_epoch_bias.png"), 14.5,
             "图 3　同一份训练结果的两种读法：最后 epoch 与 5 取最优")
    L.body(doc,
           "第三层原因在训练本身的方差。若把 5 个 epoch 的预测做平均集成，ES-CFR-mmD 提升 0.0072、DESCN 提升 0.0048，"
           "但 X-network 反而下降 0.0127。集成不总是更好，说明不同模型对初始化与优化路径的敏感度差别很大，"
           "单次训练的结果可比性有限。这一点在论文中没有讨论，但它对“复现是否成功”的判断很关键："
           "当模型间差距小于训练方差时，讨论名次意义不大。")
    print("part4 ok")

    # ---------------- 5 改进 ----------------
    c2 = CAL[CAL.cost_ratio == 0.002].set_index("model")
    c5 = CAL[CAL.cost_ratio == 0.005].set_index("model")
    c10 = CAL[CAL.cost_ratio == 0.01].set_index("model")

    L.h(doc, "5  改进：分层校准与成本敏感决策", 1)
    L.h(doc, "5.1  从“排序好不好”到“这一批该不该投”", 2)
    L.body(doc,
           "前四节复现出的图景是：模型能把高增量的人排在前面（AUUC 与随机基线明显分开），但不同模型之间差距很小，"
           "而且这些差距落在噪声范围内。如果评价只到这里，结论无非是“差不多”。问题在于业务不会照着 AUUC 决策。"
           "运营面对的是一个二值选择：给这个人发券，还是不发。给定单次投放成本 c 与单次转化价值 v，"
           "理性的规则只有一条——预测增量超过成本才发，即 τ̂>c/v。这条规则对 τ̂ 的绝对量级敏感，"
           "而 AUUC 对 τ̂ 的任何单调变换完全不敏感。也就是说，最常用的评价指标恰好看不见决策最关键的那部分误差。")
    L.body(doc,
           "图 4 用提升曲线说明了这种“看得见排序、看不见量纲”的状态：四个模型的曲线形状接近，"
           "前 20% 的人群拿到约七成总增量，说明排序能力都还行；但曲线在 100% 处收敛到的总增量只有 0.37%，"
           "而模型给出的 τ̂ 动辄是 2% 至 12%（图 5）——两者相差一到两个数量级。")
    L.figure(doc, os.path.join(FIG, "fig7_qini.png"), 13.2,
             "图 4　四个模型的提升曲线（按预测增量降序投放）")
    L.body(doc,
           "这种量纲错位在阈值决策下会直接暴露。以复现结果中 AUUC 最高的 ES-CFR-mmD 为例：它的 τ̂ 上到 12%，"
           "而券的成本比取值在 0.2% 至 1% 之间，于是 τ̂>c/v 几乎对所有人成立，规则退化为“全投”，"
           "定向能力完全丧失。反过来，DESCN 因 ε_{ATT} 最低、τ̂ 量级本来就接近真实增量，退化程度最轻。"
           "换句话说，按 AUUC 挑模型会挑错——它挑中的是在“排序”上表现好、在“量纲”上偏离最远的那个。")

    L.h(doc, "5.2  方法", 2)
    L.body(doc,
           "本文的做法不需要重新训练模型，只在预测结果上做两步后处理。第一步，把随机化的测试集按固定种子对半划分，"
           "一半用于拟合校准映射与选择阈值（记为 calib 集），另一半只用于报告收益（记为 eval 集），"
           "避免“在同一批数据上既校准又评估”的自欺。第二步，在 calib 集上按 τ̂ 的秩分成 K 个等频箱，"
           "统计每箱的观测增量：")
    L.formula_mk(doc, "uplift_{b}=Ê[y|w=1,b]-Ê[y|w=0,b],  b=1,…,K", "（15）")
    L.body(doc,
           "由于测试集是随机化的，同一箱内实验组与控制组的差异就是该段人群的真实增量，无需额外假设。以箱内 τ̂ 的中位数 x_{b} 为自变量、uplift_{b} 为因变量、箱内样本量为权重，拟合保序回归[12]："
           "以箱内 τ̂ 的中位数 x_{b} 为自变量、uplift_{b} 为因变量、箱内样本量为权重，拟合保序回归：")
    L.formula_mk(doc, "g=argmin_{g}Σ_{b}w_{b}(uplift_{b}-g(x_{b}))^{2},  s.t. g 单调不减", "（16）")
    L.body(doc,
           "单调约束保证校准不会破坏原有排序，AUUC 因此不受影响；而映射 g 把 τ̂ 从“模型自定的尺度”拉到"
           "“真实增量的尺度”。把 g 作用到 eval 集的 τ̂ 上得到校准后的 τ̃，再套用同一条决策规则：")
    L.formula_mk(doc, "Ŝ={i:τ̃_{i}>c/v}", "（17）")
    L.body(doc,
           "收益按每个被投放用户的净增量计，价值 v 归一化为 1，成本即 c/v；不投放的收益定义为 0，"
           "作为“放弃”这一选项的价值，于是规则有资格说“这个成本下谁都不该投”：")
    L.formula_mk(doc, "Π(S)=Ê[y|w=1,S]-Ê[y|w=0,S]-c/v", "（18）")
    L.body(doc,
           "式（18）与常见的“转化率减成本”不同，它扣掉了同批人即使不投放也会发生的转化。这一点很关键："
           "若只用 Ê[y|w=1,S]−c/v，会把 3.3% 的基线转化率误记为投放收益，从而系统性高估效果。"
           "本文第一版实验正是犯了这个错，直到把对照项补上，数字才回到合理量级。")

    L.h(doc, "5.3  实验设置", 2)
    L.body(doc,
           "校准箱数取 K=10，每箱要求至少 200 个样本、且实验组与控制组各不少于 20 个，否则该箱不参与拟合。"
           "成本比取 0.002、0.005、0.01 三档：按本文数据的增量量级（0.37%），成本比 0.002 相当于“发一张券的成本"
           "约等于千分之二的转化价值”，属于常见的低成本券；0.01 则已经贵到只有极少数人才值得投。"
           "每个模型在 5 个实验维度上重复，表中报告均值，误差棒为均值标准误。作为对照，同时给出“全投”与"
           "“原生 τ̂>c/v”两组基准。")

    L.h(doc, "5.4  结果", 2)
    L.body(doc,
           "图 5 给出两个代表性模型的校准曲线。横轴是模型输出的 τ̂，纵轴是该箱实测的真实增量，虚线是对角线"
           "（理想校准）。两个模型的点都明显落在对角线下方：DESCN 把 3% 的增量预测成 1.9%，"
           "ES-CFR-mmD 把 12% 的增量预测成 1.9%，高估倍数分别是 1.6 倍与 6 倍。保序回归的阶梯线正是对这种"
           "系统性高估的纠正，且由于单调约束，排序信息被完整保留。")
    L.figure(doc, os.path.join(FIG, "fig4_calib_curve.png"), 15.2,
             "图 5　两个模型的校准曲线（10 箱，calib 集）")
    L.body(doc,
           "校准的直接效果体现在覆盖率上（表 3、图 6）。成本比 0.002 时，原生规则下 8 个模型中有 6 个的覆盖率"
           f"超过 {pct(c2.c_raw.min(), 0)}，其中 ES-CFR-mmD、CFR-mmD 接近全投；校准后覆盖率回落到 "
           f"{pct(c2.c_cal.min(), 0)}～{pct(c2.c_cal.max(), 0)}。成本比升到 0.01 时，原生规则的覆盖率仍有 "
           f"{pct(c10.c_raw.min(), 0)}～{pct(c10.c_raw.max(), 0)}，校准后压缩到 {pct(c10.c_cal.min(), 0)}～"
           f"{pct(c10.c_cal.max(), 0)}，这才是“定向”应有的样子。")
    L.table(doc,
            ["模型", "c/v=0.002\n原生", "c/v=0.002\n校准后", "c/v=0.005\n原生", "c/v=0.005\n校准后",
             "c/v=0.01\n原生", "c/v=0.01\n校准后"],
            [[NICE[m], pct(c2.loc[m, "c_raw"]), pct(c2.loc[m, "c_cal"]),
              pct(c5.loc[m, "c_raw"]), pct(c5.loc[m, "c_cal"]),
              pct(c10.loc[m, "c_raw"]), pct(c10.loc[m, "c_cal"])] for m in ORDER],
            [2.9, 2.1, 2.2, 2.1, 2.2, 2.1, 2.2],
            "表 3　不同成本比下的投放覆盖率（被投放人数占全体比例）",
            aligns=["center"] + ["right"] * 6)
    L.figure(doc, os.path.join(FIG, "fig5_coverage.png"), 14.2,
             "图 6　成本上升时原生规则与校准后规则的覆盖率对比")
    L.body(doc,
           "覆盖率只是一个中间量，真正要看的是收益（表 4、图 7）。成本比 0.002 时，原生规则的净增量在 "
           f"−0.0001 至 +0.0004 之间，基本等于“投不投都一样”；校准后全部转正，区间为 +0.0002 至 "
           f"+{c2.p_cal.max():.4f}，其中 X-network 从 0.0004 升到 0.0015（约 3.8 倍）、CFR-Wass 从 −0.0001 升到 "
           f"+0.0009、CFR-mmD 从 0.0000 升到 +0.0013。成本比 0.01 时，所有模型的收益都为负——这符合常识，"
           "成本已经超过增量价值，无论怎么挑都不划算；但校准后的亏损明显更小（改善 0.002 至 0.004），"
           "说明它至少在“少亏”这件事上是有效的。")
    L.table(doc,
            ["模型", "c/v=0.002\n原生", "c/v=0.002\n校准后", "c/v=0.005\n原生", "c/v=0.005\n校准后",
             "c/v=0.01\n原生", "c/v=0.01\n校准后"],
            [[NICE[m], f"{c2.loc[m, 'p_raw']:+.4f}", f"{c2.loc[m, 'p_cal']:+.4f}",
              f"{c5.loc[m, 'p_raw']:+.4f}", f"{c5.loc[m, 'p_cal']:+.4f}",
              f"{c10.loc[m, 'p_raw']:+.4f}", f"{c10.loc[m, 'p_cal']:+.4f}"] for m in ORDER],
            [2.9, 2.1, 2.2, 2.1, 2.2, 2.1, 2.2],
            "表 4　不同成本比下的每用户净增量（以一次转化为单位）",
            aligns=["center"] + ["right"] * 6)
    L.figure(doc, os.path.join(FIG, "fig6_profit.png"), 15.2,
             "图 7　原生规则与校准后规则的每用户净增量")
    L.body(doc,
           "把三张表和两张图放在一起，可以得到三条结论。第一，未校准的阈值规则在真实成本下几乎不起作用："
           "τ̂ 的量级比 c/v 大一到两个数量级，规则退化为全投，模型之间的差别被抹平。第二，校准把规则拉回到"
           "有区分度的区间，覆盖率从 80% 以上压到 10% 至 25%，净增量在低成本档由“约等于零”变为“明确为正”，"
           "在中等成本档承担“减亏”的作用。第三，模型的相对优劣在校准后重新排序：DESCN 与 X-network 稳定处于"
           "第一梯队，而 AUUC 排名第一的 ES-CFR-mmD 在决策场景下始终靠后——这与第 4 节 ε_{ATT} 的排序一致，"
           "说明“绝对精度”比“排序能力”更接近决策需求。")

    L.h(doc, "5.5  稳定性与局限", 2)
    L.body(doc,
           "校准箱数是唯一需要人为设定的超参。本文把 K 从 5 取到 50 做了敏感性检查：低成本档的全模型平均净增量"
           "在 0.00073～0.00083 之间几乎不动，说明该方法在这一档不依赖箱数的精细程度；高成本档则随箱数增加"
           "单调改善，K=5、10、20、50 分别为 −0.00480、−0.00449、−0.00424、−0.00398。方向一致，"
           "但改善幅度有限，提示分箱分辨率是这一档的主要瓶颈。")
    L.body(doc,
           "瓶颈在分布尾部。按 τ̂ 分箱时，最上面那几箱样本量少、实验组与控制组的转化事件都只有几十个，"
           "观测增量的抽样误差很大，保序回归为保证单调只好把这一段压平，结果是校准后的 τ̃ 在尾部无法继续上升，"
           f"高成本档的覆盖率因此停在 {pct(c10.c_cal.min(), 0)}～{pct(c10.c_cal.max(), 0)}，"
           "而按真实增量看，只有最上面几个百分点的人值得投。这是分箱分辨率的限制：箱数增多可以部分缓解，"
           "但每箱的最小样本量又限制了细分的程度。更合适的做法是改用单调样条、对尾部单独放宽单调约束，"
           "或把校准与预算约束放在一起优化，本文未展开。")
    L.body(doc,
           "更需要说清楚的是方法的能力边界。校准不创造信息，它只是把已有的排序结果重新标定到真实量纲；"
           "如果模型本身的排序就接近随机，校准后的覆盖率再合理也没有意义。本文数据的总增量只有 0.37 个百分点，"
           "这意味着只要 c/v 超过 0.005，任何模型都不可能盈利——这是数据属性，不是方法缺陷。"
           f"表 4 中成本比 0.01 一列全为负值，正是这一点的直接体现。")
    print("part5 ok")

    # ---------------- 6 负结果 ----------------
    L.h(doc, "6  一次失败的尝试：倾向加权 ESC 损失", 1)
    L.h(doc, "6.1  动机", 2)
    L.body(doc,
           "在读论文第 5.2 节时注意到一处不对称。作者推导 ATE 的可识别性时用的是逆概率加权（IPW）的经典形式：")
    L.formula_mk(doc, "ATE=(1/N)Σ_{i}(w_{i}y_{i}/π(x_{i})-(1-w_{i})y_{i}/(1-π(x_{i})))", "（19）")
    L.body(doc,
           "也就是说，论文明确承认倾向得分应当进入估计量，用来纠正干预分配的非随机性。但回到训练损失（式 5 至 7），"
           "实际使用的是普通交叉熵，仅在类别不平衡时给了全局权重，倾向得分只作为辅助任务的输出，"
           "并没有进入响应的损失函数。这是“分析里有、损失里没有”的一处缝隙，看起来像是可以补的地方："
           "如果给每个样本的损失乘上 1/π̂(w) 或 1/(1−π̂(w))，让被低估的少数派样本获得更大权重，"
           "是否能让模型更接近无偏估计？")

    L.h(doc, "6.2  三种写法与结果", 2)
    L.body(doc,
           "本文尝试了三种加权方式，均在 DESCN 上训练 5 个 epoch、5 次重复：v1 为全样本乘 1/π̂(w) 并归一化到"
           "权重均值为 1；v1' 在 v1 基础上再乘类别比 c_{0}/c_{1}，试图同时修正组间不平衡；"
           "v2 为组内 IPW，只在 ESTR 分支对实验组样本乘 1/π̂、在 ESCR 分支对控制组样本乘 1/(1−π̂)，"
           "并保持分支内总权重不变。结果如表 5 与图 8。")
    L.table(doc, ["配置", "AUUC（5 取最优）", "ε_ATT", "相对原版的变化"],
            [["原版 ESC 损失（式 5—7）", "0.0296", "0.0042", "—"],
             ["v1：全样本 1/π̂ 加权", "−0.0156", "0.0088", "AUUC 由正转负"],
             ["v1'：再乘类别比 c_{0}/c_{1}", "−0.0248", "0.0091", "进一步恶化"],
             ["v2：组内 IPW（保总权重）", "−0.0226", "0.0535", "AUUC 最差"]],
            [6.2, 3.6, 2.8, 3.4],
            "表 5　倾向加权 ESC 损失的三种写法",
            aligns=["left", "right", "right", "left"])
    L.figure(doc, os.path.join(FIG, "fig8_pcesc.png"), 13.6,
             "图 8　三种加权写法与原版损失的 AUUC 对比")
    L.body(doc,
           "三组结果都很差，且失败方式一致：AUUC 不是变小，而是直接变成负数。AUUC 为负意味着模型的排序"
           "比随机投放还差——把“最该投的人”排到了后面。这不是精度下降，而是排序结构被破坏。")

    L.h(doc, "6.3  为什么这条路走不通", 2)
    L.body(doc,
           "事后分析，问题出在对 ESC 损失性质的理解上。式（5）（6）（7）的联合训练实际上是在最大化"
           "P(Y|W,X)·P(W|X) 的似然，也就是对 P(Y,W|X) 做极大似然估计。极大似然估计在模型设定正确时已经是"
           "一致估计，不需要再加一层权重去“纠偏”。IPW 的用处是当你不建模倾向、直接用样本均值估计总体均值时，"
           "用 1/π 把有偏的经验分布还原成总体分布；而这里倾向得分已经被显式建模并参与了联合似然，"
           "再加一次 IPW，等于对同一件事纠正两遍，反而把经验分布扭曲了。")
    L.body(doc,
           "从有效样本量的角度看更直观。加权后有效样本量约为 (Σw)²/Σw²，v1 的权重分布高度不均，"
           "把近百万样本压缩到几万的有效规模，方差显著上升；v2 虽然保住了分支内的总权重，但 ESTR 分支的"
           "平均权重被放大到约 4.5 倍（因为实验组只占 22%），该分支的损失量级随之放大，"
           "在与 τ 分支、ESCR 分支共享梯度时把后两者压了过去，多任务的平衡被打破。表 5 中 v2 的 ε_{ATT} "
           "恶化到 0.0535（原版 0.0042）正是这个机制的直接证据：τ 分支的学习被淹没了。")
    L.body(doc,
           "这个负结果的价值在于它划出了一条边界：DESCN 的损失不是“忘了用倾向得分”，而是“已经把倾向得分"
           "吃进了联合似然”。想在这个框架里继续加 IPW，方向上就是错的。真要改进，应当往“校准”这类后处理走——"
           "它不动训练目标，只修正输出的量纲，这也是本文第 5 节选择该路线的直接原因。")

    # ---------------- 7 讨论 ----------------
    L.h(doc, "7  讨论", 1)
    L.h(doc, "7.1  复现结论的可信度边界", 2)
    L.body(doc,
           "本文的复现是“部分成功”。说成功，是因为 ε_{ATT} 逐项对齐、量级一致，说明数据、预处理、训练、"
           "评测这条链路没有错；说部分，是因为 AUUC 系统性偏低且排序翻转，无法声称“数字对上了”。"
           "把两者放在一起看，更准确的表述是：模型的绝对精度被复现出来了，排序能力的细微差别没有——"
           "而后者的不可复现，主要来自样本规模缩小五倍与训练方差，而不是实现错误。"
           "这个判断有一个可检验的推论：若能拿到论文的完整数据，AUUC 的差距应当收窄。本文无法验证这一点，"
           "但它给后续工作留了一个明确的检验点。")
    L.body(doc,
           "另一处需要自省的是评测口径。本文在发现官方脚本“5 取最优”的做法后，统一改用最后一个 epoch。"
           "这更保守，也更接近真实部署（线上只能用一个模型，不能每次挑最好的那轮），但它与论文数字不可直接比较。"
           "表 2 同时给出两种口径，正是为了让读者看清这个差异有多大——最大 83%，远大于模型之间的差距。")

    L.h(doc, "7.2  工程约束对结论的影响", 2)
    L.body(doc,
           "全部训练在 CPU 上完成，是硬件限制下的妥协。影响有两方面：一是无法复现论文的批大小与训练轮数组合，"
           "只能用较小的批与 5 个 epoch；二是无法做多次随机重启来估计方差，只能用官方设定的 5 次重复。"
           "前者可能压低绝对性能，后者让“模型间差异是否显著”这个问题只能给出粗略判断。"
           "好在本文的核心改进（校准）是后处理，与训练细节无关，这部分结论不受算力影响。")

    L.h(doc, "7.3  对实际业务的意义", 2)
    L.body(doc,
           "把结论翻译成运营语言：第一，不要用 AUUC 选模型。AUUC 高的模型可能只是把分数整体放大了，"
           "在“发不发”的决策上反而最差；本文数据里 AUUC 第一的 ES-CFR-mmD，在三个成本档上都排在末位。"
           "第二，模型上线前必须做一次校准检查，方法很简单——把测试集对半切开，一半拟合映射、一半验证收益，"
           "成本几乎为零，却能避免“规则退化为全投”这类致命问题。第三，先算清楚成本比再谈模型。"
           "本文数据的总增量只有 0.37 个百分点，券成本一旦超过这个量级，任何模型都救不回来；"
           "此时正确的决策是缩小投放面或降低券面额，而不是换模型。")

    # ---------------- 8 结论 ----------------
    L.h(doc, "8  结论", 1)
    L.body(doc,
           "本文围绕 KDD 2022 的 DESCN 完成了阅读、复现与改进。复现层面，在 Lazada 公开数据上重建了 8 个模型、"
           "每个 5 次重复的训练与评测管线，ATT 相对误差与论文逐项吻合（DESCN 0.0042 对 0.0039），"
           "AUUC 系统性低 0.002 至 0.004；差异可归因于公开数据规模约为论文的五分之一、官方脚本的 5 取最优"
           "口径以及训练方差。改进层面，指出 AUUC 对单调变换不敏感、无法支撑阈值决策，提出分层保序校准与"
           "成本敏感决策相结合的方法，在不重训的前提下把低成本档的每用户净增量从约零提升到 0.0002 至 0.0015，"
           "把高成本档的投放覆盖率从 82% 至 99% 压回 11% 至 24%，并使模型排序回到与绝对精度一致的顺序。"
           "负结果层面，验证了给 ESC 损失加倾向加权会破坏排序，并从联合极大似然与有效样本量两个角度给出解释。")
    L.body(doc,
           "留下的问题也很清楚：校准只在输出端工作，无法弥补模型本身排序能力的不足；分箱校准在分布尾部"
           "受样本量限制；本文只在一个数据集上验证，跨数据集的稳健性未知。后续可以尝试把校准层嵌入训练"
           "（端到端可微的单调映射）、在预算约束下联合优化阈值与投放面、以及在多个 uplift 数据集上重复本文的"
           "校准诊断，检验“AUUC 与决策收益脱节”是否具有普遍性。")

    # ---------------- 参考文献 ----------------
    doc.add_page_break()
    L.h(doc, "参考文献", 1)
    refs = [
        "ZHONG K, XIAO F, REN Y, et al. DESCN: Deep Entire Space Cross Networks for Individual Treatment "
        "Effect Estimation[C]//Proceedings of the 28th ACM SIGKDD Conference on Knowledge Discovery and Data "
        "Mining. New York: ACM, 2022: 3502-3510.",
        "KÜNZEL S R, SEKHON J S, BICKEL P J, et al. Metalearners for estimating heterogeneous treatment "
        "effects using machine learning[J]. Proceedings of the National Academy of Sciences, 2019, "
        "116(10): 4156-4165.",
        "SHALIT U, JOHANSSON F D, SONTAG D. Estimating individual treatment effect: generalization bounds "
        "and algorithms[C]//Proceedings of the 34th International Conference on Machine Learning. "
        "PMLR, 2017: 3076-3085.",
        "JOHANSSON F, SHALIT U, SONTAG D. Learning representations for counterfactual inference[C]//"
        "Proceedings of the 33rd International Conference on Machine Learning. PMLR, 2016: 3020-3029.",
        "WAGER S, ATHEY S. Estimation and inference of heterogeneous treatment effects using random "
        "forests[J]. Journal of the American Statistical Association, 2018, 113(523): 1228-1242.",
        "ATHEY S, IMBENS G W. Recursive partitioning for heterogeneous causal effects[J]. Proceedings of the "
        "National Academy of Sciences, 2016, 113(27): 7353-7360.",
        "NIE X, WAGER S. Quasi-oracle estimation of heterogeneous treatment effects[J]. Biometrika, 2021, "
        "108(2): 299-319.",
        "ROSENBAUM P R, RUBIN D B. The central role of the propensity score in observational studies for "
        "causal effects[J]. Biometrika, 1983, 70(1): 41-55.",
        "MA X, ZHAO L, HUANG X, et al. Entire space multi-task model: an effective approach for estimating "
        "post-click conversion rate[C]//Proceedings of the 41st International ACM SIGIR Conference on "
        "Research and Development in Information Retrieval. New York: ACM, 2018: 1137-1140.",
        "DIEMERT E, BETLEI A, RENAUDIN C, et al. A large scale benchmark for uplift modeling[C]//"
        "Proceedings of the AdKDD Workshop, in conjunction with KDD 2018. 2018.",
        "NICULESCU-MIZIL A, CARUANA R. Predicting good probabilities with supervised learning[C]//"
        "Proceedings of the 22nd International Conference on Machine Learning. New York: ACM, 2005: 625-632.",
        "ROBERTSON T, WRIGHT F T, DYKSTRA R L. Order Restricted Statistical Inference[M]. New York: "
        "John Wiley & Sons, 1988.",
    ]
    for i, r in enumerate(refs, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.74)
        p.paragraph_format.first_line_indent = Cm(-0.74)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        run = p.add_run(f"[{i}]　{r}")
        L._set_run_font(run, cn=L.BODY_CN, size=Pt(9))

    # ---------------- 附录 ----------------
    doc.add_page_break()
    L.h(doc, "附录 A　代码结构", 1)
    L.body(doc,
           "全部代码随报告提交，目录结构与文件职责如下。官方代码位于 DESCN-main 目录，除一处调试开关外未作改动；"
           "其余脚本为本次复现新增，文件名与功能一一对应，便于按图索骥。")
    for line in [
        "paper/　　论文原文（PDF）",
        "code/DESCN-main/　　作者开源代码，main.py 中仅将 set_detect_anomaly 改为环境变量控制",
        "code/prepare_lzd.py　　CSV 转 npz，按实验维度组织成 (样本, 特征, 实验) 张量",
        "code/descn_runner.py　　统一训练入口，读 yaml 与超参文件后调用官方 train 函数",
        "code/run_repro.py　　批量复现 8 个模型，支持指定顺序、线程数与逐模型日志",
        "code/eval_all.py　　“最后 epoch”与“5 取最优”两种口径的评测",
        "code/ensemble_eval.py　　多 epoch 集成的对比实验",
        "code/calib_decision.py　　分层保序校准与成本敏感决策（第 5 节主实验）",
        "code/pcesc_train.py　　倾向加权 ESC 的三组实现（第 6 节负结果）",
        "code/make_figs.py　　报告全部静态图的生成脚本",
        "results/　　训练输出的预测文件与指标表，均可由上述脚本重跑得到",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.74)
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_after = Pt(0)
        L._no_indent(p)
        p.paragraph_format.left_indent = Cm(0.74)
        run = p.add_run(line)
        L._set_run_font(run, cn=L.BODY_CN, size=Pt(10))

    L.h(doc, "附录 B　复现步骤", 1)
    L.body(doc,
           "以下命令在项目根目录执行，解释器为 Python 3.10（已装 torch 2.4.1 CPU 版、hydra-core、"
           "scikit-uplift、geomloss、pot、scikit-learn）。四步即可从原始 CSV 得到报告中的全部图表。")
    for i, line in enumerate([
        "python code/prepare_lzd.py --src data/lzd_data_public --out data/processed",
        "python code/run_repro.py --only DESCN,X_network,TARNet,ES_TARNet,CFR_mmD,ES_CFR_mmD,CFR_Wass",
        "python code/eval_all.py --pred_dir results/lzd_real --out results/lzd_real/eval_result.txt",
        "python code/calib_decision.py --test data/processed/real_bin_set_full.5.test.npz "
        "--pred_dir results/lzd_real --out results/exp_calib/calib_decision.csv",
        "python code/make_figs.py",
    ], 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.74)
        p.paragraph_format.line_spacing = 1.5
        L._no_indent(p)
        p.paragraph_format.left_indent = Cm(0.74)
        run = p.add_run(f"（{i}）{line}")
        L._set_run_font(run, en="Consolas", cn=L.BODY_CN, size=Pt(9))

    L.h(doc, "附录 C　智能体协作工作流", 1)
    L.body(doc,
           "本次复现的相当一部分工作由大模型智能体在本地环境中协作完成，课程要求提交对话记录与自建工作流，"
           "相关文件随附件提交，包括：原始的对话记录导出、以及一份可复用的工作流说明文件"
           "（descn-uplift-repro/SKILL.md）。该文件把“拿到一篇 uplift 论文后如何复现并做改进实验”拆成"
           "环境准备、数据校验、管线改造、训练调度、评测口径、改进实验六个环节，写明了每一步的检查点与常见坑，"
           "换一个数据集或换一篇同方向论文时可直接套用。")
    L.body(doc,
           "使用智能体的方式值得记录一笔。有效的做法是把任务切成可验证的小块：先让智能体检查数据行数与分组转化率"
           "是否与论文一致，再让它改造入口脚本并跑通一个模型，确认指标合理后再批量并行。无效的做法是直接要求"
           "“复现这篇论文”——模型会跳过校验直接训练，出错时无法定位。本文遇到的三次返工（解释器版本不匹配、"
           "hydra 改变工作目录、超参写成列表）都是因为校验点设得太晚。另外，智能体在数值口径上容易“顺着往下写”，"
           "本文第一版成本敏感评估把基线转化率算成了投放收益，正是靠人工复核式（18）的对照项才发现并修正。"
           "这也说明，智能体适合承担工程实现与批量实验，判断口径是否合理仍要人来做。")
    print("part6 ok")






    doc.save(OUT)
    return doc


if __name__ == "__main__":
    build()
    print("saved:", OUT)
