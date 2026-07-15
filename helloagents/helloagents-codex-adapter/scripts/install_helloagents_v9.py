#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HelloAgents v9 - Codex adapter installer（只读检索子代理）。
同步 v9 core 技能 + research agents，并更新 <CODEX_HOME>/config.toml（可选启用 multi_agent + 插入 marker 的 agents 区块）。
"""

from __future__ import annotations

import argparse
import datetime as _dt
import os
import re
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True

ROLE_SPECS: list[tuple[str, str, str]] = [
    ("ha_v9_research_frontend", "HelloAgents v9 前端只读检索：证据锚点 + 需求澄清问题收敛（不写入）。", "agents/helloagents_v9/ha-v9-research-frontend.toml"),
    ("ha_v9_research_backend", "HelloAgents v9 后端只读检索：证据锚点 + 需求澄清问题收敛（不写入）。", "agents/helloagents_v9/ha-v9-research-backend.toml"),
    ("ha_v9_research_docs", "HelloAgents v9 文档只读检索：证据锚点 + 需求澄清问题收敛（不写入）。", "agents/helloagents_v9/ha-v9-research-docs.toml"),
]

ROLE_MARKER_BEGIN = "# --- HelloAgents_v9 research agents (BEGIN) ---"
ROLE_MARKER_END = "# --- HelloAgents_v9 research agents (END) ---"
ROLE_KEYS = {name for name, _, _ in ROLE_SPECS}

class SyncInUseError(RuntimeError):
    def __init__(self, *, label: str, dst_root: Path, staged_root: Path):
        super().__init__(f"{label} 目标目录被占用：{dst_root}")
        self.label = label
        self.dst_root = dst_root
        self.staged_root = staged_root

def _normalize_role_key(raw: str) -> str:
    key = raw.strip().lower().replace("-", "_")
    return {"frontend": "ha_v9_research_frontend", "backend": "ha_v9_research_backend", "docs": "ha_v9_research_docs"}.get(key, key)

def _now_tag() -> str:
    return _dt.datetime.now().strftime("%Y%m%d_%H%M%S")

def _is_windows_in_use_error(exc: BaseException) -> bool:
    winerror = getattr(exc, "winerror", None)
    return isinstance(exc, OSError) and winerror in {5, 32}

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

def _ignore_skill_bundle(_dir: str, names: list[str]) -> set[str]:
    ignored = {
        "__pycache__",
        ".git",
        ".DS_Store",
        ".tmp-validation",
        "_tmp-validation-quarantine",
    }
    return {
        name
        for name in names
        if name in ignored or name.endswith(".pyc") or name.startswith(".tmp-") or name.startswith("_tmp-")
    }

def _copy_tree(src_root: Path, dst_root: Path, dry_run: bool, *, tag: str, label: str) -> tuple[Path, Path]:
    src_root = src_root.resolve()
    dst_root = dst_root.resolve()
    if src_root == dst_root:
        return src_root, dst_root

    dst_root.parent.mkdir(parents=True, exist_ok=True)
    if not dry_run:
        staged_root = dst_root.with_name(dst_root.name + f".staging.{tag}")
        old_root = dst_root.with_name(dst_root.name + f".old.{tag}")
        if staged_root.exists():
            shutil.rmtree(staged_root)
        shutil.copytree(src_root, staged_root, ignore=_ignore_skill_bundle)
        if dst_root.exists():
            try:
                if old_root.exists():
                    shutil.rmtree(old_root)
                dst_root.rename(old_root)
            except OSError as exc:
                if _is_windows_in_use_error(exc):
                    raise SyncInUseError(label=label, dst_root=dst_root, staged_root=staged_root) from exc
                raise
        try:
            staged_root.rename(dst_root)
        except Exception:
            if old_root.exists() and not dst_root.exists():
                try:
                    old_root.rename(dst_root)
                except Exception:
                    pass
            raise
        if old_root.exists():
            try:
                shutil.rmtree(old_root)
            except Exception:
                print(f"[WARN] 无法清理旧目录（可忽略）：{old_root}")
    return src_root, dst_root

def _render_roles_block() -> str:
    lines: list[str] = [ROLE_MARKER_BEGIN]
    for role_key, description, config_file in ROLE_SPECS:
        lines.append(f"[agents.{role_key}]")
        lines.append(f'description = "{description}"')
        lines.append(f'config_file = "{config_file}"')
        lines.append("")
    lines.extend([ROLE_MARKER_END, ""])
    return "\n".join(lines)

def _upsert_roles_block(config_text: str) -> str:
    new_block = _render_roles_block().rstrip("\n")
    marker_pattern = re.compile(
        r"(?ms)^# --- HelloAgents_v9 research agent(?:s)? \(BEGIN\) ---\s*$.*?"
        r"^# --- HelloAgents_v9 research agent(?:s)? \(END\) ---\s*$"
    )
    if marker_pattern.search(config_text):
        return marker_pattern.sub(new_block, config_text, count=1)

    role_names = [name for name, _, _ in ROLE_SPECS]
    if re.search(r"(?m)^\[agents\.(" + "|".join(map(re.escape, role_names)) + r")\]\s*$", config_text):
        raise RuntimeError(
            "检测到 config.toml 已存在 [agents.ha_v9_research_*] 但未找到 marker 区块。"
            "为避免重复声明导致启动报错，请先手动删除旧区块，或把旧区块包裹在 marker 之间再运行安装脚本。"
        )

    sep = "" if config_text.endswith("\n") else "\n"
    return config_text + sep + "\n" + new_block + "\n"

def _upsert_section_key(config_text: str, section: str, key: str, value: str, *, overwrite: bool) -> str:
    pattern = re.compile(rf"(?ms)(^\[{re.escape(section)}\]\s*$)(.*?)(?=^\[|\Z)", re.M)
    match = pattern.search(config_text)
    key_re = re.compile(rf"(?m)^{re.escape(key)}\s*=.*$")
    if match:
        header, body = match.group(1), match.group(2)
        if key_re.search(body):
            if not overwrite:
                return config_text
            body = key_re.sub(f"{key} = {value}", body, count=1)
        else:
            body = body.rstrip("\n") + f"\n{key} = {value}\n"
        return config_text[: match.start()] + header + body + config_text[match.end() :]

    sep = "" if config_text.endswith("\n") else "\n"
    return config_text + sep + f"\n[{section}]\n{key} = {value}\n"

def _upsert_multi_agent_settings(config_text: str, *, enable_multi_agent: bool) -> str:
    if not enable_multi_agent:
        return config_text
    updated = _upsert_section_key(config_text, "features", "multi_agent", "true", overwrite=True)
    updated = _upsert_section_key(updated, "agents", "max_depth", "1", overwrite=False)
    updated = _upsert_section_key(updated, "agents", "max_threads", "3", overwrite=False)
    return updated

def _set_role_model(role_toml: str, model: str) -> str:
    if not model.strip():
        raise ValueError("model 不能为空")
    if re.search(r'(?m)^\s*model\s*=\s*".*"\s*$', role_toml):
        return re.sub(r'(?m)^\s*model\s*=\s*".*"\s*$', f'model = "{model}"', role_toml, count=1)
    return f'model = "{model}"\n' + role_toml

def _validate_reasoning_effort(effort: str) -> str:
    v = effort.strip()
    if not v:
        raise ValueError("model_reasoning_effort 不能为空")
    allowed = {"low", "medium", "high", "xhigh"}
    if v not in allowed:
        raise ValueError(f"不支持的 model_reasoning_effort：{v!r}（可选：low/medium/high/xhigh）")
    return v

def _set_role_reasoning_effort(role_toml: str, effort: str) -> str:
    effort = _validate_reasoning_effort(effort)
    if re.search(r'(?m)^\s*model_reasoning_effort\s*=\s*".*"\s*$', role_toml):
        return re.sub(
            r'(?m)^\s*model_reasoning_effort\s*=\s*".*"\s*$',
            f'model_reasoning_effort = "{effort}"',
            role_toml,
            count=1,
        )
    return f'model_reasoning_effort = "{effort}"\n' + role_toml

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HelloAgents v9 - Codex adapter installer（只读检索子代理）")
    parser.add_argument(
        "--wizard",
        action="store_true",
        help="交互式向导（菜单模式）。建议配合 CMD wrapper 双击使用。",
    )
    parser.add_argument(
        "--codex-home",
        default="",
        help="Codex 配置目录（默认: CODEX_HOME 或用户主目录下的 .codex）",
    )
    parser.add_argument(
        "--no-skill-sync",
        action="store_true",
        help="不覆盖 <CODEX_HOME>/skills/helloagents（适合在 Codex 运行中更新 config/agents，避免 WinError 32 文件占用）",
    )
    parser.add_argument(
        "--enable-multi-agent",
        action="store_true",
        help="写入 [features].multi_agent=true（并设置 agents.max_depth=1、agents.max_threads=3；默认不修改）。",
    )
    parser.add_argument(
        "--no-multi-agent",
        action="store_true",
        help="兼容旧参数（已废弃）：默认不会修改 [features].multi_agent；如需启用请用 --enable-multi-agent。",
    )
    parser.add_argument(
        "--sub-agent-model",
        default="gpt-5.3-codex",
        help='只读检索子代理统一模型（默认: "gpt-5.3-codex"）',
    )
    parser.add_argument(
        "--sub-agent-reasoning-effort",
        default="",
        help="只读检索子代理统一 model_reasoning_effort 覆盖（可选：low/medium/high/xhigh）",
    )
    parser.add_argument(
        "--role-model",
        action="append",
        default=[],
        help="单角色模型覆盖（可重复），格式：<role>=<model-id>（role 支持下划线或连字符，如 frontend/backend/docs）",
    )
    parser.add_argument(
        "--role-reasoning-effort",
        action="append",
        default=[],
        help="单角色思考强度覆盖（可重复），格式：<role>=<effort>（low/medium/high/xhigh；role 支持下划线或连字符）",
    )
    parser.add_argument("--dry-run", action="store_true", help="只打印计划，不写文件")
    return parser.parse_args()

def main() -> int:
    args = _parse_args()
    if args.wizard:
        try:
            from _wizard_v9 import run_wizard
        except Exception as exc:
            print(f"[ERROR] 无法加载交互式向导模块：{exc}")
            return 3
        wiz = run_wizard()
        if wiz is None:
            return 0
        args.dry_run = bool(wiz.dry_run)
        args.no_skill_sync = not bool(wiz.sync_core_skill)
        args.sub_agent_model = str(wiz.sub_agent_model)
        args.sub_agent_reasoning_effort = str(wiz.sub_agent_reasoning_effort or "")
        args.role_model = [f"{k}={v}" for k, v in wiz.role_models.items()]
        args.role_reasoning_effort = [f"{k}={v}" for k, v in wiz.role_reasoning_efforts.items()]
    codex_home = _detect_codex_home(args.codex_home.strip() or None)
    config_path = codex_home / "config.toml"
    if not config_path.exists():
        print(f"[ERROR] 未找到 Codex 配置文件：{config_path}")
        print("[HINT] 请确认 CODEX_HOME 或使用 --codex-home 指定。")
        return 2

    installer_path = Path(__file__).resolve()
    adapter_root = installer_path.parent.parent
    core_root = adapter_root.parent
    examples_root = adapter_root / "examples"

    src_skill_root = core_root
    dst_skill_root = codex_home / "skills" / "helloagents"

    src_agents_root = examples_root / "agents"
    dst_agents_root = codex_home / "agents" / "helloagents_v9"
    tag = _now_tag()
    print("[PLAN] 将执行以下操作：")
    skill_sync_note = "（跳过）" if args.no_skill_sync else ""
    print(f"- 同步 v9 core 技能：{src_skill_root} -> {dst_skill_root}{skill_sync_note}")
    print(f"- 同步 v9 只读子代理：{src_agents_root} -> {dst_agents_root}")
    print(f"- 更新 config.toml：{config_path}")
    if args.dry_run:
        print("- dry-run 模式：不写入文件")
        return 0
    backup_path = _backup_file(config_path, tag=tag, dry_run=args.dry_run)
    print(f"[OK] 已备份 config.toml：{backup_path}")
    try:
        _copy_tree(src_agents_root, dst_agents_root, dry_run=args.dry_run, tag=tag, label="v9 只读子代理")
    except SyncInUseError as exc:
        print(f"[ERROR] {exc}")
        print(f"[ERROR] 已把新版本拷贝到：{exc.staged_root}")
        print("[HINT] 请关闭占用该目录的进程后重试安装。")
        return 5
    config_text, newline = _read_text(config_path)
    if args.enable_multi_agent and args.no_multi_agent:
        raise SystemExit("参数冲突：--enable-multi-agent 与 --no-multi-agent 不能同时使用")
    enable_multi_agent = bool(args.enable_multi_agent)
    updated = _upsert_multi_agent_settings(config_text, enable_multi_agent=enable_multi_agent)
    updated = _upsert_roles_block(updated)
    from _dev_instructions_v9 import upsert_developer_instructions
    updated = upsert_developer_instructions(updated)
    _write_text(config_path, updated, newline)
    print("[OK] 已更新 config.toml（含角色区块与可选 multi_agent 设置）。")
    role_model_overrides: dict[str, str] = {}
    for item in args.role_model:
        role_raw, sep, model = item.partition("=")
        if not sep:
            raise ValueError(f"--role-model 需要 <role>=<model-id>，收到：{item!r}")
        role_key = _normalize_role_key(role_raw)
        if role_key not in ROLE_KEYS:
            raise ValueError(f"未知 role：{role_raw!r}（可选：{', '.join(sorted(ROLE_KEYS))} 或 frontend/backend/docs）")
        role_model_overrides[role_key] = model.strip()
    role_effort_overrides: dict[str, str] = {}
    for item in args.role_reasoning_effort:
        role_raw, sep, effort = item.partition("=")
        if not sep:
            raise ValueError(f"--role-reasoning-effort 需要 <role>=<effort>，收到：{item!r}")
        role_key = _normalize_role_key(role_raw)
        if role_key not in ROLE_KEYS:
            raise ValueError(f"未知 role：{role_raw!r}（可选：{', '.join(sorted(ROLE_KEYS))} 或 frontend/backend/docs）")
        role_effort_overrides[role_key] = _validate_reasoning_effort(effort)
    for role_key, _, config_file in ROLE_SPECS:
        role_file_path = dst_agents_root / Path(config_file).name
        role_toml = role_file_path.read_text(encoding="utf-8")
        role_toml = _set_role_model(role_toml, role_model_overrides.get(role_key, args.sub_agent_model))
        if args.sub_agent_reasoning_effort.strip():
            role_toml = _set_role_reasoning_effort(role_toml, args.sub_agent_reasoning_effort)
        if role_key in role_effort_overrides:
            role_toml = _set_role_reasoning_effort(role_toml, role_effort_overrides[role_key])
        role_file_path.write_text(role_toml, encoding="utf-8")
        print(f"[OK] 已写入角色文件：{role_file_path}")
    skill_sync_failed = False
    if not args.no_skill_sync:
        try:
            _copy_tree(src_skill_root, dst_skill_root, dry_run=args.dry_run, tag=tag, label="v9 core 技能")
        except SyncInUseError as exc:
            skill_sync_failed = True
            print(f"[WARN] {exc}")
            print(f"[WARN] 已把新版本拷贝到：{exc.staged_root}")
            print("[HINT] 这是 Windows 的文件占用/权限限制（常见：WinError 5/32）。")
            print("[HINT] 请关闭所有正在运行的 Codex CLI（包括当前窗口）后重试安装；或先用 --no-skill-sync 完成配置更新。")
    print("[DONE] HelloAgents v9 adapter 安装完成。")
    print("[TIP] v9 并行仍建议用“多会话 + ledger/write_scope”；只读检索子代理仅用于提速证据与需求收敛。")
    if skill_sync_failed:
        return 4
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
