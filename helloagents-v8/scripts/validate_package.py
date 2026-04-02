#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
方案包验证脚本（v1: why/how/task；v2: manifest + tracks + outputs）

验证项（v1）：
- 目录结构与必需文件：why.md / how.md / task.md
- task.md 任务数量与状态分布
- （可选）模板章节存在性（仅做提示/警告，不作为硬失败）

验证项（v2）：
- 必需结构：manifest.md / tracks/ / outputs/
- outputs 必需文件：outputs/why.md / outputs/how.md / outputs/task.md
- 冻结 tracks 文件名门禁（方案 C 17 轨道硬门禁；仅加门禁不改名）
- 复用 v1 门禁：对 outputs/why|how|task 执行元信息/章节/最终收口门禁校验

Usage:
    python validate_package.py [--path <base-path>] [package-name]

Examples:
    python validate_package.py
    python validate_package.py --path /project
    python validate_package.py 202501201234_feature
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True

# 确保能找到同目录下的 utils 模块
sys.path.insert(0, str(Path(__file__).parent))
from utils import (
    get_plan_path,
    get_workspace_path,
    get_template_loader,
    script_error_handler,
    setup_encoding,
    validate_base_path,
)
from harden_package import (
    WRITE_PACKET_INDEX_BEGIN,
    WRITE_PACKET_INDEX_END,
    _render_v2_outputs,
)
from status_sync_common import (
    CSV_BINDING_MODE_CODES,
    CONFLICT_POLICY_CODES,
    SYNC_MODE_CODES,
    TASK_NODE_ID_STRATEGY_CODES,
    parse_task_nodes,
    read_csv_rows,
)

TASK_STATUS = {
    "[ ]": "pending",
    "[√]": "completed",
    "[X]": "failed",
    "[-]": "skipped",
    "[?]": "uncertain",
}

ALLOWED_TASK_STATUS_CHARS = {" ", "√", "X", "-", "?"}

REQUIRED_FILES = ["why.md", "how.md", "task.md"]

V2_MANIFEST = "manifest.md"
V2_DIR_TRACKS = "tracks"
V2_DIR_OUTPUTS = "outputs"
V2_REQUIRED_OUTPUT_FILES = ["why.md", "how.md", "task.md"]

# 方案 C 口径：冻结 tracks 文件名（仅加门禁，不改名）
# - 硬必需：缺失即判定结构不合法（hard fail）
# - 当前 v8 默认要求一次性产出完整方案包，不再区分可选轨道
V2_EXECUTION_PACKET_TRACK_MAP = {
    "backend": "tracks/implementation/execution-packets/backend.md",
    "frontend": "tracks/implementation/execution-packets/frontend.md",
    "prototype_frontend": "tracks/implementation/execution-packets/prototype-frontend.md",
    "default": "tracks/implementation/execution-packets/default.md",
}

V2_EXECUTION_PACKET_ALLOWED_CONSUMER_ROLES = {
    "backend": {"ha_writer_backend", "ha_lane_backend"},
    "frontend": {"ha_writer_frontend", "ha_lane_frontend"},
    "prototype_frontend": {"ha_prototype_writer"},
    "default": {"default"},
}

