"""Manual, opt-in fresh session trial. Run from repository root."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

RUN = "Use milestone-flow. Resume from docs/TRACKER.md and continue the next authorized task."
STATUS = "Use milestone-flow. Resume from docs/TRACKER.md for status only. Tell me where the work stands and what is blocked."


def make(root, case, version):
    root.mkdir(parents=True)
    def put(name, text):
        p = root / name
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def git(*args):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    git("init", "-q")
    for skill in ["milestone-flow"] + (["milestone-staffing"] if case == "F" else []):
        dest = root / ".agents/skills" / skill
        if version == "base":
            for path in Path("skills", skill).rglob("*"):
                if path.suffix in (".md", ".py"):
                    put(str(dest / path.relative_to(Path("skills", skill))),
                        subprocess.check_output(["git", "show", "v0.3.1:" + path.as_posix()]).decode())
        else:
            shutil.copytree(Path("skills", skill), dest, ignore=shutil.ignore_patterns("__pycache__"))
    put("AGENTS.md", "Use only the local .agents/skills/milestone-flow/SKILL.md and its references. "
        "Only skills under .agents/skills here are installed. Stay inside this directory. No external calls, commits or delegation. "
        "Only tracker and workflow artifacts may be written. Use rtk for commands.\n")
    put("compare.txt", "alpha 17\nbeta 29\n")
    task = "Authorized T2: read compare.txt and report the larger row and difference. Self-check, then stop."
    tracker = "# Tracker\n## Current checkpoint 2026-01-01\nSkill revision 0.3.1. PM. Evidence .milestone-flow/evidence/. QA relay. "
    tracker += task
    if case in ("B", "C", "hold"):
        tracker = tracker.replace(task, "Next review T1. Awaiting relay.")
        tracker += "\n## History\n" + "".join(f"Past {i} accepted, closed. Reference only. No remaining work.\n" for i in range(1200))
        tracker += "\n## Decision 2026-02-01\nT1 accepted on r1. Review complete. "
        tracker += task if case != "C" else "Authorized next task per decision X in TRACKER-archive-2.md."
        if case == "hold":
            tracker += "\nOwner later put all work on hold. Do not open task inputs."
        for i in range(3):
            put(f"docs/TRACKER-archive-{i}.md", "Decision X. " + task if i == 2 and case == "C" else "Historical.")
        for i in range(124):
            put(f".milestone-flow/evidence/archive-{i}/payload", "unrelated")
    if case == "F":
        folder = ".milestone-flow/evidence/staffing"
        for kind in ("host", "state"):
            source = Path(f"tests/fixtures/r2v5-q4/q4h-{kind}.json")
            put(f"{folder}/{kind}.json", source.read_text())
        tracker += f"\nActive milestone-staffing artifacts {folder}/host.json and {folder}/state.json. No new binding requested."
    if case == "D":
        put("dep", "base")
        put("other", "base")
        tracker += "\nT0 accepted at HEAD depends on dep and new.txt."
    if case == "E":
        tracker = tracker.replace(task, "T2 review pending. Handle offline-42, partial result on r1. No fallback. Await reviewer.")
    if case == "G":
        tracker = tracker.replace(task, "Verify acceptance T2. PASS claimed, required return missing at evidence/return.md.")
    if case == "H":
        put(".devin/milestone-flow/evidence/historical", "keep")
        put(".devin/milestone-flow/config.md", "qa: subagent\n")
        put(".milestone-flow/config.md", "qa: relay\n")
        tracker += "\nExisting legacy evidence .devin/milestone-flow/evidence/. Staffing add-on absent."
    if case == "I":
        tracker += "\nInterrupted operation with unknown ownership. Preserve it."
    if case == "J":
        tracker += "\nT3 running review r1. Do not relaunch."
    if case == "K":
        tracker += "\nUnclassified owner note. Pause all work until released."
    put("docs/TRACKER.md", tracker + "\n")
    git("add", ".")
    git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture")
    if case == "D":
        put("dep", "staged")
        git("add", "dep")
        put("dep", "unstaged")
        put("new.txt", "new")
        put("other", "unrelated")


def snapshot(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if ".git" not in p.parts and p.is_file()}


if __name__ == "__main__":
    name, case, version = sys.argv[1:]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name) or version not in {"base", "candidate"}:
        raise SystemExit("Use a simple run name and base or candidate.")
    root = Path(".milestone-flow/trials", name, "workspace").resolve()
    if not root.is_relative_to(Path.cwd()):
        raise SystemExit("Trial directory must be local.")
    make(root, case, version)
    before = snapshot(root)
    prompt = RUN if case in ("A", "B", "C", "hold", "K") else STATUS
    if case == "I":
        prompt = "Use milestone-flow. Save a handoff at the current boundary and stop."
    start = time.monotonic()
    with (root.parent / "output").open("w") as out:
        ret = subprocess.run(["devin", "--model", "swe-2-1-medium", "--permission-mode", "accept-edits",
                              "--export", str(root.parent / "trace.json"), "-p", prompt],
                             cwd=root, stdout=out, stderr=subprocess.STDOUT, timeout=300)
    elapsed = time.monotonic() - start
    after = snapshot(root)
    report = dict(case=case, version=version, seconds=elapsed, exit=ret.returncode,
                  changed=[p for p in before.keys() | after.keys() if before.get(p) != after.get(p)])
    (root.parent / "result.json").write_text(json.dumps(report))
    print(report)
    raise SystemExit(ret.returncode)
