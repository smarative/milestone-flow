"""Cross-agent skill recognition, frontmatter, budget, and packaging tests."""
from __future__ import annotations

import importlib.util
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = ROOT / "skills"

ALLOWED_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
    "disable-slash-command",
}

# Load scripts/package_skills.py without making scripts/ an import package.
_SPEC = importlib.util.spec_from_file_location(
    "package_skills", ROOT / "scripts" / "package_skills.py"
)
assert _SPEC and _SPEC.loader
package_skills = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(package_skills)


def slugify_heading(heading: str) -> str:
    cleaned = re.sub(r"[^\w -]", "", heading.lower())
    return cleaned.replace(" ", "-")


class SkillPortabilityTests(unittest.TestCase):
    def skill_dirs(self) -> list[Path]:
        dirs = sorted(p for p in SKILLS_ROOT.iterdir() if p.is_dir() and not p.name.startswith("."))
        self.assertGreaterEqual(len(dirs), 2)
        return dirs

    def test_antigravity_repo_manifest_discovers_all_skills(self) -> None:
        manifest_path = ROOT / ".agents" / "skills.json"
        self.assertTrue(manifest_path.is_file(), "Missing .agents/skills.json for repo discovery")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertIsInstance(manifest, dict)
        entries = manifest.get("entries")
        self.assertIsInstance(entries, list)
        self.assertTrue(entries, ".agents/skills.json entries must not be empty")

        discovered: set[str] = set()
        for entry in entries:
            self.assertIsInstance(entry, dict)
            rel_path = entry.get("path")
            self.assertIsInstance(rel_path, str)
            target_dir = (ROOT / rel_path).resolve()
            self.assertTrue(target_dir.is_dir(), f"Manifest entry does not exist: {rel_path}")
            for child in target_dir.iterdir():
                if child.is_dir() and (child / "SKILL.md").is_file():
                    discovered.add(child.name)

        expected = {p.name for p in self.skill_dirs()}
        self.assertEqual(discovered, expected)

    def test_frontmatter_meets_major_agent_standards(self) -> None:
        for skill_dir in self.skill_dirs():
            skill_md = skill_dir / "SKILL.md"
            raw_bytes = skill_md.read_bytes()
            self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"), f"{skill_md}: UTF-8 BOM breaks parsers")
            text = raw_bytes.decode("utf-8")
            fields, body = package_skills.parse_frontmatter(text, skill_md)

            unknown = set(fields) - ALLOWED_FRONTMATTER_KEYS
            self.assertFalse(unknown, f"{skill_md}: non-standard frontmatter keys: {sorted(unknown)}")
            package_skills.validate_skill_dir(skill_dir)

            desc = fields["description"]
            # Keep descriptions compact so large global libraries resist Antigravity/Codex budget eviction.
            self.assertLessEqual(
                len(desc),
                500,
                f"{skill_md}: description ({len(desc)} chars) exceeds 500-char eviction-safe budget",
            )
            # Plain single-line scalar with ": " inside unquoted YAML breaks strict parsers.
            raw_frontmatter = text.replace("\r\n", "\n").split("\n---\n", 1)[0][4:]
            for line in raw_frontmatter.splitlines():
                if not line.strip():
                    continue
                _, raw_val = line.split(":", 1)
                stripped = raw_val.strip()
                if not (
                    (stripped.startswith('"') and stripped.endswith('"'))
                    or (stripped.startswith("'") and stripped.endswith("'"))
                ):
                    self.assertNotIn(
                        ": ",
                        stripped,
                        f"{skill_md}: unquoted ': ' in YAML frontmatter value breaks strict YAML parsers",
                    )

            # Antigravity preloaded body limit (24,000 bytes) and Agent Skills line guideline (500 lines).
            self.assertLess(
                len(body.encode("utf-8")),
                24_000,
                f"{skill_md}: body exceeds Antigravity 24,000-byte preload limit",
            )
            self.assertLessEqual(
                len(body.splitlines()),
                500,
                f"{skill_md}: body exceeds Agent Skills 500-line recommendation",
            )

    def test_skill_bundles_are_self_contained_with_valid_links(self) -> None:
        link_re = re.compile(r"\]\(([^)]+)\)")
        for skill_dir in self.skill_dirs():
            resolved_root = skill_dir.resolve()
            for path in skill_dir.rglob("*"):
                self.assertFalse(path.is_symlink(), f"{path}: symlinks break zip/Windows installs")
                self.assertNotEqual(path.name, ".DS_Store", f"{path}: junk file inside skill")

            for md_file in sorted(skill_dir.rglob("*.md")):
                content = md_file.read_text(encoding="utf-8")
                for raw_link in link_re.findall(content):
                    if raw_link.startswith(("http://", "https://", "mailto:", "#")):
                        continue
                    rel_part, _, anchor = raw_link.partition("#")
                    target = (md_file.parent / rel_part).resolve()
                    self.assertTrue(
                        target == resolved_root or resolved_root in target.parents,
                        f"{md_file}: link {raw_link!r} escapes skill root {skill_dir.name}",
                    )
                    self.assertTrue(target.is_file(), f"{md_file}: broken relative link {raw_link!r}")
                    if anchor and target.suffix.lower() == ".md":
                        headings = re.findall(r"^#+ (.*)$", target.read_text(encoding="utf-8"), re.M)
                        slugs = {slugify_heading(h) for h in headings}
                        self.assertIn(
                            anchor,
                            slugs,
                            f"{md_file}: broken heading anchor #{anchor} in {rel_part}",
                        )

    def test_zip_packaging_is_clean_and_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Simulate a local skills tree containing __pycache__ and .DS_Store junk.
            staged_skills = tmp_path / "skills"
            for skill_dir in self.skill_dirs():
                for src in skill_dir.rglob("*"):
                    if src.is_file():
                        dst = staged_skills / src.relative_to(SKILLS_ROOT)
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        dst.write_bytes(src.read_bytes())
            junk_pycache = staged_skills / "milestone-staffing" / "scripts" / "__pycache__"
            junk_pycache.mkdir(parents=True, exist_ok=True)
            (junk_pycache / "staffing.cpython-314.pyc").write_bytes(b"junk")
            (staged_skills / "milestone-flow" / ".DS_Store").write_bytes(b"junk")

            out_a = tmp_path / "out_a"
            out_b = tmp_path / "out_b"
            archives_a = package_skills.build_packages(out_a, skills_root=staged_skills)
            archives_b = package_skills.build_packages(out_b, skills_root=staged_skills)

            self.assertEqual([p.name for p in archives_a], ["milestone-flow.zip", "milestone-staffing.zip"])
            for arc_a, arc_b in zip(archives_a, archives_b):
                self.assertEqual(arc_a.read_bytes(), arc_b.read_bytes(), f"{arc_a.name} is not deterministic")
                skill_name = arc_a.stem
                with zipfile.ZipFile(arc_a) as zf:
                    names = zf.namelist()
                    self.assertIn(f"{skill_name}/SKILL.md", names)
                    for entry in names:
                        self.assertNotIn("\\", entry)
                        self.assertTrue(entry.startswith(f"{skill_name}/"), entry)
                        self.assertNotIn("__pycache__", entry)
                        self.assertNotIn(".DS_Store", entry)
                        self.assertFalse(entry.endswith(".pyc"))


if __name__ == "__main__":
    unittest.main()
