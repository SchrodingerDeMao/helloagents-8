from __future__ import annotations

import argparse
from pathlib import Path

REQUIRED = ("why.md", "how.md", "task.md")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="校验HelloAgents方案包完整性")
    parser.add_argument("package", nargs="?", default="", help="方案包名称，不传则校验全部")
    parser.add_argument("--path", default=".", help="项目根目录")
    return parser.parse_args()


def validate_one(package_dir: Path) -> list[str]:
    errors: list[str] = []
    for name in REQUIRED:
        file = package_dir / name
        if not file.exists():
            errors.append(f"missing:{name}")
            continue
        content = file.read_text(encoding="utf-8", errors="ignore").strip()
        if not content:
            errors.append(f"empty:{name}")
    task = package_dir / "task.md"
    if task.exists():
        text = task.read_text(encoding="utf-8", errors="ignore")
        if "[ ]" not in text and "[√]" not in text and "[X]" not in text and "[-]" not in text and "[?]" not in text:
            errors.append("task:no-checkbox")
    return errors


def main() -> None:
    args = parse_args()
    root = Path(args.path).resolve()
    plan_dir = root / "helloagents" / "plan"

    if args.package:
        targets = [plan_dir / args.package]
    else:
        targets = sorted([p for p in plan_dir.iterdir() if p.is_dir()]) if plan_dir.exists() else []

    if not targets:
        print("no-package")
        return

    has_error = False
    for target in targets:
        errs = validate_one(target)
        if errs:
            has_error = True
            print(f"{target.name}\tERROR\t{','.join(errs)}")
        else:
            print(f"{target.name}\tOK")

    raise SystemExit(1 if has_error else 0)


if __name__ == "__main__":
    main()
