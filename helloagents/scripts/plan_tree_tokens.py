#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import re
from typing import Dict, List, Set, Tuple

from validate_package import REQ_TOKEN_RE, WRITE_SCOPE_PLACEHOLDERS


TRACE_TOKEN_SPLIT_RE = re.compile(r"[|,]")


def split_trace_tokens(trace_id: str) -> List[str]:
    """将 traceId 拆成 token 列表（按 | 或 , 分隔）。

    约束：
    - 若 traceId 为空或为占位符（如 `[?]` / `TBD`），返回空列表
    - token 去首尾空白，去掉空 token
    """
    raw = (trace_id or "").strip()
    if not raw or raw in WRITE_SCOPE_PLACEHOLDERS:
        return []
    return [t.strip() for t in TRACE_TOKEN_SPLIT_RE.split(raw) if (t or "").strip()]


def parse_trace_id(
    trace_id: str, *, req_by_num: Dict[int, str]
) -> Tuple[List[str], List[str], List[str], str, List[str], str, List[str]]:
    """解析 traceId，提取：
    - req_ids：命中 HA_REQ_LIST 的 REQ-*（按 traceId 中出现顺序去重）
    - unknown_req_tokens：看起来是 REQ-* 但不在 HA_REQ_LIST 的 token（按出现顺序去重）
    - anchor_tokens：除 REQ-* 之外的 token（统一大写，按出现顺序去重）

    同时给出主/辅：
    - primary_req, extra_reqs
    - primary_anchor, extra_anchors
    """
    tokens = split_trace_tokens(trace_id)

    req_ids: List[str] = []
    unknown_req_tokens: List[str] = []
    anchor_tokens: List[str] = []

    seen_req: Set[str] = set()
    seen_unknown: Set[str] = set()
    seen_anchor: Set[str] = set()

    for token in tokens:
        m = REQ_TOKEN_RE.match(token)
        if m:
            num = int(m.group("num") or "0")
            rid = req_by_num.get(num)
            if rid:
                key = rid.upper()
                if key not in seen_req:
                    seen_req.add(key)
                    req_ids.append(key)
            else:
                # 若缺失 req_by_num（例如未找到 HA_REQ_LIST），仍保留 token 作为可展示的 REQ 分组
                fallback = f"REQ-{num:03d}"
                if req_by_num:
                    if fallback not in seen_unknown:
                        seen_unknown.add(fallback)
                        unknown_req_tokens.append(fallback)
                else:
                    if fallback not in seen_req:
                        seen_req.add(fallback)
                        req_ids.append(fallback)
            continue

        anchor = token.strip().upper()
        if not anchor or anchor in WRITE_SCOPE_PLACEHOLDERS:
            continue
        if anchor not in seen_anchor:
            seen_anchor.add(anchor)
            anchor_tokens.append(anchor)

    primary_req = req_ids[0] if req_ids else ""
    extra_reqs = req_ids[1:] if len(req_ids) > 1 else []
    primary_anchor = anchor_tokens[0] if anchor_tokens else ""
    extra_anchors = anchor_tokens[1:] if len(anchor_tokens) > 1 else []
    return (
        req_ids,
        unknown_req_tokens,
        anchor_tokens,
        primary_req,
        extra_reqs,
        primary_anchor,
        extra_anchors,
    )

