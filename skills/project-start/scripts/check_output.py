# check_output.py — skills/project-start/scripts, version 1.1.0
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

CANONICAL_VOICE_SHA256 = "5b46a98e33c8e9735005da0876f919c70f520f864c928a8d57357d589a6b4c4f"
DEFAULT_LIMITS = {
    "max_avg_sentence_words": 18,
    "max_sentence_words": 30,
    "max_paragraph_sentences": 3,
    "max_grade": 9,
    "max_summary_words": 100,
    "max_cell_words": 25,
    "acronym_allowlist": ["FAIL", "PASS", "WARN", "TODO"],
    "banned": [
        "leverage", "utilize", "robust", "seamless", "synergy", "cutting-edge",
        "game-changer", "delve", "in order to", "it is worth noting",
        "best-in-class", "going forward", "at the end of the day", "holistic",
        "paradigm", "great question", "happy to",
    ],
}

NUMERIC_LIMIT_KEYS = (
    "max_avg_sentence_words", "max_sentence_words", "max_paragraph_sentences",
    "max_grade", "max_summary_words", "max_cell_words",
)
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\u2019-]*")
URL_RE = re.compile(r"https?://[^\s)<>\]]+")
END_SECTIONS = ("Provided documentation", "Sources")


# ── glossary (shared block) ─────────────────────────────────────────────────────────────
# SPEC-project-scaffold §10.1 and §10.4. This block is identical in check_output.py and
# check_contracts.py (each tool is a single byte-copied file); checks/test_check_contracts.py
# keeps the two copies equal. Edit both or neither.
GLOSSARY_TOKEN_RE = re.compile(r"\b([A-Z]{2,6})(?:s|'s|’s)?\b")
GLOSSARY_ACRONYM_RE = re.compile(r"[A-Z]{2,6}\Z")
GLOSSARY_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9 '’-]{0,39}\Z")
GLOSSARY_DECISION_RE = re.compile(r"D[1-9][0-9]*\Z")
GLOSSARY_RUN_SOURCE_RE = re.compile(r"run (\d{4}-\d{2}-\d{2}) (D[1-9][0-9]*)\Z")
GLOSSARY_HTML_RE = re.compile(r"<\s*/?\s*[A-Za-z!]")
GLOSSARY_TERMS_HEADER = ["Term", "Meaning", "Not this", "Notes", "Added", "Source"]
GLOSSARY_ASKED_HEADER = ["Term", "Where seen", "Asked"]
GLOSSARY_MAX_ROWS = 300
GLOSSARY_MAX_ASKED = 50


def glossary_tokens(text):
    """Acronym tokens in text, with a plural or possessive suffix dropped (SOWs, SOW's -> SOW)."""
    return [m.group(1) for m in GLOSSARY_TOKEN_RE.finditer(text)]


def glossary_norm(text):
    return re.sub(r"\s+", " ", text).strip()


def glossary_is_acronym(term):
    return bool(GLOSSARY_ACRONYM_RE.fullmatch(term))


def _glossary_table_cells(line):
    return [c.strip() for c in line.strip()[1:-1].split("|")] if line.strip().endswith("|") else None


def _glossary_cell_problems(text, html_ok=False):
    problems = []
    if "\t" in text:
        problems.append("holds a tab")
    for bad in ("{{", "`", "<!--", "@"):
        if bad in text:
            problems.append(f"holds {bad}")
    if text.startswith(("#", ">")):
        problems.append("starts with # or >")
    if not html_ok and GLOSSARY_HTML_RE.search(text):
        problems.append("holds HTML (only <br> between Not this items is allowed)")
    return problems


