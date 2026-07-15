#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Set, Tuple

sys.dont_write_bytecode = True

from utils import (  # noqa: E402
    configure_utf8_io,
    read_text,
    resolve_package_path,
    utc_now_iso,
)
from draft_ssot_ask import (  # noqa: E402
    ask_table_actions,
    recommend_table_action_heuristic,
)


AUTO_SCHEMA_BEGIN = "<!-- HA_AUTO_DRAFT:BEGIN schema-baseline:v1 -->"
AUTO_SCHEMA_END = "<!-- HA_AUTO_DRAFT:END schema-baseline:v1 -->"
AUTO_MODEL_BEGIN = "<!-- HA_AUTO_DRAFT:BEGIN interaction-model:v1 -->"
AUTO_MODEL_END = "<!-- HA_AUTO_DRAFT:END interaction-model:v1 -->"


IDENT = r'`[^`]+`|"[^"]+"|\[[^]]+\]|[a-zA-Z0-9_]+'
RE_CREATE_TABLE = re.compile(
    rf"(?is)\bcreate\s+table\s+(?:if\s+not\s+exists\s+)?(?P<table>{IDENT})"
)
RE_ALTER_TABLE = re.compile(rf"(?is)\balter\s+table\s+(?P<table>{IDENT})")
RE_CREATE_INDEX = re.compile(
    rf"(?is)\bcreate\s+(?:unique\s+)?index\s+(?P<idx>{IDENT})\s+on\s+(?P<table>{IDENT})"
)

SCHEMA_NO_CHANGE_LINE_RE = re.compile(r"(?im)^\s*(?:--\s*)?NO_SCHEMA_CHANGE\s*=\s*YES\s*;?\s*$")
SCHEMA_DDL_HINT_RE = re.compile(
    r"(?is)\bcreate\s+table\b|\balter\s+table\b|\bcreate\s+(?:unique\s+)?index\b"
)


@dataclass
class SqlTableChange:
    created_columns: List[str] = field(default_factory=list)
    added_columns: List[str] = field(default_factory=list)
    modified_columns: List[str] = field(default_factory=list)
    dropped_columns: List[str] = field(default_factory=list)
    indexes: List[str] = field(default_factory=list)
    enum_literals: List[str] = field(default_factory=list)


def _backup_file(path: Path) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    backup = path.with_name(path.name + f".bak.{ts}")
    backup.write_bytes(path.read_bytes())
    return backup


def _confirm_apply(*, yes: bool, prompt: str) -> None:
    if yes:
        return
    if not sys.stdin.isatty():
        raise SystemExit("非交互环境下必须提供 `--yes` 才能执行写入（避免脚本卡死）。")
    try:
        answer = input(prompt).strip().lower()
    except EOFError:
        raise SystemExit("非交互环境下必须提供 `--yes` 才能执行写入（避免脚本卡死）。") from None
    if answer not in {"y", "yes"}:
        raise SystemExit("已取消写入。")


def _schema_migration_gate_check(sql_text: str, changes: Dict[str, SqlTableChange]) -> None:
    if SCHEMA_NO_CHANGE_LINE_RE.search(sql_text or "") is not None:
        return
    if SCHEMA_DDL_HINT_RE.search(sql_text or "") is None:
        raise SystemExit(
            "严格模式：`tracks/data/schema-migration.sql` 未检测到 DDL，且未显式标记 `NO_SCHEMA_CHANGE=YES`。"
            "请补齐 DDL（CREATE/ALTER/INDEX）或添加标记后重试。"
        )
    if not changes:
        raise SystemExit(
            "严格模式：检测到 DDL 关键字，但脚本未解析到表/字段变更。"
            "请检查方言/写法是否受支持，或先手工补齐 data SSOT 再继续。"
        )


def _to_rel_posix(path: Path, *, base: Path) -> str:
    try:
        rel = path.relative_to(base)
        return str(rel).replace("\\", "/")
    except Exception:
        return str(path).replace("\\", "/")


