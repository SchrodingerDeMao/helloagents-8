#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
方案包硬化脚本（HelloAgents_v8，支持 v1/v2）

目标：
- 在 ~plan 之后，自动补齐方案包的“可追溯/可对齐”骨架，减少反复手工对齐成本。
- 严格反幻觉：仅写入「引用链接 + 从方案包已写明内容自动汇总的增量清单」；
  找不到真相源或无法确定的细节，一律标记为 `[?] 待确认`，并在 task.md 落对应 Gate 任务。

硬化内容：
- v1：沿用 why/how/task 自动块补齐。
- v2：从 `tracks/*` 生成并覆盖 `outputs/{why,how,task}.md`，并输出 `outputs_sha256.json`。
- how.md：补齐并维护以下章节（若已存在则注入/更新自动块，不覆盖人工正文）：
  - 架构设计
  - 架构决策 ADR
  - API设计
  - 数据模型
- task.md：
  - 在「0. 规划与前置确认」中注入“方案包硬化”自动块，落 Gate 任务
  - 补齐 `安全检查` 章节骨架（仅生成模板清单，不基于上下文脑补结论）

用法：
    python harden_package.py [--path <project-root>] <package-name-or-path>

示例：
    python harden_package.py --path F:/gudingzichan-management 202602271457_xxx
    python harden_package.py F:/gudingzichan-management/helloagents/plan_v2/202602271457_xxx  # v1 兼容包可改传 helloagents/plan/...
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Tuple

sys.dont_write_bytecode = True

# 确保能找到同目录下的 utils 模块
sys.path.insert(0, str(Path(__file__).parent))
from utils import (  # noqa: E402
    ExecutionReport,
    get_plan_path,
    script_error_handler,
    setup_encoding,
    validate_base_path,
)
from status_sync_common import inject_task_node_ids, parse_task_nodes  # noqa: E402
from execution_ssot_text import (  # noqa: E402
    EXECUTION_SSOT_REFERENCE_NOTE_ZH,
    PROTOTYPE_STAGE_TITLE_ZH,
    build_acceptance_stage_copy,
    build_execution_gate_copy,
    build_no_prototype_stage_alias_summary,
)

AUTO_BEGIN = "<!-- HA_AUTO:BEGIN package-harden:v1 -->"
AUTO_END = "<!-- HA_AUTO:END package-harden:v1 -->"
WRITE_PACKET_INDEX_BEGIN = "<!-- HA_AUTO:BEGIN write-packet-task-index:v1 -->"
WRITE_PACKET_INDEX_END = "<!-- HA_AUTO:END write-packet-task-index:v1 -->"

HOW_SECTIONS = [
    "架构设计",
    "架构决策 ADR",
    "API设计",
    "数据模型",
]

V2_EXECUTION_PACKET_TRACK_MAP = {
    "backend": "tracks/implementation/execution-packets/backend.md",
    "frontend": "tracks/implementation/execution-packets/frontend.md",
    "prototype_frontend": "tracks/implementation/execution-packets/prototype-frontend.md",
    "default": "tracks/implementation/execution-packets/default.md",
}

V2_REQUIRED_TRACKS = [
    "tracks/product/prd.md",
    "tracks/product/business-flow.mmd",
    "tracks/ux/interaction-flow.mmd",
    "tracks/frontend/implementation-and-interaction.md",
    "tracks/backend/api-spec.md",
    "tracks/integration/fe-be-contract.md",
    "tracks/ui/prototype-spec.md",
    "tracks/ui/prototype-delivery.md",
    "tracks/test/test-cases.md",
    "tracks/test/test-procedure.md",
    "tracks/implementation/write-packets.md",
    *V2_EXECUTION_PACKET_TRACK_MAP.values(),
    "tracks/implementation/owner-matrix.md",
    "tracks/acceptance/release-gate.md",
]

V2_OPTIONAL_TRACKS = []

V2_CONDITIONAL_TRACKS = [
    "tracks/implementation/document-link-matrix.md",
]

BACKEND_INTERFACE_TASK_MATRIX_HEADING = "接口级功能点任务矩阵（单接口单任务，强制）"
FRONTEND_INTERFACE_TASK_MATRIX_HEADING = "接口级前端联调任务矩阵（用于任务细分）"
INTEGRATION_INTERFACE_CHAIN_HEADING = "接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）"


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_text(path: Path, content: str) -> None:
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def _split_lines(text: str) -> list[str]:
    return (text or "").splitlines()


def _normalize_value(raw: str) -> str:
    return (raw or "").strip()


def _is_unknown_value(value: str) -> bool:
    v = _normalize_value(value)
    if not v:
        return True
    # 常见模板占位符/空值形态
    if v in {"[列表]", "[]", "-", "无", "暂无", "待填写"}:
        return True
    # 仍包含方括号占位符（如 [模块列表]），视为未确定
    if re.search(r"\[[^\]]+\]", v):
        return True
    return False


def _extract_impact_block(why_md: str) -> str:
    """
    提取 why.md 中的 “## 影响范围与边界” 章节正文（直到下一个二级标题或 EOF）。
    """
    m = re.search(r"^##\s+影响范围与边界\s*$", why_md or "", re.MULTILINE)
    if not m:
        return ""
    start = m.end()
    rest = (why_md or "")[start:]
    n = re.search(r"^##\s+", rest, re.MULTILINE)
    return rest[: n.start()] if n else rest


def _extract_bold_item(block: str, label: str) -> str:
    """
    从章节块中提取类似 `- **API:** xxx` 的一行值。
    """
    pattern = rf"^\s*-\s*\*\*{re.escape(label)}:\*\*\s*(.*)\s*$"
    m = re.search(pattern, block or "", re.MULTILINE)
    return _normalize_value(m.group(1)) if m else ""


def _resolve_wiki_paths(project_root: Path) -> Dict[str, Tuple[str, bool]]:
    """
    返回 wiki 引用（文档路径字符串 + 是否存在）。
    """
    wiki_root = project_root / "helloagents" / "wiki"
    mapping = {
        "arch": wiki_root / "arch.md",
        "api": wiki_root / "api.md",
        "data": wiki_root / "data.md",
    }
    result: Dict[str, Tuple[str, bool]] = {}
    for k, p in mapping.items():
        rel = str(p.relative_to(project_root)).replace("\\", "/") if project_root in p.parents else str(p)
        result[k] = (rel, p.exists())
    return result


def _render_ref_line(path: str, exists: bool, desc: str) -> str:
    if exists:
        return f"- 参考：`{path}`（{desc}）"
    return f"- 参考：`{path}`（{desc}；[?] 文件未检测到，需先补齐知识库或检查路径）"


def _render_delta_line(title: str, value: str, hint: str) -> str:
    if _is_unknown_value(value):
        return f"- {title}：`[?] 待确认`（{hint}）"
    return f"- {title}：{value}"


def _find_section_range(lines: list[str], heading: str) -> Tuple[int | None, int | None]:
    """
    查找 `## {heading}` 所在段落范围：[start_idx, end_idx)。
    """
    start = None
    for i, line in enumerate(lines):
        if re.match(rf"^##\s+{re.escape(heading)}\s*$", line):
            start = i
            break
    if start is None:
        return None, None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^##\s+", lines[j]):
            end = j
            break
    return start, end


def _upsert_marked_block_in_section(
    md: str,
    heading: str,
    auto_body_lines: list[str],
    *,
    begin_marker: str,
    end_marker: str,
    insert_before_heading: str | None = None,
) -> Tuple[str, bool]:
    """
    保证指定 Markdown 中存在 `## {heading}`，并在该 section 内 upsert 自动块（不覆盖人工正文）。
    """
    lines = _split_lines(md)
    start, end = _find_section_range(lines, heading)
    changed = False

    auto_block = [begin_marker] + auto_body_lines + [end_marker]

    if start is None:
        insert_at = len(lines)
        if insert_before_heading:
            pattern = rf"^##\s+{re.escape(insert_before_heading)}\s*$"
            for i, line in enumerate(lines):
                if re.match(pattern, line):
                    insert_at = i
                    break
        new_section = [f"## {heading}", ""] + auto_block + ["", ""]
        lines[insert_at:insert_at] = new_section
        changed = True
        return "\n".join(lines).rstrip() + "\n", changed

    # section 存在：在 section 内 upsert 自动块
    section_lines = lines[start:end]
    try:
        b = section_lines.index(begin_marker)
        e = section_lines.index(end_marker, b + 1)
        # 替换旧自动块
        section_lines[b : e + 1] = auto_block
        if section_lines != lines[start:end]:
            lines[start:end] = section_lines
            changed = True
    except ValueError:
        # 不存在自动块：插入到标题下方（保留后续人工正文）
        insert_pos = start + 1
        # 标题后若已有空行，跳过多余空行再插更自然
        while insert_pos < len(lines) and lines[insert_pos].strip() == "":
            insert_pos += 1
        block_with_spacing = [""] + auto_block + [""]
        lines[insert_pos:insert_pos] = block_with_spacing
        changed = True

    return "\n".join(lines).rstrip() + "\n", changed


def _upsert_auto_block_in_section(md: str, heading: str, auto_body_lines: list[str]) -> Tuple[str, bool]:
    """
    保证 how.md 中存在 `## {heading}`，并在该 section 内 upsert 自动块（不覆盖人工正文）。
    """
    return _upsert_marked_block_in_section(
        md,
        heading,
        auto_body_lines,
        begin_marker=AUTO_BEGIN,
        end_marker=AUTO_END,
        insert_before_heading="安全与性能",
    )


def _upsert_task_harden_block(task_md: str, gate_flags: Dict[str, bool], wiki_refs: Dict[str, Tuple[str, bool]]) -> Tuple[str, bool]:
    """
    在 task.md 的 “## 0. 规划与前置确认” 内 upsert 自动块。
    """
    lines = _split_lines(task_md)
    # 定位 0 章
    m0 = None
    for i, line in enumerate(lines):
        if re.match(r"^##\s+0\.\s+规划与前置确认\s*$", line):
            m0 = i
            break
    if m0 is None:
        return task_md, False

    end0 = len(lines)
    for j in range(m0 + 1, len(lines)):
        if re.match(r"^##\s+", lines[j]):
            end0 = j
            break

    section = lines[m0:end0]
    try:
        b = section.index(AUTO_BEGIN)
        e = section.index(AUTO_END, b + 1)
        has_block = True
    except ValueError:
        has_block = False

    arch_path, arch_exists = wiki_refs["arch"]
    api_path, api_exists = wiki_refs["api"]
    data_path, data_exists = wiki_refs["data"]

    auto_lines: list[str] = []
    auto_lines.append("### 0.9 方案包硬化（自动生成）")
    auto_lines.append("- [√] 已补齐 `how.md` 的 `架构设计/架构决策 ADR/API设计/数据模型` 章节骨架，并写入 wiki 引用（减少反复手工对齐）。")
    auto_lines.append(_render_ref_line(arch_path, arch_exists, "架构 SSOT"))
    auto_lines.append(_render_ref_line(api_path, api_exists, "API SSOT"))
    auto_lines.append(_render_ref_line(data_path, data_exists, "数据模型 SSOT"))

    # Gate 任务：仅在对应项无法自动汇总时落为 [?]
    if gate_flags.get("arch", False):
        auto_lines.append("- [?] （Gate）补齐 `how.md#架构设计` 的“架构增量清单/必要的 mermaid 图”，并对齐 `helloagents/wiki/arch.md`。")
    if gate_flags.get("adr", False):
        auto_lines.append("- [?] （Gate）补齐 `how.md#架构决策 ADR`（如存在关键取舍/长期影响的决策），写清替代方案与回滚。")
    if gate_flags.get("api", False):
        auto_lines.append("- [?] （Gate）补齐 `how.md#API设计` 的“API 增量清单”，并对齐 `helloagents/wiki/api.md`。")
    if gate_flags.get("data", False):
        auto_lines.append("- [?] （Gate）补齐 `how.md#数据模型` 的“数据增量清单/DDL/迁移策略”，并对齐 `helloagents/wiki/data.md`。")

    auto_block = [AUTO_BEGIN] + auto_lines + [AUTO_END]

    if has_block:
        section[b : e + 1] = auto_block
        new_section = section
    else:
        # 插入到 0 章末尾更不打扰原有结构
        if section and section[-1].strip() != "":
            section.append("")
        section.extend(auto_block)
        section.append("")
        new_section = section

    new_lines = lines[:m0] + new_section + lines[end0:]
    new_md = "\n".join(new_lines).rstrip() + "\n"
    return new_md, new_md != (task_md.rstrip() + "\n")


