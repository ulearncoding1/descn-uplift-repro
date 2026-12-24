# -*- coding: utf-8 -*-
"""PS-ESC: 用倾向加权的 ESC 损失改进 DESCN（本报告的算法改进点）。

问题：DESCN 的 ESTR/ESCR 两项损失用"全局类别平衡"权重
        w_i = t_i/(2p̄) + (1-t_i)/(2(1-p̄))
去拟合 E[y·t|x] 与 E[y·(1-t)|x]。这个权重只修正"总体里两组人数不等"，
不修正"每个样本所在区域的处理概率不同"。而 ESC 分解的初衷是在**整个样本空间**上
学 response，两者并不一致：在高倾向区（π→1）样本几乎全是 t=1，损失被这部分主导，
低倾向区反之，导致 h1/h0 在各自样本稀薄的区域外推。

改进：把 ESC 两项的样本权重换成自归一化逆倾向权重（self-normalized IPW, Hajek）
        estr:  w_i = [1/π̂_i] / mean(1/π̂)         ,  π̂ 截断到 [pi_clip, 1-pi_clip]
        escr:  w_i = [1/(1-π̂_i)] / mean(1/(1-π̂))
即把"拟合观测混合分布"改成"拟合干预后的人群分布"，与 ESC 在全体样本上学 response
的目标对齐。π̂ 来自网络自带的 propensity 分支，训练时 detach，避免权重项反传
把 π̂ 推向极端（这是 IPW 类的常见做法）。

其余部分（结构、优化器、学习率、epoch、batch、随机种子）与官方 main.py 完全一致，
这样 "loss=official" 跑出来的结果可以直接和 REPRO_DESCN 对齐，作为对照基线。

用法：
    python pcesc_train.py --loss snip --pi_clip 0.05 --model_name PSESC_c05 \
        --train ... --test ... --pred_dir ... --epochs 5 --n_exp 5
"""
import argparse
import os
import random
import sys

import numpy as np
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
DESCN_DIR = os.path.join(HERE, "DESCN-main")
sys.path.insert(0, DESCN_DIR)

from model.models import ShareNetwork, PrpsyNetwork, Mu1Network, Mu0Network, TauNetwork, ESX  # noqa: E402
from model.dataset import ESXDataset  # noqa: E402


def seed_torch(seed=2):
    random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def load_data(path):
    d = np.load(path, allow_pickle=True)
    data = {"x": d["x"], "t": d["t"], "yf": d["yf"]}
    data["e"] = d["e"] if "e" in d.files else np.zeros_like(d["yf"])
    data["dim"] = data["x"].shape[1]
    return data


def build_model(dim, cfg, device):
    share = ShareNetwork(input_dim=dim, share_dim=cfg["share_dim"], base_dim=cfg["base_dim"],
                         cfg=cfg, device=device)
    return ESX(PrpsyNetwork(cfg["base_dim"], cfg=cfg),
               Mu1Network(cfg["base_dim"], cfg=cfg),
               Mu0Network(cfg["base_dim"], cfg=cfg),
               TauNetwork(cfg["base_dim"], cfg=cfg),
               share, cfg, device)


class CfgObj(dict):
    """让 dict 支持 cfg.key 访问（官方 models.py 用的是属性访问）。"""

    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k)


