#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import re
import sys
import json
try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    import tomli as tomllib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Set, Tuple, Any


META_LINE_RE = re.compile(r"^>\s*\*\*@(?P<key>[a-zA-Z0-9_]+):\*\*\s*(?P<value>.*)\s*$")

DELIVERY_INTENTS = {"FULLSTACK", "FRONTEND_ONLY", "BACKEND_ONLY"}
PROTOTYPE_MODES = {"SEPARATE", "FRONTEND_AS_PROTOTYPE", "SKIP"}
FRONTEND_STACKS = {"AUTO", "VUE", "UNKNOWN"}
BACKEND_STACKS = {"AUTO", "JAVA", "UNKNOWN"}
INTEGRATION_PROFILES = {"MINIMAL_REQUIRED", "STANDARD"}
PLAN_TOPOLOGIES = {"FLAT", "TREE"}
PACKAGE_SIZE_MODES = {"DEFAULT", "SMALL"}
PHASE_ORDER: Tuple[str, ...] = ("A", "B", "C", "D", "E", "F", "G", "H")
PHASES: Set[str] = set(PHASE_ORDER)
PHASE_RANK: Dict[str, int] = {p: i for i, p in enumerate(PHASE_ORDER)}

SKILL_BINDING_KEYS: Tuple[str, ...] = (
    "SKILL_BINDINGS_PRODUCT",
    "SKILL_BINDINGS_UI",
    "SKILL_BINDINGS_FRONTEND",
    "SKILL_BINDINGS_BACKEND",
    "SKILL_BINDINGS_INTEGRATION",
    "SKILL_BINDINGS_TEST_FRONTEND",
    "SKILL_BINDINGS_TEST_BACKEND",
    "SKILL_BINDINGS_TEST_INTEGRATION",
)

SKILL_BINDINGS_CONFIG_BANNED: Set[str] = {"hello-auditkit", "helloagents-v9-hello-auditkit"}

SKILL_BINDINGS_DESCRIPTIONS: Dict[str, str] = {
    "helloagents-v9-prd-generator": "生成/完善 PRD（结构化输出，粘贴到 tracks/product/prd.md）",
    "helloagents-v9-ui-ux-pro-max": "离线 UI/UX 设计系统：色板/字体/动效/无障碍/栈指南",
    "helloagents-v9-review-general-sop": "通用总审查（只读）：安全/正确性/回归风险/契约漂移",
    "helloagents-v9-review-vue-frontend-sop": "只读自检：交互可测性/回归风险",
    "helloagents-v9-vue-testing-best-practices": "Vitest/Vue Test Utils/Playwright",
    "helloagents-v9-java-springboot-sop": "后端实现 SOP：分层定位→契约对齐→最小改动→验证回归",
    "helloagents-v9-review-java-backend-sop": "只读自检：类型安全/兼容性/回归风险",
}


def configure_utf8_io() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify_feature(feature: str) -> str:
    value = (feature or "").strip().lower()
    value = re.sub(r"\s+", "-", value)
    value = re.sub(r"[^a-z0-9_-]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")
    return value or "feature"


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str, overwrite: bool = False) -> None:
    if path.exists() and not overwrite:
        return
    ensure_dir(path.parent)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def normalize_phase(raw: str | None, *, default: str = "H") -> str:
    value = (raw or "").strip().upper()
    if not value:
        value = default
    if value not in PHASES:
        supported = ", ".join(PHASE_ORDER)
        raise ValueError(f"非法 @phase：{value}（仅支持 {supported}）")
    return value


def phase_gte(phase: str, threshold: str) -> bool:
    return PHASE_RANK[phase] >= PHASE_RANK[threshold]


def parse_requirement_score(raw: str | None) -> float | None:
    value = (raw or "").strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError as e:
        raise ValueError(f"非法 @requirement_score：{raw}") from e


def normalize_integration_profile(raw: str | None, *, default: str = "STANDARD") -> str:
    value = (raw or "").strip().upper()
    if not value:
        return default
    if value not in INTEGRATION_PROFILES:
        allowed = ", ".join(sorted(INTEGRATION_PROFILES))
        raise ValueError(f"非法 @integration_profile：{value}（仅支持 {allowed}）")
    return value


def normalize_plan_topology(raw: str | None, *, default: str = "FLAT") -> str:
    value = (raw or "").strip().upper()
    if not value:
        return default
    if value not in PLAN_TOPOLOGIES:
        allowed = ", ".join(sorted(PLAN_TOPOLOGIES))
        raise ValueError(f"非法 @plan_topology：{value}（仅支持 {allowed}）")
    return value


