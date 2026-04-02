#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HelloAgents_v7 一键安装脚本（Windows/跨平台通用）

功能：
- 检测 %USERPROFILE%/.codex/config.toml（或 CODEX_HOME/config.toml）是否存在；不存在则报错退出。
- 将本技能 examples/agents/*.toml 复制到 ~/.codex/agents/helloagents_v7/（避免覆盖你现有的 agents/*.toml）。
- 兼容说明：主技能 frontmatter 名称为 `helloagents-v7`，但 agents 安装目录仍保留 `helloagents_v7` 作为路径名。
- 固化“子代理”模型：默认把除 default 外的 role 配置写入 `model = "gpt-5.3-codex"`（可通过参数覆盖）。
- 更新 config.toml：
  - 替换（或新增）HelloAgents multi_agent roles 区块为 v7 版本，并指向新的 config_file 路径。
  - 更新 developer_instructions 中的 HelloAgents_v7 口径为 HelloAgents_v7，并补充 lane 并行提示（若可定位到对应段落）。

安全策略：
- 对 config.toml 做带时间戳的备份。
- 仅做最小必要的文本级修改，尽量保留你原 config.toml 的其他配置与注释。
"""

from __future__ import annotations

import argparse
import datetime as _dt
import os
import re
import shutil
import sys
from pathlib import Path


def _now_tag() -> str:
    return _dt.datetime.now().strftime("%Y%m%d_%H%M%S")


def _detect_codex_home(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_home = os.environ.get("CODEX_HOME")
    if env_home:
        return Path(env_home).expanduser().resolve()
    return (Path.home() / ".codex").resolve()


def _read_text(path: Path) -> tuple[str, str]:
    raw = path.read_text(encoding="utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    # 统一内部处理为 \n，写回时再恢复原换行风格
    return raw.replace("\r\n", "\n"), newline


def _write_text(path: Path, text: str, newline: str) -> None:
    if newline != "\n":
        text = text.replace("\n", newline)
    path.write_text(text, encoding="utf-8")


def _backup_file(path: Path, tag: str, dry_run: bool) -> Path:
    backup_path = path.with_name(path.name + f".bak.{tag}")
    if not dry_run:
        shutil.copy2(path, backup_path)
    return backup_path


def _set_sub_agent_model(role_toml: str, model: str) -> str:
    # 只固化“子代理”：如果文件里已经有非注释的 model=，则覆盖；否则尝试在占位注释后插入。
    lines = role_toml.splitlines()
    has_model_line = any(re.match(r'^\s*model\s*=\s*".*"\s*$', ln) for ln in lines)
    if has_model_line:
        return re.sub(r'(?m)^\s*model\s*=\s*".*"\s*$', f'model = "{model}"', role_toml, count=1)

    inserted = False
    out: list[str] = []
    for ln in lines:
        out.append(ln)
        if not inserted and re.match(r'^\s*#\s*model\s*=\s*"<model-id>"\s*$', ln):
            out.append(f'model = "{model}"')
            inserted = True

    if inserted:
        return "\n".join(out) + ("\n" if role_toml.endswith("\n") else "")

    # 兜底：文件没有占位行时，把 model 放到开头注释块后
    idx = 0
    while idx < len(lines) and (lines[idx].strip().startswith("#") or lines[idx].strip() == ""):
        idx += 1
    out2 = lines[:idx] + [f'model = "{model}"', ""] + lines[idx:]
    return "\n".join(out2) + ("\n" if role_toml.endswith("\n") else "")


def _validate_reasoning_effort(effort: str) -> str:
    v = effort.strip()
    if not v:
        raise ValueError("model_reasoning_effort 不能为空")
    allowed = {"low", "medium", "high", "xhigh"}
    if v not in allowed:
        raise ValueError(f"不支持的 model_reasoning_effort：{v!r}（可选：low/medium/high/xhigh）")
    return v


def _set_reasoning_effort(role_toml: str, effort: str) -> str:
    effort = _validate_reasoning_effort(effort)

    lines = role_toml.splitlines()
    has_effort_line = any(re.match(r'^\s*model_reasoning_effort\s*=\s*".*"\s*$', ln) for ln in lines)
    if has_effort_line:
        return re.sub(
            r'(?m)^\s*model_reasoning_effort\s*=\s*".*"\s*$',
            f'model_reasoning_effort = "{effort}"',
            role_toml,
            count=1,
        )

    # 优先插在非注释 model 行后面（若存在）
    inserted = False
    out: list[str] = []
    for ln in lines:
        out.append(ln)
        if (not inserted) and re.match(r'^\s*model\s*=\s*".*"\s*$', ln):
            out.append(f'model_reasoning_effort = "{effort}"')
            inserted = True

    if inserted:
        return "\n".join(out) + ("\n" if role_toml.endswith("\n") else "")

    # 兜底：放到开头注释块后
    idx = 0
    while idx < len(lines) and (lines[idx].strip().startswith("#") or lines[idx].strip() == ""):
        idx += 1
    out2 = lines[:idx] + [f'model_reasoning_effort = "{effort}"', ""] + lines[idx:]
    return "\n".join(out2) + ("\n" if role_toml.endswith("\n") else "")


def _normalize_role_keys(file_stem: str) -> set[str]:
    # 兼容两种习惯：ha-lane-frontend / ha_lane_frontend
    stem = file_stem.strip()
    return {stem, stem.replace("-", "_")}


def _parse_role_kv(items: list[str] | None, *, what: str) -> dict[str, str]:
    out: dict[str, str] = {}
    if not items:
        return out
    for raw in items:
        if "=" not in raw:
            raise ValueError(f"{what} 参数格式错误：{raw!r}（应为 <role>=<value>）")
        role, value = raw.split("=", 1)
        role = role.strip()
        value = value.strip()
        if not role or not value:
            raise ValueError(f"{what} 参数格式错误：{raw!r}（应为 <role>=<value>）")
        out[role] = value
    return out


def _copy_role_files(
    src_dir: Path,
    dst_dir: Path,
    sub_agent_model: str,
    sub_agent_reasoning_effort: str | None,
    role_reasoning_efforts: dict[str, str],
    role_models: dict[str, str],
    dry_run: bool,
) -> list[tuple[Path, Path]]:
    copied: list[tuple[Path, Path]] = []
    dst_dir.mkdir(parents=True, exist_ok=True)
    for src in sorted(src_dir.glob("*.toml")):
        dst = dst_dir / src.name
        txt, newline = _read_text(src)

        # default.toml 视为“主代理可选覆盖”，不强行固化模型；其他 role 统一固化为子代理模型
        if src.name.lower() != "default.toml":
            header = (
                "# 注意：本文件由 HelloAgents_v7 一键安装脚本生成/更新。\n"
                "# 如需修改子代理模型，可编辑下方 model 或重新运行安装脚本。\n"
            )
            if not txt.startswith("# 注意：本文件由 HelloAgents_v7 一键安装脚本生成/更新。"):
                txt = header + "\n" + txt.lstrip("\ufeff")
            # 模型：优先按单角色覆盖，其次按“全部子代理统一覆盖”
            model: str | None = None
            for key in _normalize_role_keys(src.stem):
                if key in role_models:
                    model = role_models[key]
                    break
            if model is None:
                model = sub_agent_model
            txt = _set_sub_agent_model(txt, model)
            # 思考程度：优先按单角色覆盖，其次按“全部子代理统一覆盖”
            effort: str | None = None
            for key in _normalize_role_keys(src.stem):
                if key in role_reasoning_efforts:
                    effort = role_reasoning_efforts[key]
                    break
            if effort is None:
                effort = sub_agent_reasoning_effort
            if effort:
                txt = _set_reasoning_effort(txt, effort)

        if dst.exists():
            _backup_file(dst, _now_tag(), dry_run=dry_run)
        if not dry_run:
            _write_text(dst, txt, newline=newline)
        copied.append((src, dst))
    return copied


def _wizard_choose(prompt: str, options: dict[str, str], *, default: str | None = None) -> str:
    while True:
        print(prompt)
        for k, v in options.items():
            print(f"  {k}) {v}")
        if default is not None:
            raw = input(f"请选择（默认 {default}）：").strip()
            if not raw:
                return default
        else:
            raw = input("请选择：").strip()
        if raw in options:
            return raw
        print("输入无效，请重试。\n")


def _wizard_yes_no(prompt: str, *, default: bool = False) -> bool:
    suffix = "Y/n" if default else "y/N"
    while True:
        raw = input(f"{prompt} ({suffix}): ").strip().lower()
        if not raw:
            return default
        if raw in {"y", "yes"}:
            return True
        if raw in {"n", "no"}:
            return False
        print("输入无效，请输入 y 或 n。\n")


def _wizard_prompt_text(prompt: str, *, default: str | None = None, allow_blank: bool = False) -> str:
    while True:
        if default is not None:
            raw = input(f"{prompt}（默认 {default}）：").strip()
            if not raw:
                return default
        else:
            raw = input(f"{prompt}：").strip()
        if raw:
            return raw
        if allow_blank:
            return ""
        print("输入不能为空，请重试。\n")


def _wizard_prompt_effort(prompt: str, *, allow_blank: bool) -> str:
    while True:
        raw = input(f"{prompt}（可选：low/medium/high/xhigh{'；留空=不改' if allow_blank else ''}）：").strip()
        if not raw and allow_blank:
            return ""
        try:
            return _validate_reasoning_effort(raw)
        except Exception as e:
            print(f"输入无效：{e}\n")


def _build_role_alias_map(src_agents_dir: Path) -> dict[str, str]:
    # 输入别名 -> canonical（下划线）
    role_map: dict[str, str] = {}
    for src in sorted(src_agents_dir.glob("*.toml")):
        if src.name.lower() == "default.toml":
            continue
        stem = src.stem  # hyphen form
        canon = stem.replace("-", "_")
        role_map[stem] = canon
        role_map[canon] = canon
    return role_map


def _run_wizard(src_agents_dir: Path) -> dict[str, object] | None:
    print("==============================================")
    print(" HelloAgents_v7 一键安装 - 交互式向导")
    print("==============================================\n")

    mode = _wizard_choose(
        "请选择模式：",
        {
            "1": "快速安装（默认：子代理 model=gpt-5.3-codex；不改思考程度）",
            "2": "自定义安装（可设置：全局/单角色 模型 + 思考程度）",
            "3": "自定义预演（dry-run，不写文件）",
            "0": "退出",
        },
        default="1",
    )
    if mode == "0":
        return None

    dry_run = mode == "3"
    if mode == "1":
        return {
            "dry_run": dry_run,
            "sub_agent_model": "gpt-5.3-codex",
            "sub_agent_reasoning_effort": None,
            "role_models": {},
            "role_reasoning_efforts": {},
        }

    # 自定义
    sub_agent_model = _wizard_prompt_text("设置所有子代理的 model（留空使用默认）", default="gpt-5.3-codex")
    sub_agent_effort_raw = _wizard_prompt_effort("设置所有子代理的 model_reasoning_effort", allow_blank=True)
    sub_agent_reasoning_effort = sub_agent_effort_raw or None

    role_map = _build_role_alias_map(src_agents_dir)
    print("\n可覆盖的角色（role）列表：")
    for canon in sorted(set(role_map.values())):
        hyphen = canon.replace("_", "-")
        print(f"- {canon}（文件：{hyphen}.toml）")

    role_models: dict[str, str] = {}
    role_reasoning_efforts: dict[str, str] = {}

    if _wizard_yes_no("\n是否为单个角色设置覆盖（model/思考程度）？", default=True):
        while True:
            role_in = input("输入角色名（留空结束）：").strip()
            if not role_in:
                break
            if role_in not in role_map:
                print("未知角色名，请从上方列表中选择（支持下划线/连字符两种写法）。\n")
                continue
            canon = role_map[role_in]
            m = input("  覆盖 model（留空=不改/继承全局）：").strip()
            if m:
                role_models[canon] = m
            e = input("  覆盖 model_reasoning_effort（留空=不改/继承全局）：").strip()
            if e:
                try:
                    role_reasoning_efforts[canon] = _validate_reasoning_effort(e)
                except Exception as ex:
                    print(f"  思考程度无效：{ex}（该项已忽略）")

    print("\n-------- 配置预览 --------")
    print(f"- 子代理 model(全局): {sub_agent_model}")
    print(f"- 子代理 model_reasoning_effort(全局): {sub_agent_reasoning_effort or '(不改)'}")
    print(f"- 单角色 model 覆盖: {role_models or '(无)'}")
    print(f"- 单角色 model_reasoning_effort 覆盖: {role_reasoning_efforts or '(无)'}")
    print(f"- dry-run: {dry_run}")
    print("--------------------------\n")

    if not _wizard_yes_no("确认执行安装？", default=False):
        print("已取消。\n")
        return None

    return {
        "dry_run": dry_run,
        "sub_agent_model": sub_agent_model,
        "sub_agent_reasoning_effort": sub_agent_reasoning_effort,
        "role_models": role_models,
        "role_reasoning_efforts": role_reasoning_efforts,
    }


def _render_roles_block() -> str:
    roles = [
        (
            "monitor",
            "HelloAgents_v7 监控者：等待/轮询/盯盘；只输出进度摘要；禁止写入与跑测试。",
            "agents/helloagents_v7/monitor.toml",
        ),
        (
            "ha_explorer",
            "HelloAgents_v7 只读探索：检索/定位/证据锚点；禁止写入与跑测试。",
            "agents/helloagents_v7/ha-explorer.toml",
        ),
        (
            "ha_explorer_fast",
            "HelloAgents_v7 快速探索：快速锚点核验/引用分布；禁止写入与跑测试。",
            "agents/helloagents_v7/ha-explorer-fast.toml",
        ),
        (
            "ha_explorer_deep",
            "HelloAgents_v7 深度探索：按需深挖关键调用链/权限边界；禁止写入与跑测试。",
            "agents/helloagents_v7/ha-explorer-deep.toml",
        ),
        (
            "ha_reviewer",
            "HelloAgents_v7 审查者：只读审查安全/正确性/测试风险/可维护性。",
            "agents/helloagents_v7/ha-reviewer.toml",
        ),
        (
            "ha_product",
            "HelloAgents_v7 产品决策：目标用户/范围/验收/成功指标；只读输出建议。",
            "agents/helloagents_v7/ha-product.toml",
        ),
        (
            "ha_ui_designer",
            "HelloAgents_v7 UX/UI 决策：用户旅程/交互/状态/文案/视觉规范；只读输出建议。",
            "agents/helloagents_v7/ha-ui-designer.toml",
        ),
        (
            "ha_docs_writer",
            "HelloAgents_v7 文档编排：沉淀 PRD/TDD/TASK 结构化内容并回填 tracks/*；只读输出建议。",
            "agents/helloagents_v7/ha-docs-writer.toml",
        ),
        (
            "ha_test_engineer",
            "HelloAgents_v7 测试守门：补齐 tracks/test/test-plan.md 的测试策略/回归矩阵/阻断风险；只读输出建议。",
            "agents/helloagents_v7/ha-test-engineer.toml",
        ),
        (
            "ha_lane_frontend",
            "HelloAgents_v7 前端 lane：并行实现前端任务；输出最小可合入补丁 + 证据；默认不提交。",
            "agents/helloagents_v7/ha-lane-frontend.toml",
        ),
        (
            "ha_lane_backend",
            "HelloAgents_v7 后端 lane：并行实现后端任务；输出最小可合入补丁 + 证据；默认不提交。",
            "agents/helloagents_v7/ha-lane-backend.toml",
        ),
        (
            "ha_writer_backend",
            "HelloAgents_v7 后端写入者：只按主代理写入包落地；禁止扩范围/改口径/跑测试。",
            "agents/helloagents_v7/ha-writer-backend.toml",
        ),
        (
            "ha_writer_frontend",
            "HelloAgents_v7 前端写入者：只按主代理写入包落地；禁止扩范围/改口径/跑测试。",
            "agents/helloagents_v7/ha-writer-frontend.toml",
        ),
    ]

    buf: list[str] = []
    buf.append("# --- HelloAgents_v7 multi_agent roles (BEGIN) ---")
    for name, desc, cfg in roles:
        buf.append(f"[agents.{name}]")
        buf.append(f'description = "{desc}"')
        buf.append(f'config_file = "{cfg}"')
        buf.append("")
    buf.append("# --- HelloAgents_v7 multi_agent roles (END) ---")
    return "\n".join(buf).rstrip() + "\n"


def _upsert_roles_block(config_text: str) -> str:
    new_block = _render_roles_block()
    pattern = re.compile(
        r"(?ms)^# --- HelloAgents_v7(?:_plus)? multi_agent roles \(BEGIN\) ---\s*$.*?"
        r"^# --- HelloAgents_v7(?:_plus)? multi_agent roles \(END\) ---\s*$"
    )
    if pattern.search(config_text):
        return pattern.sub(new_block.rstrip("\n"), config_text, count=1)

    # 没有标记块：若已存在 agents.* 角色，直接追加会导致 TOML 重复声明报错；这里选择保守失败。
    role_names = [
        "monitor",
        "ha_explorer",
        "ha_explorer_fast",
        "ha_explorer_deep",
        "ha_reviewer",
        "ha_product",
        "ha_ui_designer",
        "ha_docs_writer",
        "ha_test_engineer",
        "ha_lane_frontend",
        "ha_lane_backend",
        "ha_writer_backend",
        "ha_writer_frontend",
    ]
    if re.search(r"(?m)^\\[agents\\.(" + "|".join(map(re.escape, role_names)) + r")\\]\\s*$", config_text):
        raise RuntimeError(
            "检测到 config.toml 已存在 [agents.<role>] 但未找到 HelloAgents 角色标记块。"
            "为避免重复声明导致启动报错，请先手动在角色区块前后加上 marker（见脚本生成的 block），或在 config.toml 中保留旧版/v7 的 BEGIN/END 标记后再运行。"
        )

    # 没有任何 role 且没有 marker：允许直接追加
    sep = "" if config_text.endswith("\n") else "\n"
    return config_text + sep + "\n" + new_block


def _upsert_developer_instructions(config_text: str) -> str:
    m = re.search(r'(?s)(^developer_instructions\s*=\s*"""\n)(.*?)(\n"""\n)', config_text, re.M)
    if not m:
        # 没有 developer_instructions：追加一个最小块（保守，不覆盖用户已有习惯）
        snippet = (
            'developer_instructions = """\n'
            "【强制】multi_agent 自动编排（HelloAgents_v7 口径）：\n"
            "- 前提：`[features].multi_agent=true` 且已配置 roles：`monitor` + `ha_explorer(_fast/_deep)` + "
            "`ha_reviewer/ha_product/ha_ui_designer/ha_docs_writer/ha_test_engineer/ha_lane_frontend/ha_lane_backend/ha_writer_*`。\n"
            "- lane 并行（Plan B）：允许 ha_lane_* 并行实现；主代理独占合入/验收/测试/提交与 SSOT 更新。\n"
            '"""\n'
        )
        sep = "" if config_text.endswith("\n") else "\n"
        return config_text + sep + "\n" + snippet

    prefix, body, suffix = m.group(1), m.group(2), m.group(3)
    updated = body

    # 1) 旧版口径 -> v7（尽量做“可定位”的最小替换）
    updated = updated.replace(
        "【强制】multi_agent 自动编排（HelloAgents_v7 口径）：",
        "【强制】multi_agent 自动编排（HelloAgents_v7 口径）：",
    )

    # 2) 更新 roles 前提行（仅当存在完全匹配时才替换，避免误伤用户自定义文案）
    old_roles_line = (
        "- 前提：`[features].multi_agent=true` 且已配置 roles：`monitor` + `ha_explorer(_fast/_deep)` + "
        "`ha_reviewer/ha_product/ha_ui_designer/ha_writer_*`。"
    )
    old_roles_line_v7 = (
        "- 前提：`[features].multi_agent=true` 且已配置 roles：`monitor` + `ha_explorer(_fast/_deep)` + "
        "`ha_reviewer/ha_product/ha_ui_designer/ha_lane_frontend/ha_lane_backend/ha_writer_*`。"
    )
    new_roles_line = (
        "- 前提：`[features].multi_agent=true` 且已配置 roles：`monitor` + `ha_explorer(_fast/_deep)` + "
        "`ha_reviewer/ha_product/ha_ui_designer/ha_docs_writer/ha_test_engineer/ha_lane_frontend/ha_lane_backend/ha_writer_*`。"
    )
    if old_roles_line in updated:
        updated = updated.replace(old_roles_line, new_roles_line)
    if old_roles_line_v7 in updated:
        updated = updated.replace(old_roles_line_v7, new_roles_line)

    # 3) 补充 lane 并行（Plan B）提示（若不存在则插入到 fan-out 之后）
    lane_hint = (
        "- lane 并行（Plan B）：允许 ha_lane_* 并行实现各自任务；主代理独占合入/验收/测试/提交与 SSOT 更新；"
        "子代理禁止跑测试/构建/回归命令。"
    )
    if "lane 并行（Plan B）" not in updated:
        fanout_line = "- fan-out（推荐）：当主代理要把多个独立子任务并行分配时，优先使用 `spawn_agents_on_csv`（按 CSV 行批量 spawn）。"
        if fanout_line in updated:
            updated = updated.replace(fanout_line, fanout_line + "\n" + lane_hint)
        else:
            updated = updated.rstrip() + "\n" + lane_hint + "\n"

    return config_text[: m.start()] + prefix + updated + suffix + config_text[m.end() :]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

    parser = argparse.ArgumentParser(description="HelloAgents_v7 一键安装脚本")
    parser.add_argument(
        "--wizard",
        action="store_true",
        help="交互式向导（菜单模式）。建议配合 CMD wrapper 双击使用。",
    )
    parser.add_argument("--codex-home", default=None, help="Codex 配置目录（默认: CODEX_HOME 或 ~/.codex）")
    parser.add_argument(
        "--sub-agent-model",
        default="gpt-5.3-codex",
        help='子代理固定模型（默认: "gpt-5.3-codex"）',
    )
    parser.add_argument(
        "--sub-agent-reasoning-effort",
        default="",
        help="子代理统一思考程度（默认: 空=不改；可选：low/medium/high/xhigh）",
    )
    parser.add_argument(
        "--role-reasoning-effort",
        action="append",
        default=[],
        help="单个角色思考程度覆盖（可重复），格式：<role>=<effort>（role 支持下划线或连字符，例如 ha_reviewer / ha-reviewer）",
    )
    parser.add_argument(
        "--role-model",
        action="append",
        default=[],
        help="单个角色模型覆盖（可重复），格式：<role>=<model-id>（role 支持下划线或连字符，例如 ha_reviewer / ha-reviewer）",
    )
    parser.add_argument("--dry-run", action="store_true", help="只打印计划，不写文件")
    args = parser.parse_args()

    codex_home = _detect_codex_home(args.codex_home)
    config_path = codex_home / "config.toml"
    if not config_path.exists():
        print(f"[ERROR] 未找到 config.toml：{config_path}")
        print("请先运行一次 Codex CLI 生成 config.toml，或手动创建后再运行本脚本。")
        return 2

    skill_root = Path(__file__).resolve().parent.parent
    src_agents_dir = skill_root / "examples" / "agents"
    if not src_agents_dir.exists():
        print(f"[ERROR] 未找到 examples/agents：{src_agents_dir}")
        return 3

    if args.wizard:
        wiz = _run_wizard(src_agents_dir)
        if wiz is None:
            return 0
        dry_run = bool(wiz["dry_run"])
        sub_agent_model = str(wiz["sub_agent_model"])
        sub_agent_reasoning_effort = wiz["sub_agent_reasoning_effort"] or None
        role_models = dict(wiz["role_models"])
        role_reasoning_efforts = dict(wiz["role_reasoning_efforts"])
    else:
        dry_run = bool(args.dry_run)
        sub_agent_model = str(args.sub_agent_model)
        sub_agent_reasoning_effort = args.sub_agent_reasoning_effort.strip() or None
        role_models = _parse_role_kv(args.role_model, what="--role-model")
        role_reasoning_efforts = _parse_role_kv(args.role_reasoning_effort, what="--role-reasoning-effort")

    tag = _now_tag()
    backup_path = _backup_file(config_path, tag, dry_run=dry_run)

    dst_agents_dir = codex_home / "agents" / "helloagents_v7"
    copied = _copy_role_files(
        src_dir=src_agents_dir,
        dst_dir=dst_agents_dir,
        sub_agent_model=sub_agent_model,
        sub_agent_reasoning_effort=sub_agent_reasoning_effort,
        role_reasoning_efforts=role_reasoning_efforts,
        role_models=role_models,
        dry_run=dry_run,
    )

    config_text, newline = _read_text(config_path)
    updated = config_text
    updated = _upsert_roles_block(updated)
    updated = _upsert_developer_instructions(updated)

    if updated != config_text:
        if not dry_run:
            _write_text(config_path, updated, newline=newline)

    print("[OK] HelloAgents_v7 安装完成" if not dry_run else "[DRY-RUN] 计划执行完成")
    print(f"- CodexHome: {codex_home}")
    print(f"- config.toml: {config_path}")
    print(f"- config 备份: {backup_path}")
    print(f"- role 目录: {dst_agents_dir}")
    print(f"- 固化子代理模型(默认): {sub_agent_model}")
    if role_models:
        items = ", ".join([f"{k}={v}" for k, v in role_models.items()])
        print(f"- 子代理模型(单角色覆盖): {items}")
    if sub_agent_reasoning_effort:
        print(f"- 子代理思考程度(统一): {sub_agent_reasoning_effort}")
    if role_reasoning_efforts:
        items = ", ".join([f"{k}={v}" for k, v in role_reasoning_efforts.items()])
        print(f"- 子代理思考程度(单角色覆盖): {items}")
    print(f"- 复制/更新 role 文件数: {len(copied)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
