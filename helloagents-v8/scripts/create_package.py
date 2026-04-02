#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建 HelloAgents_v8 方案包（v1/v2）

Usage:
    python create_package.py <feature-name> [--path <base-path>] [--plan-version <v1|v2>]
        [--type <implementation|overview>]
        [--complexity-initial <TWEAK|LIGHT|STANDARD|UNKNOWN>]
        [--complexity-review <TWEAK|LIGHT|STANDARD|UNKNOWN>]
        [--delivery-mode <NORMAL|CLOSE_LOOP>]
        [--audience-scope <END_USER|TECHNICAL|MIXED|UNKNOWN>]
        [--prototype-intent <REQUIRED|NOT_REQUIRED|UNKNOWN>]
        [--prototype-delivery <HTML|VUE|REACT|NONE|UNKNOWN>]
        [--prototype-framework-sync <SYNC_WITH_PROJECT|STANDALONE|NA|UNKNOWN>]
        [--prototype-framework-name <name>]
        [--prototype-workspace-dir <path>]
        [--prototype-output-dir <path-or-pattern>]
        [--include-document-link-matrix]

说明：
    创建 v2 implementation 方案包时，必须先明确一次“是否设置原型”。
    若设置原型（--prototype-intent REQUIRED），则继续补齐原型交付物类型、框架同步、源码工程目录与交付物导出目录。
    若原型直接复用现有前端工程：--prototype-workspace-dir 应填写现有工程根目录；--prototype-output-dir 可填写具体目录，或填写页面范围路径（如 `src/views/modules/security-*`）。
    若已判断当前方案包需要新增真相源回链矩阵，可用 --include-document-link-matrix 预创建 `tracks/implementation/document-link-matrix.md`。

Examples:
    python create_package.py user-login --prototype-intent NOT_REQUIRED
    python create_package.py api-refactor --plan-version v1
    python create_package.py doc-first-module --plan-version v2 --path F:/repo --prototype-intent NOT_REQUIRED
    python create_package.py enterprise-security-platform --plan-version v2 --path F:/repo --prototype-intent NOT_REQUIRED --include-document-link-matrix
    # 独立原型工程示例
    python create_package.py ui-revamp --plan-version v2 --path F:/repo --prototype-intent REQUIRED --prototype-delivery VUE --prototype-framework-sync SYNC_WITH_PROJECT --prototype-framework-name "当前项目 Vue 框架" --prototype-workspace-dir deliverables/prototype/vue-app --prototype-output-dir deliverables/prototype/export
    # 复用现有前端工程示例
    python create_package.py ui-revamp --plan-version v2 --path F:/repo --prototype-intent REQUIRED --prototype-delivery VUE --prototype-framework-sync SYNC_WITH_PROJECT --prototype-framework-name "SecuritySystemVue（Vue 2 + Element UI）" --prototype-workspace-dir F:/repo/SecuritySystemVue --prototype-output-dir F:/repo/SecuritySystemVue/src/views/modules/security-*
