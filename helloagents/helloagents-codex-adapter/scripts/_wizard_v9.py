#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HelloAgents v9 - Codex adapter installer wizard（交互式向导）。

说明：
- 该模块只负责“菜单交互 + 参数收敛”，不做任何文件读写。
- 由 install_helloagents_v9.py 在 --wizard 模式下调用。
"""

from __future__ import annotations

from dataclasses import dataclass


_ROLE_KEYS = {
    "ha_v9_research_frontend",
    "ha_v9_research_backend",
    "ha_v9_research_docs",
}


def _normalize_role_key(raw: str) -> str:
    key = raw.strip().lower().replace("-", "_")
    return {
        "frontend": "ha_v9_research_frontend",
        "backend": "ha_v9_research_backend",
        "docs": "ha_v9_research_docs",
    }.get(key, key)


def _validate_reasoning_effort(effort: str) -> str:
    v = effort.strip()
    if not v:
        raise ValueError("model_reasoning_effort 不能为空")
    allowed = {"low", "medium", "high", "xhigh"}
    if v not in allowed:
        raise ValueError(f"不支持的 model_reasoning_effort：{v!r}（可选：low/medium/high/xhigh）")
    return v


def _wizard_choose(prompt: str, options: dict[str, str], *, default: str | None = None) -> str:
    print(prompt)
    for k, v in options.items():
        print(f"  {k}) {v}")
    suffix = f"（默认 {default}）" if default else ""
    while True:
        choice = input(f"请选择{suffix}：").strip()
        if not choice and default is not None:
            return default
        if choice in options:
            return choice
        print("输入无效，请重试。\n")


def _wizard_yes_no(prompt: str, *, default: bool = False) -> bool:
    default_str = "Y/n" if default else "y/N"
    while True:
        raw = input(f"{prompt} [{default_str}] ").strip().lower()
        if not raw:
            return default
        if raw in {"y", "yes"}:
            return True
        if raw in {"n", "no"}:
            return False
        print("请输入 y 或 n。\n")


def _wizard_prompt_text(prompt: str, *, default: str | None = None, allow_blank: bool = False) -> str:
    suffix = f"（默认: {default}）" if default else ""
    while True:
        v = input(f"{prompt}{suffix}：").strip()
        if not v and default is not None:
            return default
        if v or allow_blank:
            return v
        print("输入不能为空。\n")


def _wizard_prompt_effort(prompt: str, *, allow_blank: bool) -> str:
    while True:
        v = input(f"{prompt}（low/medium/high/xhigh{'，留空=不改' if allow_blank else ''}）：").strip()
        if allow_blank and not v:
            return ""
        try:
            return _validate_reasoning_effort(v)
        except Exception as exc:
            print(f"无效：{exc}\n")


@dataclass(frozen=True)
class WizardResult:
    dry_run: bool
    sync_core_skill: bool
    sub_agent_model: str
    sub_agent_reasoning_effort: str | None
    role_models: dict[str, str]
    role_reasoning_efforts: dict[str, str]


def run_wizard() -> WizardResult | None:
    print("==============================================")
    print(" HelloAgents v9 一键安装 - 交互式向导")
    print("==============================================\n")

    mode = _wizard_choose(
        "请选择模式：",
        {
            "1": "快速安装（默认：子代理 model=gpt-5.3-codex；不改思考强度）",
            "2": "自定义安装（可设置：全局/单角色 模型 + 思考强度）",
            "3": "自定义预演（dry-run，不写文件）",
            "0": "退出",
        },
        default="1",
    )
    if mode == "0":
        return None

    dry_run = mode == "3"
    sync_core_skill = _wizard_yes_no(
        "是否同步 v9 core 技能到 <CODEX_HOME>/skills/helloagents（会覆盖旧文件）？\n"
        "提示：若你正在 Codex CLI 内运行安装脚本，Windows 可能因文件占用报 WinError 32，建议选 n。",
        default=True,
    )
    if mode == "1":
        return WizardResult(
            dry_run=dry_run,
            sync_core_skill=sync_core_skill,
            sub_agent_model="gpt-5.3-codex",
            sub_agent_reasoning_effort=None,
            role_models={},
            role_reasoning_efforts={},
        )

    sub_agent_model = _wizard_prompt_text("设置所有子代理的 model（留空使用默认）", default="gpt-5.3-codex")
    sub_agent_effort_raw = _wizard_prompt_effort("设置所有子代理的 model_reasoning_effort", allow_blank=True)
    sub_agent_reasoning_effort = sub_agent_effort_raw or None

    print("\n可覆盖的角色（role）列表：")
    print("- ha_v9_research_frontend（别名：frontend）")
    print("- ha_v9_research_backend（别名：backend）")
    print("- ha_v9_research_docs（别名：docs）")

    role_models: dict[str, str] = {}
    role_reasoning_efforts: dict[str, str] = {}

    if _wizard_yes_no("\n是否为单个角色设置覆盖（model/思考强度）？", default=True):
        while True:
            role_in = input("输入角色名（留空结束）：").strip()
            if not role_in:
                break
            role_key = _normalize_role_key(role_in)
            if role_key not in _ROLE_KEYS:
                print("未知角色名，请从上方列表中选择（支持下划线/连字符/别名）。\n")
                continue
            model = input("  覆盖 model（留空=不改/继承全局）：").strip()
            if model:
                role_models[role_key] = model
            effort = input("  覆盖 model_reasoning_effort（留空=不改/继承全局）：").strip()
            if effort:
                try:
                    role_reasoning_efforts[role_key] = _validate_reasoning_effort(effort)
                except Exception as exc:
                    print(f"  思考强度无效：{exc}（该项已忽略）")

    print("\n-------- 配置预览 --------")
    print(f"- 子代理 model(全局): {sub_agent_model}")
    print(f"- 子代理 model_reasoning_effort(全局): {sub_agent_reasoning_effort or '(不改)'}")
    print(f"- 单角色 model 覆盖: {role_models or '(无)'}")
    print(f"- 单角色 model_reasoning_effort 覆盖: {role_reasoning_efforts or '(无)'}")
    print(f"- 同步 v9 core 技能: {sync_core_skill}")
    print(f"- dry-run: {dry_run}")
    print("--------------------------\n")

    if not _wizard_yes_no("确认执行安装？", default=False):
        print("已取消。\n")
        return None

    return WizardResult(
        dry_run=dry_run,
        sync_core_skill=sync_core_skill,
        sub_agent_model=sub_agent_model,
        sub_agent_reasoning_effort=sub_agent_reasoning_effort,
        role_models=role_models,
        role_reasoning_efforts=role_reasoning_efforts,
    )
