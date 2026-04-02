from __future__ import annotations

import argparse
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="列出HelloAgents方案包")
    parser.add_argument("--path", default=".", help="项目根目录")
    return parser.parse_args()


def status_of(package_dir: Path) -> str:
    task_file = package_dir / "task.md"
    if not task_file.exists():
        return "invalid"
    text = task_file.read_text(encoding="utf-8", errors="ignore")
    if "[ ]" in text or "[?]" in text:
        return "pending"
    if "[X]" in text:
        return "failed"
    if "[√]" in text:
        return "completed"
    return "unknown"


def main() -> None:
    args = parse_args()
    root = Path(args.path).resolve()
    plan_dir = root / "helloagents" / "plan"
    if not plan_dir.exists():
        print("(empty)")
        return

    packages = sorted([p for p in plan_dir.iterdir() if p.is_dir()])
    if not packages:
        print("(empty)")
        return

    for idx, package in enumerate(packages, start=1):
        print(f"[{idx}] {package.name}\t{status_of(package)}")


if __name__ == "__main__":
    main()