def _strip_identifier_quotes(raw: str) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    if value[0] == value[-1] and value[0] in {"`", '"'}:
        return value[1:-1].strip()
    if value.startswith("[") and value.endswith("]"):
        return value[1:-1].strip()
    return value


def _strip_sql_comments(sql_text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", sql_text or "", flags=re.S)
    text = re.sub(r"(?m)^\s*--.*?$", "", text)
    text = re.sub(r"(?m)^\s*#.*?$", "", text)
    return text


def _split_sql_statements(sql_text: str) -> List[str]:
    statements: List[str] = []
    buf: List[str] = []
    in_single = False
    in_double = False
    in_backtick = False
    escape = False

    for ch in (sql_text or ""):
        if escape:
            buf.append(ch)
            escape = False
            continue
        if ch == "\\":
            buf.append(ch)
            escape = True
            continue

        if ch == "'" and not in_double and not in_backtick:
            in_single = not in_single
        elif ch == '"' and not in_single and not in_backtick:
            in_double = not in_double
        elif ch == "`" and not in_single and not in_double:
            in_backtick = not in_backtick

        if ch == ";" and not in_single and not in_double and not in_backtick:
            st = "".join(buf).strip()
            if st:
                statements.append(st)
            buf = []
            continue
        buf.append(ch)

    rest = "".join(buf).strip()
    if rest:
        statements.append(rest)
    return statements


def _extract_parentheses_block(text: str, start_index: int) -> Tuple[str, int]:
    if start_index < 0 or start_index >= len(text) or text[start_index] != "(":
        return "", -1
    depth = 0
    in_single = False
    in_double = False
    in_backtick = False
    for i in range(start_index, len(text)):
        ch = text[i]
        if ch == "'" and not in_double and not in_backtick:
            in_single = not in_single
        elif ch == '"' and not in_single and not in_backtick:
            in_double = not in_double
        elif ch == "`" and not in_single and not in_double:
            in_backtick = not in_backtick
        if in_single or in_double or in_backtick:
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[start_index + 1 : i], i + 1
    return "", -1


def _split_top_level_commas(text: str) -> List[str]:
    items: List[str] = []
    buf: List[str] = []
    depth = 0
    in_single = False
    in_double = False
    in_backtick = False
    for ch in text or "":
        if ch == "'" and not in_double and not in_backtick:
            in_single = not in_single
        elif ch == '"' and not in_single and not in_backtick:
            in_double = not in_double
        elif ch == "`" and not in_single and not in_double:
            in_backtick = not in_backtick

        if in_single or in_double or in_backtick:
            buf.append(ch)
            continue

        if ch == "(":
            depth += 1
        elif ch == ")" and depth > 0:
            depth -= 1

        if ch == "," and depth == 0:
            item = "".join(buf).strip()
            if item:
                items.append(item)
            buf = []
            continue
        buf.append(ch)
    rest = "".join(buf).strip()
    if rest:
        items.append(rest)
    return items


def _parse_enum_literals(sql_fragment: str) -> List[str]:
    values: List[str] = []
    for m in re.finditer(r"(?is)\benum\s*\((?P<body>[^)]*)\)", sql_fragment or ""):
        body = m.group("body") or ""
        values.extend([v for v in re.findall(r"'([^']*)'", body) if v])
    for m in re.finditer(r"(?is)\bin\s*\((?P<body>[^)]*)\)", sql_fragment or ""):
        body = m.group("body") or ""
        literals = [v for v in re.findall(r"'([^']*)'", body) if v]
        if len(literals) >= 2:
            values.extend(literals)
    # dedup + cap
    out: List[str] = []
    seen: Set[str] = set()
    for v in values:
        if v in seen:
            continue
        seen.add(v)
        out.append(v)
        if len(out) >= 50:
            break
    return out


def _parse_schema_migration(sql_text: str) -> Dict[str, SqlTableChange]:
    cleaned = _strip_sql_comments(sql_text)
    statements = _split_sql_statements(cleaned)
    changes: Dict[str, SqlTableChange] = {}

    def ensure(table: str) -> SqlTableChange:
        return changes.setdefault(table, SqlTableChange())

    for st in statements:
        st_norm = " ".join((st or "").strip().split())
        if not st_norm:
            continue

        m = RE_CREATE_TABLE.search(st_norm)
        if m:
            table = _strip_identifier_quotes(m.group("table"))
            if table:
                change = ensure(table)
                open_paren = st.find("(", m.end())
                block, _end = _extract_parentheses_block(st, open_paren) if open_paren != -1 else ("", -1)
                for item in _split_top_level_commas(block):
                    head = (item or "").strip()
                    if not head:
                        continue
                    h = head.lower()
                    if h.startswith(("primary key", "unique ", "key ", "index ", "constraint ", "foreign key", "check ")):
                        continue
                    name_m = re.match(rf"(?is)^(?P<col>{IDENT})\b", head)
                    if not name_m:
                        continue
                    col = _strip_identifier_quotes(name_m.group("col"))
                    if col:
                        change.created_columns.append(col)
                change.enum_literals.extend(_parse_enum_literals(st))
            continue

        m = RE_ALTER_TABLE.search(st_norm)
        if m:
            table = _strip_identifier_quotes(m.group("table"))
            if not table:
                continue
            change = ensure(table)

            for mm in re.finditer(
                rf"(?is)\badd\s+column\s+(?:if\s+not\s+exists\s+)?(?P<col>{IDENT})\b", st_norm
            ):
                col = _strip_identifier_quotes(mm.group("col"))
                if col:
                    change.added_columns.append(col)
            for mm in re.finditer(rf"(?is)\bmodify\s+column\s+(?P<col>{IDENT})\b", st_norm):
                col = _strip_identifier_quotes(mm.group("col"))
                if col:
                    change.modified_columns.append(col)
            for mm in re.finditer(rf"(?is)\balter\s+column\s+(?P<col>{IDENT})\b", st_norm):
                col = _strip_identifier_quotes(mm.group("col"))
                if col:
                    change.modified_columns.append(col)
            for mm in re.finditer(rf"(?is)\bdrop\s+column\s+(?:if\s+exists\s+)?(?P<col>{IDENT})\b", st_norm):
                col = _strip_identifier_quotes(mm.group("col"))
                if col:
                    change.dropped_columns.append(col)
            for mm in re.finditer(rf"(?is)\badd\s+(?:unique\s+)?index\s+(?P<idx>{IDENT})\b", st_norm):
                idx = _strip_identifier_quotes(mm.group("idx"))
                if idx:
                    change.indexes.append(idx)

            change.enum_literals.extend(_parse_enum_literals(st))
            continue

        m = RE_CREATE_INDEX.search(st_norm)
        if m:
            table = _strip_identifier_quotes(m.group("table"))
            idx = _strip_identifier_quotes(m.group("idx"))
            if table:
                change = ensure(table)
                if idx:
                    change.indexes.append(idx)
            continue

    for ch in changes.values():
        ch.created_columns = sorted(set(ch.created_columns))
        ch.added_columns = sorted(set(ch.added_columns))
        ch.modified_columns = sorted(set(ch.modified_columns))
        ch.dropped_columns = sorted(set(ch.dropped_columns))
        ch.indexes = sorted(set(ch.indexes))
        ch.enum_literals = sorted(set(ch.enum_literals))[:50]
    return dict(sorted(changes.items(), key=lambda kv: kv[0]))


def _extract_md_tokens(text: str) -> Set[str]:
    tokens: Set[str] = set()
    for m in re.finditer(r"`([^`]+)`", text or ""):
        raw = (m.group(1) or "").strip()
        if not raw or len(raw) > 64:
            continue
        if re.fullmatch(r"[a-z][a-z0-9_]*", raw) and ("_" in raw or raw.startswith("t_")):
            tokens.add(raw)
    return tokens


def _render_schema_block(
    *,
    generated_at: str,
    sources: List[str],
    changes: Dict[str, SqlTableChange],
    md_tokens: Set[str],
    table_actions: Dict[str, str] | None = None,
    extra_markdown: str = "",
) -> str:
    lines: List[str] = []
    lines.append(AUTO_SCHEMA_BEGIN)
    lines.append("")
    lines.append("## AUTO-DRAFT（待确认）")
    lines.append("")
    lines.append("> 说明：本区块由脚本自动生成（抽取事实 + 占位符），不代表最终冻结口径。")
    lines.append("> 规则：不要因为有草稿就把台账直接标 `DONE`；请你确认/补齐后再标。")
    lines.append("")
    lines.append(f"- 生成时间（UTC）：`{generated_at}`")
    lines.append("- 输入源（可追溯）：")
    for s in sources:
        lines.append(f"  - `{s}`")
    lines.append("")

    if not changes:
        lines.append("- 解析结果：未从 schema-migration/DDL 抽取到明确的表/字段变更。")
        lines.append("  - 可能原因：`schema-migration.sql` 仍为占位符，或使用了脚本未覆盖的方言/写法。")
        lines.append("")
    else:
        lines.append("- 解析结果（候选）：")
        lines.append(f"  - 涉及表：{len(changes)} 个")
        lines.append("")
        lines.append("| 表 | create_columns | add_columns | modify_columns | drop_columns | indexes |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for table, ch in changes.items():
            created = ", ".join(ch.created_columns) or "-"
            added = ", ".join(ch.added_columns) or "-"
            modified = ", ".join(ch.modified_columns) or "-"
            dropped = ", ".join(ch.dropped_columns) or "-"
            indexes = ", ".join(ch.indexes) or "-"
            lines.append(f"| `{table}` | {created} | {added} | {modified} | {dropped} | {indexes} |")
        lines.append("")

        actions = table_actions or {}
        lines.append("### 最小数据契约（表级别；动作需你确认）")
        lines.append("")
        lines.append("| 表 | 动作（读/写/读写/依赖/不涉及） | 备注 |")
        lines.append("| --- | --- | --- |")
        for table in changes.keys():
            action = actions.get(table) or "待确认"
            lines.append(f"| `{table}` | {action} |  |")
        lines.append("")

        if extra_markdown:
            lines.append(extra_markdown.rstrip())
            lines.append("")

        enums = sorted({v for ch in changes.values() for v in ch.enum_literals})
        if enums:
            preview = ", ".join([f"`{v}`" for v in enums[:20]])
            suffix = "" if len(enums) <= 20 else f" …(+{len(enums) - 20})"
            lines.append("- 枚举/状态码候选（仅从 SQL 字面量抽取；需你确认语义与适用字段）：")
            lines.append(f"  - {preview}{suffix}")
            lines.append("")

    if md_tokens:
        ordered = sorted(md_tokens)
        preview = ", ".join([f"`{t}`" for t in ordered[:30]])
        suffix = "" if len(ordered) <= 30 else f" …(+{len(ordered) - 30})"
        lines.append("- 候选标识符（来自上游文档中的行内代码；仅供盘点，不代表字段一定存在）：")
        lines.append(f"  - {preview}{suffix}")
        lines.append("")

    lines.append("- 待你补齐/确认：")
    lines.append("  - 本需求最小读/写/依赖范围（哪些表必读、哪些表必写、哪些仅依赖引用）。")
    lines.append("  - 主键/唯一/索引/约束（从真实 DDL 或数据库补全）。")
    lines.append("  - 字段责任（后端生成/前端只提交引用/默认值/空值策略）。")
    lines.append("  - 兼容与回滚窗口（旧数据如何补齐/灰度/回滚策略）。")
    lines.append("")
    lines.append(AUTO_SCHEMA_END)
    lines.append("")
    return "\n".join(lines)


def _render_model_block(*, generated_at: str, sources: List[str], changes: Dict[str, SqlTableChange]) -> str:
    return _render_model_block_v2(
        generated_at=generated_at, sources=sources, changes=changes, table_actions=None
    )


def _render_model_block_v2(
    *,
    generated_at: str,
    sources: List[str],
    changes: Dict[str, SqlTableChange],
    table_actions: Dict[str, str] | None,
) -> str:
    lines: List[str] = []
    lines.append(AUTO_MODEL_BEGIN)
    lines.append("")
    lines.append("## AUTO-DRAFT（待确认）")
    lines.append("")
    lines.append("> 说明：本区块由脚本自动生成（从表/字段变更推导“需要你思考的填写点”），不代表最终冻结口径。")
    lines.append("")
    lines.append(f"- 生成时间（UTC）：`{generated_at}`")
    lines.append("- 输入源（可追溯）：")
    for s in sources:
        lines.append(f"  - `{s}`")
    lines.append("")

    if changes:
        lines.append("### 数据流总览（候选；动作需你确认）")
        lines.append("")
        lines.append("| 表 | 涉及字段（候选） | 动作（待确认） | 备注 |")
        lines.append("| --- | --- | --- | --- |")
        for table, ch in changes.items():
            cols = sorted(set(ch.created_columns + ch.added_columns + ch.modified_columns))
            action = (table_actions or {}).get(table) or "读/写（待确认）"
            lines.append(f"| `{table}` | {', '.join(cols) if cols else '-'} | {action} |  |")
        lines.append("")
    else:
        lines.append("- 数据流总览：未抽取到表/字段变更，暂无法生成候选矩阵。")
        lines.append("")

    lines.append("### 需要你补齐的关键口径（建议逐用例填写）")
    lines.append("")
    lines.append("- [ ] 用例列表（功能点） -> 读写顺序（含关键表/字段）")
    lines.append("- [ ] 事务边界（哪些读写必须同事务；哪些外部调用必须在事务外）")
    lines.append("- [ ] 幂等 key 与去重策略（写哪里；唯一约束/去重表/幂等记录）")
    lines.append("- [ ] 并发冲突点（行锁/乐观锁/重试策略）")
    lines.append("- [ ] 超时/回滚/补偿/重放（失败可观测性：日志/trace/告警）")
    lines.append("- [ ] 状态迁移矩阵（状态集合、迁移条件、关键不变量）")
    lines.append("")
    lines.append(AUTO_MODEL_END)
    lines.append("")
    return "\n".join(lines)


def _replace_or_append_block(*, text: str, begin: str, end: str, block: str) -> str:
    if begin in text and end in text:
        b = text.index(begin)
        e = text.index(end, b + len(begin))
        return text[:b] + block + text[e + len(end) :]
    return text.rstrip() + "\n\n" + block


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(
        description="生成 SSOT 草稿：schema-baseline + interaction-model + requirements（默认 dry-run）"
    )
    parser.add_argument("package", nargs="?", help="方案包目录或方案包名（不传则默认最新）")
    parser.add_argument("--path", default=".", help="项目根目录（默认当前目录）")
    parser.add_argument(
        "--target", default="all", help="生成目标：schema,interaction,requirements,all（默认 all；all= schema+interaction）"
    )
    parser.add_argument("--ask", action="store_true", help="追问模式：交互补全“表级别动作”（需要 TTY）")
    parser.add_argument(
        "--ask-default-recommended",
        action="store_true",
        help="配合 --ask：回车时采用脚本“推荐值”（否则回车保持待确认）",
    )
    parser.add_argument("--strict", action="store_true", help="严格模式：schema-migration 必须有 DDL 或显式 NO_SCHEMA_CHANGE=YES")
    parser.add_argument("--recommend", default="heuristic", help="推荐来源：none,heuristic,prompt（默认 heuristic；仅本地提示词规则）")
    parser.add_argument(
        "--sources",
        default="",
        help="可选：额外输入文件（相对方案包根；逗号分隔）。默认会尝试读取 schema-migration/prd/requirement-source/api-spec/fe-be-contract（存在则读取）。",
    )
    parser.add_argument(
        "--req-from",
        default="prd",
        help="requirements 模式输入来源：prd|sources（默认 prd；sources=在 prd 基础上合并 --sources 指定的 md/mmd）。",
    )
    parser.add_argument(
        "--req-mode",
        default="auto",
        help="requirements 写入策略：auto|append|replace（默认 auto；auto=存在真实 REQ 则 append，否则 replace）。",
    )
    parser.add_argument("--req-pad", type=int, default=3, help="requirements 编号补零位数（默认 3：REQ-001）")
    parser.add_argument("--req-max", type=int, default=200, help="requirements 最大候选条目（默认 200；超过则 apply 阻断）")
    parser.add_argument(
        "--req-init-block",
        action="store_true",
        help="requirements：当 requirement-source.md 缺少 HA_REQ_LIST 区块时，允许自动补齐区块后再写入（默认关闭）。",
    )
    parser.add_argument(
        "--req-heading-allow",
        default="目标|成功指标|功能范围|功能清单|验收标准|AC|需求|范围|功能",
        help="requirements 标题上下文白名单（正则；默认见文档）。",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="无 TTY 自动模式：1) requirements 精修按推荐动作自动确认（无交互）；2) 配合 --apply 跳过最终写入确认（用于 CI/无 TTY）",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="有副作用：写入 tracks/data/*.md 或 tracks/product/requirement-source.md（仅更新对应区块；先备份）",
    )
    args = parser.parse_args()

    project_root = Path(args.path).resolve()
    package_root = resolve_package_path(project_root, args.package)

    target = (args.target or "all").strip().lower()
    if target not in {"schema", "interaction", "requirements", "all"}:
        raise SystemExit(f"未知 --target：{args.target}（仅支持 schema,interaction,requirements,all）")

    if target == "requirements":
        from draft_ssot_requirements import run_requirements_draft  # noqa: E402

        return run_requirements_draft(
            project_root=project_root,
            package_root=package_root,
            sources_csv=str(args.sources or ""),
            req_from=str(args.req_from or "prd"),
            req_mode=str(args.req_mode or "auto"),
            req_pad=int(args.req_pad),
            req_max=int(args.req_max),
            req_init_block=bool(args.req_init_block),
            req_heading_allow=str(args.req_heading_allow or ""),
            apply=bool(args.apply),
            yes=bool(args.yes),
        )

    default_sources = [
        package_root / "tracks/data/schema-migration.sql",
        package_root / "tracks/product/prd.md",
        package_root / "tracks/product/requirement-source.md",
        package_root / "tracks/backend/api-spec.md",
        package_root / "tracks/integration/fe-be-contract.md",
    ]
    sources: List[Path] = [p for p in default_sources if p.exists()]

    extra_sources: List[Path] = []
    for raw in [s.strip() for s in (args.sources or "").split(",") if s.strip()]:
        p = (package_root / raw).resolve()
        extra_sources.append(p)
    sources += [p for p in extra_sources if p.exists() and p not in sources]
    missing = [p for p in extra_sources if not p.exists()]

    changes: Dict[str, SqlTableChange] = {}
    schema_migration = package_root / "tracks/data/schema-migration.sql"
    schema_migration_text = ""
    if schema_migration.exists():
        schema_migration_text = read_text(schema_migration)
        changes = _parse_schema_migration(schema_migration_text)
    if args.strict:
        if not schema_migration.exists():
            raise SystemExit("严格模式：缺少 `tracks/data/schema-migration.sql`")
        _schema_migration_gate_check(schema_migration_text, changes)

    md_tokens: Set[str] = set()
    for p in sources:
        if p.suffix.lower() in {".md", ".mmd"}:
            md_tokens.update(_extract_md_tokens(read_text(p)))

    source_labels = [_to_rel_posix(p, base=package_root) for p in sources]

    recommend_mode = (args.recommend or "heuristic").strip().lower()
    if recommend_mode not in {"none", "heuristic", "prompt"}:
        raise SystemExit(f"未知 --recommend：{args.recommend}（仅支持 none,heuristic,prompt）")

    recommended_actions: Dict[str, str] = {}
    extra_questions_md = ""
    if recommend_mode in {"heuristic", "prompt"}:
        for table, ch in changes.items():
            rec = recommend_table_action_heuristic(ch)
            if rec:
                recommended_actions[table] = rec

    table_actions: Dict[str, str] = {}
    if args.ask:
        table_actions = ask_table_actions(
            changes,
            default_recommended=bool(args.ask_default_recommended),
            recommended_actions=recommended_actions,
        )
    else:
        table_actions = recommended_actions

    generated_at = utc_now_iso()
    schema_block = _render_schema_block(
        generated_at=generated_at,
        sources=source_labels,
        changes=changes,
        md_tokens=md_tokens,
        table_actions=table_actions,
        extra_markdown=extra_questions_md,
    )
    model_block = _render_model_block_v2(
        generated_at=generated_at, sources=source_labels, changes=changes, table_actions=table_actions
    )

    print(f"方案包：{_to_rel_posix(package_root, base=project_root)}")
    print(f"- target: {target}")
    print(f"- mode: {'apply' if args.apply else 'dry-run'}")
    print(f"- ask: {'yes' if args.ask else 'no'}")
    print(f"- strict: {'yes' if args.strict else 'no'}")
    print(f"- recommend: {recommend_mode}")
    if source_labels:
        print("- sources:")
        for s in source_labels:
            print(f"  - {s}")
    if missing:
        print("- missing sources（已忽略）：")
        for p in missing:
            print(f"  - {_to_rel_posix(p, base=package_root)}")
    print("")

    schema_path = package_root / "tracks/data/schema-baseline.md"
    model_path = package_root / "tracks/data/interaction-model.md"
    if not schema_path.exists():
        raise SystemExit(f"缺少文件：{_to_rel_posix(schema_path, base=package_root)}")
    if not model_path.exists():
        raise SystemExit(f"缺少文件：{_to_rel_posix(model_path, base=package_root)}")

    if not args.apply:
        if target in {"schema", "all"}:
            print(f"--- preview: {_to_rel_posix(schema_path, base=package_root)} ---")
            print(schema_block.rstrip())
            print("")
        if target in {"interaction", "all"}:
            print(f"--- preview: {_to_rel_posix(model_path, base=package_root)} ---")
            print(model_block.rstrip())
            print("")
        print("如需写入，请追加 `--apply`（建议在自动化环境加 `--yes`）。")
        return 0

    _confirm_apply(
        yes=bool(args.yes),
        prompt="确认写入 tracks/data/*.md（仅更新 HA_AUTO_DRAFT 区块；会先备份原文件）？输入 yes 继续：",
    )

    if target in {"schema", "all"}:
        original = read_text(schema_path)
        updated = _replace_or_append_block(text=original, begin=AUTO_SCHEMA_BEGIN, end=AUTO_SCHEMA_END, block=schema_block)
        backup = _backup_file(schema_path)
        schema_path.write_text(updated.rstrip() + "\n", encoding="utf-8")
        print(f"[~] backup: {_to_rel_posix(schema_path, base=package_root)} -> {_to_rel_posix(backup, base=package_root)}")
        print(f"[+] updated: {_to_rel_posix(schema_path, base=package_root)}")

    if target in {"interaction", "all"}:
        original = read_text(model_path)
        updated = _replace_or_append_block(text=original, begin=AUTO_MODEL_BEGIN, end=AUTO_MODEL_END, block=model_block)
        backup = _backup_file(model_path)
        model_path.write_text(updated.rstrip() + "\n", encoding="utf-8")
        print(f"[~] backup: {_to_rel_posix(model_path, base=package_root)} -> {_to_rel_posix(backup, base=package_root)}")
        print(f"[+] updated: {_to_rel_posix(model_path, base=package_root)}")

    print("")
    print("下一步建议：")
    print("- 人工确认/补齐草稿中的 `[待确认]`，再把对应 data 台账行标 `DONE`。")
    print(f'- 校验引用链：python "<path-to-skill>/scripts/validate_package.py" {package_root.name} --path "<project-root>"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