def compute_loss(out, y, t, e, cfg, loss_type):
    (p_prpsy_logit, p_estr, p_escr, p_tau_logit, mu1_logit, mu0_logit,
     p_prpsy, p_mu1, p_mu0, p_h1, p_h0, shared_h) = out

    keep = ~e.bool()
    y, t = y[keep], t[keep]
    p_prpsy_logit = p_prpsy_logit[keep]
    p_estr, p_escr = p_estr[keep], p_escr[keep]
    p_h1, p_h0 = p_h1[keep], p_h0[keep]
    mu1_logit, mu0_logit, p_tau_logit = mu1_logit[keep], mu0_logit[keep], p_tau_logit[keep]

    p_t = t.mean().item() if t.numel() else 0.5
    wt = t / (2 * p_t)
    wc = (1 - t) / (2 * (1 - p_t))
    w_global = wt + wc

    # propensity loss（与原实现一致：pos_weight = 1/(2 p̄)）
    prpsy_loss = cfg["prpsy_w"] * F.binary_cross_entropy_with_logits(
        p_prpsy_logit, t, pos_weight=torch.tensor(1.0 / (2 * p_t)))

    if loss_type == "official":
        estr_loss = cfg["escvr1_w"] * F.binary_cross_entropy(p_estr, y * t, weight=w_global)
        escr_loss = cfg["escvr0_w"] * F.binary_cross_entropy(p_escr, y * (1 - t), weight=w_global)
    elif loss_type == "snip":
        # 正确的逆倾向加权：权重只作用在该项对应的那个组上
        #   ESTR 项估计的是 E[y|do(t=1)]，只能用 t=1 的样本，按 1/π̂ 加权
        #   ESCR 项估计的是 E[y|do(t=0)]，只能用 t=0 的样本，按 1/(1-π̂) 加权
        pi = torch.sigmoid(p_prpsy_logit).detach().clamp(cfg["pi_clip"], 1 - cfg["pi_clip"])
        w1_raw = torch.where(t > 0.5, 1.0 / pi, torch.zeros_like(pi))
        w0_raw = torch.where(t > 0.5, torch.zeros_like(pi), 1.0 / (1 - pi))
        w1 = w1_raw / w1_raw.sum().clamp(min=1e-8) * w1_raw.numel()
        w0 = w0_raw / w0_raw.sum().clamp(min=1e-8) * w0_raw.numel()
        estr_loss = cfg["escvr1_w"] * F.binary_cross_entropy(p_estr, y * t, weight=w1)
        escr_loss = cfg["escvr0_w"] * F.binary_cross_entropy(p_escr, y * (1 - t), weight=w0)
    elif loss_type == "snipw":
        # 保尺度版：保留官方的组内平均权重，只重排组内的样本分布。
        # 这样做才是一个干净的消融——两组的总权重和官方完全一致，
        # 变化的只有"组内谁更重要"：倾向于低倾向样本（那些反常规的个体）。
        pi = torch.sigmoid(p_prpsy_logit).detach().clamp(cfg["pi_clip"], 1 - cfg["pi_clip"])
        mt, mc = t > 0.5, t <= 0.5
        inv1 = torch.where(mt, 1.0 / pi, torch.zeros_like(pi))
        inv1 = inv1 / inv1[mt].mean().clamp(min=1e-8)
        inv0 = torch.where(mc, 1.0 / (1 - pi), torch.zeros_like(pi))
        inv0 = inv0 / inv0[mc].mean().clamp(min=1e-8)
        w1 = wt * inv1
        w0 = wc * inv0
        estr_loss = cfg["escvr1_w"] * F.binary_cross_entropy(p_estr, y * t, weight=w1)
        escr_loss = cfg["escvr0_w"] * F.binary_cross_entropy(p_escr, y * (1 - t), weight=w0)
    elif loss_type == "naive":
        # 反例：对两组都用 1/π̂ 加权（不区分该样本实际属于哪一组），用作消融对照
        pi = torch.sigmoid(p_prpsy_logit).detach().clamp(cfg["pi_clip"], 1 - cfg["pi_clip"])
        w1 = (1.0 / pi)
        w1 = w1 / w1.mean()
        w0 = (1.0 / (1 - pi))
        w0 = w0 / w0.mean()
        estr_loss = cfg["escvr1_w"] * F.binary_cross_entropy(p_estr, y * t, weight=w1)
        escr_loss = cfg["escvr0_w"] * F.binary_cross_entropy(p_escr, y * (1 - t), weight=w0)
    else:
        raise ValueError(loss_type)

    # cross 两项：只在各自观测到的组上算
    mt, mc = t.bool(), ~t.bool()
    mu1hat = torch.sigmoid(mu0_logit + p_tau_logit)
    mu0hat = torch.sigmoid(mu1_logit - p_tau_logit)
    cross_tr = cfg["mu1hat_w"] * F.binary_cross_entropy(mu1hat[mt], y[mt])
    cross_cr = cfg["mu0hat_w"] * F.binary_cross_entropy(mu0hat[mc], y[mc])

    total = prpsy_loss + estr_loss + escr_loss + cross_tr + cross_cr
    return total, {"prpsy": prpsy_loss.item(), "estr": estr_loss.item(),
                   "escr": escr_loss.item(), "cross_tr": cross_tr.item(),
                   "cross_cr": cross_cr.item()}


