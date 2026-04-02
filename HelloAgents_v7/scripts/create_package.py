#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建 HelloAgents_v7 方案包（v1/v2）

Usage:
    python create_package.py <feature-name> [--path <base-path>] [--plan-version <v1|v2>]
        [--type <implementation|overview>]
        [--complexity-initial <TWEAK|LIGHT|STANDARD|UNKNOWN>]
        [--complexity-review <TWEAK|LIGHT|STANDARD|UNKNOWN>]
        [--delivery-mode <NORMAL|CLOSE_LOOP>]

Examples:
    python create_package.py user-login
    python create_package.py api-refactor --plan-version v1
    python create_package.py c1-planv2 --plan-version v2 --path F:/repo
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict

sys.path.insert(0, str(Path(__file__).parent))
from utils import (  # noqa: E402
    ExecutionReport,
    generate_package_name,
    get_plan_path,
    get_template_loader,
    get_workspace_path,
    setup_encoding,
    validate_base_path,
)

TEMPLATE_WHY = "plan-why-template.md"
TEMPLATE_HOW = "plan-how-template.md"
TEMPLATE_TASK = "plan-task-template.md"

V2_TEMPLATE_MANIFEST = "planv2-manifest-template.md"
V2_TEMPLATE_OUTPUT_WHY = "planv2-output-why-template.md"
V2_TEMPLATE_OUTPUT_HOW = "planv2-output-how-template.md"
V2_TEMPLATE_OUTPUT_TASK = "planv2-output-task-template.md"

V2_TRACK_TEMPLATE_MAP = {
    "tracks/ssot/contract.md": "planv2-track-ssot-contract-template.md",
    "tracks/product/prd.md": "planv2-track-product-prd-template.md",
    "tracks/ux/pages.md": "planv2-track-ux-pages-template.md",
    "tracks/ux/states.md": "planv2-track-ux-states-template.md",
    "tracks/ui/design-tokens.md": "planv2-track-ui-design-tokens-template.md",
    "tracks/backend/api-impact.md": "planv2-track-backend-api-impact-template.md",
    "tracks/frontend/page-plan.md": "planv2-track-frontend-page-plan-template.md",
    "tracks/test/test-plan.md": "planv2-track-test-test-plan-template.md",
    "tracks/review/risk-gate.md": "planv2-track-review-risk-gate-template.md",
}

V2_OUTPUT_TEMPLATE_MAP = {
    "outputs/why.md": V2_TEMPLATE_OUTPUT_WHY,
    "outputs/how.md": V2_TEMPLATE_OUTPUT_HOW,
    "outputs/task.md": V2_TEMPLATE_OUTPUT_TASK,
}

META_LINE_RE = re.compile(r"^>\s*\*\*@(?P<key>[a-zA-Z0-9_]+):\*\*\s*(?P<value>.*)\s*$")

COMPLEXITY_DESC_ZH = {
    "TWEAK": "单点小改、实现路径明确、无高风险",
    "LIGHT": "局部变更，需要简要设计",
    "STANDARD": "跨模块/多路径/架构变化/高风险",
    "UNKNOWN": "未评估/待复核",
}

DELIVERY_MODE_DESC_ZH = {
    "NORMAL": "普通交付（必须同步知识库）",
    "CLOSE_LOOP": "闭环交付（同步知识库 + 记忆体 + 本地 commit）",
}


def _format_meta_line(key: str, value: str) -> str:
    return f"> **@{key}:** {value}"


def _set_metadata_block(content: str, meta: Dict[str, str], order: list[str]) -> str:
    if not meta:
        return content

    keys = set(meta.keys())
    meta_lines = [_format_meta_line(k, meta[k]) for k in order if k in meta and meta[k]]
    if not meta_lines:
        return content

    lines = content.splitlines()
    filtered: list[str] = []
    for line in lines:
        m = META_LINE_RE.match(line.lstrip())
        if m and m.group("key") in keys:
            continue
        filtered.append(line)
    lines = filtered

    heading_idx = None
    for idx, raw in enumerate(lines):
        if raw.lstrip().startswith("#"):
            heading_idx = idx
            break

    if heading_idx is None:
        return ("\n".join(meta_lines + [""] + lines)).rstrip() + "\n"

    insert_at = heading_idx + 1
    while insert_at < len(lines) and lines[insert_at].strip() == "":
        insert_at += 1

    block = meta_lines + [""]
    lines[insert_at:insert_at] = block
    return "\n".join(lines).rstrip() + "\n"


def _format_complexity_value(level: str) -> str:
    code = (level or "").strip().upper()
    desc = COMPLEXITY_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_delivery_mode_value(mode: str) -> str:
    code = (mode or "").strip().upper()
    desc = DELIVERY_MODE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _fill_placeholders(content: str, replacements: Dict[str, str]) -> str:
    for old, new in replacements.items():
        content = content.replace(old, new)
    return content


