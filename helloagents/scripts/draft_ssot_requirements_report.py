#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from draft_ssot_requirements_extract import ReqCandidate
from utils import to_rel_posix, utc_now_iso


HA_REQ_LIST_BEGIN = "<!-- HA_REQ_LIST:BEGIN -->"
HA_REQ_LIST_END = "<!-- HA_REQ_LIST:END -->"


def format_block_preview(inner_lines: List[str]) -> str:
    return "\n".join([HA_REQ_LIST_BEGIN] + list(inner_lines) + [HA_REQ_LIST_END]).rstrip()


def rel_to_project(package_root: Path, project_root: Path) -> str:
    try:
        rel = package_root.resolve().relative_to(project_root.resolve())
        return to_rel_posix(rel)
    except Exception:
        return to_rel_posix(package_root.resolve())


def _format_candidate_meta(c: ReqCandidate) -> str:
    parts = [f"src={c.source}"]
    if c.heading_path:
        parts.append(f"heading={c.heading_path}")
    if c.duplicate_count:
        parts.append(f"dup=+{c.duplicate_count}")
    if c.was_truncated:
        parts.append("truncated")
    return " ".join(parts)


def _print_candidates(unique_candidates: List[ReqCandidate], *, max_items: int = 30) -> None:
    if not unique_candidates:
        return
    print("--- candidates (unique; after dedupe) ---")
    shown = unique_candidates[: max(0, int(max_items))]
    for c in shown:
        print(f"- {_format_candidate_meta(c)} :: {c.text}")
        if c.was_truncated:
            print(f"  original: {c.original_text}")
    if len(unique_candidates) > len(shown):
        print(f"... ({len(unique_candidates) - len(shown)} more)")
    print("")


def print_report(
    *,
    project_root: Path,
    package_root: Path,
    candidate_sources: List[Path],
    missing_sources: List[Path],
    extracted_total: int,
    unique_candidates: List[ReqCandidate],
    merges: List[Tuple[str, str]],
    discards: List[str],
    effective_mode: str,
    mode_reason: str,
    new_req_lines: List[str],
    preview_inner_lines: List[str],
    apply: bool,
    req_from: str,
    req_mode: str,
    req_pad: int,
    req_max: int,
    req_heading_allow: str,
) -> None:
    print(f"方案包：{rel_to_project(package_root, project_root)}")
    print("- target: requirements")
    print(f"- mode: {'apply' if apply else 'dry-run'}")
    print(f"- generated_at: {utc_now_iso()}")
    print(f"- req-from: {req_from}")
    print(f"- req-mode: {req_mode} (effective={effective_mode}, reason={mode_reason})")
    print(f"- req-pad: {req_pad}")
    print(f"- req-max: {req_max}")
    print(f"- req-heading-allow: {req_heading_allow}")
    if candidate_sources:
        print("- sources:")
        for p in candidate_sources:
            print(f"  - {to_rel_posix(p.relative_to(package_root))}")
    if missing_sources:
        print("- missing sources（已忽略）：")
        for p in missing_sources:
            try:
                rel = to_rel_posix(p.relative_to(package_root))
            except Exception:
                rel = to_rel_posix(p)
            print(f"  - {rel}")

    dups = sum(c.duplicate_count for c in unique_candidates)
    print("")
    print(f"[extract] extracted_total={extracted_total} unique={len(unique_candidates)} dedup_dropped={dups}")
    print(f"[refine] new={len(new_req_lines)} merge={len(merges)} discard={len(discards)}")
    if len(unique_candidates) > req_max:
        print(f"[extract] warning: unique candidates exceeded --req-max ({len(unique_candidates)} > {req_max})")
    print("")

    _print_candidates(unique_candidates)

    print("--- preview: tracks/product/requirement-source.md:HA_REQ_LIST ---")
    print(format_block_preview(preview_inner_lines))
