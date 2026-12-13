#!/usr/bin/env python3
"""Acceptance test for skills/project-start/scripts/check_contracts.py (SPEC-project-scaffold §4.4, §10.4).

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

        p = fresh(); edit(p / "AGENTS.md", "## Glossary", "## Terms we use")
        expect("AGENTS.md without ## Glossary → FAIL", p, 1, needle="Glossary")
        p = fresh(); a = p / "AGENTS.md"
        a.write_text("\n".join(l for l in a.read_text().splitlines() if not l.startswith("| `GLOSSARY.md`")) + "\n")
        expect("AGENTS.md without GLOSSARY.md row → FAIL", p, 1, needle="GLOSSARY.md")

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

        p = fresh(); c = p / "CLAUDE.md"; c.write_text(c.read_text().replace("GLOSSARY.md", "the glossary"))
        expect("CLAUDE.md not naming GLOSSARY.md → FAIL", p, 1, needle="GLOSSARY.md")

        # glossaries (§10.4)
        p = fresh(); (p / "GLOSSARY.md").unlink()
        expect("missing GLOSSARY.md → FAIL GLOSSARY-MISSING", p, 1, needle="GLOSSARY-MISSING")
        p = fresh(); (p / "deliverables/_TEMPLATE/GLOSSARY.md").unlink()
        expect("missing _TEMPLATE/GLOSSARY.md → FAIL GLOSSARY-MISSING", p, 1, needle="_TEMPLATE/GLOSSARY.md")
        p = fresh(); edit(p / "GLOSSARY.md", "## Terms\n\n", "## Terms\n\nSome words.\n\n")
        expect("prose under ## Terms → FAIL GLOSSARY-FORMAT", p, 1, needle="GLOSSARY-FORMAT")
        p = fresh(); t = p / "deliverables/_TEMPLATE/GLOSSARY.md"; t.write_text(t.read_text().split("\n## Asked")[0] + "\n")
        expect("run template without Asked, not agreed → FAIL GLOSSARY-FORMAT", p, 1, needle="_TEMPLATE/GLOSSARY.md")
        p = fresh(); edit(p / "GLOSSARY.md", "| KPI | Key Performance Indicator |", "| KPI | Key Performance Index |")
        expect("intake row edited in place → FAIL GLOSSARY-UNAGREED", p, 1, needle="GLOSSARY-UNAGREED")
        p = fresh(); g = p / "GLOSSARY.md"
        g.write_text(g.read_text() + "| site | A work location |  |  | 2026-12-05 | intake |\n")
        expect("row claiming intake that the ledger lacks → FAIL GLOSSARY-UNAGREED", p, 1, needle="site")
        p = fresh(); g = p / "GLOSSARY.md"
        g.write_text(g.read_text() + "| site | A work location for the PMO |  |  | 2026-12-05 | intake |\n")
        expect("capitals in a Meaning that are not a term → FAIL GLOSSARY-FORMAT", p, 1, needle="PMO")

        # rows kept for all runs (one-off fixture: no step stubs, so run folders are allowed)
        kept = "| site | A work location |  |  | 2026-12-06 | run 2026-12-06 D1 |\n"
        o = fresh("intake-oneoff.json"); (o / "GLOSSARY.md").write_text((o / "GLOSSARY.md").read_text() + kept)
        code, out = check(o)
        case("project GLOSSARY.md grown past its ledger hash is not reported",
             not any("hash" in l for l in out.splitlines()), out[-400:])
        case("row whose run date has no folder here and is not committed → FAIL GLOSSARY-UNAGREED",
             code == 1 and any("GLOSSARY-UNAGREED" in l and "committed" in l for l in levels(out, "FAIL")), out[-400:])
        g = ["git", "-C", str(o), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        gitted = all(subprocess.run(c, capture_output=True).returncode == 0 for c in (
            ["git", "-C", str(o), "init", "-q"], g + ["add", "GLOSSARY.md"], g + ["commit", "-q", "-m", "glossary"]))
        code, out = check(o)
        case("row whose run date has no folder here but is committed passes",
             gitted and code == 0 and not levels(out, "FAIL"), out[-400:])
        run = o / "work/2026-12-06-first"; shutil.copytree(o / "work/_TEMPLATE", run)
        dec = run / "DECISIONS.md"
        owner_all = "| D1 | 2026-12-06 | Term site = A work location (all runs) | Asked in chat | owner |\n"
        dec.write_text(dec.read_text() + owner_all)
        code, out = check(o)
        case("row backed by its run's owner decision passes", code == 0 and not levels(out, "WARN"), out[-400:])
        dec.write_text(dec.read_text().replace("(all runs)", "(this run)"))
        expect("row whose run decision is for this run only → FAIL GLOSSARY-UNAGREED", o, 1, needle="GLOSSARY-UNAGREED")
        dec.write_text(dec.read_text().replace("(this run) | Asked in chat | owner", "(all runs) | Asked in chat | agent"))
        expect("row whose run decision is not the owner's → FAIL GLOSSARY-UNAGREED", o, 1, needle="owner")
        dec.write_text(dec.read_text().replace("| agent |", "| owner |"))
        (run / "MODE").write_text("unattended\n")
        expect("row kept for all runs in an unattended run → FAIL GLOSSARY-UNAGREED", o, 1, needle="unattended")
        o2 = fresh("intake-oneoff.json")
        (o2 / "GLOSSARY.md").write_text((o2 / "GLOSSARY.md").read_text() + kept.replace("run 2026-12-06 D1", "run 2026-12-06-first D1"))
        expect("Source naming the run folder → FAIL GLOSSARY-FORMAT", o2, 1, needle="run <YYYY-MM-DD> D<n>")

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

    # the glossary block is shared: the two byte-copied tools must hold the same code
    def block(path):
        text = path.read_text()
        start = text.find("# ── glossary (shared block)")
        end = text.find("# ── end of glossary (shared block)")
        return text[start:end] if start >= 0 and end > start else None
    b1, b2 = block(SCRIPTS / "check_output.py"), block(SCRIPTS / "check_contracts.py")
    case("glossary shared block is identical in check_output.py and check_contracts.py", b1 and b1 == b2)

    # the allowlist: same floor as check_output.py, used when VOICE cannot be read, only ever tightened
    import importlib.util
    def load(path, name):
        s = importlib.util.spec_from_file_location(name, path)
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        return m
    co, cc = load(SCRIPTS / "check_output.py", "co_mirror"), load(CHECK, "cc_mirror")
    case("ALLOWLIST_FLOOR mirrors check_output.py DEFAULT_LIMITS",
         list(cc.ALLOWLIST_FLOOR) == co.DEFAULT_LIMITS["acronym_allowlist"])
    with tempfile.TemporaryDirectory() as td:
        cc.VOICE_PATH = str(Path(td) / "no-such-VOICE.md")
        case("unreadable VOICE → the floor, not an empty allowlist", cc.Checker._allowlist() == set(cc.ALLOWLIST_FLOOR))
        v = Path(td) / "VOICE.md"
        cc.VOICE_PATH = str(v)
        v.write_text('```toml\nacronym_allowlist = ["FAIL", "PASS"]\n```\n')
        case("a shorter VOICE allowlist tightens", cc.Checker._allowlist() == {"FAIL", "PASS"})
        v.write_text('```toml\nacronym_allowlist = ["FAIL", "QA"]\n```\n')
        case("a VOICE allowlist that adds a token → the floor", cc.Checker._allowlist() == set(cc.ALLOWLIST_FLOOR))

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