@torch.no_grad()
def predict_tau(model, x, t_obs, batch_size=20000):
    model.eval()
    taus, pyfs = [], []
    for i in range(0, x.shape[0], batch_size):
        out = model(x[i:i + batch_size])
        p_h1, p_h0 = out[9].reshape(-1), out[10].reshape(-1)
        taus.append((p_h1 - p_h0))
        tt = torch.from_numpy(t_obs[i:i + batch_size]).float()
        pyfs.append(p_h1 * tt + p_h0 * (1 - tt))
    return torch.cat(taus).cpu().numpy(), torch.cat(pyfs).cpu().numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--pred_dir", required=True)
    ap.add_argument("--model_name", required=True)
    ap.add_argument("--loss", default="snip", choices=["official", "snip", "snipw", "naive"])
    ap.add_argument("--pi_clip", type=float, default=0.05)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--n_exp", type=int, default=5)
    ap.add_argument("--batch_size", type=int, default=5000)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--l2", type=float, default=1e-3)
    ap.add_argument("--share_dim", type=int, default=128)
    ap.add_argument("--base_dim", type=int, default=64)
    ap.add_argument("--do_rate", type=float, default=0.1)
    ap.add_argument("--val_rate", type=float, default=0.2)
    ap.add_argument("--threads", type=int, default=10)
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args()

    if args.threads:
        torch.set_num_threads(args.threads)
    device = args.device
    os.makedirs(args.pred_dir, exist_ok=True)

    cfg = CfgObj(
        share_dim=args.share_dim, base_dim=args.base_dim, do_rate=args.do_rate,
        normalization="divide", BatchNorm1d="true",
        prpsy_w=0.5, escvr1_w=0.5, escvr0_w=1.0, mu1hat_w=1.0, mu0hat_w=0.5,
        pi_clip=args.pi_clip,
    )

    print("loading ...", flush=True)
    tr = load_data(args.train)
    te = load_data(args.test)
    dim = tr["dim"]

    x_te = torch.from_numpy(te["x"][:, :, 0]).float()   # 测试集各 exp 相同，取第 0 个即可
    p_tau_all = np.zeros((te["yf"].shape[0], args.n_exp, args.epochs), dtype=np.float32)
    p_yf_all = np.zeros_like(p_tau_all)
    loss_hist = np.zeros((args.n_exp, args.epochs))

    seed_torch(2)
    for i_exp in range(args.n_exp):
        x = tr["x"][:, :, i_exp]
        yf = tr["yf"][:, i_exp]
        t = tr["t"][:, i_exp]
        e = tr["e"][:, i_exp]

        n = len(yf)
        n_valid = int(args.val_rate * n)
        perm = np.random.permutation(range(n))
        I_train = perm[:n - n_valid]

        model = build_model(dim, cfg, device)
        opt = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.l2)
        sched = torch.optim.lr_scheduler.StepLR(opt, step_size=1, gamma=0.95)

        ds = ESXDataset(x[I_train], yf[I_train], t[I_train], e[I_train])
        loader = torch.utils.data.DataLoader(ds, batch_size=args.batch_size, shuffle=True)

        for epoch in range(args.epochs):
            model.train()
            tot = 0.0
            nb = 0
            for xb, tb, yb, eb in loader:
                if yb.reshape(-1).shape[0] < args.batch_size:
                    continue
                xb = xb.to(device)
                tb = tb.to(device).unsqueeze(1)
                yb = yb.to(device).unsqueeze(1)
                eb = eb.to(device).unsqueeze(1)
                out = model(xb)
                loss, _ = compute_loss(out, yb, tb, eb, cfg, args.loss)
                opt.zero_grad()
                loss.backward()
                opt.step()
                tot += loss.item()
                nb += 1
            sched.step()
            loss_hist[i_exp, epoch] = tot / max(nb, 1)

            tau, pyf = predict_tau(model, x_te, te["t"][:, 0])
            p_tau_all[:, i_exp, epoch] = tau
            p_yf_all[:, i_exp, epoch] = pyf
            print("exp {} epoch {} loss {:.4f}".format(i_exp, epoch, loss_hist[i_exp, epoch]), flush=True)

    path = os.path.join(args.pred_dir, "{}_test_result.test.npz".format(args.model_name))
    np.savez(path, p_tau=p_tau_all, p_yf=p_yf_all,
             p_ycf=p_yf_all, p_prpsy=p_yf_all,
             loss=loss_hist.reshape(-1, 1, args.n_exp).transpose(2, 1, 0), val=[])
    print("saved:", path, flush=True)


if __name__ == "__main__":
    main()