def _find_task_section_range(lines: list[str], heading: str) -> Tuple[int | None, int | None]:
    """
    查找 task.md 中形如 `## 安全检查` 或 `## 3. 安全检查` 的段落范围：[start_idx, end_idx)。
    """
    start = None
    for i, line in enumerate(lines):
        if re.match(rf"^##\s+(\d+\.\s+)?{re.escape(heading)}\s*$", line):
            start = i
            break
    if start is None:
        return None, None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^##\s+", lines[j]):
            end = j
            break
    return start, end


def _upsert_task_security_section(task_md: str) -> Tuple[str, bool]:
    """
    补齐 task.md 的“安全检查”章节骨架，用于：
    - 消除 validate_package.py 的章节提示 warning
    - 提供可执行但不脑补的安全检查清单（用户可按需标记跳过/补充证据）
    """
    lines = _split_lines(task_md)
    start, end = _find_task_section_range(lines, "安全检查")

    auto_lines: list[str] = []
    auto_lines.append("### 安全检查（自动生成）")
    auto_lines.append("- [ ] 确认本方案安全检查范围：输入验证、敏感信息处理、权限控制、EHRB 风险规避；如确不适用，请标记为 `[-]` 并写明原因。")
    auto_lines.append("- [ ] 执行安全检查并记录证据（关键日志/截图/命令输出/关键请求响应）到 `evidence/`。")

    auto_block = [AUTO_BEGIN] + auto_lines + [AUTO_END]

    changed = False

    if start is None:
        # 插入位置：优先放在“文档更新/测试/验收与回归/回滚与发布/任务状态符号”之前；否则追加到末尾
        insert_at = len(lines)
        for pat in (
            r"^##\s+.*文档更新\s*$",
            r"^##\s+.*测试\s*$",
            r"^##\s+.*验收与回归\s*$",
            r"^##\s+.*回滚与发布\s*$",
            r"^##\s+任务状态符号\s*$",
        ):
            for i, line in enumerate(lines):
                if re.match(pat, line):
                    insert_at = i
                    break
            if insert_at != len(lines):
                break

        new_section = ["## 安全检查", ""] + auto_block + ["", ""]
        lines[insert_at:insert_at] = new_section
        changed = True
        return "\n".join(lines).rstrip() + "\n", changed

    # section 存在：在 section 内 upsert 自动块（不覆盖人工正文）
    section_lines = lines[start:end]
    try:
        b = section_lines.index(AUTO_BEGIN)
        e = section_lines.index(AUTO_END, b + 1)
        section_lines[b : e + 1] = auto_block
        if section_lines != lines[start:end]:
            lines[start:end] = section_lines
            changed = True
    except ValueError:
        insert_pos = start + 1
        while insert_pos < len(lines) and lines[insert_pos].strip() == "":
            insert_pos += 1
        block_with_spacing = [""] + auto_block + [""]
        lines[insert_pos:insert_pos] = block_with_spacing
        changed = True

    return "\n".join(lines).rstrip() + "\n", changed


def _is_v2_package(package_path: Path) -> bool:
    return (
        (package_path / "manifest.md").exists()
        and (package_path / "tracks").is_dir()
        and (package_path / "outputs").is_dir()
    )


def _extract_metadata_block(content: str) -> dict[str, str]:
    meta: dict[str, str] = {}
    pattern = re.compile(r"^>\s*\*\*@(?P<key>[a-zA-Z0-9_]+):\*\*\s*(?P<value>.*)\s*$", re.MULTILINE)
    for m in pattern.finditer(content or ""):
        meta[m.group("key")] = (m.group("value") or "").strip()
    return meta


def _extract_manifest_metadata(manifest: str) -> dict[str, str]:
    return _extract_metadata_block(manifest)


def _meta_code(value: str) -> str:
    normalized = _normalize_value(value).strip("`")
    if not normalized:
        return ""
    return normalized.split("（", 1)[0].split("(", 1)[0].strip().upper()


def _meta_display(value: str, fallback: str = "[?] 待确认") -> str:
    return value if not _is_unknown_value(value) else fallback


def _load_v2_prototype_context(package_path: Path) -> dict[str, str | bool]:
    rel = "tracks/ui/prototype-delivery.md"
    track_path = package_path / rel
    content = _read_text(track_path) if track_path.exists() else ""
    meta = _extract_metadata_block(content)

    intent_raw = meta.get("prototype_intent", "")
    delivery_raw = meta.get("prototype_delivery", "")
    framework_sync_raw = meta.get("prototype_framework_sync", "")
    framework_name = _normalize_value(meta.get("prototype_framework_name", ""))
    workspace_dir = _normalize_value(meta.get("prototype_workspace_dir", ""))
    output_dir = _normalize_value(meta.get("prototype_output_dir", ""))
    reviewer_role = _normalize_value(meta.get("prototype_reviewer_role", "")) or "ha_prototype_reviewer"
    writer_role = _normalize_value(meta.get("prototype_writer_role", "")) or "ha_prototype_writer"

    intent_code = _meta_code(intent_raw)
    delivery_code = _meta_code(delivery_raw)
    framework_sync_code = _meta_code(framework_sync_raw)
    needs_prototype = intent_code == "REQUIRED"
    needs_clarification = intent_code not in {"REQUIRED", "NOT_REQUIRED"}

    if needs_prototype:
        required_values = [delivery_raw, framework_sync_raw, workspace_dir, output_dir]
        needs_clarification = any(_is_unknown_value(value) for value in required_values)
        if delivery_code in {"VUE", "REACT"}:
            needs_clarification = needs_clarification or _is_unknown_value(framework_name)

    return {
        "intent_raw": intent_raw,
        "intent_code": intent_code,
        "delivery_raw": delivery_raw,
        "delivery_code": delivery_code,
        "framework_sync_raw": framework_sync_raw,
        "framework_sync_code": framework_sync_code,
        "framework_name": framework_name,
        "workspace_dir": workspace_dir,
        "output_dir": output_dir,
        "reviewer_role": reviewer_role,
        "writer_role": writer_role,
        "needs_prototype": needs_prototype,
        "needs_clarification": needs_clarification,
    }


def _load_v2_owner_matrix_context(package_path: Path) -> dict[str, bool]:
    rel = "tracks/implementation/owner-matrix.md"
    track_path = package_path / rel
    content = _read_text(track_path) if track_path.exists() else ""
    context = {
        "has_backend_owner": False,
        "has_frontend_owner": False,
        "has_prototype_owner": False,
    }
    owner_mapping = {
        "backend": "has_backend_owner",
        "frontend": "has_frontend_owner",
        "prototype_frontend": "has_prototype_owner",
    }

    for raw_line in _split_lines(content):
        line = raw_line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 5:
            continue

        owner = _normalize_value(cells[0]).lower()
        if owner in {"owner", "---"}:
            continue
        if re.fullmatch(r":?-{3,}:?", owner):
            continue
        flag_name = owner_mapping.get(owner)
        if not flag_name:
            continue

        allowed_change = _normalize_value(cells[2])
        forbidden_change = _normalize_value(cells[3])
        if not _is_unknown_value(allowed_change) or not _is_unknown_value(forbidden_change):
            context[flag_name] = True

    return context


def _iter_execution_packet_sources(package_path: Path) -> list[tuple[str, Path, str]]:
    sources: list[tuple[str, Path, str]] = []
    for owner, rel in V2_EXECUTION_PACKET_TRACK_MAP.items():
        track_path = package_path / rel
        content = _read_text(track_path) if track_path.exists() else ""
        sources.append((owner, track_path, content))
    return sources


def _load_v2_execution_packet_context(package_path: Path) -> dict[str, bool]:
    context = {
        "has_backend_packet": False,
        "has_frontend_packet": False,
        "has_prototype_packet": False,
    }
    owner_mapping = {
        "backend": "has_backend_packet",
        "frontend": "has_frontend_packet",
        "prototype_frontend": "has_prototype_packet",
    }

    for expected_owner, _track_path, content in _iter_execution_packet_sources(package_path):
        flag_name = owner_mapping.get(expected_owner)
        if not flag_name:
            continue

        blocks = re.split(r"(?m)^###\s+", content or "")
        for block in blocks[1:]:
            owner_match = re.search(r"^- owner:\s*(.+?)\s*$", block, re.MULTILINE)
            declared_owner = _normalize_value(owner_match.group(1)).strip("`").lower() if owner_match else expected_owner
            if declared_owner not in {expected_owner, ""}:
                continue
            if _is_unknown_value(declared_owner):
                declared_owner = expected_owner

            target_files_match = re.search(r"^- target_files:\s*(.+?)\s*$", block, re.MULTILINE)
            expected_change_match = re.search(r"^- expected_change:\s*(.+?)\s*$", block, re.MULTILINE)
            acceptance_match = re.search(r"^- acceptance_criteria:\s*(.+?)\s*$", block, re.MULTILINE)
            consumer_role_match = re.search(r"^- consumer_role:\s*(.+?)\s*$", block, re.MULTILINE)

            configured = any(
                not _is_unknown_value(value)
                for value in [
                    target_files_match.group(1) if target_files_match else "",
                    expected_change_match.group(1) if expected_change_match else "",
                    acceptance_match.group(1) if acceptance_match else "",
                    consumer_role_match.group(1) if consumer_role_match else "",
                ]
            )
            if configured:
                context[flag_name] = True
                break

    return context


def _extract_v2_track_inline_field(block: str, field_name: str) -> str:
    match = re.search(rf"(?m)^- {re.escape(field_name)}:\s*(.*?)\s*$", block or "")
    return _normalize_value(match.group(1)) if match else ""


def _extract_v2_track_list_field(block: str, field_name: str) -> list[str]:
    lines = _split_lines(block)
    field_re = re.compile(rf"^- {re.escape(field_name)}:\s*(.*?)\s*$")
    items: list[str] = []
    collecting = False

    for raw_line in lines:
        if not collecting:
            match = field_re.match(raw_line)
            if not match:
                continue
            collecting = True
            inline_value = _normalize_value(match.group(1))
            if inline_value and not _is_unknown_value(inline_value):
                items.append(inline_value)
            continue

        if raw_line.startswith("### "):
            break
        if re.match(r"^- [a-z_]+:\s*", raw_line):
            break

        item_match = re.match(r"^\s{2,}-\s+(.+?)\s*$", raw_line)
        if item_match:
            value = _normalize_value(item_match.group(1))
            if value and not _is_unknown_value(value):
                items.append(value)
            continue

        if not raw_line.strip():
            continue

    return items


def _extract_markdown_section(block: str, section_title: str) -> str:
    match = re.search(rf"(?m)^##\s+{re.escape(section_title)}\s*$", block or "")
    if not match:
        return ""
    rest = (block or "")[match.end() :]
    next_match = re.search(r"(?m)^##\s+", rest)
    body = rest[: next_match.start()] if next_match else rest
    return body.strip()


def _normalize_table_header(raw: str) -> str:
    return re.sub(r"[\s`*_（）()/:：\-.]+", "", _normalize_value(raw)).lower()


def _find_table_header(headers: list[str], *keywords: str) -> str:
    keyword_tokens = [_normalize_table_header(keyword) for keyword in keywords if keyword]
    if not keyword_tokens:
        return ""
    for header in headers:
        normalized = _normalize_table_header(header)
        if all(token in normalized for token in keyword_tokens):
            return header
    return ""


def _split_markdown_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return []
    return [_normalize_value(cell) for cell in stripped.strip("|").split("|")]


