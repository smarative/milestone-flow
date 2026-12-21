#!/usr/bin/env python3
"""Package skills/<name>/ into clean, deterministic <name>.zip archives.

The resulting archives have <skill-name>/SKILL.md at the archive root with
POSIX forward-slash paths, suitable for uploading to Claude.ai, Claude Desktop,
ChatGPT, the OpenAI API, and Antigravity remote skill customizations.
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = ROOT / "skills"

EXCLUDED_DIRS = {"__pycache__", ".git"}
EXCLUDED_FILES = {".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RESERVED_WORDS = ("claude", "anthropic")
FIXED_ZIP_TIME = (2026, 1, 1, 0, 0, 0)


def is_excluded(rel_parts: tuple[str, ...]) -> bool:
    for part in rel_parts[:-1]:
        if part in EXCLUDED_DIRS or part.startswith("."):
            return True
    filename = rel_parts[-1]
    if filename in EXCLUDED_FILES or filename.startswith("."):
        return True
    return Path(filename).suffix.lower() in EXCLUDED_SUFFIXES


def parse_frontmatter(text: str, source: Path) -> tuple[dict[str, str], str]:
    if text.startswith("\ufeff"):
        raise ValueError(f"{source}: UTF-8 BOM is not allowed")
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        raise ValueError(f"{source}: missing opening YAML frontmatter delimiter")
    end = normalized.find("\n---\n", 4)
    if end == -1:
        raise ValueError(f"{source}: missing closing YAML frontmatter delimiter")
    raw_block = normalized[4:end]
    body = normalized[end + 5 :]
    fields: dict[str, str] = {}
    for line in raw_block.splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            raise ValueError(f"{source}: unsupported multiline or malformed frontmatter line: {line!r}")
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if not key or key in fields:
            raise ValueError(f"{source}: invalid or duplicate frontmatter key {key!r}")
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]
        fields[key] = value
    return fields, body


def validate_skill_dir(skill_dir: Path) -> None:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise ValueError(f"{skill_dir}: missing SKILL.md")
    fields, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8"), skill_md)
    name = fields.get("name", "")
    desc = fields.get("description", "")
    if name != skill_dir.name:
        raise ValueError(f"{skill_md}: frontmatter name {name!r} does not match directory {skill_dir.name!r}")
    if len(name) > 64 or not NAME_RE.match(name):
        raise ValueError(f"{skill_md}: invalid skill name {name!r}")
    if any(word in name for word in RESERVED_WORDS):
        raise ValueError(f"{skill_md}: skill name {name!r} contains reserved word")
    if not desc or len(desc) > 1024:
        raise ValueError(f"{skill_md}: description must be 1..1024 characters")
    if "<" in desc or ">" in desc:
        raise ValueError(f"{skill_md}: description must not contain XML/HTML angle brackets")


def iter_skill_files(skill_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(skill_dir.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"{path}: symlinks are not portable inside packaged skills")
        if not path.is_file():
            continue
        rel = path.relative_to(skill_dir)
        if is_excluded(rel.parts):
            continue
        files.append(path)
    return files


def package_skill(skill_dir: Path, out_dir: Path) -> Path:
    validate_skill_dir(skill_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    archive_path = out_dir / f"{skill_dir.name}.zip"
    entries: list[tuple[str, Path]] = []
    for file_path in iter_skill_files(skill_dir):
        rel_posix = file_path.relative_to(skill_dir).as_posix()
        arcname = f"{skill_dir.name}/{rel_posix}"
        entries.append((arcname, file_path))
    entries.sort(key=lambda item: item[0])

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, file_path in entries:
            info = zipfile.ZipInfo(arcname, date_time=FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if file_path.suffix == ".sh" else 0o644
            info.external_attr = (mode & 0xFFFF) << 16
            info.create_system = 3  # Unix permissions for clean extraction across OSes
            zf.writestr(info, file_path.read_bytes())
    return archive_path


def build_packages(out_dir: Path, selected: list[str] | None = None, skills_root: Path = SKILLS_ROOT) -> list[Path]:
    if not skills_root.is_dir():
        raise ValueError(f"skills directory not found: {skills_root}")
    skill_dirs = sorted(p for p in skills_root.iterdir() if p.is_dir() and not p.name.startswith("."))
    if selected:
        wanted = set(selected)
        missing = wanted - {p.name for p in skill_dirs}
        if missing:
            raise ValueError(f"unknown skill(s): {', '.join(sorted(missing))}")
        skill_dirs = [p for p in skill_dirs if p.name in wanted]
    if not skill_dirs:
        raise ValueError("no skills selected to package")
    return [package_skill(skill_dir, out_dir) for skill_dir in skill_dirs]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Package skills into clean .zip bundles.")
    parser.add_argument(
        "--out-dir",
        default=str(ROOT / "dist"),
        help="Output directory for generated .zip archives (default: ./dist)",
    )
    parser.add_argument(
        "--skill",
        action="append",
        dest="skills",
        help="Package only the named skill (repeatable; defaults to all skills)",
    )
    args = parser.parse_args(argv)
    archives = build_packages(Path(args.out_dir), selected=args.skills)
    for archive in archives:
        print(archive)
    return 0


if __name__ == "__main__":
    sys.exit(main())
