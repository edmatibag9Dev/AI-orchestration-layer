# check_output.py — skills/project-start/scripts, version 1.0.1
import argparse
import hashlib
import json
import os
import re
import sys
import tomllib
from pathlib import Path

CANONICAL_VOICE_SHA256 = "733ddaaa9eac94743aea60fb2aae7f93f67094134ffe30f2486e393b6fc23b68"
DEFAULT_LIMITS = {
    "max_avg_sentence_words": 18,
    "max_sentence_words": 30,
    "max_paragraph_sentences": 3,
    "max_grade": 9,
    "max_summary_words": 100,
    "max_cell_words": 25,
    "acronym_allowlist": [],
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
            for entry in v:
                if entry not in cur_set:
                    findings.append(("FAIL", rule_name, f"acronym_allowlist adds {entry}"))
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
        for prefix in ("output:", "docx:", "spec:", "voice:"):
            if line.startswith(prefix):
                parts = line[len(prefix):].strip().split()
                if len(parts) < 2:
                    continue
                path = parts[0]
                old_hash = parts[1]
                new_hash = sha256_file(path)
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
    seen = {}
    for u in mu:
        for tok in re.findall(r"\b[A-Z]{2,6}\b", u["raw"]):
            if tok in allowlist:
                continue
            if tok not in seen:
                seen[tok] = u
    for ac, u in seen.items():
        defined = (re.search(r"\b" + re.escape(ac) + r"\s*\([A-Za-z][^)]*\)", u["raw"]) or
                   re.search(r"[A-Za-z]\s*\([^)]*\b" + re.escape(ac) + r"\b[^)]*\)", u["raw"]))
        if not defined:
            findings.append(("FAIL", "ACRONYM", args.output, f"line {u['line']}: {ac} undefined"))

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
        write_check_file(args, out_name, findings, voice_hash, spec_hash)
    if args.final:
        cf = Path(args.run) / "checks" / f"{out_name}.check.md"
        if cf.exists():
            m = re.search(r"^attempt: (\d+)$", cf.read_text(), re.M)
            if m and int(m.group(1)) > 3:
                print(f"WARN ATTEMPT {cf}: attempt over 3")

    return 1 if fails else 0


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


def write_check_file(args, out_name, findings, voice_hash, spec_hash):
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