def normalize_package_size_mode(raw: str | None, *, default: str = "DEFAULT") -> str:
    value = (raw or "").strip().upper()
    if not value:
        return default
    if value not in PACKAGE_SIZE_MODES:
        allowed = ", ".join(sorted(PACKAGE_SIZE_MODES))
        raise ValueError(f"非法 @package_size_mode：{value}（仅支持 {allowed}）")
    return value


def effective_integration_profile(meta: Dict[str, str]) -> str:
    # legacy 兼容：存量包缺省视为 STANDARD（不改变历史行为）
    return normalize_integration_profile(meta.get("integration_profile"), default="STANDARD")


def effective_plan_topology(meta: Dict[str, str]) -> str:
    return normalize_plan_topology(meta.get("plan_topology"), default="FLAT")


def effective_package_size_mode(meta: Dict[str, str]) -> str:
    return normalize_package_size_mode(meta.get("package_size_mode"), default="DEFAULT")


def load_template(template_dir: Path, name: str) -> str:
    return read_text(template_dir / name)


def render_template(text: str, replacements: Dict[str, str]) -> str:
    rendered = text
    for key, value in replacements.items():
        rendered = rendered.replace("{{" + key + "}}", value)
    return rendered


def parse_manifest_meta(manifest_text: str) -> Dict[str, str]:
    meta: Dict[str, str] = {}
    for line in (manifest_text or "").splitlines():
        m = META_LINE_RE.match(line.strip())
        if not m:
            continue
        meta[m.group("key")] = (m.group("value") or "").strip()
    return meta


def resolve_package_path(project_root: Path, package_arg: str | None) -> Path:
    plan_root = project_root / "helloagents" / "plan"
    if package_arg:
        candidate = Path(package_arg)
        if candidate.exists():
            return candidate.resolve()
        return (plan_root / package_arg).resolve()

    if not plan_root.exists():
        raise FileNotFoundError(f"未找到方案包目录：{plan_root}")

    packages = sorted([p for p in plan_root.iterdir() if p.is_dir()], key=lambda p: p.name)
    if not packages:
        raise FileNotFoundError(f"未找到任何方案包：{plan_root}")
    return packages[-1].resolve()


@dataclass(frozen=True)
class ModuleFiles:
    tracks: List[str]
    ledgers: List[str]
    task_slices: List[str]
    outputs: List[str]


def to_rel_posix(path: Path) -> str:
    return str(path).replace("\\", "/")


def iter_existing_files(root: Path, rel_paths: Iterable[str]) -> Tuple[List[str], List[str]]:
    missing: List[str] = []
    present: List[str] = []
    for rel in rel_paths:
        if (root / rel).exists():
            present.append(rel)
        else:
            missing.append(rel)
    return present, missing


def default_enabled_modules(delivery_intent: str, prototype_mode: str, *, phase: str = "H") -> List[str]:
    normalized_phase = normalize_phase(phase, default="H")
    modules: List[str] = [
        "data/schema-baseline",
        "data/interaction-model",
    ]

    # A-D：只允许 SSOT；E-F：可选模块需用户显式选择；G-H：由阶段推进脚本/人工显式启用
    if normalized_phase in {"A", "B", "C", "D", "E", "F", "G"}:
        return modules

    # H（legacy/default）：保留旧行为，便于一键生成完整骨架或兼容旧方案包
    if prototype_mode == "SEPARATE":
        modules.append("ui/prototype")
    elif prototype_mode == "FRONTEND_AS_PROTOTYPE":
        modules.append("ui/frontend-prototype")

    if delivery_intent in {"FULLSTACK", "FRONTEND_ONLY"}:
        modules.append("frontend/static")
    if delivery_intent in {"FULLSTACK", "BACKEND_ONLY"}:
        modules.append("backend/implementation")
    if delivery_intent == "FULLSTACK":
        modules.append("integration/contract-freeze")
        modules.append("integration/fe-be")

    if delivery_intent == "FRONTEND_ONLY":
        modules.append("test/frontend-acceptance")
    elif delivery_intent == "BACKEND_ONLY":
        modules.append("test/backend-acceptance")
    else:
        modules.append("test/integration-acceptance")

    return modules