def _is_markdown_table_separator(cells: list[str]) -> bool:
    meaningful = [cell for cell in cells if cell]
    if not meaningful:
        return False
    return all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in meaningful)


def _parse_markdown_table(section_body: str) -> tuple[list[str], list[dict[str, str]]]:
    table_lines = [line.strip() for line in _split_lines(section_body) if line.strip().startswith("|")]
    if len(table_lines) < 2:
        return [], []

    headers = _split_markdown_table_row(table_lines[0])
    separator = _split_markdown_table_row(table_lines[1])
    if not headers or not _is_markdown_table_separator(separator):
        return [], []

    rows: list[dict[str, str]] = []
    for line in table_lines[2:]:
        cells = _split_markdown_table_row(line)
        if not cells:
            continue
        if len(cells) < len(headers):
            cells += [""] * (len(headers) - len(cells))
        row = {header: cells[index] if index < len(cells) else "" for index, header in enumerate(headers)}
        if any(_normalize_value(value) for value in row.values()):
            rows.append(row)
    return headers, rows


def _extract_section_list_items(section_body: str) -> list[str]:
    items: list[str] = []
    for raw_line in _split_lines(section_body):
        line = raw_line.strip()
        if not line:
            continue
        ordered_match = re.match(r"^\d+\.\s+(.+?)\s*$", line)
        if ordered_match:
            value = _normalize_value(ordered_match.group(1))
            if value and not _is_unknown_value(value):
                items.append(value)
            continue
        checklist_match = re.match(r"^- \[[ √X\-?]\]\s+(.+?)\s*$", line)
        if checklist_match:
            value = _normalize_value(checklist_match.group(1))
            if value and not _is_unknown_value(value):
                items.append(value)
            continue
        bullet_match = re.match(r"^-\s+(.+?)\s*$", line)
        if bullet_match and not re.match(r"^- [a-z_]+:\s*", line):
            value = _normalize_value(bullet_match.group(1))
            if value and not _is_unknown_value(value):
                items.append(value)
    return items


def _build_table_subtasks(
    *,
    block: str,
    section_title: str,
    title_keywords: tuple[str, ...],
    detail_columns: list[tuple[str, tuple[str, ...]]],
) -> list[dict[str, object]]:
    section_body = _extract_markdown_section(block, section_title)
    headers, rows = _parse_markdown_table(section_body)
    if not rows:
        return []

    title_header = _find_table_header(headers, *title_keywords)
    if not title_header:
        return []

    subtasks: list[dict[str, object]] = []
    for row in rows:
        title = _normalize_value(row.get(title_header, ""))
        if not title or _is_unknown_value(title):
            continue
        items: list[str] = []
        for label, keywords in detail_columns:
            header = _find_table_header(headers, *keywords)
            value = _normalize_value(row.get(header, "")) if header else ""
            if value and not _is_unknown_value(value):
                items.append(f"{label}：{value}")
        subtasks.append(
            {
                "title": title,
                "items": items,
                "source_section": section_title,
            }
        )
    return subtasks


def _build_generic_section_subtasks(block: str, section_title: str) -> list[dict[str, object]]:
    section_body = _extract_markdown_section(block, section_title)
    if not section_body:
        return []

    headers, rows = _parse_markdown_table(section_body)
    if rows and headers:
        title_header = headers[0]
        detail_headers = headers[1:]
        subtasks: list[dict[str, object]] = []
        for row in rows:
            title = _normalize_value(row.get(title_header, ""))
            if not title or _is_unknown_value(title):
                continue
            items = []
            for header in detail_headers:
                value = _normalize_value(row.get(header, ""))
                if value and not _is_unknown_value(value):
                    items.append(f"{header}：{value}")
            subtasks.append(
                {
                    "title": title,
                    "items": items,
                    "source_section": section_title,
                }
            )
        return subtasks

    return [
        {
            "title": item,
            "items": [],
            "source_section": section_title,
        }
        for item in _extract_section_list_items(section_body)
    ]


def _append_unique_subtasks(target: list[dict[str, object]], incoming: list[dict[str, object]]) -> None:
    seen = {
        _normalize_table_header(str(item.get("title", "")))
        for item in target
        if _normalize_value(str(item.get("title", "")))
    }
    for item in incoming:
        title_key = _normalize_table_header(str(item.get("title", "")))
        if not title_key or title_key in seen:
            continue
        target.append(item)
        seen.add(title_key)


def _extract_v2_packet_subtasks(block: str) -> list[dict[str, object]]:
    subtasks: list[dict[str, object]] = []

    _append_unique_subtasks(
        subtasks,
        _build_table_subtasks(
            block=block,
            section_title="步骤级 DoD 与证据",
            title_keywords=("步骤",),
            detail_columns=[
                ("输入", ("输入",)),
                ("输出", ("输出",)),
                ("完成定义", ("完成定义",)),
                ("证据要求", ("证据",)),
            ],
        ),
    )
    _append_unique_subtasks(
        subtasks,
        _build_table_subtasks(
            block=block,
            section_title="页面级实施清单",
            title_keywords=("页面",),
            detail_columns=[
                ("API 模块", ("API", "模块")),
                ("复用组件", ("复用组件",)),
                ("关键校验", ("关键校验",)),
                ("证据", ("证据",)),
            ],
        ),
    )

    prototype_page_subtasks = _build_table_subtasks(
        block=block,
        section_title="原型页实施清单",
        title_keywords=("页面",),
        detail_columns=[
            ("角色", ("角色",)),
            ("关键状态", ("关键状态",)),
            ("关键动作/跳转", ("关键动作", "跳转")),
            ("证据", ("证据",)),
        ],
    )
    prototype_component_subtasks = _build_table_subtasks(
        block=block,
        section_title="共享组件实施清单",
        title_keywords=("组件",),
        detail_columns=[
            ("覆盖范围", ("覆盖范围",)),
            ("关键状态", ("关键状态",)),
            ("证据", ("证据",)),
        ],
    )
    knowledge_sync_subtasks = _build_table_subtasks(
        block=block,
        section_title="知识库同步清单",
        title_keywords=("目标", "文档"),
        detail_columns=[
            ("同步内容", ("同步内容",)),
            ("触发时点", ("触发时点",)),
            ("证据", ("证据",)),
        ],
    )
    evidence_archive_subtasks = _build_table_subtasks(
        block=block,
        section_title="证据归档清单",
        title_keywords=("证据", "项"),
        detail_columns=[
            ("来源", ("来源",)),
            ("归档位置", ("归档位置",)),
            ("用途", ("用途",)),
        ],
    )

    _append_unique_subtasks(subtasks, prototype_page_subtasks)
    _append_unique_subtasks(subtasks, prototype_component_subtasks)
    _append_unique_subtasks(subtasks, knowledge_sync_subtasks)
    _append_unique_subtasks(subtasks, evidence_archive_subtasks)

    generic_sections = ["功能点子任务", "功能点拆解", "子任务清单", "执行子任务", "实施子任务"]
    if not (prototype_page_subtasks or prototype_component_subtasks):
        generic_sections.extend(["原型页清单", "演示数据与状态切换要求"])
    if not (knowledge_sync_subtasks or evidence_archive_subtasks):
        generic_sections.extend(["同步范围", "证据范围", "同步时点", "同步模板字段"])

    for section_title in generic_sections:
        _append_unique_subtasks(subtasks, _build_generic_section_subtasks(block, section_title))

    if subtasks:
        return subtasks

    return _build_generic_section_subtasks(block, "推荐实施顺序")


def _load_v2_execution_packet_details(package_path: Path) -> dict[str, list[dict[str, object]]]:
    details: dict[str, list[dict[str, object]]] = {
        "backend": [],
        "frontend": [],
        "prototype_frontend": [],
        "default": [],
    }

    for expected_owner, _track_path, content in _iter_execution_packet_sources(package_path):
        blocks = re.split(r"(?m)^###\s+", content or "")
        for block in blocks[1:]:
            lines = _split_lines(block)
            heading = _normalize_value(lines[0]) if lines else ""
            if not heading or _is_unknown_value(heading):
                continue

            heading_parts = heading.split(None, 1)
            packet_id = heading_parts[0]
            packet_title = heading_parts[1] if len(heading_parts) > 1 else ""
            owner = _extract_v2_track_inline_field(block, "owner").strip("`").lower() or expected_owner
            if owner != expected_owner or owner not in details:
                continue

            expected_change = _extract_v2_track_list_field(block, "expected_change")
            acceptance_criteria = _extract_v2_track_list_field(block, "acceptance_criteria")
            blocked_by = _extract_v2_track_list_field(block, "blocked_by")
            target_files = _extract_v2_track_list_field(block, "target_files")
            subtasks = _extract_v2_packet_subtasks(block)

            if not any([expected_change, acceptance_criteria, blocked_by, target_files, subtasks]) and _is_unknown_value(packet_title):
                continue

            details[owner].append(
                {
                    "owner": owner,
                    "packet_id": packet_id,
                    "packet_heading": heading,
                    "packet_title": packet_title,
                    "track_path": str(_track_path.relative_to(package_path)).replace("\\", "/"),
                    "expected_change": expected_change,
                    "acceptance_criteria": acceptance_criteria,
                    "blocked_by": blocked_by,
                    "target_files": target_files,
                    "subtasks": subtasks,
                }
            )

    return details


def _load_v2_checklist_sections(track_path: Path, section_titles: list[str]) -> dict[str, list[str]]:
    content = _read_text(track_path) if track_path.exists() else ""
    sections = {title: [] for title in section_titles}
    current_section = ""

    for raw_line in _split_lines(content):
        heading_match = re.match(r"^##\s+(.+?)\s*$", raw_line)
        if heading_match:
            current_section = _normalize_value(heading_match.group(1))
            continue

        if current_section not in sections:
            continue

        item_match = re.match(r"^- \[[ √X\-?]\]\s+(.+?)\s*$", raw_line)
        if item_match:
            item = _normalize_value(item_match.group(1))
            if item and not _is_unknown_value(item):
                sections[current_section].append(item)

    return sections


def _load_v2_acceptance_detail_context(package_path: Path) -> dict[str, dict[str, list[str]]]:
    return {
        "release_gate": _load_v2_checklist_sections(
            package_path / "tracks/acceptance/release-gate.md",
            [
                "Pre-mortem 门禁",
                "DoD 冻结门禁",
                "契约 / 追溯矩阵门禁",
                "跨角色 UAT 门禁",
                "终端用户可见面门禁",
                "Release Gate 放行门禁",
                "接口与知识库门禁",
                "放行结论（必填）",
                "复盘门禁（Blameless Postmortem）",
            ],
        ),
        "test_cases": _load_v2_checklist_sections(
            package_path / "tracks/test/test-cases.md",
            [
                "正向用例",
                "负向用例",
                "边界用例",
                "功能点五字段核验用例",
                "逐功能测试矩阵（开工必备）",
                "跨角色 UAT 用例（强制）",
                "回归用例",
            ],
        ),
    }


def _normalize_release_gate_granularity(value: str) -> str:
    code = _meta_code(value)
    if code in {"ITEM", "ITEMIZED", "DETAIL", "DETAILED"}:
        return "ITEMIZED"
    return "GROUPED"


def _normalize_acceptance_mode(value: str) -> str:
    code = _meta_code(value)
    if code in {"CODE_QUALITY_ONLY", "QUALITY_ONLY", "CODE_ONLY"}:
        return "CODE_QUALITY_ONLY"
    return "STANDARD"