def _create_unique_package_dir(base_dir: Path, original_name: str, report: ExecutionReport) -> tuple[Path, str]:
    max_retries = 100
    for version in range(1, max_retries + 1):
        package_name = original_name if version == 1 else f"{original_name}_v{version}"
        package_path = base_dir / package_name
        try:
            package_path.mkdir(exist_ok=False)
            report.mark_completed("创建方案包目录", str(package_path), "检查目录存在且为新建目录")
            report.set_context(package_name=package_name, package_path=str(package_path))
            return package_path, package_name
        except FileExistsError:
            continue
    raise RuntimeError(f"超过最大重试次数 ({max_retries})，存在大量同名方案包")


def _read_template_or_default(template_name: str, default_content: str) -> str:
    loader = get_template_loader()
    tpl = loader.load(template_name)
    return tpl if tpl is not None else default_content


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def _default_v2_manifest(feature: str) -> str:
    return (
        f"# 方案包清单: {feature}\n\n"
        "## 说明\n"
        "- 本文件为 v2 方案包元信息入口。\n"
        "- `tracks/*` 是真相源；`outputs/*` 是生成视图（禁止手工编辑 outputs）。\n"
    )


def _default_v2_output_why(feature: str) -> str:
    return (
        f"# 视图-变更提案: {feature}\n\n"
        "## 说明\n"
        "- 本文件由 `harden_package.py` 生成/覆盖。\n"
        "- 若需修改事实，请更新 `tracks/*` 后重新 harden。\n"
        "\n## 链接索引\n"
        "- `tracks/ssot/contract.md`\n"
        "- `tracks/product/prd.md`\n"
        "- `tracks/review/risk-gate.md`\n"
    )


def _default_v2_output_how(feature: str) -> str:
    return (
        f"# 视图-技术设计: {feature}\n\n"
        "## 说明\n"
        "- 本文件由 `harden_package.py` 生成/覆盖。\n"
        "- 主代理负责收口 `tracks/*`，再统一生成 outputs。\n"
        "\n## 链接索引\n"
        "- `tracks/backend/api-impact.md`\n"
        "- `tracks/frontend/page-plan.md`\n"
        "- `tracks/test/test-plan.md`\n"
    )


def _default_v2_output_task(feature: str) -> str:
    return (
        f"# 视图-任务清单: {feature}\n\n"
        "## 1. 初始化任务\n\n"
        "### 1.1 核对 v2 结构与真相源\n"
        "- [ ] 核对 `tracks/*` 与 `outputs/*` 基础结构，并确认 `outputs/task.md` 为唯一任务源。\n"
        "Refs:\n"
        "- @ssot: tracks/ssot/contract.md#结构约定\n"
        "- @track: tracks/product/prd.md#目标与范围\n"
    )


def _default_v2_track(relative_path: str) -> str:
    title = relative_path.replace("tracks/", "")
    return (
        f"# Track: {title}\n\n"
        "## 目标\n"
        "- [待补充] 仅记录真相源事实，不在此自创字段/接口/状态。\n"
    )


