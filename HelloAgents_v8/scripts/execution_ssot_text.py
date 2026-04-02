#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HelloAgents_v8 统一执行口径文案常量。"""

from __future__ import annotations

DEFAULT_STATUS_SYNC_MODE = "TASK_MASTER"
DEFAULT_STATUS_SYNC_ENABLED = "FALSE"
DEFAULT_STATUS_SYNC_CONFLICT_POLICY = "report-and-stop"
DEFAULT_STATUS_SYNC_BACKWRITE_RELEASE_GATE = "FALSE"
DEFAULT_TASK_NODE_ID_STRATEGY = "TRACE_INTERFACE_NUMBER"
DEFAULT_CSV_ROW_BINDING_MODE = "STRICT"

EXECUTION_SSOT_REF = "`references/state.md#统一执行口径（SSOT）`"
EXECUTION_SSOT_REFERENCE_NOTE_ZH = (
    "统一执行口径（SSOT）：请在本技能根目录下打开 "
    f"{EXECUTION_SSOT_REF}（该路径相对技能根目录，而非方案包目录）。"
)

STATUS_SYNC_MODE_TASK_MASTER_SUMMARY_ZH = "默认模式：outputs/task.md 为状态主源，CSV 为受控快照"
STATUS_SYNC_MODE_CSV_MASTER_SUMMARY_ZH = "CSV 为状态主源，允许显式回写 outputs/task.md"
STATUS_SYNC_MODE_LEDGER_MASTER_SUMMARY_ZH = "预留：独立台账为状态主源"
STATUS_SYNC_BACKWRITE_RELEASE_GATE_TRUE_SUMMARY_ZH = (
    "预留声明：记录未来回写意图；当前版本仍只允许 csv -> release-gate --dry-run"
)
STATUS_SYNC_BACKWRITE_RELEASE_GATE_FALSE_SUMMARY_ZH = (
    "默认不自动回写 release-gate（当前版本无真实写回）"
)
STATUS_SYNC_DEFAULT_COMBINATION_ZH = (
    f"`{DEFAULT_STATUS_SYNC_MODE} + {DEFAULT_STATUS_SYNC_ENABLED} + {DEFAULT_STATUS_SYNC_CONFLICT_POLICY}`"
)
TASK_NODE_BINDING_DEFAULT_COMBINATION_ZH = (
    f"`{DEFAULT_TASK_NODE_ID_STRATEGY} + {DEFAULT_CSV_ROW_BINDING_MODE}`"
)
STATUS_SYNC_MODE_META_SUMMARY_ZH = (
    "`@status_sync_mode / @status_sync_enabled / @status_sync_conflict_policy` "
    f"用于声明 task 与 CSV 的状态主源模式；默认新建包为 {STATUS_SYNC_DEFAULT_COMBINATION_ZH}。"
)
STATUS_SYNC_BACKWRITE_RELEASE_GATE_META_SUMMARY_ZH = (
    "`@status_sync_backwrite_release_gate` 默认 `FALSE`；当前该字段仅用于声明/预留回写策略，即使设为 `TRUE`，"
    "现阶段也只允许 `csv -> release-gate --dry-run` 预演，不启用真实写回。"
)
TASK_NODE_BINDING_META_SUMMARY_ZH = (
    "`@task_node_id_strategy / @csv_row_binding_mode` 用于声明 task 节点稳定主键策略与 CSV 绑定严格度；"
    f"默认 {TASK_NODE_BINDING_DEFAULT_COMBINATION_ZH}。"
)