def _load_v2_task_view_context(package_path: Path) -> dict[str, str | bool]:
    manifest_path = package_path / "manifest.md"
    manifest = _read_text(manifest_path) if manifest_path.exists() else ""
    meta = _extract_manifest_metadata(manifest)
    release_gate_granularity_raw = meta.get("task_release_gate_granularity", "")
    release_gate_granularity_code = _normalize_release_gate_granularity(release_gate_granularity_raw)
    acceptance_mode_raw = meta.get("acceptance_mode", "")
    acceptance_mode_code = _normalize_acceptance_mode(acceptance_mode_raw)
    progressive_disclosure_raw = meta.get("progressive_disclosure", "")
    progressive_disclosure_code = _meta_code(progressive_disclosure_raw)
    granularity_level_raw = meta.get("granularity_level", "")
    granularity_level_code = _meta_code(granularity_level_raw)
    task_api_granularity_raw = meta.get("task_api_granularity", "")
    task_api_granularity_code = _meta_code(task_api_granularity_raw)
    parallel_ready_raw = meta.get("parallel_ready", "")
    parallel_ready_code = _meta_code(parallel_ready_raw)
    acceptance_mode_display = acceptance_mode_raw or (
        "CODE_QUALITY_ONLY（显式模式：代码质量验收放行 / 延后线上联调（仅用户显式选择时启用））"
        if acceptance_mode_code == "CODE_QUALITY_ONLY"
        else "STANDARD（标准模式：跨角色 UAT、Release Gate 与主代理收口）"
    )
    use_interface_task_mode = (
        progressive_disclosure_code != "DISABLED"
        and task_api_granularity_code == "INTERFACE"
    )
    return {
        "release_gate_granularity_raw": release_gate_granularity_raw,
        "release_gate_granularity_code": release_gate_granularity_code,
        "release_gate_expand_items": release_gate_granularity_code == "ITEMIZED",
        "acceptance_mode_raw": acceptance_mode_raw,
        "acceptance_mode_code": acceptance_mode_code,
        "acceptance_mode_display": acceptance_mode_display,
        "acceptance_code_quality_only": acceptance_mode_code == "CODE_QUALITY_ONLY",
        "progressive_disclosure_raw": progressive_disclosure_raw,
        "progressive_disclosure_code": progressive_disclosure_code,
        "granularity_level_raw": granularity_level_raw,
        "granularity_level_code": granularity_level_code,
        "task_api_granularity_raw": task_api_granularity_raw,
        "task_api_granularity_code": task_api_granularity_code,
        "parallel_ready_raw": parallel_ready_raw,
        "parallel_ready_code": parallel_ready_code,
        "parallel_ready": parallel_ready_code == "TRUE",
        "use_interface_task_mode": use_interface_task_mode,
    }


def _load_v2_implementation_context(package_path: Path) -> dict[str, bool]:
    owner_context = _load_v2_owner_matrix_context(package_path)
    packet_context = _load_v2_execution_packet_context(package_path)
    has_backend_work = owner_context["has_backend_owner"] or packet_context["has_backend_packet"]
    has_frontend_work = owner_context["has_frontend_owner"] or packet_context["has_frontend_packet"]
    return {
        **owner_context,
        **packet_context,
        "has_backend_work": has_backend_work,
        "has_frontend_work": has_frontend_work,
        "has_prototype_track": owner_context["has_prototype_owner"] or packet_context["has_prototype_packet"],
        "needs_execution_clarification": not (has_backend_work or has_frontend_work),
    }


def _split_ref_values(raw: str) -> list[str]:
    values: list[str] = []
    for token in re.split(r"[、，,;\n]+", _normalize_value(raw)):
        value = _normalize_value(token).strip("`")
        if not value or _is_unknown_value(value) or value in values:
            continue
        values.append(value)
    return values


def _join_ref_values(values: list[str]) -> str:
    return " / ".join(value for value in values if value)


def _load_v2_interface_task_details(package_path: Path) -> dict[str, object]:
    details: dict[str, object] = {
        "backend": [],
        "frontend": [],
        "integration_by_interface": {},
        "integration_by_task": {},
    }

    def read_table(track_rel: str, heading: str) -> tuple[list[str], list[dict[str, str]]]:
        track_path = package_path / track_rel
        content = _read_text(track_path) if track_path.exists() else ""
        return _parse_markdown_table(_extract_markdown_section(content, heading))

    def pick_value(headers: list[str], row: dict[str, str], *keyword_groups: tuple[str, ...] | str) -> str:
        for keywords in keyword_groups:
            tokens = keywords if isinstance(keywords, tuple) else (keywords,)
            header = _find_table_header(headers, *tokens)
            if header:
                return _normalize_value(row.get(header, ""))
        return ""

    integration_headers, integration_rows = read_table(
        "tracks/integration/fe-be-contract.md",
        INTEGRATION_INTERFACE_CHAIN_HEADING,
    )
    integration_by_interface: dict[str, dict[str, object]] = {}
    integration_by_task: dict[str, dict[str, object]] = {}
    for row in integration_rows:
        interface_id = pick_value(integration_headers, row, "interface_id").strip("`")
        task_id = pick_value(integration_headers, row, "task_id").strip("`")
        if not interface_id and not task_id:
            continue
        record = {
            "interface_id": interface_id,
            "task_id": task_id,
            "trace_id_refs": _split_ref_values(pick_value(integration_headers, row, "trace_id_refs")),
            "method_path": pick_value(integration_headers, row, ("method",), ("path",)),
            "case_id_refs": _split_ref_values(pick_value(integration_headers, row, "case_id_refs")),
            "evidence_id": pick_value(integration_headers, row, "evidence_id").strip("`"),
            "release_gate_refs": _split_ref_values(pick_value(integration_headers, row, "release_gate_refs")),
            "track_path": "tracks/integration/fe-be-contract.md",
            "source_section": INTEGRATION_INTERFACE_CHAIN_HEADING,
        }
        if interface_id:
            integration_by_interface[interface_id] = record
        if task_id:
            integration_by_task[task_id] = record
    details["integration_by_interface"] = integration_by_interface
    details["integration_by_task"] = integration_by_task

    backend_headers, backend_rows = read_table(
        "tracks/backend/api-spec.md",
        BACKEND_INTERFACE_TASK_MATRIX_HEADING,
    )
    backend_items: list[dict[str, object]] = []
    for row in backend_rows:
        interface_id = pick_value(backend_headers, row, "interface_id").strip("`")
        task_id = pick_value(backend_headers, row, "task_id").strip("`")
        if not interface_id and not task_id:
            continue
        backend_items.append(
            {
                "owner": "backend",
                "interface_id": interface_id,
                "task_id": task_id,
                "trace_id_refs": _split_ref_values(pick_value(backend_headers, row, "trace_id_refs")),
                "method": pick_value(backend_headers, row, "method").strip("`"),
                "path": pick_value(backend_headers, row, "path").strip("`"),
                "auth": pick_value(backend_headers, row, "auth"),
                "concurrency": pick_value(backend_headers, row, ("幂等",), ("并发",)),
                "case_id_refs": _split_ref_values(pick_value(backend_headers, row, "case_id_refs")),
                "evidence_id": pick_value(backend_headers, row, "evidence_id").strip("`"),
                "track_path": "tracks/backend/api-spec.md",
                "source_section": BACKEND_INTERFACE_TASK_MATRIX_HEADING,
            }
        )
    details["backend"] = backend_items

    frontend_headers, frontend_rows = read_table(
        "tracks/frontend/implementation-and-interaction.md",
        FRONTEND_INTERFACE_TASK_MATRIX_HEADING,
    )
    frontend_items: list[dict[str, object]] = []
    for row in frontend_rows:
        interface_id = pick_value(frontend_headers, row, "interface_id").strip("`")
        task_id = pick_value(frontend_headers, row, "task_id").strip("`")
        if not interface_id and not task_id:
            continue
        frontend_items.append(
            {
                "owner": "frontend",
                "interface_id": interface_id,
                "task_id": task_id,
                "trace_id_refs": _split_ref_values(pick_value(frontend_headers, row, "trace_id_refs")),
                "page_module": pick_value(frontend_headers, row, ("页面",), ("模块",)),
                "action": pick_value(frontend_headers, row, ("动作",), ("联调",)),
                "case_id_refs": _split_ref_values(pick_value(frontend_headers, row, "case_id_refs")),
                "evidence_id": pick_value(frontend_headers, row, "evidence_id").strip("`"),
                "track_path": "tracks/frontend/implementation-and-interaction.md",
                "source_section": FRONTEND_INTERFACE_TASK_MATRIX_HEADING,
            }
        )
    details["frontend"] = frontend_items

    for owner in ("backend", "frontend"):
        for item in details[owner]:
            interface_id = _normalize_value(str(item.get("interface_id", "")))
            task_id = _normalize_value(str(item.get("task_id", "")))
            integration_row = integration_by_interface.get(interface_id) or integration_by_task.get(task_id)
            if not integration_row:
                continue
            if not item.get("trace_id_refs"):
                item["trace_id_refs"] = integration_row.get("trace_id_refs", [])
            if not item.get("case_id_refs"):
                item["case_id_refs"] = integration_row.get("case_id_refs", [])
            if not item.get("evidence_id"):
                item["evidence_id"] = integration_row.get("evidence_id", "")
            item["release_gate_refs"] = integration_row.get("release_gate_refs", [])
            item["integration_track_path"] = integration_row.get("track_path", "")
            item["integration_source_section"] = integration_row.get("source_section", "")
            item["method_path"] = integration_row.get("method_path", "")

    return details


def _render_v2_packet_task_lines(
    *,
    parent_task_id: str,
    packets: list[dict[str, object]],
    start_index: int = 1,
    task_index_rows: list[dict[str, str]] | None = None,
) -> list[str]:
    lines: list[str] = []
    for idx, packet in enumerate(packets, start=start_index):
        owner = _normalize_value(str(packet.get("owner", "")))
        packet_id = _normalize_value(str(packet.get("packet_id", "")))
        packet_heading = _normalize_value(str(packet.get("packet_heading", "")))
        packet_title = _normalize_value(str(packet.get("packet_title", "")))
        track_path = _normalize_value(str(packet.get("track_path", "")))
        task_id = f"{parent_task_id}.{idx}"
        display = f"`{packet_id}` {packet_title}".strip()
        lines.extend(["", f"### {task_id} {display}"])

        for item in packet.get("expected_change", []):
            lines.append(f"- [ ] 实现：{item}")
        for item in packet.get("acceptance_criteria", []):
            lines.append(f"- [ ] 验收：{item}")
        for item in packet.get("blocked_by", []):
            lines.append(f"- [ ] 前置依赖：{item}")

        if task_index_rows is not None:
            task_index_rows.append(
                {
                    "row_type": "packet",
                    "task_id": task_id,
                    "owner": owner,
                    "packet_id": packet_id,
                    "task_title": display,
                    "track_path": track_path,
                    "source_section": packet_heading,
                }
            )

        if track_path and packet_heading:
            lines.extend(
                [
                    "Refs:",
                    f"- @track: {track_path}#{packet_heading}",
                ]
            )

        subtasks = packet.get("subtasks", [])
        for sub_idx, subtask in enumerate(subtasks, start=1):
            subtask_title = _normalize_value(str(subtask.get("title", "")))
            if not subtask_title:
                continue
            subtask_id = f"{task_id}.{sub_idx}"
            lines.extend(["", f"### {subtask_id} {subtask_title}"])
            items = subtask.get("items", [])
            if items:
                for item in items:
                    lines.append(f"- [ ] {item}")
            else:
                lines.append("- [ ] 完成该功能点并记录实际结果。")
            source_section = _normalize_value(str(subtask.get("source_section", "")))
            if task_index_rows is not None:
                task_index_rows.append(
                    {
                        "row_type": "subtask",
                        "task_id": subtask_id,
                        "owner": owner,
                        "packet_id": packet_id,
                        "task_title": subtask_title,
                        "track_path": track_path,
                        "source_section": source_section,
                    }
                )
            if track_path and source_section:
                lines.extend([
                    "Refs:",
                    f"- @track: {track_path}#{source_section}",
                ])

    return lines