def _create_v1_package(
    *,
    feature: str,
    base_path: str | None,
    pkg_type: str,
    complexity_initial: str,
    complexity_review: str,
    delivery_mode: str,
) -> ExecutionReport:
    report = ExecutionReport("create_package")
    report.set_context(
        feature=feature,
        plan_version="v1",
        pkg_type=pkg_type,
        complexity_initial=complexity_initial,
        complexity_review=complexity_review,
        delivery_mode=delivery_mode,
        base_path=base_path or "cwd",
    )

    plan_path = get_plan_path(base_path)
    original_name = generate_package_name(feature)
    plan_path.mkdir(parents=True, exist_ok=True)
    report.mark_completed("创建 plan/ 目录", str(plan_path), "检查目录是否存在")

    try:
        package_path, package_name = _create_unique_package_dir(plan_path, original_name, report)
    except Exception as exc:
        report.mark_failed("创建方案包目录", ["创建 why.md", "创建 how.md", "创建 task.md"], str(exc))
        return report

    loader = get_template_loader()
    why_template = loader.load(TEMPLATE_WHY)
    how_template = loader.load(TEMPLATE_HOW)
    task_template = loader.load(TEMPLATE_TASK)
    if why_template is None or how_template is None or task_template is None:
        report.mark_failed(
            "加载模板",
            ["创建 why.md", "创建 how.md", "创建 task.md"],
            "缺少 plan-why/plan-how/plan-task 模板",
        )
        return report

    replacements = {"[功能名称]": feature, "YYYYMMDDHHMM_<feature>": package_name}
    why_content = _fill_placeholders(why_template, replacements)
    how_content = _fill_placeholders(how_template, replacements)
    if pkg_type == "overview":
        task_content = (
            f"# 任务清单: {feature}\n\n"
            f"目录: `helloagents/plan/{package_name}/`\n\n"
            "> **@pkg_type:** overview\n"
            "> 无执行任务（概述文档，不进入开发实施阶段）\n"
        )
    else:
        task_content = _fill_placeholders(task_template, replacements)

    why_content = _set_metadata_block(
        why_content,
        {
            "pkg_type": pkg_type,
            "complexity_initial": _format_complexity_value(complexity_initial),
            "complexity_review": _format_complexity_value(complexity_review),
            "delivery_mode": _format_delivery_mode_value(delivery_mode),
            "final_confirm": "NO（未收口定稿/禁止执行）",
        },
        ["pkg_type", "complexity_initial", "complexity_review", "delivery_mode", "final_confirm"],
    )
    how_content = _set_metadata_block(how_content, {"pkg_type": pkg_type}, ["pkg_type"])
    task_content = _set_metadata_block(task_content, {"pkg_type": pkg_type}, ["pkg_type"])

    try:
        _write_text(package_path / "why.md", why_content)
        report.mark_completed("创建 why.md", str(package_path / "why.md"), "检查文件存在且非空")
        _write_text(package_path / "how.md", how_content)
        report.mark_completed("创建 how.md", str(package_path / "how.md"), "检查文件存在且非空")
        _write_text(package_path / "task.md", task_content)
        report.mark_completed("创建 task.md", str(package_path / "task.md"), "检查文件存在且包含任务/说明")
    except Exception as exc:
        report.mark_failed("写入方案包文件", ["创建 why.md/how.md/task.md"], str(exc))
        return report

    report.set_context(created_at=datetime.now().isoformat())
    report.mark_success(str(package_path))
    return report


def _create_v2_package(
    *,
    feature: str,
    base_path: str | None,
    pkg_type: str,
    complexity_initial: str,
    complexity_review: str,
    delivery_mode: str,
) -> ExecutionReport:
    report = ExecutionReport("create_package")
    report.set_context(
        feature=feature,
        plan_version="v2",
        pkg_type=pkg_type,
        complexity_initial=complexity_initial,
        complexity_review=complexity_review,
        delivery_mode=delivery_mode,
        base_path=base_path or "cwd",
    )

    workspace = get_workspace_path(base_path)
    plan_v2_path = workspace / "plan_v2"
    plan_v2_path.mkdir(parents=True, exist_ok=True)
    report.mark_completed("创建 plan_v2/ 目录", str(plan_v2_path), "检查目录是否存在")

    original_name = generate_package_name(feature)
    try:
        package_path, package_name = _create_unique_package_dir(plan_v2_path, original_name, report)
    except Exception as exc:
        report.mark_failed("创建方案包目录", ["创建 manifest/tracks/outputs"], str(exc))
        return report

    now_iso = datetime.now().isoformat(timespec="seconds")
    replacements = {
        "[功能名称]": feature,
        "YYYYMMDDHHMM_<feature>": package_name,
        "[方案包目录]": package_name,
        "[创建时间]": now_iso,
        "[生成来源]": "HelloAgents_v7/scripts/create_package.py",
    }

    manifest = _read_template_or_default(V2_TEMPLATE_MANIFEST, _default_v2_manifest(feature))
    manifest = _fill_placeholders(manifest, replacements)
    manifest = _set_metadata_block(
        manifest,
        {
            "plan_version": "v2",
            "pkg_type": pkg_type,
            "complexity_initial": _format_complexity_value(complexity_initial),
            "complexity_review": _format_complexity_value(complexity_review),
            "delivery_mode": _format_delivery_mode_value(delivery_mode),
            "final_confirm": "NO（未收口定稿/禁止执行）",
            "created_at": now_iso,
            "generated_by": "HelloAgents_v7/scripts/create_package.py",
        },
        [
            "plan_version",
            "pkg_type",
            "complexity_initial",
            "complexity_review",
            "delivery_mode",
            "final_confirm",
            "created_at",
            "generated_by",
        ],
    )

    try:
        _write_text(package_path / "manifest.md", manifest)
        report.mark_completed("创建 manifest.md", str(package_path / "manifest.md"), "检查文件存在且元信息完整")

        for rel_path, template_name in V2_TRACK_TEMPLATE_MAP.items():
            default_track = _default_v2_track(rel_path)
            content = _read_template_or_default(template_name, default_track)
            content = _fill_placeholders(content, replacements)
            _write_text(package_path / rel_path, content)
            report.mark_completed(f"创建 {rel_path}", str(package_path / rel_path), "检查文件存在")

        for rel_path, template_name in V2_OUTPUT_TEMPLATE_MAP.items():
            if rel_path == "outputs/why.md":
                default_out = _default_v2_output_why(feature)
            elif rel_path == "outputs/how.md":
                default_out = _default_v2_output_how(feature)
            else:
                default_out = _default_v2_output_task(feature)
            content = _read_template_or_default(template_name, default_out)
            content = _fill_placeholders(content, replacements)
            content = _set_metadata_block(
                content,
                {
                    "pkg_type": pkg_type,
                    "complexity_initial": _format_complexity_value(complexity_initial),
                    "complexity_review": _format_complexity_value(complexity_review),
                    "delivery_mode": _format_delivery_mode_value(delivery_mode),
                    "final_confirm": "NO（未收口定稿/禁止执行）",
                },
                ["pkg_type", "complexity_initial", "complexity_review", "delivery_mode", "final_confirm"],
            )
            _write_text(package_path / rel_path, content)
            report.mark_completed(f"创建 {rel_path}", str(package_path / rel_path), "检查文件存在")
    except Exception as exc:
        report.mark_failed("写入 v2 方案包文件", ["补齐 manifest/tracks/outputs"], str(exc))
        return report

    report.set_context(created_at=now_iso)
    report.mark_success(str(package_path))
    return report


