# project scaffold — skills/project-start/scripts, version 1.0.0
"""Create deterministic project starter files from a validated intake."""

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path


VERSION = "1.0.0"
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
ROOT_KEYS = {"slug", "name", "created", "kind", "tier", "purpose", "design_line", "outputs",
             "output_root", "connectors", "done", "privacy", "scope_gate", "sources_not_committed"}
REPEAT_KEYS = {"unit_of_work", "same_every_run", "new_each_run", "skill", "steps"}
OUTPUT_KEYS = {"slug", "name", "audience", "decision", "customer_facing", "format", "sections",
               "max_words_total", "section_max_words", "filename"}
STEP_KEYS = {"slug", "job", "reads_run", "reads_every", "do_not_load", "writes", "check", "outputs"}
MARKERS = ("AGENTS.md", "CLAUDE.md", "REWORK.md", "project.toml", "README.md",
           ".scaffold-ledger.json", "output-specs", "tools", "skills")
TOOL_NAMES = ("check_output.py", "render_docx.py", "check_contracts.py")


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--answers", required=True)
    parser.add_argument("--dir", required=True, dest="project_dir")
    parser.add_argument("--templates")
    parser.add_argument("--tools")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--expect")
    return parser.parse_args(argv)


def validate_intake(data):
    """Return a validated copy and a list of validation problems."""
    problems = []

    def problem(path, message):
        problems.append(f"{path}: {message}")

    def exact_keys(value, allowed, required, path):
        if not isinstance(value, dict):
            problem(path, "must be an object")
            return False
        for key in sorted(set(value) - allowed):
            problem(f"{path}.{key}", "unknown key")
        for key in sorted(required - set(value)):
            problem(f"{path}.{key}", "required key is missing")
        return True

    if not isinstance(data, dict):
        return data, ["intake: must be an object"]
    tier = data.get("tier")
    allowed = ROOT_KEYS | (REPEAT_KEYS if tier == "repeatable" else set())
    exact_keys(data, allowed, allowed, "intake")
    if tier not in ("one-off", "repeatable"):
        problem("intake.tier", "must be one-off or repeatable")
    if tier == "one-off":
        for key in sorted(REPEAT_KEYS & set(data)):
            problem(f"intake.{key}", "is forbidden for one-off tier")

    scalar_types = {"slug": str, "name": str, "created": str, "kind": str, "tier": str,
                    "purpose": str, "design_line": str, "output_root": str, "scope_gate": str,
                    "sources_not_committed": str}
    for key, kind in scalar_types.items():
        if key in data and not isinstance(data[key], kind):
            problem(f"intake.{key}", f"must be {kind.__name__}")
    for key in ("outputs", "connectors", "done", "privacy"):
        if key in data and not isinstance(data[key], list):
            problem(f"intake.{key}", "must be a list")
    if data.get("kind") not in ("repo", "folder"):
        problem("intake.kind", "must be repo or folder")
    created = data.get("created")
    if isinstance(created, str):
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", created):
                raise ValueError
            datetime.date.fromisoformat(created)
        except ValueError:
            problem("intake.created", "must be a valid YYYY-MM-DD date")

    def slug(value, path):
        if not isinstance(value, str) or not 2 <= len(value) <= 40 or not SLUG_RE.fullmatch(value):
            problem(path, "must be a 2-40 character lower-case kebab slug")

    if "slug" in data:
        slug(data["slug"], "intake.slug")
    root = data.get("output_root")
    if isinstance(root, str) and not re.fullmatch(r"(?:[a-z0-9_]+(?:-[a-z0-9_]+)*/)+", root):
        problem("intake.output_root", "must be a safe relative path ending in /")

    outputs = data.get("outputs", []) if isinstance(data.get("outputs"), list) else []
    seen = set()
    for i, out in enumerate(outputs):
        path = f"intake.outputs[{i}]"
        if not exact_keys(out, OUTPUT_KEYS, OUTPUT_KEYS, path):
            continue
        slug(out.get("slug"), path + ".slug")
        if isinstance(out.get("slug"), str):
            if out["slug"] in seen:
                problem(path + ".slug", "must be unique")
            seen.add(out["slug"])
        types = {"name": str, "audience": str, "decision": str, "customer_facing": bool,
                 "format": str, "sections": list, "max_words_total": int,
                 "section_max_words": dict, "filename": str}
        for key, kind in types.items():
            if key in out and (not isinstance(out[key], kind) or (kind is int and isinstance(out[key], bool))):
                problem(f"{path}.{key}", f"must be {kind.__name__}")
        fmt = out.get("format")
        if fmt not in ("md", "docx", "html"):
            problem(path + ".format", "must be md, docx or html")
        sections = out.get("sections", []) if isinstance(out.get("sections"), list) else []
        if not 1 <= len(sections) <= 12 or len(set(map(str, sections))) != len(sections):
            problem(path + ".sections", "must have 1-12 unique entries")
        reserved = {"provided documentation", "sources"} | ({"open questions"} if out.get("customer_facing") else set())
        for section in sections:
            if not isinstance(section, str):
                problem(path + ".sections", "entries must be strings")
            elif section.casefold() in reserved:
                problem(path + ".sections", f"reserved section: {section}")
        caps = out.get("section_max_words", {}) if isinstance(out.get("section_max_words"), dict) else {}
        for key, value in caps.items():
            if key not in sections:
                problem(path + ".section_max_words", f"key is not a section: {key}")
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                problem(path + ".section_max_words", f"{key} must be a positive integer")
        if not isinstance(out.get("max_words_total"), int) or isinstance(out.get("max_words_total"), bool) or out.get("max_words_total", 0) <= 0:
            problem(path + ".max_words_total", "must be a positive integer")
        filename = out.get("filename")
        if isinstance(filename, str):
            literal = filename.replace("{date}", "").replace("{n}", "")
            if (not literal or not re.fullmatch(r"[A-Za-z0-9_.-]+", literal) or "{" in literal or "}" in literal
                    or fmt in ("md", "docx", "html") and not filename.endswith("." + fmt)):
                problem(path + ".filename", "has invalid characters or extension")

    connectors = data.get("connectors", []) if isinstance(data.get("connectors"), list) else []
    for i, connector in enumerate(connectors):
        exact_keys(connector, {"name", "use"}, {"name", "use"}, f"intake.connectors[{i}]")
        if isinstance(connector, dict):
            for key in ("name", "use"):
                if key in connector and not isinstance(connector[key], str):
                    problem(f"intake.connectors[{i}].{key}", "must be str")
    for key in ("done", "privacy"):
        values = data.get(key, []) if isinstance(data.get(key), list) else []
        if any(not isinstance(value, str) for value in values):
            problem(f"intake.{key}", "entries must be strings")

    steps = data.get("steps", []) if isinstance(data.get("steps"), list) else []
    if tier == "repeatable":
        skill = data.get("skill")
        if exact_keys(skill, {"name", "triggers"}, {"name", "triggers"}, "intake.skill"):
            slug(skill.get("name"), "intake.skill.name")
            if not isinstance(skill.get("triggers"), list):
                problem("intake.skill.triggers", "must be a list")
            elif any(not isinstance(x, str) for x in skill["triggers"]):
                problem("intake.skill.triggers", "entries must be strings")
        for key in ("unit_of_work", "same_every_run", "new_each_run"):
            if key in data and not isinstance(data[key], str):
                problem(f"intake.{key}", "must be str")
        if not isinstance(data.get("steps"), list):
            problem("intake.steps", "must be a list")
    step_seen = set()
    for i, step in enumerate(steps):
        path = f"intake.steps[{i}]"
        if not exact_keys(step, STEP_KEYS, STEP_KEYS, path):
            continue
        slug(step.get("slug"), path + ".slug")
        if isinstance(step.get("slug"), str):
            if step["slug"] in step_seen:
                problem(path + ".slug", "must be unique")
            step_seen.add(step["slug"])
        for key in ("job", "check"):
            if not isinstance(step.get(key), str):
                problem(f"{path}.{key}", "must be str")
        for key in ("reads_run", "reads_every", "do_not_load", "writes", "outputs"):
            value = step.get(key)
            if not isinstance(value, list):
                problem(f"{path}.{key}", "must be a list")
            elif any(not isinstance(x, str) for x in value):
                problem(f"{path}.{key}", "entries must be strings")
        for output in step.get("outputs", []) if isinstance(step.get("outputs"), list) else []:
            if not isinstance(output, str) or output not in seen:
                problem(path + ".outputs", f"unknown output: {output}")

    def inspect(value, path, key=""):
        if isinstance(value, str):
            cap = 600 if key == "purpose" else 400 if key in ("scope_gate", "sources_not_committed") else 200
            if len(value) > cap:
                problem(path, f"exceeds {cap} characters")
            if "\n" in value or "\r" in value or "\t" in value:
                problem(path, "must be one line")
            for forbidden in ("{{", "`", "<!--", "@"):
                if forbidden in value:
                    problem(path, f"contains forbidden {forbidden}")
            if value.startswith(("#", ">")):
                problem(path, "must not start with # or >")
        elif isinstance(value, list):
            if len(value) > 20:
                problem(path, "list exceeds 20 items")
            for i, item in enumerate(value):
                inspect(item, f"{path}[{i}]")
        elif isinstance(value, dict):
            for child_key, item in value.items():
                inspect(item, f"{path}.{child_key}", child_key)

    inspect(data, "intake")
    return data, problems