def parse_glossary(text, kind):
    """Parse a glossary file. kind is "project" or "run".

    Returns {"rows": [...], "asked": [...], "problems": [(line, message), ...]}. Each row is a dict
    with term, meaning, not_this (list), notes, added, source and line. Rows are kept even when a
    cell breaks a rule, so the other rules can still run.
    """
    lines = text.split("\n")
    problems = []
    want = ["Terms"] if kind == "project" else ["Terms", "Asked, not agreed"]
    heads = [(i, line[3:].strip()) for i, line in enumerate(lines) if line.startswith("## ")]
    if [h for _, h in heads] != want:
        problems.append((heads[0][0] + 1 if heads else 1,
                         "## headings must be exactly " + ", then ".join(want)))
    sections = {}
    for n, (i, head) in enumerate(heads):
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        if head in want and head not in sections:
            sections[head] = (i, lines[i + 1:end])
    rows, asked = [], []
    for head, header in (("Terms", GLOSSARY_TERMS_HEADER), ("Asked, not agreed", GLOSSARY_ASKED_HEADER)):
        if head not in want or head not in sections:
            continue
        start, body = sections[head]
        table, blocks, in_table = [], 0, False
        for j, line in enumerate(body):
            lineno = start + 2 + j
            if line.strip().startswith("|"):
                if not in_table:
                    blocks += 1
                    in_table = True
                table.append((lineno, line))
            elif line.strip():
                problems.append((lineno, f"## {head} may hold only its table"))
                in_table = False
            else:
                in_table = False
        if blocks != 1:
            problems.append((start + 1, f"## {head} must be followed by exactly one table"))
        if not table:
            continue
        cells = _glossary_table_cells(table[0][1])
        if cells != header:
            problems.append((table[0][0], f"table header must be | {' | '.join(header)} |"))
        sep = _glossary_table_cells(table[1][1]) if len(table) > 1 else None
        if not sep or len(sep) != len(header) or not all(re.fullmatch(r":?-{3,}:?", c) for c in sep):
            problems.append((table[1][0] if len(table) > 1 else table[0][0],
                             "the header must be followed by a |---| row"))
        for lineno, line in table[2:]:
            cells = _glossary_table_cells(line)
            if cells is None or len(cells) != len(header):
                problems.append((lineno, f"row must have {len(header)} cells"))
                continue
            for col, cell in zip(header, cells):
                for p in _glossary_cell_problems(cell, html_ok=(col == "Not this")):
                    problems.append((lineno, f"{col} {p}"))
            term = cells[0]
            if not term:
                problems.append((lineno, "Term is empty"))
            elif not (glossary_is_acronym(term) or GLOSSARY_WORD_RE.fullmatch(term)):
                problems.append((lineno, f"Term {term!r} is not an acronym of 2-6 capitals or a word or phrase"))
            if head == "Asked, not agreed":
                asked.append({"term": term, "line": lineno})
                continue
            row = {"term": term, "meaning": cells[1], "not_this": [], "notes": cells[3],
                   "added": cells[4], "source": cells[5], "line": lineno}
            if not row["meaning"]:
                problems.append((lineno, f"{term}: Meaning is empty"))
            elif len(row["meaning"]) > 200:
                problems.append((lineno, f"{term}: Meaning over 200 characters"))
            elif glossary_is_acronym(term) and ("(" in row["meaning"] or ")" in row["meaning"]):
                problems.append((lineno, f"{term}: an acronym's Meaning has no brackets; explanations go in Notes"))
            if cells[2]:
                items = cells[2].split("<br>")
                if len(items) > 5:
                    problems.append((lineno, f"{term}: Not this has more than 5 items"))
                for item in items:
                    item = item.strip()
                    if not item.startswith("- ") or not item[2:].strip():
                        problems.append((lineno, f"{term}: Not this items are written - a<br>- b"))
                        continue
                    if len(item[2:].strip()) > 60:
                        problems.append((lineno, f"{term}: a Not this item is over 60 characters"))
                    if GLOSSARY_HTML_RE.search(item):
                        problems.append((lineno, f"{term}: Not this holds HTML other than <br>"))
                    row["not_this"].append(item[2:].strip())
            if len(row["notes"]) > 200:
                problems.append((lineno, f"{term}: Notes over 200 characters"))
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["added"]):
                    raise ValueError
                datetime.date.fromisoformat(row["added"])
            except ValueError:
                problems.append((lineno, f"{term}: Added must be a YYYY-MM-DD date"))
            source = row["source"]
            if kind == "project":
                m = GLOSSARY_RUN_SOURCE_RE.fullmatch(source)
                if source != "intake" and not (m and glossary_run_date(m.group(1))):
                    problems.append((lineno, f"{term}: Source must be intake or run <YYYY-MM-DD> D<n>"))
            elif not GLOSSARY_DECISION_RE.fullmatch(source):
                problems.append((lineno, f"{term}: Source must be D<n>"))
            rows.append(row)
        if head == "Terms" and len(table) - 2 > GLOSSARY_MAX_ROWS:
            problems.append((start + 1, f"## Terms holds more than {GLOSSARY_MAX_ROWS} rows"))
        if head == "Asked, not agreed" and len(table) - 2 > GLOSSARY_MAX_ASKED:
            problems.append((start + 1, f"## Asked, not agreed holds more than {GLOSSARY_MAX_ASKED} rows;"
                                        " ask only about terms an output will use"))
    seen = {}
    for row in rows:
        key = row["term"].casefold()
        if key in seen:
            problems.append((row["line"], f"term {row['term']!r} is also on line {seen[key]}"))
        else:
            seen[key] = row["line"]
    return {"rows": rows, "asked": asked, "problems": problems}


def glossary_cross_problems(parsed, known_terms, allowlist):
    """Rules that need both files: no term in the allowlist, and every capitals token in a Meaning
    or Notes cell is itself a term in one of the two files."""
    problems = []
    for row in parsed["rows"]:
        if row["term"] in allowlist:
            problems.append((row["line"], f"term {row['term']!r} is in acronym_allowlist"))
        for col in ("meaning", "notes"):
            for tok in glossary_tokens(row[col]):
                if tok not in allowlist and tok.casefold() not in known_terms:
                    problems.append((row["line"], f"{row['term']}: {tok} in its {col.title()} is not a glossary term"))
    return problems


def parse_decisions(text):
    """Map D<n> -> list of {"decision", "by", "line"} from a run's DECISIONS.md table."""
    found = {}
    for lineno, line in enumerate(text.split("\n"), 1):
        cells = _glossary_table_cells(line) if line.strip().startswith("|") else None
        if not cells or len(cells) < 5 or not GLOSSARY_DECISION_RE.fullmatch(cells[0]):
            continue
        found.setdefault(cells[0], []).append({"decision": glossary_norm(cells[2]),
                                               "by": cells[4].strip(), "line": lineno})
    return found


