#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import sys
from typing import Dict


def recommend_table_action_heuristic(change: object) -> str:
    created_columns = getattr(change, "created_columns", []) or []
    added_columns = getattr(change, "added_columns", []) or []
    modified_columns = getattr(change, "modified_columns", []) or []
    dropped_columns = getattr(change, "dropped_columns", []) or []
    indexes = getattr(change, "indexes", []) or []

    if created_columns:
        return "写"
    if added_columns or modified_columns or dropped_columns:
        return "读写"
    if indexes:
        return "读"
    return ""


def ask_table_actions(
    changes: Dict[str, object],
    *,
    default_recommended: bool,
    recommended_actions: Dict[str, str],
) -> Dict[str, str]:
    if not changes:
        raise SystemExit("未解析到候选表，无法执行 `--ask`（请先补齐 schema-migration.sql 的 DDL 或关闭严格模式）。")
    if not sys.stdin.isatty():
        raise SystemExit("非交互环境下不能使用 `--ask`（需要 TTY 进行追问）。")

    options = {
        "rw": "读写",
        "r": "读",
        "w": "写",
        "ref": "依赖引用",
        "out": "不涉及",
        "skip": "",
        "": "",
    }

    print("")
    print("追问（表级别动作）：")
    print("- 输入 `rw/r/w/ref/out` 选择动作。")
    print("- 推荐值仅为脚本基于输入的启发式建议，最终口径以你确认的“最小数据契约”为准。")
    if default_recommended:
        print("- 回车：采用“推荐值”。")
    else:
        print("- 回车：保持“待确认”。")
    print("")

    actions: Dict[str, str] = {}
    for table in sorted(changes.keys()):
        rec = (recommended_actions or {}).get(table) or recommend_table_action_heuristic(changes[table])
        rec_hint = f"推荐={rec}" if rec else "推荐=无"
        answer = input(f"表 `{table}` 动作？[rw/r/w/ref/out] ({rec_hint}) ").strip().lower()
        if answer not in options:
            raise SystemExit(f"非法输入：{answer}（仅支持 rw/r/w/ref/out 或回车跳过）")
        if not answer and default_recommended and rec:
            actions[table] = rec
            continue
        label = options.get(answer) or ""
        if label:
            actions[table] = label
    return actions