"""

from __future__ import annotations

import argparse
import textwrap
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict

sys.dont_write_bytecode = True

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
from execution_ssot_text import (  # noqa: E402
    DEFAULT_CSV_ROW_BINDING_MODE,
    DEFAULT_STATUS_SYNC_BACKWRITE_RELEASE_GATE,
    DEFAULT_STATUS_SYNC_CONFLICT_POLICY,
    DEFAULT_STATUS_SYNC_ENABLED,
    DEFAULT_STATUS_SYNC_MODE,
    DEFAULT_TASK_NODE_ID_STRATEGY,
    EXECUTION_SSOT_REFERENCE_NOTE_ZH,
    PROTOTYPE_STAGE_TITLE_ZH,
    STATUS_SYNC_BACKWRITE_RELEASE_GATE_FALSE_SUMMARY_ZH,
    STATUS_SYNC_BACKWRITE_RELEASE_GATE_META_SUMMARY_ZH,
    STATUS_SYNC_BACKWRITE_RELEASE_GATE_TRUE_SUMMARY_ZH,
    STATUS_SYNC_MODE_CSV_MASTER_SUMMARY_ZH,
    STATUS_SYNC_MODE_LEDGER_MASTER_SUMMARY_ZH,
    STATUS_SYNC_MODE_META_SUMMARY_ZH,
    STATUS_SYNC_MODE_TASK_MASTER_SUMMARY_ZH,
    TASK_NODE_BINDING_META_SUMMARY_ZH,
    build_acceptance_stage_copy,
    build_execution_gate_copy,
    build_no_prototype_stage_alias_summary,
)

TEMPLATE_WHY = "plan-why-template.md"
TEMPLATE_HOW = "plan-how-template.md"
TEMPLATE_TASK = "plan-task-template.md"

V2_TEMPLATE_MANIFEST = "planv2-manifest-template.md"
V2_TEMPLATE_OUTPUT_WHY = "planv2-output-why-template.md"
V2_TEMPLATE_OUTPUT_HOW = "planv2-output-how-template.md"
V2_TEMPLATE_OUTPUT_TASK = "planv2-output-task-template.md"

V2_TRACK_TEMPLATE_MAP = {
    "tracks/product/prd.md": "planv2-track-product-prd-template.md",
    "tracks/product/business-flow.mmd": "planv2-track-product-business-flow-template.mmd",
    "tracks/ux/interaction-flow.mmd": "planv2-track-ux-interaction-flow-template.mmd",
    "tracks/frontend/implementation-and-interaction.md": "planv2-track-frontend-implementation-and-interaction-template.md",
    "tracks/backend/api-spec.md": "planv2-track-backend-api-spec-template.md",
    "tracks/integration/fe-be-contract.md": "planv2-track-integration-fe-be-contract-template.md",
    "tracks/ui/prototype-spec.md": "planv2-track-ui-prototype-spec-template.md",
    "tracks/ui/prototype-delivery.md": "planv2-track-ui-prototype-delivery-template.md",
    "tracks/test/test-cases.md": "planv2-track-test-test-cases-template.md",
    "tracks/test/test-procedure.md": "planv2-track-test-test-procedure-template.md",
    "tracks/implementation/write-packets.md": "planv2-track-implementation-write-packets-template.md",
    "tracks/implementation/execution-packets/backend.md": "planv2-track-implementation-execution-packets-backend-template.md",
    "tracks/implementation/execution-packets/frontend.md": "planv2-track-implementation-execution-packets-frontend-template.md",
    "tracks/implementation/execution-packets/prototype-frontend.md": "planv2-track-implementation-execution-packets-prototype-frontend-template.md",
    "tracks/implementation/execution-packets/default.md": "planv2-track-implementation-execution-packets-default-template.md",
    "tracks/implementation/owner-matrix.md": "planv2-track-implementation-owner-matrix-template.md",
    "tracks/acceptance/release-gate.md": "planv2-track-acceptance-release-gate-template.md",
}

V2_CONDITIONAL_TRACK_TEMPLATE_MAP = {
    "tracks/implementation/document-link-matrix.md": "planv2-track-implementation-document-link-matrix-template.md",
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
    "CLOSE_LOOP": "闭环交付（同步知识库 + 记忆体 + 本地提交准备；真正 commit 前仍需确认）",
}

PROTOTYPE_INTENT_DESC_ZH = {
    "REQUIRED": "需要高保真原型",
    "NOT_REQUIRED": "无需高保真原型",
    "UNKNOWN": "待澄清/禁止继续生成实施包",
}

PROTOTYPE_DELIVERY_DESC_ZH = {
    "HTML": "静态 HTML 原型",
    "VUE": "独立 Vue 原型工程",
    "REACT": "独立 React 原型工程",
    "NONE": "不产出原型工程",
    "UNKNOWN": "待澄清/禁止继续生成实施包",
}

PROTOTYPE_FRAMEWORK_SYNC_DESC_ZH = {
    "SYNC_WITH_PROJECT": "与当前项目框架同步",
    "STANDALONE": "独立原型框架/不强制同步当前项目",
    "NA": "不适用",
    "UNKNOWN": "待澄清/禁止继续生成实施包",
}

TASK_RELEASE_GATE_GRANULARITY_DESC_ZH = {
    "GROUPED": "按分组生成门禁任务",
    "ITEMIZED": "逐条生成门禁任务",
}

AUDIENCE_SCOPE_DESC_ZH = {
    "END_USER": "面向普通业务用户",
    "TECHNICAL": "面向开发/运维/实施/排障人员",
    "MIXED": "同时包含业务入口与技术入口",
    "UNKNOWN": "待判定/需在 evaluate 或 design 阶段收口",
}

USER_INPUT_CONTRACT_GATE_DESC_ZH = {
    "ENABLED": "启用终端用户可见面契约门禁，历史字段名保留",
    "DISABLED": "禁用终端用户可见面契约门禁，历史字段名保留",
}

PROGRESSIVE_DISCLOSURE_DESC_ZH = {
    "ENABLED": "启用渐进式披露与接口级冻结",
    "DISABLED": "禁用渐进式披露，保持旧模式兼容",
}

GRANULARITY_LEVEL_DESC_ZH = {
    "L0": "仅冻结功能骨架",
    "L1": "冻结接口注册",
    "L2": "冻结请求/响应字段契约",
    "L3": "冻结证据与放行链路",
}

TASK_API_GRANULARITY_DESC_ZH = {
    "FEATURE": "按功能点拆分任务",
    "INTERFACE": "按接口拆分任务",
}

FIELD_FREEZE_MODE_DESC_ZH = {
    "NONE": "不要求字段冻结",
    "REQUEST_RESPONSE": "同时冻结请求与响应字段",
}

SCORE_REFINE_MODE_DESC_ZH = {
    "ENABLED": "评分输出可执行补齐清单",
    "DISABLED": "评分只输出结论",
}

PARALLEL_UNIT_DESC_ZH = {
    "FEATURE": "按功能点并行",
    "INTERFACE": "按接口并行",
}

PARALLEL_READY_DESC_ZH = {
    "TRUE": "已满足接口级并行开发门禁",
    "FALSE": "尚未满足接口级并行开发门禁",
}

INTERFACE_ID_STRATEGY_DESC_ZH = {
    "METHOD_PATH": "按 METHOD + PATH 规范化生成 interface_id",
    "MANUAL": "人工定义 interface_id",
}

FIELD_ID_STRATEGY_DESC_ZH = {
    "INTERFACE_DIRECTION_PATH": "按 interface_id + direction + json_path 生成 field_id",
    "MANUAL": "人工定义 field_id",
}

STATUS_SYNC_MODE_DESC_ZH = {
    "OFF": "关闭状态同步，仅保留快照导出",
    "TASK_MASTER": STATUS_SYNC_MODE_TASK_MASTER_SUMMARY_ZH,
    "CSV_MASTER": STATUS_SYNC_MODE_CSV_MASTER_SUMMARY_ZH,
    "LEDGER_MASTER": STATUS_SYNC_MODE_LEDGER_MASTER_SUMMARY_ZH,
}

STATUS_SYNC_ENABLED_DESC_ZH = {
    "TRUE": "显式启用 task / CSV 状态同步",
    "FALSE": "默认关闭，需显式命令触发同步链路",
}

STATUS_SYNC_CONFLICT_POLICY_DESC_ZH = {
    "REPORT_AND_STOP": "先报告冲突并停止，等待主代理裁决",
    "PREFER_TASK": "冲突时以 task.md 为准",
    "PREFER_CSV": "冲突时以 CSV 为准",
}

STATUS_SYNC_RELEASE_GATE_DESC_ZH = {
    "TRUE": STATUS_SYNC_BACKWRITE_RELEASE_GATE_TRUE_SUMMARY_ZH,
    "FALSE": STATUS_SYNC_BACKWRITE_RELEASE_GATE_FALSE_SUMMARY_ZH,
}

TASK_NODE_ID_STRATEGY_DESC_ZH = {
    "AUTO_NUMBER": "按当前任务骨架自动生成并在重跑 harden 时尽量保留",
    "TRACE_INTERFACE_NUMBER": "优先基于 traceId/interface_id/引用锚点生成稳定 task_node_id",
    "MANUAL": "允许人工覆盖 task_node_id，但仍保留自动兜底生成",
}

CSV_ROW_BINDING_MODE_DESC_ZH = {
    "STRICT": "严格要求 task_node_id 唯一映射",
    "RELAXED": "预留：允许在缺主键时做受控降级匹配（当前同步脚本未落地）",
}

ACCEPTANCE_MODE_DESC_ZH = {
    "STANDARD": "标准模式：跨角色 UAT、Release Gate 与主代理收口",
    "CODE_QUALITY_ONLY": "显式模式：代码质量验收放行 / 延后线上联调（仅用户显式选择时启用）",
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


def _format_prototype_intent_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = PROTOTYPE_INTENT_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_prototype_delivery_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = PROTOTYPE_DELIVERY_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_prototype_framework_sync_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = PROTOTYPE_FRAMEWORK_SYNC_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_task_release_gate_granularity_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = TASK_RELEASE_GATE_GRANULARITY_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_audience_scope_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = AUDIENCE_SCOPE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_user_input_contract_gate_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = USER_INPUT_CONTRACT_GATE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_progressive_disclosure_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = PROGRESSIVE_DISCLOSURE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_granularity_level_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = GRANULARITY_LEVEL_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_task_api_granularity_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = TASK_API_GRANULARITY_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_field_freeze_mode_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = FIELD_FREEZE_MODE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_score_refine_mode_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = SCORE_REFINE_MODE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_parallel_unit_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = PARALLEL_UNIT_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_parallel_ready_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = PARALLEL_READY_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_interface_id_strategy_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = INTERFACE_ID_STRATEGY_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_field_id_strategy_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = FIELD_ID_STRATEGY_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_status_sync_mode_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = STATUS_SYNC_MODE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_status_sync_enabled_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = STATUS_SYNC_ENABLED_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_status_sync_conflict_policy_value(value: str) -> str:
    code = (value or "").strip().upper().replace("-", "_")
    desc = STATUS_SYNC_CONFLICT_POLICY_DESC_ZH.get(code)
    canonical = code.lower().replace("_", "-")
    return f"{canonical}（{desc}）" if desc else canonical


def _format_status_sync_backwrite_release_gate_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = STATUS_SYNC_RELEASE_GATE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_task_node_id_strategy_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = TASK_NODE_ID_STRATEGY_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _format_csv_row_binding_mode_value(value: str) -> str:
    code = (value or "").strip().upper()
    desc = CSV_ROW_BINDING_MODE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _normalize_acceptance_mode(value: str) -> str:
    code = (value or "").strip().upper()
    return "CODE_QUALITY_ONLY" if code == "CODE_QUALITY_ONLY" else "STANDARD"


def _format_acceptance_mode_value(value: str) -> str:
    code = _normalize_acceptance_mode(value)
    desc = ACCEPTANCE_MODE_DESC_ZH.get(code)
    return f"{code}（{desc}）" if desc else code


def _build_acceptance_mode_replacements(acceptance_mode: str) -> dict[str, str]:
    code = _normalize_acceptance_mode(acceptance_mode)
    acceptance_copy = build_acceptance_stage_copy(code == "CODE_QUALITY_ONLY")
    replacements = {
        "[验收模式说明]": "- 可选元信息：`@acceptance_mode` 用于控制收口阶段的验收口径；默认 `STANDARD`，仅当需求用户显式选择 `CODE_QUALITY_ONLY` 时，才启用“代码质量验收放行 / 延后线上联调”模式。需要原型时落在阶段 D，不需要原型时落在裁剪后的阶段 C。",
        "[阶段D标题]": acceptance_copy["stage_title"],
        "[阶段D任务标题]": acceptance_copy["task_title"],
        "[阶段D任务描述]": acceptance_copy["task_description"],
    }
    if code == "CODE_QUALITY_ONLY":
        replacements.update(
            {
                "[跨角色 UAT / Release Gate 附加条目]": "- [ ] 最小相关代码质量验收通过（编译 / 类型检查 / 静态检查 / 最小必要测试）\n- [ ] 本轮不执行线上联调；延后原因、补验窗口与责任人已明确\n- [ ] 若需要高保真原型，测试步骤与验收口径已基于冻结原型同步更新",
                "[接口与知识库门禁附加条目]": "- [ ] 原型评审结论、代码质量验收记录、线上联调后补计划、备份恢复记录已完成归档",
                "[放行结论条目]": "- [ ] 放行结论已明确为“当前仅按代码质量验收放行，线上联调后补”，并补齐风险残留与回滚说明",
                "[正向用例默认条目]": "- [待补充] 代码实现可编译 / 可构建，核心静态检查通过",
                "[负向用例默认条目]": "- [待补充] 编译失败、类型错误、静态检查异常时应阻断放行",
                "[边界用例默认条目]": "- [待补充] 配置缺失、空值、极值、重复触发等边界在代码层有明确处理",
                "[回归用例默认条目]": "- [待补充] 受影响模块最小回归与后续线上联调补验清单",
                "[测试步骤前置条件条目]": "- [待补充] 本地/CI 可执行编译、类型检查、静态检查、最小必要测试命令\n- [待补充] 已明确线上联调延后原因、补验窗口与责任人",
                "[测试步骤执行步骤条目]": "1. [待补充] 执行编译 / 类型检查 / 静态检查 / 最小必要测试\n2. [待补充] 记录结果、风险残留与后续线上联调补验计划",
                "[测试步骤预期结果条目]": "- [待补充] 代码质量门禁通过，当前允许按代码质量验收放行；线上联调待后续窗口执行",
                "[测试步骤失败回溯条目]": "- [待补充] 失败日志、质量报告、阻断原因与补验入口",
            }
        )
        return replacements

    replacements.update(
        {
            "[跨角色 UAT / Release Gate 附加条目]": "- [ ] 最小相关测试通过\n- [ ] 关键回归通过\n- [ ] 若需要高保真原型，测试步骤与验收口径已基于冻结原型同步更新",
            "[接口与知识库门禁附加条目]": "- [ ] 原型评审结论、接口冒烟记录、联调回归结果、备份恢复记录已完成归档",
            "[放行结论条目]": "- [ ] 放行结论、风险残留、回滚说明已明确并可追溯",
            "[正向用例默认条目]": "- [待补充] 主流程成功路径",
            "[负向用例默认条目]": "- [待补充] 参数异常、权限不足、状态异常",
            "[边界用例默认条目]": "- [待补充] 空值、极值、重复提交、并发",
            "[回归用例默认条目]": "- [待补充] 受影响范围与冒烟清单",
            "[测试步骤前置条件条目]": "- [待补充] 环境、账号、数据准备\n- [待补充] 若需要高保真原型，先确认原型工程、导出物、专项评审结论与“原型已放行、允许进入正式开发”的切换结论均可访问",
            "[测试步骤执行步骤条目]": "1. [待补充] 步骤一\n2. [待补充] 步骤二",
            "[测试步骤预期结果条目]": "- [待补充] 每步预期结果",
            "[测试步骤失败回溯条目]": "- [待补充] 日志、截图、定位入口",
        }
    )
    return replacements


def _build_release_gate_replacements(*, audience_scope: str, task_api_granularity: str) -> dict[str, str]:
    audience_code = (audience_scope or "").strip().upper() or "UNKNOWN"
    granularity_code = (task_api_granularity or "").strip().upper() or "FEATURE"

    if audience_code in {"END_USER", "MIXED"}:
        user_surface_line = "- [ ] 终端用户可见字段、控件、空态、错误态与提示文案均已冻结"
    elif audience_code == "TECHNICAL":
        user_surface_line = "- [-] 当前 `@audience_scope=TECHNICAL`，跳过终端用户可见面门禁；若后续确认存在终端用户入口，改回 `[ ]` 并补齐相关契约。"
    else:
        user_surface_line = "- [ ] 当前 `@audience_scope=UNKNOWN`，需先澄清是否存在终端用户入口，再决定终端用户可见面门禁是否可转为 `[-]`。"

    if granularity_code == "INTERFACE":
        release_gate_lines = "\n".join(
            [
                "- [ ] `interface_registry_coverage`：每个变更接口均存在唯一 `interface_id`",
                "- [ ] `field_registry_coverage`：每个变更接口均存在请求/响应字段冻结记录",
                "- [ ] `task_node_coverage`：`outputs/task.md / execution-packets / integration / test-cases` 均可回链到同一 `interface_id`",
                "- [ ] `parallel_ready_coverage`：仅当全部变更接口达到 `L2` 才允许 `@parallel_ready=TRUE`",
            ]
        )
    else:
        release_gate_lines = "- [-] 当前 `@task_api_granularity=FEATURE`，本轮不强制检查 `interface_registry_coverage / field_registry_coverage / task_node_coverage / parallel_ready_coverage`；若后续切换到 `INTERFACE`，请改回 `[ ]` 并补齐接口级覆盖率。"

    interface_kb_line = "- [ ] 若存在接口契约变化（路径 / 入参 / 返回 / 权限 / 业务语义），已同步 `helloagents/wiki/api.md` 与 `helloagents/CHANGELOG.md` 或等价知识库文件；若本轮无接口契约变化，请显式改为 `[-]` 并注明“无需触发”。"

    return {
        "[终端用户可见面门禁默认条目]": user_surface_line,
        "[Release Gate 放行门禁默认条目]": release_gate_lines,
        "[接口与知识库门禁默认条目]": interface_kb_line,
    }


def _prune_initial_task_view_for_no_prototype(content: str) -> str:
    content = re.sub(r"\n## 2\. 阶段 B：.*?(?=\n## 3\. 阶段 C：)", "\n", content, count=1, flags=re.S)
    replacements = [
        ("\n## 3. 阶段 C：", "\n## 2. 阶段 B："),
        ("\n### 3.1 ", "\n### 2.1 "),
        ("\n### 3.2 ", "\n### 2.2 "),
        ("\n### 3.3 ", "\n### 2.3 "),
        ("\n## 4. 阶段 D：", "\n## 3. 阶段 C："),
        ("\n### 4.1 ", "\n### 3.1 "),
        ("\n### 4.2 ", "\n### 3.2 "),
        ("\n### 4.3 ", "\n### 3.3 "),
    ]
    for old, new in replacements:
        content = content.replace(old, new)
    return content


def _normalize_declared_path(raw: str | None) -> str:
    return (raw or "").strip().replace("\\", "/")


def _contains_glob_pattern(raw: str | None) -> bool:
    normalized = _normalize_declared_path(raw)
    return any(ch in normalized for ch in ("*", "?", "["))


def _resolve_package_path(package_path: Path, declared_path: str) -> Path:
    path = Path(_normalize_declared_path(declared_path))
    if path.is_absolute():
        return path
    return package_path / path


def _resolve_pattern_base_path(package_path: Path, declared_path: str) -> Path | None:
    normalized = _normalize_declared_path(declared_path)
    if not normalized:
        return None
    if not _contains_glob_pattern(normalized):
        return _resolve_package_path(package_path, normalized)

    first_glob = min(idx for idx, ch in enumerate(normalized) if ch in "*?[")
    slash_index = normalized.rfind("/", 0, first_glob)
    if slash_index < 0:
        return None

    base = normalized[:slash_index]
    if not base:
        return None
    return _resolve_package_path(package_path, base)


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except Exception:
        return False


def _looks_like_existing_frontend_workspace(path: Path) -> bool:
    return path.exists() and (
        (path / "package.json").exists() or (path / "src").is_dir() or (path / "index.html").exists()
    )


def _validate_prototype_config(
    *,
    plan_version: str,
    pkg_type: str,
    prototype_intent: str,
    prototype_delivery: str,
    prototype_framework_sync: str,
    prototype_framework_name: str,
    prototype_workspace_dir: str,
    prototype_output_dir: str,
) -> Dict[str, str]:
    intent = (prototype_intent or "UNKNOWN").strip().upper()
    delivery = (prototype_delivery or "UNKNOWN").strip().upper()
    framework_sync = (prototype_framework_sync or "UNKNOWN").strip().upper()
    framework_name = (prototype_framework_name or "").strip()
    workspace_dir = _normalize_declared_path(prototype_workspace_dir)
    output_dir = _normalize_declared_path(prototype_output_dir)

    if plan_version != "v2" or pkg_type != "implementation":
        return {
            "intent": intent,
            "delivery": delivery,
            "framework_sync": framework_sync,
            "framework_name": framework_name,
            "workspace_dir": workspace_dir,
            "output_dir": output_dir,
        }

    if intent not in PROTOTYPE_INTENT_DESC_ZH:
        raise ValueError("prototype_intent 非法；允许值：REQUIRED / NOT_REQUIRED / UNKNOWN")

    if intent == "UNKNOWN":
        return {
            "intent": intent,
            "delivery": "UNKNOWN",
            "framework_sync": "UNKNOWN",
            "framework_name": "待澄清",
            "workspace_dir": "待澄清",
            "output_dir": "待澄清",
        }

    if intent == "NOT_REQUIRED":
        return {
            "intent": intent,
            "delivery": "NONE",
            "framework_sync": "NA",
            "framework_name": "N/A",
            "workspace_dir": "N/A",
            "output_dir": "N/A",
        }

    if delivery not in {"HTML", "VUE", "REACT"}:
        raise ValueError("需要高保真原型时，必须明确交付物类型：HTML / VUE / REACT")

    if not workspace_dir:
        raise ValueError("需要高保真原型时，必须明确原型源码工程目录（--prototype-workspace-dir）")
    if not output_dir:
        raise ValueError("需要高保真原型时，必须明确原型交付物导出目录（--prototype-output-dir）")

    if delivery in {"VUE", "REACT"}:
        if framework_sync not in {"SYNC_WITH_PROJECT", "STANDALONE"}:
            raise ValueError(
                "Vue/React 原型必须明确是否与当前项目框架同步（--prototype-framework-sync=SYNC_WITH_PROJECT|STANDALONE）"
            )
        if not framework_name:
            raise ValueError("Vue/React 原型必须明确框架信息或当前项目框架名称（--prototype-framework-name）")
    else:
        if framework_sync == "UNKNOWN":
            raise ValueError("HTML 原型也必须明确是否需要与当前项目框架同步；若不适用请传 --prototype-framework-sync NA")
        if framework_sync == "SYNC_WITH_PROJECT" and not framework_name:
            raise ValueError("声明与当前项目框架同步时，必须提供框架名称（--prototype-framework-name）")
        if not framework_name:
            framework_name = "N/A"

    return {
        "intent": intent,
        "delivery": delivery,
        "framework_sync": framework_sync,
        "framework_name": framework_name,
        "workspace_dir": workspace_dir,
        "output_dir": output_dir,
    }


def _prototype_feature_slug(feature: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (feature or "").lower()).strip("-")
    return slug or "prototype"


def _prototype_workspace_readme(
    *,
    feature: str,
    delivery: str,
    framework_sync: str,
    framework_name: str,
    workspace_dir: str,
    output_dir: str,
) -> str:
    return (
        f"# 高保真原型工程：{feature}\n\n"
        "## 说明\n"
        f"- 交付物类型：`{delivery}`\n"
        f"- 框架同步策略：`{framework_sync}`\n"
        f"- 框架信息：`{framework_name}`\n"
        f"- 原型源码工程目录：`{workspace_dir}`\n"
        f"- 原型交付物导出目录：`{output_dir}`\n"
        "- 本目录仅用于静态原型实现，不直接承载正式业务代码。\n"
        "- 若要求与当前项目框架同步，请以项目真相源补齐脚手架、组件库与依赖版本。\n"
    )


def _prototype_output_readme(feature: str, output_dir: str) -> str:
    return (
        f"# 高保真原型交付物导出目录：{feature}\n\n"
        f"- 导出目录：`{output_dir}`\n"
        "- 用于存放截图、静态导出物、录屏或评审附件。\n"
        "- 若尚未导出，请保留本目录并在 `tracks/ui/prototype-delivery.md` 中补齐交付状态。\n"
    )


def _prototype_html_files(feature: str) -> Dict[str, str]:
    title = feature.strip() or "Prototype"
    return {
        "index.html": (
            "<!doctype html>\n"
            "<html lang=\"zh-CN\">\n"
            "  <head>\n"
            "    <meta charset=\"UTF-8\" />\n"
            "    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"    <title>{title} - Prototype</title>\n"
            "    <link rel=\"stylesheet\" href=\"./styles.css\" />\n"
            "  </head>\n"
            "  <body>\n"
            "    <main class=\"prototype-shell\">\n"
            f"      <h1>{title}</h1>\n"
            "      <p>请根据 `tracks/ui/prototype-spec.md` 与 `tracks/ui/prototype-delivery.md` 完成高保真静态原型。</p>\n"
            "    </main>\n"
            "  </body>\n"
            "</html>\n"
        ),
        "styles.css": (
            ":root { color-scheme: light; font-family: Inter, system-ui, sans-serif; }\n"
            "body { margin: 0; background: #f5f7fb; color: #111827; }\n"
            ".prototype-shell { max-width: 960px; margin: 0 auto; padding: 48px 24px; }\n"
            "h1 { margin-bottom: 12px; font-size: 32px; }\n"
            "p { line-height: 1.6; }\n"
        ),
    }


def _prototype_vue_files(feature: str) -> Dict[str, str]:
    package_name = f"ha-prototype-{_prototype_feature_slug(feature)}"
    return {
        "package.json": (
            "{\n"
            f"  \"name\": \"{package_name}\",\n"
            "  \"private\": true,\n"
            "  \"type\": \"module\",\n"
            "  \"description\": \"HelloAgents 高保真静态原型工程骨架（Vue）\"\n"
            "}\n"
        ),
        "index.html": (
            "<!doctype html>\n"
            "<html lang=\"zh-CN\">\n"
            "  <head>\n"
            "    <meta charset=\"UTF-8\" />\n"
            "    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"    <title>{feature} - Vue Prototype</title>\n"
            "  </head>\n"
            "  <body>\n"
            "    <div id=\"app\"></div>\n"
            "    <script type=\"module\" src=\"./src/main.ts\"></script>\n"
            "  </body>\n"
            "</html>\n"
        ),
        "src/main.ts": (
            "import './styles.css';\n"
            "import App from './App.vue';\n\n"
            "const root = document.querySelector('#app');\n"
            "if (root) {\n"
            "  root.innerHTML = '';\n"
            "  root.appendChild(document.createElement('div'));\n"
            "}\n"
            "console.log('请按项目真相源补齐 Vue 运行时后挂载 App.vue');\n"
            "void App;\n"
        ),
        "src/App.vue": (
            "<template>\n"
            "  <main class=\"prototype-shell\">\n"
            f"    <h1>{feature}</h1>\n"
            "    <p>请依据方案包文档补齐高保真 Vue 静态原型。</p>\n"
            "  </main>\n"
            "</template>\n\n"
            "<style scoped>\n"
            "  .prototype-shell { padding: 48px 24px; }\n"
            "</style>\n"
        ),
        "src/styles.css": (
            ":root { font-family: Inter, system-ui, sans-serif; color: #111827; background: #f5f7fb; }\n"
            "body { margin: 0; }\n"
        ),
    }


def _prototype_react_files(feature: str) -> Dict[str, str]:
    package_name = f"ha-prototype-{_prototype_feature_slug(feature)}"
    return {
        "package.json": (
            "{\n"
            f"  \"name\": \"{package_name}\",\n"
            "  \"private\": true,\n"
            "  \"type\": \"module\",\n"
            "  \"description\": \"HelloAgents 高保真静态原型工程骨架（React）\"\n"
            "}\n"
        ),
        "index.html": (
            "<!doctype html>\n"
            "<html lang=\"zh-CN\">\n"
            "  <head>\n"
            "    <meta charset=\"UTF-8\" />\n"
            "    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"    <title>{feature} - React Prototype</title>\n"
            "  </head>\n"
            "  <body>\n"
            "    <div id=\"root\"></div>\n"
            "    <script type=\"module\" src=\"./src/main.tsx\"></script>\n"
            "  </body>\n"
            "</html>\n"
        ),
        "src/main.tsx": (
            "import './styles.css';\n"
            "import App from './App';\n\n"
            "console.log('请按项目真相源补齐 React 运行时后挂载 App.tsx');\n"
            "void App;\n"
        ),
        "src/App.tsx": (
            "export default function App() {\n"
            "  return (\n"
            "    <main className=\"prototype-shell\">\n"
            f"      <h1>{feature}</h1>\n"
            "      <p>请依据方案包文档补齐高保真 React 静态原型。</p>\n"
            "    </main>\n"
            "  );\n"
            "}\n"
        ),
        "src/styles.css": (
            ":root { font-family: Inter, system-ui, sans-serif; color: #111827; background: #f5f7fb; }\n"
            "body { margin: 0; }\n"
            ".prototype-shell { padding: 48px 24px; }\n"
        ),
    }


def _prototype_scaffold_files(feature: str, delivery: str) -> Dict[str, str]:
    if delivery == "HTML":
        return _prototype_html_files(feature)
    if delivery == "VUE":
        return _prototype_vue_files(feature)
    return _prototype_react_files(feature)


def _create_prototype_scaffold(
    *,
    package_path: Path,
    feature: str,
    prototype_config: Dict[str, str],
    report: ExecutionReport,
) -> None:
    if prototype_config.get("intent") != "REQUIRED":
        return

    workspace_dir = prototype_config["workspace_dir"]
    output_dir = prototype_config["output_dir"]
    if _contains_glob_pattern(workspace_dir):
        raise ValueError("原型源码工程目录不支持通配符，请传具体工程根目录")

    workspace_path = _resolve_package_path(package_path, workspace_dir)
    output_path = _resolve_package_path(package_path, output_dir) if not _contains_glob_pattern(output_dir) else None
    output_base_path = _resolve_pattern_base_path(package_path, output_dir)

    can_scaffold_workspace = _is_within(workspace_path, package_path) and not _looks_like_existing_frontend_workspace(workspace_path)
    if can_scaffold_workspace:
        workspace_path.mkdir(parents=True, exist_ok=True)
        _write_text(
            workspace_path / "README.md",
            _prototype_workspace_readme(
                feature=feature,
                delivery=prototype_config["delivery"],
                framework_sync=prototype_config["framework_sync"],
                framework_name=prototype_config["framework_name"],
                workspace_dir=workspace_dir,
                output_dir=output_dir,
            ),
        )
        for rel, content in _prototype_scaffold_files(feature, prototype_config["delivery"]).items():
            _write_text(workspace_path / rel, content)
        report.mark_completed(
            "创建高保真原型源码工程目录",
            str(workspace_path),
            "已写入原型 README 与骨架文件",
        )
    else:
        report.mark_completed(
            "记录高保真原型源码工程目录",
            str(workspace_path),
            "检测到现有前端工程或外部目录，create_package 不自动写入骨架文件",
        )

    if output_base_path is None:
        return

    if _contains_glob_pattern(output_dir):
        if _is_within(output_base_path, package_path):
            output_base_path.mkdir(parents=True, exist_ok=True)
        report.mark_completed(
            "记录高保真原型输出范围",
            f"{output_dir} -> {output_base_path}",
            "检测到通配符输出路径，已按范围记录，不直接创建通配子目录",
        )
        return

    if output_path is not None and _is_within(output_path, package_path):
        output_path.mkdir(parents=True, exist_ok=True)
        _write_text(output_path / "README.md", _prototype_output_readme(feature, output_dir))
        report.mark_completed(
            "创建高保真原型交付物导出目录",
            str(output_path),
            "已写入导出目录 README",
        )
    else:
        report.mark_completed(
            "记录高保真原型交付物目录",
            str(output_base_path),
            "检测到现有工程外部目录，create_package 不自动写入导出占位文件",
        )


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


def _read_required_template(template_name: str) -> str:
    loader = get_template_loader()
    tpl = loader.load(template_name)
    if tpl is None:
        raise FileNotFoundError(
            f"缺少模板文件: {template_name}。请先补齐 helloagents-v8-templates/（技能模板目录），"
            "或在无脚本模式下按模板手动生成。"
        )
    return tpl


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")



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
    audience_scope: str,
    progressive_disclosure: str,
    granularity_level: str,
    task_api_granularity: str,
    field_freeze_mode: str,
    score_refine_mode: str,
    parallel_unit: str,
    parallel_ready: str,
    interface_id_strategy: str,
    field_id_strategy: str,
    prototype_intent: str,
    prototype_delivery: str,
    prototype_framework_sync: str,
    prototype_framework_name: str,
    prototype_workspace_dir: str,
    prototype_output_dir: str,
    acceptance_mode: str,
    include_document_link_matrix: bool,
) -> ExecutionReport:
    report = ExecutionReport("create_package")
    acceptance_mode_code = _normalize_acceptance_mode(acceptance_mode)
    report.set_context(
        feature=feature,
        plan_version="v2",
        pkg_type=pkg_type,
        complexity_initial=complexity_initial,
        complexity_review=complexity_review,
        delivery_mode=delivery_mode,
        audience_scope=audience_scope,
        progressive_disclosure=progressive_disclosure,
        granularity_level=granularity_level,
        task_api_granularity=task_api_granularity,
        field_freeze_mode=field_freeze_mode,
        score_refine_mode=score_refine_mode,
        parallel_unit=parallel_unit,
        parallel_ready=parallel_ready,
        interface_id_strategy=interface_id_strategy,
        field_id_strategy=field_id_strategy,
        prototype_intent=prototype_intent,
        prototype_delivery=prototype_delivery,
        prototype_framework_sync=prototype_framework_sync,
        prototype_framework_name=prototype_framework_name or "",
        prototype_workspace_dir=prototype_workspace_dir or "",
        prototype_output_dir=prototype_output_dir or "",
        acceptance_mode=acceptance_mode_code,
        include_document_link_matrix=str(include_document_link_matrix),
        base_path=base_path or "cwd",
    )

    try:
        prototype_config = _validate_prototype_config(
            plan_version="v2",
            pkg_type=pkg_type,
            prototype_intent=prototype_intent,
            prototype_delivery=prototype_delivery,
            prototype_framework_sync=prototype_framework_sync,
            prototype_framework_name=prototype_framework_name,
            prototype_workspace_dir=prototype_workspace_dir,
            prototype_output_dir=prototype_output_dir,
        )
    except ValueError as exc:
        report.mark_failed("校验高保真原型前置条件", ["需求澄清", "创建方案包"], str(exc))
        return report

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
    has_prototype_stage = prototype_config.get("intent", "UNKNOWN") != "NOT_REQUIRED"
    execution_gate_copy = build_execution_gate_copy(has_prototype_stage)
    replacements = {
        "[功能名称]": feature,
        "YYYYMMDDHHMM_<feature>": package_name,
        "[方案包目录]": package_name,
        "[创建时间]": now_iso,
        "[生成来源]": "helloagents-v8/scripts/create_package.py",
        "[原型源码工程目录]": prototype_config.get("workspace_dir", "N/A"),
        "[原型交付物导出目录]": prototype_config.get("output_dir", "N/A"),
        "[原型交付物类型]": _format_prototype_delivery_value(prototype_config.get("delivery", "UNKNOWN")),
        "[原型框架同步策略]": _format_prototype_framework_sync_value(prototype_config.get("framework_sync", "UNKNOWN")),
        "[原型框架信息]": prototype_config.get("framework_name", "N/A"),
        "[状态同步模式说明]": f"- {STATUS_SYNC_MODE_META_SUMMARY_ZH}",
        "[release-gate回写说明]": f"- {STATUS_SYNC_BACKWRITE_RELEASE_GATE_META_SUMMARY_ZH}",
        "[task节点绑定说明]": f"- {TASK_NODE_BINDING_META_SUMMARY_ZH}",
        "[无原型阶段别名速查]": build_no_prototype_stage_alias_summary(prototype_config.get("intent", "UNKNOWN")),
        "[执行口径真相源]": EXECUTION_SSOT_REFERENCE_NOTE_ZH,
        "[阶段B标题]": PROTOTYPE_STAGE_TITLE_ZH,
        "[阶段C标题]": execution_gate_copy["stage_title"],
        "[执行门禁标题]": execution_gate_copy["section_title"],
        "[执行门禁描述]": execution_gate_copy["description"],
    }
    replacements.update(_build_acceptance_mode_replacements(acceptance_mode_code))
    replacements.update(
        _build_release_gate_replacements(
            audience_scope=audience_scope,
            task_api_granularity=task_api_granularity,
        )
    )

    manifest = _read_required_template(V2_TEMPLATE_MANIFEST)
    manifest = _fill_placeholders(manifest, replacements)
    manifest = _set_metadata_block(
        manifest,
        {
            "plan_version": "v2",
            "pkg_type": pkg_type,
            "complexity_initial": _format_complexity_value(complexity_initial),
            "complexity_review": _format_complexity_value(complexity_review),
            "delivery_mode": _format_delivery_mode_value(delivery_mode),
            "task_release_gate_granularity": _format_task_release_gate_granularity_value("GROUPED"),
            "audience_scope": _format_audience_scope_value(audience_scope),
            "user_input_contract_gate": _format_user_input_contract_gate_value("ENABLED"),
            "progressive_disclosure": _format_progressive_disclosure_value(progressive_disclosure),
            "granularity_level": _format_granularity_level_value(granularity_level),
            "task_api_granularity": _format_task_api_granularity_value(task_api_granularity),
            "field_freeze_mode": _format_field_freeze_mode_value(field_freeze_mode),
            "score_refine_mode": _format_score_refine_mode_value(score_refine_mode),
            "parallel_unit": _format_parallel_unit_value(parallel_unit),
            "parallel_ready": _format_parallel_ready_value(parallel_ready),
            "interface_id_strategy": _format_interface_id_strategy_value(interface_id_strategy),
            "field_id_strategy": _format_field_id_strategy_value(field_id_strategy),
            "status_sync_mode": _format_status_sync_mode_value(DEFAULT_STATUS_SYNC_MODE),
            "status_sync_enabled": _format_status_sync_enabled_value(DEFAULT_STATUS_SYNC_ENABLED),
            "status_sync_conflict_policy": _format_status_sync_conflict_policy_value(DEFAULT_STATUS_SYNC_CONFLICT_POLICY),
            "status_sync_backwrite_release_gate": _format_status_sync_backwrite_release_gate_value(DEFAULT_STATUS_SYNC_BACKWRITE_RELEASE_GATE),
            "task_node_id_strategy": _format_task_node_id_strategy_value(DEFAULT_TASK_NODE_ID_STRATEGY),
            "csv_row_binding_mode": _format_csv_row_binding_mode_value(DEFAULT_CSV_ROW_BINDING_MODE),
            "acceptance_mode": _format_acceptance_mode_value(acceptance_mode_code),
            "final_confirm": "NO（未收口定稿/禁止执行）",
            "created_at": now_iso,
            "generated_by": "helloagents-v8/scripts/create_package.py",
        },
        [
            "plan_version",
            "pkg_type",
            "complexity_initial",
            "complexity_review",
            "delivery_mode",
            "task_release_gate_granularity",
            "audience_scope",
            "user_input_contract_gate",
            "progressive_disclosure",
            "granularity_level",
            "task_api_granularity",
            "field_freeze_mode",
            "score_refine_mode",
            "parallel_unit",
            "parallel_ready",
            "interface_id_strategy",
            "field_id_strategy",
            "status_sync_mode",
            "status_sync_enabled",
            "status_sync_conflict_policy",
            "status_sync_backwrite_release_gate",
            "task_node_id_strategy",
            "csv_row_binding_mode",
            "acceptance_mode",
            "final_confirm",
            "created_at",
            "generated_by",
        ],
    )

    try:
        _write_text(package_path / "manifest.md", manifest)
        report.mark_completed("创建 manifest.md", str(package_path / "manifest.md"), "检查文件存在且元信息完整")

        track_template_map = dict(V2_TRACK_TEMPLATE_MAP)
        if include_document_link_matrix:
            track_template_map.update(V2_CONDITIONAL_TRACK_TEMPLATE_MAP)

        for rel_path, template_name in track_template_map.items():
            content = _read_required_template(template_name)
            content = _fill_placeholders(content, replacements)
            if rel_path == "tracks/ui/prototype-delivery.md":
                content = _set_metadata_block(
                    content,
                    {
                        "prototype_intent": _format_prototype_intent_value(prototype_config["intent"]),
                        "prototype_delivery": _format_prototype_delivery_value(prototype_config["delivery"]),
                        "prototype_framework_sync": _format_prototype_framework_sync_value(prototype_config["framework_sync"]),
                        "prototype_framework_name": prototype_config["framework_name"],
                        "prototype_workspace_dir": prototype_config["workspace_dir"],
                        "prototype_output_dir": prototype_config["output_dir"],
                    },
                    [
                        "prototype_intent",
                        "prototype_delivery",
                        "prototype_framework_sync",
                        "prototype_framework_name",
                        "prototype_workspace_dir",
                        "prototype_output_dir",
                    ],
                )
            _write_text(package_path / rel_path, content)
            report.mark_completed(f"创建 {rel_path}", str(package_path / rel_path), "检查文件存在")

        prototype_assets_dir = package_path / "tracks" / "ui" / "prototype-assets"
        prototype_assets_dir.mkdir(parents=True, exist_ok=True)
        _write_text(prototype_assets_dir / ".gitkeep", "")
        report.mark_completed("创建 tracks/ui/prototype-assets/", str(prototype_assets_dir), "检查目录与占位文件存在")

        _create_prototype_scaffold(
            package_path=package_path,
            feature=feature,
            prototype_config=prototype_config,
            report=report,
        )

        for rel_path, template_name in V2_OUTPUT_TEMPLATE_MAP.items():
            content = _read_required_template(template_name)
            content = _fill_placeholders(content, replacements)
            if rel_path == "outputs/task.md" and prototype_config.get("intent", "UNKNOWN") == "NOT_REQUIRED":
                content = _prune_initial_task_view_for_no_prototype(content)
            content = _set_metadata_block(
                content,
                {
                    "pkg_type": pkg_type,
                    "complexity_initial": _format_complexity_value(complexity_initial),
                    "complexity_review": _format_complexity_value(complexity_review),
                    "delivery_mode": _format_delivery_mode_value(delivery_mode),
                    "acceptance_mode": _format_acceptance_mode_value(acceptance_mode_code),
                    "final_confirm": "NO（未收口定稿/禁止执行）",
                },
                ["pkg_type", "complexity_initial", "complexity_review", "delivery_mode", "acceptance_mode", "final_confirm"],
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
    audience_scope: str = "UNKNOWN",
    progressive_disclosure: str = "ENABLED",
    granularity_level: str = "L0",
    task_api_granularity: str = "INTERFACE",
    field_freeze_mode: str = "REQUEST_RESPONSE",
    score_refine_mode: str = "ENABLED",
    parallel_unit: str = "INTERFACE",
    parallel_ready: str = "FALSE",
    interface_id_strategy: str = "METHOD_PATH",
    field_id_strategy: str = "INTERFACE_DIRECTION_PATH",
    prototype_intent: str = "UNKNOWN",
    prototype_delivery: str = "UNKNOWN",
    prototype_framework_sync: str = "UNKNOWN",
    prototype_framework_name: str = "",
    prototype_workspace_dir: str = "",
    prototype_output_dir: str = "",
    acceptance_mode: str = "STANDARD",
    include_document_link_matrix: bool = False,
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
            audience_scope=audience_scope,
            progressive_disclosure=progressive_disclosure,
            granularity_level=granularity_level,
            task_api_granularity=task_api_granularity,
            field_freeze_mode=field_freeze_mode,
            score_refine_mode=score_refine_mode,
            parallel_unit=parallel_unit,
            parallel_ready=parallel_ready,
            interface_id_strategy=interface_id_strategy,
            field_id_strategy=field_id_strategy,
            prototype_intent=prototype_intent,
            prototype_delivery=prototype_delivery,
            prototype_framework_sync=prototype_framework_sync,
            prototype_framework_name=prototype_framework_name,
            prototype_workspace_dir=prototype_workspace_dir,
            prototype_output_dir=prototype_output_dir,
            acceptance_mode=acceptance_mode,
            include_document_link_matrix=include_document_link_matrix,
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
    parser = argparse.ArgumentParser(description="创建 HelloAgents_v8 方案包（v1/v2）")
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
    parser.add_argument(
        "--audience-scope",
        choices=["END_USER", "TECHNICAL", "MIXED", "UNKNOWN"],
        default="UNKNOWN",
        help="方案主受众：END_USER（普通业务用户）/ TECHNICAL（开发运维等技术人员）/ MIXED（混合）/ UNKNOWN（待判定）",
    )
    parser.add_argument(
        "--progressive-disclosure",
        choices=["ENABLED", "DISABLED"],
        default="ENABLED",
        help="是否启用渐进式披露与接口级冻结（默认 ENABLED）",
    )
    parser.add_argument(
        "--granularity-level",
        choices=["L0", "L1", "L2", "L3"],
        default="L0",
        help="方案冻结层级：L0 功能骨架 / L1 接口注册 / L2 请求响应字段 / L3 证据与放行链路",
    )
    parser.add_argument(
        "--task-api-granularity",
        choices=["FEATURE", "INTERFACE"],
        default="INTERFACE",
        help="任务拆分粒度：FEATURE 或 INTERFACE（默认 INTERFACE）",
    )
    parser.add_argument(
        "--field-freeze-mode",
        choices=["NONE", "REQUEST_RESPONSE"],
        default="REQUEST_RESPONSE",
        help="字段冻结模式：NONE 或 REQUEST_RESPONSE（默认冻结请求与响应字段）",
    )
    parser.add_argument(
        "--score-refine-mode",
        choices=["ENABLED", "DISABLED"],
        default="ENABLED",
        help="评分是否输出可执行补齐清单（默认 ENABLED）",
    )
    parser.add_argument(
        "--parallel-unit",
        choices=["FEATURE", "INTERFACE"],
        default="INTERFACE",
        help="并行开发基本单元：FEATURE 或 INTERFACE（默认 INTERFACE）",
    )
    parser.add_argument(
        "--parallel-ready",
        choices=["TRUE", "FALSE"],
        default="FALSE",
        help="是否已满足接口级并行开发门禁（默认 FALSE）",
    )
    parser.add_argument(
        "--interface-id-strategy",
        choices=["METHOD_PATH", "MANUAL"],
        default="METHOD_PATH",
        help="interface_id 生成策略：METHOD_PATH 或 MANUAL",
    )
    parser.add_argument(
        "--field-id-strategy",
        choices=["INTERFACE_DIRECTION_PATH", "MANUAL"],
        default="INTERFACE_DIRECTION_PATH",
        help="field_id 生成策略：INTERFACE_DIRECTION_PATH 或 MANUAL",
    )
    parser.add_argument(
        "--prototype-intent",
        choices=["REQUIRED", "NOT_REQUIRED", "UNKNOWN"],
        default="UNKNOWN",
        help="是否需要高保真原型（UNKNOWN 允许先创建 draft 方案包；finalized/develop 前必须收口为 REQUIRED 或 NOT_REQUIRED）",
    )
    parser.add_argument(
        "--prototype-delivery",
        choices=["HTML", "VUE", "REACT", "NONE", "UNKNOWN"],
        default="UNKNOWN",
        help="高保真原型交付物类型（HTML/VUE/REACT）",
    )
    parser.add_argument(
        "--prototype-framework-sync",
        choices=["SYNC_WITH_PROJECT", "STANDALONE", "NA", "UNKNOWN"],
        default="UNKNOWN",
        help="原型框架是否与当前项目同步（Vue/React 必填）",
    )
    parser.add_argument("--prototype-framework-name", default="", help="原型框架名称/项目脚手架信息")
    parser.add_argument("--prototype-workspace-dir", default="", help="原型源码工程目录（可填相对方案包目录，或现有前端工程根目录）")
    parser.add_argument("--prototype-output-dir", default="", help="原型交付物导出目录（可填具体目录，或页面范围路径如 src/views/modules/security-*）")
    parser.add_argument(
        "--acceptance-mode",
        choices=["STANDARD", "CODE_QUALITY_ONLY"],
        default="STANDARD",
        help="阶段 D 验收模式：STANDARD（默认，跨角色 UAT / Release Gate / 主代理收口）或 CODE_QUALITY_ONLY（仅在需求用户显式选择时启用：代码质量验收放行 / 延后线上联调）",
    )
    parser.add_argument(
        "--include-document-link-matrix",
        action="store_true",
        help="按需预创建 tracks/implementation/document-link-matrix.md（条件增强轨道）",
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
        audience_scope=args.audience_scope,
        progressive_disclosure=args.progressive_disclosure,
        granularity_level=args.granularity_level,
        task_api_granularity=args.task_api_granularity,
        field_freeze_mode=args.field_freeze_mode,
        score_refine_mode=args.score_refine_mode,
        parallel_unit=args.parallel_unit,
        parallel_ready=args.parallel_ready,
        interface_id_strategy=args.interface_id_strategy,
        field_id_strategy=args.field_id_strategy,
        prototype_intent=args.prototype_intent,
        prototype_delivery=args.prototype_delivery,
        prototype_framework_sync=args.prototype_framework_sync,
        prototype_framework_name=args.prototype_framework_name,
        prototype_workspace_dir=args.prototype_workspace_dir,
        prototype_output_dir=args.prototype_output_dir,
        acceptance_mode=args.acceptance_mode,
        include_document_link_matrix=args.include_document_link_matrix,
    )
    report.print_report()
    raise SystemExit(0 if report.success else 1)


if __name__ == "__main__":
    main()