def glossary_run_date(name):
    """The YYYY-MM-DD a run folder's name starts with (2026-12-06-weekly -> 2026-12-06), or None."""
    head = name[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", head) or name[10:11] not in ("", "-"):
        return None
    try:
        datetime.date.fromisoformat(head)
    except ValueError:
        return None
    return head


def glossary_run_unattended(run_dir):
    """A run is unattended when its folder holds MODE, which the scheduled trigger writes (§10.3)."""
    return os.path.lexists(os.path.join(str(run_dir), "MODE"))


def glossary_runs(output_root, dates):
    """The run folders under output_root whose names start with one of dates:
    {name: {"decisions": parse_decisions(...), "unattended": bool}}."""
    runs = {}
    try:
        names = sorted(os.listdir(str(output_root)))
    except OSError:
        return runs
    for name in names:
        folder = os.path.join(str(output_root), name)
        if glossary_run_date(name) not in dates or not os.path.isdir(folder):
            continue
        try:
            with open(os.path.join(folder, "DECISIONS.md"), "r") as f:
                decisions = parse_decisions(f.read())
        except (OSError, UnicodeError):
            decisions = {}
        runs[name] = {"decisions": decisions, "unattended": glossary_run_unattended(folder)}
    return runs


def glossary_row_key(row):
    return (row["term"], row["meaning"], tuple(row["not_this"]), row["notes"], row["added"], row["source"])


def glossary_committed_rows(project_dir):
    """Row keys of the project GLOSSARY.md as committed at git HEAD; empty outside git (§10.4)."""
    try:
        r = subprocess.run(["git", "-C", str(project_dir), "show", "HEAD:./GLOSSARY.md"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return set()
    if r.returncode != 0:
        return set()
    return {glossary_row_key(row) for row in parse_glossary(r.stdout, "project")["rows"]}


def glossary_decision_ok(decisions, ident, term, meaning, scopes):
    """Return None when D<n> is one owner decision agreeing this exact row, else why not."""
    entries = decisions.get(ident, [])
    if not entries:
        return f"{ident} is not in DECISIONS.md"
    if len(entries) > 1:
        return f"{ident} appears {len(entries)} times in DECISIONS.md"
    entry = entries[0]
    if entry["by"] != "owner":
        return f"{ident} Decided by is {entry['by']!r}, not owner"
    wanted = [glossary_norm(f"Term {term} = {meaning} ({scope})") for scope in scopes]
    if entry["decision"] not in wanted:
        return f"{ident} Decision is not {wanted[0]!r}"
    return None


def glossary_run_unagreed(run_rows, decisions, unattended):
    """GLOSSARY-UNAGREED for the run file's rows (§10.4). Returns [(row, message)]."""
    out = []
    counts = {}
    for row in run_rows:
        counts[row["source"]] = counts.get(row["source"], 0) + 1
    for row in run_rows:
        if not GLOSSARY_DECISION_RE.fullmatch(row["source"]):
            continue
        if unattended:
            out.append((row, f"{row['term']}: an unattended run never adds a glossary row"))
        elif counts[row["source"]] > 1:
            out.append((row, f"{row['term']}: {row['source']} backs {counts[row['source']]} glossary rows"))
        else:
            why = glossary_decision_ok(decisions, row["source"], row["term"], row["meaning"],
                                       ("this run", "this run, overrides project"))
            if why:
                out.append((row, f"{row['term']}: {why}"))
    return out


def glossary_project_unagreed(project_rows, runs, committed):
    """GLOSSARY-UNAGREED for project rows kept for all runs (§10.4). runs is glossary_runs() for the
    cited dates; committed() returns glossary_committed_rows(), and is called only when a cited date
    has no run folder here. Returns [(row, message)]."""
    out = []
    counts = {}
    for row in project_rows:
        counts[row["source"]] = counts.get(row["source"], 0) + 1
    committed_keys = None
    for row in project_rows:
        m = GLOSSARY_RUN_SOURCE_RE.fullmatch(row["source"])
        if not m:
            continue
        date, ident = m.groups()
        if counts[row["source"]] > 1:
            out.append((row, f"{row['term']}: {row['source']} backs {counts[row['source']]} glossary rows"))
            continue
        folders = [name for name in sorted(runs) if glossary_run_date(name) == date]
        if not folders:
            if committed_keys is None:
                committed_keys = committed()
            if glossary_row_key(row) not in committed_keys:
                out.append((row, f"{row['term']}: no run folder dated {date} is here, and this row is not"
                                 " in the committed GLOSSARY.md"))
            continue
        whys = []
        for name in folders:
            if runs[name]["unattended"]:
                whys.append(f"{name} is unattended, and an unattended run never adds a glossary row")
                continue
            why = glossary_decision_ok(runs[name]["decisions"], ident, row["term"], row["meaning"], ("all runs",))
            if why is None:
                break
            whys.append(f"{name}: {why}")
        else:
            out.append((row, f"{row['term']}: " + "; ".join(whys)))
    return out
# ── end of glossary (shared block) ──────────────────────────────────────────────────────


def sha256_file(p):
    try:
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()
    except OSError:
        return None


def strip_md(text):
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("**", "").replace("*", "").replace("`", "")
    return text


def split_sentences(text):
    parts = re.split(r"[.!?]\s+", text)
    return [p.strip() for p in parts if p.strip()]


def count_words(text):
    return len(WORD_RE.findall(text))


def syllables_in(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if n > 1 and w.endswith("e") and not w.endswith("le"):
        n -= 1
    return max(n, 1)


def parse_toml_block(text):
    m = re.search(r"```toml\n(.*?)```", text, re.S)
    if not m:
        return None
    return tomllib.loads(m.group(1))


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_str_list(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def limit_type_errors(toml, spec=False):
    """Return one message per value of the wrong type. Limits must be numbers, word lists lists of
    text; a spec's own sections, max_words_total and section_max_words are checked too."""
    errors = []
    for k in NUMERIC_LIMIT_KEYS + (("max_words_total",) if spec else ()):
        if k in toml and not _is_number(toml[k]):
            errors.append(f"{k} must be a number, got {toml[k]!r}")
    for k in ("acronym_allowlist", "banned") + (("sections",) if spec else ()):
        if k in toml and not _is_str_list(toml[k]):
            errors.append(f"{k} must be a list of text, got {toml[k]!r}")
    if spec and "section_max_words" in toml:
        caps = toml["section_max_words"]
        if not isinstance(caps, dict):
            errors.append(f"section_max_words must be a table, got {caps!r}")
        else:
            for s, cap in caps.items():
                if not _is_number(cap):
                    errors.append(f"section_max_words.{s} must be a number, got {cap!r}")
    return errors


def merge_limits(current, new, rule_name):
    findings = []
    result = dict(current)
    for k, v in new.items():
        if k in NUMERIC_LIMIT_KEYS:
            cur = current[k]
            if v > cur:
                findings.append(("FAIL", rule_name, f"{k} = {v} loosens {cur}"))
            else:
                result[k] = v
        elif k == "acronym_allowlist":
            cur_set = set(current["acronym_allowlist"])
            added = [entry for entry in v if entry not in cur_set]
            for entry in added:
                findings.append(("FAIL", rule_name, f"acronym_allowlist adds {entry}"))
            if not added:
                result["acronym_allowlist"] = list(v)  # a shorter list tightens
        elif k == "banned":
            cur_set = set(current["banned"])
            new_set = set(v)
            if not cur_set.issubset(new_set):
                missing = sorted(cur_set - new_set)
                findings.append(("FAIL", rule_name, f"banned list missing {missing}"))
            else:
                result["banned"] = list(v)
    return result, findings


def pattern_to_regex(pattern):
    out = ""
    i = 0
    while i < len(pattern):
        c = pattern[i]
        if c == "{":
            j = pattern.index("}", i)
            name = pattern[i + 1:j]
            if name == "date":
                out += r"\d{4}-\d{2}-\d{2}"
            elif name == "n":
                out += r"\d+"
            else:
                out += r"[A-Za-z0-9_-]+"
            i = j + 1
        else:
            out += re.escape(c)
            i += 1
    return out


def parse_output(text):
    """Parse markdown into units and section structure.

    Returns (h2_headings, units) where h2_headings is a list of (title) in order,
    and units is a list of dicts: {section, type, raw, stripped, line}.
    Section is None for content before any ## heading.
    """
    lines = text.split("\n")
    h2_headings = []
    units = []
    current_section = None
    in_code = False
    for idx, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            if level == 2:
                current_section = title
                h2_headings.append(title)
            if level >= 3:
                units.append({"section": current_section, "type": "heading",
                              "raw": title, "stripped": strip_md(title), "line": idx})
            continue
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and all(re.match(r"^:?-+:?$", c) for c in cells if c):
                continue
            for cell in cells:
                for item in cell.split("<br>"):
                    item = item.strip()
                    if item.startswith("- ") or item.startswith("* "):
                        item = item[2:]
                    if item.strip():
                        units.append({"section": current_section, "type": "cell",
                                      "raw": item, "stripped": strip_md(item), "line": idx})
            continue
        m = re.match(r"^(\s*)([-*+]|\d+\.)\s+(.*)", line)
        if m:
            units.append({"section": current_section, "type": "list",
                          "raw": m.group(3), "stripped": strip_md(m.group(3)), "line": idx})
            continue
        if line.strip():
            units.append({"section": current_section, "type": "para",
                          "raw": line.strip(), "stripped": strip_md(line.strip()), "line": idx})
    return h2_headings, units


def measured_units(units):
    return [u for u in units if u["section"] not in END_SECTIONS]


def do_verify(check_path):
    try:
        lines = Path(check_path).read_text().splitlines()
    except OSError:
        print("FAIL VERIFY: cannot read check file")
        return 1
    ok = True
    for line in lines:
        for prefix in ("output:", "docx:", "spec:", "voice:", "glossary:", "run-glossary:", "decisions:", "mode:"):
            if line.startswith(prefix):
                # the hash is the last field; the path before it may hold spaces
                path, _, old_hash = line[len(prefix):].strip().rpartition(" ")
                if not path or not old_hash:
                    continue
                new_hash = sha256_file(path)
                if prefix in ("glossary:", "run-glossary:", "decisions:", "mode:"):
                    new_hash = new_hash or "missing"  # a file that was missing must still be missing
                if new_hash is None or new_hash != old_hash:
                    print(f"FAIL VERIFY {prefix} {path}: hash mismatch")
                    ok = False
                break
    return 0 if ok else 1


def run_check(args, spec_toml):
    findings = []

    limits = dict(DEFAULT_LIMITS)
    voice_path = args.voice or os.path.expanduser("~/.claude/brand/VOICE.md")
    voice_hash = sha256_file(voice_path)
    if voice_hash is None:
        findings.append(("WARN", "VOICE-MISSING", voice_path, "defaults used"))
    else:
        vt = Path(voice_path).read_text()
        try:
            vtoml = parse_toml_block(vt)
        except tomllib.TOMLDecodeError as e:
            print(f"FAIL VOICE: toml block does not parse in {voice_path}: {e}")
            return 2
        bad = limit_type_errors(vtoml or {})
        if bad:
            for msg in bad:
                print(f"FAIL VOICE {voice_path}: {msg}")
            return 2
        if vtoml:
            limits, vfind = merge_limits(limits, vtoml, "VOICE-LOOSENS")
            for lvl, rule, msg in vfind:
                findings.append((lvl, rule, voice_path, msg))
        if voice_hash != CANONICAL_VOICE_SHA256:
            findings.append(("WARN", "VOICE-DRIFT", voice_path, "hash differs from canonical"))

    spec_limits = {k: v for k, v in spec_toml.items() if k in DEFAULT_LIMITS}
    limits, sfind = merge_limits(limits, spec_limits, "SPEC-LOOSENS")
    for lvl, rule, msg in sfind:
        findings.append((lvl, rule, args.spec, msg))

    sections = spec_toml.get("sections", [])
    customer = spec_toml.get("customer_facing", False)
    fmt = spec_toml.get("format", "md")
    filename = spec_toml.get("filename", "")
    max_total = spec_toml.get("max_words_total", 0)
    sec_caps = spec_toml.get("section_max_words", {})

    out_text = Path(args.output).read_text()
    h2_headings, units = parse_output(out_text)
    mu = measured_units(units)

    expected = [s.lower() for s in sections]
    actual_lower = [h.lower() for h in h2_headings]
    pos = 0
    for i, s in enumerate(expected):
        try:
            idx = actual_lower.index(s, pos)
        except ValueError:
            findings.append(("FAIL", "SECTIONS", args.output, f"missing section {sections[i]}"))
            break
        if idx != pos:
            findings.append(("FAIL", "SECTIONS", args.output, f"section {sections[i]} out of order"))
        pos = idx + 1

    if customer:
        try:
            oq_idx = actual_lower.index("open questions")
        except ValueError:
            findings.append(("FAIL", "SECTIONS", args.output, "missing Open Questions"))
            oq_idx = None
        else:
            if oq_idx < pos:
                findings.append(("FAIL", "SECTIONS", args.output, "Open Questions before spec sections"))

    allowed = set(expected) | {"provided documentation", "sources"}
    if customer:
        allowed.add("open questions")
    for h in h2_headings:
        if h.lower() not in allowed:
            findings.append(("FAIL", "EXTRA-SECTION", args.output, f"unexpected heading {h}"))

    if len(h2_headings) >= 2:
        if h2_headings[-2].lower() != "provided documentation" or h2_headings[-1].lower() != "sources":
            findings.append(("FAIL", "END-SECTIONS", args.output, "end sections not last two in order"))
    else:
        findings.append(("FAIL", "END-SECTIONS", args.output, "missing end sections"))

    total_words = sum(count_words(u["stripped"]) for u in mu)
    sec_words = {}
    for u in mu:
        s = u["section"]
        sec_words[s] = sec_words.get(s, 0) + count_words(u["stripped"])

    if max_total and total_words > max_total:
        findings.append(("FAIL", "WORDS-TOTAL", args.output, f"{total_words} > {max_total}"))
    for s, cap in sec_caps.items():
        if cap and sec_words.get(s, 0) > cap:
            findings.append(("FAIL", "WORDS-SECTION", args.output, f"{s}: {sec_words[s]} > {cap}"))
    if sections:
        sw = sec_words.get(sections[0], 0)
        if sw > limits["max_summary_words"]:
            findings.append(("FAIL", "SUMMARY", args.output, f"{sw} > {limits['max_summary_words']}"))

    all_words = []
    all_syllables = 0
    total_sentences = 0
    for u in mu:
        stext = u["stripped"]
        words = WORD_RE.findall(stext)
        all_words.extend(words)
        for w in words:
            all_syllables += syllables_in(w)
        sentences = split_sentences(stext)
        total_sentences += len(sentences) if sentences else 1
        if u["type"] == "para" and len(sentences) > limits["max_paragraph_sentences"]:
            findings.append(("FAIL", "PARAGRAPH", args.output, f"line {u['line']}: {len(sentences)} sentences"))
        for s in sentences:
            wc = count_words(s)
            if wc > limits["max_sentence_words"]:
                findings.append(("FAIL", "SENTENCE-MAX", args.output, f"line {u['line']}: {wc} words"))
    for u in mu:
        if u["type"] == "cell":
            wc = count_words(u["stripped"])
            if wc > limits["max_sentence_words"]:
                findings.append(("FAIL", "SENTENCE-MAX", args.output, f"line {u['line']}: cell {wc} words"))

    if total_words > 0 and total_sentences > 0:
        avg = total_words / total_sentences
        if avg > limits["max_avg_sentence_words"]:
            findings.append(("FAIL", "SENTENCE-AVG", args.output, f"{avg:.1f} > {limits['max_avg_sentence_words']}"))
        if all_words:
            grade = 0.39 * (total_words / total_sentences) + 11.8 * (all_syllables / total_words) - 15.59
            if grade > limits["max_grade"]:
                findings.append(("FAIL", "GRADE", args.output, f"{grade:.1f} > {limits['max_grade']}"))

    allowlist = set(limits["acronym_allowlist"])
    gfind, acr_meanings, glossary_files = check_glossary(args, mu, h2_headings, out_text, allowlist)
    seen = {}
    for u in mu:
        for tok in glossary_tokens(u["stripped"]):
            if tok in allowlist:
                continue
            if tok not in seen:
                seen[tok] = u
    for ac, u in seen.items():
        text = u["stripped"]
        if ac in acr_meanings:
            # a glossary acronym needs one of the two exact forms (§10.4, GLOSSARY-MISMATCH)
            defined = any(acr == ac and ok for acr, ok in glossary_brackets(text, acr_meanings))
        else:
            defined = (re.search(r"\b" + re.escape(ac) + r"(?:s|'s|\u2019s)?\s*\([A-Za-z][^)]*\)", text) or
                       re.search(r"[A-Za-z]\s*\([^)]*\b" + re.escape(ac) + r"\b[^)]*\)", text))
        if not defined:
            findings.append(("FAIL", "ACRONYM", args.output, f"line {u['line']}: {ac} undefined"))
    findings += gfind

    for u in mu:
        low = u["stripped"].lower()
        for term in limits["banned"]:
            if re.search(r"\b" + re.escape(term) + r"\b", low):
                findings.append(("FAIL", "BANNED", args.output, f"line {u['line']}: {term}"))

    for u in units:
        if u["type"] != "cell" or u["section"] in END_SECTIONS:
            continue
        raw = u["raw"]
        items = [i.strip() for i in raw.split("<br>")]
        is_bullet = all(i.startswith("- ") for i in items if i)
        tcw = count_words(strip_md(raw))
        sentences = split_sentences(strip_md(raw))
        semis = [p for p in raw.split(";") if p.strip()]
        if not is_bullet and (len(sentences) >= 2 or len(semis) >= 2 or tcw > limits["max_cell_words"]):
            findings.append(("FAIL", "CELL-BULLETS", args.output, f"line {u['line']}: cell not bulleted"))
        for item in items:
            it = item[2:] if item.startswith("- ") else item
            wc = count_words(strip_md(it))
            if wc > limits["max_cell_words"]:
                findings.append(("FAIL", "CELL-BULLETS", args.output, f"line {u['line']}: item {wc} words"))

    for h in h2_headings:
        if count_words(strip_md(h)) > 12:
            findings.append(("FAIL", "HEADING-LENGTH", args.output, f"heading {count_words(strip_md(h))} words"))
    for u in units:
        if u["type"] == "heading" and count_words(u["stripped"]) > 12:
            findings.append(("FAIL", "HEADING-LENGTH", args.output, f"line {u['line']}: {count_words(u['stripped'])} words"))

    if "{{" in out_text or "None yet — fill this section." in out_text:
        findings.append(("FAIL", "PLACEHOLDER", args.output, "placeholder remains"))

    for m in re.finditer(r"\[([^\]]*)\]\(([^)]*)\)", out_text):
        text, url = m.group(1), m.group(2)
        scheme = url.split(":")[0] if ":" in url else ""
        if scheme not in ("https", "http", "mailto"):
            findings.append(("WARN", "LINK", args.output, f"scheme {scheme}"))
        td = re.search(r"([A-Za-z0-9-]+\.[A-Za-z]{2,})", text)
        if td:
            hm = re.match(r"https?://([^/<>\]\s]+)", url)
            host = hm.group(1) if hm else ""
            if host and td.group(1) not in host and host not in td.group(1):
                findings.append(("WARN", "LINK", args.output, f"text {td.group(1)} != host {host}"))

    findings += check_sources(out_text, h2_headings, units, args)
    findings += check_provided_docs(args, out_text)
    findings += check_filename(args, spec_toml)

    inputs_dir = Path(args.run) / "inputs"
    sources_file = Path(args.run) / "SOURCES.md"
    if not inputs_dir.exists() or not sources_file.exists():
        findings.append(("FAIL", "RUN-LAYOUT", args.run, "missing inputs/ or SOURCES.md"))

    if fmt == "docx" and not args.docx:
        findings.append(("FAIL", "DOCX-MISSING", args.output, "format docx without --docx"))

    if args.docx:
        findings += check_page_break(args.docx, h2_headings)

    out_name = Path(args.spec).parent.name
    if args.final and customer:
        review = Path(args.run) / "checks" / f"{out_name}.review.md"
        if not review.exists():
            findings.append(("FAIL", "REVIEW-MISSING", str(review), "no plain-language review"))

    fails = [f for f in findings if f[0] == "FAIL"]
    warns = [f for f in findings if f[0] == "WARN"]
    if voice_hash:
        print(f"voice: {voice_hash}")
    spec_hash = sha256_file(args.spec)
    if spec_hash:
        print(f"spec: {spec_hash}")
    for lvl, rule, where, msg in findings:
        print(f"{lvl} {rule} {where}: {msg}")
    print(f"{len(fails)} FAIL, {len(warns)} WARN")

    if args.write_check:
        write_check_file(args, out_name, findings, voice_hash, spec_hash, glossary_files)
    if args.final:
        cf = Path(args.run) / "checks" / f"{out_name}.check.md"
        if cf.exists():
            m = re.search(r"^attempt: (\d+)$", cf.read_text(), re.M)
            if m and int(m.group(1)) > 3:
                print(f"WARN ATTEMPT {cf}: attempt over 3")

    return 1 if fails else 0


def glossary_brackets(text, acr_meanings):
    """Each bracket that holds a glossary acronym or follows one, as (acronym, exact).

    The two exact forms (§10.4): `<Meaning> (ABC)`, where the text before the bracket ends with the
    Meaning; and `ABC (<Meaning>)`. Case-insensitive; runs of whitespace count as one space."""
    out = []
    for m in re.finditer(r"\(([^()]*)\)", text):
        content = glossary_norm(m.group(1)).casefold()
        before = text[:m.start()]
        held = [t for t in glossary_tokens(m.group(1)) if t in acr_meanings]
        fm = re.search(r"\b([A-Z]{2,6})(?:s|'s|\u2019s)?\s*$", before)
        followed = fm.group(1) if fm and fm.group(1) in acr_meanings else None
        if not held and not followed:
            continue
        exact = False
        if len(held) == 1 and content == held[0].casefold():
            b = glossary_norm(before).casefold()
            mm = glossary_norm(acr_meanings[held[0]]).casefold()
            exact = b.endswith(mm) and (len(b) == len(mm) or not b[-len(mm) - 1].isalnum())
        if followed and content == glossary_norm(acr_meanings[followed]).casefold():
            exact = True
        for acr in sorted(set(held) | ({followed} if followed else set())):
            out.append((acr, exact))
    return out


def check_glossary(args, mu, h2_headings, out_text, allowlist):
    """The six GLOSSARY-* rules (SPEC-project-scaffold §10.4).

    Returns (findings, acronym -> meaning, [(check-file label, path)])."""
    findings = []
    project = Path(args.spec).resolve().parent.parent.parent
    run = Path(args.run)
    files = {"project": project / "GLOSSARY.md", "run": run / "GLOSSARY.md"}
    decisions_path = run / "DECISIONS.md"
    check_files = [("glossary", files["project"]), ("run-glossary", files["run"]), ("decisions", decisions_path),
                   ("mode", run / "MODE")]
    if not (project / ".scaffold-ledger.json").is_file():
        findings.append(("FAIL", "GLOSSARY-MISSING", str(project),
                         "no .scaffold-ledger.json beside output-specs/; the glossary cannot be trusted"))
    parsed = {}
    for kind, path in files.items():
        if path.is_file():
            parsed[kind] = parse_glossary(path.read_text(), kind)
        else:
            findings.append(("FAIL", "GLOSSARY-MISSING", str(path), "glossary file is missing"))
            parsed[kind] = {"rows": [], "asked": [], "problems": []}
    known = {r["term"].casefold() for g in parsed.values() for r in g["rows"]}
    for kind, path in files.items():
        problems = parsed[kind]["problems"] + glossary_cross_problems(parsed[kind], known, allowlist)
        for line, msg in problems:
            findings.append(("FAIL", "GLOSSARY-FORMAT", f"{path}:{line}", msg))

    decisions = parse_decisions(decisions_path.read_text()) if decisions_path.is_file() else {}
    unattended = glossary_run_unattended(run)
    project_rows, run_rows = parsed["project"]["rows"], parsed["run"]["rows"]
    project_terms = {r["term"].casefold() for r in project_rows}
    for row in run_rows:
        if row["term"].casefold() not in project_terms:
            continue
        entries = decisions.get(row["source"], [])
        said = entries[0]["decision"] if len(entries) == 1 else ""
        if not said.endswith("(this run, overrides project)"):
            findings.append(("FAIL", "GLOSSARY-CONFLICT", f"{files['run']}:{row['line']}",
                             f"{row['term']} is also a project term and {row['source']} does not say overrides project"))
    for row, msg in glossary_run_unagreed(run_rows, decisions, unattended):
        findings.append(("FAIL", "GLOSSARY-UNAGREED", f"{files['run']}:{row['line']}", msg))
    dates = {m.group(1) for r in project_rows if (m := GLOSSARY_RUN_SOURCE_RE.fullmatch(r["source"]))}
    runs = glossary_runs(run.resolve().parent, dates)
    for row, msg in glossary_project_unagreed(project_rows, runs, lambda: glossary_committed_rows(project)):
        findings.append(("FAIL", "GLOSSARY-UNAGREED", f"{files['project']}:{row['line']}", msg))

    meanings = {}
    for row in project_rows + run_rows:  # the run file is read first, so its row wins
        if glossary_is_acronym(row["term"]) and row["meaning"]:
            meanings[row["term"]] = row["meaning"]

    texts = [(u["line"], u["stripped"]) for u in mu]
    in_code = False
    for lineno, line in enumerate(out_text.split("\n"), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
        elif not in_code and re.match(r"^#{1,2}\s+", line):
            texts.append((lineno, strip_md(re.sub(r"^#{1,2}\s+", "", line))))
    unknown = {}
    for lineno, text in sorted(texts):
        for tok in glossary_tokens(text):
            if tok not in allowlist and tok.casefold() not in known and tok not in unknown:
                unknown[tok] = lineno
    for tok, lineno in unknown.items():
        findings.append(("FAIL", "GLOSSARY-UNKNOWN", args.output,
                         f"line {lineno}: {tok} is in neither glossary; ask the owner, never guess"))
    for u in mu:
        for acr, exact in glossary_brackets(u["stripped"], meanings):
            if not exact:
                findings.append(("FAIL", "GLOSSARY-MISMATCH", args.output,
                                 f"line {u['line']}: a bracket on {acr} is not {meanings[acr]} ({acr}) or {acr} ({meanings[acr]})"))
    return findings, meanings, check_files


def check_sources(out_text, h2_headings, units, args):
    findings = []
    # find ## Sources section content
    sources_section_text = ""
    in_sources = False
    for line in out_text.split("\n"):
        if re.match(r"^##\s+", line):
            in_sources = line.strip().lower().startswith("## sources")
            continue
        if in_sources:
            sources_section_text += line + "\n"

    # body URLs (measured sections only)
    body_urls = set()
    for u in units:
        if u["section"] in END_SECTIONS:
            continue
        for m in URL_RE.finditer(u["raw"]):
            url = m.group(0).rstrip(".,;:")
            body_urls.add(url)
    # citations [n]
    citations = set()
    for u in units:
        if u["section"] in END_SECTIONS:
            continue
        for m in re.finditer(r"\[(\d+)\](?!\()", u["raw"]):
            citations.add(int(m.group(1)))

    # SOURCES.md URLs
    sources_md_urls = set()
    sources_md_rows = 0
    sm = Path(args.run) / "SOURCES.md"
    if sm.exists():
        for line in sm.read_text().split("\n"):
            if line.strip().startswith("|"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if cells and not all(re.match(r"^:?-+:?$", c) for c in cells if c):
                    if cells[0].lower() not in ("n", "") and not cells[0].startswith("---"):
                        sources_md_rows += 1
                        for c in cells:
                            for m in URL_RE.finditer(c):
                                sources_md_urls.add(m.group(0).rstrip(".,;:"))

    # parse Sources entries
    entries = {}  # n -> (text, urls)
    for m in re.finditer(r"(\d+)\.\s+(.+)", sources_section_text):
        n = int(m.group(1))
        entry_text = m.group(2).strip()
        entry_urls = set(u.rstrip(".,;:") for u in URL_RE.findall(entry_text))
        entries[n] = (entry_text, entry_urls)

    sources_says_none = sources_section_text.strip().lower() == "none" or sources_section_text.strip() == ""

    has_refs = bool(body_urls) or bool(citations) or sources_md_rows > 0
    if has_refs and sources_says_none:
        findings.append(("FAIL", "SOURCES", args.output, "references exist but Sources says None"))
        return findings

    # entry without URL
    for n, (txt, urls) in entries.items():
        if not urls:
            findings.append(("FAIL", "SOURCES", args.output, f"entry {n} has no URL"))
    # citation with no entry
    for c in citations:
        if c not in entries:
            findings.append(("FAIL", "SOURCES", args.output, f"citation [{c}] has no entry"))
    # body URL or SOURCES.md URL not listed
    listed_urls = set()
    for n, (txt, urls) in entries.items():
        listed_urls |= urls
    for u in body_urls:
        if u not in listed_urls:
            findings.append(("FAIL", "SOURCES", args.output, f"body URL {u} not listed"))
    for u in sources_md_urls:
        if u not in listed_urls:
            findings.append(("FAIL", "SOURCES", args.output, f"SOURCES.md URL {u} not listed"))
    return findings


def check_provided_docs(args, out_text):
    findings = []
    inputs_dir = Path(args.run) / "inputs"
    if not inputs_dir.exists():
        return findings
    files = []
    for f in sorted(inputs_dir.iterdir()):
        if f.name.startswith(".") or f.name == ".keep":
            continue
        if f.is_file():
            files.append(f.name)
    # find Provided documentation section
    pd_text = ""
    in_pd = False
    for line in out_text.split("\n"):
        if re.match(r"^##\s+", line):
            in_pd = line.strip().lower().startswith("## provided documentation")
            continue
        if in_pd:
            pd_text += line + "\n"
    pd_says_none = pd_text.strip().lower() == "none"
    if files:
        if pd_says_none:
            findings.append(("FAIL", "PROVIDED-DOCS", args.output, "inputs exist but section says None"))
        else:
            for fn in files:
                if fn not in pd_text:
                    findings.append(("FAIL", "PROVIDED-DOCS", args.output, f"input {fn} not listed"))
    return findings


def check_filename(args, spec_toml):
    findings = []
    filename = spec_toml.get("filename", "")
    if not filename:
        return findings
    out_name = Path(args.output).name
    out_stem = out_name.rsplit(".", 1)[0] if "." in out_name else out_name
    pat_stem = filename.rsplit(".", 1)[0] if "." in filename else filename
    if not re.fullmatch(pattern_to_regex(pat_stem), out_stem):
        findings.append(("FAIL", "FILENAME", args.output, f"{out_name} does not match {filename}"))
    if spec_toml.get("format", "md") == "docx" and args.docx:
        docx_name = Path(args.docx).name
        if not re.fullmatch(pattern_to_regex(filename), docx_name):
            findings.append(("FAIL", "FILENAME", args.docx, f"{docx_name} does not match {filename}"))
    return findings


def check_page_break(docx_path, h2_headings):
    findings = []
    try:
        from docx import Document
    except ImportError:
        return [("FAIL", "PAGE-BREAK", docx_path, "python-docx not installed")]
    try:
        d = Document(docx_path)
    except Exception:
        return [("FAIL", "PAGE-BREAK", docx_path, "cannot read docx")]
    h2_count = 0
    for para in d.paragraphs:
        if para.style.name.startswith("Heading 2"):
            h2_count += 1
            if h2_count > 1:
                if not para.paragraph_format.page_break_before:
                    findings.append(("FAIL", "PAGE-BREAK", docx_path, f"Heading 2 '{para.text}' missing page break"))
    return findings


def write_check_file(args, out_name, findings, voice_hash, spec_hash, glossary_files=()):
    checks_dir = Path(args.run) / "checks"
    checks_dir.mkdir(parents=True, exist_ok=True)
    cf = checks_dir / f"{out_name}.check.md"
    attempt = 1
    if cf.exists():
        m = re.search(r"^attempt: (\d+)$", cf.read_text(), re.M)
        if m:
            attempt = int(m.group(1)) + 1
    fails = [f for f in findings if f[0] == "FAIL"]
    warns = [f for f in findings if f[0] == "WARN"]
    lines = []
    if fails:
        lines.append(f"fail: {len(fails)} FAIL")
    else:
        lines.append("pass")
    lines.append(f"attempt: {attempt}")
    out_abs = str(Path(args.output).resolve())
    out_hash = sha256_file(args.output)
    lines.append(f"output: {out_abs} {out_hash}")
    if args.docx:
        lines.append(f"docx: {str(Path(args.docx).resolve())} {sha256_file(args.docx)}")
    spec_abs = str(Path(args.spec).resolve())
    lines.append(f"spec: {spec_abs} {spec_hash}")
    if voice_hash:
        vp = args.voice or os.path.expanduser("~/.claude/brand/VOICE.md")
        lines.append(f"voice: {str(Path(vp).resolve())} {voice_hash}")
    for label, path in glossary_files:
        lines.append(f"{label}: {str(Path(path).resolve())} {sha256_file(path) or 'missing'}")
    arg_list = []
    for k in ("spec", "run", "output", "docx", "voice"):
        v = getattr(args, k, None)
        if v:
            arg_list.extend([f"--{k}", v])
    if args.write_check:
        arg_list.append("--write-check")
    if args.final:
        arg_list.append("--final")
    lines.append(f"args: {json.dumps(arg_list)}")
    for lvl, rule, where, msg in findings:
        lines.append(f"{lvl} {rule} {where}: {msg}")
    cf.write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec")
    ap.add_argument("--run")
    ap.add_argument("--output")
    ap.add_argument("--docx")
    ap.add_argument("--voice")
    ap.add_argument("--write-check", action="store_true")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--verify")
    args = ap.parse_args()

    if args.verify:
        return do_verify(args.verify)

    if not args.spec or not args.output or not args.run:
        print("FAIL ARGS: --spec, --output and --run are required")
        return 2

    if not Path(args.spec).exists():
        print(f"FAIL SPEC: missing {args.spec}")
        return 2
    if not Path(args.output).exists():
        print(f"FAIL OUTPUT: missing {args.output}")
        return 2
    if not Path(args.run).exists():
        print(f"FAIL RUN: missing {args.run}")
        return 2

    spec_text = Path(args.spec).read_text()
    try:
        spec_toml = parse_toml_block(spec_text)
    except tomllib.TOMLDecodeError as e:
        print(f"FAIL SPEC: toml block does not parse: {e}")
        return 2
    if spec_toml is None:
        print("FAIL SPEC: no toml block")
        return 2
    bad = limit_type_errors(spec_toml, spec=True)
    if bad:
        for msg in bad:
            print(f"FAIL SPEC {args.spec}: {msg}")
        return 2

    return run_check(args, spec_toml)


if __name__ == "__main__":
    sys.exit(main())
