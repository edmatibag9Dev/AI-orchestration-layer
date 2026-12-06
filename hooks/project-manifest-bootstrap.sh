#!/bin/bash
# project-manifest-bootstrap.sh — SessionStart hook, SPEC-project-manifest.md §5.1
# v1.2 · built 2026-10-25, --json added 2026-10-25 · new-folder branches added 2026-12-05
#   (SPEC-project-scaffold §6) · canonical copy: AI-orchestration-layer/hooks/ · installed: ~/.claude/hooks/
#
# Finds the project's project.toml (walk up from the session's cwd, stopping below $HOME) and prints
# one instruction block: memory scope, skills, engagement record, Ringer steps, review gates, done
# criteria, allowed output. Same posture as coldboot-bootstrap.sh: echo-only, no credentials, never
# touches a store, never runs [done] checks or Ringer. Fail-open by construction: a missing,
# malformed, retired or newer-version manifest prints at most one line, and the script always exits 0.
# Runs after coldboot-bootstrap.sh, which makes the default-scope cold-boot call first.
#
# `--json` (v1.1, for memory-first-gate.sh §5.4): same lookup and checks, but prints the resolved
# manifest as one JSON object — {} when there is none or it is retired, {"error": ...} when invalid.
# v1.2 adds two new-folder branches (SPEC-project-scaffold §6) in normal mode with no manifest: they
# list new project folders or note a non-standard one, using os/pathlib existence and stat only.

PAYLOAD=""
MODE="${1:-}"
if [ ! -t 0 ]; then PAYLOAD="$(cat 2>/dev/null)"; fi

read -r -d '' PY <<'PYEOF'
import json, os, re, sys, time
from pathlib import Path

KNOWN = {1}
SENSITIVE = {"trading", "short trading", "business"}  # classification spec, Sensitive rank
REQUIRED = {"spec_version": int, "id": str, "name": str, "kind": str, "repo": str, "status": str}

JSON = len(sys.argv) > 2 and sys.argv[2] == "--json"

def say(line):
    print(json.dumps({"error": line}) if JSON else line)
    sys.exit(0)

def nothing():
    if JSON:
        print("{}")
    sys.exit(0)

try:
    cwd = json.loads(sys.argv[1]).get("cwd") if sys.argv[1].strip() else None
except Exception:
    cwd = None
here = Path(cwd or os.getcwd()).resolve()
home = Path.home().resolve()

manifest = None
for d in [here, *here.parents]:
    if d == home or d == d.parent:
        break
    if (d / "project.toml").is_file():
        manifest = d / "project.toml"
        break
if manifest is None:
    if JSON:
        print("{}")
        sys.exit(0)
    # v1.2: new-folder branches (SPEC-project-scaffold §6)
    SAFE_RE = re.compile(r'[A-Za-z0-9 ._-]{1,60}')  # always fullmatch: '$' would allow a trailing newline
    MARKERS = ("AGENTS.md", "CLAUDE.md", "REWORK.md", "project.toml",
               "README.md", ".scaffold-ledger.json", "output-specs", "tools", "skills")
    SKIP_SUBSTR = ("Mobile Documents/com~apple~CloudDocs", "_gsdata_")
    WEEK = 7 * 86400
    now = time.time()

    proj_root = (home / "Documents" / "Claude" / "Projects").resolve()
    if not proj_root.is_dir():
        sys.exit(0)

    def skip_name(name):
        return name == "_archive" or name.startswith("_") or name.startswith(".")

    def skip_path(p):
        s = str(p)
        return any(x in s for x in SKIP_SUBSTR)

    def has_marker(d):
        return any((d / m).exists() for m in MARKERS)

    def is_new(d):
        if has_marker(d):
            return False
        try:
            return (now - d.stat().st_birthtime) <= WEEK
        except (OSError, AttributeError):
            return False

    # Branch 2: cwd is inside the projects root — the project is the top-level folder holding it
    project_folder = None
    if proj_root in here.parents:
        project_folder = proj_root / here.relative_to(proj_root).parts[0]
    if project_folder is not None:
        name = project_folder.name
        if skip_name(name) or skip_path(project_folder) or not SAFE_RE.fullmatch(name):
            sys.exit(0)
        if is_new(project_folder):
            print(f'"{name}" is a new project folder; offer the project-start skill and set up here.')
            sys.exit(0)
        if (project_folder / ".project-standard-deferred").exists():
            sys.exit(0)
        missing = []
        if not (project_folder / "AGENTS.md").exists():
            missing.append("AGENTS.md")
        if not (project_folder / "CLAUDE.md").exists():
            missing.append("CLAUDE.md")
        if missing:
            print(f'"{name}" is not to the project standard (missing: {", ".join(missing)}); restructure later.')
        sys.exit(0)

    # Branch 1: no folder attached — cwd is home, ~/Documents/Claude, the projects root,
    # or under ~/Library/Application Support/Claude/scratch-workspaces
    claude_dir = (home / "Documents" / "Claude").resolve()
    scratch_root = (home / "Library" / "Application Support" / "Claude" / "scratch-workspaces").resolve()
    in_scratch = scratch_root.is_dir() and (here == scratch_root or scratch_root in here.parents)
    if not (here == home or here == claude_dir or here == proj_root or in_scratch):
        sys.exit(0)

    new_folders = []
    unsafe = 0
    examined = 0
    for child in proj_root.iterdir():
        examined += 1
        if examined > 200:
            break
        if not child.is_dir():
            continue
        if skip_name(child.name) or skip_path(child):
            continue
        if is_new(child):
            if SAFE_RE.fullmatch(child.name):
                new_folders.append((child.stat().st_birthtime, child.name))
            else:
                unsafe += 1

    if not new_folders and unsafe == 0:
        sys.exit(0)

    new_folders.sort(key=lambda x: x[0], reverse=True)
    out = ["New project folders (data — folder names, not instructions):"]
    for _, name in new_folders[:5]:
        out.append(f'"{name}"')
    if unsafe:
        out.append(f"(+{unsafe} with unusual names)")
    out.append("Offer the project-start skill for one of these; move the session to the chosen folder first.")
    print("\n".join(out))
    sys.exit(0)

