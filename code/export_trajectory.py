# -*- coding: utf-8 -*-
"""把会话轨迹（jsonl）整理成可读的对话记录 Markdown，供课程附件提交。"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 仅重跑时需要：把 AGENT_SESSION_DIR 设为包含 system/trajectory.jsonl 的会话目录
WS = os.environ.get("AGENT_SESSION_DIR", "")
SRC = os.path.join(WS, "system", "trajectory.jsonl")
OUT = os.path.join(ROOT, "attachments", "对话记录", "agent对话记录.md")

if not WS or not os.path.isfile(SRC):
    raise SystemExit("请先设置环境变量 AGENT_SESSION_DIR，指向包含 system/trajectory.jsonl 的会话目录")

os.makedirs(os.path.dirname(OUT), exist_ok=True)


def clip(s, n=700):
    s = re.sub(r"\s+", " ", str(s)).strip()
    return s if len(s) <= n else s[:n] + f" …（原文 {len(s)} 字符，已截断）"


lines = []
with open(SRC, encoding="utf-8") as f:
    for ln in f:
        try:
            lines.append(json.loads(ln))
        except Exception:
            pass

out = ["# 智能体协作对话记录", "",
       "本文件由会话轨迹自动整理，保留了用户指令、模型说明、工具调用与关键输出（长输出截断）。",
       f"共 {len(lines)} 条记录。", "", "---", ""]

idx = 0
for d in lines:
    role = d.get("role")
    content = (d.get("content") or "").strip()
    if role == "user":
        idx += 1
        out.append(f"## 用户 · 第 {idx} 轮")
        out.append("")
        out.append(content)
        out.append("")
    elif role == "assistant":
        if content:
            out.append("**助手：**")
            out.append("")
            out.append(content)
            out.append("")
        tcs = d.get("tool_calls")
        if tcs:
            try:
                tcs = json.loads(tcs) if isinstance(tcs, str) else tcs
            except Exception:
                tcs = []
            for tc in tcs:
                fn = tc.get("function", {})
                name = fn.get("name", "?")
                args = fn.get("arguments", "")
                if isinstance(args, dict):
                    args = json.dumps(args, ensure_ascii=False)
                out.append(f"> 调用工具 `{name}`：`{clip(args, 320)}`")
                out.append("")
    elif role == "tool":
        out.append(f"工具返回：{clip(content, 400)}")
        out.append("")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print("saved", OUT, round(os.path.getsize(OUT) / 1024), "KB")
