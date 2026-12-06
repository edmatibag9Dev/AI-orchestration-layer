#!/usr/bin/env python3
"""Acceptance test for skills/project-start/scripts/render_docx.py (SPEC-project-scaffold §4.2).

Renders a sample Markdown file and inspects the .docx with python-docx. Prints one line per failed
case, then `N/M cases passed`. Exit 0 only when every case passes.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RENDER = REPO / "skills/project-start/scripts/render_docx.py"

SAMPLE = """# Weekly report

## Summary

The team shipped **the new page** and *two fixes*. Run `make test` first.

## Findings

- First point
  - Nested point
- Second point

1. Step one
2. Step two

### Detail heading

#### Fine detail

| Area | Result |
|---|---|
| Sign-in | - Page is live<br>- Load time is two seconds |
| Tickets | Down by a third |

## Next steps

See [the release note](https://example.com/release), [mail us](mailto:team@example.com) and [bad](javascript:alert(1)).

## Sources

1. Release note, https://example.com/release
"""

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
results = []


def case(name, ok, why=""):
    results.append((name, bool(ok), why))


def run(md: Path, out: Path):
    p = subprocess.run([sys.executable, "-E", "-P", str(RENDER), str(md), str(out)], capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout + p.stderr


def font_of(par, doc):
    names = {r.font.name for r in par.runs if r.font.name}
    s = par.style
    while s is not None:
        if s.font.name:
            names.add(s.font.name)
        s = s.base_style
    return names


def color_of(par):
    cols = {str(r.font.color.rgb) for r in par.runs if r.font.color is not None and r.font.color.type is not None}
    s = par.style
    while s is not None:
        if s.font.color is not None and s.font.color.type is not None:
            cols.add(str(s.font.color.rgb))
        s = s.base_style
    return {c.upper() for c in cols}


def is_bullet(par):
    return "List Bullet" in (par.style.name or "") or par.text.lstrip().startswith("•")


def main():
    if not RENDER.exists():
        print(f"FAIL setup: {RENDER} does not exist")
        print("0/1 cases passed")
        return 1
    try:
        from docx import Document
    except ImportError:
        print("FAIL setup: python-docx is not installed")
        print("0/1 cases passed")
        return 1

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        md, out = td / "in.md", td / "out.docx"
        md.write_text(SAMPLE)
        code, text = run(md, out)
        case("renders and exits 0", code == 0 and out.exists(), text[-500:])
        if code != 0 or not out.exists():
            return finish()
        doc = Document(str(out))
        pars = doc.paragraphs

        def heads(level):
            return [p for p in pars if p.style.name == f"Heading {level}"]

        h1, h2, h3, h4 = heads(1), heads(2), heads(3), heads(4)
        case("one Heading 1 'Weekly report'", [p.text for p in h1] == ["Weekly report"] or
             (len(pars) and pars[0].style.name == "Title" and pars[0].text == "Weekly report"), [p.text for p in h1])
        case("four Heading 2 in order", [p.text for p in h2] == ["Summary", "Findings", "Next steps", "Sources"], [p.text for p in h2])
        case("Heading 3 and 4 rendered", [p.text for p in h3] == ["Detail heading"] and [p.text for p in h4] == ["Fine detail"])
        case("first Heading 2 has no page break", h2 and not h2[0].paragraph_format.page_break_before)
        case("every later Heading 2 has page break before",
             len(h2) == 4 and all(p.paragraph_format.page_break_before for p in h2[1:]),
             [p.paragraph_format.page_break_before for p in h2])
        case("headings use Fraunces", h2 and all("Fraunces" in font_of(p, doc) for p in h1 + h2 + h3), [font_of(p, doc) for p in h2])
        case("headings are navy 2B4C7E", h2 and all("2B4C7E" in color_of(p) for p in h2), [color_of(p) for p in h2])
        body = next((p for p in pars if p.text.startswith("The team shipped")), None)
        case("body paragraph present", body is not None)
        if body is not None:
            case("body uses Inter", "Inter" in font_of(body, doc) or (doc.styles["Normal"].font.name == "Inter"), font_of(body, doc))
            case("bold run", any(r.bold and r.text == "the new page" for r in body.runs), [(r.text, r.bold) for r in body.runs])
            case("italic run", any(r.italic and r.text == "two fixes" for r in body.runs), [(r.text, r.italic) for r in body.runs])
            case("inline code in IBM Plex Mono", any(r.text == "make test" and r.font.name == "IBM Plex Mono" for r in body.runs),
                 [(r.text, r.font.name) for r in body.runs])
            case("no markdown marks left in body", "**" not in body.text and "`" not in body.text, body.text)
        bullets = [p for p in pars if is_bullet(p)]
        case("bullet items", {"First point", "Second point"} <= {p.text.lstrip("• ").strip() for p in bullets}, [p.text for p in bullets])
        nested = next((p for p in pars if p.text.lstrip("• ").strip() == "Nested point"), None)
        case("nested bullet uses a deeper style or indent", nested is not None and (
            (nested.style.name or "").endswith("2") or (nested.paragraph_format.left_indent or 0) > 0),
            nested.style.name if nested is not None else None)
        nums = [p for p in pars if "List Number" in (p.style.name or "")]
        case("numbered items", [p.text for p in nums][:2] == ["Step one", "Step two"], [p.text for p in nums])

        case("one table", len(doc.tables) == 1)
        if doc.tables:
            t = doc.tables[0]
            hdr = t.rows[0].cells
            case("header row bold", all(any(r.bold for r in c.paragraphs[0].runs) for c in hdr), [c.text for c in hdr])
            case("header row shaded", all(c._tc.tcPr is not None and c._tc.tcPr.find(f"{W}shd") is not None for c in hdr))
            cell = t.rows[1].cells[1]
            items = [p.text.lstrip("• ").strip() for p in cell.paragraphs if p.text.strip()]
            case("<br> bullet cell becomes one paragraph per point", items == ["Page is live", "Load time is two seconds"], items)
            case("cell points are bullets", all(is_bullet(p) for p in cell.paragraphs if p.text.strip()),
                 [p.style.name for p in cell.paragraphs])
            case("no <br> text left", "<br>" not in "".join(c.text for r in t.rows for c in r.cells))

        links = {}
        for p in pars:
            for h in p._p.iter(f"{W}hyperlink"):
                rid = h.get(R_ID)
                txt = "".join(x.text or "" for x in h.iter(f"{W}t"))
                links[txt] = p.part.rels[rid].target_ref if rid in p.part.rels else None
        case("https link is a real hyperlink", links.get("the release note") == "https://example.com/release", links)
        case("mailto link is a real hyperlink", links.get("mail us") == "mailto:team@example.com", links)
        case("javascript link is plain text", "bad" not in links and any("bad" in p.text for p in pars), links)
        case("no javascript target anywhere", not any("javascript" in str(v) for v in links.values()))
        nxt = next((p for p in pars if "the release note" in p.text), None)
        teal = False
        if nxt is not None:
            for h in nxt._p.iter(f"{W}hyperlink"):
                for c in h.iter(f"{W}color"):
                    teal |= (c.get(f"{W}val") or "").upper() == "2C7A6B"
                for rs in h.iter(f"{W}rStyle"):
                    st = doc.styles[rs.get(f"{W}val")] if rs.get(f"{W}val") in [s.style_id for s in doc.styles] else None
                    if st is not None and st.font.color is not None and str(st.font.color.rgb).upper() == "2C7A6B":
                        teal = True
        case("links are teal 2C7A6B", teal)

        # fenced code blocks: lines kept verbatim, never read as Markdown
        code_lines = ["# not a heading", "## not a section", "| not | a table |", "- not a list",
                      "  indented **not bold**", "", "last line"]
        cmd, cout = td / "code.md", td / "code.docx"
        cmd.write_text("# Code\n\nRun this:\n```bash\n" + "\n".join(code_lines) + "\n```\nAfter the block.\n")
        code, text = run(cmd, cout)
        case("code block renders and exits 0", code == 0 and cout.exists(), text[-500:])
        if code == 0 and cout.exists():
            cd = Document(str(cout))
            cps = cd.paragraphs
            case("no heading from inside the block", [p.text for p in cps if p.style.name.startswith("Heading")] == ["Code"],
                 [(p.style.name, p.text) for p in cps])
            case("no table from inside the block", len(cd.tables) == 0)
            case("no list from inside the block", not any(p.style.name.startswith("List") for p in cps),
                 [p.style.name for p in cps])
            blocks = [p for p in cps if p.runs and all(r.font.name == "IBM Plex Mono" for r in p.runs)]
            case("block is one paragraph", len(blocks) == 1, [p.text for p in blocks])
            if blocks:
                b = blocks[0]
                got = [r.text.rstrip("\n") for r in b.runs]
                case("block lines kept verbatim, blank line and indent included", got == code_lines, got)
                case("no bold inside the block", not any(r.bold for r in b.runs))
                case("lines joined by line breaks", len(b._p.findall(f".//{W}br")) == len(code_lines) - 1)
                case("block is shaded", b._p.pPr is not None and b._p.pPr.find(f"{W}shd") is not None)
            plain = [p.text for p in cps if p not in blocks and not p.style.name.startswith("Heading")]
            case("text before and after the block stays separate", plain == ["Run this:", "After the block."], plain)
        unc, uout = td / "unclosed.md", td / "unclosed.docx"
        unc.write_text("# Title\n\nIntro.\n\n```\nfirst\n## still code\n")
        code, text = run(unc, uout)
        ok = code == 0 and uout.exists()
        if ok:
            last = Document(str(uout)).paragraphs[-1]
            ok = last.style.name == "Normal" and "## still code" in last.text and last.runs[0].font.name == "IBM Plex Mono"
        case("unclosed fence runs to the end as code", ok, text[-300:])
        fake = td / "fakeh1.md"
        fake.write_text("```\n# only inside code\n```\n\n## Section\n")
        code, text = run(fake, td / "z.docx")
        case("a '# ' line inside code is not a title → exit 1", code == 1, text[-300:])

        # exit codes
        nohead = td / "nohead.md"
        nohead.write_text("## Only a section\n\nText.\n")
        code, text = run(nohead, td / "x.docx")
        case("no H1 exits 1", code == 1, text[-300:])
        code, text = run(td / "missing.md", td / "y.docx")
        case("missing input exits 2", code == 2, text[-300:])

    return finish()


def finish():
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