def lookup(key, stack):
    if key == ".":
        return stack[-1]
    parts = key.split(".")
    for frame in reversed(stack):
        if isinstance(frame, dict) and parts[0] in frame:
            value = frame[parts[0]]
            for part in parts[1:]:
                if not isinstance(value, dict) or part not in value:
                    raise ValueError(f"unknown template key: {key}")
                value = value[part]
            return value
    raise ValueError(f"unknown template key: {key}")


def render_template(source, context, frames=()):
    source = re.sub(r"(?m)^[ \t]*({{[#/^][^{}]+}})[ \t]*(?:\n|$)", r"\1", source)
    token = re.compile(r"{{\s*([#/^]?)([^{}]+?)\s*}}")

    def parse(position=0, closing=None):
        nodes = []
        while True:
            match = token.search(source, position)
            if not match:
                if closing:
                    raise ValueError(f"unclosed template section: {closing}")
                nodes.append(("text", source[position:]))
                return nodes, len(source)
            nodes.append(("text", source[position:match.start()]))
            mark, key = match.group(1), match.group(2).strip()
            if mark == "/":
                if key != closing:
                    raise ValueError(f"mismatched template section: {key}")
                return nodes, match.end()
            if mark in ("#", "^"):
                children, position = parse(match.end(), key)
                nodes.append(("section", mark == "^", key, children))
            else:
                nodes.append(("var", key))
                position = match.end()

    def evaluate(nodes, stack):
        pieces = []
        for node in nodes:
            if node[0] == "text":
                pieces.append(node[1])
            elif node[0] == "var":
                pieces.append(str(lookup(node[1], stack)))
            else:
                _, inverted, key, children = node
                value = lookup(key, stack)
                if inverted:
                    if not value:
                        pieces.append(evaluate(children, stack))
                elif value:
                    frames = value if isinstance(value, list) else [value if isinstance(value, dict) else None]
                    for frame in frames:
                        pieces.append(evaluate(children, stack + ([] if frame is None else [frame])))
        return "".join(pieces)

    result = evaluate(parse()[0], [context, *frames])
    if "{{" in result:
        raise ValueError("unrendered template syntax")
    return result


