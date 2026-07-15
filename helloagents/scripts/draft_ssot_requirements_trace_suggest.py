#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import csv
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple


REQ_TOKEN_RE = re.compile(r"\bREQ-(?P<num>\d+)\b", re.IGNORECASE)


@dataclass(frozen=True)
class TraceRef:
    ledger_id: str
    task_node_id: str


def _iter_ledger_csv_files(package_root: Path) -> List[Path]:
    ledgers_root = package_root / "ledgers"
    if not ledgers_root.exists():
        return []
    return sorted(ledgers_root.rglob("ledger.csv"))


def _split_trace_tokens(trace_id: str) -> List[str]:
    return [t.strip() for t in (trace_id or "").split("|") if t.strip()]


def scan_traceid_refs(
    package_root: Path, *, req_pad: int
) -> Tuple[Dict[str, List[TraceRef]], List[str], str | None]:
    refs: Dict[str, List[TraceRef]] = {}
    ledger_ids: set[str] = set()
    base_counter: Counter[str] = Counter()

    for csv_path in _iter_ledger_csv_files(package_root):
        try:
            with csv_path.open("r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                if not reader.fieldnames:
                    continue
                for row in reader:
                    ledger_id = (row.get("ledger_id") or "").strip()
                    task_node_id = (row.get("task_node_id") or "").strip()
                    trace_id = (row.get("traceId") or "").strip()

                    if ledger_id:
                        ledger_ids.add(ledger_id)

                    tokens = _split_trace_tokens(trace_id)
                    if tokens:
                        head = tokens[0]
                        if not REQ_TOKEN_RE.fullmatch(head):
                            base_counter[head] += 1

                    for token in tokens:
                        m = REQ_TOKEN_RE.fullmatch(token)
                        if not m:
                            continue
                        num = int(m.group("num") or "0")
                        rid = f"REQ-{num:0{req_pad}d}"
                        refs.setdefault(rid, []).append(
                            TraceRef(ledger_id=ledger_id or "-", task_node_id=task_node_id or "-")
                        )
        except UnicodeDecodeError:
            continue

    base_token = base_counter.most_common(1)[0][0] if base_counter else None
    return refs, sorted(ledger_ids), base_token


def _recommend_ledger_prefixes(desc: str) -> List[str]:
    v = (desc or "").lower()
    prefixes: List[str] = []

    if any(k in v for k in ["页面", "弹窗", "uniapp", "web", "前端", "ui", "菜单", "路由", "组件"]):
        prefixes.append("frontend/")
    if any(k in v for k in ["接口", "后端", "service", "controller", "mapper", "rpc"]):
        prefixes.append("backend/")
    if any(k in v for k in ["字段", "表", "schema", "模型", "ddl", "数据"]):
        prefixes.append("data/")
    if any(k in v for k in ["联调", "对接", "契约", "fe-be", "集成"]):
        prefixes.append("integration/")
    if any(k in v for k in ["验收", "测试", "用例", "回归", "ac-"]):
        prefixes.append("test/")

    return prefixes


def recommend_ledgers(desc: str, *, available_ledgers: Iterable[str], max_items: int = 3) -> List[str]:
    ledgers = sorted({l for l in (available_ledgers or []) if l})
    if not ledgers:
        return []

    out: List[str] = []
    for prefix in _recommend_ledger_prefixes(desc):
        for lid in ledgers:
            if lid.startswith(prefix) and lid not in out:
                out.append(lid)
                if len(out) >= max_items:
                    return out
    return out


def _format_ref_examples(refs: List[TraceRef], *, max_items: int = 3) -> str:
    parts: List[str] = []
    for r in refs[: max(0, int(max_items))]:
        parts.append(f"{r.ledger_id}/{r.task_node_id}")
    if len(refs) > len(parts):
        parts.append(f"...(+{len(refs) - len(parts)})")
    return ", ".join(parts)


def print_trace_suggestions(
    *,
    package_root: Path,
    req_pad: int,
    req_id_to_desc: Dict[str, str],
) -> None:
    if not req_id_to_desc:
        return

    refs_by_req, ledger_ids, base_token = scan_traceid_refs(package_root, req_pad=req_pad)

    print("")
    print("--- traceId suggestions (stdout only; no ledger writes) ---")
    for req_id in sorted(req_id_to_desc.keys()):
        desc = (req_id_to_desc.get(req_id) or "").strip()
        refs = refs_by_req.get(req_id, [])
        if refs:
            print(f"- {req_id}: 已在 traceId 中出现 {len(refs)} 次（例：{_format_ref_examples(refs)}）")
            continue

        example = f"{base_token}|{req_id}" if base_token else req_id
        recommends = recommend_ledgers(desc, available_ledgers=ledger_ids)
        if recommends:
            print(f"- {req_id}: 未映射；建议在相关任务 traceId 追加 `|{req_id}`（例：{example}）；推荐台账：{', '.join(recommends)}")
        else:
            print(f"- {req_id}: 未映射；建议在相关任务 traceId 追加 `|{req_id}`（例：{example}）")

