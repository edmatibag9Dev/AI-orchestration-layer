#!/usr/bin/env python3
"""Acceptance test for skills/project-start/scripts/scaffold.py (SPEC-project-scaffold §2-§4.1, §10.2).

Runs the scaffold on throwaway folders and prints one line per failed case, then `N/M cases passed`.
Exit 0 only when every case passes. Standard library only.
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCAFFOLD = REPO / "skills/project-start/scripts/scaffold.py"
TEMPLATES = REPO / "skills/project-start/templates"
FIX = REPO / "checks/fixtures/scaffold"
REP = json.loads((FIX / "intake-repeatable.json").read_text())
_spec = importlib.util.spec_from_file_location("glossary_rules", REPO / "skills/project-start/scripts/check_output.py")
LIB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(LIB)
ONE = json.loads((FIX / "intake-oneoff.json").read_text())

EXPECTED_REPEATABLE = sorted("""
.gitignore
AGENTS.md
CLAUDE.md
GLOSSARY.md
REWORK.md
deliverables/_TEMPLATE/DECISIONS.md
deliverables/_TEMPLATE/GLOSSARY.md
deliverables/_TEMPLATE/INDEX.md
deliverables/_TEMPLATE/SOURCES.md
deliverables/_TEMPLATE/STATE.md
deliverables/_TEMPLATE/checks/.keep
deliverables/_TEMPLATE/inputs/.keep
output-specs/client-note/SPEC.md
output-specs/client-note/example.md
output-specs/client-note/template.md
output-specs/report/SPEC.md
output-specs/report/example.md
output-specs/report/template.md
skills/weekly-report/SKILL.md
skills/weekly-report/checks/check_01_gather.py
skills/weekly-report/checks/check_02_draft.py
skills/weekly-report/steps/01-gather.md
skills/weekly-report/steps/02-draft.md
tools/check_contracts.py
tools/check_output.py
tools/render_docx.py
""".split())

EXPECTED_ONEOFF = sorted("""
.gitignore
AGENTS.md
CLAUDE.md
GLOSSARY.md
REWORK.md
output-specs/comparison/SPEC.md
output-specs/comparison/example.md
output-specs/comparison/template.md
tools/check_contracts.py
tools/check_output.py
tools/render_docx.py
work/_TEMPLATE/DECISIONS.md
work/_TEMPLATE/GLOSSARY.md
work/_TEMPLATE/INDEX.md
work/_TEMPLATE/SOURCES.md
work/_TEMPLATE/STATE.md
work/_TEMPLATE/checks/.keep
work/_TEMPLATE/inputs/.keep
""".split())

results = []


def case(name, ok, why=""):
    results.append((name, bool(ok), why))


def run(args):
    p = subprocess.run([sys.executable, "-I", str(SCAFFOLD), *args], capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout + p.stderr


def tree(d: Path):
    return sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file())


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def digest_of(out):
    m = re.search(r"^digest: ([0-9a-f]{64})$", out, re.M)
    return m.group(1) if m else None


def write_intake(tmp: Path, data, name="intake.json"):
    p = tmp / name
    p.write_text(json.dumps(data, indent=2))
    return p


def make_tools(tmp: Path):
    t = tmp / "toolsrc"
    t.mkdir()
    for n in ("check_output.py", "render_docx.py", "check_contracts.py"):
        (t / n).write_text(f"#!/usr/bin/env python3\n# stub {n} for the scaffold test\nprint('{n}')\n")
    return t


def scaffold(tmp: Path, data, target: Path, tools: Path):
    intake = write_intake(tmp, data, f"intake-{target.name}.json")
    common = ["--answers", str(intake), "--dir", str(target), "--tools", str(tools)]
    code, out = run(common + ["--dry-run"])
    dg = digest_of(out)
    if code != 0 or not dg:
        return code, out, None
    code2, out2 = run(common + ["--expect", dg])
    return code2, out + "\n" + out2, dg


def main():
    if not SCAFFOLD.exists():
        print(f"FAIL setup: {SCAFFOLD} does not exist")
        print("0/1 cases passed")
        return 1
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        tools = make_tools(tmp)

        # 1. dry run writes nothing and prints a digest, every path with a hash, and CLAUDE.md
        a = tmp / "a"; a.mkdir()
        intake = write_intake(tmp, REP)
        code, out = run(["--answers", str(intake), "--dir", str(a), "--tools", str(tools), "--dry-run"])
        case("dry-run exits 0", code == 0, out[-400:])
        case("dry-run writes nothing", tree(a) == [], str(tree(a)))
        case("dry-run prints digest", digest_of(out) is not None, out[-300:])
        listed = re.findall(r"^([0-9a-f]{64})  (\S+)$", out, re.M)
        case("dry-run lists every file with sha256", sorted(p for _, p in listed) == EXPECTED_REPEATABLE,
             str(sorted(set(EXPECTED_REPEATABLE) ^ {p for _, p in listed})))
        case("dry-run shows CLAUDE.md text", "Read `AGENTS.md` before acting" in out and "## Connectors" in out)
        dg = digest_of(out)

        # 2. real run needs --expect, and a wrong digest is refused
        code, out = run(["--answers", str(intake), "--dir", str(a), "--tools", str(tools)])
        case("real run without --expect refused", code != 0 and tree(a) == [], out[-300:])
        code, out = run(["--answers", str(intake), "--dir", str(a), "--tools", str(tools), "--expect", "0" * 64])
        case("wrong --expect refused, nothing written", code == 1 and tree(a) == [], out[-300:])

        # 3. real run writes exactly the expected tree plus the ledger
        code, out = run(["--answers", str(intake), "--dir", str(a), "--tools", str(tools), "--expect", dg])
        case("real run exits 0", code == 0, out[-400:])
        case("tree is exactly the spec's file list + ledger",
             tree(a) == sorted(EXPECTED_REPEATABLE + [".scaffold-ledger.json"]),
             str(sorted(set(tree(a)) ^ set(EXPECTED_REPEATABLE + [".scaffold-ledger.json"]))))
        case("no temp folder left", not any(p.name.startswith(".scaffold-tmp") for p in tmp.iterdir()))

        # 4. determinism: a second folder gets byte-identical files
        b = tmp / "b"; b.mkdir()
        code, out, _ = scaffold(tmp, REP, b, tools)
        same = code == 0 and all((a / p).read_bytes() == (b / p).read_bytes() for p in EXPECTED_REPEATABLE + [".scaffold-ledger.json"])
        case("two runs are byte-identical", same, out[-300:])

        # 5. no leftover template syntax anywhere
        leftovers = [p for p in tree(a) if "{{" in (a / p).read_text(errors="replace")]
        case("no {{ left in any file", not leftovers, str(leftovers))

        # 6. ledger
        try:
            led = json.loads((a / ".scaffold-ledger.json").read_text())
            files = led.get("files", {})
            ok = sorted(files) == EXPECTED_REPEATABLE and all(files[p] == sha(a / p) for p in files)
            case("ledger lists every file with its sha256", ok, str(sorted(files))[:300])
            case("ledger stores intake and its sha256", led.get("intake", {}).get("slug") == "weekly-report"
                 and re.fullmatch(r"[0-9a-f]{64}", str(led.get("intake_sha256", ""))))
            case("ledger digest equals dry-run digest", led.get("digest") == dg)
        except Exception as e:  # noqa: BLE001
            case("ledger readable", False, repr(e))

        # 7. tools are byte copies, executable
        for n in ("check_output.py", "render_docx.py", "check_contracts.py"):
            case(f"tools/{n} is a byte copy", (a / "tools" / n).read_bytes() == (tools / n).read_bytes())
        stub = a / "skills/weekly-report/checks/check_01_gather.py"
        case("step check stub is executable", os.access(stub, os.X_OK))
        p = subprocess.run([sys.executable, "-I", str(stub), "x"], capture_output=True, text=True)
        case("step check stub exits 1 with FAIL STUB", p.returncode == 1 and "FAIL STUB" in p.stdout and "SCAFFOLD-STUB" in stub.read_text())

        # 8. content: AGENTS.md
        ag = (a / "AGENTS.md").read_text()
        case("AGENTS.md first line", ag.splitlines()[0] == "# AGENTS.md — guide for AI agents working in this repo")
        heads = re.findall(r"^## (.+)$", ag, re.M)
        want = ["What this repo is", "File map", "The data contract", "How it works", "How to extend",
                "Privacy", "Verification gates", "Scope gate", "Staging", "Source documents", "Glossary"]
        order_ok = len(heads) == 11 and all(h.lower().startswith(w.lower()) for h, w in zip(heads, want))
        case("AGENTS.md has the 11 sections in order", order_ok, str(heads))
        case("AGENTS.md file map has project.toml row", re.search(r"^\| `project.toml` \|", ag, re.M))
        case("AGENTS.md file map has GLOSSARY.md row", re.search(r"^\| `GLOSSARY.md` \|", ag, re.M))
        case("AGENTS.md _TEMPLATE row lists GLOSSARY.md", re.search(r"^\| `deliverables/_TEMPLATE/` \|.*`GLOSSARY.md`", ag, re.M))
        gsec = ag[ag.index("## Glossary"):] if "## Glossary" in ag else ""
        case("AGENTS.md Glossary section holds the term protocol",
             all(w in gsec for w in ("**Load.**", "**Ask, then wait.**", "Term <term> = <meaning> (<scope>)",
                                     "`run <YYYY-MM-DD> D<n>`", "`MODE` file", "Only terms an output will use count",
                                     "Never touch terms to clear a FAIL")), gsec[:200])
        case("AGENTS.md lists both steps", "steps/01-gather.md" in ag and "steps/02-draft.md" in ag)
        case("AGENTS.md has no scope gate siblings text", "This project has no sibling projects." in ag)

        # 9. CLAUDE.md
        cl = (a / "CLAUDE.md").read_text()
        case("CLAUDE.md is at most 40 lines", len(cl.splitlines()) <= 40)
        case("CLAUDE.md has no @ import", not re.search(r"@[\w./~-]", cl))
        case("CLAUDE.md lists the connector", "**Google Drive:** read the week's notes" in cl)
        case("CLAUDE.md has the terms line",
             "- Terms — GLOSSARY.md; ask about any other term, never infer (AGENTS.md › Glossary). "
             "Writing — ~/.claude/brand/VOICE.md. Looks — ~/.claude/brand/BRAND.md." in cl.splitlines())
        case("CLAUDE.md keeps at most 5 rule lines", len([l for l in cl.split("## Connectors")[0].splitlines() if l.startswith("- ")]) <= 5)

        # 9b. glossaries (§10.1, §10.2)
        gl = (a / "GLOSSARY.md").read_text()
        parsed = LIB.parse_glossary(gl, "project")
        case("GLOSSARY.md passes §10.1", not parsed["problems"], str(parsed["problems"]))
        case("GLOSSARY.md has one row per intake item, in order",
             [r["term"] for r in parsed["rows"]] == ["KPI", "SOW"], str(parsed["rows"]))
        sow = parsed["rows"][1] if len(parsed["rows"]) > 1 else {}
        case("GLOSSARY.md row carries meaning, Not this, notes, Added and Source",
             sow.get("meaning") == "Statement of Work" and sow.get("not_this") == ["planting seeds", "to introduce an item"]
             and sow.get("notes") == "The signed scope of one piece of work." and sow.get("added") == "2026-12-05"
             and sow.get("source") == "intake", str(sow))
        case("GLOSSARY.md row text", "| SOW | Statement of Work | - planting seeds<br>- to introduce an item | "
             "The signed scope of one piece of work. | 2026-12-05 | intake |" in gl.splitlines())
        rg = LIB.parse_glossary((a / "deliverables/_TEMPLATE/GLOSSARY.md").read_text(), "run")
        case("run glossary template passes §10.1 with no rows", not rg["problems"] and not rg["rows"] and not rg["asked"], str(rg))
        case("step Reads (every run) lists both glossaries first",
             "> - **Reads (every run):** `GLOSSARY.md`, `<run>/GLOSSARY.md`, `output-specs/report/SPEC.md`"
             in (a / "skills/weekly-report/steps/01-gather.md").read_text())
        case("SKILL.md router loads both glossaries before step 1",
             "**Load the glossaries.** Before Step 1, read `deliverables/<run>/GLOSSARY.md`" in (a / "skills/weekly-report/SKILL.md").read_text())
        case("DECISIONS template gives D1 IDs and the term format",
             all(w in (a / "deliverables/_TEMPLATE/DECISIONS.md").read_text() for w in ("`D1`", "`owner`", "`Term <term> = <meaning> (<scope>)`")))
        st = (a / "deliverables/_TEMPLATE/STATE.md").read_text()
        case("STATE template points to the MODE file, and the run template holds none",
             "`MODE` file" in st and not (a / "deliverables/_TEMPLATE/MODE").exists())
        case("REWORK template sends term fixes to GLOSSARY.md", "Where is `GLOSSARY.md`" in (a / "REWORK.md").read_text())

        # 10. SPEC.md toml parses and carries the right values
        sp = (a / "output-specs/report/SPEC.md").read_text()
        blocks = re.findall(r"```toml\n(.*?)```", sp, re.S)
        try:
            t = tomllib.loads(blocks[0])
            case("report SPEC toml values", t["sections"] == ["Summary", "Findings", "Next steps"]
                 and t["max_words_total"] == 600 and t["format"] == "docx" and t["customer_facing"] is False
                 and t["section_max_words"] == {"Summary": 100, "Findings": 300}
                 and t["filename"] == "report-{date}.docx", str(t))
        except Exception as e:  # noqa: BLE001
            case("report SPEC toml parses", False, repr(e))
        case("docx SPEC check command has --docx and --run",
             re.search(r"check_output\.py --spec output-specs/report/SPEC\.md --run <run> --output <run>/report-\{date\}\.md --docx <run>/report-\{date\}\.docx", sp))
        cn = (a / "output-specs/client-note/SPEC.md").read_text()
        case("md SPEC check command has no --docx", "check_output.py --spec output-specs/client-note/SPEC.md" in cn and "--docx" not in cn)
        case("customer-facing SPEC mentions the review and --final", "--final" in cn and "client-note.review.md" in cn)

        # 11. template.md
        tp = (a / "output-specs/report/template.md").read_text()
        h2 = re.findall(r"^## (.+)$", tp, re.M)
        case("internal template sections", h2 == ["Summary", "Findings", "Next steps", "Provided documentation", "Sources"], str(h2))
        cp = re.findall(r"^## (.+)$", (a / "output-specs/client-note/template.md").read_text(), re.M)
        case("customer-facing template adds Open Questions",
             cp == ["Summary", "Progress", "Next phase", "Open Questions", "Provided documentation", "Sources"], str(cp))
        case("template placeholder text", tp.count("None yet — fill this section.") == 3)
        case("example.md is a pointer", "deliverables/_approved/report.md" in (a / "output-specs/report/example.md").read_text())

        # 12. step files
        s2 = (a / "skills/weekly-report/steps/02-draft.md").read_text()
        fields = ["Reads (this run):", "Reads (every run):", "Do NOT load:", "Writes:", "Check:"]
        case("step file has the 5 Contract fields", all(f"**{f}**" in s2 for f in fields))
        case("step with an output carries its check command", "check_output.py --spec output-specs/report/SPEC.md" in s2)
        s1 = (a / "skills/weekly-report/steps/01-gather.md").read_text()
        case("step without outputs has no output check", "check_output.py" not in s1)
        case("path items are backticked", "`output-specs/report/SPEC.md`" in s1 and "`<run>/inputs/`" in s1)
        case("non-path items are verbatim", "other step files" in s1 and "`other step files`" not in s1)
        sk = (a / "skills/weekly-report/SKILL.md").read_text()
        case("SKILL.md front matter", sk.startswith("---\nname: weekly-report\n") and '"run the weekly report"' in sk)
        case("SKILL.md step table rows", "| 1 | [steps/01-gather.md](steps/01-gather.md) |" in sk and "| 2 | [steps/02-draft.md](steps/02-draft.md) |" in sk)

        # 13. gitignore
        gi = (a / ".gitignore").read_text().splitlines()
        case(".gitignore lines", "deliverables/*" in gi and "!deliverables/_TEMPLATE/" in gi)

        # 14. one-off tier
        o = tmp / "oneoff"; o.mkdir()
        code, out, _ = scaffold(tmp, ONE, o, tools)
        case("one-off run exits 0", code == 0, out[-400:])
        case("one-off tree", tree(o) == sorted(EXPECTED_ONEOFF + [".scaffold-ledger.json"]),
             str(sorted(set(tree(o)) ^ set(EXPECTED_ONEOFF + [".scaffold-ledger.json"]))))
        oa = (o / "AGENTS.md").read_text() if (o / "AGENTS.md").exists() else ""
        case("one-off scope gate text", "Pricing negotiations belong to the procurement project" in oa)
        case("one-off CLAUDE.md says no connectors", "- None." in ((o / "CLAUDE.md").read_text() if (o / "CLAUDE.md").exists() else ""))
        og = LIB.parse_glossary((o / "GLOSSARY.md").read_text(), "project") if (o / "GLOSSARY.md").exists() else {"problems": ["missing"], "rows": []}
        case("intake with no glossary key gives an empty, valid GLOSSARY.md", not og["problems"] and og["rows"] == [], str(og))

        # 15. owner's context files are kept, untouched, and reported
        k = tmp / "kept"; k.mkdir()
        (k / "notes.pdf").write_bytes(b"%PDF-1.4 fake")
        (k / "context").mkdir(); (k / "context" / "brief.md").write_text("brief")
        (k / ".git").mkdir(); (k / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
        code, out, _ = scaffold(tmp, ONE, k, tools)
        case("folder with context files is accepted", code == 0, out[-300:])
        case("context files untouched", (k / "notes.pdf").read_bytes() == b"%PDF-1.4 fake" and (k / "context/brief.md").read_text() == "brief")
        case("context files reported as kept", "kept: notes.pdf" in out and "kept: context/brief.md" in out, out[-500:])

        # 16. marker paths refuse, nothing written
        for marker in ("AGENTS.md", "CLAUDE.md", "README.md", "project.toml", "skills", "tools", "work"):
            m = tmp / f"m-{marker}"; m.mkdir()
            (m / marker).mkdir() if marker in ("skills", "tools", "work") else (m / marker).write_text("x")
            before = tree(m)
            intake = write_intake(tmp, ONE, f"i-{marker}.json")
            code, out = run(["--answers", str(intake), "--dir", str(m), "--tools", str(tools), "--dry-run"])
            case(f"marker {marker} refused", code == 1 and tree(m) == before and marker in out, out[-200:])

        # 16b. a glossary file of the owner's in the folder (any case) is refused, naming the file and §10.2
        for gi, gname in enumerate(("Glossary.md", "GLOSSARY.md", "glossary.md")):
            g = tmp / f"g-{gi}"; g.mkdir()
            (g / gname).write_text("| SOW | Statement of Work |\n")
            intake = write_intake(tmp, ONE, f"i-g-{g.name}.json")
            code, out = run(["--answers", str(intake), "--dir", str(g), "--tools", str(tools), "--dry-run"])
            case(f"folder holding {gname} refused with the §10.2 message",
                 code == 1 and tree(g) == [gname] and gname in out and "§10.2" in out, out[-300:])

        # 17. a non-marker clash rolls back every moved file
        r = tmp / "rollback"; r.mkdir()
        (r / ".gitignore").write_text("mine\n")
        intake = write_intake(tmp, ONE, "i-rb.json")
        code, out = run(["--answers", str(intake), "--dir", str(r), "--tools", str(tools), "--dry-run"])
        dgr = digest_of(out)
        if dgr:
            code, out = run(["--answers", str(intake), "--dir", str(r), "--tools", str(tools), "--expect", dgr])
        case("clash on move exits 1", code == 1, out[-300:])
        case("rollback leaves only the original file", tree(r) == [".gitignore"] and (r / ".gitignore").read_text() == "mine\n", str(tree(r)))
        case("rollback removes temp folder", not any(p.name.startswith(".scaffold-tmp") for p in tmp.iterdir()))

        # 18. leftover temp folder refuses
        lf = tmp / "leftover"; lf.mkdir()
        (tmp / ".scaffold-tmp-vendor-comparison").mkdir()
        intake = write_intake(tmp, ONE, "i-lf.json")
        code, out = run(["--answers", str(intake), "--dir", str(lf), "--tools", str(tools), "--dry-run"])
        case("leftover temp folder refused", code == 1 and ".scaffold-tmp" in out, out[-200:])
        shutil.rmtree(tmp / ".scaffold-tmp-vendor-comparison")

        # 19. validation errors: exit 1, problem named, nothing written
        bad = {
            "unknown key": {**ONE, "colour": "red"},
            "bad slug": {**ONE, "slug": "Bad Slug"},
            "newline in purpose": {**ONE, "purpose": "line one\nline two"},
            "@ in purpose": {**ONE, "purpose": "Read @AGENTS.md please"},
            "{{ in name": {**ONE, "name": "x {{y}}"},
            "backtick in name": {**ONE, "name": "x `y`"},
            "leading # in design_line": {**ONE, "design_line": "# heading"},
            "purpose too long": {**ONE, "purpose": "a" * 601},
            "output_root escapes": {**ONE, "output_root": "../other/"},
            "output_root absolute": {**ONE, "output_root": "/tmp/x/"},
            "one-off with steps": {**ONE, "steps": REP["steps"]},
            "repeatable without steps": {k: v for k, v in REP.items() if k != "steps"},
            "bad format": {**ONE, "outputs": [{**ONE["outputs"][0], "format": "pdf"}]},
            "reserved section": {**ONE, "outputs": [{**ONE["outputs"][0], "sections": ["Summary", "Sources"]}]},
            "cap key not a section": {**ONE, "outputs": [{**ONE["outputs"][0], "section_max_words": {"Nope": 5}}]},
            "bad filename ext": {**ONE, "outputs": [{**ONE["outputs"][0], "filename": "x.docx"}]},
            "bad created": {**ONE, "created": "05/12/2026"},
            "step output unknown": {**REP, "steps": [{**REP["steps"][0], "outputs": ["nope"]}, REP["steps"][1]]},
        }
        G = REP["glossary"]
        kpi = G[0]
        bad.update({
            "undefined acronym in prose": {**ONE, "purpose": "Compares three vendors for the CRM decision."},
            "undefined acronym in a step check": {**REP, "steps": [{**REP["steps"][0], "check": "Every input is in the SLA log."}, REP["steps"][1]]},
            "undefined acronym in a glossary meaning": {**REP, "glossary": [kpi, {**G[1], "notes": "Signed by the PMO."}]},
            "glossary not a list": {**ONE, "glossary": "SOW"},
            "glossary item unknown key": {**REP, "glossary": [{**kpi, "colour": "red"}, G[1]]},
            "glossary item missing notes": {**REP, "glossary": [{k: v for k, v in kpi.items() if k != "notes"}, G[1]]},
            "glossary bad term": {**REP, "glossary": [{**kpi, "term": "K*PI"}, G[1]]},
            "glossary duplicate term, other case": {**REP, "glossary": [kpi, G[1], {**kpi, "term": "kpi"}]},
            "glossary acronym meaning with brackets": {**REP, "glossary": [{**kpi, "meaning": "Key Performance Indicator (a measure)"}, G[1]]},
            "glossary empty meaning": {**REP, "glossary": [{**kpi, "meaning": " "}, G[1]]},
            "glossary term in acronym_allowlist": {**REP, "glossary": [kpi, G[1], {**kpi, "term": "TODO", "meaning": "To do"}]},
            "glossary Not this over 5 items": {**REP, "glossary": [{**kpi, "not_this": ["a"] * 6}, G[1]]},
            "glossary Not this item over 60 characters": {**REP, "glossary": [{**kpi, "not_this": ["x" * 61]}, G[1]]},
            "glossary | in a meaning": {**REP, "glossary": [{**kpi, "meaning": "Key | Indicator"}, G[1]]},
            "glossary HTML in notes": {**REP, "glossary": [{**kpi, "notes": "<b>bold</b>"}, G[1]]},
            "glossary over 100 items": {**ONE, "glossary": [{"term": f"term {i}", "meaning": "x", "not_this": [], "notes": ""} for i in range(101)]},
        })
        for name, data in bad.items():
            v = tmp / ("v-" + re.sub(r"\W+", "-", name)); v.mkdir()
            intake = write_intake(tmp, data, f"bad-{v.name}.json")
            code, out = run(["--answers", str(intake), "--dir", str(v), "--tools", str(tools), "--dry-run"])
            case(f"invalid: {name}", code == 1 and tree(v) == [] and out.strip(), f"exit {code}: {out[-200:]}")

        v = tmp / "v-prose-message"; v.mkdir()
        intake = write_intake(tmp, {**ONE, "purpose": "Compares three vendors for the CRM decision."}, "bad-prose-message.json")
        code, out = run(["--answers", str(intake), "--dir", str(v), "--tools", str(tools), "--dry-run"])
        case("undefined prose acronym names the token and field",
             'acronym "CRM" in intake.purpose is not in glossary' in out, out[-300:])

        # 19b. accepted: capitals only inside file names, allowlisted capitals, a glossary over 20 items
        good = {
            "capitals only in file names": {**ONE, "purpose": "Fills README.md and the NOTES.txt log from each vendor's PRICING.xlsx sheet."},
            "allowlisted capitals": {**ONE, "design_line": "read, fill, check; a FAIL means revise, a PASS means send."},
            "glossary of 25 items": {**ONE, "glossary": [{"term": f"term {i}", "meaning": "x", "not_this": [], "notes": ""} for i in range(25)]},
            "acronym defined in the glossary": {**ONE, "purpose": "Compares three vendors for the CRM decision.",
                                                 "glossary": [{"term": "CRM", "meaning": "Customer Relationship Management", "not_this": [], "notes": ""}]},
        }
        for name, data in good.items():
            v = tmp / ("ok-" + re.sub(r"\W+", "-", name)); v.mkdir()
            intake = write_intake(tmp, data, f"good-{v.name}.json")
            code, out = run(["--answers", str(intake), "--dir", str(v), "--tools", str(tools), "--dry-run"])
            case(f"accepted: {name}", code == 0, f"exit {code}: {out[-300:]}")

        # 20. missing inputs → exit 2
        code, out = run(["--answers", str(tmp / "nope.json"), "--dir", str(a), "--dry-run"])
        case("missing answers file exits 2", code == 2, out[-200:])
        code, out = run(["--answers", str(write_intake(tmp, ONE, "i-nd.json")), "--dir", str(tmp / "no-such-dir"), "--dry-run"])
        case("missing --dir exits 2", code == 2, out[-200:])
        (tmp / "broken.json").write_text("{not json")
        code, out = run(["--answers", str(tmp / "broken.json"), "--dir", str(a), "--dry-run"])
        case("bad JSON exits 2", code == 2, out[-200:])

    # 21. the real templates: AGENTS.md.tmpl keeps every repo-standard heading in order, and its stamp is current
    rs = Path.home() / ".claude/skills/repo-standard/templates/AGENTS.template.md"
    std = Path.home() / ".claude/REPO-STANDARD.md"
    tmpl = (TEMPLATES / "AGENTS.md.tmpl").read_text()
    if rs.exists():
        want = re.findall(r"^## (.+)$", rs.read_text(), re.M)
        got = re.findall(r"^## (.+)$", tmpl, re.M)
        got_ok = [g for g in got if any(g.split(" (")[0].lower().startswith(w.split(" (")[0].split(" `")[0].lower()) for w in want)]
        case("AGENTS.md.tmpl has repo-standard headings in order", len(got_ok) == len(want) and got[:len(want)] == got_ok, f"{want} vs {got}")
    if std.exists():
        v = re.search(r"^# Standard version: (\S+)", std.read_text(), re.M)
        case("AGENTS.md.tmpl stamp equals REPO-STANDARD version", v and f"REPO-STANDARD {v.group(1)} " in tmpl)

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