def enabled_modules_from_manifest_meta(meta: Dict[str, str]) -> Set[str]:
    delivery_intent = (meta.get("delivery_intent") or "FULLSTACK").strip()
    prototype_mode = (meta.get("prototype_mode") or "FRONTEND_AS_PROTOTYPE").strip()
    phase_raw = meta.get("phase")
    phase = normalize_phase(phase_raw, default="H") if phase_raw is not None else "H"
    requirement_score = parse_requirement_score(meta.get("requirement_score"))
    raw_modules = (meta.get("enabled_task_modules") or "auto").strip()

    if delivery_intent not in DELIVERY_INTENTS:
        raise ValueError(f"非法 @delivery_intent：{delivery_intent}")
    if prototype_mode not in PROTOTYPE_MODES:
        raise ValueError(f"非法 @prototype_mode：{prototype_mode}")

    # legacy 兼容：旧方案包可能没有 @phase/@requirement_score。只有显式进入阶段化流程后才强制门禁。
    if phase_raw is not None and phase_gte(phase, "E"):
        if requirement_score is None:
            raise ValueError("缺少 @requirement_score：进入阶段 E+ 前必须给出 0-10 的评分，且 >=9")
        if requirement_score < 9:
            raise ValueError(f"@requirement_score={requirement_score} 未达门禁：进入阶段 E+ 需要 >=9")

    if raw_modules == "auto":
        modules = set(default_enabled_modules(delivery_intent, prototype_mode, phase=phase))
    else:
        modules = {m.strip() for m in (raw_modules or "").split(",") if m.strip()}
        modules |= {"data/schema-baseline", "data/interaction-model"}

    if delivery_intent == "FULLSTACK" and {"frontend/static", "backend/implementation"}.issubset(modules):
        modules.add("integration/contract-freeze")

    forbidden_by_phase: Set[str] = set()
    if phase in {"A", "B", "C", "D"}:
        forbidden_by_phase = {m for m in modules if not m.startswith("data/")}
    elif phase == "E":
        forbidden_by_phase = {
            m
            for m in modules
            if (m.startswith("integration/") and m != "integration/contract-freeze")
            or m.startswith("test/")
            or m.startswith("meta/")
        }
    elif phase == "F":
        early_tests = {"test/frontend-acceptance", "test/backend-acceptance"}
        forbidden_by_phase = {
            m
            for m in modules
            if (m.startswith("integration/") and m != "integration/contract-freeze")
            or m.startswith("meta/")
            or (m.startswith("test/") and m not in early_tests)
        }
    elif phase == "G":
        early_tests = {"test/frontend-acceptance", "test/backend-acceptance"}
        forbidden_by_phase = {m for m in modules if m.startswith("meta/") or (m.startswith("test/") and m not in early_tests)}
    if forbidden_by_phase:
        raise ValueError(f"阶段 {phase} 不允许启用模块：{', '.join(sorted(forbidden_by_phase))}")

    if "ui/prototype" in modules and "ui/frontend-prototype" in modules:
        raise ValueError("`ui/prototype` 与 `ui/frontend-prototype` 不允许同时启用")
    if prototype_mode == "SKIP" and any(m.startswith("ui/") for m in modules):
        raise ValueError("`@prototype_mode=SKIP` 不允许启用任何 `ui/*` 模块")
    if prototype_mode == "SEPARATE" and "ui/frontend-prototype" in modules:
        raise ValueError("`@prototype_mode=SEPARATE` 不允许启用 `ui/frontend-prototype`")
    if prototype_mode == "FRONTEND_AS_PROTOTYPE" and "ui/prototype" in modules:
        raise ValueError("`@prototype_mode=FRONTEND_AS_PROTOTYPE` 不允许启用 `ui/prototype`")

    if delivery_intent == "FRONTEND_ONLY":
        forbidden = {
            "backend/implementation",
            "integration/contract-freeze",
            "integration/fe-be",
            "test/backend-acceptance",
            "test/integration-acceptance",
        }
        extra = sorted(forbidden & modules)
        if extra:
            raise ValueError(f"`@delivery_intent=FRONTEND_ONLY` 不允许启用：{', '.join(extra)}")
    if delivery_intent == "BACKEND_ONLY":
        forbidden = {
            "frontend/static",
            "integration/contract-freeze",
            "integration/fe-be",
            "test/frontend-acceptance",
            "test/integration-acceptance",
        }
        extra = sorted(forbidden & modules)
        if extra:
            raise ValueError(f"`@delivery_intent=BACKEND_ONLY` 不允许启用：{', '.join(extra)}")

    if "integration/contract-freeze" in modules and not {"frontend/static", "backend/implementation"}.issubset(modules):
        raise ValueError("启用 `integration/contract-freeze` 需要同时启用 `frontend/static` 与 `backend/implementation`")
    if "integration/fe-be" in modules and not {"frontend/static", "backend/implementation"}.issubset(modules):
        raise ValueError("启用 `integration/fe-be` 需要同时启用 `frontend/static` 与 `backend/implementation`")
    if "test/integration-acceptance" in modules and "integration/fe-be" not in modules:
        raise ValueError("启用 `test/integration-acceptance` 需要同时启用 `integration/fe-be`")
    if "test/frontend-acceptance" in modules and "frontend/static" not in modules:
        raise ValueError("启用 `test/frontend-acceptance` 需要同时启用 `frontend/static`")
    if "test/backend-acceptance" in modules and "backend/implementation" not in modules:
        raise ValueError("启用 `test/backend-acceptance` 需要同时启用 `backend/implementation`")

    if "meta/final-review" in modules:
        if phase != "H":
            raise ValueError("启用 `meta/final-review` 仅允许在阶段 H（对接/验收完成后）")
        expected_test_by_intent = {
            "FULLSTACK": "test/integration-acceptance",
            "FRONTEND_ONLY": "test/frontend-acceptance",
            "BACKEND_ONLY": "test/backend-acceptance",
        }
        expected_test = expected_test_by_intent.get(delivery_intent, "test/integration-acceptance")
        if expected_test not in modules:
            raise ValueError(f"启用 `meta/final-review` 需要先启用 `{expected_test}`")

    return modules


