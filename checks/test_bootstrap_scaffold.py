#!/usr/bin/env python3
"""Acceptance test for the new-folder branches of hooks/project-manifest-bootstrap.sh
(SPEC-project-scaffold §6).

    python3 checks/test_bootstrap_scaffold.py [--hook <path>]

Builds a fake home folder (HOME points at it), runs the hook the way Claude Code does, and checks
both branches, the skips, the name filter, --json, the budget and the time limit. Prints one line
per failed case, then `N/M cases passed`. Exit 0 only when every case passes.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "hooks" / "project-manifest-bootstrap.sh"
if "--hook" in sys.argv:
    HOOK = Path(sys.argv[sys.argv.index("--hook") + 1]).resolve()
BUDGET_TOKENS = 250
DAY = 86400
results = []


def case(name, ok, why=""):
    results.append((name, bool(ok), why))


def run(home: Path, cwd: Path, mode=None):
    env = {"HOME": str(home), "PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    payload = json.dumps({"hook_event_name": "SessionStart", "cwd": str(cwd)})
    args = ["/bin/bash", str(HOOK)] + ([mode] if mode else [])
    t0 = time.monotonic()
    r = subprocess.run(args, input=payload, capture_output=True, text=True, cwd=str(cwd), env=env, timeout=20)
    return r.returncode, r.stdout, time.monotonic() - t0


def age(p: Path, days: float):
    t = time.time() - days * DAY
    os.utime(p, (t, t))


def folder(root: Path, name: str, days: float = 0, files=()):
    d = root / name
    d.mkdir(parents=True)
    for f in files:
        q = d / f
        if f.endswith("/"):
            q.mkdir(parents=True)
        else:
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_text("x")
    if days:
        age(d, days)
    return d


def main():
    if not HOOK.exists():
        print(f"FAIL setup: {HOOK} does not exist")
        print("0/1 cases passed")
        return 1
    with tempfile.TemporaryDirectory() as td:
        base = Path(td).resolve()

        # ---- home A: a mix of new, old, marked, skipped and oddly named folders
        home = base / "homeA"
        claude = home / "Documents/Claude"
        proj = claude / "Projects"
        proj.mkdir(parents=True)
        (home / "Claude").symlink_to(claude)  # the ~/Claude symlink
        scratch = home / "Library/Application Support/Claude/scratch-workspaces/s1/w1"
        scratch.mkdir(parents=True)
        eng = claude / "Engagements/contoso"
        eng.mkdir(parents=True)

        folder(proj, "Old Project", days=30, files=["AGENTS.md"])  # old, missing CLAUDE.md
        folder(proj, "Older Bare", days=40)  # old, missing both
        folder(proj, "Deferred Old", days=30, files=[".project-standard-deferred"])
        folder(proj, "Standard Old", days=30, files=["AGENTS.md", "CLAUDE.md"])
        folder(proj, "Marked New", files=["skills/"])  # new but holds a marker → not new
        folder(proj, "_archive")
        folder(proj, "_scratch")
        folder(proj, ".hidden")
        folder(proj, "evil$(touch pwned)")
        folder(proj, "Trailing\n")  # a name ending in a newline must never print
        news = []
        for i in range(6):
            news.append(folder(proj, f"Fresh {i}", files=["brief.pdf"]))
            age(news[-1], 6 - i)  # Fresh 5 is newest (1 day), Fresh 0 oldest (6 days)
        folder(proj, "Week Old", days=8)  # outside 7 days, no markers

        # Branch 1: no folder attached
        for label, cwd in [("home", home), ("~/Documents/Claude", claude), ("projects root", proj),
                           ("scratch workspace", scratch)]:
            code, out, secs = run(home, cwd)
            case(f"branch 1 from {label}: exit 0", code == 0, out)
            case(f"branch 1 from {label}: offers project-start", "project-start" in out, out)
        code, out, secs = run(home, home)
        shown = [f"Fresh {i}" for i in range(6) if f'"Fresh {i}"' in out]
        case("branch 1 names at most 5 new folders", shown == [f"Fresh {i}" for i in range(1, 6)], shown)
        pos = [out.find(f'"Fresh {i}"') for i in (5, 4, 3, 2, 1)]
        case("branch 1 lists newest first", all(p >= 0 for p in pos) and pos == sorted(pos), pos)
        case("branch 1 says the names are data", "data" in out.lower(), out)
        case("branch 1 says to move the session first", "move" in out.lower(), out)
        for bad in ("Old Project", "Older Bare", "Standard Old", "Marked New", "_archive", "_scratch", ".hidden", "Week Old", "Deferred Old"):
            case(f"branch 1 does not name {bad!r}", f'"{bad}"' not in out, out)
        case("unusual name never printed", "evil" not in out and "pwned" not in out, out)
        case("name with a trailing newline never printed", "Trailing" not in out, out)
        case("no file created by the odd name", not (proj / "pwned").exists() and not Path("pwned").exists())
        case("branch 1 within budget", len(out) / 4 <= BUDGET_TOKENS, f"~{len(out) // 4} tokens")
        case("branch 1 under 1 second", secs < 1.0, f"{secs:.2f}s")

        # Branch 2: folder attached inside the projects root
        (news[5] / "sub").mkdir()
        code, out, _ = run(home, news[5] / "sub")
        case("branch 2 new folder (from a subfolder) offers project-start", code == 0 and "project-start" in out and '"Fresh 5"' in out, out)
        code, out, _ = run(home, proj / "Old Project")
        want = '"Old Project" is not to the project standard (missing: CLAUDE.md); restructure later.'
        case("branch 2 old folder: exact note", out.strip() == want, out)
        code, out, _ = run(home, proj / "Older Bare")
        want = '"Older Bare" is not to the project standard (missing: AGENTS.md, CLAUDE.md); restructure later.'
        case("branch 2 old folder missing both: exact note", out.strip() == want, out)
        code, out, _ = run(home, proj / "Deferred Old")
        case("branch 2 deferred folder prints nothing", code == 0 and out.strip() == "", out)
        code, out, _ = run(home, proj / "Standard Old")
        case("branch 2 standard folder prints nothing", code == 0 and out.strip() == "", out)
        code, out, _ = run(home, home / "Claude/Projects/Old Project")
        case("branch 2 through the ~/Claude symlink", "not to the project standard" in out, out)
        code, out, _ = run(home, proj / "Marked New")
        case("branch 2 new folder holding a marker gets the note, not the offer",
             "project-start" not in out and "not to the project standard" in out, out)

        # Elsewhere: nothing
        code, out, _ = run(home, eng)
        case("engagement folder prints nothing", code == 0 and out.strip() == "", out)
        outside = base / "elsewhere"
        outside.mkdir()
        code, out, _ = run(home, outside)
        case("folder outside the projects root prints nothing", code == 0 and out.strip() == "", out)

        # --json is unchanged
        for cwd in (home, proj / "Old Project", news[5]):
            code, out, _ = run(home, cwd, "--json")
            case(f"--json prints exactly {{}} ({cwd.name})", code == 0 and out.strip() == "{}", out)

        # A manifest wins: the manifest block, no scaffold text
        mp = folder(proj, "Managed", days=30)
        (mp / "project.toml").write_text(
            '[project]\nspec_version = 1\nid = "managed"\nname = "Managed"\nkind = "folder"\nrepo = "none"\nstatus = "active"\n')
        code, out, _ = run(home, mp)
        case("manifest folder prints the manifest block only",
             "[project manifest · managed" in out and "project-start" not in out and "project standard" not in out, out)

        # ---- home B: no new folders → branch 1 prints nothing
        homeb = base / "homeB"
        pb = homeb / "Documents/Claude/Projects"
        pb.mkdir(parents=True)
        folder(pb, "Ancient", days=90)
        code, out, _ = run(homeb, homeb)
        case("branch 1 with no new folders prints nothing", code == 0 and out.strip() == "", out)

        # ---- home C: no projects root at all → nothing, exit 0
        homec = base / "homeC"
        homec.mkdir()
        code, out, _ = run(homec, homec)
        case("missing projects root prints nothing", code == 0 and out.strip() == "", out)

        # ---- home D: 400 folders → still under 1 second, still within budget
        homed = base / "homeD"
        pd = homed / "Documents/Claude/Projects"
        pd.mkdir(parents=True)
        for i in range(400):
            folder(pd, f"P{i:03d}", files=["AGENTS.md"] if i % 2 else ())
        code, out, secs = run(homed, homed)
        case("400 folders: under 1 second", secs < 1.0, f"{secs:.2f}s")
        case("400 folders: within budget", len(out) / 4 <= BUDGET_TOKENS, f"~{len(out) // 4} tokens")
        case("400 folders: at most 5 names", sum(1 for i in range(400) if f'"P{i:03d}"' in out) <= 5, out[:300])

        # ---- the hook never writes: the fake home tree is unchanged by all runs above
        before = sorted(str(p) for p in home.rglob("*"))
        run(home, home); run(home, proj / "Old Project")
        case("hook writes nothing", sorted(str(p) for p in home.rglob("*")) == before)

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