PROTOTYPE_STAGE_TITLE_ZH = "原型专项澄清/冻结/放行（按需）"
EXECUTION_STAGE_TITLE_ZH = "正式并行开发"
EXECUTION_GATE_SECTION_TITLE_ZH = "冻结正式研发契约与执行门禁"
EXECUTION_GATE_WITH_PROTOTYPE_ZH = (
    "在阶段 A/B 完成放行后，复核 `fe-be-contract / owner-matrix / 接口级矩阵（若存在） / execution-packets / test / release-gate` "
    "已与冻结原型一致，再执行 `harden_package.py` + `validate_package.py`；`--require-finalized` 留给最终交付前执行。"
)
EXECUTION_GATE_WITHOUT_PROTOTYPE_ZH = (
    "以已冻结的产品、研发、测试与验收文档为真相源，确认 `fe-be-contract / owner-matrix / 接口级矩阵（若存在） / execution-packets / test / release-gate` 已收口，"
    "再执行 `harden_package.py` + `validate_package.py`；`--require-finalized` 留给最终交付前执行。"
)
ACCEPTANCE_STAGE_STANDARD_TITLE_ZH = "跨角色 UAT、Release Gate 与主代理收口"
ACCEPTANCE_STAGE_CODE_QUALITY_TITLE_ZH = "代码质量验收与主代理收口（线上联调后置）"
ACCEPTANCE_TASK_STANDARD_TITLE_ZH = "跨角色 UAT → Release Gate → Blameless Postmortem"
ACCEPTANCE_TASK_CODE_QUALITY_TITLE_ZH = "代码质量验收与主代理收口"
ACCEPTANCE_TASK_STANDARD_DESC_ZH = (
    "先完成跨角色 UAT 与证据留存，再完成 Release Gate 放行裁决；若命中阻断或事故阈值，继续补 Blameless Postmortem 与改进行动。"
)
ACCEPTANCE_TASK_CODE_QUALITY_DESC_ZH = (
    "当前仅按代码实现、编译/类型检查/静态检查/最小必要测试与主代理收口放行；线上联调延后到后续窗口补做，并在 `release-gate` 明确风险残留、补验入口与回滚说明。"
)


def normalize_execution_intent(value: str) -> str:
    normalized = str(value or "").strip().strip("`")
    if not normalized:
        return "UNKNOWN"
    return normalized.split("（", 1)[0].split("(", 1)[0].strip().upper()


def build_no_prototype_stage_alias_summary(intent: str) -> str:
    code = normalize_execution_intent(intent)
    if code == "NOT_REQUIRED":
        return (
            "无原型阶段别名速查：当前方案包已明确 `prototype_intent=NOT_REQUIRED`，任务视图按 `A → B → C` 裁剪；"
            "完整口径里的“阶段 C / 阶段 D”分别对应裁剪视图里的“阶段 B / 阶段 C”。"
        )
    return (
        "无原型阶段别名速查：若后续在 `tracks/ui/prototype-delivery.md` 中确认 `prototype_intent=NOT_REQUIRED`，"
        "最终 `outputs/task.md` 会裁剪为 `A → B → C`，且完整口径里的“阶段 C / 阶段 D”分别映射为裁剪视图里的“阶段 B / 阶段 C”。"
    )


def build_execution_gate_copy(has_prototype_stage: bool) -> dict[str, str]:
    if has_prototype_stage:
        return {
            "stage_title": EXECUTION_STAGE_TITLE_ZH,
            "section_title": EXECUTION_GATE_SECTION_TITLE_ZH,
            "description": EXECUTION_GATE_WITH_PROTOTYPE_ZH,
        }
    return {
        "stage_title": EXECUTION_STAGE_TITLE_ZH,
        "section_title": EXECUTION_GATE_SECTION_TITLE_ZH,
        "description": EXECUTION_GATE_WITHOUT_PROTOTYPE_ZH,
    }


def build_acceptance_stage_copy(is_code_quality_only: bool) -> dict[str, str]:
    if is_code_quality_only:
        return {
            "stage_title": ACCEPTANCE_STAGE_CODE_QUALITY_TITLE_ZH,
            "task_title": ACCEPTANCE_TASK_CODE_QUALITY_TITLE_ZH,
            "task_description": ACCEPTANCE_TASK_CODE_QUALITY_DESC_ZH,
        }
    return {
        "stage_title": ACCEPTANCE_STAGE_STANDARD_TITLE_ZH,
        "task_title": ACCEPTANCE_TASK_STANDARD_TITLE_ZH,
        "task_description": ACCEPTANCE_TASK_STANDARD_DESC_ZH,
    }