def create_package(
    feature: str,
    base_path: str | None = None,
    pkg_type: str = "implementation",
    complexity_initial: str = "UNKNOWN",
    complexity_review: str | None = None,
    delivery_mode: str = "NORMAL",
    plan_version: str = "v2",
) -> ExecutionReport:
    if complexity_review is None:
        complexity_review = complexity_initial

    version = (plan_version or "v2").strip().lower()
    if version == "v2":
        return _create_v2_package(
            feature=feature,
            base_path=base_path,
            pkg_type=pkg_type,
            complexity_initial=complexity_initial,
            complexity_review=complexity_review,
            delivery_mode=delivery_mode,
        )

    return _create_v1_package(
        feature=feature,
        base_path=base_path,
        pkg_type=pkg_type,
        complexity_initial=complexity_initial,
        complexity_review=complexity_review,
        delivery_mode=delivery_mode,
    )


def main() -> None:
    setup_encoding()
    parser = argparse.ArgumentParser(description="创建 HelloAgents_v7 方案包（v1/v2）")
    parser.add_argument("feature", help="功能名称 (如: user-login, api-refactor)")
    parser.add_argument("--path", default=None, help="项目根目录 (默认: 当前目录)")
    parser.add_argument(
        "--plan-version",
        choices=["v1", "v2"],
        default="v2",
        help="方案包结构版本（默认 v2）",
    )
    parser.add_argument(
        "--type",
        choices=["implementation", "overview"],
        default="implementation",
        help="方案包类型: implementation(实施计划) 或 overview(概述文档)",
    )
    parser.add_argument(
        "--complexity-initial",
        choices=["TWEAK", "LIGHT", "STANDARD", "UNKNOWN"],
        default="UNKNOWN",
        help="复杂度初判（用于写入元信息）",
    )
    parser.add_argument(
        "--complexity-review",
        choices=["TWEAK", "LIGHT", "STANDARD", "UNKNOWN"],
        default=None,
        help="复杂度复核（不传则默认同初判）",
    )
    parser.add_argument(
        "--delivery-mode",
        choices=["NORMAL", "CLOSE_LOOP"],
        default="NORMAL",
        help="交付模式（用于写入元信息）",
    )
    args = parser.parse_args()

    try:
        validate_base_path(args.path)
    except ValueError as exc:
        report = ExecutionReport("create_package")
        report.mark_failed("验证基础路径", ["验证路径", "创建方案包"], str(exc))
        report.print_report()
        raise SystemExit(1)

    feature = args.feature.strip()
    if not feature:
        report = ExecutionReport("create_package")
        report.mark_failed("验证功能名称", ["创建方案包"], "功能名称不能为空")
        report.print_report()
        raise SystemExit(1)

    try:
        generate_package_name(feature)
    except ValueError as exc:
        report = ExecutionReport("create_package")
        report.mark_failed("验证功能名称", ["创建方案包"], str(exc))
        report.print_report()
        raise SystemExit(1)

    report = create_package(
        feature,
        args.path,
        args.type,
        complexity_initial=args.complexity_initial,
        complexity_review=args.complexity_review,
        delivery_mode=args.delivery_mode,
        plan_version=args.plan_version,
    )
    report.print_report()
    raise SystemExit(0 if report.success else 1)


if __name__ == "__main__":
    main()