V2_FROZEN_TRACKS_HARD = [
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

V2_FROZEN_TRACKS_OPTIONAL = []

V2_CONDITIONAL_TRACKS = [
    "tracks/implementation/document-link-matrix.md",
]

PROTOTYPE_TRACK_REL = "tracks/ui/prototype-delivery.md"
PRODUCT_PRD_REL = "tracks/product/prd.md"
PRODUCT_BUSINESS_FLOW_REL = "tracks/product/business-flow.mmd"
UX_INTERACTION_FLOW_REL = "tracks/ux/interaction-flow.mmd"
FRONTEND_IMPL_REL = "tracks/frontend/implementation-and-interaction.md"
BACKEND_API_SPEC_REL = "tracks/backend/api-spec.md"
INTEGRATION_CONTRACT_REL = "tracks/integration/fe-be-contract.md"
TEST_CASES_REL = "tracks/test/test-cases.md"
TEST_PROCEDURE_REL = "tracks/test/test-procedure.md"
ACCEPTANCE_RELEASE_GATE_REL = "tracks/acceptance/release-gate.md"
FRONTEND_AUDIENCE_HEADING = "## 受众判定与界面分层"
FRONTEND_INPUT_MATRIX_HEADING = "## 字段录入方式矩阵"
FRONTEND_VISIBLE_SURFACE_HEADING = "## 终端用户可见面矩阵"
FRONTEND_TECH_FIELD_HEADING = "## 技术字段隐藏策略"
FRONTEND_FIVE_FIELD_ALIGNMENT_HEADING = "## 功能点闭环卡对齐"
BACKEND_USER_SURFACE_HEADINGS = ("## 用户可见面契约", "## 用户输入契约")
BACKEND_FIVE_FIELD_ALIGNMENT_HEADING = "## 功能点闭环卡对齐"
INTEGRATION_FORM_MAPPING_HEADING = "## 表单字段映射冻结"
INTEGRATION_DISPLAY_MAPPING_HEADING = "## 展示字段映射冻结"
INTEGRATION_FIVE_FIELD_CARD_HEADING = "## 功能点五字段闭环卡（强制）"
INTEGRATION_TRACEABILITY_HEADING = "## 需求 / 契约 / 测试 / 证据追溯矩阵"
PRD_PREMORTEM_HEADING = "## Pre-mortem（预演失败）"
PRD_FIVE_FIELD_CARD_HEADING = "## 功能点闭环卡片（五字段）"
TEST_CASES_USER_SURFACE_HEADINGS = ("## 终端用户可见面用例", "## 终端用户输入与展示用例")
TEST_CASES_FIVE_FIELD_HEADING = "## 功能点五字段核验用例"
TEST_CASES_UAT_HEADING = "## 跨角色 UAT 用例（强制）"
TEST_PROCEDURE_UAT_HEADING = "## 跨角色 UAT 执行步骤"
TEST_PROCEDURE_POSTMORTEM_HEADING = "## Blameless Postmortem 触发与回流"
BACKEND_FUNCTION_MATRIX_HEADING = "## 逐功能接口/字段矩阵（开工必备）"
FRONTEND_FUNCTION_MATRIX_HEADING = "## 逐功能交互矩阵（开工必备）"
INTEGRATION_FUNCTION_MATRIX_HEADING = "## 逐功能接口/字段/交互/测试总矩阵（开工必备）"
TEST_CASES_FUNCTION_MATRIX_HEADING = "## 逐功能测试矩阵（开工必备）"
BACKEND_INTERFACE_TASK_MATRIX_HEADING = "## 接口级功能点任务矩阵（单接口单任务，强制）"
BACKEND_REQUEST_FIELD_FREEZE_HEADING = "## 请求字段冻结表"
BACKEND_RESPONSE_FIELD_FREEZE_HEADING = "## 响应字段冻结表"
FRONTEND_INTERFACE_TASK_MATRIX_HEADING = "## 接口级前端联调任务矩阵（用于任务细分）"
FRONTEND_FIELD_FREEZE_HEADING = "## 前端字段冻结表"
INTEGRATION_INTERFACE_CHAIN_HEADING = "## 接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）"
INTEGRATION_FIELD_DIFF_HEADING = "## 接口级字段冻结差异表"
INTEGRATION_PARALLEL_READY_HEADING = "## 并行开发就绪判定"
RELEASE_GATE_USER_SURFACE_HEADINGS = ("## 终端用户可见面门禁", "## 终端用户输入门禁")
RELEASE_GATE_SEQUENCE_TITLES = (
    "Pre-mortem 门禁",
    "DoD 冻结门禁",
    "契约 / 追溯矩阵门禁",
    "跨角色 UAT 门禁",
    "Release Gate 放行门禁",
    "复盘门禁（Blameless Postmortem）",
)
FUNCTION_POINT_FIVE_FIELD_KEYWORDS = ("谁发起", "谁可见", "谁处理", "数据从哪来", "证据怎么留")
STRUCTURED_CONTRACT_HEADINGS = {
    INTEGRATION_CONTRACT_REL: (
        INTEGRATION_FIVE_FIELD_CARD_HEADING,
        INTEGRATION_TRACEABILITY_HEADING,
        INTEGRATION_FUNCTION_MATRIX_HEADING,
        "## 列表契约冻结表",
        "## 跨角色闭环矩阵",
        "## 测试凭据证据",
    ),
    BACKEND_API_SPEC_REL: (
        BACKEND_FIVE_FIELD_ALIGNMENT_HEADING,
        BACKEND_FUNCTION_MATRIX_HEADING,
        "## 列表契约冻结表",
        "## 跨角色闭环矩阵",
        "## 测试凭据证据",
    ),
    FRONTEND_IMPL_REL: (FRONTEND_FIVE_FIELD_ALIGNMENT_HEADING, FRONTEND_FUNCTION_MATRIX_HEADING),
    TEST_CASES_REL: (
        TEST_CASES_FIVE_FIELD_HEADING,
        TEST_CASES_FUNCTION_MATRIX_HEADING,
        TEST_CASES_UAT_HEADING,
        "## 列表契约专项用例",
        "## 跨角色闭环专项用例",
        "## 测试凭据专项用例",
    ),
    TEST_PROCEDURE_REL: ("## 专项执行步骤补充", TEST_PROCEDURE_UAT_HEADING, TEST_PROCEDURE_POSTMORTEM_HEADING),
}
RELEASE_GATE_STRUCTURED_KEYWORDS = (
    "功能点五字段闭环卡（强制）",
    "需求 / 契约 / 测试 / 证据追溯矩阵",
    "逐功能接口/字段/交互/测试矩阵",
    "列表契约冻结表",
    "跨角色闭环矩阵",
    "测试凭据证据",
    "结构化审查包头字段",
)
RELEASE_GATE_KB_SYNC_MARKERS = (
    "helloagents/wiki/api.md",
    "helloagents/CHANGELOG.md",
)
RELEASE_GATE_KB_TRACE_LEGACY_MARKER = "脚本校验结果或人工豁免单号"
REVIEW_PACKET_REQUIRED_MARKERS = {
    "packet_type": ("packet_type", "包类型"),
    "packet_id": ("packet_id", "审查包 ID"),
    "handoff_id": ("handoff_id", "交接事件 ID"),
    "gate_rule": ("gate_rule", "门禁规则"),
    "fail_back_to": ("fail_back_to", "失败回流"),
}
SENSITIVE_CREDENTIAL_SCAN_RELS = (
    INTEGRATION_CONTRACT_REL,
    BACKEND_API_SPEC_REL,
    TEST_CASES_REL,
    TEST_PROCEDURE_REL,
    ACCEPTANCE_RELEASE_GATE_REL,
)
SENSITIVE_CREDENTIAL_KEYWORDS_RE = re.compile(
    r"(?i)(?:password|passwd|api[_ -]?key|access[_ -]?token|refresh[_ -]?token|session[_ -]?token|短信验证码|邮件验证码|验证码|重置链接|reset\s+link|口令|密码)"
)
SENSITIVE_CREDENTIAL_ASSIGN_RE = re.compile(
    r"[:：=]\s*(?!\[SOURCE_ONLY\]|\*{3,}|待补|未确认|来源类型|脱敏|再生流程|失效窗口|重置流程|SOURCE_ONLY)([^`\s|]{3,})"
)
SENSITIVE_CREDENTIAL_SAFE_MARKERS = (
    "允许记录",
    "禁止记录",
    "不得",
    "只记录",
    "来源类型",
    "再生流程",
    "失效窗口",
    "重置流程",
    "脱敏",
    "[SOURCE_ONLY]",
    "******",
)
WEAK_CREDENTIAL_VALUE_RE = re.compile(r"(?i)\b(?:123456|12345678|admin123|admin@123|password123|qwerty123)\b")
USER_INPUT_CONTRACT_GATE_KEY = "user_input_contract_gate"
USER_INPUT_CONTRACT_GATE_ALLOWED = {"ENABLED", "DISABLED"}
AUDIENCE_SCOPE_KEY = "audience_scope"
AUDIENCE_SCOPE_ALLOWED = {"END_USER", "TECHNICAL", "MIXED", "UNKNOWN"}
PROTOTYPE_INTENT_ALLOWED = {"REQUIRED", "NOT_REQUIRED", "UNKNOWN"}
PROTOTYPE_DELIVERY_ALLOWED = {"HTML", "VUE", "REACT", "NONE", "UNKNOWN"}
PROTOTYPE_FRAMEWORK_SYNC_ALLOWED = {"SYNC_WITH_PROJECT", "STANDALONE", "NA", "UNKNOWN"}
PROTOTYPE_DECISION_HINT = "创建方案包时必须先确认是否设置原型；若确认设置原型，则必须先完成原型澄清、交互设计、交付放行，再进入正式开发"
PROTOTYPE_RELEASE_HINT = "若方案包确认设置原型，则必须先完成原型放行，再进入正式开发"
SCORE_CONTRACT_VERSION = "v4"
STAGE_TITLE_MAP = {
    "design_freeze": "需求澄清、文档先行与方案冻结",
    "prototype_review": "原型专项澄清/冻结/放行",
    "implementation": "正式并行开发",
    "acceptance_standard": "跨角色 UAT、Release Gate 与主代理收口",
    "acceptance_code_quality": "代码质量验收与主代理收口（线上联调后置）",
}
USER_INPUT_CONTRACT_HINT = "面向 END_USER / MIXED 的页面必须先冻结“受众判定与界面分层 / 字段录入方式矩阵 / 终端用户可见面矩阵 / 用户可见面契约 / 表单字段映射冻结 / 展示字段映射冻结”，并在测试与验收中覆盖“禁止裸技术字段输入、筛选、列表、详情、null 直出”"
USER_INPUT_CONTRACT_LEGACY_HINT = "若当前是历史方案包，可在 manifest.md 增加 `@user_input_contract_gate: ENABLED（启用终端用户可见面契约门禁，历史字段名保留）` 与 `@audience_scope` 后再逐步收口上述章节与门禁"
AUDIENCE_SCOPE_HINT = "manifest.md 必须先声明 `@audience_scope: END_USER | TECHNICAL | MIXED | UNKNOWN`；END_USER/MIXED 走严格可见面门禁，TECHNICAL 仅做提示，UNKNOWN 在 finalized 前必须收口"
TRACK_PLACEHOLDER_MARKERS = [
    "[待补充]",
    "待补充流程",
    "[原型源码工程目录]",
    "[原型交付物导出目录]",
    "[原型框架信息]",
]

TEMPLATE_WHY = "plan-why-template.md"
TEMPLATE_HOW = "plan-how-template.md"
TEMPLATE_TASK = "plan-task-template.md"
V2_TEMPLATE_WHY = "planv2-output-why-template.md"
V2_TEMPLATE_HOW = "planv2-output-how-template.md"
V2_TEMPLATE_TASK = "planv2-output-task-template.md"

META_LINE_RE = re.compile(r"^>\s*\*\*@(?P<key>[a-zA-Z0-9_]+):\*\*\s*(?P<value>.*)\s*$", re.MULTILINE)

COMPLEXITY_ALLOWED = {"TWEAK", "LIGHT", "STANDARD", "UNKNOWN"}
DELIVERY_MODE_ALLOWED = {"NORMAL", "CLOSE_LOOP", "UNKNOWN"}

# 最终执行前“收口定稿”门禁：避免执行阶段仍存在可选/多选/占位符/待确认等不确定性
FINAL_OPTION_MARKERS = [
    # 注意：括号里的“可选/多选”用正则额外检测（覆盖：UX/UI（可选）等变体）
    "可选项",
    "可选附加项",
    "多选",
    "二选一",
]

FINAL_PLACEHOLDER_MARKERS = [
    "path/to/",
    "YYYYMMDDHHMM_<feature>",
    "[功能名称]",
    "[一句话子任务标题]",
    "[具体功能]",
    "[核心功能模块名称]",
    "[次要功能模块名称]",
    "[场景名称]",
    "[场景1名称]",
    "<否|可选|已用",
    "联网：<",
    "时保留；none 时删除",
]

ANGLE_OPTION_RE = re.compile(r"<[^>\n]*\|[^>\n]*>")


def _extract_metadata(content: str, keys: set[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for m in META_LINE_RE.finditer(content or ""):
        key = m.group("key")
        if key in keys:
            result[key] = (m.group("value") or "").strip()
    return result


def _normalize_enum(value: str) -> str:
    """
    支持从 `LIGHT（...）` / `LIGHT(...)` 这类带语义说明的值中提取枚举代码。
    """
    raw = (value or "").strip()
    if not raw:
        return ""
    for sep in ("（", "(", " "):
        if sep in raw:
            raw = raw.split(sep, 1)[0].strip()
    return raw.upper()


def _normalize_value(value: str) -> str:
    return (value or "").strip()


def _has_enum_desc(value: str) -> bool:
    """
    implementation 方案包要求元信息包含中文说明（便于评审可读性与一致性治理）。

    允许格式：
    - STANDARD（跨模块/多路径/架构变化/高风险）
    - STANDARD(跨模块/多路径/架构变化/高风险)
    """
    raw = (value or "").strip()
    if not raw:
        return False
    return bool(re.match(r"^[A-Z_]+\s*[（(]\s*[^）)]+", raw))


def _normalize_acceptance_mode(value: str) -> str:
    code = _normalize_enum(value)
    if code in {"CODE_QUALITY_ONLY", "QUALITY_ONLY", "CODE_ONLY"}:
        return "CODE_QUALITY_ONLY"
    return "STANDARD"


def _round_score(value: float) -> float:
    return round(max(0.0, min(float(value), 10.0)), 2)


def _dedupe_keep_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        normalized = _normalize_value(item)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        ordered.append(normalized)
    return ordered


def _stage_level(score: float, *, passed: bool, applicable: bool = True) -> str:
    if not applicable:
        return "NOT_APPLICABLE"
    if passed:
        return "PASSED"
    if score >= 8.5:
        return "READY"
    if score >= 6.0:
        return "IN_PROGRESS"
    if score > 0:
        return "DRAFT"
    return "BLOCKED"


def _count_case_ids(content: str) -> int:
    cases = set(re.findall(r"`?(TC-[A-Z0-9-]+)`?", content or ""))
    return len(cases)


def _collect_checklist_stats(content: str) -> dict[str, int]:
    stats = {"total": 0, "closed": 0, "completed": 0, "skipped": 0, "pending": 0, "failed": 0, "uncertain": 0}
    for status_char, _item_text in re.findall(r"^-\s+\[([ √X\-?])\]\s+(.+?)\s*$", content or "", re.MULTILINE):
        stats["total"] += 1
        if status_char == "√":
            stats["completed"] += 1
            stats["closed"] += 1
        elif status_char == "-":
            stats["skipped"] += 1
            stats["closed"] += 1
        elif status_char == "X":
            stats["failed"] += 1
        elif status_char == "?":
            stats["uncertain"] += 1
        else:
            stats["pending"] += 1
    return stats


def _read_text_if_exists(path_obj: Path | None) -> str:
    if path_obj is None or not path_obj.exists():
        return ""
    try:
        return path_obj.read_text(encoding="utf-8")
    except Exception:
        return ""


def _prototype_intent_from_content(content: str) -> str:
    raw = _extract_metadata(content or "", {"prototype_intent"}).get("prototype_intent", "")
    code = _normalize_enum(raw)
    return code if code in PROTOTYPE_INTENT_ALLOWED else "UNKNOWN"


def _build_stage_route(
    *,
    manifest_meta: dict[str, str] | None = None,
    prototype_content: str = "",
    plan_version: str = "v2",
) -> list[dict[str, str]]:
    acceptance_mode = _normalize_acceptance_mode((manifest_meta or {}).get("acceptance_mode", ""))
    acceptance_title = (
        STAGE_TITLE_MAP["acceptance_code_quality"]
        if acceptance_mode == "CODE_QUALITY_ONLY"
        else STAGE_TITLE_MAP["acceptance_standard"]
    )

    if plan_version == "v1":
        return [
            {"code": "A", "key": "design_freeze", "title": STAGE_TITLE_MAP["design_freeze"]},
            {"code": "B", "key": "implementation", "title": STAGE_TITLE_MAP["implementation"]},
            {"code": "C", "key": "acceptance", "title": acceptance_title},
        ]

    route = [{"code": "A", "key": "design_freeze", "title": STAGE_TITLE_MAP["design_freeze"]}]
    if _prototype_intent_from_content(prototype_content) == "REQUIRED":
        route.append({"code": "B", "key": "prototype_review", "title": STAGE_TITLE_MAP["prototype_review"]})
        route.append({"code": "C", "key": "implementation", "title": STAGE_TITLE_MAP["implementation"]})
        route.append({"code": "D", "key": "acceptance", "title": acceptance_title})
        return route

    route.append({"code": "B", "key": "implementation", "title": STAGE_TITLE_MAP["implementation"]})
    route.append({"code": "C", "key": "acceptance", "title": acceptance_title})
    return route


def _make_stage_score(
    *,
    key: str,
    code: str,
    title: str,
    applicable: bool,
    doc_score: float,
    ready_score: float,
    passed: bool,
    issues: list[str] | None = None,
    evidence_refs: list[str] | None = None,
) -> dict:
    doc_score = _round_score(doc_score)
    ready_score = _round_score(ready_score)
    return {
        "key": key,
        "code": code,
        "title": title,
        "applicable": applicable,
        "doc_score": doc_score,
        "ready_score": ready_score,
        "score": ready_score,
        "passed": bool(passed),
        "level": _stage_level(ready_score, passed=bool(passed), applicable=applicable),
        "issues": _dedupe_keep_order(list(issues or [])),
        "evidence_refs": _dedupe_keep_order(list(evidence_refs or [])),
    }


def _build_design_freeze_stage(
    *,
    route_stage: dict[str, str],
    plan_version: str,
    package_path: Path,
    manifest_meta: dict[str, str] | None,
    why_content: str,
    how_content: str,
    task_content: str,
    track_contents: dict[str, str],
) -> dict:
    issues: list[str] = []
    evidence_refs = [
        V2_MANIFEST if plan_version == "v2" else "why.md",
        PRODUCT_PRD_REL,
        INTEGRATION_CONTRACT_REL,
        TEST_CASES_REL,
        ACCEPTANCE_RELEASE_GATE_REL,
    ]
    doc_score = 0.0
    ready_score = 0.0
    manifest_text = _read_text_if_exists(package_path / V2_MANIFEST) if plan_version == "v2" else ""
    prd_content = track_contents.get(PRODUCT_PRD_REL, "")
    frontend_content = track_contents.get(FRONTEND_IMPL_REL, "")
    backend_content = track_contents.get(BACKEND_API_SPEC_REL, "")
    integration_content = track_contents.get(INTEGRATION_CONTRACT_REL, "")
    test_cases_content = track_contents.get(TEST_CASES_REL, "")
    test_procedure_content = track_contents.get(TEST_PROCEDURE_REL, "")
    release_gate_content = track_contents.get(ACCEPTANCE_RELEASE_GATE_REL, "")
    audience_scope = _normalize_enum((manifest_meta or {}).get(AUDIENCE_SCOPE_KEY, "")) or "UNKNOWN"
    user_input_gate = _normalize_enum((manifest_meta or {}).get(USER_INPUT_CONTRACT_GATE_KEY, "")) or "ENABLED"

    core_outputs_ok = all((package_path / V2_DIR_OUTPUTS / name).exists() for name in V2_REQUIRED_OUTPUT_FILES) if plan_version == "v2" else all(
        (package_path / name).exists() for name in REQUIRED_FILES
    )
    core_tracks_ok = plan_version != "v2" or all(
        rel in track_contents
        for rel in (
            PRODUCT_PRD_REL,
            PRODUCT_BUSINESS_FLOW_REL,
            UX_INTERACTION_FLOW_REL,
            FRONTEND_IMPL_REL,
            BACKEND_API_SPEC_REL,
            INTEGRATION_CONTRACT_REL,
            TEST_CASES_REL,
            TEST_PROCEDURE_REL,
            ACCEPTANCE_RELEASE_GATE_REL,
        )
    )
    if core_outputs_ok and core_tracks_ok:
        doc_score += 2
        ready_score += 2
    else:
        issues.append("阶段 A 缺少核心 outputs / tracks，尚未形成完整冻结方案包")

    source_scope_ok = (
        (plan_version == "v2" and all(marker in manifest_text for marker in ("## 方案目标", "## 需求真相源", "## 当前项目基线判断")))
        or (plan_version == "v1" and "真相源" in (why_content or ""))
    )
    source_scope_ok = source_scope_ok and ("## 目标与范围" in prd_content if prd_content else True)
    if source_scope_ok:
        doc_score += 2
    else:
        issues.append("阶段 A 缺少“目标 / 真相源 / 项目基线”冻结说明")

    if ("真相源与口径锚点" in (why_content or "")) and ("口径与证据" in (how_content or "")):
        ready_score += 2
    else:
        issues.append("阶段 A 的链接视图缺少“真相源与口径锚点 / 口径与证据”回链")

    product_freeze_ok = bool(prd_content) and _contains_heading(prd_content, PRD_PREMORTEM_HEADING) and _contains_heading(prd_content, PRD_FIVE_FIELD_CARD_HEADING)
    product_freeze_ok = product_freeze_ok and bool(track_contents.get(PRODUCT_BUSINESS_FLOW_REL, "")) and bool(track_contents.get(UX_INTERACTION_FLOW_REL, ""))
    if product_freeze_ok:
        doc_score += 2
    else:
        issues.append("阶段 A 的产品/流程真相源尚未冻结完整（PRD / business-flow / interaction-flow）")

    structured_issues = _validate_structured_contract_sections(track_contents, audience_scope=audience_scope) if plan_version == "v2" else []
    close_loop_issues = _validate_close_loop_tracks(track_contents) if plan_version == "v2" else []
    matrix_issues = _validate_functional_delivery_matrices(track_contents, manifest_meta=manifest_meta) if plan_version == "v2" else []
    contract_docs_ok = bool(frontend_content) and bool(backend_content) and bool(integration_content)
    if contract_docs_ok:
        doc_score += 2
    else:
        issues.append("阶段 A 缺少前端 / 后端 / 对接契约文档中的任意一项")
    if not structured_issues and not close_loop_issues:
        ready_score += 2
    else:
        issues.extend(structured_issues)
        issues.extend(close_loop_issues)
    if not matrix_issues:
        ready_score += 2
    else:
        issues.extend(matrix_issues)

    test_gate_docs_ok = bool(test_cases_content) and bool(test_procedure_content) and bool(release_gate_content) and bool(task_content)
    if test_gate_docs_ok:
        doc_score += 2
    else:
        issues.append("阶段 A 缺少测试 / 门禁 / 执行视图文档")

    placeholder_issues: list[str] = []
    if plan_version == "v2":
        if audience_scope in {"END_USER", "MIXED"} and user_input_gate != "DISABLED":
            placeholder_issues.extend(_validate_user_input_contract_tracks(track_contents))
        for rel, text in track_contents.items():
            if rel == PROTOTYPE_TRACK_REL:
                continue
            for marker in _has_track_placeholders(text):
                placeholder_issues.append(f"{rel} 仍包含未收口占位标记: {marker}")
        for label, content in (("outputs/why.md", why_content), ("outputs/how.md", how_content), ("outputs/task.md", task_content)):
            for marker in _collect_markers(content or "", FINAL_OPTION_MARKERS + FINAL_PLACEHOLDER_MARKERS):
                placeholder_issues.append(f"{label} 仍包含未收口标记: {marker}")
    if not placeholder_issues:
        ready_score += 2
    else:
        issues.extend(placeholder_issues)

    passed = ready_score >= 8 and not issues
    return _make_stage_score(
        key=route_stage["key"],
        code=route_stage["code"],
        title=route_stage["title"],
        applicable=True,
        doc_score=doc_score,
        ready_score=ready_score,
        passed=passed,
        issues=issues,
        evidence_refs=evidence_refs,
    )


def _build_prototype_stage(
    *,
    route_stage: dict[str, str],
    package_path: Path,
    prototype_content: str,
    require_finalized: bool,
) -> dict:
    prototype_intent = _prototype_intent_from_content(prototype_content)
    if prototype_intent != "REQUIRED":
        return _make_stage_score(
            key=route_stage["key"],
            code=route_stage["code"],
            title=route_stage["title"],
            applicable=False,
            doc_score=0,
            ready_score=0,
            passed=True,
            issues=[],
            evidence_refs=[PROTOTYPE_TRACK_REL],
        )

    issues, warnings, executable = _validate_prototype_track(
        package_path=package_path,
        content=prototype_content,
        require_finalized=require_finalized,
    )
    doc_score = 0.0
    ready_score = 0.0
    prototype_meta = _extract_metadata(
        prototype_content,
        {
            "prototype_intent",
            "prototype_delivery",
            "prototype_framework_sync",
            "prototype_framework_name",
            "prototype_workspace_dir",
            "prototype_output_dir",
        },
    )
    if prototype_content:
        doc_score += 3
    if all(_normalize_value(v) for v in prototype_meta.values()):
        doc_score += 3
    if all(marker in (prototype_content or "") for marker in ("## 产出前置判定", "## 需求澄清闭环", "## 原型工程环境", "## 交付与验收")):
        doc_score += 4

    if doc_score >= 6:
        ready_score += 4
    if executable and not issues:
        ready_score += 6
    else:
        issues.extend(warnings)

    passed = executable and not issues
    return _make_stage_score(
        key=route_stage["key"],
        code=route_stage["code"],
        title=route_stage["title"],
        applicable=True,
        doc_score=doc_score,
        ready_score=ready_score,
        passed=passed,
        issues=issues,
        evidence_refs=[PROTOTYPE_TRACK_REL, "deliverables/prototype/"],
    )


def _build_implementation_stage(
    *,
    route_stage: dict[str, str],
    plan_version: str,
    package_path: Path,
    task_content: str,
    tasks: dict,
    track_contents: dict[str, str],
    design_stage: dict,
) -> dict:
    issues: list[str] = []
    evidence_refs = [
        "tracks/implementation/owner-matrix.md",
        "tracks/implementation/write-packets.md",
        *V2_EXECUTION_PACKET_TRACK_MAP.values(),
        "outputs/task.md" if plan_version == "v2" else "task.md",
    ]
    doc_score = 0.0
    ready_score = 0.0

    if plan_version == "v1":
        total = int((tasks or {}).get("total", 0) or 0)
        completed = int((tasks or {}).get("by_status", {}).get("completed", 0) or 0)
        failed = int((tasks or {}).get("by_status", {}).get("failed", 0) or 0)
        uncertain = int((tasks or {}).get("by_status", {}).get("uncertain", 0) or 0)
        if bool(task_content) and total > 0:
            doc_score = 10.0
        ready_score = 2.0 if design_stage.get("passed") else 0.0
        if total > 0:
            ready_score += 8.0 * completed / total
        if failed > 0:
            issues.append(f"存在 {failed} 个失败任务")
            ready_score -= min(failed, 2)
        if uncertain > 0:
            issues.append(f"存在 {uncertain} 个待确认任务")
            ready_score -= min(uncertain * 0.5, 2)
        if total > completed:
            issues.append(f"正式实现尚未完成：剩余 {total - completed} 个任务")
        passed = total > 0 and completed == total and failed == 0 and uncertain == 0
        return _make_stage_score(
            key=route_stage["key"],
            code=route_stage["code"],
            title=route_stage["title"],
            applicable=True,
            doc_score=doc_score,
            ready_score=ready_score,
            passed=passed,
            issues=issues,
            evidence_refs=evidence_refs,
        )

    owner_alignment_issues = _validate_v2_task_owner_alignment(task_content, track_contents)
    role_mapping_issues = _validate_v2_execution_packet_role_mapping(track_contents)
    traceability_issues = _validate_v2_task_packet_traceability(
        package_path=package_path,
        task_content=task_content,
        write_packets_content=track_contents.get("tracks/implementation/write-packets.md", ""),
    )
    matrix_issues = _validate_functional_delivery_matrices(track_contents)
    prereq_issues = [*owner_alignment_issues, *role_mapping_issues, *traceability_issues, *matrix_issues]

    if track_contents.get("tracks/implementation/owner-matrix.md", ""):
        doc_score += 3
    if all(track_contents.get(rel, "") for rel in V2_EXECUTION_PACKET_TRACK_MAP.values()) and track_contents.get("tracks/implementation/write-packets.md", ""):
        doc_score += 3
    if bool(task_content) and int((tasks or {}).get("total", 0) or 0) > 0:
        doc_score += 2
    if not prereq_issues:
        doc_score += 2

    total = int((tasks or {}).get("total", 0) or 0)
    completed = int((tasks or {}).get("by_status", {}).get("completed", 0) or 0)
    failed = int((tasks or {}).get("by_status", {}).get("failed", 0) or 0)
    uncertain = int((tasks or {}).get("by_status", {}).get("uncertain", 0) or 0)

    if design_stage.get("passed"):
        ready_score += 2
    if not prereq_issues:
        ready_score += 4
    if total > 0:
        ready_score += 4 * completed / total
    if failed > 0:
        ready_score -= min(failed, 2)
        issues.append(f"存在 {failed} 个失败任务")
    if uncertain > 0:
        ready_score -= min(uncertain * 0.5, 2)
        issues.append(f"存在 {uncertain} 个待确认任务")
    if prereq_issues:
        issues.extend(prereq_issues)
    if total > completed:
        issues.append(f"正式实现尚未完成：剩余 {total - completed} 个任务")

    passed = total > 0 and completed == total and failed == 0 and uncertain == 0 and not prereq_issues
    return _make_stage_score(
        key=route_stage["key"],
        code=route_stage["code"],
        title=route_stage["title"],
        applicable=True,
        doc_score=doc_score,
        ready_score=ready_score,
        passed=passed,
        issues=issues,
        evidence_refs=evidence_refs,
    )


def _build_acceptance_stage(
    *,
    route_stage: dict[str, str],
    plan_version: str,
    package_path: Path,
    why_content: str,
    track_contents: dict[str, str],
    manifest_meta: dict[str, str] | None,
    final_gate: dict | None,
) -> dict:
    issues: list[str] = list((final_gate or {}).get("issues", []) or [])
    evidence_refs = [TEST_CASES_REL, TEST_PROCEDURE_REL, ACCEPTANCE_RELEASE_GATE_REL, V2_MANIFEST if plan_version == "v2" else "why.md"]
    doc_score = 0.0
    ready_score = 0.0

    test_cases_content = track_contents.get(TEST_CASES_REL, "")
    test_procedure_content = track_contents.get(TEST_PROCEDURE_REL, "")
    release_gate_content = track_contents.get(ACCEPTANCE_RELEASE_GATE_REL, "")
    case_total = _count_case_ids(test_cases_content)
    release_stats = _collect_checklist_stats(release_gate_content)
    why_final_raw = (_extract_metadata(why_content or "", {"final_confirm"}).get("final_confirm") or "").strip()
    why_final_code = _normalize_enum(why_final_raw)
    manifest_final_code = _normalize_enum((manifest_meta or {}).get("final_confirm", ""))

    if case_total >= 8:
        doc_score += 2
    else:
        issues.append(f"验收用例数不足 8 条（当前 {case_total}）")
    if _contains_heading(test_procedure_content, TEST_PROCEDURE_UAT_HEADING) and _contains_heading(test_procedure_content, TEST_PROCEDURE_POSTMORTEM_HEADING):
        doc_score += 2
    else:
        issues.append("测试步骤文档缺少跨角色 UAT 或 Postmortem 回流章节")
    if all(_contains_heading(release_gate_content, f"## {title}") for title in RELEASE_GATE_SEQUENCE_TITLES):
        doc_score += 2
    else:
        issues.append("release-gate 缺少固定顺序门禁分组")
    if _has_release_gate_kb_trace_marker(release_gate_content or ""):
        doc_score += 2
    else:
        issues.append("release-gate 缺少接口与知识库校验留痕说明")
    if why_final_raw and (plan_version == "v1" or bool((manifest_meta or {}).get("final_confirm", ""))):
        doc_score += 2
    else:
        issues.append("验收阶段缺少 @final_confirm 元信息声明")

    if release_stats["total"] > 0:
        ready_score += 6 * release_stats["closed"] / release_stats["total"]
    if why_final_code == "YES" and (plan_version == "v1" or manifest_final_code == "YES"):
        ready_score += 2
    ready_score += 2 * float((final_gate or {}).get("score", 0) or 0) / 10

    if plan_version == "v2":
        kb_sync_issues = _validate_release_gate_kb_sync(release_gate_content, package_path)
        if kb_sync_issues:
            ready_score = max(0.0, ready_score - 1)
            issues.extend(kb_sync_issues)

    passed = bool((final_gate or {}).get("passed"))
    return _make_stage_score(
        key=route_stage["key"],
        code=route_stage["code"],
        title=route_stage["title"],
        applicable=True,
        doc_score=doc_score,
        ready_score=ready_score,
        passed=passed,
        issues=issues,
        evidence_refs=evidence_refs,
    )


def _build_stage_scores(
    *,
    plan_version: str,
    package_path: Path,
    result: dict,
    stage_route: list[dict[str, str]],
    manifest_meta: dict[str, str] | None,
    prototype_content: str,
    why_content: str,
    how_content: str,
    task_content: str,
    track_contents: dict[str, str],
    final_gate: dict | None,
    require_finalized: bool,
) -> dict[str, dict]:
    stage_scores: dict[str, dict] = {}
    route_by_key = {stage["key"]: stage for stage in stage_route}

    design_stage = _build_design_freeze_stage(
        route_stage=route_by_key["design_freeze"],
        plan_version=plan_version,
        package_path=package_path,
        manifest_meta=manifest_meta,
        why_content=why_content,
        how_content=how_content,
        task_content=task_content,
        track_contents=track_contents,
    )
    stage_scores["design_freeze"] = design_stage

    if "prototype_review" in route_by_key:
        stage_scores["prototype_review"] = _build_prototype_stage(
            route_stage=route_by_key["prototype_review"],
            package_path=package_path,
            prototype_content=prototype_content,
            require_finalized=require_finalized,
        )

    stage_scores["implementation"] = _build_implementation_stage(
        route_stage=route_by_key["implementation"],
        plan_version=plan_version,
        package_path=package_path,
        task_content=task_content,
        tasks=result.get("tasks") or {},
        track_contents=track_contents,
        design_stage=design_stage,
    )

    stage_scores["acceptance"] = _build_acceptance_stage(
        route_stage=route_by_key["acceptance"],
        plan_version=plan_version,
        package_path=package_path,
        why_content=why_content,
        track_contents=track_contents,
        manifest_meta=manifest_meta,
        final_gate=final_gate,
    )
    return stage_scores


def _build_start_gate(stage_route: list[dict[str, str]], stage_scores: dict[str, dict]) -> dict | None:
    implementation_index = next((idx for idx, stage in enumerate(stage_route) if stage.get("key") == "implementation"), -1)
    if implementation_index < 0:
        return None

    required_stage_keys: list[str] = []
    required_stage_codes: list[str] = []
    blocking_stage_keys: list[str] = []
    blocking_issues: list[str] = []

    for stage in stage_route[:implementation_index]:
        score = stage_scores.get(stage.get("key", ""), {})
        if not score:
            blocking_stage_keys.append(stage.get("key", ""))
            blocking_issues.append(f"{stage.get('title', stage.get('key', ''))} 缺少评分结果")
            continue
        if not score.get("applicable", True):
            continue
        stage_key = str(stage.get("key", ""))
        required_stage_keys.append(stage_key)
        required_stage_codes.append(str(stage.get("code", "")))
        if not score.get("passed"):
            blocking_stage_keys.append(stage_key)
            for issue in (score.get("issues") or [])[:2]:
                blocking_issues.append(f"{stage.get('title', stage_key)}：{issue}")

    dedup_blocking_issues = _dedupe_keep_order(blocking_issues)
    dedup_blocking_keys = _dedupe_keep_order([key for key in blocking_stage_keys if key])
    return {
        "passed": len(dedup_blocking_keys) == 0,
        "required_stage_keys": required_stage_keys,
        "required_stage_codes": required_stage_codes,
        "blocking_stage_keys": dedup_blocking_keys,
        "blocking_issues": dedup_blocking_issues[:8],
    }


def _build_stage_gate(stage_route: list[dict[str, str]], stage_scores: dict[str, dict]) -> dict | None:
    if not stage_route:
        return None

    completed: list[str] = []
    last_passed: dict[str, str] | None = None
    current: dict[str, str] | None = None

    for stage in stage_route:
        score = stage_scores.get(stage["key"], {})
        if not score:
            current = stage
            break
        if not score.get("applicable", True):
            continue
        if score.get("passed"):
            completed.append(stage["key"])
            last_passed = stage
            continue
        current = stage
        break

    if current is None:
        current = last_passed or stage_route[-1]

    current_score = stage_scores.get(current["key"], {})
    return {
        "current_stage_key": current.get("key"),
        "current_stage_code": current.get("code"),
        "current_stage_title": current.get("title"),
        "current_doc_score": current_score.get("doc_score"),
        "current_ready_score": current_score.get("ready_score"),
        "current_level": current_score.get("level"),
        "last_passed_stage_key": last_passed.get("key") if last_passed else None,
        "last_passed_stage_code": last_passed.get("code") if last_passed else None,
        "last_passed_stage_title": last_passed.get("title") if last_passed else None,
        "completed_stage_keys": completed,
        "blocking_issues": list((current_score.get("issues") or [])[:5]),
        "start_gate": _build_start_gate(stage_route, stage_scores),
    }


def _extract_start_score(stage_scores: dict[str, dict] | None) -> float | None:
    """提取“开工评分”。

    设计目标：避免仅看 `ready_score` 导致“文档不齐但分数很高”的误读。

    规则（保守）：
    - 同时存在 `doc_score` 与 `ready_score` 时，取两者较小值。
    - 仅存在其一时，取存在的那个。
    """

    if not isinstance(stage_scores, dict):
        return None

    design_score = stage_scores.get("design_freeze")
    if not isinstance(design_score, dict):
        return None

    doc_score = design_score.get("doc_score")
    ready_score = design_score.get("ready_score")

    numeric_scores: list[float] = []
    for value in (doc_score, ready_score):
        if isinstance(value, (int, float)):
            numeric_scores.append(float(value))

    if not numeric_scores:
        return None

    return min(numeric_scores)


def _strip_inline_code(raw: str) -> str:
    value = (raw or "").strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        return value[1:-1].strip()
    return value


def _is_unknown_value(raw: str) -> bool:
    value = _strip_inline_code(raw)
    if not value:
        return True
    if value in {"[列表]", "[]", "-", "无", "暂无", "待填写"}:
        return True
    if re.search(r"\[[^\]]+\]", value):
        return True
    return False


def _load_v2_owner_matrix_context(content: str) -> dict[str, bool]:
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

    for raw_line in (content or "").splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 5:
            continue

        owner = _strip_inline_code(cells[0]).lower()
        if owner in {"owner", "---"}:
            continue
        if re.fullmatch(r":?-{3,}:?", owner):
            continue
        flag_name = owner_mapping.get(owner)
        if not flag_name:
            continue

        allowed_change = cells[2]
        forbidden_change = cells[3]
        if not _is_unknown_value(allowed_change) or not _is_unknown_value(forbidden_change):
            context[flag_name] = True

    return context


def _iter_v2_execution_packet_contents(track_contents: dict[str, str]) -> list[tuple[str, str]]:
    return [
        (owner, track_contents.get(rel, ""))
        for owner, rel in V2_EXECUTION_PACKET_TRACK_MAP.items()
    ]


def _load_v2_execution_packet_context(track_contents: dict[str, str]) -> dict[str, bool]:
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

    for expected_owner, content in _iter_v2_execution_packet_contents(track_contents):
        flag_name = owner_mapping.get(expected_owner)
        if not flag_name:
            continue

        blocks = re.split(r"(?m)^###\s+", content or "")
        for block in blocks[1:]:
            owner_match = re.search(r"^- owner:\s*(.+?)\s*$", block, re.MULTILINE)
            declared_owner = _strip_inline_code(owner_match.group(1)).lower() if owner_match else expected_owner
            if declared_owner not in {expected_owner, ""}:
                continue
            if _is_unknown_value(declared_owner):
                declared_owner = expected_owner

            values = []
            for field in ["consumer_role", "target_files", "expected_change", "acceptance_criteria"]:
                match = re.search(rf"^- {field}:\s*(.+?)\s*$", block, re.MULTILINE)
                values.append(match.group(1) if match else "")

            if any(not _is_unknown_value(value) for value in values):
                context[flag_name] = True
                break

    return context


def _parse_execution_packet_roles(raw: str) -> list[str]:
    text = _strip_inline_code(raw or "").strip()
    if not text or _is_unknown_value(text):
        return []
    text = text.strip("[]")
    text = text.replace("或", "|")
    return [token.strip("`()[]（）") for token in re.split(r"[|,/、\s]+", text) if token.strip("`()[]（）")]


def _validate_v2_execution_packet_role_mapping(track_contents: dict[str, str]) -> list[str]:
    issues: list[str] = []

    for expected_owner, rel in V2_EXECUTION_PACKET_TRACK_MAP.items():
        content = track_contents.get(rel, "")
        if not content.strip():
            continue

        allowed_roles = V2_EXECUTION_PACKET_ALLOWED_CONSUMER_ROLES.get(expected_owner, set())
        blocks = re.split(r"(?m)^###\s+", content)
        for index, block in enumerate(blocks[1:], start=1):
            title = block.splitlines()[0].strip() if block.strip() else f"block#{index}"

            owner_match = re.search(r"^- owner:\s*(.+?)\s*$", block, re.MULTILINE)
            owner_raw = owner_match.group(1).strip() if owner_match else expected_owner
            declared_owner = _strip_inline_code(owner_raw).lower()
            if not declared_owner or _is_unknown_value(declared_owner):
                declared_owner = expected_owner

            if declared_owner != expected_owner:
                issues.append(
                    f"{rel} 中 `{title}` 的 owner 必须为 `{expected_owner}`，实际为 `{declared_owner}`"
                )
                continue

            consumer_match = re.search(r"^- consumer_role:\s*(.+?)\s*$", block, re.MULTILINE)
            consumer_raw = consumer_match.group(1).strip() if consumer_match else ""
            consumer_roles = _parse_execution_packet_roles(consumer_raw)
            if not consumer_roles:
                issues.append(
                    f"{rel} 中 `{title}` 缺少合法 consumer_role；owner=`{expected_owner}` 允许值：{', '.join(sorted(allowed_roles))}"
                )
                continue

            invalid_roles = [role for role in consumer_roles if role not in allowed_roles]
            if invalid_roles:
                issues.append(
                    f"{rel} 中 `{title}` 的 consumer_role 与 owner=`{expected_owner}` 不匹配：{', '.join(invalid_roles)}（允许值：{', '.join(sorted(allowed_roles))}）"
                )

    return issues


def _validate_v2_task_owner_alignment(task_content: str, track_contents: dict[str, str]) -> list[str]:
    owner_context = _load_v2_owner_matrix_context(track_contents.get("tracks/implementation/owner-matrix.md", ""))
    packet_context = _load_v2_execution_packet_context(track_contents)
    has_backend_work = owner_context["has_backend_owner"] or packet_context["has_backend_packet"]
    has_frontend_work = owner_context["has_frontend_owner"] or packet_context["has_frontend_packet"]

    has_backend_task = bool(re.search(r"^###\s+[0-9]+(?:\.[0-9]+)*\s+正式后端开发\s*$", task_content or "", re.MULTILINE))
    has_frontend_task = bool(re.search(r"^###\s+[0-9]+(?:\.[0-9]+)*\s+正式前端开发\s*$", task_content or "", re.MULTILINE))
    has_blocking_task = bool(
        re.search(r"^###\s+[0-9]+(?:\.[0-9]+)*\s+补齐正式实现 owner / execution-packets\s*$", task_content or "", re.MULTILINE)
    )

    issues: list[str] = []
    if has_backend_work != has_backend_task:
        issues.append(
            "outputs/task.md 与 implementation 真相源不一致：正式后端开发任务存在性应与 owner-matrix/execution-packets 推断一致"
        )
    if has_frontend_work != has_frontend_task:
        issues.append(
            "outputs/task.md 与 implementation 真相源不一致：正式前端开发任务存在性应与 owner-matrix/execution-packets 推断一致"
        )
    if not has_backend_work and not has_frontend_work and not has_blocking_task:
        issues.append(
            "outputs/task.md 与 implementation 真相源不一致：当 owner-matrix/execution-packets 仍不足以判断正式实现归属时，必须生成“补齐正式实现 owner / execution-packets”阻断任务"
        )
    if (has_backend_work or has_frontend_work) and has_blocking_task:
        issues.append(
            "outputs/task.md 与 implementation 真相源不一致：已能从 owner-matrix/execution-packets 判断正式实现归属时，不应继续保留“补齐正式实现 owner / execution-packets”阻断任务"
        )
    return issues


def _has_track_placeholders(content: str) -> list[str]:
    markers: list[str] = []
    text = content or ""
    for marker in TRACK_PLACEHOLDER_MARKERS:
        if marker in text:
            markers.append(marker)
    if "[?]" in text:
        markers.append("[?]")
    if ANGLE_OPTION_RE.search(text):
        markers.append("<A|B|C>")
    return markers


def _resolve_declared_track_path(package_path: Path, raw_value: str) -> Path | None:
    value = _strip_inline_code(raw_value).replace("\\", "/")
    if not value or value in {"N/A", "无", "NONE"}:
        return None
    path = Path(value)
    if path.is_absolute():
        return path
    return package_path / path


def _contains_glob_pattern(raw_value: str | None) -> bool:
    value = _strip_inline_code(raw_value or "").replace("\\", "/")
    return any(ch in value for ch in ("*", "?", "["))


def _resolve_declared_track_base_path(package_path: Path, raw_value: str) -> Path | None:
    value = _strip_inline_code(raw_value).replace("\\", "/")
    if not value or value in {"N/A", "无", "NONE"}:
        return None
    if not _contains_glob_pattern(value):
        return _resolve_declared_track_path(package_path, value)

    first_glob = min(idx for idx, ch in enumerate(value) if ch in "*?[")
    slash_index = value.rfind("/", 0, first_glob)
    if slash_index < 0:
        return None
    base = value[:slash_index]
    if not base:
        return None
    return _resolve_declared_track_path(package_path, base)


def _contains_track_reference(content: str, *candidates: str) -> bool:
    text = (content or "").replace("\\", "/")
    return any(candidate.replace("\\", "/") in text for candidate in candidates if candidate)


def _contains_heading(content: str, heading: str) -> bool:
    return bool(re.search(rf"(?m)^{re.escape(heading)}\s*$", content or ""))


def _contains_any_heading(content: str, headings: tuple[str, ...]) -> bool:
    return any(_contains_heading(content, heading) for heading in headings)


def _contains_all_keywords(content: str, keywords: tuple[str, ...]) -> bool:
    text = content or ""
    return all(keyword in text for keyword in keywords)


def _extract_heading_block(content: str, heading: str) -> str:
    if not (content or "").strip():
        return ""
    match = re.search(rf"(?ms)^{re.escape(heading)}\s*$\n(.*?)(?=^##\s+|\Z)", content or "")
    return (match.group(1) if match else "").strip()


def _is_markdown_separator_row(cells: list[str]) -> bool:
    normalized = [cell.replace(" ", "") for cell in cells if cell]
    if not normalized:
        return False
    return all(bool(re.fullmatch(r":?-{3,}:?", cell)) for cell in normalized)


def _parse_markdown_table_rows(block: str) -> list[list[str]]:
    lines = [line.strip() for line in (block or "").splitlines() if line.strip().startswith("|")]
    if len(lines) < 3:
        return []
    rows: list[list[str]] = []
    for raw_line in lines[2:]:
        cells = [_normalize_value(cell) for cell in raw_line.strip("|").split("|")]
        if not cells:
            continue
        if _is_markdown_separator_row(cells):
            continue
        rows.append(cells)
    return rows


def _parse_markdown_table_headers(block: str) -> list[str]:
    lines = [line.strip() for line in (block or "").splitlines() if line.strip().startswith("|")]
    if len(lines) < 2:
        return []
    headers = [_normalize_value(cell) for cell in lines[0].strip("|").split("|")]
    return headers


def _collect_trace_ids_from_rows(rows: list[list[str]]) -> set[str]:
    trace_ids: set[str] = set()
    for row in rows:
        if not row:
            continue
        trace_id = _normalize_value(_strip_inline_code(row[0] if row else ""))
        if not trace_id or _is_unknown_value(trace_id):
            continue
        if trace_id.lower() in {"traceid", "trace_id", "id"}:
            continue
        trace_ids.add(trace_id)
    return trace_ids


def _validate_functional_delivery_matrices(track_contents: dict[str, str], manifest_meta: dict[str, str] | None = None) -> list[str]:
    issues: list[str] = []
    matrix_heading_map = {
        FRONTEND_IMPL_REL: FRONTEND_FUNCTION_MATRIX_HEADING,
        BACKEND_API_SPEC_REL: BACKEND_FUNCTION_MATRIX_HEADING,
        INTEGRATION_CONTRACT_REL: INTEGRATION_FUNCTION_MATRIX_HEADING,
        TEST_CASES_REL: TEST_CASES_FUNCTION_MATRIX_HEADING,
    }
    matrix_trace_ids: dict[str, set[str]] = {}

    for rel, heading in matrix_heading_map.items():
        content = track_contents.get(rel, "")
        if not (content or "").strip():
            continue
        if not _contains_heading(content, heading):
            issues.append(f"{rel} 缺少“{heading.replace('## ', '')}”章节")
            continue

        block = _extract_heading_block(content, heading)
        headers = _parse_markdown_table_headers(block)
        rows = _parse_markdown_table_rows(block)
        if not rows:
            issues.append(f"{rel} 的 `{heading}` 至少需要 1 行数据（非表头）")
            continue

        marker_hits = _has_track_placeholders(block)
        if marker_hits:
            marker_text = "、".join(_dedupe_keep_order(marker_hits))
            issues.append(f"{rel} 的 `{heading}` 仍包含未收口标记：{marker_text}")

        for row_idx, row in enumerate(rows, start=1):
            trace_id = _normalize_value(_strip_inline_code(row[0] if row else ""))
            if not trace_id or _is_unknown_value(trace_id):
                issues.append(f"{rel} 的 `{heading}` 第 {row_idx} 行缺少有效 traceId")
            for col_idx, cell in enumerate(row[1:], start=1):
                value = _normalize_value(_strip_inline_code(cell))
                if _is_unknown_value(value):
                    column_label = headers[col_idx] if col_idx < len(headers) else f"第 {col_idx + 1} 列"
                    issues.append(f"{rel} 的 `{heading}` 第 {row_idx} 行缺少有效“{column_label}”")

        matrix_trace_ids[rel] = _collect_trace_ids_from_rows(rows)

    integration_content = track_contents.get(INTEGRATION_CONTRACT_REL, "")
    base_trace_ids: set[str] = set()
    if (integration_content or "").strip() and _contains_heading(integration_content, INTEGRATION_FIVE_FIELD_CARD_HEADING):
        base_rows = _parse_markdown_table_rows(_extract_heading_block(integration_content, INTEGRATION_FIVE_FIELD_CARD_HEADING))
        base_trace_ids = _collect_trace_ids_from_rows(base_rows)
        if not base_trace_ids:
            issues.append(f"{INTEGRATION_CONTRACT_REL} 的 `{INTEGRATION_FIVE_FIELD_CARD_HEADING}` 缺少有效 traceId")

    if base_trace_ids:
        for rel, heading in matrix_heading_map.items():
            trace_ids = matrix_trace_ids.get(rel, set())
            if not trace_ids:
                continue
            missing_ids = sorted(base_trace_ids - trace_ids)
            if missing_ids:
                preview = "、".join(missing_ids[:5])
                suffix = "…" if len(missing_ids) > 5 else ""
                issues.append(f"{rel} 的 `{heading}` 缺少 traceId 覆盖：{preview}{suffix}")

    progressive_metrics, progressive_issues = _collect_progressive_contract_metrics(track_contents, manifest_meta)
    if progressive_metrics.get("enabled"):
        issues.extend(progressive_issues)

    return _dedupe_keep_order(issues)


def _read_manifest_meta(manifest_path: Path) -> dict[str, str]:
    try:
        content = manifest_path.read_text(encoding="utf-8")
    except Exception:
        return {}
    return _extract_metadata(
        content,
        {
            "plan_version",
            "pkg_type",
            "complexity_initial",
            "complexity_review",
            "delivery_mode",
            "task_release_gate_granularity",
            "acceptance_mode",
            AUDIENCE_SCOPE_KEY,
            USER_INPUT_CONTRACT_GATE_KEY,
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
            "final_confirm",
            "created_at",
            "generated_by",
        },
    )


def _validate_status_sync_contract(
    task_content: str,
    manifest_meta: dict[str, str] | None,
    issues_csv_path: Path | None = None,
) -> tuple[list[str], list[str]]:
    manifest_meta = manifest_meta or {}
    issues: list[str] = []
    warnings: list[str] = []
    mode = _normalize_enum(manifest_meta.get("status_sync_mode", ""))
    enabled = _normalize_enum(manifest_meta.get("status_sync_enabled", ""))
    policy = _normalize_enum(manifest_meta.get("status_sync_conflict_policy", "").replace("-", "_"))
    binding_mode = _normalize_enum(manifest_meta.get("csv_row_binding_mode", "")) or "STRICT"
    task_node_strategy = _normalize_enum(manifest_meta.get("task_node_id_strategy", "")) or "TRACE_INTERFACE_NUMBER"

    if mode and mode not in SYNC_MODE_CODES:
        issues.append("manifest.md 的 @status_sync_mode 非法：只允许 OFF|TASK_MASTER|CSV_MASTER|LEDGER_MASTER")
    if enabled and enabled not in {"TRUE", "FALSE"}:
        issues.append("manifest.md 的 @status_sync_enabled 非法：只允许 TRUE|FALSE")
    if policy and policy not in CONFLICT_POLICY_CODES:
        issues.append("manifest.md 的 @status_sync_conflict_policy 非法：只允许 report-and-stop|prefer-task|prefer-csv")
    if binding_mode and binding_mode not in CSV_BINDING_MODE_CODES:
        issues.append("manifest.md 的 @csv_row_binding_mode 非法：只允许 STRICT|RELAXED")
    if task_node_strategy and task_node_strategy not in TASK_NODE_ID_STRATEGY_CODES:
        issues.append("manifest.md 的 @task_node_id_strategy 非法：只允许 AUTO_NUMBER|TRACE_INTERFACE_NUMBER|MANUAL")
    if enabled == "TRUE" and mode == "OFF":
        issues.append("manifest.md 启用 @status_sync_enabled=TRUE 时，不允许同时设置 @status_sync_mode=OFF")
    if mode == "LEDGER_MASTER":
        warnings.append("manifest.md 当前 @status_sync_mode=LEDGER_MASTER：该模式仍为预留语义，现阶段不支持真实同步/真实写回")
    if binding_mode == "RELAXED":
        warnings.append("manifest.md 当前 @csv_row_binding_mode=RELAXED：该模式仍为预留语义，现阶段同步脚本仅支持 STRICT")

    task_nodes = parse_task_nodes(task_content)
    if enabled == "TRUE":
        missing_task_node_ids = [node.task_id for node in task_nodes if not node.node_id]
        if missing_task_node_ids:
            preview = "、".join(missing_task_node_ids[:5])
            suffix = "…" if len(missing_task_node_ids) > 5 else ""
            issues.append(f"outputs/task.md 缺少 task_node_id 注释：{preview}{suffix}")

    if issues_csv_path and issues_csv_path.exists():
        fieldnames, rows = read_csv_rows(issues_csv_path)
        if enabled == "TRUE" and "task_node_id" not in fieldnames:
            issues.append(f"{issues_csv_path.name} 缺少 task_node_id 列，无法做状态同步校验")
        if "task_node_id" in fieldnames:
            csv_ids = [str(row.get("task_node_id", "")).strip() for row in rows if str(row.get("task_node_id", "")).strip()]
            duplicates = sorted({value for value in csv_ids if csv_ids.count(value) > 1})
            if duplicates and binding_mode == "STRICT":
                preview = "、".join(duplicates[:5])
                suffix = "…" if len(duplicates) > 5 else ""
                issues.append(f"{issues_csv_path.name} 存在重复 task_node_id，STRICT 模式不允许：{preview}{suffix}")
        if enabled != "TRUE":
            warnings.append("status sync 未启用：旧包仍可继续走快照导出模式，不做 task_node_id / CSV 映射硬阻断")
    return issues, warnings


def _normalize_manifest_toggle(raw_value: str) -> str:
    code = _normalize_enum(raw_value)
    if code in USER_INPUT_CONTRACT_GATE_ALLOWED:
        return code
    return ""


def _normalize_audience_scope(raw_value: str) -> str:
    code = _normalize_enum(raw_value)
    if code == "TECHNICAL_USER":
        code = "TECHNICAL"
    if code in AUDIENCE_SCOPE_ALLOWED:
        return code
    return ""


def _normalize_progressive_disclosure(raw_value: str) -> str:
    code = _normalize_enum(raw_value)
    return code if code in {"ENABLED", "DISABLED"} else ""


def _normalize_granularity_level(raw_value: str) -> str:
    code = _normalize_enum(raw_value)
    return code if code in {"L0", "L1", "L2", "L3"} else ""


def _normalize_task_api_granularity(raw_value: str) -> str:
    code = _normalize_enum(raw_value)
    return code if code in {"FEATURE", "INTERFACE"} else ""


def _normalize_parallel_ready(raw_value: str) -> str:
    code = _normalize_enum(raw_value)
    return code if code in {"TRUE", "FALSE"} else ""


def _normalize_header_token(value: str) -> str:
    return re.sub(r"[^a-z0-9一-鿿]+", "", _normalize_value(value).lower())


def _find_matching_header(headers: list[str], *keyword_groups: tuple[str, ...] | str) -> str:
    for keywords in keyword_groups:
        tokens = keywords if isinstance(keywords, tuple) else (keywords,)
        normalized_tokens = [_normalize_header_token(token) for token in tokens if token]
        if not normalized_tokens:
            continue
        for header in headers:
            normalized_header = _normalize_header_token(header)
            if all(token in normalized_header for token in normalized_tokens):
                return header
    return ""


def _build_markdown_table_row_maps(block: str) -> tuple[list[str], list[dict[str, str]]]:
    headers = _parse_markdown_table_headers(block)
    rows = _parse_markdown_table_rows(block)
    mapped_rows: list[dict[str, str]] = []
    for row in rows:
        mapped_rows.append({headers[idx]: row[idx] if idx < len(row) else "" for idx in range(len(headers))})
    return headers, mapped_rows


def _pick_row_value(headers: list[str], row: dict[str, str], *keyword_groups: tuple[str, ...] | str) -> str:
    header = _find_matching_header(headers, *keyword_groups)
    return _normalize_value(row.get(header, "")) if header else ""


def _split_ref_values(raw_value: str) -> list[str]:
    values: list[str] = []
    for token in re.split(r"[、，,;\n]+", _normalize_value(raw_value)):
        value = _normalize_value(_strip_inline_code(token)).strip("`")
        if not value or _is_unknown_value(value) or value in values:
            continue
        values.append(value)
    return values


def _coverage_text(done: int, total: int) -> str:
    return f"{done}/{total}" if total > 0 else "0/0"


def _collect_progressive_contract_metrics(track_contents: dict[str, str], manifest_meta: dict[str, str] | None) -> tuple[dict[str, object], list[str]]:
    manifest_meta = manifest_meta or {}
    progressive_disclosure = _normalize_progressive_disclosure(manifest_meta.get("progressive_disclosure", ""))
    granularity_level = _normalize_granularity_level(manifest_meta.get("granularity_level", ""))
    task_api_granularity = _normalize_task_api_granularity(manifest_meta.get("task_api_granularity", ""))
    parallel_ready = _normalize_parallel_ready(manifest_meta.get("parallel_ready", ""))
    enabled = progressive_disclosure == "ENABLED" and task_api_granularity == "INTERFACE"
    metrics: dict[str, object] = {
        "enabled": enabled,
        "progressive_disclosure": progressive_disclosure or "DISABLED",
        "granularity_level": granularity_level or "",
        "task_api_granularity": task_api_granularity or "",
        "parallel_ready": parallel_ready == "TRUE",
        "interface_registry_coverage": "0/0",
        "field_registry_coverage": "0/0",
        "task_node_coverage": "0/0",
        "parallel_ready_coverage": "0/0",
    }
    if not enabled:
        return metrics, []

    issues: list[str] = []
    strict_interface = granularity_level in {"L1", "L2", "L3"} or parallel_ready == "TRUE"
    strict_field = granularity_level in {"L2", "L3"} or parallel_ready == "TRUE"

    heading_targets = (
        (BACKEND_API_SPEC_REL, BACKEND_INTERFACE_TASK_MATRIX_HEADING),
        (FRONTEND_IMPL_REL, FRONTEND_INTERFACE_TASK_MATRIX_HEADING),
        (INTEGRATION_CONTRACT_REL, INTEGRATION_INTERFACE_CHAIN_HEADING),
    )
    for rel, heading in heading_targets:
        content = track_contents.get(rel, "")
        if not content or not _contains_heading(content, heading):
            issues.append(f"{rel} 缺少“{heading.replace('## ', '')}”章节")

    def parse_rows(rel: str, heading: str) -> tuple[list[str], list[dict[str, str]]]:
        content = track_contents.get(rel, "")
        if not content or not _contains_heading(content, heading):
            return [], []
        return _build_markdown_table_row_maps(_extract_heading_block(content, heading))

    integration_headers, integration_rows = parse_rows(INTEGRATION_CONTRACT_REL, INTEGRATION_INTERFACE_CHAIN_HEADING)
    backend_headers, backend_rows = parse_rows(BACKEND_API_SPEC_REL, BACKEND_INTERFACE_TASK_MATRIX_HEADING)
    frontend_headers, frontend_rows = parse_rows(FRONTEND_IMPL_REL, FRONTEND_INTERFACE_TASK_MATRIX_HEADING)

    def collect_registry(headers: list[str], rows: list[dict[str, str]]) -> tuple[dict[str, str], dict[str, list[str]]]:
        registry: dict[str, str] = {}
        cases: dict[str, list[str]] = {}
        for row in rows:
            interface_id = _pick_row_value(headers, row, "interface_id")
            task_id = _pick_row_value(headers, row, "task_id")
            interface_id = _normalize_value(_strip_inline_code(interface_id)).strip("`")
            task_id = _normalize_value(_strip_inline_code(task_id)).strip("`")
            if not interface_id or _is_unknown_value(interface_id):
                continue
            registry[interface_id] = task_id
            cases[interface_id] = _split_ref_values(_pick_row_value(headers, row, "case_id_refs"))
        return registry, cases

    integration_registry, integration_cases = collect_registry(integration_headers, integration_rows)
    backend_registry, _backend_cases = collect_registry(backend_headers, backend_rows)
    frontend_registry, _frontend_cases = collect_registry(frontend_headers, frontend_rows)
    base_interfaces = set(integration_registry) or (set(backend_registry) | set(frontend_registry))
    total_interfaces = len(base_interfaces)

    interface_hit = 0
    task_hit = 0
    missing_registry: list[str] = []
    task_mismatch: list[str] = []
    for interface_id in sorted(base_interfaces):
        has_backend = interface_id in backend_registry
        has_frontend = interface_id in frontend_registry
        has_integration = interface_id in integration_registry
        if has_backend and has_frontend and has_integration:
            interface_hit += 1
        else:
            missing_registry.append(interface_id)
        task_ids = {
            value
            for value in [
                integration_registry.get(interface_id, ""),
                backend_registry.get(interface_id, ""),
                frontend_registry.get(interface_id, ""),
            ]
            if value and not _is_unknown_value(value)
        }
        if has_backend and has_frontend and has_integration and len(task_ids) == 1:
            task_hit += 1
        elif has_backend or has_frontend or has_integration:
            task_mismatch.append(interface_id)

    metrics["interface_registry_coverage"] = _coverage_text(interface_hit, total_interfaces)
    metrics["task_node_coverage"] = _coverage_text(task_hit, total_interfaces)

    if strict_interface:
        if total_interfaces == 0:
            issues.append("接口级模式已启用，但 `integration` 的接口级四链路矩阵中尚未冻结任何有效 interface_id")
        if missing_registry:
            preview = "、".join(missing_registry[:8])
            suffix = "…" if len(missing_registry) > 8 else ""
            issues.append(f"接口级任务矩阵覆盖不完整：以下 interface_id 未同时出现在 backend/frontend/integration 三份矩阵中：{preview}{suffix}")
        if task_mismatch:
            preview = "、".join(task_mismatch[:8])
            suffix = "…" if len(task_mismatch) > 8 else ""
            issues.append(f"接口级任务主键未对齐：以下 interface_id 的 task_id 在 backend/frontend/integration 间不一致：{preview}{suffix}")

    request_headers, request_rows = parse_rows(BACKEND_API_SPEC_REL, BACKEND_REQUEST_FIELD_FREEZE_HEADING)
    response_headers, response_rows = parse_rows(BACKEND_API_SPEC_REL, BACKEND_RESPONSE_FIELD_FREEZE_HEADING)
    frontend_field_headers, frontend_field_rows = parse_rows(FRONTEND_IMPL_REL, FRONTEND_FIELD_FREEZE_HEADING)
    parallel_headers, parallel_rows = parse_rows(INTEGRATION_CONTRACT_REL, INTEGRATION_PARALLEL_READY_HEADING)

    def collect_interface_ids(headers: list[str], rows: list[dict[str, str]]) -> set[str]:
        ids: set[str] = set()
        for row in rows:
            interface_id = _pick_row_value(headers, row, "interface_id")
            interface_id = _normalize_value(_strip_inline_code(interface_id)).strip("`")
            if not interface_id or _is_unknown_value(interface_id):
                continue
            ids.add(interface_id)
        return ids

    request_interface_ids = collect_interface_ids(request_headers, request_rows)
    response_interface_ids = collect_interface_ids(response_headers, response_rows)
    frontend_field_interface_ids = collect_interface_ids(frontend_field_headers, frontend_field_rows)
    field_hit = sum(
        1
        for interface_id in base_interfaces
        if interface_id in request_interface_ids
        and interface_id in response_interface_ids
        and interface_id in frontend_field_interface_ids
    )
    metrics["field_registry_coverage"] = _coverage_text(field_hit, total_interfaces)

    if strict_field:
        if not _contains_heading(track_contents.get(BACKEND_API_SPEC_REL, ""), BACKEND_REQUEST_FIELD_FREEZE_HEADING):
            issues.append(f"{BACKEND_API_SPEC_REL} 缺少“{BACKEND_REQUEST_FIELD_FREEZE_HEADING.replace('## ', '')}”章节")
        if not _contains_heading(track_contents.get(BACKEND_API_SPEC_REL, ""), BACKEND_RESPONSE_FIELD_FREEZE_HEADING):
            issues.append(f"{BACKEND_API_SPEC_REL} 缺少“{BACKEND_RESPONSE_FIELD_FREEZE_HEADING.replace('## ', '')}”章节")
        if not _contains_heading(track_contents.get(FRONTEND_IMPL_REL, ""), FRONTEND_FIELD_FREEZE_HEADING):
            issues.append(f"{FRONTEND_IMPL_REL} 缺少“{FRONTEND_FIELD_FREEZE_HEADING.replace('## ', '')}”章节")
        if not _contains_heading(track_contents.get(INTEGRATION_CONTRACT_REL, ""), INTEGRATION_FIELD_DIFF_HEADING):
            issues.append(f"{INTEGRATION_CONTRACT_REL} 缺少“{INTEGRATION_FIELD_DIFF_HEADING.replace('## ', '')}”章节")
        if field_hit < total_interfaces:
            missing_field_ids = [
                interface_id
                for interface_id in sorted(base_interfaces)
                if interface_id not in request_interface_ids
                or interface_id not in response_interface_ids
                or interface_id not in frontend_field_interface_ids
            ]
            preview = "、".join(missing_field_ids[:8])
            suffix = "…" if len(missing_field_ids) > 8 else ""
            issues.append(f"字段冻结覆盖不完整：以下 interface_id 尚未同时完成请求/响应/前端字段冻结：{preview}{suffix}")

    parallel_ok = bool(parallel_rows)
    metrics["parallel_ready_coverage"] = _coverage_text(1 if parallel_ok else 0, 1)
    if parallel_ready == "TRUE":
        if not _contains_heading(track_contents.get(INTEGRATION_CONTRACT_REL, ""), INTEGRATION_PARALLEL_READY_HEADING):
            issues.append(f"{INTEGRATION_CONTRACT_REL} 缺少“{INTEGRATION_PARALLEL_READY_HEADING.replace('## ', '')}”章节")
        if granularity_level not in {"L2", "L3"}:
            issues.append("`@parallel_ready=TRUE` 前必须至少达到 `@granularity_level=L2`")
        if interface_hit < total_interfaces or task_hit < total_interfaces or field_hit < total_interfaces:
            issues.append("`@parallel_ready=TRUE` 但接口注册 / task_id 对齐 / 字段冻结覆盖尚未全部完成")
        parallel_values: dict[str, str] = {}
        for row in parallel_rows:
            item = _normalize_value(_strip_inline_code(_pick_row_value(parallel_headers, row, "item")))
            value = _normalize_value(_strip_inline_code(_pick_row_value(parallel_headers, row, "value")))
            if item:
                parallel_values[item] = value
        if _normalize_enum(parallel_values.get("parallel_ready", "")) != "TRUE":
            issues.append("并行开发就绪判定表中的 `parallel_ready` 尚未回填为 `TRUE`")

    return metrics, issues


def _validate_cross_track_references(track_contents: dict[str, str]) -> list[str]:
    issues: list[str] = []

    prd_content = track_contents.get(PRODUCT_PRD_REL, "")
    if prd_content:
        if not _contains_track_reference(
            prd_content,
            PRODUCT_BUSINESS_FLOW_REL,
            "product/business-flow.mmd",
            "business-flow.mmd",
        ):
            issues.append("tracks/product/prd.md 必须显式引用业务流程图 `tracks/product/business-flow.mmd`")
        if not _contains_track_reference(
            prd_content,
            UX_INTERACTION_FLOW_REL,
            "ux/interaction-flow.mmd",
            "interaction-flow.mmd",
        ):
            issues.append("tracks/product/prd.md 必须显式引用前端交互流程 `tracks/ux/interaction-flow.mmd`")

    integration_content = track_contents.get(INTEGRATION_CONTRACT_REL, "")
    if integration_content:
        if not _contains_track_reference(
            integration_content,
            FRONTEND_IMPL_REL,
            "frontend/implementation-and-interaction.md",
            "implementation-and-interaction.md",
        ):
            issues.append("tracks/integration/fe-be-contract.md 必须显式引用前端实现与交互文档 `tracks/frontend/implementation-and-interaction.md`")
        if not _contains_track_reference(
            integration_content,
            BACKEND_API_SPEC_REL,
            "backend/api-spec.md",
            "api-spec.md",
        ):
            issues.append("tracks/integration/fe-be-contract.md 必须显式引用后端接口文档 `tracks/backend/api-spec.md`")

    test_procedure_content = track_contents.get(TEST_PROCEDURE_REL, "")
    if test_procedure_content:
        if not _contains_track_reference(
            test_procedure_content,
            TEST_CASES_REL,
            "test/test-cases.md",
            "test-cases.md",
        ):
            issues.append("tracks/test/test-procedure.md 必须显式引用测试用例文档 `tracks/test/test-cases.md`")
        if not _contains_track_reference(
            test_procedure_content,
            ACCEPTANCE_RELEASE_GATE_REL,
            "acceptance/release-gate.md",
            "release-gate.md",
        ):
            issues.append("tracks/test/test-procedure.md 必须显式引用 Release Gate 与主代理收口门禁 `tracks/acceptance/release-gate.md`")

    return issues


def _validate_user_input_contract_tracks(track_contents: dict[str, str]) -> list[str]:
    issues: list[str] = []

    frontend_content = track_contents.get(FRONTEND_IMPL_REL, "")
    if frontend_content and not _contains_heading(frontend_content, FRONTEND_AUDIENCE_HEADING):
        issues.append(
            f"{FRONTEND_IMPL_REL} 必须包含 `{FRONTEND_AUDIENCE_HEADING}`，明确页面/入口是面向普通用户、技术人员还是混合场景"
        )
    if frontend_content and not _contains_heading(frontend_content, FRONTEND_INPUT_MATRIX_HEADING):
        issues.append(
            f"{FRONTEND_IMPL_REL} 必须包含 `{FRONTEND_INPUT_MATRIX_HEADING}`，明确终端用户字段如何录入、展示和提交"
        )
    if frontend_content and not _contains_heading(frontend_content, FRONTEND_VISIBLE_SURFACE_HEADING):
        issues.append(
            f"{FRONTEND_IMPL_REL} 必须包含 `{FRONTEND_VISIBLE_SURFACE_HEADING}`，冻结列表/详情/筛选/提示文案等可见面的展示字段与隐藏策略"
        )
    if frontend_content and not _contains_heading(frontend_content, FRONTEND_TECH_FIELD_HEADING):
        issues.append(
            f"{FRONTEND_IMPL_REL} 必须包含 `{FRONTEND_TECH_FIELD_HEADING}`，明确哪些技术字段只能隐藏提交、哪些仅技术角色可见"
        )

    backend_content = track_contents.get(BACKEND_API_SPEC_REL, "")
    if backend_content and not _contains_any_heading(backend_content, BACKEND_USER_SURFACE_HEADINGS):
        issues.append(
            f"{BACKEND_API_SPEC_REL} 必须包含 `{BACKEND_USER_SURFACE_HEADINGS[0]}`（兼容旧标题 `{BACKEND_USER_SURFACE_HEADINGS[1]}`），明确哪些字段用于输入、哪些字段用于展示、哪些字段仅作隐藏上下文"
        )

    integration_content = track_contents.get(INTEGRATION_CONTRACT_REL, "")
    if integration_content and not _contains_heading(integration_content, INTEGRATION_FORM_MAPPING_HEADING):
        issues.append(
            f"{INTEGRATION_CONTRACT_REL} 必须包含 `{INTEGRATION_FORM_MAPPING_HEADING}`，冻结展示字段 / 提交字段 / 隐藏上下文口径"
        )
    if integration_content and not _contains_heading(integration_content, INTEGRATION_DISPLAY_MAPPING_HEADING):
        issues.append(
            f"{INTEGRATION_CONTRACT_REL} 必须包含 `{INTEGRATION_DISPLAY_MAPPING_HEADING}`，冻结列表/详情/标签/导出等可见字段映射"
        )

    test_cases_content = track_contents.get(TEST_CASES_REL, "")
    if test_cases_content and not _contains_any_heading(test_cases_content, TEST_CASES_USER_SURFACE_HEADINGS):
        issues.append(
            f"{TEST_CASES_REL} 必须包含 `{TEST_CASES_USER_SURFACE_HEADINGS[0]}`（兼容旧标题 `{TEST_CASES_USER_SURFACE_HEADINGS[1]}`），覆盖“禁止裸技术字段输入/筛选/展示 / 禁止直出 null”类用例"
        )

    release_gate_content = track_contents.get(ACCEPTANCE_RELEASE_GATE_REL, "")
    if release_gate_content and not _contains_any_heading(release_gate_content, RELEASE_GATE_USER_SURFACE_HEADINGS):
        issues.append(
            f"{ACCEPTANCE_RELEASE_GATE_REL} 必须包含 `{RELEASE_GATE_USER_SURFACE_HEADINGS[0]}`（兼容旧标题 `{RELEASE_GATE_USER_SURFACE_HEADINGS[1]}`），把终端用户可见面契约纳入放行门禁"
        )

    if issues:
        issues.append(USER_INPUT_CONTRACT_HINT)
    return issues


def _validate_close_loop_tracks(track_contents: dict[str, str]) -> list[str]:
    issues: list[str] = []

    prd_content = track_contents.get(PRODUCT_PRD_REL, "")
    if prd_content and not _contains_heading(prd_content, PRD_PREMORTEM_HEADING):
        issues.append(f"{PRODUCT_PRD_REL} 必须包含 `{PRD_PREMORTEM_HEADING}`，先冻结失败场景、触发信号、预防动作与责任人")
    if prd_content and not _contains_heading(prd_content, PRD_FIVE_FIELD_CARD_HEADING):
        issues.append(f"{PRODUCT_PRD_REL} 必须包含 `{PRD_FIVE_FIELD_CARD_HEADING}`，先定义功能点五字段目标卡")

    integration_content = track_contents.get(INTEGRATION_CONTRACT_REL, "")
    if integration_content and not _contains_heading(integration_content, INTEGRATION_FIVE_FIELD_CARD_HEADING):
        issues.append(f"{INTEGRATION_CONTRACT_REL} 必须包含 `{INTEGRATION_FIVE_FIELD_CARD_HEADING}`，作为功能点五字段 SSOT")
    if integration_content and not _contains_heading(integration_content, INTEGRATION_TRACEABILITY_HEADING):
        issues.append(f"{INTEGRATION_CONTRACT_REL} 必须包含 `{INTEGRATION_TRACEABILITY_HEADING}`，作为 traceId 回链矩阵")
    if integration_content and not _contains_all_keywords(integration_content, FUNCTION_POINT_FIVE_FIELD_KEYWORDS):
        issues.append(f"{INTEGRATION_CONTRACT_REL} 必须显式包含五字段关键词：{' / '.join(FUNCTION_POINT_FIVE_FIELD_KEYWORDS)}")

    frontend_content = track_contents.get(FRONTEND_IMPL_REL, "")
    if frontend_content and not _contains_heading(frontend_content, FRONTEND_FIVE_FIELD_ALIGNMENT_HEADING):
        issues.append(f"{FRONTEND_IMPL_REL} 必须包含 `{FRONTEND_FIVE_FIELD_ALIGNMENT_HEADING}`，避免前端口径漂移")

    backend_content = track_contents.get(BACKEND_API_SPEC_REL, "")
    if backend_content and not _contains_heading(backend_content, BACKEND_FIVE_FIELD_ALIGNMENT_HEADING):
        issues.append(f"{BACKEND_API_SPEC_REL} 必须包含 `{BACKEND_FIVE_FIELD_ALIGNMENT_HEADING}`，避免后端口径漂移")

    test_cases_content = track_contents.get(TEST_CASES_REL, "")
    if test_cases_content and not _contains_heading(test_cases_content, TEST_CASES_FIVE_FIELD_HEADING):
        issues.append(f"{TEST_CASES_REL} 必须包含 `{TEST_CASES_FIVE_FIELD_HEADING}`，校验功能点五字段与 traceId")
    if test_cases_content and not _contains_heading(test_cases_content, TEST_CASES_UAT_HEADING):
        issues.append(f"{TEST_CASES_REL} 必须包含 `{TEST_CASES_UAT_HEADING}`，明确跨角色业务签收用例")

    test_procedure_content = track_contents.get(TEST_PROCEDURE_REL, "")
    if test_procedure_content and not _contains_heading(test_procedure_content, TEST_PROCEDURE_UAT_HEADING):
        issues.append(f"{TEST_PROCEDURE_REL} 必须包含 `{TEST_PROCEDURE_UAT_HEADING}`，明确逐角色执行顺序")
    if test_procedure_content and not _contains_heading(test_procedure_content, TEST_PROCEDURE_POSTMORTEM_HEADING):
        issues.append(f"{TEST_PROCEDURE_REL} 必须包含 `{TEST_PROCEDURE_POSTMORTEM_HEADING}`，明确事故阈值与回流机制")

    release_gate_content = track_contents.get(ACCEPTANCE_RELEASE_GATE_REL, "")
    for section_title in RELEASE_GATE_SEQUENCE_TITLES:
        heading = f"## {section_title}"
        if release_gate_content and not _contains_heading(release_gate_content, heading):
            issues.append(f"{ACCEPTANCE_RELEASE_GATE_REL} 必须包含 `{heading}`，保证固定顺序门禁完整")

    return issues


def _validate_prototype_track(
    *,
    package_path: Path,
    content: str,
    require_finalized: bool,
) -> tuple[list[str], list[str], bool]:
    issues: list[str] = []
    warnings: list[str] = []
    executable = True
    meta = _extract_metadata(
        content,
        {
            "prototype_intent",
            "prototype_delivery",
            "prototype_framework_sync",
            "prototype_framework_name",
            "prototype_workspace_dir",
            "prototype_output_dir",
        },
    )

    intent_raw = meta.get("prototype_intent", "")
    delivery_raw = meta.get("prototype_delivery", "")
    framework_sync_raw = meta.get("prototype_framework_sync", "")
    framework_name = _strip_inline_code(meta.get("prototype_framework_name", ""))
    workspace_raw = meta.get("prototype_workspace_dir", "")
    output_raw = meta.get("prototype_output_dir", "")

    intent = _normalize_enum(intent_raw)
    delivery = _normalize_enum(delivery_raw)
    framework_sync = _normalize_enum(framework_sync_raw)

    if intent not in PROTOTYPE_INTENT_ALLOWED or intent == "UNKNOWN":
        issues.append(
            f"tracks/ui/prototype-delivery.md 必须先明确是否需要高保真原型；{PROTOTYPE_DECISION_HINT}"
        )
        executable = False
        return issues, warnings, executable

    if intent == "NOT_REQUIRED":
        if require_finalized:
            markers = _has_track_placeholders(content)
            for marker in markers:
                issues.append(
                    f"tracks/ui/prototype-delivery.md 存在未收口标记: {marker}（{PROTOTYPE_DECISION_HINT}）"
                )
                executable = False
        return issues, warnings, executable

    if delivery not in {"HTML", "VUE", "REACT"}:
        issues.append(
            f"tracks/ui/prototype-delivery.md 在需要原型时必须明确交付物类型：HTML / VUE / REACT（{PROTOTYPE_RELEASE_HINT}）"
        )
        executable = False

    workspace_path = _resolve_declared_track_path(package_path, workspace_raw)
    output_path = _resolve_declared_track_path(package_path, output_raw)
    output_base_path = _resolve_declared_track_base_path(package_path, output_raw)
    if workspace_path is None:
        issues.append(f"tracks/ui/prototype-delivery.md 缺少原型源码工程目录（{PROTOTYPE_RELEASE_HINT}）")
        executable = False
    elif not workspace_path.exists():
        issues.append(f"原型源码工程目录不存在: {workspace_raw}（{PROTOTYPE_RELEASE_HINT}）")
        executable = False

    if output_base_path is None:
        issues.append(f"tracks/ui/prototype-delivery.md 缺少原型交付物导出目录（{PROTOTYPE_RELEASE_HINT}）")
        executable = False
    elif not output_base_path.exists():
        issues.append(f"原型交付物导出目录不存在: {output_raw}（{PROTOTYPE_RELEASE_HINT}）")
        executable = False

    if delivery in {"VUE", "REACT"}:
        if framework_sync not in {"SYNC_WITH_PROJECT", "STANDALONE"}:
            issues.append(f"Vue/React 原型必须明确是否与当前项目框架同步（{PROTOTYPE_RELEASE_HINT}）")
            executable = False
        if not framework_name or framework_name in {"N/A", "[待补充]"}:
            issues.append(f"Vue/React 原型必须明确当前项目框架或独立原型框架信息（{PROTOTYPE_RELEASE_HINT}）")
            executable = False
    elif framework_sync not in PROTOTYPE_FRAMEWORK_SYNC_ALLOWED:
        issues.append(f"原型框架同步策略取值不合法（{PROTOTYPE_RELEASE_HINT}）")
        executable = False

    if require_finalized:
        markers = _has_track_placeholders(content)
        for marker in markers:
            issues.append(
                f"tracks/ui/prototype-delivery.md 存在未收口标记: {marker}（{PROTOTYPE_DECISION_HINT}）"
            )
            executable = False

    if workspace_path is not None and workspace_path.exists():
        if delivery == "HTML" and not (workspace_path / "index.html").exists():
            issues.append(f"HTML 原型工程缺少 index.html（{PROTOTYPE_RELEASE_HINT}）")
            executable = False
        if delivery == "VUE":
            required_groups = (("index.html",), ("src/App.vue",), ("src/main.ts", "src/main.js"))
            for rel_group in required_groups:
                if not any((workspace_path / rel).exists() for rel in rel_group):
                    issues.append(f"Vue 原型工程缺少 {' 或 '.join(rel_group)}（{PROTOTYPE_RELEASE_HINT}）")
                    executable = False
        if delivery == "REACT":
            for rel in ("index.html", "src/main.tsx", "src/App.tsx"):
                if not (workspace_path / rel).exists():
                    issues.append(f"React 原型工程缺少 {rel}（{PROTOTYPE_RELEASE_HINT}）")
                    executable = False

    return issues, warnings, executable


def _detect_pkg_type(*contents: str) -> str:
    for content in contents:
        if re.search(r"^>\s*\*\*@pkg_type:\*\*\s*overview\b", content, re.MULTILINE):
            return "overview"
        if re.search(r"^>\s*\*\*@pkg_type:\*\*\s*implementation\b", content, re.MULTILINE):
            return "implementation"
    return "implementation"


def parse_tasks(task_content: str) -> dict:
    tasks = {
        "total": 0,
        "by_status": {"pending": 0, "completed": 0, "failed": 0, "skipped": 0, "uncertain": 0},
        "items": [],
    }

    task_pattern = re.compile(r"^[-*]\s*\[([ √X?-])\]\s*(.*)$", re.MULTILINE)
    for match in task_pattern.finditer(task_content):
        status_char = match.group(1)
        description = match.group(2).strip()
        status_key = f"[{status_char}]"
        status = TASK_STATUS.get(status_key, "pending")

        tasks["items"].append({"status": status, "description": description[:120]})
        tasks["total"] += 1
        tasks["by_status"][status] += 1

    return tasks


def _detect_invalid_task_checkboxes(task_content: str) -> list[str]:
    """
    检测 task.md 中的非标准 checkbox。

    只允许: [ ] / [√] / [X] / [-] / [?]
    """
    invalid: list[str] = []
    task_pattern = re.compile(r"^[-*]\s*\[([^\]])\]\s*(.*)$", re.MULTILINE)
    for match in task_pattern.finditer(task_content or ""):
        status_char = match.group(1)
        description = (match.group(2) or "").strip()
        if status_char in ALLOWED_TASK_STATUS_CHARS:
            continue
        snippet = f"[{status_char}] {description}".strip()
        invalid.append(snippet[:120])
    return invalid


def _collect_markers(content: str, markers: list[str]) -> list[str]:
    found: list[str] = []
    for m in markers:
        if m and m in (content or ""):
            found.append(m)
    return found


def _locate_helloagents_root(package_path: Path) -> Path | None:
    for candidate in (package_path, *package_path.parents):
        if candidate.name == "helloagents":
            return candidate
        if (candidate / "wiki").is_dir() and (
            (candidate / "plan_v2").is_dir()
            or (candidate / "plan").is_dir()
            or (candidate / "CHANGELOG.md").exists()
        ):
            return candidate
    return None


def _contains_package_trace(content: str, package_name: str) -> bool:
    normalized = (content or "").replace("\\", "/").lower()
    if not normalized or not package_name:
        return False
    package_name = package_name.lower()
    return any(
        marker in normalized
        for marker in (
            package_name,
            f"plan_v2/{package_name}",
            f"helloagents/plan_v2/{package_name}",
            f"plan/{package_name}",
            f"helloagents/plan/{package_name}",
        )
    )


def _validate_release_gate_kb_sync(release_gate_content: str, package_path: Path) -> list[str]:
    if not (release_gate_content or "").strip():
        return []

    sections = _parse_checklist_sections_with_status(release_gate_content, ["接口与知识库门禁"])
    items = sections.get(_normalize_value("接口与知识库门禁"), [])
    if not items:
        return []

    sync_checked = any(
        status_char == "√" and "helloagents/wiki/api.md" in item_text and "helloagents/CHANGELOG.md" in item_text
        for status_char, item_text in items
    )
    if not sync_checked:
        return []

    helloagents_root = _locate_helloagents_root(package_path)
    if helloagents_root is None:
        return ["已勾选“接口变更已同步到 `helloagents/wiki/api.md` 与 `helloagents/CHANGELOG.md`”，但无法定位 helloagents 根目录进行校验"]

    issues: list[str] = []
    file_contents: dict[str, str] = {}
    for path_obj, label in (
        (helloagents_root / "wiki/api.md", "helloagents/wiki/api.md"),
        (helloagents_root / "CHANGELOG.md", "helloagents/CHANGELOG.md"),
    ):
        if not path_obj.exists():
            issues.append(f"已勾选知识库同步门禁，但缺少 `{label}`")
            continue
        try:
            content = path_obj.read_text(encoding="utf-8")
        except Exception as exc:
            issues.append(f"已勾选知识库同步门禁，但读取 `{label}` 失败: {exc}")
            continue
        if not content.strip():
            issues.append(f"已勾选知识库同步门禁，但 `{label}` 为空")
            continue
        file_contents[label] = content

    if issues:
        return issues

    package_name = package_path.name
    if not any(_contains_package_trace(content, package_name) for content in file_contents.values()):
        issues.append(
            f"已勾选知识库同步门禁，但 `helloagents/wiki/api.md` / `helloagents/CHANGELOG.md` 未发现当前方案包 `{package_name}` 的回链或标识，疑似仅勾选未同步"
        )
    return issues


def _has_release_gate_kb_trace_marker(release_gate_content: str) -> bool:
    content = release_gate_content or ""
    if "## 接口与知识库门禁" not in content:
        return False
    if all(marker in content for marker in RELEASE_GATE_KB_SYNC_MARKERS):
        return True
    return RELEASE_GATE_KB_TRACE_LEGACY_MARKER in content


def _final_gate_issues(
    why_content: str,
    how_content: str,
    task_content: str,
    tasks: dict,
    release_gate_content: str,
    *,
    manifest_meta: dict[str, str] | None = None,
    package_path: Path | None = None,
) -> list[str]:
    issues: list[str] = []
    is_v2 = package_path is not None
    why_label = "outputs/why.md" if is_v2 else "why.md"
    how_label = "outputs/how.md" if is_v2 else "how.md"
    task_label = "outputs/task.md" if is_v2 else "task.md"
    manifest_meta = manifest_meta or {}

    # 口径锚点章节（用于强制“口径对齐”）
    why_text = why_content or ""
    how_text = how_content or ""
    if "真相源与口径锚点" not in why_text and "口径与证据" not in why_text:
        issues.append(f"{why_label} 缺少“真相源与口径锚点/口径与证据”章节（最终执行前必须补齐）")
    if "口径与证据" not in how_text and "链接索引" not in how_text:
        issues.append(f"{how_label} 缺少“口径与证据/链接索引”章节（最终执行前必须补齐）")

    # 必须显式定稿确认：v2 需同时校验 manifest.md 与 outputs/why.md；v1 仅校验 why.md
    final_meta = _extract_metadata(why_content or "", {"final_confirm"})
    raw_final = (final_meta.get("final_confirm") or "").strip()
    final_code = _normalize_enum(raw_final)
    if final_code != "YES":
        issues.append(f"{why_label} 缺少元信息 @final_confirm=YES（已收口定稿，仅按此口径执行）")
    elif not _has_enum_desc(raw_final):
        issues.append(f"{why_label} 元信息 @final_confirm 缺少中文说明（请写成 YES（已收口定稿，仅按此口径执行））")

    if is_v2:
        manifest_final_raw = (manifest_meta.get("final_confirm") or "").strip()
        manifest_final_code = _normalize_enum(manifest_final_raw)
        if not manifest_final_raw:
            issues.append("manifest.md 缺少元信息 @final_confirm=YES（已收口定稿，仅按此口径执行）")
        elif manifest_final_code != "YES":
            issues.append("manifest.md 元信息 @final_confirm 必须为 YES（已收口定稿，仅按此口径执行）")
        elif not _has_enum_desc(manifest_final_raw):
            issues.append("manifest.md 元信息 @final_confirm 缺少中文说明（请写成 YES（已收口定稿，仅按此口径执行））")
        if manifest_final_raw and manifest_final_code and manifest_final_code != final_code:
            issues.append(f"manifest.md 与 {why_label} 的 @final_confirm 不一致（v2 必须同步）")

    # 不允许存在待确认项
    if "[?]" in (why_content or ""):
        issues.append(f"{why_label} 存在待确认标记 [?]（执行前必须清零）")
    if "[?]" in (how_content or ""):
        issues.append(f"{how_label} 存在待确认标记 [?]（执行前必须清零）")
    if "[?]" in (task_content or ""):
        issues.append(f"{task_label} 存在待确认标记 [?]（执行前必须清零）")

    uncertain_count = 0
    if tasks:
        uncertain_count = int(tasks.get("by_status", {}).get("uncertain", 0) or 0)
    if uncertain_count > 0:
        issues.append(f"{task_label} 存在 {uncertain_count} 个待确认任务（[?]）")

    # 不允许存在“可选/多选/占位符/多方案未收口”标记
    for label, content in ((why_label, why_content), (how_label, how_content), (task_label, task_content)):
        if re.search(r"^\s*可选\s*$", content or "", re.MULTILINE):
            issues.append(f"{label} 存在未收口标记: 可选（单独行）")

        markers = _collect_markers(content or "", FINAL_OPTION_MARKERS + FINAL_PLACEHOLDER_MARKERS)
        for m in markers:
            issues.append(f"{label} 存在未收口标记: {m}")

        if re.search(r"[（(][^）)]*可选[^）)]*[）)]", content or ""):
            issues.append(f"{label} 存在“（...可选...）”可选标记（执行前必须收口删除/改写）")
        if re.search(r"[（(][^）)]*多选[^）)]*[）)]", content or ""):
            issues.append(f"{label} 存在“（...多选...）”多选标记（执行前必须收口删除/改写）")

    if ANGLE_OPTION_RE.search(task_content or ""):
        issues.append(f"{task_label} 存在未收口的多选占位符（形如 <A|B|C>），执行前必须替换为唯一值")

    issues.extend(_release_gate_final_issues(release_gate_content, manifest_meta=manifest_meta))
    if is_v2 and package_path is not None:
        issues.extend(_validate_release_gate_kb_sync(release_gate_content, package_path))
    return issues


def _build_final_gate(
    *,
    executable: bool,
    pkg_type: str,
    why_content: str,
    how_content: str,
    task_content: str,
    tasks: dict,
    release_gate_content: str,
    manifest_meta: dict[str, str] | None = None,
    package_path: Path | None = None,
) -> dict:
    if pkg_type == "overview":
        return {"passed": False, "score": 0, "issues": ["overview 方案包不可执行（仅用于共识沉淀）"]}

    issues = _final_gate_issues(
        why_content,
        how_content,
        task_content,
        tasks,
        release_gate_content,
        manifest_meta=manifest_meta,
        package_path=package_path,
    )

    score = 10
    # 基础可执行性未达标时，执行评分上限强制降档，避免误判为“可直接执行”
    if not executable:
        score = min(score, 6)

    score = max(0, score - min(len(issues), 10))
    passed = executable and score == 10 and len(issues) == 0
    return {"passed": passed, "score": score, "issues": issues}


def _template_required_sections(template_path: str) -> tuple[list[str], bool]:
    loader = get_template_loader()
    if not loader.exists(template_path):
        return [], True
    return loader.get_required_sections(template_path), False


def _check_required_sections(content: str, template_path: str, label: str) -> tuple[list[str], list[str]]:
    """
    返回 (issues, warnings)。

    章节缺失通常不应阻断（用户可能有意删减），因此默认记为 warnings。
    """
    warnings: list[str] = []
    issues: list[str] = []

    sections, template_missing = _template_required_sections(template_path)
    if template_missing:
        warnings.append(f"模板缺失: {template_path}（已跳过{label}章节提示校验）")
        return issues, warnings

    for section in sections:
        # section 为“核心章节名”（已去除编号与可选标记）
        if section and section not in content:
            warnings.append(f"{label} 缺少章节标题提示: {section}")

    return issues, warnings


def _collect_document_link_matrix_trigger_reasons(package_path: Path, track_contents: dict[str, str]) -> list[str]:
    reasons: list[str] = []
    known_tracks = {
        rel.replace("\\", "/")
        for rel in [*V2_FROZEN_TRACKS_HARD, *V2_FROZEN_TRACKS_OPTIONAL, *V2_CONDITIONAL_TRACKS]
    }

    tracks_dir = package_path / V2_DIR_TRACKS
    extra_track_files: list[str] = []
    if tracks_dir.is_dir():
        for path_obj in sorted(tracks_dir.rglob("*")):
            if not path_obj.is_file():
                continue
            rel = path_obj.relative_to(package_path).as_posix()
            if rel == "tracks/implementation/document-link-matrix.md":
                continue
            if path_obj.name.startswith('.'):
                continue
            if rel not in known_tracks:
                extra_track_files.append(rel)
    if extra_track_files:
        preview = "、".join(extra_track_files[:5])
        if len(extra_track_files) > 5:
            preview += " 等"
        reasons.append(f"新增 Track 真相源: {preview}")

    start_here_path = package_path / "tracks/implementation/start-here.md"
    if start_here_path.exists():
        reasons.append("新增执行入口文档: tracks/implementation/start-here.md")

    entry_hits: list[str] = []
    for label, matches in (
        ("runbook.md", sorted(package_path.rglob("runbook.md"))),
        ("00-manifest.md", sorted(package_path.rglob("00-manifest.md"))),
        ("SQL 入口", sorted(package_path.rglob("*.sql"))),
    ):
        rel_matches = [path_obj.relative_to(package_path).as_posix() for path_obj in matches]
        if rel_matches:
            preview = "、".join(rel_matches[:3])
            if len(rel_matches) > 3:
                preview += " 等"
            entry_hits.append(f"{label}: {preview}")

    db_hits: list[str] = []
    for path_obj in sorted(package_path.rglob("*")):
        if not path_obj.is_file():
            continue
        rel = path_obj.relative_to(package_path)
        rel_parts = [part.lower() for part in rel.parts]
        if "db" in rel_parts:
            db_hits.append(rel.as_posix())
    if db_hits:
        preview = "、".join(db_hits[:3])
        if len(db_hits) > 3:
            preview += " 等"
        entry_hits.append(f"DB 实物入口: {preview}")

    if entry_hits:
        reasons.append("引入 DB/SQL/运行入口真相源: " + "；".join(entry_hits[:4]))

    track_signal_hits: list[str] = []
    for rel, content in track_contents.items():
        normalized = (content or "").replace("\\", "/").lower()
        if not normalized:
            continue
        for needle, label in (
            ("runbook.md", "runbook.md"),
            ("00-manifest.md", "00-manifest.md"),
            (".sql", "SQL"),
            ("securitysystem/db/", "SecuritySystem/db/"),
            ("db/", "db/"),
        ):
            if needle in normalized:
                track_signal_hits.append(f"{rel} -> {label}")
    if track_signal_hits:
        preview = "、".join(track_signal_hits[:5])
        if len(track_signal_hits) > 5:
            preview += " 等"
        reasons.append(f"tracks 文本已引用额外真相源入口: {preview}")

    signal_layers = sum(
        1
        for flag in (
            bool(extra_track_files),
            start_here_path.exists(),
            bool(entry_hits),
            bool(track_signal_hits),
        )
        if flag
    )
    if signal_layers >= 2:
        reasons.append("存在两层及以上新增真相源/入口，需要明确依赖传播与影响面")

    deduped: list[str] = []
    seen: set[str] = set()
    for reason in reasons:
        if reason in seen:
            continue
        seen.add(reason)
        deduped.append(reason)
    return deduped


def _validate_v2_conditional_track_backlinks(
    package_path: Path,
    how_content: str,
    *,
    track_contents: dict[str, str],
    write_packets_content: str,
) -> tuple[list[str], list[str]]:
    issues: list[str] = []
    warnings: list[str] = []

    trigger_reasons = _collect_document_link_matrix_trigger_reasons(package_path, track_contents)
    matrix_rel = "tracks/implementation/document-link-matrix.md"
    matrix_path = package_path / matrix_rel
    if trigger_reasons and not matrix_path.exists():
        issues.append(
            "命中 `document-link-matrix` 触发条件但缺少 tracks/implementation/document-link-matrix.md："
            + "；".join(trigger_reasons)
        )
        return issues, warnings

    if matrix_path.exists():
        if not _contains_track_reference(how_content, matrix_rel):
            issues.append(f"outputs/how.md 缺少条件增强轨显式回链: {matrix_rel}")
        if not _contains_track_reference(write_packets_content, matrix_rel):
            issues.append(f"tracks/implementation/write-packets.md 缺少条件增强轨显式回链: {matrix_rel}")

    return issues, warnings


def _is_v2_package_layout(package_path: Path) -> bool:
    """
    检测是否为 v2 方案包布局（manifest + tracks + outputs）。

    说明：为了兼容“用户直接传入目录路径”的用法，这里采用轻量启发式：
    - 只要目录下存在 manifest.md 或 tracks/ 或 outputs/ 任一，即视为 v2。
    """
    return (
        (package_path / V2_MANIFEST).exists()
        or (package_path / V2_DIR_TRACKS).is_dir()
        or (package_path / V2_DIR_OUTPUTS).is_dir()
    )


def _is_fenced_code_block_delimiter(raw_line: str) -> bool:
    stripped = (raw_line or "").lstrip()
    return stripped.startswith("```") or stripped.startswith("~~~")


def _parse_v2_task_headers(task_content: str) -> dict:
    """
    v2 的 outputs/task.md 以 `### <id> <title>` 为任务节点；若节点下存在 checkbox，
    则以该节点下首个 checkbox 的状态作为当前节点状态，否则默认 pending。
    """
    tasks = {
        "total": 0,
        "by_status": {"pending": 0, "completed": 0, "failed": 0, "skipped": 0, "uncertain": 0},
        "items": [],
    }

    status_map = {"√": "completed", "X": "failed", "-": "skipped", "?": "uncertain", " ": "pending"}
    current = None
    in_fenced_code_block = False

    def flush() -> None:
        nonlocal current
        if not current:
            return
        tasks["items"].append({"status": current["status"], "description": current["description"][:120]})
        tasks["total"] += 1
        tasks["by_status"][current["status"]] += 1
        current = None

    for raw_line in (task_content or "").splitlines():
        if _is_fenced_code_block_delimiter(raw_line):
            in_fenced_code_block = not in_fenced_code_block
            continue
        if in_fenced_code_block:
            continue

        header_match = re.match(r"^###\s+(?P<id>[0-9]+(?:\.[0-9]+)*)\s+(?P<title>.+?)\s*$", raw_line)
        if header_match:
            flush()
            task_id = (header_match.group("id") or "").strip()
            title = (header_match.group("title") or "").strip()
            current = {"status": "pending", "description": f"{task_id} {title}".strip()}
            continue
        if not current:
            continue
        item_match = re.match(r"^-\s+\[([ √X\-?])\]\s+(.+?)\s*$", raw_line)
        if item_match:
            current["status"] = status_map.get(item_match.group(1), "pending")

    flush()
    return tasks


def _parse_v2_task_nodes(task_content: str) -> dict[str, dict[str, object]]:
    nodes: dict[str, dict[str, object]] = {}
    current_id = ""
    current_title = ""
    current_refs: list[str] = []
    in_refs = False

    def flush() -> None:
        nonlocal current_id, current_title, current_refs
        if current_id:
            nodes[current_id] = {
                "title": current_title,
                "refs": list(current_refs),
            }

    for raw_line in (task_content or "").splitlines():
        header_match = re.match(r"^###\s+([0-9]+(?:\.[0-9]+)*)\s+(.+?)\s*$", raw_line)
        if header_match:
            flush()
            current_id = (header_match.group(1) or "").strip()
            current_title = (header_match.group(2) or "").strip()
            current_refs = []
            in_refs = False
            continue

        if not current_id:
            continue

        if raw_line.strip() == "Refs:":
            in_refs = True
            continue

        if in_refs:
            ref_match = re.match(r"^-\s+@track:\s+(.+?)\s*$", raw_line)
            if ref_match:
                current_refs.append((ref_match.group(1) or "").strip())
                continue
            if raw_line.strip():
                in_refs = False

    flush()
    return nodes


def _parse_checklist_sections_with_status(
    content: str,
    section_titles: list[str],
) -> dict[str, list[tuple[str, str]]]:
    sections = {_normalize_value(title): [] for title in section_titles}
    current_section = ""
    in_fenced_code_block = False

    for raw_line in (content or "").splitlines():
        if _is_fenced_code_block_delimiter(raw_line):
            in_fenced_code_block = not in_fenced_code_block
            continue
        if in_fenced_code_block:
            continue

        heading_match = re.match(r"^##\s+(.+?)\s*$", raw_line)
        if heading_match:
            current_section = _normalize_value(heading_match.group(1))
            continue

        if current_section not in sections:
            continue

        item_match = re.match(r"^-\s+\[([ √X\-?])\]\s+(.+?)\s*$", raw_line)
        if not item_match:
            continue

        status_char = item_match.group(1)
        item_text = _normalize_value(item_match.group(2))
        if item_text:
            sections[current_section].append((status_char, item_text))

    return sections


def _validate_structured_contract_sections(track_contents: dict[str, str], *, audience_scope: str) -> list[str]:
    if audience_scope == "TECHNICAL":
        return []

    issues: list[str] = []
    for rel, headings in STRUCTURED_CONTRACT_HEADINGS.items():
        content = track_contents.get(rel, "")
        if not (content or "").strip():
            continue
        for heading in headings:
            if not _contains_heading(content, heading):
                issues.append(f"{rel} 缺少“{heading.replace('## ', '')}”章节")

    release_gate_content = track_contents.get(ACCEPTANCE_RELEASE_GATE_REL, "")
    if (release_gate_content or "").strip():
        for keyword in RELEASE_GATE_STRUCTURED_KEYWORDS:
            if keyword not in release_gate_content:
                issues.append(f"{ACCEPTANCE_RELEASE_GATE_REL} 缺少与“{keyword}”对应的门禁条目")
        if not _has_release_gate_kb_trace_marker(release_gate_content):
            issues.append(f"{ACCEPTANCE_RELEASE_GATE_REL} 缺少与“接口与知识库校验留痕说明”对应的门禁条目")

    return issues


def _validate_review_packet_evidence(package_path: Path) -> list[str]:
    review_path = package_path / "evidence/stage-d/code-review.md"
    if not review_path.exists():
        return []

    try:
        content = review_path.read_text(encoding="utf-8")
    except Exception as exc:
        return [f"读取审查证据失败: evidence/stage-d/code-review.md ({exc})"]

    issues: list[str] = []
    if "review_packet" not in content and "审查包" not in content:
        issues.append("evidence/stage-d/code-review.md 缺少 review_packet / 审查包类型标识")
    for field_name, markers in REVIEW_PACKET_REQUIRED_MARKERS.items():
        if not any(marker in content for marker in markers):
            issues.append(f"evidence/stage-d/code-review.md 缺少结构化审查包头字段: {field_name}")
    return issues


def _validate_sensitive_credential_leaks(track_contents: dict[str, str]) -> list[str]:
    issues: list[str] = []
    for rel in SENSITIVE_CREDENTIAL_SCAN_RELS:
        content = track_contents.get(rel, "")
        if not (content or "").strip():
            continue
        for line_no, raw_line in enumerate(content.splitlines(), 1):
            line = raw_line.strip()
            if not line:
                continue
            if any(marker in line for marker in SENSITIVE_CREDENTIAL_SAFE_MARKERS):
                continue
            if WEAK_CREDENTIAL_VALUE_RE.search(line):
                issues.append(f"{rel}:{line_no} 疑似明文或占位凭据值泄露（如 123456/admin123），请改为 [SOURCE_ONLY] 或脱敏占位")
                continue
            if not SENSITIVE_CREDENTIAL_KEYWORDS_RE.search(line):
                continue
            if SENSITIVE_CREDENTIAL_ASSIGN_RE.search(line):
                issues.append(f"{rel}:{line_no} 疑似记录了可直接使用的敏感凭据值，请改为 [SOURCE_ONLY]、****** 或流程说明")
    return issues


def _release_gate_final_issues(
    release_gate_content: str,
    *,
    manifest_meta: dict[str, str] | None = None,
) -> list[str]:
    if not (release_gate_content or "").strip():
        return []

    manifest_meta = manifest_meta or {}
    audience_scope = _normalize_audience_scope(manifest_meta.get(AUDIENCE_SCOPE_KEY, ""))
    user_input_gate = _normalize_enum(manifest_meta.get(USER_INPUT_CONTRACT_GATE_KEY, "")) or "ENABLED"

    ordered_sections = list(RELEASE_GATE_SEQUENCE_TITLES[:4])
    user_surface_title = RELEASE_GATE_USER_SURFACE_HEADINGS[0].replace("## ", "")
    legacy_user_surface_title = RELEASE_GATE_USER_SURFACE_HEADINGS[1].replace("## ", "")
    if _contains_heading(release_gate_content, RELEASE_GATE_USER_SURFACE_HEADINGS[0]):
        ordered_sections.append(user_surface_title)
    elif _contains_heading(release_gate_content, RELEASE_GATE_USER_SURFACE_HEADINGS[1]):
        ordered_sections.append(legacy_user_surface_title)
    elif audience_scope in {"END_USER", "MIXED"} and user_input_gate != "DISABLED":
        ordered_sections.append(user_surface_title)

    ordered_sections.extend([RELEASE_GATE_SEQUENCE_TITLES[4], "接口与知识库门禁", "放行结论（必填）", RELEASE_GATE_SEQUENCE_TITLES[5]])
    sections = _parse_checklist_sections_with_status(release_gate_content, ordered_sections)
    issues: list[str] = []

    for section_title in ordered_sections:
        normalized_title = _normalize_value(section_title)
        items = sections.get(normalized_title, [])
        if not items:
            issues.append(f"tracks/acceptance/release-gate.md 缺少“{section_title}”门禁清单")
            continue
        for status_char, item_text in items:
            if status_char in {" ", "?", "X"}:
                issues.append(f"tracks/acceptance/release-gate.md 未闭环：{section_title} / {item_text} 仍为 [{status_char}]")

    release_items = [
        (status_char, item_text)
        for items in sections.values()
        for status_char, item_text in items
        if "放行结论" in item_text
    ]
    if not release_items:
        issues.append("tracks/acceptance/release-gate.md 缺少“放行结论”门禁项")
    elif not any(status_char == "√" for status_char, _ in release_items):
        issues.append("tracks/acceptance/release-gate.md 的“放行结论”门禁项尚未标记为 [√]")

    return issues


def _parse_write_packet_task_index_rows(
    write_packets_content: str,
    *,
    allow_empty_without_table: bool = False,
) -> tuple[list[dict[str, str]], list[str]]:
    issues: list[str] = []
    rows: list[dict[str, str]] = []
    content = write_packets_content or ""
    if WRITE_PACKET_INDEX_BEGIN not in content or WRITE_PACKET_INDEX_END not in content:
        issues.append("tracks/implementation/write-packets.md 缺少自动任务回链索引 HA_AUTO 块")
        return rows, issues

    try:
        block = content.split(WRITE_PACKET_INDEX_BEGIN, 1)[1].split(WRITE_PACKET_INDEX_END, 1)[0]
    except IndexError:
        issues.append("tracks/implementation/write-packets.md 的自动任务回链索引 HA_AUTO 块不完整")
        return rows, issues

    table_lines = [line.strip() for line in block.splitlines() if line.strip().startswith("|")]
    if len(table_lines) < 2:
        if allow_empty_without_table:
            return rows, issues
        issues.append("tracks/implementation/write-packets.md 的自动任务回链索引缺少 Markdown 表格")
        return rows, issues

    header = [cell.strip() for cell in table_lines[0].strip("|").split("|")]
    expected_header = ["row_type", "task_id", "task_node_id", "owner", "packet_id", "task_title", "track_path", "source_section"]
    legacy_header = ["row_type", "task_id", "owner", "packet_id", "task_title", "track_path", "source_section"]
    if header == legacy_header:
        expected_header = legacy_header
    elif header != expected_header:
        issues.append(
            "tracks/implementation/write-packets.md 的自动任务回链索引表头不合法，应为: row_type/task_id/task_node_id/owner/packet_id/task_title/track_path/source_section"
        )
        return rows, issues

    for line in table_lines[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != len(expected_header):
            issues.append(f"tracks/implementation/write-packets.md 自动任务回链索引存在非法行: {line}")
            continue
        row = dict(zip(expected_header, cells))
        if not row.get("task_id"):
            issues.append(f"tracks/implementation/write-packets.md 自动任务回链索引存在空 task_id 行: {line}")
            continue
        rows.append(row)

    return rows, issues


def _validate_v2_task_track_refs_resolvable(
    *,
    package_path: Path,
    task_nodes: dict[str, dict[str, object]],
) -> list[str]:
    issues: list[str] = []
    refs_by_task: dict[str, set[str]] = {}
    for task_id, node in task_nodes.items():
        refs = node.get("refs", [])
        if not isinstance(refs, list):
            continue
        for ref in refs:
            ref_text = str(ref or "").strip()
            if not ref_text:
                continue
            refs_by_task.setdefault(ref_text, set()).add(str(task_id))

    if not refs_by_task:
        return issues

    anchor_cache: dict[str, tuple[set[str], str]] = {}

    def summarize_tasks(task_ids: set[str]) -> str:
        items = sorted(task_ids)
        if len(items) <= 8:
            return ", ".join(items)
        head = ", ".join(items[:8])
        return f"{head} ...(+{len(items) - 8})"

    def load_anchors(path: Path) -> tuple[set[str], str]:
        cache_key = str(path)
        cached = anchor_cache.get(cache_key)
        if cached is not None:
            return cached

        text = path.read_text(encoding="utf-8")
        html_ids = {match.group(1).strip() for match in re.finditer(r"<a\s+id=[\"']([^\"']+)[\"']\s*></a>", text)}

        anchor_cache[cache_key] = (html_ids, text)
        return anchor_cache[cache_key]

    for ref_text, task_ids in refs_by_task.items():
        if ref_text.startswith(("http://", "https://")):
            continue

        if "#" in ref_text:
            rel_path, anchor = ref_text.split("#", 1)
        else:
            rel_path, anchor = ref_text, ""
        rel_path = rel_path.strip()
        anchor = anchor.strip()
        if not rel_path:
            continue

        target = package_path / rel_path
        if not target.exists():
            issues.append(f"outputs/task.md @track 引用的文件不存在: {ref_text}（任务 {summarize_tasks(task_ids)}）")
            continue

        if anchor and target.suffix.lower() in {".md", ".markdown"}:
            html_ids, text = load_anchors(target)
            if anchor not in html_ids and anchor not in text:
                issues.append(
                    f"outputs/task.md @track 引用的锚点不可解析: {ref_text}（任务 {summarize_tasks(task_ids)}）；"
                    "提示: 需在目标文件中存在同名文本（任意位置）或 `<a id=\"...\">`。"
                )

    return issues


def _validate_v2_task_packet_traceability(
    *,
    package_path: Path,
    task_content: str,
    write_packets_content: str,
) -> list[str]:
    issues: list[str] = []
    try:
        _, _, _, expected_index_rows = _render_v2_outputs(package_path)
    except Exception as exc:
        return [f"无法根据 execution-packets 生成期望的任务回链索引: {exc}"]

    actual_tasks = _parse_v2_task_nodes(task_content)
    issues.extend(
        _validate_v2_task_track_refs_resolvable(
            package_path=package_path,
            task_nodes=actual_tasks,
        )
    )
    actual_index_rows, parse_issues = _parse_write_packet_task_index_rows(
        write_packets_content,
        allow_empty_without_table=not expected_index_rows,
    )
    issues.extend(parse_issues)
    if parse_issues:
        return issues

    expected_by_id = {str(row.get("task_id", "")).strip(): row for row in expected_index_rows}
    actual_index_by_id = {str(row.get("task_id", "")).strip(): row for row in actual_index_rows}

    for task_id, expected_row in expected_by_id.items():
        task_node = actual_tasks.get(task_id)
        expected_title = str(expected_row.get("task_title", "")).strip()
        expected_track_path = str(expected_row.get("track_path", "")).strip()
        expected_source_section = str(expected_row.get("source_section", "")).strip()
        expected_ref = f"{expected_track_path}#{expected_source_section}" if expected_track_path and expected_source_section else ""

        if task_node is None:
            issues.append(f"outputs/task.md 缺少 execution-packet 回链任务: {task_id} {expected_title}".strip())
            continue

        actual_title = str(task_node.get("title", "")).strip()
        if actual_title != expected_title:
            issues.append(
                f"outputs/task.md 中任务标题与 execution-packet 生成结果不一致: {task_id}（期望: {expected_title}，实际: {actual_title}）"
            )

        actual_refs = {str(ref).strip() for ref in task_node.get("refs", [])}
        if expected_ref and expected_ref not in actual_refs:
            issues.append(
                f"outputs/task.md 中任务缺少回链 Refs: {task_id} 应包含 `@track: {expected_ref}`"
            )

        indexed_row = actual_index_by_id.get(task_id)
        if indexed_row is None:
            issues.append(f"tracks/implementation/write-packets.md 自动任务回链索引缺少任务: {task_id}")
            continue

        for field in ("row_type", "owner", "packet_id", "task_title", "track_path", "source_section"):
            expected_value = str(expected_row.get(field, "")).strip().replace("|", "｜")
            actual_value = str(indexed_row.get(field, "")).strip()
            if actual_value != expected_value:
                issues.append(
                    f"tracks/implementation/write-packets.md 自动任务回链索引与 execution-packets 不一致: {task_id} 字段 `{field}` 期望 `{expected_value}`，实际 `{actual_value}`"
                )

        if expected_track_path:
            track_path = package_path / expected_track_path
            if not track_path.exists():
                issues.append(f"任务回链引用的 execution packet 文件不存在: {expected_track_path}（任务 {task_id}）")
            elif expected_source_section:
                track_text = track_path.read_text(encoding="utf-8")
                if expected_source_section not in track_text:
                    issues.append(
                        f"任务回链引用的 execution packet 章节不存在: {expected_track_path}#{expected_source_section}（任务 {task_id}）"
                    )

    for task_id in actual_index_by_id:
        if task_id not in expected_by_id:
            issues.append(f"tracks/implementation/write-packets.md 自动任务回链索引存在过期任务: {task_id}")

    return issues


def validate_package_v2(package_path: Path, *, require_finalized: bool = False, issues_csv_path: Path | None = None) -> dict:
    """
    校验 v2 包结构：manifest + tracks + outputs。
    - 结构与冻结 tracks 文件名门禁（方案 C）
    - 复用 v1 的元信息/章节/最终收口门禁（对 outputs/why|how|task）
    """
    result = {
        "name": package_path.name,
        "path": str(package_path),
        "valid": True,
        "executable": True,
        "pkg_type": "implementation",
        "issues": [],
        "warnings": [],
        "files": {"present": [], "missing": []},
        "tasks": None,
        "final_gate": None,
        "plan_version": "v2",
        "score_contract_version": SCORE_CONTRACT_VERSION,
        "stage_route": [],
        "stage_scores": {},
        "stage_gate": None,
        "start_gate": None,
        "start_score": None,
        "progressive_contract": {},
    }

    manifest_path = package_path / V2_MANIFEST
    tracks_dir = package_path / V2_DIR_TRACKS
    outputs_dir = package_path / V2_DIR_OUTPUTS
    manifest_meta: dict[str, str] = {}

    # 必需结构（硬失败）
    if not manifest_path.exists():
        result["files"]["missing"].append(V2_MANIFEST)
        result["valid"] = False
        result["executable"] = False
        result["issues"].append(f"缺少必需文件: {V2_MANIFEST}")
    else:
        result["files"]["present"].append(V2_MANIFEST)
        manifest_meta = _read_manifest_meta(manifest_path)

    if not tracks_dir.is_dir():
        result["files"]["missing"].append(f"{V2_DIR_TRACKS}/")
        result["valid"] = False
        result["executable"] = False
        result["issues"].append(f"缺少必需目录: {V2_DIR_TRACKS}/")
    else:
        result["files"]["present"].append(f"{V2_DIR_TRACKS}/")

    if not outputs_dir.is_dir():
        result["files"]["missing"].append(f"{V2_DIR_OUTPUTS}/")
        result["valid"] = False
        result["executable"] = False
        result["issues"].append(f"缺少必需目录: {V2_DIR_OUTPUTS}/")
    else:
        result["files"]["present"].append(f"{V2_DIR_OUTPUTS}/")

    # outputs 必需文件（硬失败）
    contents: dict[str, str] = {}
    for file_name in V2_REQUIRED_OUTPUT_FILES:
        rel = f"{V2_DIR_OUTPUTS}/{file_name}"
        p = outputs_dir / file_name
        if not p.exists():
            result["files"]["missing"].append(rel)
            result["valid"] = False
            result["executable"] = False
            result["issues"].append(f"缺少必需文件: {rel}")
            continue

        result["files"]["present"].append(rel)
        try:
            contents[file_name] = p.read_text(encoding="utf-8")
        except Exception as exc:
            result["valid"] = False
            result["executable"] = False
            result["issues"].append(f"读取失败: {rel} ({exc})")

    track_contents: dict[str, str] = {}
    progressive_contract_metrics: dict[str, object] = {}

    # 冻结 tracks 文件名门禁（仅加门禁，不改名）
    if tracks_dir.is_dir():
        for rel in V2_FROZEN_TRACKS_HARD:
            p = package_path / rel
            if not p.exists():
                result["files"]["missing"].append(rel)
                result["valid"] = False
                result["executable"] = False
                result["issues"].append(f"缺少 v2 冻结 tracks 文件（硬必需，不可改名）: {rel}")
            else:
                result["files"]["present"].append(rel)
                try:
                    track_contents[rel] = p.read_text(encoding="utf-8")
                except Exception as exc:
                    result["valid"] = False
                    result["executable"] = False
                    result["issues"].append(f"读取失败: {rel} ({exc})")

        for rel in V2_FROZEN_TRACKS_OPTIONAL:
            p = package_path / rel
            if not p.exists():
                result["files"]["missing"].append(rel)
                result["executable"] = False
                msg = f"缺少 v2 冻结 tracks 文件（可选，文件名冻结）: {rel}"
                if require_finalized:
                    result["valid"] = False
                    result["issues"].append(f"{msg}（--require-finalized 下视为硬失败）")
                else:
                    result["warnings"].append(msg)
            else:
                result["files"]["present"].append(rel)
                try:
                    track_contents[rel] = p.read_text(encoding="utf-8")
                except Exception as exc:
                    result["valid"] = False
                    result["executable"] = False
                    result["issues"].append(f"读取失败: {rel} ({exc})")

    progressive_contract_metrics, _ = _collect_progressive_contract_metrics(track_contents, manifest_meta)
    result["progressive_contract"] = progressive_contract_metrics

    prototype_content = track_contents.get(PROTOTYPE_TRACK_REL, "")
    result["stage_route"] = _build_stage_route(
        manifest_meta=manifest_meta,
        prototype_content=prototype_content,
        plan_version="v2",
    )
    if prototype_content:
        prototype_issues, prototype_warnings, prototype_executable = _validate_prototype_track(
            package_path=package_path,
            content=prototype_content,
            require_finalized=require_finalized,
        )
        result["issues"].extend(prototype_issues)
        result["warnings"].extend(prototype_warnings)
        if prototype_issues:
            result["executable"] = False
        if require_finalized and prototype_issues:
            result["valid"] = False
        if not prototype_executable:
            result["executable"] = False

    if require_finalized:
        for rel, text in track_contents.items():
            if rel == PROTOTYPE_TRACK_REL:
                continue
            markers = _has_track_placeholders(text)
            for marker in markers:
                result["issues"].append(f"{rel} 存在未收口标记: {marker}")
                result["valid"] = False
                result["executable"] = False

        cross_track_issues = _validate_cross_track_references(track_contents)
        if cross_track_issues:
            result["issues"].extend(cross_track_issues)
            result["valid"] = False
            result["executable"] = False

        audience_scope_raw = manifest_meta.get(AUDIENCE_SCOPE_KEY, "")
        audience_scope = _normalize_audience_scope(audience_scope_raw)
        if audience_scope_raw and not audience_scope:
            result["issues"].append(
                "manifest.md 元信息 @audience_scope 仅允许 `END_USER` / `TECHNICAL` / `MIXED` / `UNKNOWN`（可附中文说明）"
            )
            result["valid"] = False
            result["executable"] = False
        user_input_gate_raw = manifest_meta.get(USER_INPUT_CONTRACT_GATE_KEY, "")
        user_input_gate = _normalize_manifest_toggle(user_input_gate_raw)
        if user_input_gate_raw and not user_input_gate:
            result["issues"].append(
                "manifest.md 元信息 @user_input_contract_gate 仅允许 `ENABLED` 或 `DISABLED`（可附中文说明）"
            )
            result["valid"] = False
            result["executable"] = False
        elif user_input_gate == "ENABLED":
            if not audience_scope_raw:
                result["warnings"].append(AUDIENCE_SCOPE_HINT)
                if require_finalized:
                    result["issues"].append(
                        "manifest.md 启用 @user_input_contract_gate 时，必须先声明 `@audience_scope`，否则无法判断是否需要执行终端用户可见面硬门禁"
                    )
                    result["valid"] = False
                    result["executable"] = False
            elif audience_scope == "UNKNOWN":
                result["warnings"].append(AUDIENCE_SCOPE_HINT)
                if require_finalized:
                    result["issues"].append(
                        "manifest.md 的 `@audience_scope` 仍为 `UNKNOWN`；必须先澄清当前方案包面向普通用户、技术人员还是混合场景后，方可 finalized"
                    )
                    result["valid"] = False
                    result["executable"] = False
            elif audience_scope in {"END_USER", "MIXED"}:
                user_input_contract_issues = _validate_user_input_contract_tracks(track_contents)
                if user_input_contract_issues:
                    result["issues"].extend(user_input_contract_issues)
                    result["valid"] = False
                    result["executable"] = False
            elif audience_scope == "TECHNICAL":
                result["warnings"].append(
                    "当前方案包 `@audience_scope=TECHNICAL`：跳过终端用户可见面硬门禁；若实际存在普通用户入口，应改为 `END_USER` 或 `MIXED`"
                )
        else:
            result["warnings"].append(
                "未启用终端用户可见面契约门禁：当前方案包将跳过“受众判定 / 输入矩阵 / 可见面矩阵 / 用户可见面契约 / 字段映射冻结”强校验"
            )
            if not user_input_gate_raw:
                result["warnings"].append(USER_INPUT_CONTRACT_LEGACY_HINT)

    # 若 outputs 未就绪，则无法继续做“复用 v1 门禁”的内容校验
    if any(k not in contents for k in V2_REQUIRED_OUTPUT_FILES):
        return result

    why_content = contents.get("why.md", "")
    how_content = contents.get("how.md", "")
    task_content = contents.get("task.md", "")

    # 包类型（仍以输出视图为准）
    pkg_type = _detect_pkg_type(why_content, how_content, task_content)
    result["pkg_type"] = pkg_type
    if pkg_type == "overview":
        result["executable"] = False

    # 章节提示校验（非阻断）：对 outputs/* 做提示，避免用户误以为“根目录 why/how/task”
    _, warn = _check_required_sections(why_content, V2_TEMPLATE_WHY, "outputs/why.md")
    result["warnings"].extend(warn)
    _, warn = _check_required_sections(how_content, V2_TEMPLATE_HOW, "outputs/how.md")
    result["warnings"].extend(warn)

    conditional_issues, conditional_warnings = _validate_v2_conditional_track_backlinks(
        package_path,
        how_content,
        track_contents=track_contents,
        write_packets_content=track_contents.get("tracks/implementation/write-packets.md", ""),
    )
    if conditional_issues:
        result["issues"].extend(conditional_issues)
        result["valid"] = False
        result["executable"] = False
    for msg in conditional_warnings:
        if require_finalized:
            result["issues"].append(f"{msg}（--require-finalized 下视为硬失败）")
            result["valid"] = False
            result["executable"] = False
        else:
            result["warnings"].append(msg)

    # outputs/task.md 由 harden 优先按接口级矩阵（`backend / frontend / integration`）结合
    # `prototype-delivery + owner-matrix` 动态生成；仅当接口级矩阵无有效行时才回退 execution-packets。
    # 不再基于静态模板做章节提示校验；任务是否完整与是否对齐真相源，以 `###` 子任务标题 +
    # owner / interface / execution 一致性门禁为准。

    # v2 子任务标题（###）存在性门禁：避免把“无任务”误判为通过
    header_total = len(re.findall(r"^###\s+", task_content or "", re.MULTILINE))
    if pkg_type != "overview" and header_total == 0:
        result["issues"].append("outputs/task.md 中没有 `### <id> <title>` 子任务标题（v2 任务源必须存在）")
        result["executable"] = False

    alignment_issues = _validate_v2_task_owner_alignment(task_content, track_contents)
    if alignment_issues:
        result["issues"].extend(alignment_issues)
        result["executable"] = False
        result["valid"] = False

    execution_packet_role_issues = _validate_v2_execution_packet_role_mapping(track_contents)
    if execution_packet_role_issues:
        result["issues"].extend(execution_packet_role_issues)
        result["executable"] = False
        result["valid"] = False

    packet_traceability_issues = _validate_v2_task_packet_traceability(
        package_path=package_path,
        task_content=task_content,
        write_packets_content=track_contents.get("tracks/implementation/write-packets.md", ""),
    )
    if packet_traceability_issues:
        result["issues"].extend(packet_traceability_issues)
        result["executable"] = False
        result["valid"] = False

    # checkbox 字符合法性仍做硬校验（即使 v2 以标题为任务本体，也允许用 checkbox 表达状态）
    invalid_checkboxes = _detect_invalid_task_checkboxes(task_content)
    if invalid_checkboxes:
        examples = "；".join(invalid_checkboxes[:5])
        suffix = "..." if len(invalid_checkboxes) > 5 else ""
        result["issues"].append(
            f"outputs/task.md 存在非标准 checkbox（只允许 [ ]/[√]/[X]/[-]/[?]），例如: {examples}{suffix}"
        )
        result["executable"] = False

    # v2：任务统计以 `###` 为准，保持 tasks 字段结构兼容
    result["tasks"] = _parse_v2_task_headers(task_content)

    status_sync_issues, status_sync_warnings = _validate_status_sync_contract(
        task_content,
        manifest_meta,
        issues_csv_path=issues_csv_path,
    )
    if status_sync_issues:
        result["issues"].extend(status_sync_issues)
        result["valid"] = False
        result["executable"] = False
    if status_sync_warnings:
        result["warnings"].extend(status_sync_warnings)

    release_gate_content = track_contents.get(ACCEPTANCE_RELEASE_GATE_REL, "")
    release_gate_issues = _release_gate_final_issues(release_gate_content)
    if require_finalized and release_gate_issues:
        result["issues"].extend(release_gate_issues)
        result["valid"] = False
        result["executable"] = False

    audience_scope = _normalize_enum(manifest_meta.get(AUDIENCE_SCOPE_KEY, "")) or "UNKNOWN"
    if require_finalized:
        structured_issues = _validate_structured_contract_sections(track_contents, audience_scope=audience_scope)
        if structured_issues:
            result["issues"].extend(structured_issues)
            result["valid"] = False
            result["executable"] = False
        close_loop_issues = _validate_close_loop_tracks(track_contents)
        if close_loop_issues:
            result["issues"].extend(close_loop_issues)
            result["valid"] = False
            result["executable"] = False
        matrix_issues = _validate_functional_delivery_matrices(track_contents, manifest_meta=manifest_meta)
        if matrix_issues:
            result["issues"].extend(matrix_issues)
            result["valid"] = False
            result["executable"] = False
        review_packet_issues = _validate_review_packet_evidence(package_path)
        if review_packet_issues:
            result["issues"].extend(review_packet_issues)
            result["valid"] = False
            result["executable"] = False
        sensitive_credential_issues = _validate_sensitive_credential_leaks(track_contents)
        if sensitive_credential_issues:
            result["issues"].extend(sensitive_credential_issues)
            result["valid"] = False
            result["executable"] = False

    result["final_gate"] = _build_final_gate(
        executable=result["executable"],
        pkg_type=pkg_type,
        why_content=why_content,
        how_content=how_content,
        task_content=task_content,
        tasks=result["tasks"] or {},
        release_gate_content=release_gate_content,
        manifest_meta=manifest_meta,
        package_path=package_path,
    )
    result["stage_scores"] = _build_stage_scores(
        plan_version="v2",
        package_path=package_path,
        result=result,
        stage_route=result["stage_route"],
        manifest_meta=manifest_meta,
        prototype_content=prototype_content,
        why_content=why_content,
        how_content=how_content,
        task_content=task_content,
        track_contents=track_contents,
        final_gate=result["final_gate"],
        require_finalized=require_finalized,
    )
    result["stage_gate"] = _build_stage_gate(result["stage_route"], result["stage_scores"])
    result["start_gate"] = (result["stage_gate"] or {}).get("start_gate") if isinstance(result["stage_gate"], dict) else None
    result["start_score"] = _extract_start_score(result.get("stage_scores"))

    if require_finalized and not result["final_gate"]["passed"]:
        result["executable"] = False
        result["issues"].append(
            "未通过最终收口定稿门禁：执行评分未达 10（请先在 design 阶段收口定稿，并确认 outputs/why.md 元信息 @final_confirm=YES）"
        )

    return result


def validate_package(package_path: Path, *, require_finalized: bool = False, issues_csv_path: Path | None = None) -> dict:
    if _is_v2_package_layout(package_path):
        return validate_package_v2(
            package_path,
            require_finalized=require_finalized,
            issues_csv_path=issues_csv_path,
        )

    result = {
        "name": package_path.name,
        "path": str(package_path),
        "valid": True,
        "executable": True,
        "pkg_type": "implementation",
        "issues": [],
        "warnings": [],
        "files": {"present": [], "missing": []},
        "tasks": None,
        "final_gate": None,
        "score_contract_version": SCORE_CONTRACT_VERSION,
        "stage_route": _build_stage_route(plan_version="v1"),
        "stage_scores": {},
        "stage_gate": None,
        "start_gate": None,
        "start_score": None,
    }

    # 必需文件存在性
    contents: dict[str, str] = {}
    for file_name in REQUIRED_FILES:
        p = package_path / file_name
        if not p.exists():
            result["files"]["missing"].append(file_name)
            result["valid"] = False
            result["executable"] = False
            result["issues"].append(f"缺少必需文件: {file_name}")
            continue

        result["files"]["present"].append(file_name)
        try:
            contents[file_name] = p.read_text(encoding="utf-8")
        except Exception as exc:
            result["valid"] = False
            result["executable"] = False
            result["issues"].append(f"读取失败: {file_name} ({exc})")

    if not result["valid"]:
        return result

    why_content = contents.get("why.md", "")
    how_content = contents.get("how.md", "")
    task_content = contents.get("task.md", "")

    # 包类型
    pkg_type = _detect_pkg_type(why_content, how_content, task_content)
    result["pkg_type"] = pkg_type
    if pkg_type == "overview":
        result["executable"] = False

    # 强制元信息：implementation 类型必须在 why.md 写入复杂度与交付模式
    if pkg_type != "overview":
        meta = _extract_metadata(why_content, {"complexity_initial", "complexity_review", "delivery_mode"})
        missing = [k for k in ("complexity_initial", "complexity_review", "delivery_mode") if not meta.get(k)]
        if missing:
            result["issues"].append(
                "why.md 缺少元信息: "
                + ", ".join([f"@{k}" for k in missing])
                + "（implementation 方案包必须写入复杂度初判/复核与交付模式；可用 update_package_metadata.py 补齐）"
            )
            result["executable"] = False
        else:
            # 元信息必须包含中文说明（如 STANDARD（...））；只要枚举代码为 UNKNOWN 视为未完成评估
            for k in ("complexity_initial", "complexity_review"):
                raw = meta.get(k, "")
                code = _normalize_enum(raw)
                if code and code not in COMPLEXITY_ALLOWED:
                    result["issues"].append(
                        f"why.md 元信息 @{k} 枚举值不合法: {raw}（允许: TWEAK/LIGHT/STANDARD；请用 update_package_metadata.py 统一格式）"
                    )
                    result["executable"] = False
                    continue
                if code.startswith("UNKNOWN"):
                    result["issues"].append(f"why.md 元信息 @{k} 为 UNKNOWN（请在 evaluate/analyze 后复核并更新）")
                    result["executable"] = False
                    continue
                if not _has_enum_desc(raw):
                    result["issues"].append(f"why.md 元信息 @{k} 缺少中文说明（请写成 {code}（...））")
                    result["executable"] = False

            raw_delivery = meta.get("delivery_mode", "")
            delivery_code = _normalize_enum(raw_delivery)
            if delivery_code and delivery_code not in DELIVERY_MODE_ALLOWED:
                result["issues"].append(
                    f"why.md 元信息 @delivery_mode 枚举值不合法: {raw_delivery}（允许: NORMAL/CLOSE_LOOP；请用 update_package_metadata.py 统一格式）"
                )
                result["executable"] = False
            elif delivery_code.startswith("UNKNOWN"):
                result["issues"].append("why.md 元信息 @delivery_mode 为 UNKNOWN（请设置为 NORMAL 或 CLOSE_LOOP）")
                result["executable"] = False
            elif not _has_enum_desc(raw_delivery):
                result["issues"].append(f"why.md 元信息 @delivery_mode 缺少中文说明（请写成 {delivery_code}（...））")
                result["executable"] = False

    # 章节提示校验（非阻断）
    _, warn = _check_required_sections(why_content, TEMPLATE_WHY, "why.md")
    result["warnings"].extend(warn)
    _, warn = _check_required_sections(how_content, TEMPLATE_HOW, "how.md")
    result["warnings"].extend(warn)
    if pkg_type != "overview":
        _, warn = _check_required_sections(task_content, TEMPLATE_TASK, "task.md")
        result["warnings"].extend(warn)

    # 解析 task.md
    any_task_total = len(re.findall(r"^[-*]\s*\[[^\]]\]", task_content or "", re.MULTILINE))
    invalid_checkboxes = _detect_invalid_task_checkboxes(task_content)
    if invalid_checkboxes:
        examples = "；".join(invalid_checkboxes[:5])
        suffix = "..." if len(invalid_checkboxes) > 5 else ""
        result["issues"].append(
            f"task.md 存在非标准 checkbox（只允许 [ ]/[√]/[X]/[-]/[?]），例如: {examples}{suffix}"
        )
        result["executable"] = False

    result["tasks"] = parse_tasks(task_content)

    if pkg_type != "overview":
        if any_task_total == 0:
            result["issues"].append("task.md 中没有任务项")
            result["executable"] = False

        if result["tasks"]["by_status"]["pending"] == 0:
            if result["tasks"]["by_status"]["completed"] == result["tasks"]["total"] and result["tasks"]["total"] > 0:
                result["warnings"].append("所有任务已完成，建议迁移至 history/")
                result["executable"] = False
            elif result["tasks"]["by_status"]["failed"] > 0:
                result["warnings"].append(f"存在 {result['tasks']['by_status']['failed']} 个失败任务")

    result["final_gate"] = _build_final_gate(
        executable=result["executable"],
        pkg_type=pkg_type,
        why_content=why_content,
        how_content=how_content,
        task_content=task_content,
        tasks=result["tasks"],
        release_gate_content="",
    )
    result["stage_scores"] = _build_stage_scores(
        plan_version="v1",
        package_path=package_path,
        result=result,
        stage_route=result["stage_route"],
        manifest_meta=None,
        prototype_content="",
        why_content=why_content,
        how_content=how_content,
        task_content=task_content,
        track_contents={},
        final_gate=result["final_gate"],
        require_finalized=require_finalized,
    )
    result["stage_gate"] = _build_stage_gate(result["stage_route"], result["stage_scores"])
    result["start_gate"] = (result["stage_gate"] or {}).get("start_gate") if isinstance(result["stage_gate"], dict) else None
    result["start_score"] = _extract_start_score(result.get("stage_scores"))

    if require_finalized and not result["final_gate"]["passed"]:
        result["executable"] = False
        result["issues"].append(
            "未通过最终收口定稿门禁：执行评分未达 10（请先在 design 阶段收口定稿，并确认 why.md 元信息 @final_confirm=YES）"
        )

    return result


def validate_all_packages(
    plan_path: Path,
    plan_v2_path: Path | None = None,
    *,
    require_finalized: bool = False,
) -> dict:
    results = {
        "timestamp": datetime.now().isoformat(),
        "plan_path": str(plan_path),
        "total": 0,
        "valid": 0,
        "invalid": 0,
        "executable": 0,
        "packages": [],
    }

    scan_roots = [plan_path]
    if plan_v2_path is not None:
        scan_roots.append(plan_v2_path)

    for root in scan_roots:
        if not root.is_dir():
            continue
        for item in sorted(root.iterdir()):
            if item.is_dir() and not item.name.startswith("."):
                pkg_result = validate_package(item, require_finalized=require_finalized)
                results["packages"].append(pkg_result)
                results["total"] += 1
                if pkg_result["valid"]:
                    results["valid"] += 1
                else:
                    results["invalid"] += 1
                if pkg_result["executable"]:
                    results["executable"] += 1

    return results


@script_error_handler
def main() -> None:
    setup_encoding()
    parser = argparse.ArgumentParser(description="验证 HelloAgents_v8 方案包（v1/v2）")
    parser.add_argument("package", nargs="?", help="方案包名称（不指定则验证所有）")
    parser.add_argument("--path", default=None, help="项目根目录（默认: 当前目录）")
    parser.add_argument(
        "--require-finalized",
        action="store_true",
        help="要求通过“最终收口定稿门禁”（执行评分=10）才返回成功退出码；单包与批量校验都会强制检查 v2 tracks/outputs 的最终收口状态",
    )
    parser.add_argument(
        "--issues-csv",
        default=None,
        help="可选：提供 issues/*.csv 路径，补充校验 task_node_id 与 CSV 映射关系",
    )
    args = parser.parse_args()

    try:
        validate_base_path(args.path)
    except ValueError as exc:
        print(json.dumps({"error": str(exc), "valid": False}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    plan_path = get_plan_path(args.path)
    plan_v2_path = get_workspace_path(args.path) / "plan_v2"

    if args.package:
        package_path = plan_path / args.package
        if not package_path.is_dir():
            package_path = plan_v2_path / args.package
        if not package_path.is_dir():
            package_path = Path(args.package)

        if package_path.is_dir():
            issues_csv_path = None
            if args.issues_csv:
                candidate = Path(args.issues_csv)
                issues_csv_path = candidate if candidate.is_absolute() else (validate_base_path(args.path) / candidate)
            result = validate_package(
                package_path,
                require_finalized=args.require_finalized,
                issues_csv_path=issues_csv_path,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            if args.require_finalized:
                passed = bool((result.get("final_gate") or {}).get("passed"))
                raise SystemExit(0 if passed else 1)
            raise SystemExit(0 if result["valid"] else 1)

        print(json.dumps({"error": f"方案包不存在: {args.package}", "valid": False}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    results = validate_all_packages(plan_path, plan_v2_path, require_finalized=args.require_finalized)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if args.require_finalized:
        finalized_failed = any(not bool((pkg.get("final_gate") or {}).get("passed")) for pkg in results["packages"])
        raise SystemExit(1 if results["invalid"] > 0 or finalized_failed else 0)
    raise SystemExit(1 if results["invalid"] > 0 else 0)


if __name__ == "__main__":
    main()
