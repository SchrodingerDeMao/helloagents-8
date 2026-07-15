#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set

sys.dont_write_bytecode = True

from utils import (
    BACKEND_STACKS,
    DELIVERY_INTENTS,
    FRONTEND_STACKS,
    INTEGRATION_PROFILES,
    PACKAGE_SIZE_MODES,
    PHASES,
    PLAN_TOPOLOGIES,
    PROTOTYPE_MODES,
    configure_utf8_io,
    default_enabled_modules,
    detect_backend_stack,
    detect_frontend_stack,
    ensure_dir,
    load_template,
    render_template,
    skill_bindings_placeholders,
    slugify_feature,
    utc_now_iso,
    write_text,
)


def _template_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "helloagents-templates"


def _timestamp_prefix(now: datetime | None = None) -> str:
    ts = (now or datetime.now()).strftime("%Y%m%d%H%M")
    return ts


def _normalize_enabled_modules(raw: str) -> str:
    value = (raw or "").strip()
    return value or "auto"


def _parse_enabled_modules_list(raw: str) -> List[str]:
    parts = [p.strip() for p in (raw or "").split(",")]
    return [p for p in parts if p]


def _render_and_write(
    package_root: Path,
    rel_path: str,
    template_name: str,
    replacements: Dict[str, str],
    overwrite: bool,
) -> None:
    content = load_template(_template_dir(), template_name)
    rendered = render_template(content, replacements)
    write_text(package_root / rel_path, rendered, overwrite=overwrite)


def _add_required_ssot_files(files: Dict[str, str]) -> None:
    files.update(
        {
            "manifest.md": "manifest-template.md",
            "tracks/product/requirement-source.md": "tracks-product-requirement-source-template.md",
            "tracks/product/prd.md": "tracks-product-prd-template.md",
            "tracks/product/business-flow.mmd": "tracks-product-business-flow-template.mmd",
            "tracks/ux/interaction-flow.mmd": "tracks-ux-interaction-flow-template.mmd",
            "tracks/data/schema-baseline.md": "tracks-data-schema-baseline-template.md",
            "tracks/data/schema-migration.sql": "tracks-data-schema-migration-template.sql",
            "tracks/data/interaction-model.md": "tracks-data-interaction-model-template.md",
            "tracks/acceptance/release-gate.md": "tracks-acceptance-release-gate-template.md",
            "outputs/why.md": "outputs-why-template.md",
            "outputs/how.md": "outputs-how-template.md",
            "outputs/task.md": "outputs-task-template.md",
            "ledgers/index.md": "ledgers-index-template.md",
            "ledgers/data/schema-baseline/ledger.csv": "ledger-data-schema-baseline-template.csv",
            "ledgers/data/interaction-model/ledger.csv": "ledger-data-interaction-model-template.csv",
            "outputs/tasks/data/schema-baseline-task.md": "tasks-data-schema-baseline-template.md",
            "outputs/tasks/data/interaction-model-task.md": "tasks-data-interaction-model-template.md",
        }
    )


