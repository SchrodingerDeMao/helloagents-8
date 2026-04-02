#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
方案包硬化脚本（HelloAgents_v7，支持 v1/v2）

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
    python harden_package.py F:/gudingzichan-management/helloagents/plan/202602271457_xxx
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

# 确保能找到同目录下的 utils 模块
sys.path.insert(0, str(Path(__file__).parent))
from utils import (  # noqa: E402
    ExecutionReport,
    get_plan_path,
    script_error_handler,
    setup_encoding,
    validate_base_path,
)

AUTO_BEGIN = "<!-- HA_AUTO:BEGIN package-harden:v1 -->"
AUTO_END = "<!-- HA_AUTO:END package-harden:v1 -->"

HOW_SECTIONS = [
    "架构设计",
    "架构决策 ADR",
    "API设计",
    "数据模型",
]

V2_REQUIRED_TRACKS = [
    "tracks/ssot/contract.md",
    "tracks/product/prd.md",
    "tracks/ux/pages.md",
    "tracks/ux/states.md",
    "tracks/ui/design-tokens.md",
    "tracks/review/risk-gate.md",
]

V2_OPTIONAL_TRACKS = [
    "tracks/backend/api-impact.md",
    "tracks/frontend/page-plan.md",
    "tracks/test/test-plan.md",
]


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


def _upsert_auto_block_in_section(md: str, heading: str, auto_body_lines: list[str]) -> Tuple[str, bool]:
    """
    保证 how.md 中存在 `## {heading}`，并在该 section 内 upsert 自动块（不覆盖人工正文）。
    """
    lines = _split_lines(md)
    start, end = _find_section_range(lines, heading)
    changed = False

    auto_block = [AUTO_BEGIN] + auto_body_lines + [AUTO_END]

    if start is None:
        # 插入新章节：优先放在 “安全与性能” 前；否则追加到末尾
        insert_at = len(lines)
        for i, line in enumerate(lines):
            if re.match(r"^##\s+安全与性能\s*$", line):
                insert_at = i
                break
        new_section = [f"## {heading}", ""] + auto_block + ["", ""]
        lines[insert_at:insert_at] = new_section
        changed = True
        return "\n".join(lines).rstrip() + "\n", changed

    # section 存在：在 section 内 upsert 自动块
    section_lines = lines[start:end]
    try:
        b = section_lines.index(AUTO_BEGIN)
        e = section_lines.index(AUTO_END, b + 1)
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


def _extract_manifest_metadata(manifest: str) -> dict[str, str]:
    meta: dict[str, str] = {}
    pattern = re.compile(r"^>\s*\*\*@(?P<key>[a-zA-Z0-9_]+):\*\*\s*(?P<value>.*)\s*$", re.MULTILINE)
    for m in pattern.finditer(manifest or ""):
        meta[m.group("key")] = (m.group("value") or "").strip()
    return meta


def _find_track_heading(track_content: str) -> str:
    for line in (track_content or "").splitlines():
        raw = line.strip()
        if raw.startswith("#"):
            return raw.lstrip("#").strip()
    return ""


def _render_v2_outputs(package_path: Path) -> tuple[dict[str, str], list[str], list[str]]:
    manifest_path = package_path / "manifest.md"
    manifest = _read_text(manifest_path) if manifest_path.exists() else ""
    meta = _extract_manifest_metadata(manifest)

    feature = package_path.name
    if manifest:
        m = re.search(r"^#\s+方案包清单:\s*(.+?)\s*$", manifest, re.MULTILINE)
        if m:
            feature = (m.group(1) or "").strip() or feature

    ordered_tracks = V2_REQUIRED_TRACKS + V2_OPTIONAL_TRACKS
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
        "- 本文件由 `harden_package.py` 生成/覆盖；禁止手工编辑 `outputs/*`。",
        "- 若需调整事实，请修改 `tracks/*` 后重新执行 harden。",
        "",
        "## 口径与证据",
        f"- 生成时间: {now_text}",
        f"- manifest: `manifest.md`",
        "- tracks 真相源（按冻结顺序）:",
    ]
    for rel in ordered_tracks:
        if rel in existing_tracks:
            title = track_titles.get(rel, "")
            if title:
                why_lines.append(f"- `[{rel}]({rel})` - {title}")
            else:
                why_lines.append(f"- `[{rel}]({rel})`")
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
        "## 链接索引",
    ]
    for rel in existing_tracks:
        how_lines.append(f"- `[{rel}]({rel})`")
    if missing_tracks:
        how_lines.append("")
        how_lines.append("## 待补齐 tracks")
        for rel in missing_tracks:
            how_lines.append(f"- `[缺失] {rel}`")

    task_lines: list[str] = [
        f"# 视图-任务清单: {feature}",
        "",
        f"> **@pkg_type:** {pkg_type}",
        f"> **@complexity_initial:** {complexity_initial}",
        f"> **@complexity_review:** {complexity_review}",
        f"> **@delivery_mode:** {delivery_mode}",
        f"> **@final_confirm:** {final_confirm}",
        "> **@plan_version:** v2",
        "",
        "## 1. v2 结构校准",
    ]

    seq = 1
    for rel in existing_tracks:
        label = track_titles.get(rel, "").replace("Track:", "").strip()
        title = label if label else rel.replace("tracks/", "")
        task_lines.extend(
            [
                "",
                f"### 1.{seq} 对齐 {title}",
                f"- [ ] 复核 `{rel}` 内容并完成口径收口（如需改动，仅修改 tracks 后重跑 harden）。",
                "Refs:",
                "- @ssot: tracks/ssot/contract.md#结构约定",
                f"- @track: {rel}#锚点待补齐",
            ]
        )
        seq += 1

    task_lines.extend(
        [
            "",
            "## 2. 执行闭环门禁",
            "",
            "### 2.1 导出 issues 台账并校验统计",
            "- [ ] 执行 plan2csv（默认不启用 --split-checkbox），检查 `issues_stats.txt` 的 `###` 数量与 issues 行数一致。",
            "Refs:",
            "- @ssot: tracks/ssot/contract.md#任务源",
            "- @track: tracks/test/test-plan.md#回归计划",
            "",
            "### 2.2 迁移门禁演练（dry-run/backup/yes）",
            "- [ ] 按 `migrate_package.py` 门禁执行 dry-run 与写入演练，验证可恢复与证据落盘。",
            "Refs:",
            "- @ssot: tracks/ssot/contract.md#migrate-门禁",
            "- @track: tracks/review/risk-gate.md#发布门禁",
        ]
    )

    outputs = {
        "outputs/why.md": "\n".join(why_lines).rstrip() + "\n",
        "outputs/how.md": "\n".join(how_lines).rstrip() + "\n",
        "outputs/task.md": "\n".join(task_lines).rstrip() + "\n",
    }
    return outputs, existing_tracks, missing_tracks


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

    outputs, existing_tracks, missing_tracks = _render_v2_outputs(package_path)
    for rel, content in outputs.items():
        target = package_path / rel
        _write_text(target, content)
        report.mark_completed(f"生成 {rel}", str(target), "检查文件存在且为最新生成视图")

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
    parser = argparse.ArgumentParser(description="硬化 HelloAgents_v7 方案包（how.md/task.md）")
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
