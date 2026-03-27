#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import yaml  # type: ignore
except ModuleNotFoundError:
    yaml = None


REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_ROOT = REPO_ROOT / "claude" / "skills"
MANIFEST_PATH = SKILLS_ROOT / "manifest.yaml"
README_PATH = REPO_ROOT / "README.md"
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
MATURITY_BANNER_RE = re.compile(r"^> Maturity: `(?P<maturity>mature|draft)`(?:\s|$)", re.MULTILINE)
README_MATURITY_ROW_RE = re.compile(r"^\|\s*`(?P<skill>[^`]+)`\s*\|\s*(?P<maturity>mature|draft)\s*\|", re.MULTILINE)
REQUIRED_SKILL_SECTIONS = [
    "## Overview",
    "## Workflow",
    "## Audit",
    "## Build Tips",
    "## Output Requirements",
]


def load_manifest() -> dict:
    text = MANIFEST_PATH.read_text(encoding="utf-8")
    if yaml is not None:
        data = yaml.safe_load(text) or {}
        skills = data.get("skills")
        if not isinstance(skills, dict):
            raise ValueError("manifest.yaml must contain a top-level 'skills' mapping")
        return skills

    # Minimal fallback parser for this repo's simple manifest format.
    skills: dict[str, dict[str, str]] = {}
    current_skill: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not line or line.lstrip().startswith("#"):
            continue
        if line == "skills:":
            continue
        if line.startswith("  ") and not line.startswith("    ") and line.endswith(":"):
            current_skill = line.strip()[:-1]
            skills[current_skill] = {}
            continue
        if line.startswith("    ") and current_skill and ":" in line:
            key, value = line.strip().split(":", 1)
            skills[current_skill][key.strip()] = value.strip().strip('"').strip("'")

    if not skills:
        raise ValueError("manifest.yaml must contain a top-level 'skills' mapping")
    return skills


def strip_fenced_code(text: str) -> str:
    output: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            output.append(line)
    return "\n".join(output)


def validate_relative_links(markdown_file: Path) -> list[str]:
    errors: list[str] = []
    text = strip_fenced_code(markdown_file.read_text(encoding="utf-8"))
    for link in MARKDOWN_LINK_RE.findall(text):
        if link.startswith(("http://", "https://", "#", "mailto:")):
            continue
        rel = link.split("#", 1)[0]
        if not rel:
            continue
        target = (markdown_file.parent / rel).resolve()
        if not target.exists():
            errors.append(f"{markdown_file.relative_to(REPO_ROOT)} -> missing link target: {link}")
    return errors


def validate_skill_maturity_banner(skill_file: Path, expected_maturity: str) -> list[str]:
    errors: list[str] = []
    text = skill_file.read_text(encoding="utf-8")
    match = MATURITY_BANNER_RE.search(text)
    if not match:
        errors.append(
            f"{skill_file.relative_to(REPO_ROOT)}: missing required maturity banner "
            "(expected format: > Maturity: `mature|draft` ...)"
        )
        return errors

    actual_maturity = match.group("maturity")
    if actual_maturity != expected_maturity:
        errors.append(
            f"{skill_file.relative_to(REPO_ROOT)}: maturity banner '{actual_maturity}' "
            f"does not match manifest '{expected_maturity}'"
        )

    return errors


def validate_skill_sections(skill_file: Path) -> list[str]:
    errors: list[str] = []
    text = skill_file.read_text(encoding="utf-8")
    for section in REQUIRED_SKILL_SECTIONS:
        if section not in text:
            errors.append(f"{skill_file.relative_to(REPO_ROOT)}: missing required section '{section}'")
    return errors


def validate_readme_maturity_table(manifest: dict) -> list[str]:
    errors: list[str] = []
    text = README_PATH.read_text(encoding="utf-8")
    rows = {match.group("skill"): match.group("maturity") for match in README_MATURITY_ROW_RE.finditer(text)}
    expected = {name: meta.get("maturity") for name, meta in manifest.items()}

    if rows != expected:
        errors.append(f"README maturity table does not match manifest: readme={rows}, manifest={expected}")

    return errors


def main() -> int:
    errors: list[str] = []
    manifest = load_manifest()
    discovered = sorted(path.name for path in SKILLS_ROOT.iterdir() if path.is_dir() and (path / "SKILL.md").exists())

    if sorted(manifest.keys()) != discovered:
        errors.append(
            "manifest skill set does not match local skill directories: "
            f"manifest={sorted(manifest.keys())}, discovered={discovered}"
        )
    errors.extend(validate_readme_maturity_table(manifest))

    required_files = [
        "SKILL.md",
        "references/audit-checklist.md",
        "references/build-tips.md",
    ]

    for name in discovered:
        skill_dir = SKILLS_ROOT / name
        skill_file = skill_dir / "SKILL.md"
        meta = manifest.get(name, {})
        maturity = meta.get("maturity")
        if maturity not in {"mature", "draft"}:
            errors.append(f"{name}: maturity must be 'mature' or 'draft'")
        else:
            errors.extend(validate_skill_maturity_banner(skill_file, maturity))
        errors.extend(validate_skill_sections(skill_file))

        for rel in required_files:
            if not (skill_dir / rel).exists():
                errors.append(f"{name}: missing required file {rel}")

        examples = list((skill_dir / "references" / "examples").glob("*.md")) if (skill_dir / "references" / "examples").exists() else []
        scenario_modules = list((skill_dir / "references").glob("conditional-*.md")) + list(
            (skill_dir / "references").glob("stack-*.md")
        )
        if maturity == "mature" and len(examples) < 2:
            errors.append(f"{name}: mature skills must include at least two examples under references/examples/")
        if maturity == "mature" and not scenario_modules:
            errors.append(f"{name}: mature skills must include at least one conditional-* or stack-* module")

        for markdown_file in skill_dir.rglob("*.md"):
            errors.extend(validate_relative_links(markdown_file))

    if errors:
        print("Skill validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print("Skill validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
