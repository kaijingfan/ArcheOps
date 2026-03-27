#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Install local ArcheOps skills into a Codex skills directory.")
    parser.add_argument("skills", nargs="*", help="Optional list of skill names to install. Defaults to all local skills.")
    parser.add_argument("--dest", default=str(Path.home() / ".codex" / "skills"), help="Destination skills directory.")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing installed skill.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parent.parent
    skills_root = repo_root / "claude" / "skills"
    source_dirs = sorted(path for path in skills_root.iterdir() if path.is_dir() and (path / "SKILL.md").exists())
    source_map = {path.name: path for path in source_dirs}

    requested = args.skills or list(source_map.keys())
    missing = [name for name in requested if name not in source_map]
    if missing:
      print(f"Unknown skills: {', '.join(missing)}", file=sys.stderr)
      return 1

    dest_root = Path(args.dest).expanduser()
    dest_root.mkdir(parents=True, exist_ok=True)

    installed: list[str] = []
    skipped: list[str] = []
    for name in requested:
        src = source_map[name]
        dest = dest_root / name
        if dest.exists():
            if not args.force:
                skipped.append(name)
                continue
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
        installed.append(name)

    if installed:
        print("Installed:")
        for name in installed:
            print(f"- {name}")
    if skipped:
        print("Skipped (already exists, use --force to overwrite):")
        for name in skipped:
            print(f"- {name}")

    print("Restart Codex to pick up new skills.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
