#!/usr/bin/env python3
# check_contracts.py — skills/project-start/scripts, version 1.1.0
"""check_contracts.py — check a scaffolded project against its file contracts.

SPEC-project-scaffold §4.4. Standard library only.
Usage: python3 check_contracts.py <project>
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib

VOICE_PATH = os.path.expanduser("~/.claude/brand/VOICE.md")
# Mirrors acronym_allowlist in check_output.py DEFAULT_LIMITS and the canonical VOICE.md.
ALLOWLIST_FLOOR = ("FAIL", "PASS", "WARN", "TODO")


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


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class Checker:
    def __init__(self, project):
        self.project = os.path.realpath(project)
        self.fails = []
        self.warns = []

    def fail(self, rule, where, msg):
        self.fails.append(f"FAIL {rule} {where}: {msg}")

    def warn(self, rule, where, msg):
        self.warns.append(f"WARN {rule} {where}: {msg}")

    def run(self):
        if not os.path.isdir(self.project):
            print(f"ERROR: {self.project} is not a directory", file=sys.stderr)
            return 2
        ledger = self.load_ledger()
        self.check_agents()
        self.check_claude()
        self.check_project_toml()
        self.check_glossaries(ledger)
        self.check_skills()
        self.check_output_specs(ledger)
        self.check_no_mustache(ledger)
        self.check_stubs(ledger)
        self.check_gitignore(ledger)
        self.check_rework()
        self.emit()
        return 1 if self.fails else 0

    def load_ledger(self):
        lp = os.path.join(self.project, ".scaffold-ledger.json")
        if not os.path.isfile(lp):
            return None
        try:
            with open(lp, "r") as f:
                return json.load(f)
        except Exception:
            print(f"ERROR: {lp} is not valid JSON", file=sys.stderr)
            sys.exit(2)

    def emit(self):
        for line in self.fails:
            print(line)
        for line in self.warns:
            print(line)
        print(f"{len(self.fails)} FAIL, {len(self.warns)} WARN")

    # ── AGENTS.md ──────────────────────────────────────────────────────
    def check_agents(self):
        ap = os.path.join(self.project, "AGENTS.md")
        if not os.path.isfile(ap):
            self.fail("AGENTS", "AGENTS.md", "AGENTS.md is missing")
            return
        text = open(ap, "r").read()
        lines = text.splitlines()
        first = lines[0] if lines else ""
        if first != "# AGENTS.md — guide for AI agents working in this repo":
            self.fail("AGENTS", "AGENTS.md", f"first line is not the repo-standard heading: {first!r}")
        required = [
            "What this repo is",
            "File map",
            "The data contract",
            "How it works",
            "How to extend",
            "Privacy",
            "Verification gates",
            "Scope gate",
            "Staging",
            "Source documents",
            "Glossary",
        ]
        headings = []
        for line in lines:
            m = re.match(r"^##\s+(.+)$", line)
            if m:
                headings.append(m.group(1).strip())
        idx = 0
        for req in required:
            found = False
            for i in range(idx, len(headings)):
                if headings[i].lower().startswith(req.lower()):
                    idx = i + 1
                    found = True
                    break
            if not found:
                self.fail("AGENTS", "AGENTS.md", f"missing or out-of-order section: {req}")
        if not re.search(r"^\|\s*`project\.toml`\s*\|", text, re.M):
            self.fail("AGENTS", "AGENTS.md", "no file-map row for project.toml")
        if not re.search(r"^\|\s*`GLOSSARY\.md`\s*\|", text, re.M):
            self.fail("AGENTS", "AGENTS.md", "no file-map row for GLOSSARY.md")

    # ── CLAUDE.md ──────────────────────────────────────────────────────
    def check_claude(self):
        cp = os.path.join(self.project, "CLAUDE.md")
        if not os.path.isfile(cp):
            self.fail("CLAUDE", "CLAUDE.md", "CLAUDE.md is missing")
            return
        text = open(cp, "r").read()
        lines = text.splitlines()
        if len(lines) > 40:
            self.fail("CLAUDE", "CLAUDE.md", f"has {len(lines)} lines, max 40")
        if "AGENTS.md" not in text:
            self.fail("CLAUDE", "CLAUDE.md", "does not mention AGENTS.md")
        if "GLOSSARY.md" not in text:
            self.fail("CLAUDE", "CLAUDE.md", "does not mention GLOSSARY.md")
        if "## Connectors" not in text:
            self.fail("CLAUDE", "CLAUDE.md", "missing ## Connectors heading")
        if self._has_bare_at(text):
            self.fail("CLAUDE", "CLAUDE.md", "bare @ import outside code spans/fences")

    @staticmethod
    def _strip_code_spans(text):
        out = []
        i = 0
        n = len(text)
        while i < n:
            if text[i:i+3] == "```":
                j = text.find("```", i + 3)
                if j == -1:
                    break
                i = j + 3
                continue
            if text[i] == "`":
                j = text.find("`", i + 1)
                if j == -1:
                    out.append(text[i:])
                    break
                i = j + 1
                continue
            out.append(text[i])
            i += 1
        return "".join(out)

    @staticmethod
    def _has_bare_at(text):
        stripped = Checker._strip_code_spans(text)
        return bool(re.search(r"@[A-Za-z0-9_./~-]", stripped))

    # ── project.toml ───────────────────────────────────────────────────
    def check_project_toml(self):
        pp = os.path.join(self.project, "project.toml")
        if not os.path.isfile(pp):
            self.fail("PROJECT", "project.toml", "project.toml is missing")

    # ── glossaries (§4.4, §10.4) ──────────────────────────────────────
    @staticmethod
    def _allowlist():
        """acronym_allowlist from the installed VOICE.md, as check_output.py reads it: the floor when
        the file cannot be read, and only a subset of the floor (a shorter list tightens)."""
        floor = set(ALLOWLIST_FLOOR)
        try:
            with open(VOICE_PATH, "r") as f:
                m = re.search(r"```toml\n(.*?)```", f.read(), re.S)
            value = tomllib.loads(m.group(1)).get("acronym_allowlist") if m else None
        except (OSError, UnicodeError, tomllib.TOMLDecodeError):
            return floor
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            return floor
        return set(value) if set(value) <= floor else floor

    def _read(self, rel):
        path = os.path.join(self.project, rel)
        if not os.path.isfile(path):
            return None
        with open(path, "r") as f:
            return f.read()

    def check_glossaries(self, ledger):
        intake = (ledger or {}).get("intake", {}) if isinstance(ledger, dict) else {}
        output_root = intake.get("output_root")
        files = {"project": "GLOSSARY.md"}
        if output_root:
            files["run"] = output_root + "_TEMPLATE/GLOSSARY.md"
        parsed = {}
        for kind, rel in files.items():
            text = self._read(rel)
            if text is None:
                self.fail("GLOSSARY-MISSING", rel, "glossary file is missing")
                parsed[kind] = {"rows": [], "asked": [], "problems": []}
            else:
                parsed[kind] = parse_glossary(text, kind)
        allowlist = self._allowlist()
        known = {r["term"].casefold() for g in parsed.values() for r in g["rows"]}
        for kind, rel in files.items():
            for line, msg in parsed[kind]["problems"] + glossary_cross_problems(parsed[kind], known, allowlist):
                self.fail("GLOSSARY-FORMAT", f"{rel}:{line}", msg)

        # intake rows equal an item of the ledger's intake glossary
        agreed = set()
        for item in intake.get("glossary", []) if isinstance(intake.get("glossary", []), list) else []:
            if isinstance(item, dict):
                agreed.add((str(item.get("term", "")).strip(), str(item.get("meaning", "")).strip(),
                            tuple(str(x).strip() for x in item.get("not_this", []) or []),
                            str(item.get("notes", "")).strip()))
        project_rows = parsed["project"]["rows"]
        for row in project_rows:
            if row["source"] == "intake":
                key = (row["term"], row["meaning"], tuple(row["not_this"]), row["notes"])
                if key not in agreed:
                    self.fail("GLOSSARY-UNAGREED", f"GLOSSARY.md:{row['line']}",
                              f"{row['term']}: Source is intake, but no intake glossary item in the ledger matches this row")

        # rows kept for all runs: a run folder of that date holds the owner's decision, or the row is
        # already committed (§10.4)
        dates = {m.group(1) for r in project_rows if (m := GLOSSARY_RUN_SOURCE_RE.fullmatch(r["source"]))}
        runs = glossary_runs(os.path.join(self.project, output_root), dates) if output_root else {}
        for row, msg in glossary_project_unagreed(project_rows, runs, lambda: glossary_committed_rows(self.project)):
            self.fail("GLOSSARY-UNAGREED", f"GLOSSARY.md:{row['line']}", msg)

    # ── skills and steps ──────────────────────────────────────────────
    def check_skills(self):
        skills_dir = os.path.join(self.project, "skills")
        if not os.path.isdir(skills_dir):
            return
        for entry in sorted(os.listdir(skills_dir)):
            skill_dir = os.path.join(skills_dir, entry)
            if not os.path.isdir(skill_dir):
                continue
            skill_md = os.path.join(skill_dir, "SKILL.md")
            steps_dir = os.path.join(skill_dir, "steps")
            if not os.path.isdir(steps_dir):
                continue
            if not os.path.isfile(skill_md):
                self.fail("SKILL", f"skills/{entry}/SKILL.md", "SKILL.md is missing")
                continue
            self._check_skill_steps(entry, skill_dir, skill_md, steps_dir)

    def _check_skill_steps(self, skill_name, skill_dir, skill_md, steps_dir):
        skill_text = open(skill_md, "r").read()
        step_files = set()
        for f in os.listdir(steps_dir):
            if f.endswith(".md"):
                step_files.add(f)
        # Extract linked step files from the SKILL.md step table
        linked = set()
        for m in re.finditer(r"\[([^\]]+)\]\(([^)]+)\)", skill_text):
            link_text = m.group(1)
            link_url = m.group(2)
            fn = os.path.basename(link_url)
            if fn.endswith(".md") and re.match(r"\d+-", fn):
                linked.add(fn)
        for sf in sorted(step_files):
            if sf not in linked:
                self.fail("STEPS", f"skills/{skill_name}/steps/{sf}", f"step file not linked in SKILL.md step table")
        for lf in sorted(linked):
            if lf not in step_files:
                self.fail("STEPS", f"skills/{skill_name}/steps/{lf}", f"SKILL.md table links a missing step file")
        for sf in sorted(step_files):
            sp = os.path.join(steps_dir, sf)
            self._check_step_file(skill_name, sf, sp)

    def _check_step_file(self, skill_name, step_fn, step_path):
        text = open(step_path, "r").read()
        where = f"skills/{skill_name}/steps/{step_fn}"
        fields = [
            "Reads (this run):",
            "Reads (every run):",
            "Do NOT load:",
            "Writes:",
            "Check:",
        ]
        for field in fields:
            if field not in text:
                self.fail("CONTRACT", where, f"missing Contract field: {field}")
        check_count = text.count("**Check:**")
        if check_count != 1:
            self.fail("CONTRACT", where, f"expected exactly 1 **Check:** line, found {check_count}")
        # Extract backticked items from the two Reads lines that contain no '<'
        for line in text.splitlines():
            if "**Reads (this run):**" in line or "**Reads (every run):**" in line:
                for bt in re.finditer(r"`([^`]+)`", line):
                    item = bt.group(1)
                    if "<" in item:
                        continue
                    resolved = os.path.normpath(os.path.join(self.project, item))
                    if not os.path.exists(resolved):
                        self.fail("CONTRACT", where, f"Reads path does not resolve: {item}")

    # ── output specs ───────────────────────────────────────────────────
    def check_output_specs(self, ledger):
        osd = os.path.join(self.project, "output-specs")
        if not os.path.isdir(osd):
            return
        files_map = ledger.get("files", {}) if ledger else {}
        for entry in sorted(os.listdir(osd)):
            spec_dir = os.path.join(osd, entry)
            if not os.path.isdir(spec_dir):
                continue
            where = f"output-specs/{entry}"
            spec_md = os.path.join(spec_dir, "SPEC.md")
            template_md = os.path.join(spec_dir, "template.md")
            example_md = os.path.join(spec_dir, "example.md")
            if not os.path.isfile(spec_md):
                self.fail("SPEC", where, "SPEC.md is missing")
            else:
                self._check_spec_toml(where, spec_md)
                if ledger and f"output-specs/{entry}/SPEC.md" in files_map:
                    h = sha256_file(spec_md)
                    if h != files_map[f"output-specs/{entry}/SPEC.md"]:
                        self.warn("SPEC", where, "spec changed since scaffold; the owner approves spec changes")
            if not os.path.isfile(template_md):
                self.fail("SPEC", f"output-specs/{entry}/template.md", "template.md is missing")
            if ledger and os.path.isfile(example_md):
                ep = f"output-specs/{entry}/example.md"
                if ep in files_map:
                    h = sha256_file(example_md)
                    if h != files_map[ep]:
                        self.fail("SPEC", f"output-specs/{entry}/example.md", "example.md changed from its ledger hash")
                else:
                    self.fail("SPEC", f"output-specs/{entry}/example.md", "example.md missing from ledger")

    def _check_spec_toml(self, where, spec_md):
        text = open(spec_md, "r").read()
        m = re.search(r"```toml\n(.*?)```", text, re.S)
        if not m:
            self.fail("SPEC", where, "no toml code block in SPEC.md")
            return
        try:
            data = tomllib.loads(m.group(1))
        except Exception as e:
            self.fail("SPEC", where, f"toml block does not parse: {e}")
            return
        if "sections" not in data:
            self.fail("SPEC", where, "toml block has no 'sections' key")

    # ── no {{ in ledger files ──────────────────────────────────────────
    def check_no_mustache(self, ledger):
        if not ledger:
            return
        files_map = ledger.get("files", {})
        for rel_path in files_map:
            if rel_path.startswith("tools/"):
                continue  # byte copies of code, not rendered templates; check_output.py looks for {{ itself
            full = os.path.join(self.project, rel_path)
            if not os.path.isfile(full):
                continue
            text = open(full, "r").read()
            if "{{" in text:
                self.fail("MUSTACHE", rel_path, "contains unresolved {{ placeholder")

    # ── stubs ──────────────────────────────────────────────────────────
    def check_stubs(self, ledger):
        skills_dir = os.path.join(self.project, "skills")
        if not os.path.isdir(skills_dir):
            return
        stub_files = []
        for entry in sorted(os.listdir(skills_dir)):
            skill_dir = os.path.join(skills_dir, entry)
            checks_dir = os.path.join(skill_dir, "checks")
            if not os.path.isdir(checks_dir):
                continue
            for cf in sorted(os.listdir(checks_dir)):
                cp = os.path.join(checks_dir, cf)
                if os.path.isfile(cp):
                    text = open(cp, "r").read()
                    if "SCAFFOLD-STUB" in text:
                        stub_files.append(cf)
        if not stub_files:
            return
        output_root = None
        if ledger:
            output_root = ledger.get("intake", {}).get("output_root", None)
        has_run_folder = False
        if output_root:
            or_path = os.path.join(self.project, output_root.rstrip("/"))
            if os.path.isdir(or_path):
                for d in os.listdir(or_path):
                    if d not in ("_TEMPLATE", "_approved"):
                        has_run_folder = True
                        break
        for cf in stub_files:
            if has_run_folder:
                self.fail("STUB", cf, "STUB: run folder exists, stub check must be written")
            else:
                self.warn("STUB", cf, "STUB: stub check not yet written")

    # ── gitignore ──────────────────────────────────────────────────────
    def check_gitignore(self, ledger):
        output_root = None
        if ledger:
            output_root = ledger.get("intake", {}).get("output_root", None)
        if not output_root:
            return
        try:
            r = subprocess.run(
                ["git", "-C", self.project, "rev-parse", "--show-toplevel"],
                capture_output=True, text=True, timeout=10)
        except Exception:
            return
        if r.returncode != 0:
            return
        toplevel = os.path.realpath(r.stdout.strip())
        if toplevel != self.project:
            return
        probe = output_root.rstrip("/") + "/probe/x"
        try:
            r2 = subprocess.run(
                ["git", "-C", self.project, "check-ignore", "-q", probe],
                capture_output=True, text=True, timeout=10)
        except Exception:
            return
        if r2.returncode != 0:
            self.fail("GITIGNORE", probe, f"git does not ignore {probe}")

    # ── REWORK.md ───────────────────────────────────────────────────────
    def check_rework(self):
        rp = os.path.join(self.project, "REWORK.md")
        if not os.path.isfile(rp):
            return
        text = open(rp, "r").read()
        lines = text.splitlines()
        rows = []
        for line in lines:
            m = re.match(r"^\|(.+)\|$", line)
            if not m:
                continue
            cells = [c.strip() for c in m.group(1).split("|")]
            if len(cells) < 5:
                continue
            if set(cells) == set(["---"] * len(cells)) or all(c.startswith("---") for c in cells):
                continue
            if cells[0].startswith("Date"):
                continue
            rows.append(cells)
        for i in range(1, len(rows)):
            for j in range(i):
                if len(rows[j]) < 5 or len(rows[i]) < 5:
                    continue
                if (rows[j][1].strip().lower() == rows[i][1].strip().lower() and
                    rows[j][2].strip().lower() == rows[i][2].strip().lower()):
                    if len(rows[i]) > 3 and not rows[i][3].strip():
                        self.warn("REWORK", "REWORK.md", f"duplicate problem (output={rows[i][1]!r}, problem={rows[i][2]!r}) with no rule added")
                        break


def main():
    if len(sys.argv) < 2:
        print("Usage: check_contracts.py <project>", file=sys.stderr)
        return 2
    project = sys.argv[1]
    if not os.path.isdir(project):
        print(f"ERROR: {project} is not a directory", file=sys.stderr)
        return 2
    c = Checker(project)
    return c.run()


if __name__ == "__main__":
    sys.exit(main())