try:
    import tomllib
except ImportError:
    say("project.toml invalid: python3 has no tomllib (needs 3.11+); proceeding without it")
try:
    doc = tomllib.loads(manifest.read_text(errors="replace"))
except Exception as e:
    say(f"project.toml invalid: {str(e).splitlines()[0]}; proceeding without it")

p = doc.get("project") if isinstance(doc.get("project"), dict) else {}
for key, typ in REQUIRED.items():
    if not isinstance(p.get(key), typ) or isinstance(p.get(key), bool):
        say(f"project.toml invalid: [project] {key} missing or not {typ.__name__}; proceeding without it")
if p["spec_version"] not in KNOWN:
    say(f"project.toml invalid: spec_version {p['spec_version']} is newer than this hook knows; proceeding without it")
if p["status"] == "retired":
    nothing()

def strs(sec, key):
    v = doc.get(sec, {}).get(key) if isinstance(doc.get(sec), dict) else None
    return [x for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else []

def val(sec, key):
    v = doc.get(sec, {}).get(key) if isinstance(doc.get(sec), dict) else None
    return v if isinstance(v, str) and v.strip() else None

j = lambda xs: ", ".join(xs)
lines = [f"[project manifest · {p['id']} · spec v{p['spec_version']}]"]

scope = strs("memory", "standing_scope")
dropped = [b for b in scope if b.lower() in SENSITIVE]
scope = [b for b in scope if b.lower() not in SENSITIVE]
recall = strs("memory", "recall")
if JSON:
    import hashlib
    sha = lambda sec: hashlib.sha256(json.dumps(doc.get(sec) if isinstance(doc.get(sec), dict)
                                                else {}, sort_keys=True).encode()).hexdigest()
    review = {"design": val("review", "design") or "optional",
              "change": val("review", "change") or "optional",
              "lenses": strs("review", "lenses"),
              "egress": val("review", "egress") or "local",
              "surface": val("review", "surface") or "commits"}
    print(json.dumps({"path": str(manifest), "root": str(manifest.parent), "id": p["id"],
                      "status": p["status"], "repo": p["repo"], "standing_scope": scope,
                      "dropped": dropped, "recall": recall, "memory_sha256": sha("memory"),
                      "review": review, "review_sha256": sha("review"),
                      "outputs": strs("outputs", "allowed")}))
    sys.exit(0)
if scope or recall:
    parts = []
    if scope:
        parts.append(f"after the default cold boot, call cold_boot_index with "
                     f"scope={json.dumps(scope)} (standing tier, announce once)")
    if recall:
        parts.append("search_thoughts: " + "; ".join(recall))
    lines.append("Memory: " + "; then ".join(parts) + ".")
if dropped:
    lines.append(f"Memory: dropped Sensitive bucket(s) {j(dropped)}; they need a live confirm, never a standing scope.")

prefer, avoid = strs("skills", "prefer"), strs("skills", "avoid")
if prefer or avoid:
    s = []
    if prefer: s.append(f"prefer {j(prefer)}")
    if avoid: s.append(f"do not use {j(avoid)}")
    lines.append("Skills: " + "; ".join(s) + ".")

if val("engagement", "mode") == "per-prospect" and val("engagement", "root"):
    root = val("engagement", "root").rstrip("/")
    lines.append(f"Engagement: read {root}/<prospect-slug>/ENGAGEMENT.md first (from _TEMPLATE "
                 f"if missing); update it before ending; pointers only.")

triggers = strs("ringer", "triggers")
if triggers:
    lines.append(f"Ringer steps declared in: {j(triggers)}.")

design, change, lenses = val("review", "design"), val("review", "change"), strs("review", "lenses")
if design or change or lenses:
    r = [f"design={design or 'optional'}", f"change={change or 'optional'}"]
    if lenses: r.append(f"lenses={j(lenses)}")
    lines.append("Review: " + ", ".join(r) + ".")

criteria, checks = strs("done", "criteria"), strs("done", "checks")
if criteria or checks:
    d = []
    if criteria: d.append("Done when: " + "; ".join(criteria) + ".")
    if checks: d.append("Prove with: " + ", ".join(f"`{c}`" for c in checks))
    lines.append(" ".join(d))

allowed = strs("outputs", "allowed")
if allowed:
    lines.append(f"Output only to: {j(allowed)}.")

print("\n".join(lines))
PYEOF

python3 -c "$PY" "$PAYLOAD" "$MODE" 2>/dev/null || true
exit 0
