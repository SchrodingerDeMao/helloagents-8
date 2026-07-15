#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import re
import sys
from typing import Dict, Iterable, List, Tuple

from draft_ssot_requirements_extract import ReqCandidate, is_placeholder_candidate, normalize_key


def suggest_splits(text: str) -> List[str]:
    v = (text or "").strip()
    if not v:
        return []

    if "包括：" in v or "包括:" in v:
        tail = v.split("包括", 1)[-1]
        parts = re.split(r"[；;]", tail)
        items = [p.strip(" ：:，,。.") for p in parts if p.strip()]
        return [i for i in items[:5] if i]

    m = re.search(r"\b([A-Za-z0-9]+)\s*/\s*([A-Za-z0-9]+)\s*/\s*([A-Za-z0-9]+)\b", v)
    if m:
        return [m.group(1), m.group(2), m.group(3)][:5]

    m2 = re.search(r"\b([A-Za-z0-9]+)、([A-Za-z0-9]+)、([A-Za-z0-9]+)\b", v)
    if m2:
        return [m2.group(1), m2.group(2), m2.group(3)][:5]

    return []


def recommend_action(c: ReqCandidate, *, existing_by_norm_desc: Dict[str, str]) -> Tuple[str, str]:
    if is_placeholder_candidate(c.text):
        return "discard", "候选为空/占位符"
    hit = existing_by_norm_desc.get(c.normalized)
    if hit:
        return "merge", f"与已有 {hit} 完全一致"
    return "new", "默认纳入为新 REQ（保守）"


def refine_candidates(
    candidates: List[ReqCandidate],
    *,
    yes: bool,
    existing_by_norm_desc: Dict[str, str],
) -> Tuple[List[str], List[Tuple[str, str]], List[str]]:
    if not candidates:
        return [], [], []
    if yes:
        return _apply_recommended(candidates, existing_by_norm_desc=existing_by_norm_desc)
    if not sys.stdin.isatty():
        raise SystemExit("非交互环境下必须提供 `--yes` 才能执行 requirements 精修（避免脚本卡死）。")
    try:
        return _ask_user_actions(candidates, existing_by_norm_desc=existing_by_norm_desc)
    except EOFError:
        raise SystemExit("非交互环境下必须提供 `--yes` 才能执行 requirements 精修（避免脚本卡死）。") from None


def unique_new_texts(texts: Iterable[str], *, existing_by_norm_desc: Dict[str, str]) -> List[str]:
    out: List[str] = []
    seen: set[str] = set()
    for raw in texts:
        v = (raw or "").strip()
        if not v:
            continue
        key = normalize_key(v)
        if not key or key in seen or key in existing_by_norm_desc:
            continue
        seen.add(key)
        out.append(v)
    return out


def _apply_recommended(
    candidates: List[ReqCandidate], *, existing_by_norm_desc: Dict[str, str]
) -> Tuple[List[str], List[Tuple[str, str]], List[str]]:
    new_texts: List[str] = []
    merges: List[Tuple[str, str]] = []
    discards: List[str] = []
    for c in candidates:
        act, _why = recommend_action(c, existing_by_norm_desc=existing_by_norm_desc)
        if act == "discard":
            discards.append(c.text)
        elif act == "merge":
            merges.append((c.text, existing_by_norm_desc.get(c.normalized, "")))
        else:
            new_texts.append(c.text)
    return new_texts, merges, discards


def _ask_user_actions(
    candidates: List[ReqCandidate], *, existing_by_norm_desc: Dict[str, str]
) -> Tuple[List[str], List[Tuple[str, str]], List[str]]:
    new_texts: List[str] = []
    merges: List[Tuple[str, str]] = []
    discards: List[str] = []

    print("")
    print("精修（requirements）：逐条确认候选条目。回车=采用推荐动作。")
    print("动作：n=纳入新 REQ / m=合并到已有 REQ / s=拆分（从候选中选）/ d=丢弃")
    print("")

    for i, c in enumerate(candidates, 1):
        rec, why = recommend_action(c, existing_by_norm_desc=existing_by_norm_desc)
        merge_target = existing_by_norm_desc.get(c.normalized, "")
        split_suggestions = suggest_splits(c.text)

        choices = {"n", "d"}
        if merge_target:
            choices.add("m")
        if split_suggestions:
            choices.add("s")

        rec_key = {"new": "n", "merge": "m", "discard": "d"}.get(rec, "n")
        if rec_key not in choices:
            rec_key = "n"

        meta = f"src={c.source}"
        if c.heading_path:
            meta += f" heading={c.heading_path}"
        if c.duplicate_count:
            meta += f" dup=+{c.duplicate_count}"

        print(f"[{i}/{len(candidates)}] {meta}")
        print(f"- 候选：{c.text}")
        if c.was_truncated:
            print(f"- 原文：{c.original_text}")
        if merge_target:
            print(f"- 可合并：{merge_target}")
        if split_suggestions:
            print(f"- 可拆分建议：{', '.join(split_suggestions)}")

        prompt = f"选择动作({''.join(sorted(choices))}) [推荐={rec_key}：{why}] > "
        ans = input(prompt).strip().lower()
        key = ans or rec_key
        if key not in choices:
            raise SystemExit(f"非法输入：{ans}（仅支持 {''.join(sorted(choices))} 或回车）")

        if key == "d":
            discards.append(c.text)
            print("")
            continue
        if key == "m":
            merges.append((c.text, merge_target))
            print("")
            continue
        if key == "s":
            new_texts.extend(_pick_split_suggestions(split_suggestions))
            print("")
            continue

        new_texts.append(c.text)
        print("")

    return new_texts, merges, discards


def _pick_split_suggestions(suggestions: List[str]) -> List[str]:
    if not suggestions:
        return []
    print("")
    print("拆分候选：")
    for idx, s in enumerate(suggestions, 1):
        print(f"{idx}) {s}")
    ans = input("选择：a=全部 / 1-5=选一个 / 回车=取消 > ").strip().lower()
    if not ans:
        return []
    if ans == "a":
        return suggestions
    if ans.isdigit():
        i = int(ans)
        if 1 <= i <= len(suggestions):
            return [suggestions[i - 1]]
    raise SystemExit("非法输入：拆分仅支持 a / 数字序号 / 回车取消。")
