#!/usr/bin/env python3
"""Acceptance test for skills/project-start/scripts/check_output.py (SPEC-project-scaffold §4.3, §5).

Builds a throwaway run folder, checks one good output, then one mutation per rule. Prints one line
per failed case, then `N/M cases passed`. Exit 0 only when every case passes. Needs python-docx for
the PAGE-BREAK cases (skipped with a FAIL line if it is missing).
"""
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CHECK = REPO / "skills/project-start/scripts/check_output.py"
VOICE = REPO / "skills/project-start/templates/VOICE.md"

GOOD = """# Weekly report

## Summary

The team shipped the new sign-in page this week. Two bugs remain open. We plan to fix both by Friday.

## Findings

Field Service Management (FSM) tickets fell by a third. The new form saves time for each crew.

| Area | Result |
|---|---|
| Sign-in | - Page is live<br>- Load time is two seconds |
| Tickets | Down by a third |

See the vendor note [1].

## Next steps

- Fix the two open bugs.
- Ask the FSM lead to test the form.
{OPEN}
## Provided documentation

- team-notes.txt — week 49 notes — used for the findings.

## Sources

1. Vendor release note, Example Corp, 2026-12-01, https://example.com/release
"""

SOURCES_MD = """# SOURCES

| n | Title | Publisher | Date | Link |
|---|---|---|---|---|
| 1 | Vendor release note | Example Corp | 2026-12-01 | https://example.com/release |
"""

results = []


def case(name, ok, why=""):
    results.append((name, bool(ok), why))


def spec_text(fmt="md", customer=False, extra="", filename=None, sections=None, total=600, caps=None):
    sections = sections or ["Summary", "Findings", "Next steps"]
    filename = filename or ("report-{date}.docx" if fmt == "docx" else "report-{date}.md")
    caps = caps or {}
    cap_lines = "\n".join(f'"{k}" = {v}' for k, v in caps.items())
    return f"""# SPEC — Weekly report

```toml
audience = "Team lead"
customer_facing = {"true" if customer else "false"}
format = "{fmt}"
sections = {json.dumps(sections)}
max_words_total = {total}
filename = "{filename}"
{extra}
[section_max_words]
{cap_lines}
```
"""


class Env:
    def __init__(self, root: Path):
        self.root = root
        self.n = 0

    def make(self, body=None, spec=None, inputs=("team-notes.txt",), sources=SOURCES_MD, name="report-2026-12-05.md",
             customer=False):
        self.n += 1
        d = self.root / f"case{self.n}"
        run = d / "run"
        (run / "inputs").mkdir(parents=True)
        (run / "checks").mkdir()
        for f in inputs:
            (run / "inputs" / f).write_text("notes")
        (run / "inputs" / ".keep").write_text("")
        if sources is not None:
            (run / "SOURCES.md").write_text(sources)
        sp = d / "output-specs/report/SPEC.md"
        sp.parent.mkdir(parents=True)
        sp.write_text(spec if spec is not None else spec_text(customer=customer))
        out = run / name
        if body is None:
            body = GOOD.replace("{OPEN}", "\n## Open Questions\n\nNone\n" if customer else "")
        out.write_text(body)
        return sp, run, out