def _add_optional_files(
    files: Dict[str, str], enabled_modules: Set[str], *, integration_profile: str
) -> None:
    if "backend/implementation" in enabled_modules:
        files["tracks/backend/api-spec.md"] = "tracks-backend-api-spec-template.md"
        files["ledgers/backend/implementation/ledger.csv"] = "ledger-backend-implementation-template.csv"
        files["outputs/tasks/backend/implementation-task.md"] = "tasks-backend-implementation-template.md"

    if "frontend/static" in enabled_modules:
        files["tracks/frontend/implementation-and-interaction.md"] = (
            "tracks-frontend-implementation-and-interaction-template.md"
        )
        files["ledgers/frontend/static/ledger.csv"] = "ledger-frontend-static-template.csv"
        files["outputs/tasks/frontend/static-task.md"] = "tasks-frontend-static-template.md"

    if "ui/prototype" in enabled_modules:
        files["tracks/ui/prototype-spec.md"] = "tracks-ui-prototype-spec-template.md"
        files["tracks/ui/prototype-delivery.md"] = "tracks-ui-prototype-delivery-template.md"
        files["ledgers/ui/prototype/ledger.csv"] = "ledger-ui-prototype-template.csv"
        files["outputs/tasks/ui/prototype-task.md"] = "tasks-ui-prototype-template.md"

    if "ui/frontend-prototype" in enabled_modules:
        files["tracks/ui/prototype-spec.md"] = "tracks-ui-prototype-spec-template.md"
        files["tracks/ui/prototype-delivery.md"] = "tracks-ui-prototype-delivery-template.md"
        files["ledgers/ui/frontend-prototype/ledger.csv"] = "ledger-ui-frontend-prototype-template.csv"
        files["outputs/tasks/ui/frontend-prototype-task.md"] = "tasks-ui-frontend-prototype-template.md"

    if "integration/fe-be" in enabled_modules:
        if integration_profile == "MINIMAL_REQUIRED":
            files["tracks/integration/fe-be-contract.md"] = (
                "tracks-integration-fe-be-contract-minimal-template.md"
            )
            files["outputs/integration/fe-be-handoff.md"] = (
                "outputs-integration-fe-be-handoff-minimal-template.md"
            )
            files["ledgers/integration/fe-be/ledger.csv"] = "ledger-integration-fe-be-minimal-template.csv"
            files["outputs/tasks/integration/fe-be-task.md"] = "tasks-integration-fe-be-minimal-template.md"
        else:
            files["tracks/integration/fe-be-contract.md"] = "tracks-integration-fe-be-contract-template.md"
            files["outputs/integration/fe-be-handoff.md"] = "outputs-integration-fe-be-handoff-template.md"
            files["ledgers/integration/fe-be/ledger.csv"] = "ledger-integration-fe-be-template.csv"
            files["outputs/tasks/integration/fe-be-task.md"] = "tasks-integration-fe-be-template.md"

    if "test/frontend-acceptance" in enabled_modules:
        files["tracks/test/test-cases.md"] = "tracks-test-test-cases-template.md"
        files["tracks/test/test-procedure.md"] = "tracks-test-test-procedure-template.md"
        files["ledgers/test/frontend-acceptance/ledger.csv"] = "ledger-test-frontend-acceptance-template.csv"
        files["outputs/tasks/test/frontend-acceptance-task.md"] = "tasks-test-frontend-acceptance-template.md"

    if "test/backend-acceptance" in enabled_modules:
        files["tracks/test/test-cases.md"] = "tracks-test-test-cases-template.md"
        files["tracks/test/test-procedure.md"] = "tracks-test-test-procedure-template.md"
        files["ledgers/test/backend-acceptance/ledger.csv"] = "ledger-test-backend-acceptance-template.csv"
        files["outputs/tasks/test/backend-acceptance-task.md"] = "tasks-test-backend-acceptance-template.md"

    if "test/integration-acceptance" in enabled_modules:
        files["tracks/test/test-cases.md"] = "tracks-test-test-cases-template.md"
        files["tracks/test/test-procedure.md"] = "tracks-test-test-procedure-template.md"
        files["ledgers/test/integration-acceptance/ledger.csv"] = "ledger-test-integration-acceptance-template.csv"
        files["outputs/tasks/test/integration-acceptance-task.md"] = "tasks-test-integration-acceptance-template.md"

    if "meta/final-review" in enabled_modules:
        files["ledgers/meta/final-review/ledger.csv"] = "ledger-meta-final-review-template.csv"
        files["outputs/tasks/meta/final-review-task.md"] = "tasks-meta-final-review-template.md"


