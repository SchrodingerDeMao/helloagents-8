from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="创建HelloAgents方案包")
    parser.add_argument("feature", help="功能标识，如 login-fix")
    parser.add_argument("--path", default=".", help="项目根目录")
    return parser.parse_args()


def safe_feature(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in name).strip("-") or "feature"


def make_package_dir(plan_dir: Path, feature: str) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d%H%M")
    base = plan_dir / f"{timestamp}_{feature}"
    if not base.exists():
        return base
    idx = 2
    while True:
        candidate = plan_dir / f"{timestamp}_{feature}_v{idx}"
        if not candidate.exists():
            return candidate
        idx += 1


def write_if_missing(path: Path, content: str) -> None:
    if not path.exists():
        path.write_text(content, encoding="utf-8")


def main() -> None:
    args = parse_args()
    root = Path(args.path).resolve()
    plan_dir = root / "helloagents" / "plan"
    plan_dir.mkdir(parents=True, exist_ok=True)

    feature = safe_feature(args.feature)
    package_dir = make_package_dir(plan_dir, feature)
    package_dir.mkdir(parents=True, exist_ok=False)

    write_if_missing(package_dir / "why.md", "# Why\n\n## 背景\n\n## 目标\n")
    write_if_missing(package_dir / "how.md", "# How\n\n## 方案概览\n\n## 验证与回滚\n")
    write_if_missing(package_dir / "task.md", "# Task\n\n- [ ] 子任务1\n")

    print(str(package_dir))


if __name__ == "__main__":
    main()
