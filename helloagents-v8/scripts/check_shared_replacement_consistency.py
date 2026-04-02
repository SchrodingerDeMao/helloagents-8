#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
共享替换表一致性自检脚本。

目标：
- 校验共享执行口径文案与 template/create/harden 三处接线未漂移
- 校验关键模板占位符仍存在
- 通过临时 create / harden 烟雾验证，确认阶段标题、执行门禁句式与 Refs 未失联

Usage:
    python check_shared_replacement_consistency.py
    python check_shared_replacement_consistency.py --keep-temp
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

sys.path.insert(0, str(Path(__file__).parent))
from utils import ExecutionReport, script_error_handler, setup_encoding  # noqa: E402

SCRIPT_DIR = Path(__file__).parent
ROOT_DIR = SCRIPT_DIR.parent
CREATE_SCRIPT = SCRIPT_DIR / "create_package.py"
HARDEN_SCRIPT = SCRIPT_DIR / "harden_package.py"

FILES_TO_CHECK = {
    "shared": SCRIPT_DIR / "execution_ssot_text.py",
    "create": SCRIPT_DIR / "create_package.py",
    "harden": SCRIPT_DIR / "harden_package.py",
    "template": ROOT_DIR / "helloagents-v8-templates" / "planv2-output-task-template.md",
}

DOC_FILES_TO_CHECK = {
    "tooling": ROOT_DIR / "references" / "tooling.md",
    "reviewer_route": ROOT_DIR / "vendor" / "review-general-sop" / "SKILL.md",
    "default_exec": ROOT_DIR / "references" / "modes" / "default-exec.md",
    "fixture_readme": ROOT_DIR / "examples" / "status-sync-fixture-workspace" / "README.md",
}

REQUIRED_TEXTS = {
    "shared": [
        "PROTOTYPE_STAGE_TITLE_ZH =",
        "def build_execution_gate_copy(",
        "def build_acceptance_stage_copy(",
    ],
    "create": [
        "build_execution_gate_copy",
        "build_acceptance_stage_copy",
        '"[阶段B标题]"',
        '"[阶段C标题]"',
        '"[执行门禁标题]"',
        '"[执行门禁描述]"',
        '"[阶段D标题]"',
    ],
    "harden": [
        "build_execution_gate_copy",
        "build_acceptance_stage_copy",
        "PROTOTYPE_STAGE_TITLE_ZH",
        "execution_gate_copy['stage_title']",
        "execution_gate_copy['section_title']",
        'acceptance_stage_copy["stage_title"]',
    ],
    "template": [
        "[阶段B标题]",
        "[阶段C标题]",
        "[执行门禁标题]",
        "[执行门禁描述]",
        "[阶段D标题]",
        "[阶段D任务标题]",
        "[阶段D任务描述]",
    ],
}

DOC_REQUIRED_TEXTS = {
    "tooling": [
        "若用户显式设置 `HA_MULTI_AGENT=off`",
        "仅当用户未禁用 `multi_agent`、且当前阶段预期使用子代理",
    ],
    "reviewer_route": [
        "应由上游角色路由层直接命中 `hello-auditkit`",
        "若仍误进入本技能链路，立即停止",
    ],
    "default_exec": [
        "若 `prototype_intent=NOT_REQUIRED`，按 `references/state.md` 的阶段别名映射理解",
        "完整口径“阶段 C / 阶段 D”应按裁剪视图理解为“阶段 B / 阶段 C”",
    ],
    "fixture_readme": [
        "仅用于对比标题级导出结构，不作为状态同步输入",
        "可直接配合同步脚本演练",
    ],
}

SMOKE_CASES = [
    {
        "name": "required_standard",
        "prototype_intent": "REQUIRED",
        "prototype_delivery": "HTML",
        "prototype_framework_sync": "NA",
        "prototype_workspace_dir": "deliverables/prototype/html-app",
        "prototype_output_dir": "deliverables/prototype/export",
        "acceptance_mode": "STANDARD",
        "expect_create": [
            "## 2. 阶段 B：原型专项澄清/冻结/放行（按需）",
            "## 3. 阶段 C：正式并行开发",
            "### 3.1 冻结正式研发契约与执行门禁",
            "## 4. 阶段 D：跨角色 UAT、Release Gate 与主代理收口",
        ],
        "expect_harden": [
            "## 2. 阶段 B：原型专项澄清/冻结/放行（按需）",
            "## 3. 阶段 C：正式并行开发",
            "### 3.1 冻结正式研发契约与执行门禁",
            "## 4. 阶段 D：跨角色 UAT、Release Gate 与主代理收口",
            "Refs:",
        ],
    },
    {
        "name": "required_code_quality",
        "prototype_intent": "REQUIRED",
        "prototype_delivery": "HTML",
        "prototype_framework_sync": "NA",
        "prototype_workspace_dir": "deliverables/prototype/html-app",
        "prototype_output_dir": "deliverables/prototype/export",
        "acceptance_mode": "CODE_QUALITY_ONLY",
        "expect_create": [
            "## 2. 阶段 B：原型专项澄清/冻结/放行（按需）",
            "## 4. 阶段 D：代码质量验收与主代理收口（线上联调后置）",
            "### 4.1 代码质量验收与主代理收口",
        ],
        "expect_harden": [
            "## 2. 阶段 B：原型专项澄清/冻结/放行（按需）",
            "## 4. 阶段 D：代码质量验收与主代理收口（线上联调后置）",
            "### 4.1 代码质量验收与主代理收口",
            "Refs:",
        ],
    },
    {
        "name": "not_required_standard",
        "prototype_intent": "NOT_REQUIRED",
        "acceptance_mode": "STANDARD",
        "expect_create": [
            "## 2. 阶段 B：正式并行开发",
            "### 2.1 冻结正式研发契约与执行门禁",
            "## 3. 阶段 C：跨角色 UAT、Release Gate 与主代理收口",
        ],
        "expect_harden": [
            "## 2. 阶段 B：正式并行开发",
            "### 2.1 冻结正式研发契约与执行门禁",
            "## 3. 阶段 C：跨角色 UAT、Release Gate 与主代理收口",
            "Refs:",
        ],
    },
    {
        "name": "not_required_code_quality",
        "prototype_intent": "NOT_REQUIRED",
        "acceptance_mode": "CODE_QUALITY_ONLY",
        "expect_create": [
            "## 3. 阶段 C：代码质量验收与主代理收口（线上联调后置）",
            "### 3.1 代码质量验收与主代理收口",
        ],
        "expect_harden": [
            "## 3. 阶段 C：代码质量验收与主代理收口（线上联调后置）",
            "### 3.1 代码质量验收与主代理收口",
            "Refs:",
        ],
    },
]


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _assert_contains(content: str, needles: list[str], label: str) -> None:
    missing = [needle for needle in needles if needle not in content]
    if missing:
        raise AssertionError(f"{label} 缺少关键文本: {missing}")


