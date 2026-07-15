#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HelloAgents v9 - Codex adapter installer（developer_instructions 注入器）。

目标：
- 给主代理提供“路由顺序 + 并行口径 + 工具边界”的最小指令块；
- 保守合并：若用户已存在 developer_instructions，不覆盖，只追加一个带 marker 的段落。
"""

from __future__ import annotations

import re
from pathlib import Path

MARKERS = (
    "【强制】HelloAgents v9（Codex）主代理约定：",
    "【强制】multi_agent 自动编排（HelloAgents v9 research 口径，可选）：",
    "【强制】HelloAgents v9 并行执行口径（主代理）：",
    "【默认】GitNexus 为代码索引与语义分析唯一主路径；会话命中 GitNexus 场景时先执行 `gitnexus-index-guard` 检测索引状态。",
)

_FULL_SNIPPET_EXAMPLE = (
    Path(__file__).resolve().parent.parent / "examples" / "developer-instructions-helloagents-v9-main.example.toml"
)


def _load_full_snippet_body() -> str:
    text = _FULL_SNIPPET_EXAMPLE.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.search(r'(?ms)^\s*developer_instructions\s*=\s*"""\n(.*?)\n"""\s*', text)
    if not m:
        raise RuntimeError(f"无法从示例文件解析 developer_instructions：{_FULL_SNIPPET_EXAMPLE}")
    return m.group(1).rstrip("\n")


def upsert_developer_instructions(config_text: str) -> str:
    m = re.search(r'(?s)(^developer_instructions\s*=\s*"""\n)(.*?)(\n"""\s*\n?)', config_text, re.M)
    if not m:
        snippet_body = _load_full_snippet_body()
        snippet = f'developer_instructions = """\n{snippet_body}\n"""\n'
        sep = "" if config_text.endswith("\n") else "\n"
        return config_text + sep + "\n" + snippet

    prefix, body, suffix = m.group(1), m.group(2), m.group(3)
    if any(marker in body for marker in MARKERS):
        return config_text

    snippet_body = _load_full_snippet_body()
    updated_body = f"{snippet_body}\n\n{body.rstrip()}"
    return config_text[: m.start()] + prefix + updated_body + suffix + config_text[m.end() :]