def run_check(sp, run, out, *extra, voice=VOICE):
    args = ["--spec", str(sp), "--run", str(run), "--output", str(out)]
    if voice is not None:
        args += ["--voice", str(voice)]
    p = subprocess.run([sys.executable, "-E", "-P", str(CHECK), *args, *extra], capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout + p.stderr


def rules(out, level="FAIL"):
    return set(re.findall(rf"^{level} ([A-Z][A-Z-]+)\b", out, re.M))


def good_body(customer=False):
    return GOOD.replace("{OPEN}", "\n## Open Questions\n\nNone\n" if customer else "")


def mutate(old, new, customer=False):
    b = good_body(customer)
    assert old in b, old
    return b.replace(old, new)


def expect_fail(env, label, rule, body=None, spec=None, **kw):
    sp, run, out = env.make(body=body, spec=spec, **kw)
    code, text = run_check(sp, run, out)
    case(f"{label} → FAIL {rule}", code == 1 and rule in rules(text), text[-500:])


def main():
    if not CHECK.exists():
        print(f"FAIL setup: {CHECK} does not exist")
        print("0/1 cases passed")
        return 1
    with tempfile.TemporaryDirectory() as td:
        env = Env(Path(td))

        # good output passes
        sp, run, out = env.make()
        code, text = run_check(sp, run, out)
        case("good output exits 0", code == 0, text[-800:])
        case("good output prints 0 FAIL summary", re.search(r"^0 FAIL, \d+ WARN$", text, re.M), text[-300:])
        sp, run, out = env.make(customer=True, spec=spec_text(customer=True))
        code, text = run_check(sp, run, out)
        case("good customer-facing output exits 0", code == 0, text[-800:])

        # structure
        expect_fail(env, "missing section", "SECTIONS", body=mutate("## Next steps\n\n- Fix the two open bugs.\n- Ask the FSM lead to test the form.\n", ""))
        b = good_body()
        f_part = b[b.index("## Findings"):b.index("## Next steps")]
        n_part = b[b.index("## Next steps"):b.index("## Provided documentation")]
        expect_fail(env, "sections out of order", "SECTIONS", body=b.replace(f_part + n_part, n_part + f_part))
        expect_fail(env, "extra section", "EXTRA-SECTION", body=mutate("## Provided documentation", "## Extra\n\nMore text.\n\n## Provided documentation"))
        pd = b[b.index("## Provided documentation"):b.index("## Sources")]
        expect_fail(env, "end sections swapped", "END-SECTIONS", body=b.replace(pd, "") + "\n" + pd)
        expect_fail(env, "customer-facing without Open Questions", "SECTIONS", body=good_body(False),
                    spec=spec_text(customer=True))

        # length
        expect_fail(env, "total words", "WORDS-TOTAL", spec=spec_text(total=30))
        expect_fail(env, "section cap", "WORDS-SECTION", spec=spec_text(caps={"Findings": 5}))
        expect_fail(env, "summary cap via spec", "SUMMARY", spec=spec_text(extra="max_summary_words = 5"))
        long_sentence = " ".join(["word"] * 34) + " end."
        expect_fail(env, "sentence over 30 words", "SENTENCE-MAX", body=mutate("See the vendor note [1].", long_sentence + " See the vendor note [1]."))
        expect_fail(env, "average sentence via spec", "SENTENCE-AVG", spec=spec_text(extra="max_avg_sentence_words = 2"))
        expect_fail(env, "paragraph of 4 sentences", "PARAGRAPH", body=mutate("See the vendor note [1].", "One. Two. Three. Four. See the vendor note [1]."))
        expect_fail(env, "grade via spec", "GRADE", spec=spec_text(extra="max_grade = 1"),
                    body=mutate("See the vendor note [1].", "Organizational interoperability requires comprehensive institutional documentation. See the vendor note [1]."))
        expect_fail(env, "long heading", "HEADING-LENGTH", body=mutate("See the vendor note [1].", "### " + " ".join(["word"] * 13) + "\n\nSee the vendor note [1]."))
        # text inside table cells and sub-headings counts toward the total
        many = "<br>".join(["- crews like the form"] * 30)
        expect_fail(env, "words hidden in a bulleted cell count", "WORDS-TOTAL", body=mutate("| Tickets | Down by a third |", f"| Tickets | {many} |"), spec=spec_text(total=150))

        # words
        expect_fail(env, "undefined acronym", "ACRONYM", body=mutate("- Fix the two open bugs.", "- Ask the QA team to retest."))
        expect_fail(env, "acronym used before its definition", "ACRONYM",
                    body=mutate("The team shipped the new sign-in page this week.", "The FSM team shipped the new sign-in page this week."))
        expect_fail(env, "banned word", "BANNED", body=mutate("- Fix the two open bugs.", "- Leverage the form to fix bugs."))
        expect_fail(env, "banned phrase", "BANNED", body=mutate("- Fix the two open bugs.", "- Fix bugs in order to ship."))

        # cells
        expect_fail(env, "cell with two sentences", "CELL-BULLETS", body=mutate("| Tickets | Down by a third |", "| Tickets | Down by a third. Crews are happy. |"))
        expect_fail(env, "cell with semicolon items", "CELL-BULLETS", body=mutate("| Tickets | Down by a third |", "| Tickets | down a third; crews happy |"))
        expect_fail(env, "cell over 25 words", "CELL-BULLETS", body=mutate("| Tickets | Down by a third |", "| Tickets | " + " ".join(["word"] * 26) + " |"))
        expect_fail(env, "cell bullet over 25 words", "CELL-BULLETS", body=mutate("- Page is live<br>", "- " + " ".join(["word"] * 26) + "<br>"))

        # sources and provided documents
        expect_fail(env, "citation with Sources None", "SOURCES",
                    body=mutate("1. Vendor release note, Example Corp, 2026-12-01, https://example.com/release", "None"), sources=SOURCES_MD)
        expect_fail(env, "body URL not listed", "SOURCES", body=mutate("See the vendor note [1].", "See the vendor note [1] and https://other.example/page."))
        expect_fail(env, "citation with no entry", "SOURCES", body=mutate("See the vendor note [1].", "See the vendor notes [1] and [2]."))
        expect_fail(env, "sources log row not listed", "SOURCES",
                    sources=SOURCES_MD + "| 2 | Other page | Other | 2026-12-02 | https://other.example/two |\n")
        expect_fail(env, "entry without a URL", "SOURCES", body=mutate("2026-12-01, https://example.com/release", "2026-12-01"))
        expect_fail(env, "input not listed", "PROVIDED-DOCS", inputs=("team-notes.txt", "budget.xlsx"))
        expect_fail(env, "inputs present but section None", "PROVIDED-DOCS",
                    body=mutate("- team-notes.txt — week 49 notes — used for the findings.", "None"))
        sp, run, out = env.make(inputs=())
        code, text = run_check(sp, run, out)
        case("no inputs and a listed doc is not a FAIL", "PROVIDED-DOCS" not in rules(text), text[-300:])

        # file name and placeholders
        expect_fail(env, "file name off pattern", "FILENAME", name="weekly.md")
        expect_fail(env, "placeholder left", "PLACEHOLDER", body=mutate("See the vendor note [1].", "None yet — fill this section."))
        expect_fail(env, "template syntax left", "PLACEHOLDER", body=mutate("See the vendor note [1].", "See {{name}} [1]."))

        # links (WARN)
        sp, run, out = env.make(body=mutate("See the vendor note [1].", "See the vendor note [1] at [example.com](https://example.com/release) and [click](javascript:alert)."))
        code, text = run_check(sp, run, out)
        case("odd link scheme → WARN LINK", "LINK" in rules(text, "WARN"), text[-400:])
        sp, run, out = env.make(body=mutate("See the vendor note [1].", "See [example.com](https://evil.example/release) [1]."))
        code, text = run_check(sp, run, out)
        case("link text domain differs from host → WARN LINK", "LINK" in rules(text, "WARN"), text[-400:])

        # limits can only tighten
        expect_fail(env, "spec loosens a limit", "SPEC-LOOSENS", spec=spec_text(extra="max_sentence_words = 50"))
        expect_fail(env, "spec adds an acronym exemption", "SPEC-LOOSENS", spec=spec_text(extra='acronym_allowlist = ["QA"]'))
        loose = Path(td) / "loose-VOICE.md"
        loose.write_text(VOICE.read_text().replace("max_grade = 9", "max_grade = 12"))
        sp, run, out = env.make()
        code, text = run_check(sp, run, out, voice=loose)
        case("VOICE file loosens a limit → FAIL VOICE-LOOSENS", code == 1 and "VOICE-LOOSENS" in rules(text), text[-400:])
        tight = Path(td) / "tight-VOICE.md"
        tight.write_text(VOICE.read_text().replace('"happy to",', '"happy to", "crew",'))
        sp, run, out = env.make()
        code, text = run_check(sp, run, out, voice=tight)
        case("tightened VOICE file → WARN VOICE-DRIFT and its rule applies", "VOICE-DRIFT" in rules(text, "WARN") and "BANNED" in rules(text), text[-400:])
        sp, run, out = env.make()
        code, text = run_check(sp, run, out, voice=Path(td) / "no-such-VOICE.md")
        case("missing VOICE file → WARN, defaults used, still passes", code == 0 and "VOICE-MISSING" in rules(text, "WARN"), text[-400:])

        # run layout and docx
        expect_fail(env, "run without SOURCES.md", "RUN-LAYOUT", sources=None)
        sp, run, out = env.make(spec=spec_text(fmt="docx"))
        code, text = run_check(sp, run, out)
        case("docx spec without --docx → FAIL DOCX-MISSING", code == 1 and "DOCX-MISSING" in rules(text), text[-400:])

        try:
            import docx  # noqa: F401
            from docx import Document

            def build(path, breaks):
                d = Document()
                d.add_heading("Weekly report", level=1)
                for i, s in enumerate(["Summary", "Findings", "Next steps", "Provided documentation", "Sources"]):
                    h = d.add_heading(s, level=2)
                    if i > 0 and breaks[i - 1]:
                        h.paragraph_format.page_break_before = True
                    d.add_paragraph("Text.")
                d.save(path)

            sp, run, out = env.make(spec=spec_text(fmt="docx"))
            dx = run / "report-2026-12-05.docx"
            build(dx, [True, True, True, True])
            code, text = run_check(sp, run, out, "--docx", str(dx))
            case("docx with breaks passes PAGE-BREAK", code == 0 and "PAGE-BREAK" not in rules(text), text[-500:])
            build(dx, [True, False, True, True])
            code, text = run_check(sp, run, out, "--docx", str(dx))
            case("docx missing a break → FAIL PAGE-BREAK", code == 1 and "PAGE-BREAK" in rules(text), text[-400:])
            bad = run / "Report Final.docx"
            build(bad, [True, True, True, True])
            code, text = run_check(sp, run, out, "--docx", str(bad))
            case("docx name off pattern → FAIL FILENAME", code == 1 and "FILENAME" in rules(text), text[-400:])
        except ImportError:
            case("python-docx installed for PAGE-BREAK cases", False, "pip install python-docx")

        # evidence file
        sp, run, out = env.make()
        run_check(sp, run, out, "--write-check")
        cf = run / "checks/report.check.md"
        first = cf.read_text().splitlines() if cf.exists() else [""]
        case("--write-check first line is pass", first[0] == "pass", str(first[:3]))
        case("--write-check attempt 1", re.search(r"^attempt: 1$", cf.read_text() if cf.exists() else "", re.M))
        oh = hashlib.sha256(out.read_bytes()).hexdigest()
        case("--write-check records output sha256", cf.exists() and oh in cf.read_text())
        case("--write-check records spec sha256", cf.exists() and hashlib.sha256(sp.read_bytes()).hexdigest() in cf.read_text())
        run_check(sp, run, out, "--write-check")
        case("second --write-check is attempt 2", re.search(r"^attempt: 2$", cf.read_text() if cf.exists() else "", re.M))
        p = subprocess.run([sys.executable, "-E", "-P", str(CHECK), "--verify", str(cf)], capture_output=True, text=True)
        case("--verify passes on unchanged files", p.returncode == 0, p.stdout + p.stderr)
        out.write_text(out.read_text() + "\nChanged.\n")
        p = subprocess.run([sys.executable, "-E", "-P", str(CHECK), "--verify", str(cf)], capture_output=True, text=True)
        case("--verify fails after the output changes", p.returncode == 1, p.stdout + p.stderr)
        sp, run, out = env.make(body=mutate("- Fix the two open bugs.", "- Leverage the form."))
        run_check(sp, run, out, "--write-check")
        cf = run / "checks/report.check.md"
        case("--write-check first line on failure", cf.exists() and re.match(r"fail: \d+ FAIL", cf.read_text().splitlines()[0]))

        # --final
        sp, run, out = env.make(customer=True, spec=spec_text(customer=True))
        code, text = run_check(sp, run, out, "--final")
        case("--final without review → FAIL REVIEW-MISSING", code == 1 and "REVIEW-MISSING" in rules(text), text[-400:])
        (run / "checks/report.review.md").write_text("Plain-language review: nothing to cut.\n")
        code, text = run_check(sp, run, out, "--final")
        case("--final with review passes", code == 0, text[-400:])

        # exit 2
        sp, run, out = env.make()
        code, _ = run_check(Path(td) / "nope.md", run, out)
        case("missing spec exits 2", code == 2)
        code, _ = run_check(sp, run, run / "nope.md")
        case("missing output exits 2", code == 2)
        code, _ = run_check(sp, Path(td) / "no-run", out)
        case("missing run folder exits 2", code == 2)
        sp.write_text("# SPEC\n\nno toml block\n")
        code, _ = run_check(sp, run, out)
        case("spec without toml exits 2", code == 2)

        # a value of the wrong type is the spec's own error: exit 2 with the key named, never a crash
        def bad_value(label, needle, voice=VOICE, **spec_kw):
            sp, run, out = env.make(spec=spec_text(**spec_kw))
            code, text = run_check(sp, run, out, voice=voice)
            case(f"{label} exits 2 naming {needle}",
                 code == 2 and needle in text and "Traceback" not in text, f"exit {code}; " + text[-400:])

        bad_value("text limit in spec", "max_grade", extra='max_grade = "nine"')
        bad_value("true/false limit in spec", "max_sentence_words", extra="max_sentence_words = true")
        bad_value("text max_words_total", "max_words_total", total='"600"')
        bad_value("text section cap", "section_max_words.Summary", caps={"Summary": '"lots"'})
        bad_value("banned as text, not a list", "banned", extra='banned = "delve"')
        bad_value("sections as text, not a list", "sections", sections="Summary")
        sp, run, out = env.make(spec=spec_text(extra="max_grade = = 9"))
        code, text = run_check(sp, run, out)
        case("spec toml that does not parse exits 2", code == 2 and "Traceback" not in text, text[-400:])
        vbad = Path(td) / "VOICE-bad.md"
        vtext = VOICE.read_text()
        vbad.write_text(re.sub(r"(?m)^max_grade = .*$", 'max_grade = "nine"', vtext, count=1))
        case("test setup: VOICE.md has a max_grade line", vbad.read_text() != vtext)
        bad_value("text limit in VOICE.md", "max_grade", voice=vbad)
        sp, run, out = env.make(spec=spec_text(extra="max_grade = 8.5"))
        code, text = run_check(sp, run, out)
        case("decimal limit still accepted", code in (0, 1) and "must be a number" not in text, text[-400:])

    # embedded mirror of the canonical VOICE.md
    try:
        spec = importlib.util.spec_from_file_location("check_output", CHECK)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        vt = VOICE.read_text()
        block = re.search(r"```toml\n(.*?)```", vt, re.S).group(1)
        case("CANONICAL_VOICE_SHA256 matches templates/VOICE.md",
             getattr(mod, "CANONICAL_VOICE_SHA256", None) == hashlib.sha256(VOICE.read_bytes()).hexdigest())
        case("DEFAULT_LIMITS mirrors the VOICE.md toml block", getattr(mod, "DEFAULT_LIMITS", None) == tomllib.loads(block))
    except Exception as e:  # noqa: BLE001
        case("check_output.py imports without running", False, repr(e))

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