def _has_dep(pkg: Dict[str, Any], dep_name: str) -> bool:
    for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        deps = pkg.get(key)
        if isinstance(deps, dict) and dep_name in deps:
            return True
    return False


def detect_frontend_stack(project_root: Path) -> str:
    candidates = [
        project_root / "package.json",
        project_root / "frontend" / "package.json",
        project_root / "web" / "package.json",
        project_root / "client" / "package.json",
        project_root / "apps" / "web" / "package.json",
    ]
    for p in candidates:
        if not p.exists():
            continue
        try:
            pkg = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(pkg, dict) and _has_dep(pkg, "vue"):
            return "VUE"
    return "UNKNOWN"


def detect_backend_stack(project_root: Path) -> str:
    markers = [
        project_root / "pom.xml",
        project_root / "mvnw",
        project_root / "build.gradle",
        project_root / "build.gradle.kts",
        project_root / "gradlew",
        project_root / "src" / "main" / "java",
        project_root / "backend" / "pom.xml",
        project_root / "server" / "pom.xml",
    ]
    for p in markers:
        if p.exists():
            return "JAVA"
    return "UNKNOWN"

def _skill_bindings_config_path() -> Path:
    # 公共配置文件：用于控制“技能联动（自动）”注入内容
    return Path(__file__).resolve().parent.parent / "references" / "skill-bindings.toml"


_VENDOR_SKILL_INDEX_CACHE: Dict[str, Dict[str, str]] | None = None


def _vendor_root() -> Path:
    return Path(__file__).resolve().parent.parent / "vendor"


def _parse_skill_frontmatter(skill_md: Path) -> Dict[str, str]:
    lines = skill_md.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end == -1:
        return {}

    meta: Dict[str, str] = {}
    front = lines[1:end]
    i = 0
    while i < len(front):
        line = front[i].rstrip()
        if line.startswith("name:"):
            meta["name"] = line.split(":", 1)[1].strip()
        elif line.startswith("description:"):
            rest = line.split(":", 1)[1].strip()
            if rest == "|":
                i += 1
                desc_lines: List[str] = []
                while i < len(front) and (front[i].startswith(" ") or front[i].startswith("\t")):
                    desc_lines.append(front[i].strip())
                    i += 1
                i -= 1
                meta["description"] = next((x for x in desc_lines if x), "").strip()
            else:
                meta["description"] = rest
        i += 1
    return meta


def _vendor_skill_index() -> Dict[str, Dict[str, str]]:
    global _VENDOR_SKILL_INDEX_CACHE
    if _VENDOR_SKILL_INDEX_CACHE is not None:
        return _VENDOR_SKILL_INDEX_CACHE

    index: Dict[str, Dict[str, str]] = {}
    root = _vendor_root()
    if root.exists():
        for d in sorted([p for p in root.iterdir() if p.is_dir()], key=lambda p: p.name):
            skill_md = d / "SKILL.md"
            if not skill_md.exists():
                continue
            meta = _parse_skill_frontmatter(skill_md)
            name = (meta.get("name") or "").strip()
            if not name:
                continue
            key = name if name.startswith("helloagents-v9-") else f"helloagents-v9-{name}"
            index[key] = {
                "path": to_rel_posix(skill_md),
                "description": (meta.get("description") or "").strip(),
            }

    _VENDOR_SKILL_INDEX_CACHE = index
    return index