def render_files(intake, templates_dir, tools_dir):
    """Return the complete relative-path-to-bytes mapping."""
    templates_dir = Path(templates_dir)
    tools_dir = Path(tools_dir)
    root = dict(intake)
    root.update({
        "steps": [], "skill": {"name": "", "triggers": []}, "unit_of_work": "",
        "same_every_run": "", "new_each_run": "", "repeatable": intake["tier"] == "repeatable",
        "one_off": intake["tier"] == "one-off", "is_repo": intake["kind"] == "repo",
        "has_scope_gate": bool(intake["scope_gate"]),
    })
    if intake["tier"] == "repeatable":
        root.update({key: intake[key] for key in REPEAT_KEYS})
    root["triggers_quoted"] = ", ".join(json.dumps(value, ensure_ascii=False)
                                            for value in root["skill"]["triggers"])
    root["done"] = [{"n": i + 3, "text": value} for i, value in enumerate(intake["done"])]
    root["last_n"] = 3 + len(root["done"])

    enriched_outputs = []
    for output in intake["outputs"]:
        item = dict(output)
        item["customer_facing_word"] = "Yes" if item["customer_facing"] else "No"
        item["customer_facing_toml"] = "true" if item["customer_facing"] else "false"
        for key in ("audience", "format", "filename", "sections"):
            item[key + "_toml"] = json.dumps(item[key], ensure_ascii=False)
        item["section_caps"] = [
            {"key_toml": json.dumps(section, ensure_ascii=False), "value": item["section_max_words"][section]}
            for section in item["sections"] if section in item["section_max_words"]
        ]
        item["summary_section"] = item["sections"][0]
        item["md_name"] = re.sub(r"\.[^.]+$", ".md", item["filename"])
        item["docx"] = item["format"] == "docx"
        command = (f"python3 tools/check_output.py --spec output-specs/{item['slug']}/SPEC.md "
                   f"--run <run> --output <run>/{item['md_name']}")
        if item["docx"]:
            command += f" --docx <run>/{item['filename']}"
        item["check_cmd"] = command
        enriched_outputs.append(item)
    root["outputs"] = enriched_outputs
    output_map = {item["slug"]: item for item in enriched_outputs}

    def markdown_items(values):
        if not values:
            return "None"
        return ", ".join(f"`{value}`" if "/" in value or re.search(r"\.[A-Za-z0-9]+$", value)
                         else value for value in values)

    enriched_steps = []
    for i, step in enumerate(intake.get("steps", []), 1):
        item = dict(step)
        item.update({"n": i, "nn": f"{i:02d}",
                     "file": f"steps/{i:02d}-{item['slug']}.md",
                     "check_file": f"checks/check_{i:02d}_{item['slug']}.py"})
        for source, target in (("reads_run", "reads_run_md"), ("reads_every", "reads_every_md"),
                               ("do_not_load", "do_not_load_md"), ("writes", "writes_md")):
            item[target] = markdown_items(item[source])
        item["step_outputs"] = [output_map[slug] for slug in item["outputs"]]
        enriched_steps.append(item)
    root["steps"] = enriched_steps

    def template(name, frames=()):
        source = (templates_dir / name).read_text(encoding="utf-8")
        return render_template(source, root, frames).encode("utf-8")

    files = {
        "AGENTS.md": template("AGENTS.md.tmpl"),
        "CLAUDE.md": template("CLAUDE.md.tmpl"),
        "REWORK.md": template("REWORK.md.tmpl"),
        ".gitignore": template("gitignore.tmpl"),
    }
    for output in enriched_outputs:
        base = f"output-specs/{output['slug']}"
        files[f"{base}/SPEC.md"] = template("output-SPEC.md.tmpl", (output,))
        files[f"{base}/template.md"] = template("output-template.md.tmpl", (output,))
        files[f"{base}/example.md"] = template("output-example.md.tmpl", (output,))
    run_root = intake["output_root"] + "_TEMPLATE"
    for name in ("STATE", "DECISIONS", "INDEX", "SOURCES"):
        files[f"{run_root}/{name}.md"] = template(f"run-{name}.md.tmpl")
    keep = template("run-keep.tmpl")
    files[f"{run_root}/inputs/.keep"] = keep
    files[f"{run_root}/checks/.keep"] = keep
    for name in TOOL_NAMES:
        files[f"tools/{name}"] = (tools_dir / name).read_bytes()
    if root["repeatable"]:
        skill_base = f"skills/{root['skill']['name']}"
        files[f"{skill_base}/SKILL.md"] = template("SKILL.md.tmpl")
        for step in enriched_steps:
            files[f"{skill_base}/{step['file']}"] = template("step.md.tmpl", (step,))
            files[f"{skill_base}/{step['check_file']}"] = template("check_step.py.tmpl", (step,))
    return files