def _resolve_enabled_modules(
    delivery_intent: str, prototype_mode: str, phase: str, enabled_modules_arg: str
) -> List[str]:
    recommended = default_enabled_modules(delivery_intent, prototype_mode, phase=phase)
    allowed = set(default_enabled_modules(delivery_intent, prototype_mode, phase="H"))
    normalized = _normalize_enabled_modules(enabled_modules_arg)
    if normalized == "auto":
        resolved = recommended
    else:
        requested = set(_parse_enabled_modules_list(enabled_modules_arg))
        requested |= {"data/schema-baseline", "data/interaction-model"}
        extra = requested - allowed
        if extra:
            extras = ", ".join(sorted(extra))
            raise SystemExit(
                f"--enabled-task-modules 包含与 delivery_intent/prototype_mode 不一致的模块：{extras}。"
                "请调整 delivery_intent/prototype_mode 或使用 --enabled-task-modules auto。"
            )
        resolved = [m for m in sorted(requested)]

    resolved_set = set(resolved)
    if "integration/fe-be" in resolved_set and not {"frontend/static", "backend/implementation"}.issubset(
        resolved_set
    ):
        raise SystemExit("启用 `integration/fe-be` 需要同时启用 `frontend/static` 与 `backend/implementation`")
    if "test/integration-acceptance" in resolved_set and "integration/fe-be" not in resolved_set:
        raise SystemExit("启用 `test/integration-acceptance` 需要同时启用 `integration/fe-be`")
    if "test/frontend-acceptance" in resolved_set and "frontend/static" not in resolved_set:
        raise SystemExit("启用 `test/frontend-acceptance` 需要同时启用 `frontend/static`")
    if "test/backend-acceptance" in resolved_set and "backend/implementation" not in resolved_set:
        raise SystemExit("启用 `test/backend-acceptance` 需要同时启用 `backend/implementation`")

    return resolved


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(description="创建 HelloAgents v9 方案包（SSOT + 可选模块 + ledgers）")
    parser.add_argument("feature", help="功能名（用于生成目录名）")
    parser.add_argument("--path", default=".", help="目标项目根目录（默认当前目录）")
    parser.add_argument("--delivery-intent", default="FULLSTACK", choices=sorted(DELIVERY_INTENTS))
    parser.add_argument("--prototype-mode", default="FRONTEND_AS_PROTOTYPE", choices=sorted(PROTOTYPE_MODES))
    parser.add_argument(
        "--integration-profile",
        default=None,
        choices=sorted(INTEGRATION_PROFILES),
        help="对接分级（仅 FULLSTACK 的 integration/fe-be 生效）。默认 FULLSTACK=MINIMAL_REQUIRED；存量缺省视为 STANDARD。",
    )
    parser.add_argument(
        "--plan-topology",
        default="FLAT",
        choices=sorted(PLAN_TOPOLOGIES),
        help="方案包拓扑：FLAT（默认）或 TREE（按 task_node_id 层级渲染与展开）。",
    )
    parser.add_argument(
        "--package-size-mode",
        default="DEFAULT",
        choices=sorted(PACKAGE_SIZE_MODES),
        help="小方案包提示模式：DEFAULT（默认）或 SMALL（仅影响提示策略，不改变门禁）。",
    )
    parser.add_argument(
        "--phase",
        default="A",
        choices=sorted(PHASES),
        help="阶段（A-H），默认 A：生成 SSOT + data 台账（不生成实现/对接/测试模块）",
    )
    parser.add_argument(
        "--requirement-score",
        default="0",
        help="需求评分（0-10）。进入阶段 E+ 前，必须将评分提升到 >=9。",
    )
    parser.add_argument("--enabled-task-modules", default="auto", help="auto 或逗号分隔模块清单（可选）")
    parser.add_argument(
        "--frontend-stack",
        default="AUTO",
        choices=sorted(FRONTEND_STACKS),
        help="前端技术栈（用于技能联动提示）。AUTO 会基于项目结构做保守识别。",
    )
    parser.add_argument(
        "--backend-stack",
        default="AUTO",
        choices=sorted(BACKEND_STACKS),
        help="后端技术栈（用于技能联动提示）。AUTO 会基于项目结构做保守识别。",
    )
    parser.add_argument(
        "--schema-truth-source",
        default="AUTO",
        help="可选：项目 Schema 真相源相对路径（例如 gudingzichan-background/gudingzichan-module-erp/mysql/db_schema.sql）。"
        "默认 AUTO（自动发现）；可设 NONE/SKIP 关闭。",
    )
    parser.add_argument(
        "--kb-sync-mode",
        default="AUTO",
        help="验收知识库同步门禁模式：AUTO（默认，按已完成模块自动发现知识库文件）/ NONE|SKIP（关闭）。",
    )
    parser.add_argument(
        "--kb-sync-backend-paths",
        default="AUTO",
        help="可选：后端知识库文件路径列表（相对项目根；用 | 分隔）。默认 AUTO 自动发现，NONE/SKIP 关闭该域校验。",
    )
    parser.add_argument(
        "--kb-sync-frontend-paths",
        default="AUTO",
        help="可选：前端知识库文件路径列表（相对项目根；用 | 分隔）。默认 AUTO 自动发现，NONE/SKIP 关闭该域校验。",
    )
    parser.add_argument(
        "--kb-sync-integration-paths",
        default="AUTO",
        help="可选：对接知识库文件路径列表（相对项目根；用 | 分隔）。默认 AUTO 自动发现，NONE/SKIP 关闭该域校验。",
    )
    parser.add_argument(
        "--kb-sync-test-paths",
        default="AUTO",
        help="可选：测试知识库文件路径列表（相对项目根；用 | 分隔）。默认 AUTO 自动发现，NONE/SKIP 关闭该域校验。",
    )
    parser.add_argument(
        "--kb-sync-data-paths",
        default="AUTO",
        help="可选：数据知识库文件路径列表（相对项目根；用 | 分隔）。默认 AUTO 自动发现，NONE/SKIP 关闭该域校验。",
    )
    parser.add_argument("--overwrite", action="store_true", help="覆盖已存在文件（默认不覆盖）")
    args = parser.parse_args()

    feature = args.feature.strip()
    project_root = Path(args.path).resolve()
    package_name = f"{_timestamp_prefix()}_{slugify_feature(feature)}"
    package_root = project_root / "helloagents" / "plan" / package_name
    if package_root.exists() and not args.overwrite:
        raise SystemExit(f"方案包已存在：{package_root}")

    ensure_dir(package_root)

    enabled_modules = _resolve_enabled_modules(
        args.delivery_intent, args.prototype_mode, args.phase, args.enabled_task_modules
    )
    enabled_modules_set = set(enabled_modules)

    frontend_stack = args.frontend_stack
    if frontend_stack == "AUTO":
        frontend_stack = detect_frontend_stack(project_root)
    backend_stack = args.backend_stack
    if backend_stack == "AUTO":
        backend_stack = detect_backend_stack(project_root)

    integration_profile = (args.integration_profile or "").strip()
    if not integration_profile:
        integration_profile = "MINIMAL_REQUIRED" if args.delivery_intent == "FULLSTACK" else "STANDARD"
    if args.delivery_intent != "FULLSTACK" and integration_profile != "STANDARD":
        print(
            f"[!] 提示：`--integration-profile {integration_profile}` 仅对 FULLSTACK 的 integration/fe-be 生效；已按兼容策略写入 STANDARD。",
            file=sys.stderr,
        )
        integration_profile = "STANDARD"

    replacements = {
        "FEATURE": feature,
        "CREATED_AT": utc_now_iso(),
        "DELIVERY_INTENT": args.delivery_intent,
        "PROTOTYPE_MODE": args.prototype_mode,
        "INTEGRATION_PROFILE": integration_profile,
        "PLAN_TOPOLOGY": args.plan_topology,
        "PACKAGE_SIZE_MODE": args.package_size_mode,
        "PHASE": args.phase,
        "REQUIREMENT_SCORE": str(args.requirement_score).strip() or "0",
        "FRONTEND_STACK": frontend_stack,
        "BACKEND_STACK": backend_stack,
        "EXECUTION_MASTER": "LEDGER_MASTER",
        "SCHEMA_TRUTH_SOURCE": (args.schema_truth_source or "AUTO").strip() or "AUTO",
        "KB_SYNC_MODE": (args.kb_sync_mode or "AUTO").strip() or "AUTO",
        "KB_SYNC_BACKEND_PATHS": (args.kb_sync_backend_paths or "AUTO").strip() or "AUTO",
        "KB_SYNC_FRONTEND_PATHS": (args.kb_sync_frontend_paths or "AUTO").strip() or "AUTO",
        "KB_SYNC_INTEGRATION_PATHS": (args.kb_sync_integration_paths or "AUTO").strip() or "AUTO",
        "KB_SYNC_TEST_PATHS": (args.kb_sync_test_paths or "AUTO").strip() or "AUTO",
        "KB_SYNC_DATA_PATHS": (args.kb_sync_data_paths or "AUTO").strip() or "AUTO",
        "SSOT_VERSION": "1",
        "ENABLED_TASK_MODULES": ",".join(enabled_modules),
        "PACKAGE_PREFIX": f"helloagents/plan/{package_name}",
    }
    replacements.update(skill_bindings_placeholders(frontend_stack, backend_stack))

    files: Dict[str, str] = {}
    _add_required_ssot_files(files)
    _add_optional_files(files, enabled_modules_set, integration_profile=integration_profile)

    for rel_path, template_name in files.items():
        _render_and_write(package_root, rel_path, template_name, replacements, overwrite=args.overwrite)

    print(str(package_root).replace("\\", "/"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