def _render_v2_interface_task_lines(
    *,
    parent_task_id: str,
    interface_tasks: list[dict[str, object]],
    task_index_rows: list[dict[str, str]] | None = None,
) -> list[str]:
    lines: list[str] = []
    for idx, item in enumerate(interface_tasks, start=1):
        task_id = _normalize_value(str(item.get("task_id", "")))
        interface_id = _normalize_value(str(item.get("interface_id", "")))
        owner = _normalize_value(str(item.get("owner", "")))
        task_no = f"{parent_task_id}.{idx}"
        method = _normalize_value(str(item.get("method", "")))
        path = _normalize_value(str(item.get("path", "")))
        page_module = _normalize_value(str(item.get("page_module", "")))
        action = _normalize_value(str(item.get("action", "")))
        title_tail = " ".join(part for part in [method, path] if part) or page_module or _normalize_value(str(item.get("method_path", "")))
        title_parts = [f"`{task_id}`" if task_id else "", f"`{interface_id}`" if interface_id else "", title_tail]
        rendered_title = ' '.join(part for part in title_parts if part)
        lines.extend(["", f"### {task_no} {rendered_title}"])

        trace_refs = _join_ref_values(list(item.get("trace_id_refs", [])))
        case_refs = _join_ref_values(list(item.get("case_id_refs", [])))
        evidence_id = _normalize_value(str(item.get("evidence_id", "")))
        release_gate_refs = _join_ref_values(list(item.get("release_gate_refs", [])))
        concurrency = _normalize_value(str(item.get("concurrency", "")))
        auth = _normalize_value(str(item.get("auth", "")))

        if trace_refs:
            lines.append(f"- [ ] 覆盖功能点：{trace_refs}")
        if owner == "backend":
            if method or path:
                lines.append(f"- [ ] 后端实现：`{method}` `{path}`".replace("`` ", "").replace(" ``", ""))
            if auth:
                lines.append(f"- [ ] 鉴权与权限：{auth}")
            if concurrency:
                lines.append(f"- [ ] 幂等/并发约束：{concurrency}")
        else:
            if page_module:
                lines.append(f"- [ ] 前端模块：{page_module}")
            if action:
                lines.append(f"- [ ] 联调动作：{action}")
        if case_refs:
            lines.append(f"- [ ] 用例绑定：{case_refs}")
        if evidence_id:
            lines.append(f"- [ ] 证据归档：{evidence_id}")
        if release_gate_refs:
            lines.append(f"- [ ] 放行门禁：{release_gate_refs}")
        if len(lines) > 0 and lines[-1].startswith("### "):
            lines.append("- [ ] 完成该接口任务并记录实际结果。")

        track_path = _normalize_value(str(item.get("track_path", "")))
        source_section = _normalize_value(str(item.get("source_section", "")))
        integration_track_path = _normalize_value(str(item.get("integration_track_path", "")))
        integration_source_section = _normalize_value(str(item.get("integration_source_section", "")))
        if task_index_rows is not None:
            task_index_rows.append(
                {
                    "row_type": "interface",
                    "task_id": task_no,
                    "owner": owner,
                    "packet_id": task_id or interface_id,
                    "task_title": rendered_title,
                    "track_path": track_path,
                    "source_section": source_section,
                }
            )
        ref_lines: list[str] = []
        if track_path and source_section:
            ref_lines.append(f"- @track: {track_path}#{source_section}")
        if integration_track_path and integration_source_section:
            ref_lines.append(f"- @track: {integration_track_path}#{integration_source_section}")
        if ref_lines:
            lines.extend(["Refs:", *ref_lines])

    return lines


def _escape_markdown_table_cell(value: str) -> str:
    return (value or "").replace("|", "｜").replace("\n", " ").strip()


