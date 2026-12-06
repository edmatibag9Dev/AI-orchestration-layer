#!/usr/bin/env python3
# check_contracts.py — skills/project-start/scripts, version 1.0.0
"""check_contracts.py — check a scaffolded project against its file contracts.

SPEC-project-scaffold §4.4. Standard library only.
Usage: python3 check_contracts.py <project>
"""
import hashlib
import io
import os
import re
import subprocess
import sys
import tomllib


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
                return __import__("json").load(f)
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