def _run_python(*args: str) -> None:
    result = subprocess.run(
        [sys.executable, *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode == 0:
        return
    details = (result.stderr or result.stdout or "").strip()
    if len(details) > 1200:
        details = details[:1200] + "..."
    raise RuntimeError(f"命令失败: {' '.join(args)}\n{details}")


def _latest_package(plan_v2_dir: Path) -> Path:
    packages = sorted(plan_v2_dir.iterdir(), key=lambda path: path.stat().st_mtime, reverse=True)
    if not packages:
        raise FileNotFoundError(f"未生成方案包: {plan_v2_dir}")
    return packages[0]


def _smoke_case(base_dir: Path, case: dict[str, object]) -> None:
    create_args = [
        str(CREATE_SCRIPT),
        f"ssot-check-{case['name']}",
        "--path",
        str(base_dir),
        "--plan-version",
        "v2",
        "--prototype-intent",
        str(case["prototype_intent"]),
        "--acceptance-mode",
        str(case["acceptance_mode"]),
    ]
    if case.get("prototype_delivery"):
        create_args.extend(["--prototype-delivery", str(case["prototype_delivery"])])
    if case.get("prototype_framework_sync"):
        create_args.extend(["--prototype-framework-sync", str(case["prototype_framework_sync"])])
    if case.get("prototype_workspace_dir"):
        create_args.extend(["--prototype-workspace-dir", str(case["prototype_workspace_dir"])])
    if case.get("prototype_output_dir"):
        create_args.extend(["--prototype-output-dir", str(case["prototype_output_dir"])])
    _run_python(*create_args)
    package_dir = _latest_package(base_dir / "helloagents" / "plan_v2")
    create_task = _read_text(package_dir / "outputs" / "task.md")
    _assert_contains(create_task, list(case["expect_create"]), f"create smoke {case['name']}")

    _run_python(str(HARDEN_SCRIPT), "--path", str(base_dir), package_dir.name)
    harden_task = _read_text(package_dir / "outputs" / "task.md")
    _assert_contains(harden_task, list(case["expect_harden"]), f"harden smoke {case['name']}")


def _check_static_bindings(report: ExecutionReport) -> None:
    for label, path in FILES_TO_CHECK.items():
        content = _read_text(path)
        _assert_contains(content, REQUIRED_TEXTS[label], label)
        report.mark_completed(f"检查 {path.name}", str(path), "确认关键共享文案与占位符仍存在")
    for label, path in DOC_FILES_TO_CHECK.items():
        content = _read_text(path)
        _assert_contains(content, DOC_REQUIRED_TEXTS[label], label)
        report.mark_completed(f"检查 {path.name} 文档门禁", str(path), "确认关键降级/路由/示例口径未漂移")


def _check_smoke_cases(report: ExecutionReport, keep_temp: bool) -> None:
    temp_root = Path(tempfile.mkdtemp(prefix="ha_stage_consistency_"))
    try:
        for case in SMOKE_CASES:
            case_dir = temp_root / str(case["name"])
            case_dir.mkdir(parents=True, exist_ok=True)
            _smoke_case(case_dir, case)
            report.mark_completed(
                f"烟雾验证 {case['name']}",
                str(case_dir),
                "检查 create/harden 后阶段标题、门禁句式与 Refs 均正常",
            )
    finally:
        if keep_temp:
            report.set_context(temp_root=str(temp_root))
        else:
            shutil.rmtree(temp_root, ignore_errors=True)


@script_error_handler
def main() -> None:
    setup_encoding()
    parser = argparse.ArgumentParser(description="共享替换表一致性自检")
    parser.add_argument("--keep-temp", action="store_true", help="保留临时烟雾目录，便于手工检查")
    args = parser.parse_args()

    report = ExecutionReport("check_shared_replacement_consistency")
    report.set_context(root_dir=str(ROOT_DIR), keep_temp=args.keep_temp)

    _check_static_bindings(report)
    _check_smoke_cases(report, keep_temp=args.keep_temp)

    report.mark_success("共享替换表一致性校验通过")
    report.print_report()


if __name__ == "__main__":
    main()