def _render_v2_write_packet_task_index_body(task_index_rows: list[dict[str, str]]) -> list[str]:
    lines = [
        "- 本节由 `harden_package.py` 自动维护，禁止手工修改 `HA_AUTO` 块内容。",
        "- 续接新会话时：先定位 `task_id`，再按 `track_path + source_section` 回到接口矩阵或 `execution-packets` 真相源。",
        "",
        f"- 当前共生成 `{len(task_index_rows)}` 条回链记录（含接口级任务、执行包节点与展开子任务）。",
        "",
        "| row_type | task_id | task_node_id | owner | packet_id | task_title | track_path | source_section |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    if not task_index_rows:
        lines.extend(
            [
                "",
                "- 当前未生成任何接口级或 execution-packet 任务回链；请先补齐接口矩阵或 `execution-packets/*.md` 再执行 `harden_package.py`。",
            ]
        )
        return lines

    for row in task_index_rows:
        lines.append(
            "| {row_type} | {task_id} | {task_node_id} | {owner} | {packet_id} | {task_title} | {track_path} | {source_section} |".format(
                row_type=_escape_markdown_table_cell(str(row.get("row_type", ""))),
                task_id=_escape_markdown_table_cell(str(row.get("task_id", ""))),
                task_node_id=_escape_markdown_table_cell(str(row.get("task_node_id", ""))),
                owner=_escape_markdown_table_cell(str(row.get("owner", ""))),
                packet_id=_escape_markdown_table_cell(str(row.get("packet_id", ""))),
                task_title=_escape_markdown_table_cell(str(row.get("task_title", ""))),
                track_path=_escape_markdown_table_cell(str(row.get("track_path", ""))),
                source_section=_escape_markdown_table_cell(str(row.get("source_section", ""))),
            )
        )
    return lines


def _upsert_v2_write_packet_task_index(package_path: Path, task_index_rows: list[dict[str, str]]) -> bool:
    track_path = package_path / "tracks/implementation/write-packets.md"
    if not track_path.exists():
        return False

    content = _read_text(track_path)
    updated, changed = _upsert_marked_block_in_section(
        content,
        "自动生成的任务回链索引",
        _render_v2_write_packet_task_index_body(task_index_rows),
        begin_marker=WRITE_PACKET_INDEX_BEGIN,
        end_marker=WRITE_PACKET_INDEX_END,
        insert_before_heading="目录",
    )
    if changed:
        _write_text(track_path, updated)
    return changed


def _render_v2_checklist_task_lines(
    *,
    task_id: str,
    title: str,
    sections: dict[str, list[str]],
    ordered_titles: list[str],
    expand_items_as_subtasks: bool = False,
) -> list[str]:
    if not any(sections.get(section) for section in ordered_titles):
        return []

    lines = ["", f"### {task_id} {title}"]
    next_substep = 1
    for section_title in ordered_titles:
        items = sections.get(section_title, [])
        if not items:
            continue
        section_task_id = f"{task_id}.{next_substep}"
        lines.extend(["", f"### {section_task_id} {section_title}"])
        if expand_items_as_subtasks:
            for item_index, item in enumerate(items, start=1):
                item_task_id = f"{section_task_id}.{item_index}"
                lines.extend(
                    [
                        "",
                        f"### {item_task_id} {item}",
                        "- [ ] 执行该用例并记录实际结果。",
                        "- [ ] 留存至少一类证据（截图 / 接口响应 / 日志 / 数据快照）。",
                        "- [ ] 若失败，补充失败现象、定位线索与是否阻断放行。",
                    ]
                )
        else:
            for item in items:
                lines.append(f"- [ ] {item}")
        next_substep += 1
    return lines


def _load_v2_existing_task_checkbox_states(task_path: Path) -> dict[str, dict[str, str]]:
    if not task_path.exists():
        return {}

    content = _read_text(task_path)
    node_key_by_task_id = {
        node.task_id: (node.node_id or node.task_id)
        for node in parse_task_nodes(content)
    }
    states: dict[str, dict[str, str]] = {}
    current_task_key = ""
    for raw_line in _split_lines(content):
        header_match = re.match(r"^###\s+([0-9]+(?:\.[0-9]+)*)\s+.+?$", raw_line)
        if header_match:
            task_id = _normalize_value(header_match.group(1))
            current_task_key = node_key_by_task_id.get(task_id, task_id)
            states.setdefault(current_task_key, {})
            continue

        if not current_task_key:
            continue

        item_match = re.match(r"^-\s+\[([ √X\-?])\]\s+(.+?)\s*$", raw_line)
        if not item_match:
            continue

        item_text = _normalize_value(item_match.group(2))
        if item_text:
            states.setdefault(current_task_key, {})[item_text] = item_match.group(1)

    return states


def _apply_v2_existing_task_checkbox_states(
    task_lines: list[str],
    existing_states: dict[str, dict[str, str]],
) -> list[str]:
    if not existing_states:
        return task_lines

    node_key_by_task_id = {
        node.task_id: (node.node_id or node.task_id)
        for node in parse_task_nodes("\n".join(task_lines))
    }
    merged_lines: list[str] = []
    current_task_key = ""
    current_task_id = ""
    for raw_line in task_lines:
        header_match = re.match(r"^###\s+([0-9]+(?:\.[0-9]+)*)\s+.+?$", raw_line)
        if header_match:
            current_task_id = _normalize_value(header_match.group(1))
            current_task_key = node_key_by_task_id.get(current_task_id, current_task_id)
            merged_lines.append(raw_line)
            continue

        item_match = re.match(r"^-\s+\[([ √X\-?])\]\s+(.+?)\s*$", raw_line)
        if current_task_key and item_match:
            item_text = _normalize_value(item_match.group(2))
            saved_status = existing_states.get(current_task_key, {}).get(item_text)
            if not saved_status and current_task_id:
                saved_status = existing_states.get(current_task_id, {}).get(item_text)
            if saved_status:
                merged_lines.append(f"- [{saved_status}] {item_match.group(2)}")
                continue

        merged_lines.append(raw_line)

    return merged_lines


def _build_v2_doc_stage_lines() -> list[str]:
    return [
        "",
        "## 1. 阶段 A：需求澄清、文档先行与方案冻结",
        "",
        "### 1.1 冻结 Pre-mortem 与功能点闭环目标",
        "- [ ] 冻结 `prd / business-flow / interaction-flow`，明确失败场景、触发信号、预防动作与功能点五字段目标卡。",
        "Refs:",
        "- @track: tracks/product/prd.md#Pre-mortem（预演失败）",
        "- @track: tracks/product/prd.md#功能点闭环卡片（五字段）",
        "- @track: tracks/product/business-flow.mmd",
        "- @track: tracks/ux/interaction-flow.mmd",
        "",
        "### 1.2 冻结研发契约与追溯矩阵",
        "- [ ] 冻结 `frontend / backend / fe-be-contract / document-link-matrix(按需)`，明确逐功能接口/字段/交互/测试矩阵、功能点五字段闭环卡与追溯矩阵，并确认对接文档已显式引用前端/后端研发文档。",
        "Refs:",
        "- @track: tracks/frontend/implementation-and-interaction.md#逐功能交互矩阵（开工必备）",
        "- @track: tracks/frontend/implementation-and-interaction.md#功能点闭环卡对齐",
        "- @track: tracks/backend/api-spec.md#逐功能接口/字段矩阵（开工必备）",
        "- @track: tracks/backend/api-spec.md#功能点闭环卡对齐",
        "- @track: tracks/integration/fe-be-contract.md#逐功能接口/字段/交互/测试总矩阵（开工必备）",
        "- @track: tracks/integration/fe-be-contract.md#功能点五字段闭环卡（强制）",
        "- @track: tracks/integration/fe-be-contract.md#需求 / 契约 / 测试 / 证据追溯矩阵",
        "",
        "### 1.3 冻结 DoD、测试文档与 Release Gate / 主代理收口门禁",
        "- [ ] 冻结 `execution-packets / test-cases / test-procedure / release-gate`，明确 DoD、跨角色 UAT、Release Gate 与 Postmortem 触发规则。",
        "Refs:",
        "- @track: tracks/implementation/execution-packets/backend.md#功能点 DoD 冻结（强制）",
        "- @track: tracks/test/test-cases.md#功能点五字段核验用例",
        "- @track: tracks/test/test-procedure.md#跨角色 UAT 执行步骤",
        "- @track: tracks/acceptance/release-gate.md#Pre-mortem 门禁",
        "- @track: tracks/acceptance/release-gate.md#Release Gate 放行门禁",
    ]


def _build_v2_prototype_stage_lines(
    prototype_context: dict[str, str | bool],
    prototype_summary: str,
    write_packet_details: dict[str, list[dict[str, object]]],
    task_index_rows: list[dict[str, str]],
) -> list[str]:
    writer_role = str(prototype_context.get("writer_role", "ha_prototype_writer"))
    reviewer_role = str(prototype_context.get("reviewer_role", "ha_prototype_reviewer"))

    if prototype_context.get("needs_clarification"):
        return [
            "",
            f"## 2. 阶段 B：{PROTOTYPE_STAGE_TITLE_ZH}",
            "",
            "### 2.1 创建方案包时先确认是否设置高保真原型",
            f"- [ ] 以 `tracks/ui/prototype-delivery.md` 为真相源，创建方案包时先阻断并确认是否设置原型，以及后续交付路径（当前：{prototype_summary}）。",
            "Refs:",
            "- @track: tracks/ui/prototype-delivery.md#产出前置判定",
            "- @track: tracks/ui/prototype-delivery.md#需求澄清闭环",
            "",
            "### 2.2 若需要原型，冻结原型工程环境与交付路径",
            "- [ ] 明确交付物类型、框架同步策略、原型源码工程目录、原型交付物导出目录与静态原型边界；未清零阻塞项前禁止进入正式开发。",
            "Refs:",
            "- @track: tracks/ui/prototype-delivery.md#原型工程环境",
            "- @track: tracks/ui/prototype-delivery.md#交付与验收",
            "",
            "### 2.3 若需要原型，完成原型执行包与专项评审",
            f"- [ ] 按 owner=`prototype_frontend` 准备原型执行包，并约束 `{writer_role}` / `{reviewer_role}` 的职责边界；原型未放行前，正式前端实现保持阻断。",
            "Refs:",
            "- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵",
            "- @track: tracks/implementation/execution-packets/prototype-frontend.md#执行包列表",
            "- @track: tracks/ui/prototype-spec.md#页面到原型工程映射",
            "- @track: tracks/ui/prototype-spec.md#原型资源",
        ]

    lines = [
        "",
        f"## 2. 阶段 B：{PROTOTYPE_STAGE_TITLE_ZH}",
        "",
        "### 2.1 冻结原型判定与交付路径",
        f"- [ ] 按 `tracks/ui/prototype-delivery.md` 收口高保真原型前置判定与交付路径（当前：{prototype_summary}）。",
        "Refs:",
        "- @track: tracks/ui/prototype-delivery.md#产出前置判定",
        "- @track: tracks/ui/prototype-delivery.md#需求澄清闭环",
        "- @track: tracks/ui/prototype-delivery.md#原型工程环境",
        "",
        "### 2.2 落原型工程与导出物",
        f"- [ ] 按 owner=`prototype_frontend` 的执行包，由 `{writer_role}` 在独立原型源码工程目录落静态原型并导出交付物；禁止与正式前端代码并行混写。",
        "Refs:",
        "- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵",
        "- @track: tracks/implementation/execution-packets/prototype-frontend.md#执行包列表",
        "- @track: tracks/ui/prototype-spec.md#页面到原型工程映射",
        "- @track: tracks/ui/prototype-spec.md#原型资源",
    ]

    prototype_packets = write_packet_details.get("prototype_frontend", [])
    if prototype_packets:
        lines.extend(
            _render_v2_packet_task_lines(
                parent_task_id="2.2",
                packets=prototype_packets,
                task_index_rows=task_index_rows,
            )
        )

    lines.extend(
        [
            "",
            "### 2.3 完成原型专项评审并冻结实现口径",
            f"- [ ] 由 `{reviewer_role}` 完成原型可实现性、保真度、框架同步与导出完整性审查；原型未放行前，禁止进入正式前端实现。",
            "Refs:",
            "- @track: tracks/ui/prototype-delivery.md#交付与验收",
            "- @track: tracks/acceptance/release-gate.md#Release Gate 放行门禁",
        ]
    )
    return lines


def _build_v2_execution_gate_lines(*, stage_no: int, stage_label: str, has_prototype_stage: bool) -> list[str]:
    execution_gate_copy = build_execution_gate_copy(has_prototype_stage)
    gate_text = f"- [ ] {execution_gate_copy['description']}"
    refs = [
        "- @track: tracks/frontend/implementation-and-interaction.md#逐功能交互矩阵（开工必备）",
        "- @track: tracks/backend/api-spec.md#逐功能接口/字段矩阵（开工必备）",
        "- @track: tracks/integration/fe-be-contract.md#逐功能接口/字段/交互/测试总矩阵（开工必备）",
        "- @track: tracks/test/test-cases.md#逐功能测试矩阵（开工必备）",
        "- @track: tracks/integration/fe-be-contract.md#冻结结论",
        "- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵",
        "- @track: tracks/implementation/execution-packets/backend.md#执行包列表",
        "- @track: tracks/implementation/execution-packets/frontend.md#执行包列表",
        "- @track: tracks/implementation/execution-packets/default.md#执行包列表",
        "- @track: tracks/acceptance/release-gate.md#DoD 冻结门禁",
        "- @track: tracks/acceptance/release-gate.md#契约 / 追溯矩阵门禁",
    ]
    if has_prototype_stage:
        refs.insert(3, "- @track: tracks/implementation/execution-packets/prototype-frontend.md#执行包列表")
    else:
        refs.insert(0, "- @track: tracks/product/prd.md#目标与范围")
    return [
        "",
        f"## {stage_no}. 阶段 {stage_label}：{execution_gate_copy['stage_title']}",
        "",
        f"### {stage_no}.1 {execution_gate_copy['section_title']}",
        gate_text,
        "Refs:",
        *refs,
    ]


def _build_v2_backend_task_lines(
    *,
    stage_no: int,
    step_no: int,
    has_prototype_stage: bool,
    write_packet_details: dict[str, list[dict[str, object]]],
    interface_task_details: dict[str, object],
    task_view_context: dict[str, str | bool],
    task_index_rows: list[dict[str, str]],
) -> list[str]:
    use_interface_mode = bool(task_view_context.get("use_interface_task_mode"))
    backend_interface_tasks = list(interface_task_details.get("backend", [])) if use_interface_mode else []
    task_text = (
        "- [ ] 按冻结后的后端接口文档、前后端对接文档与接口级任务矩阵实现正式后端改动，不得反向改写原型/契约口径。"
        if has_prototype_stage and backend_interface_tasks
        else "- [ ] 按冻结后的后端接口文档、前后端对接文档与接口级任务矩阵实现正式后端改动。"
        if backend_interface_tasks
        else "- [ ] 按冻结后的后端接口文档、前后端对接文档与 backend execution packet 实现正式后端改动，不得反向改写原型/契约口径。"
        if has_prototype_stage
        else "- [ ] 按冻结后的后端接口文档、前后端对接文档与 backend execution packet 实现正式后端改动。"
    )
    lines = ["", f"### {stage_no}.{step_no} 正式后端开发", task_text, "Refs:"]
    if backend_interface_tasks:
        lines.extend(
            [
                f"- @track: tracks/backend/api-spec.md#{BACKEND_INTERFACE_TASK_MATRIX_HEADING}",
                f"- @track: tracks/integration/fe-be-contract.md#{INTEGRATION_INTERFACE_CHAIN_HEADING}",
                "- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵",
            ]
        )
        lines.extend(
            _render_v2_interface_task_lines(
                parent_task_id=f"{stage_no}.{step_no}",
                interface_tasks=backend_interface_tasks,
                task_index_rows=task_index_rows,
            )
        )
        return lines

    lines.extend(
        [
            "- @track: tracks/backend/api-spec.md#接口清单",
            "- @track: tracks/integration/fe-be-contract.md#冻结结论",
            "- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵",
            "- @track: tracks/implementation/execution-packets/backend.md#执行包列表",
        ]
    )
    backend_packets = write_packet_details.get("backend", [])
    if backend_packets:
        lines.extend(
            _render_v2_packet_task_lines(
                parent_task_id=f"{stage_no}.{step_no}",
                packets=backend_packets,
                task_index_rows=task_index_rows,
            )
        )
    return lines


def _build_v2_frontend_task_lines(
    *,
    stage_no: int,
    step_no: int,
    has_prototype_stage: bool,
    write_packet_details: dict[str, list[dict[str, object]]],
    interface_task_details: dict[str, object],
    task_view_context: dict[str, str | bool],
    task_index_rows: list[dict[str, str]],
) -> list[str]:
    use_interface_mode = bool(task_view_context.get("use_interface_task_mode"))
    frontend_interface_tasks = list(interface_task_details.get("frontend", [])) if use_interface_mode else []
    lines = ["", f"### {stage_no}.{step_no} 正式前端开发"]
    if frontend_interface_tasks:
        lines.extend(
            [
                "- [ ] 以后端契约、前端实现文档与接口级联调任务矩阵为真相源推进正式前端；未冻结接口不得跳过契约直接实现。",
                "Refs:",
                f"- @track: tracks/frontend/implementation-and-interaction.md#{FRONTEND_INTERFACE_TASK_MATRIX_HEADING}",
                f"- @track: tracks/integration/fe-be-contract.md#{INTEGRATION_INTERFACE_CHAIN_HEADING}",
                "- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵",
            ]
        )
        lines.extend(
            _render_v2_interface_task_lines(
                parent_task_id=f"{stage_no}.{step_no}",
                interface_tasks=frontend_interface_tasks,
                task_index_rows=task_index_rows,
            )
        )
        return lines

    if has_prototype_stage:
        lines.extend(
            [
                "- [ ] 以后端契约、冻结原型与 frontend execution packet 为真相源实现正式前端；禁止跳过原型直接改动交互口径。",
                "Refs:",
                "- @track: tracks/frontend/implementation-and-interaction.md#与高保真原型对齐",
                "- @track: tracks/ui/prototype-spec.md#页面到原型工程映射",
                "- @track: tracks/integration/fe-be-contract.md#冻结结论",
                "- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵",
                "- @track: tracks/implementation/execution-packets/frontend.md#执行包列表",
            ]
        )
    else:
        lines.extend(
            [
                "- [ ] 以后端契约、前端实现文档与 frontend execution packet 为真相源实现正式前端；若后续补入原型轨道，必须先回到 design 阶段冻结再继续。",
                "Refs:",
                "- @track: tracks/frontend/implementation-and-interaction.md#页面与入口",
                "- @track: tracks/frontend/implementation-and-interaction.md#关键交互",
                "- @track: tracks/integration/fe-be-contract.md#冻结结论",
                "- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵",
                "- @track: tracks/implementation/execution-packets/frontend.md#执行包列表",
            ]
        )

    frontend_packets = write_packet_details.get("frontend", [])
    if frontend_packets:
        lines.extend(
            _render_v2_packet_task_lines(
                parent_task_id=f"{stage_no}.{step_no}",
                packets=frontend_packets,
                task_index_rows=task_index_rows,
            )
        )
    return lines


def _build_v2_execution_clarification_lines(*, stage_no: int, step_no: int) -> list[str]:
    return [
        "",
        f"### {stage_no}.{step_no} 补齐正式实现 owner / execution-packets",
        "- [ ] 当前 `owner-matrix / execution-packets` 仍无法判断正式实现由后端、前端还是两者共同承担；请先补齐正式代码 owner 与 execution packet，再重新执行 `harden_package.py`，不要脑补 FE/BE 任务。",
        "Refs:",
        "- @track: tracks/implementation/owner-matrix.md#Track: 文件所有权矩阵",
        "- @track: tracks/implementation/execution-packets/backend.md#执行包列表",
        "- @track: tracks/implementation/execution-packets/frontend.md#执行包列表",
        "- @track: tracks/implementation/execution-packets/default.md#执行包列表",
        "- @track: tracks/integration/fe-be-contract.md#冻结结论",
    ]


def _build_v2_acceptance_stage_lines(
    *,
    stage_no: int,
    stage_label: str,
    acceptance_detail_context: dict[str, dict[str, list[str]]],
    task_view_context: dict[str, str | bool],
    write_packet_details: dict[str, list[dict[str, object]]],
    task_index_rows: list[dict[str, str]],
) -> list[str]:
    is_code_quality_only = bool(task_view_context.get("acceptance_code_quality_only"))
    acceptance_stage_copy = build_acceptance_stage_copy(is_code_quality_only)
    stage_title = acceptance_stage_copy["stage_title"]
    task_title = acceptance_stage_copy["task_title"]
    task_description = acceptance_stage_copy["task_description"]
    lines = [
        "",
        f"## {stage_no}. 阶段 {stage_label}：{stage_title}",
        "",
        f"### {stage_no}.1 {task_title}",
        f"- [ ] {task_description}",
        "Refs:",
        "- @track: tracks/integration/fe-be-contract.md#逐功能接口/字段/交互/测试总矩阵（开工必备）",
        "- @track: tracks/backend/api-spec.md#逐功能接口/字段矩阵（开工必备）",
        "- @track: tracks/frontend/implementation-and-interaction.md#逐功能交互矩阵（开工必备）",
        "- @track: tracks/test/test-cases.md#逐功能测试矩阵（开工必备）",
        "- @track: tracks/test/test-cases.md#功能点五字段核验用例",
        "- @track: tracks/test/test-cases.md#跨角色 UAT 用例（强制）",
        "- @track: tracks/test/test-procedure.md#跨角色 UAT 执行步骤",
        "- @track: tracks/acceptance/release-gate.md#Pre-mortem 门禁",
        "- @track: tracks/acceptance/release-gate.md#Release Gate 放行门禁",
        "- @track: tracks/acceptance/release-gate.md#复盘门禁（Blameless Postmortem）",
    ]

    next_substep = 1
    parent_task_id = f"{stage_no}.1"
    default_packets = write_packet_details.get("default", [])
    if default_packets:
        lines.extend(
            _render_v2_packet_task_lines(
                parent_task_id=parent_task_id,
                packets=default_packets,
                start_index=next_substep,
                task_index_rows=task_index_rows,
            )
        )
        next_substep += len(default_packets)

    release_gate_sections = acceptance_detail_context.get("release_gate", {})
    release_gate_lines = _render_v2_checklist_task_lines(
        task_id=f"{parent_task_id}.{next_substep}",
        title="Release Gate 与主代理收口门禁细项（来自 `release-gate`）",
        sections=release_gate_sections,
        ordered_titles=[
            "Pre-mortem 门禁",
            "DoD 冻结门禁",
            "契约 / 追溯矩阵门禁",
            "跨角色 UAT 门禁",
            "终端用户可见面门禁",
            "Release Gate 放行门禁",
            "接口与知识库门禁",
            "放行结论（必填）",
            "复盘门禁（Blameless Postmortem）",
        ],
        expand_items_as_subtasks=bool(task_view_context.get("release_gate_expand_items")),
    )
    if release_gate_lines:
        lines.extend(release_gate_lines)
        next_substep += 1

    test_case_sections = acceptance_detail_context.get("test_cases", {})
    test_case_lines = _render_v2_checklist_task_lines(
        task_id=f"{parent_task_id}.{next_substep}",
        title="关键测试用例细项（来自 `test-cases`）",
        sections=test_case_sections,
        ordered_titles=[
            "正向用例",
            "负向用例",
            "边界用例",
            "功能点五字段核验用例",
            "逐功能测试矩阵（开工必备）",
            "跨角色 UAT 用例（强制）",
            "回归用例",
        ],
        expand_items_as_subtasks=True,
    )
    if test_case_lines:
        lines.extend(test_case_lines)
    return lines


def _build_v2_task_lines(
    feature: str,
    *,
    pkg_type: str,
    complexity_initial: str,
    complexity_review: str,
    delivery_mode: str,
    final_confirm: str,
    missing_tracks: list[str],
    prototype_context: dict[str, str | bool],
    implementation_context: dict[str, bool],
    write_packet_details: dict[str, list[dict[str, object]]],
    interface_task_details: dict[str, object],
    acceptance_detail_context: dict[str, dict[str, list[str]]],
    task_view_context: dict[str, str | bool],
) -> tuple[list[str], list[dict[str, str]]]:
    task_index_rows: list[dict[str, str]] = []
    task_lines: list[str] = [
        f"# 视图-任务清单: {feature}",
        "",
        f"> **@pkg_type:** {pkg_type}",
        f"> **@complexity_initial:** {complexity_initial}",
        f"> **@complexity_review:** {complexity_review}",
        f"> **@delivery_mode:** {delivery_mode}",
        f"> **@acceptance_mode:** {task_view_context.get('acceptance_mode_display', 'STANDARD（标准模式：跨角色 UAT、Release Gate 与主代理收口）')}",
        f"> **@task_api_granularity:** {task_view_context.get('task_api_granularity_raw', '') or 'FEATURE'}",
        f"> **@granularity_level:** {task_view_context.get('granularity_level_raw', '') or 'L0'}",
        f"> **@parallel_ready:** {task_view_context.get('parallel_ready_raw', '') or 'FALSE'}",
        f"> **@final_confirm:** {final_confirm}",
        "> **@plan_version:** v2",
        f"> {build_no_prototype_stage_alias_summary(str(prototype_context.get('intent_code', 'UNKNOWN')))}",
        f"> {EXECUTION_SSOT_REFERENCE_NOTE_ZH}",
    ]

    if missing_tracks:
        task_lines.extend(
            [
                "",
                "## 0. 结构阻断",
                "",
                "### 0.1 补齐缺失 tracks",
                "- [ ] 先补齐缺失的 `tracks/*` 后再继续 harden / validate，避免在非完整真相源上推进任务。",
                "Refs:",
            ]
        )
        task_lines.extend(f"- [缺失] {rel}" for rel in missing_tracks)

    phase_a_needed = bool(prototype_context.get("needs_prototype")) or bool(
        prototype_context.get("needs_clarification")
    )
    prototype_summary = " / ".join(
        [
            f"intent={_meta_display(str(prototype_context.get('intent_raw', '')))}",
            f"delivery={_meta_display(str(prototype_context.get('delivery_raw', '')))}",
            f"framework_sync={_meta_display(str(prototype_context.get('framework_sync_raw', '')))}",
            f"workspace={_meta_display(str(prototype_context.get('workspace_dir', '')))}",
            f"output={_meta_display(str(prototype_context.get('output_dir', '')))}",
        ]
    )

    task_lines.extend(_build_v2_doc_stage_lines())
    if phase_a_needed:
        task_lines.extend(
            _build_v2_prototype_stage_lines(
                prototype_context,
                prototype_summary,
                write_packet_details,
                task_index_rows,
            )
        )

    exec_stage_no = 3 if phase_a_needed else 2
    exec_stage_label = "C" if phase_a_needed else "B"
    acceptance_stage_no = 4 if phase_a_needed else 3
    acceptance_stage_label = "D" if phase_a_needed else "C"

    task_lines.extend(
        _build_v2_execution_gate_lines(
            stage_no=exec_stage_no,
            stage_label=exec_stage_label,
            has_prototype_stage=phase_a_needed,
        )
    )

    next_step = 2
    if implementation_context.get("has_backend_work"):
        task_lines.extend(
            _build_v2_backend_task_lines(
                stage_no=exec_stage_no,
                step_no=next_step,
                has_prototype_stage=phase_a_needed,
                write_packet_details=write_packet_details,
                interface_task_details=interface_task_details,
                task_view_context=task_view_context,
                task_index_rows=task_index_rows,
            )
        )
        next_step += 1

    if implementation_context.get("has_frontend_work"):
        task_lines.extend(
            _build_v2_frontend_task_lines(
                stage_no=exec_stage_no,
                step_no=next_step,
                has_prototype_stage=phase_a_needed,
                write_packet_details=write_packet_details,
                interface_task_details=interface_task_details,
                task_view_context=task_view_context,
                task_index_rows=task_index_rows,
            )
        )
        next_step += 1

    if implementation_context.get("needs_execution_clarification"):
        task_lines.extend(
            _build_v2_execution_clarification_lines(stage_no=exec_stage_no, step_no=next_step)
        )

    task_lines.extend(
        _build_v2_acceptance_stage_lines(
            stage_no=acceptance_stage_no,
            stage_label=acceptance_stage_label,
            acceptance_detail_context=acceptance_detail_context,
            task_view_context=task_view_context,
            write_packet_details=write_packet_details,
            task_index_rows=task_index_rows,
        )
    )
    return task_lines, task_index_rows


def _find_track_heading(track_content: str) -> str:
    for line in (track_content or "").splitlines():
        raw = line.strip()
        if raw.startswith("#"):
            return raw.lstrip("#").strip()
        if raw.startswith("%%"):
            return raw.lstrip("%").strip()
    return ""


def _render_v2_outputs(package_path: Path) -> tuple[dict[str, str], list[str], list[str], list[dict[str, str]]]:
    manifest_path = package_path / "manifest.md"
    manifest = _read_text(manifest_path) if manifest_path.exists() else ""
    meta = _extract_manifest_metadata(manifest)

    feature = package_path.name
    if manifest:
        m = re.search(r"^#\s+方案包清单:\s*(.+?)\s*$", manifest, re.MULTILINE)
        if m:
            feature = (m.group(1) or "").strip() or feature

    conditional_tracks = [rel for rel in V2_CONDITIONAL_TRACKS if (package_path / rel).exists()]
    ordered_tracks = list(dict.fromkeys([*V2_REQUIRED_TRACKS, *conditional_tracks, *V2_OPTIONAL_TRACKS]))
    existing_tracks: list[str] = []
    missing_tracks: list[str] = []
    track_titles: dict[str, str] = {}
    for rel in ordered_tracks:
        p = package_path / rel
        if p.exists():
            existing_tracks.append(rel)
            track_titles[rel] = _find_track_heading(_read_text(p))
        else:
            missing_tracks.append(rel)

    now_text = datetime.now().isoformat(timespec="seconds")
    pkg_type = meta.get("pkg_type", "implementation")
    complexity_initial = meta.get("complexity_initial", "UNKNOWN（未评估/待复核）")
    complexity_review = meta.get("complexity_review", "UNKNOWN（未评估/待复核）")
    delivery_mode = meta.get("delivery_mode", "NORMAL（普通交付（必须同步知识库））")
    final_confirm = meta.get("final_confirm", "NO（未收口定稿/禁止执行）")

    why_lines: list[str] = [
        f"# 视图-变更提案: {feature}",
        "",
        f"> **@pkg_type:** {pkg_type}",
        f"> **@complexity_initial:** {complexity_initial}",
        f"> **@complexity_review:** {complexity_review}",
        f"> **@delivery_mode:** {delivery_mode}",
        f"> **@final_confirm:** {final_confirm}",
        "> **@plan_version:** v2",
        "",
        "## 说明",
        "- 本文件由 `harden_package.py` 生成/覆盖；`outputs/why.md` 与 `outputs/how.md` 禁止手工编辑。",
        "- 若需调整事实，请修改 `tracks/*` 后重新执行 harden。",
        "",
        "## 真相源与口径锚点",
        f"- 生成时间: {now_text}",
        f"- manifest: `../manifest.md`",
        "- tracks 真相源（按冻结顺序）:",
    ]
    for rel in ordered_tracks:
        if rel in existing_tracks:
            title = track_titles.get(rel, "")
            if title:
                why_lines.append(f"- `[{rel}](../{rel})` - {title}")
            else:
                why_lines.append(f"- `[{rel}](../{rel})`")
        else:
            why_lines.append(f"- `[缺失] {rel}`")

    how_lines: list[str] = [
        f"# 视图-技术设计: {feature}",
        "",
        f"> **@pkg_type:** {pkg_type}",
        f"> **@complexity_initial:** {complexity_initial}",
        f"> **@complexity_review:** {complexity_review}",
        f"> **@delivery_mode:** {delivery_mode}",
        f"> **@final_confirm:** {final_confirm}",
        "> **@plan_version:** v2",
        "",
        "## 说明",
        "- 本文件为 tracks 的链接视图，主代理负责收口后统一 harden。",
        "",
        "## 口径与证据",
    ]
    for rel in existing_tracks:
        how_lines.append(f"- `[{rel}](../{rel})`")
    if missing_tracks:
        how_lines.append("")
        how_lines.append("## 待补齐 tracks")
        for rel in missing_tracks:
            how_lines.append(f"- `[缺失] {rel}`")

    conditional_link_index_lines: list[str] = []
    if "tracks/implementation/document-link-matrix.md" in existing_tracks:
        conditional_link_index_lines.append(
            "- `tracks/implementation/document-link-matrix.md` 为条件增强轨道；命中时 `outputs/how.md` 必须显式回链该矩阵，用于说明新增真相源、依赖传播与同步边界。"
        )

    how_lines.extend(
        [
            "",
            "## 链接索引",
            "- `tracks/*` 为真相源；`outputs/why.md` 与 `outputs/how.md` 为只读链接视图。",
            *conditional_link_index_lines,
            "- `outputs/task.md` 的结构、编号与 Refs 由 `harden_package.py` 维护；checkbox 执行状态允许主代理按真实进度回写。",
            "- 重新执行 `harden_package.py` 时，会按 `task_id + checklist 文本` 尽量保留已有 checkbox 状态。",
            "- 如需调整事实性口径，先修改 `tracks/*`，再重新执行 `harden_package.py`。",
        ]
    )

    prototype_context = _load_v2_prototype_context(package_path)
    implementation_context = _load_v2_implementation_context(package_path)
    write_packet_details = _load_v2_execution_packet_details(package_path)
    acceptance_detail_context = _load_v2_acceptance_detail_context(package_path)
    task_view_context = _load_v2_task_view_context(package_path)
    interface_task_details = _load_v2_interface_task_details(package_path)
    if task_view_context.get("use_interface_task_mode"):
        implementation_context["has_backend_work"] = implementation_context["has_backend_work"] or bool(interface_task_details.get("backend"))
        implementation_context["has_frontend_work"] = implementation_context["has_frontend_work"] or bool(interface_task_details.get("frontend"))
        implementation_context["needs_execution_clarification"] = not (
            implementation_context["has_backend_work"] or implementation_context["has_frontend_work"]
        )
    task_lines, task_index_rows = _build_v2_task_lines(
        feature,
        pkg_type=pkg_type,
        complexity_initial=complexity_initial,
        complexity_review=complexity_review,
        delivery_mode=delivery_mode,
        final_confirm=final_confirm,
        missing_tracks=missing_tracks,
        prototype_context=prototype_context,
        implementation_context=implementation_context,
        write_packet_details=write_packet_details,
        interface_task_details=interface_task_details,
        acceptance_detail_context=acceptance_detail_context,
        task_view_context=task_view_context,
    )
    existing_task_content = _read_text(package_path / "outputs/task.md") if (package_path / "outputs/task.md").exists() else ""
    task_node_id_strategy = _meta_code(meta.get("task_node_id_strategy", "")) or "TRACE_INTERFACE_NUMBER"
    task_lines, task_node_id_map = inject_task_node_ids(
        task_lines,
        existing_task_content=existing_task_content,
        strategy=task_node_id_strategy,
    )
    for row in task_index_rows:
        task_id = _normalize_value(str(row.get("task_id", "")))
        if task_id:
            row["task_node_id"] = task_node_id_map.get(task_id, "")
    existing_task_states = _load_v2_existing_task_checkbox_states(package_path / "outputs/task.md")
    task_lines = _apply_v2_existing_task_checkbox_states(task_lines, existing_task_states)

    outputs = {
        "outputs/why.md": "\n".join(why_lines).rstrip() + "\n",
        "outputs/how.md": "\n".join(how_lines).rstrip() + "\n",
        "outputs/task.md": "\n".join(task_lines).rstrip() + "\n",
    }
    return outputs, existing_tracks, missing_tracks, task_index_rows


def _write_outputs_sha256(package_path: Path) -> Path:
    outputs_dir = package_path / "outputs"
    digest_map: dict[str, str] = {}
    for rel in ("why.md", "how.md", "task.md"):
        p = outputs_dir / rel
        if p.exists():
            digest_map[f"outputs/{rel}"] = hashlib.sha256(p.read_bytes()).hexdigest()
    target = package_path / "outputs_sha256.json"
    target.write_text(json.dumps(digest_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def _harden_package_v2(package_path: Path, project_root: Path) -> ExecutionReport:
    report = ExecutionReport("harden_package")
    report.set_context(package_path=str(package_path), project_root=str(project_root), plan_version="v2")

    manifest_path = package_path / "manifest.md"
    tracks_dir = package_path / "tracks"
    outputs_dir = package_path / "outputs"
    for p, desc in (
        (manifest_path, "manifest.md"),
        (tracks_dir, "tracks/"),
        (outputs_dir, "outputs/"),
    ):
        if not p.exists():
            report.mark_failed("检查 v2 结构", ["补齐 manifest/tracks/outputs"], f"缺少 {desc}: {p}")
            return report
    report.mark_completed("检查 v2 结构", str(package_path), "检查 manifest/tracks/outputs 均存在")

    outputs, existing_tracks, missing_tracks, task_index_rows = _render_v2_outputs(package_path)
    for rel, content in outputs.items():
        target = package_path / rel
        _write_text(target, content)
        report.mark_completed(f"生成 {rel}", str(target), "检查文件存在且为最新生成视图")

    write_packets_path = package_path / "tracks/implementation/write-packets.md"
    write_packets_changed = _upsert_v2_write_packet_task_index(package_path, task_index_rows)
    if write_packets_changed:
        report.mark_completed(
            "硬化 tracks/implementation/write-packets.md",
            str(write_packets_path),
            "检查自动任务回链索引与 outputs/task.md 的 packet/subtask 编号一致",
        )
    else:
        report.mark_completed(
            "硬化 tracks/implementation/write-packets.md",
            str(write_packets_path),
            "无需变更（自动任务回链索引已与 outputs/task.md 对齐）",
        )

    digest_file = _write_outputs_sha256(package_path)
    report.mark_completed("生成 outputs_sha256.json", str(digest_file), "检查 outputs 哈希落盘")
    report.set_context(existing_tracks=existing_tracks, missing_tracks=missing_tracks)
    report.mark_success(str(package_path))
    return report


def _harden_package_v1(package_path: Path, project_root: Path) -> ExecutionReport:
    report = ExecutionReport("harden_package")
    report.set_context(package_path=str(package_path), project_root=str(project_root))

    why_path = package_path / "why.md"
    how_path = package_path / "how.md"
    task_path = package_path / "task.md"

    for p in (why_path, how_path, task_path):
        if not p.exists():
            report.mark_failed("检查方案包文件", ["补齐 why.md/how.md/task.md"], f"缺少文件: {p}")
            return report

    why_md = _read_text(why_path)
    how_md = _read_text(how_path)
    task_md = _read_text(task_path)
    report.mark_completed("读取方案包", str(package_path), "检查 why/how/task 可打开且为 UTF-8")

    impact = _extract_impact_block(why_md)
    delta_modules = _extract_bold_item(impact, "模块")
    delta_files = _extract_bold_item(impact, "文件")
    delta_apis = _extract_bold_item(impact, "API")
    delta_data = _extract_bold_item(impact, "数据")

    wiki_refs = _resolve_wiki_paths(project_root)

    # how.md: upsert 四个章节的自动块
    arch_path, arch_exists = wiki_refs["arch"]
    api_path, api_exists = wiki_refs["api"]
    data_path, data_exists = wiki_refs["data"]

    gate_flags = {
        "arch": _is_unknown_value(delta_modules) and _is_unknown_value(delta_files),
        "adr": True,  # 默认保守：决策是否存在往往需要人工确认/显式记录
        "api": _is_unknown_value(delta_apis),
        "data": _is_unknown_value(delta_data),
    }

    how_changed = False

    how_md, changed = _upsert_auto_block_in_section(
        how_md,
        "架构设计",
        [
            _render_ref_line(arch_path, arch_exists, "架构 SSOT"),
            "- 本方案增量清单（自动汇总，需人工复核）：",
            _render_delta_line("模块", delta_modules, "请在 why.md#影响范围与边界 的 `- **模块:** ...` 补齐"),
            _render_delta_line("主要文件/目录", delta_files, "请在 why.md#影响范围与边界 的 `- **文件:** ...` 补齐"),
            "- [?] 待确认：是否需要补充 mermaid 架构图（仅当存在跨模块/跨服务边界调整时）",
        ],
    )
    how_changed = how_changed or changed

    how_md, changed = _upsert_auto_block_in_section(
        how_md,
        "架构决策 ADR",
        [
            "- 目的：记录“有长期影响/有多方案权衡”的关键决策，避免口径漂移。",
            "- 写法建议：每条 ADR 至少包含：上下文/决策/理由/替代方案/影响/回滚。",
            "- [?] 待确认：本方案是否存在必须记录的 ADR（如接口兼容策略、权限门禁策略、数据迁移策略）。",
        ],
    )
    how_changed = how_changed or changed

    how_md, changed = _upsert_auto_block_in_section(
        how_md,
        "API设计",
        [
            _render_ref_line(api_path, api_exists, "API SSOT"),
            "- 本方案 API 增量清单（自动汇总，需人工复核）：",
            _render_delta_line("API", delta_apis, "请在 why.md#影响范围与边界 的 `- **API:** ...` 补齐"),
            "- 约束：未在真相源出现的接口/字段/枚举，不得在此写死；请用 `[?] 待确认` 标记并在 task.md 落 Gate 任务。",
        ],
    )
    how_changed = how_changed or changed

    how_md, changed = _upsert_auto_block_in_section(
        how_md,
        "数据模型",
        [
            _render_ref_line(data_path, data_exists, "数据模型 SSOT"),
            "- 本方案数据增量清单（自动汇总，需人工复核）：",
            _render_delta_line("数据", delta_data, "请在 why.md#影响范围与边界 的 `- **数据:** ...` 补齐"),
            "- 约束：如涉及 DDL/迁移，请明确：变更脚本路径、回滚策略、兼容窗口。",
        ],
    )
    how_changed = how_changed or changed

    if how_changed:
        _write_text(how_path, how_md)
        report.mark_completed("硬化 how.md", str(how_path), "检查四个章节存在且包含 HA_AUTO 自动块")
    else:
        report.mark_completed("硬化 how.md", str(how_path), "无需变更（已存在自动块或章节已齐全）")

    # task.md: 注入 Gate 任务
    task_md, harden_block_changed = _upsert_task_harden_block(task_md, gate_flags, wiki_refs)
    task_md, security_section_changed = _upsert_task_security_section(task_md)
    task_changed = harden_block_changed or security_section_changed
    if task_changed:
        _write_text(task_path, task_md)
        report.mark_completed("硬化 task.md", str(task_path), "检查 0 章包含 HA_AUTO 自动块/Gate 任务，且存在“安全检查”章节骨架")
    else:
        report.mark_completed("硬化 task.md", str(task_path), "无需变更（已存在自动块/安全检查章节）")

    report.mark_success(str(package_path))
    return report


def harden_package(package_path: Path, project_root: Path) -> ExecutionReport:
    if _is_v2_package(package_path):
        return _harden_package_v2(package_path, project_root)
    return _harden_package_v1(package_path, project_root)


def _resolve_package_path(arg: str, project_root: Path) -> Path:
    p = Path(arg)
    if p.is_dir():
        return p

    plan_v1 = get_plan_path(str(project_root)) / arg
    if plan_v1.is_dir():
        return plan_v1

    plan_v2 = project_root / "helloagents" / "plan_v2" / arg
    if plan_v2.is_dir():
        return plan_v2

    raise FileNotFoundError(f"方案包不存在: {arg}")


@script_error_handler
def main() -> None:
    setup_encoding()
    parser = argparse.ArgumentParser(description="硬化 HelloAgents_v8 方案包（how.md/task.md）")
    parser.add_argument("package", help="方案包名称（如 202501201234_feature）或方案包目录路径")
    parser.add_argument("--path", default=None, help="项目根目录（默认: 当前目录）")
    args = parser.parse_args()

    project_root = validate_base_path(args.path)
    package_path = _resolve_package_path(args.package, project_root)

    report = harden_package(package_path, project_root)
    report.print_report()
    raise SystemExit(0 if report.success else 1)


if __name__ == "__main__":
    main()