def _format_skill_binding_lines(values: List[str]) -> str:
    if not values:
        return "- （无特定技能绑定）"
    lines: List[str] = []
    seen: Set[str] = set()
    for raw in values:
        v = (raw or "").strip()
        if not v or v in seen:
            continue
        seen.add(v)
        desc = SKILL_BINDINGS_DESCRIPTIONS.get(v) or (_vendor_skill_index().get(v) or {}).get("description")
        if desc:
            lines.append(f"- `{v}`（{desc}）")
        else:
            lines.append(f"- `{v}`")
    return "\n".join(lines) if lines else "- （无特定技能绑定）"


def _validate_skill_bindings_key(key: str) -> None:
    if key not in SKILL_BINDING_KEYS:
        allowed = ", ".join(SKILL_BINDING_KEYS)
        raise ValueError(f"skill-bindings.toml 包含未知 key：{key}（允许：{allowed}）")


def _validate_skill_bindings_values(values: List[str]) -> None:
    vendor_index = _vendor_skill_index()
    for raw in values:
        v = (raw or "").strip()
        if not v:
            continue
        if v in SKILL_BINDINGS_CONFIG_BANNED:
            banned = ", ".join(sorted(SKILL_BINDINGS_CONFIG_BANNED))
            raise ValueError(f"禁止把以下技能写入自动绑定：{banned}（它们只作为内置工具按需使用）")
        if v.startswith("helloagents-v9-") and v not in vendor_index:
            known = ", ".join(sorted(vendor_index.keys()))
            raise ValueError(
                f"skill-bindings.toml 引用了未知 vendored skill：{v}（请检查拼写；已知：{known}）"
            )


def _load_skill_bindings_config() -> Dict[str, object]:
    path = _skill_bindings_config_path()
    if not path.exists():
        return {}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("skill-bindings.toml 解析结果不是字典")
    return data


def _merge_bindings(base: Dict[str, List[str]], extra: Dict[str, List[str]]) -> Dict[str, List[str]]:
    merged: Dict[str, List[str]] = {k: list(v) for k, v in base.items()}
    for key, values in extra.items():
        _validate_skill_bindings_key(key)
        merged.setdefault(key, [])
        merged[key].extend(values or [])
    return merged


def _extract_bindings_table(table: object) -> Dict[str, List[str]]:
    if not table:
        return {}
    if not isinstance(table, dict):
        raise ValueError("skill-bindings.toml 中的绑定表必须是字典")
    out: Dict[str, List[str]] = {}
    for k, v in table.items():
        if not isinstance(k, str):
            raise ValueError("skill-bindings.toml 中的 key 必须是字符串")
        _validate_skill_bindings_key(k)
        if v is None:
            out[k] = []
            continue
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            raise ValueError(f"skill-bindings.toml 中 {k} 必须是字符串数组")
        out[k] = [x.strip() for x in v if (x or "").strip()]
        _validate_skill_bindings_values(out[k])
    return out


def _resolve_skill_bindings(frontend_stack: str, backend_stack: str) -> Dict[str, List[str]]:
    cfg = _load_skill_bindings_config()
    defaults = _extract_bindings_table(cfg.get("defaults"))

    by_frontend = cfg.get("by_frontend_stack") or {}
    by_backend = cfg.get("by_backend_stack") or {}
    if by_frontend and not isinstance(by_frontend, dict):
        raise ValueError("skill-bindings.toml 中 by_frontend_stack 必须是字典")
    if by_backend and not isinstance(by_backend, dict):
        raise ValueError("skill-bindings.toml 中 by_backend_stack 必须是字典")

    frontend_add = _extract_bindings_table((by_frontend or {}).get((frontend_stack or "").strip()))
    backend_add = _extract_bindings_table((by_backend or {}).get((backend_stack or "").strip()))

    merged = _merge_bindings(defaults, frontend_add)
    merged = _merge_bindings(merged, backend_add)

    # 兜底：确保所有占位符 key 都存在
    for k in SKILL_BINDING_KEYS:
        merged.setdefault(k, [])
    return merged


def skill_bindings_placeholders(frontend_stack: str, backend_stack: str) -> Dict[str, str]:
    bindings = _resolve_skill_bindings(frontend_stack, backend_stack)
    return {k: _format_skill_binding_lines(bindings.get(k, [])) for k in SKILL_BINDING_KEYS}
