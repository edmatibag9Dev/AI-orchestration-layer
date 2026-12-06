#!/usr/bin/env python3
"""Acceptance test for skills/project-start/scripts/check_contracts.py (SPEC-project-scaffold §4.4).

Scaffolds the two fixture projects with scaffold.py, checks that a fresh project passes, then breaks
one contract per case. Prints one line per failed case, then `N/M cases passed`. Exit 0 only when
every case passes. Needs scaffold.py (round 1) and git.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills/project-start/scripts"
CHECK = SCRIPTS / "check_contracts.py"
SCAFFOLD = SCRIPTS / "scaffold.py"
FIX = REPO / "checks/fixtures/scaffold"
TOML = '[project]\nspec_version = 1\nid = "{id}"\nname = "{id}"\nkind = "folder"\nrepo = "none"\nstatus = "active"\n'
results = []


def case(name, ok, why=""):
    results.append((name, bool(ok), why))


def sh(args, cwd=None):
    p = subprocess.run(args, capture_output=True, text=True, cwd=cwd, timeout=60)
    return p.returncode, p.stdout + p.stderr


def check(project: Path):
    return sh([sys.executable, "-I", str(CHECK), str(project)])


def levels(out, level):
    return [l for l in out.splitlines() if l.startswith(level + " ")]


def make(tmp: Path, fixture: str, name: str, tools: Path):
    target = tmp / name
    target.mkdir()
    intake = FIX / fixture
    base = [sys.executable, "-I", str(SCAFFOLD), "--answers", str(intake), "--dir", str(target), "--tools", str(tools)]
    code, out = sh(base + ["--dry-run"])
    m = re.search(r"^digest: ([0-9a-f]{64})$", out, re.M)
    if code != 0 or not m:
        raise RuntimeError(f"scaffold dry run failed for {fixture}: {out[-300:]}")
    code, out = sh(base + ["--expect", m.group(1)])
    if code != 0:
        raise RuntimeError(f"scaffold failed for {fixture}: {out[-300:]}")
    slug = json.loads(intake.read_text())["slug"]
    (target / "project.toml").write_text(TOML.format(id=slug))
    return target


def main():
    for p in (CHECK, SCAFFOLD):
        if not p.exists():
            print(f"FAIL setup: {p} does not exist")
            print("0/1 cases passed")
            return 1
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        tools = SCRIPTS  # the real tools: their own text (e.g. "{{" in check_output.py) must not trip the checks
        n = [0]

        def fresh(fixture="intake-repeatable.json"):
            n[0] += 1
            return make(tmp, fixture, f"p{n[0]}", tools)

        def edit(path: Path, old, new):
            t = path.read_text()
            if old not in t:
                raise RuntimeError(f"test setup: {old!r} not in {path.name}")
            path.write_text(t.replace(old, new, 1))

        def expect(name, project, code_want, level="FAIL", needle=None):
            code, out = check(project)
            lines = levels(out, level)
            ok = code == code_want and (not needle or any(needle.lower() in l.lower() for l in lines))
            case(name, ok, f"exit {code}; " + out[-400:])

        # fresh projects pass
        p = fresh()
        code, out = check(p)
        case("fresh repeatable project exits 0", code == 0, out[-600:])
        case("summary line", re.search(r"^\d+ FAIL, \d+ WARN$", out, re.M), out[-200:])
        case("step stubs WARN while there is no run folder", any("STUB" in l for l in levels(out, "WARN")), out[-400:])
        o = fresh("intake-oneoff.json")
        code, out = check(o)
        case("fresh one-off project exits 0", code == 0, out[-600:])

        # project.toml
        p = fresh(); (p / "project.toml").unlink()
        expect("missing project.toml → FAIL", p, 1, needle="project.toml")

        # AGENTS.md
        p = fresh(); a = p / "AGENTS.md"
        a.write_text("# AGENTS.md\n" + a.read_text().split("\n", 1)[1])
        expect("AGENTS.md first line changed → FAIL", p, 1, needle="AGENTS.md")
        p = fresh(); edit(p / "AGENTS.md", "## Staging", "## Housekeeping")
        expect("AGENTS.md section missing → FAIL", p, 1, needle="Staging")
        p = fresh(); a = p / "AGENTS.md"; t = a.read_text()
        i, j = t.index("## Privacy"), t.index("## Verification gates")
        k = t.index("## Scope gate")
        a.write_text(t[:i] + t[j:k] + t[i:j] + t[k:])
        expect("AGENTS.md sections out of order → FAIL", p, 1, needle="AGENTS.md")
        p = fresh(); a = p / "AGENTS.md"
        a.write_text("\n".join(l for l in a.read_text().splitlines() if not l.startswith("| `project.toml`")) + "\n")
        expect("AGENTS.md without project.toml row → FAIL", p, 1, needle="project.toml")

        # CLAUDE.md
        p = fresh(); c = p / "CLAUDE.md"; c.write_text(c.read_text() + "\n".join(["- filler"] * 40) + "\n")
        expect("CLAUDE.md over 40 lines → FAIL", p, 1, needle="CLAUDE.md")
        p = fresh(); c = p / "CLAUDE.md"; c.write_text("@AGENTS.md\n" + c.read_text())
        expect("CLAUDE.md @ import → FAIL", p, 1, needle="@")
        p = fresh(); c = p / "CLAUDE.md"; c.write_text(c.read_text() + "\nMail goes to `team@example.com`.\n")
        code, out = check(p)
        case("@ inside a code span is allowed", code == 0, out[-400:])
        p = fresh(); edit(p / "CLAUDE.md", "## Connectors", "## Tools")
        expect("CLAUDE.md without ## Connectors → FAIL", p, 1, needle="Connectors")
        p = fresh(); c = p / "CLAUDE.md"; c.write_text(c.read_text().replace("AGENTS.md", "the guide"))
        expect("CLAUDE.md not naming AGENTS.md → FAIL", p, 1, needle="AGENTS.md")

        # skills and steps
        sk = "skills/weekly-report"
        p = fresh(); shutil.copy(p / sk / "steps/02-draft.md", p / sk / "steps/03-extra.md")
        expect("step file not in the SKILL table → FAIL", p, 1, needle="03-extra")
        p = fresh(); (p / sk / "steps/02-draft.md").unlink()
        expect("SKILL table lists a missing step file → FAIL", p, 1, needle="02-draft")
        p = fresh(); s = p / sk / "steps/01-gather.md"
        s.write_text("\n".join(l for l in s.read_text().splitlines() if "**Do NOT load:**" not in l) + "\n")
        expect("step file missing a Contract field → FAIL", p, 1, needle="01-gather")
        p = fresh(); s = p / sk / "steps/01-gather.md"
        s.write_text(s.read_text() + "\n> - **Check:** a second check line.\n")
        expect("step file with two Check lines → FAIL", p, 1, needle="01-gather")
        p = fresh(); edit(p / sk / "steps/01-gather.md", "`output-specs/report/SPEC.md`", "`output-specs/nope/SPEC.md`")
        expect("Reads path that does not resolve → FAIL", p, 1, needle="output-specs/nope/SPEC.md")

        # output specs
        p = fresh(); sp = p / "output-specs/report/SPEC.md"; edit(sp, "max_words_total = 600", "max_words_total = = 600")
        expect("unparseable SPEC toml → FAIL", p, 1, needle="report")
        p = fresh(); sp = p / "output-specs/report/SPEC.md"
        sp.write_text(re.sub(r"^sections = .*\n", "", sp.read_text(), flags=re.M))
        expect("SPEC toml without sections → FAIL", p, 1, needle="sections")
        p = fresh(); (p / "output-specs/report/template.md").unlink()
        expect("missing template.md → FAIL", p, 1, needle="template.md")
        p = fresh(); ex = p / "output-specs/report/example.md"; ex.write_text(ex.read_text() + "\nReal client text.\n")
        expect("changed example.md → FAIL", p, 1, needle="example.md")
        p = fresh(); edit(p / "output-specs/report/SPEC.md", "max_words_total = 600", "max_words_total = 500")
        code, out = check(p)
        case("changed SPEC.md → WARN only, exit 0", code == 0 and any("spec changed" in l.lower() for l in levels(out, "WARN")), out[-400:])
        p = fresh(); r = p / "REWORK.md"; r.write_text(r.read_text() + "\nSee {{name}}.\n")
        expect("{{ in a ledger file → FAIL", p, 1, needle="REWORK.md")

        # stubs and run folders
        p = fresh(); (p / "deliverables/_approved").mkdir()
        code, out = check(p)
        case("only _TEMPLATE and _approved → stubs still WARN", code == 0, out[-400:])
        (p / "deliverables/2026-12-week-49").mkdir()
        expect("a run folder exists → stub FAIL", p, 1, needle="STUB")

        # git ignore
        p = fresh()
        sh(["git", "init", "-q"], cwd=p)
        code, out = check(p)
        case("git repo with scaffold .gitignore passes", code == 0, out[-400:])
        (p / ".gitignore").write_text(".scaffold-tmp-*/\n")
        expect("output_root not ignored → FAIL GITIGNORE", p, 1, needle="GITIGNORE")

        # REWORK duplicates
        p = fresh(); r = p / "REWORK.md"
        r.write_text(r.read_text().rstrip("\n") + "\n| 2026-12-01 | report | Too wordy | Max 18 words a sentence | VOICE.md |\n"
                     "| 2026-12-08 | report | too wordy |  |  |\n")
        code, out = check(p)
        case("repeated REWORK problem with no rule → WARN, exit 0", code == 0 and any("rework" in l.lower() for l in levels(out, "WARN")), out[-400:])

        # exit 2
        code, out = check(tmp / "no-such-project")
        case("missing folder exits 2", code == 2, out[-200:])
        p = fresh(); (p / ".scaffold-ledger.json").write_text("{broken")
        code, out = check(p)
        case("unreadable ledger exits 2", code == 2, out[-200:])

    failed = [r for r in results if not r[1]]
    for name, _, why in failed:
        print(f"FAIL {name}: {why}".rstrip(": "))
    print(f"{len(results) - len(failed)}/{len(results)} cases passed")
    return 0 if not failed else 1


def _stopped(e):
    import traceback
    case("test ran to the end", False, "stopped early: " + "".join(traceback.format_exception_only(e)).strip())
    failed = [r for r in results if not r[1]]
    for name, _, why in failed:
        print(f"FAIL {name}: {why}".rstrip(": "))
    print(f"{len(results) - len(failed)}/{len(results)} cases passed")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - a crash must still print FAIL lines and a summary
        sys.exit(_stopped(e))
