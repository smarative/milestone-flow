"""Measure unique instruction bytes, independently of model token accounting."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "skills/milestone-flow"
BASE = json.loads((ROOT / "tests/fixtures/resume/baseline.json").read_text())


def sections(text):
    matches = re.split(r"(?m)(?=^## )", text)
    return {s.splitlines()[0][3:]: len(s.encode()) for s in matches if s.startswith("## ")}


def measure(root):
    def read(name):
        return (root / name).read_text(encoding="utf-8")

    p = sections(read("references/protocol.md"))
    transfer = read("references/session-transfer.md")
    start = len(read("SKILL.md").encode()) + p["Authority and continuity"] + p["PM decision loop"]
    t = sections(transfer)
    resume = (start + t["Input boundaries"] + t["Resume: reconcile, then continue"]
              + p["Checkpoint and evidence"])
    lookup = resume + p["Retrieve source context"]
    role = lookup + p["Minimal role card"] + p["Select review requirements before implementation"]
    return dict(activation=start, resume=resume, lookup=lookup,
                offer=lookup + p["Tracker archive"],
                first_role=role + len(read("references/staffing.md").encode()))


class Core(unittest.TestCase):
    def test_paths(self):
        paths = measure(CORE)
        self.assertLessEqual(paths["resume"], 34207)
        self.assertLess(paths["first_role"], BASE["first_role"])
        self.assertIn("Capture and revision binding", sections(
            (CORE / "references/protocol.md").read_text(encoding="utf-8")))

    def test_release_versions(self):
        versions = []
        for skill in [CORE, CORE.parent / "milestone-staffing"]:
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
            versions.append(re.findall(r"Skill revision: `([^`]+)`", text))
        version = re.search(r"^## ([0-9.]+) ", (ROOT / "CHANGELOG.md").read_text(
            encoding="utf-8"), re.M).group(1)
        self.assertEqual(versions, [[version], [version]])

    def test_long_working_resume(self):
        def prefix(filename, boundary):
            text = (CORE / "references" / filename).read_text(encoding="utf-8")
            start, marker, _ = text.partition("\n## " + boundary)
            self.assertTrue(marker)
            return start + "\n"

        protocol = prefix("protocol.md", "Capture and revision binding")
        transfer = prefix("session-transfer.md", "Handoff")
        self.assertEqual(set(sections(protocol)), {
            "Authority and continuity", "PM decision loop", "Checkpoint and evidence",
            "Retrieve source context", "Tracker archive", "Minimal role card",
            "Select review requirements before implementation"})
        self.assertEqual(set(sections(transfer)), {
            "Input boundaries", "Resume: reconcile, then continue"})
        total = len((protocol + transfer).encode()) + sum(
            len((CORE / f).read_text(encoding="utf-8").encode())
            for f in ["SKILL.md", "references/staffing.md"])
        self.assertLess(total, BASE["first_role"])

    def test_role_card_covers_selected_skills(self):
        text = (CORE / "references/protocol.md").read_text(encoding="utf-8")
        card = text.split("## Minimal role card\n", 1)[1].split("\n## ", 1)[0]
        for requirement in ("inspect its instructions", "inputs", "outputs", "evidence",
                            "permitted actions"):
            self.assertIn(requirement, card)

    def test_routes(self):
        skill = (CORE / "SKILL.md").read_text(encoding="utf-8")
        routes = {row.split("|")[1].strip(): row.split("|")[2]
                  for row in skill.splitlines() if row.startswith("| ")}
        self.assertEqual(re.findall(r"#([a-z-]+)", routes["Resume or status"]),
                         ["input-boundaries", "resume-reconcile-then-continue",
                          "checkpoint-and-evidence"])
        self.assertIn("#input-boundaries", routes.get("Refresh", ""))
        self.assertIn("#handoff-persist-provide-opener-stop", routes["Handoff"])
        self.assertIn("#archive-execution", routes["Perform tracker archive"])
        self.assertIn("#capture-and-revision-binding", skill)
        for doc in CORE.rglob("*.md"):
            if doc.name == "config-example.md":
                continue
            for link in re.findall(r"\]\(([^)]+\.md)(?:#[^)]*)?\)", doc.read_text(encoding="utf-8")):
                self.assertIn(Path(link).name, {"SKILL.md", "protocol.md", "staffing.md",
                                               "session-transfer.md", "config-example.md"},
                              "Account for new instruction paths in measure()")

    def test_links(self):
        for doc in CORE.rglob("*.md"):
            for link in re.findall(r"\]\(([^)]+\.md(?:#[^)]*)?)\)", doc.read_text(encoding="utf-8")):
                filename, _, anchor = link.partition("#")
                path = doc.parent / filename
                self.assertTrue(path.is_file(), link)
                if anchor:
                    headings = re.findall(r"^#+ (.*)$", path.read_text(encoding="utf-8"), re.M)
                    self.assertIn(anchor, [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                                          for h in headings], link)


if __name__ == "__main__":
    print(measure(CORE))
    unittest.main()