def write_files(project_dir, files, intake, digest):
    """Write through a sibling temporary directory."""
    target = Path(project_dir)
    temp = target.parent / f".scaffold-tmp-{intake['slug']}"
    moved = []
    made_dirs = []
    hashes = {path: hashlib.sha256(content).hexdigest() for path, content in files.items()}
    intake_text = json.dumps(intake, sort_keys=True, ensure_ascii=False)
    ledger = {
        "scaffold_version": VERSION,
        "intake": intake,
        "intake_sha256": hashlib.sha256(intake_text.encode("utf-8")).hexdigest(),
        "digest": digest,
        "files": hashes,
    }
    ledger_bytes = (json.dumps(ledger, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        temp.mkdir()
        for relative, content in sorted({**files, ".scaffold-ledger.json": ledger_bytes}.items()):
            path = temp / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            if relative.endswith(".py"):
                path.chmod(0o755)
        order = sorted(files) + [".scaffold-ledger.json"]
        for relative in order:
            source = temp / relative
            destination = target / relative
            missing = []
            parent = destination.parent
            while parent != target and not parent.exists():
                missing.append(parent)
                parent = parent.parent
            destination.parent.mkdir(parents=True, exist_ok=True)
            made_dirs.extend(reversed(missing))
            os.link(source, destination)
            moved.append(destination)
            source.unlink()
    except OSError as exc:
        for path in reversed(moved):
            try:
                path.unlink()
            except OSError:
                pass
        for directory in reversed(made_dirs):
            try:
                directory.rmdir()
            except OSError:
                pass
        shutil.rmtree(temp, ignore_errors=True)
        return [f"failed move: {exc}"]
    shutil.rmtree(temp, ignore_errors=True)
    return []


def file_digest(files):
    hashes = {path: hashlib.sha256(content).hexdigest() for path, content in files.items()}
    listing = "".join(f"{hashes[path]}  {path}\n" for path in sorted(files))
    return hashlib.sha256(listing.encode("utf-8")).hexdigest(), hashes


def existing_state(target, intake):
    output_marker = intake["output_root"].rstrip("/")
    markers = [*MARKERS, output_marker]
    problems = [f"marker exists: {marker}" for marker in markers if (target / marker).exists()]
    temp = target.parent / f".scaffold-tmp-{intake['slug']}"
    if temp.exists():
        problems.append(f"temporary folder exists: {temp.name}")
    kept = []
    if not problems:
        kept = sorted(str(path.relative_to(target)) for path in target.rglob("*")
                      if path.is_file() and ".git" not in path.relative_to(target).parts)
    return problems, kept


def main(argv=None):
    args = parse_args(argv)
    answers = Path(args.answers)
    target = Path(args.project_dir)
    if not answers.is_file() or not target.is_dir():
        print("missing answers file or --dir folder", file=sys.stderr)
        return 2
    try:
        data = json.loads(answers.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"bad JSON: {exc}", file=sys.stderr)
        return 2
    intake, problems = validate_intake(data)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    conflicts, kept = existing_state(target, intake)
    if conflicts:
        print("\n".join(conflicts), file=sys.stderr)
        return 1
    script_dir = Path(__file__).resolve().parent
    templates = Path(args.templates) if args.templates else script_dir.parent / "templates"
    tools = Path(args.tools) if args.tools else script_dir
    try:
        files = render_files(intake, templates, tools)
    except (OSError, UnicodeError, ValueError, KeyError) as exc:
        print(f"render error: {exc}", file=sys.stderr)
        return 1
    digest, hashes = file_digest(files)
    for relative in sorted(files):
        print(f"{hashes[relative]}  {relative}")
    print(files["CLAUDE.md"].decode("utf-8"), end="")
    for relative in kept:
        print(f"kept: {relative}")
    print(f"digest: {digest}")
    if args.dry_run:
        return 0
    if not args.expect:
        print("real run requires --expect <digest>", file=sys.stderr)
        return 1
    if args.expect != digest:
        print(f"digest mismatch: expected {args.expect}, rendered {digest}", file=sys.stderr)
        return 1
    problems = write_files(target, files, intake, digest)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
