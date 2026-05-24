#!/usr/bin/env python3
"""Install the repo-managed skill into Codex's discoverable skills directory."""

from __future__ import annotations

import argparse
import fnmatch
import shutil
from pathlib import Path


SKILL_NAME = "taobao-product-finder"
EXCLUDE_NAMES = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    "tests",
    "outputs",
    "exports",
    "reports",
    "tmp",
    "temp",
}
EXCLUDE_PATTERNS = [
    "*.pyc",
    "*.pyo",
    ".env",
    "storage_state*.json",
    "*.csv",
    "*.xlsx",
    "*.jsonl",
]


def default_dest_root() -> Path:
    return Path.home() / ".codex" / "skills"


def should_exclude(path: Path) -> bool:
    if path.name in EXCLUDE_NAMES:
        return True
    return any(fnmatch.fnmatch(path.name, pattern) for pattern in EXCLUDE_PATTERNS)


def has_excluded_part(path: Path, source: Path) -> bool:
    rel = path.relative_to(source)
    return any(should_exclude(Path(part)) for part in rel.parts)


def copy_skill(source: Path, dest: Path, force: bool = False, dry_run: bool = False) -> list[Path]:
    if not source.joinpath("SKILL.md").exists():
        raise FileNotFoundError(f"SKILL.md not found under {source}")
    if dest.exists() and not force and not dry_run:
        raise FileExistsError(f"{dest} already exists; rerun with --force to replace it")

    copied: list[Path] = []
    if dry_run:
        for path in source.rglob("*"):
            if has_excluded_part(path, source):
                continue
            if path.is_file():
                copied.append(path)
        return copied

    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)

    for path in source.rglob("*"):
        rel = path.relative_to(source)
        if has_excluded_part(path, source):
            continue
        target = dest / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            copied.append(target)
    return copied


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Install taobao-product-finder into Codex skills.")
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--dest-root", type=Path, default=default_dest_root())
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    source = args.source.resolve()
    dest = (args.dest_root / SKILL_NAME).resolve()
    copied = copy_skill(source, dest, force=args.force, dry_run=args.dry_run)
    action = "Would copy" if args.dry_run else "Copied"
    print(f"{action} {len(copied)} files to {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
