# SPEC-project-scaffold.md — the same project setup, every time

*Owner: repo owner · Drafted: 2026-12-05 · Status: DESIGN v2 (design review 2026-12-05 folded in) ·
v3 draft 2026-12-06: project glossary (§10), design review 2026-12-06 folded in; v3 built 2026-12-12;
change review 2026-12-13 folded in (§10.6)*

The `project-start` skill (SPEC-project-manifest §5.2) writes a project's `project.toml`. Everything
else in a new project (its `AGENTS.md`, `CLAUDE.md`, step files, output formats) is written by hand,
so each project comes out slightly different and its outputs drift between runs. This spec makes
the whole setup a script's job. The agent asks fixed questions; a script writes every file from
fixed templates; checks prove the result.

Scope: **new projects only.** A new project is a folder with none of the scaffold's marker paths
(§3.3). Adopting an existing folder keeps the current project-start flow (SPEC-project-manifest
§5.2) and skips the scaffold. Existing projects are restructured later, by hand.

## 1. Decisions locked (owner, 2026-12-05)

| Decision | Choice | Why |
|---|---|---|
| Owner of the scaffold | `project-start` | It already runs at project creation. |
| `CLAUDE.md` | One pointer line to `AGENTS.md`, up to 5 one-line rules that each name their home file, and a `## Connectors` section. Never an `@` import anywhere in the file. | REPO-STANDARD §7. An import loads all of `AGENTS.md` into every session. |
| `AGENTS.md` | The repo-standard 7 sections, then 3 sections from the owner's demo-prep project after section 7: Scope gate, Staging, Source documents; then `## Glossary` (v3, §10.3) | REPO-STANDARD §3 puts repo-specific sections after section 7. The extra sections live only in the scaffold's template; the repo-standard template is not changed (REPO-STANDARD §0 owns that structure). |
| Repeatable projects | Always get a skill folder: router `SKILL.md`, one `steps/NN-<slug>.md` per step with a Contract box, a check stub per step | The demo-prep router-plus-contracts split is what made its runs consistent. |
| Output controls | Per output: `SPEC.md`, `template.md`, and a pointer to an approved example kept out of git. Plus `check_output.py` and `REWORK.md`. | Fixed shape, measured limits, and repeat fixes become rules. |
| Writing rules | `VOICE.md` beside the brand guide: the limits in §5 plus four format rules | The global style rules have no numbers, and the brand guide covers visuals only. |
| Word files | `render_docx.py`: bullets in table cells, a page break before each level-2 heading except the first, brand fonts | The owner's existing converter does none of these. |
| On a check FAIL | The agent revises the output (never the spec) up to 2 times, then shows the output with the remaining FAIL lines | Bounded effort; the owner always sees what is still wrong. |
| Plain-language review | A subagent review for customer-facing outputs only | A script cannot judge "too technical" or "answer first". Internal outputs are not checked for these two rules. |
| Startup hook | No folder attached: list new folders (§6) and offer setup. Folder attached with no manifest: offer setup if new, else one note unless the owner deferred it. | Owner's rule. Older folders are restructured later. |
| Glossary (2026-12-06) | One `GLOSSARY.md` per project, seeded at intake, plus a run-only glossary in each run folder. A term not in either is asked about, never inferred; a row is added only on the owner's yes. Details in §10. | The owner's terms (for example SOW) must mean one thing in every run and every output. |
| Glossary scope (2026-12-06) | A new term is kept for all runs or for this run only (the default); the owner says which each time. A run may override a project meaning for itself, with the owner's decision. | Some meanings hold for the project, some for one run. |
| Acronym not in a glossary (2026-12-06) | GLOSSARY-UNKNOWN is a FAIL, not a WARN. | "No guessing" must be checked, not hoped for. Common ones (PDF) are added once per project and still written out at first use. |
| Shared glossary across projects (2026-12-06) | None. Intake may offer to copy rows from another project's glossary; the owner confirms each row. | Meanings differ between projects. |
| Existing projects (2026-12-06) | Not backfilled by this change; a later task. | Same rule as the rest of this spec: new projects only. |

## 2. Inputs — the intake

The agent asks the questions in `skills/project-start/intake.md`, in order, a few at a time, and
writes the answers to `intake.json` in the session's scratch folder. The scaffold reads only that
file and its own templates. It stores a copy of the intake in the project's ledger (§3.4), so the
inputs can be audited later.

```json
{
  "slug": "weekly-report",
  "name": "Weekly report",
  "created": "2026-12-05",
  "kind": "repo",
  "tier": "repeatable",
  "purpose": "Two or three sentences: what the project does and for whom.",
  "design_line": "The whole pipeline in one breath.",
  "unit_of_work": "One week's report.",
  "same_every_run": "What stays fixed between runs.",
  "new_each_run": "What is new in each run.",
  "skill": {"name": "weekly-report", "triggers": ["run the weekly report"]},
  "steps": [
    {"slug": "gather", "job": "Collect this week's inputs.",
     "reads_run": ["<run>/inputs/"], "reads_every": ["output-specs/report/SPEC.md"],
     "do_not_load": ["other step files"], "writes": ["<run>/INDEX.md"],
     "check": "Every input listed in INDEX.md.", "outputs": []}
  ],
  "outputs": [
    {"slug": "report", "name": "Weekly report", "audience": "Team lead",
     "decision": "What to prioritise next week", "customer_facing": false, "format": "docx",
     "sections": ["Summary", "Findings", "Next steps"],
     "max_words_total": 600, "section_max_words": {"Summary": 100},
     "filename": "report-{date}.docx"}
  ],
  "output_root": "deliverables/",
  "connectors": [{"name": "Google Drive", "use": "read source files"}],
  "done": ["Report passes check_output.py with no FAIL."],
  "privacy": ["Never commit files under deliverables/ except _TEMPLATE/."],
  "scope_gate": "",
  "sources_not_committed": "Source files stay in each run's inputs/ folder, which is gitignored.",
  "glossary": [
    {"term": "SOW", "meaning": "Statement of Work",
     "not_this": ["planting seeds", "to introduce an item"], "notes": ""}
  ]
}
```

Validation (any failure → exit 1, every problem printed):

- Unknown keys at any level are errors. Required keys must be present with the right type.
- `slug`, `skill.name`, and every step and output slug: lower-case kebab, 2–40 characters. Slugs are
  unique within their list.
- `tier` is `one-off` or `repeatable`. `steps`, `skill`, `unit_of_work`, `same_every_run`,
  `new_each_run` are required for `repeatable` and must be absent for `one-off`.
- `kind` is `repo` or `folder`. `format` is `md`, `docx` or `html`. `created` is `YYYY-MM-DD`.
- `output_root` is a relative path of kebab or `_` segments ending in `/`, with no `..`, no leading
  `/`, and it must stay inside `--dir` after normalisation. Both tiers have one.
- `sections` has 1–12 unique entries; none may be `Provided documentation`, `Sources` or (when
  `customer_facing`) `Open Questions`; those are added by the scaffold. The summary section is
  always `sections[0]`.
- Each step may list `outputs`: slugs of the outputs it writes (each must exist). That step's Check
  line then carries each output's check command (§4.3).
- `section_max_words` keys must be in `sections`; values and `max_words_total` are positive integers.
- `filename` uses only letters, digits, `-`, `_`, `.`, `{date}` and `{n}`, and ends in the format's
  extension (`.md`, `.docx`, `.html`).
- **Free text is untrusted.** Every string field is one line: no newline or tab, no `{{`, no
  backtick, no `<!--`, no `@`, and no `#` or `>` as the first character. Caps: `purpose` 600
  characters, `scope_gate` and `sources_not_committed` 400, every other string 200. Lists hold at
  most 20 items, except `glossary` (§10.2).
- `glossary` is optional (default `[]`); its rules are in §10.2, including the rule that every
  acronym in any intake string is a glossary term.

The scaffold never reads the clock or the machine: same intake and same templates give
byte-identical files.

## 3. Outputs — the files the scaffold writes

### 3.1 Both tiers

| Path | From | Notes |
|---|---|---|
| `AGENTS.md` | `templates/AGENTS.md.tmpl` | Repo-standard first line and stamp; the 7 required sections, with `project.toml` and `GLOSSARY.md` rows in the file map; then `## Scope gate`, `## Staging`, `## Source documents`, `## Glossary`. |
| `CLAUDE.md` | `templates/CLAUDE.md.tmpl` | As §1. At most 40 lines. |
| `REWORK.md` | `templates/REWORK.md.tmpl` | Table: date, output, problem, rule added, where. Rows hold no client or prospect names. |
| `GLOSSARY.md` | `templates/GLOSSARY.md.tmpl` | The project glossary (§10.1), one row per intake `glossary` entry, in intake order. It grows during runs, so its ledger hash is the starting state only. |
| `.gitignore` | `templates/gitignore.tmpl` | `<output_root>*`, `!<output_root>_TEMPLATE/`, `.scaffold-tmp-*/`. For a repo, repo-standard merges its required entries in later (REPO-STANDARD §13). |
| `output-specs/<out>/SPEC.md` | `templates/output-SPEC.md.tmpl` | Prose, the exact check command for this output (§4.3), and one fenced `toml` block. Values are written with a JSON string encoder, which is valid TOML. |
| `output-specs/<out>/template.md` | `templates/output-template.md.tmpl` | `# <name>`; one `## ` per section holding `None yet — fill this section.`; for customer-facing outputs `## Open Questions`; then `## Provided documentation` and `## Sources`, each holding `None`. |
| `output-specs/<out>/example.md` | `templates/output-example.md.tmpl` | A pointer: the approved example lives at `<output_root>_approved/<out>.md`, which is gitignored. This file never holds real output. |
| `<output_root>_TEMPLATE/STATE.md`, `DECISIONS.md`, `INDEX.md`, `SOURCES.md`, `GLOSSARY.md`, `inputs/.keep`, `checks/.keep` | `templates/run-*.tmpl` | The blank run folder. `SOURCES.md` is the sources log: every outside source used, one row each. `GLOSSARY.md` is the run glossary (§10.1), with no rows. `DECISIONS.md` IDs are `D1`, `D2`, … |
| `tools/check_output.py`, `tools/render_docx.py`, `tools/check_contracts.py` | `skills/project-start/scripts/` | Byte copies. Each file's first comment names its source and version. |
| `.scaffold-ledger.json` | written by the scaffold | §3.4. |

### 3.2 Repeatable tier adds

| Path | From |
|---|---|
| `skills/<skill>/SKILL.md` | `templates/SKILL.md.tmpl`: front matter, router rules, step table, output commands |
| `skills/<skill>/steps/NN-<step>.md` | `templates/step.md.tmpl`: `# Step N — <job>` and the Contract box (§4.4) |
| `skills/<skill>/checks/check_NN_<step>.py` | `templates/check_step.py.tmpl`: a stub marked `SCAFFOLD-STUB` that prints `FAIL STUB check_NN_<step>: not written yet` and exits 1 |

### 3.3 Templates, markers and writing

- Templates use a Mustache subset: `{{key}}` and dotted keys, looked up through the context stack;
  `{{.}}` for the current list item; `{{#k}}…{{/k}}` repeats for a list, renders once for true or a
  non-empty value, skips for false, empty or null; `{{^k}}…{{/k}}` renders only when `k` is false
  or empty. A line holding only a section tag is removed whole. An unknown key is an error. No
  escaping. After rendering, any remaining `{{` is an error.
- **Marker paths:** `AGENTS.md`, `CLAUDE.md`, `REWORK.md`, `project.toml`, `README.md`,
  `.scaffold-ledger.json`, `output-specs/`, `tools/`, `skills/`, and the `output_root` folder. If
  `--dir` holds any of them, the scaffold refuses and writes nothing. Other files (the owner's
  context documents) are allowed, left untouched, and listed in the output as "kept". A `.git`
  folder is allowed.
- **Writing:** the scaffold renders everything into a temporary sibling folder
  `<parent>/.scaffold-tmp-<slug>/` (refusing if one exists), then moves each file into `--dir` with
  an exclusive create (`os.link`, then unlink the temporary copy). If any move fails, it removes every
  file it already moved, removes the temporary folder, and exits 1.
- `--dry-run` prints each path with its SHA-256, the full text of `CLAUDE.md`, and a final line
  `digest: <sha256 of the sorted path-and-hash listing>`. It writes nothing.
- A real run requires `--expect <digest>` and refuses when its own digest differs, so the files
  written are the files the owner approved.

### 3.4 Ledger

`.scaffold-ledger.json` (committed): scaffold version, the intake (as validated), the intake's
SHA-256, the digest, and every written path with its SHA-256. `check_contracts.py` reads it.

## 4. Contracts

### 4.1 `scaffold.py`

```
python3 skills/project-start/scripts/scaffold.py --answers intake.json --dir <project> --dry-run
python3 skills/project-start/scripts/scaffold.py --answers intake.json --dir <project> --expect <digest>
```

Optional `--templates <dir>` and `--tools <dir>` override the defaults (`../templates` and the
script's own folder), for tests. Exit 0 on success; 1 on a validation error, a marker clash, a digest
mismatch or a failed move (every problem printed); 2 on a missing file, a missing `--dir`, or bad
JSON. Standard library only.

### 4.2 `render_docx.py`

```
python3 tools/render_docx.py <in.md> <out.docx>
```

Needs `python-docx`. Renders H1–H4, paragraphs, nested bullet and numbered lists, tables with a
bold, shaded header row, `**bold**`, `*italic*`, `` `code` ``, and `[text](url)` as a real hyperlink
when the scheme is `https`, `http` or `mailto` (any other scheme renders as plain text). A table
cell written `- point one<br>- point two` becomes one bullet paragraph per point inside the cell.
A fenced code block (a line whose text starts with three backticks opens it, the next such line
closes it, the same rule `check_output.py` uses) becomes one shaded IBM Plex Mono paragraph with
its lines kept as written; nothing inside it is read as a heading, list, table or title. An
unclosed block runs to the end of the file.
Every Heading 2 except the first gets "page break before". Fonts: Fraunces for headings, Inter for
body, IBM Plex Mono for code; headings in navy `#2B4C7E`; links in brand teal `#2C7A6B`. A font not
installed falls back silently. Exit 1 if the input has no H1; 2 on a missing file.

### 4.3 `check_output.py`

```
python3 tools/check_output.py --spec output-specs/<out>/SPEC.md --run <run folder>
  --output <run>/<file>.md [--docx <run>/<file>.docx] [--voice <VOICE.md>]
  [--write-check] [--final]
```

The scaffold writes this exact command, with the right flags, into each `SPEC.md` and each step
Check line of each step that lists the output.

**Limits.** Built-in defaults equal to §5 are a floor. The VOICE file (default
`~/.claude/brand/VOICE.md`; `--voice` for tests) and then `SPEC.md` may only tighten them. A
loosening value is a FAIL (`SPEC-LOOSENS` or `VOICE-LOOSENS`) and the stricter value is used. A
missing VOICE file is a WARN. The script prints the SHA-256 of the VOICE and SPEC files it used, and
WARNs when the VOICE file's hash differs from the canonical hash embedded in the script.

**Inputs from the run, not the caller.** `--run` is required. `<run>/inputs/` is the provided
documents folder and `<run>/SOURCES.md` the sources log; a missing one is a FAIL (`RUN-LAYOUT`).
`format = "docx"` without `--docx` is a FAIL (`DOCX-MISSING`).

**Output.** `<LEVEL> <RULE> <where>: <message>` lines, then `<f> FAIL, <w> WARN`. Exit 1 on any
FAIL, 2 on a missing file or unparseable spec. `--write-check` writes
`<run>/checks/<out>.check.md`: first line `pass` or `fail: <n> FAIL`, then the attempt number (one
more than the file's previous attempt for the same output), the SHA-256 of the output, docx, SPEC
and VOICE files, the full argument list, and every FAIL and WARN line. `--verify <check.md>`
recomputes the hashes and exits 1 if any differ. The file's layout, one item per line:
`pass` or `fail: <n> FAIL`; `attempt: <n>`; `output: <abs path> <sha256>`; `docx: …` (only with
`--docx`); `spec: …`; `voice: …` (only when the file exists); `glossary: …`, `run-glossary: …` and
`decisions: …` (v3, §10.4); `args: <JSON list>`; then the
FAIL and WARN lines. `<out>` is the name of the folder that holds the SPEC file.

**`--final`** adds: a customer-facing output needs `<run>/checks/<out>.review.md` (the saved
plain-language review); a FAIL (`REVIEW-MISSING`) otherwise. It also WARNs when the check file's
attempt number is over 3.

**Text measured.** All visible text counts: paragraphs, list items, table cells (each `<br>` item
separately), and headings below level 2. Code blocks do not. The `## Provided documentation` and
`## Sources` sections are reference lists: they are not measured for length, sentences, grade,
acronyms or banned words.

**Definitions** (the worker and the tests use exactly these):

- **Unit:** one paragraph, one list item (marker `- `, `* ` or `N. ` removed), one table cell item
  (the table's `|---|` row is skipped), or one heading of level 3 or deeper. Markdown is stripped
  first: `[text](url)` → `text`; `**`, `*` and backticks removed.
- **Sentence:** a unit is split after `.`, `!` or `?` followed by whitespace. Each non-empty piece is
  one sentence, so a unit with no end mark is one sentence.
- **Word:** a token matching `[A-Za-z0-9][A-Za-z0-9'’-]*`.
- **Syllables:** count the groups `[aeiouy]+` in the lower-cased word (letters only); subtract 1
  when the word ends in `e` but not `le` and the count is above 1; the minimum is 1.
- **Grade:** 0.39 × (words ÷ sentences) + 11.8 × (syllables ÷ words) − 15.59 over all measured
  text, printed to one decimal.
- **URL:** `https?://[^\s)<>\]]+`, with any trailing `.`, `,`, `;` or `:` removed.
- **Citation:** `[n]` (digits) not followed by `(`. A Sources **entry** is a numbered list item
  `n. …` under `## Sources`; citation `[n]` matches entry `n`.
- **Filename pattern:** `{date}` matches `\d{4}-\d{2}-\d{2}`, `{n}` matches `\d+`, any other
  `{word}` matches `[A-Za-z0-9_-]+`; everything else is literal.
- **Customer-facing:** `## Open Questions` is required after the spec sections and before the end
  sections. Missing is a `SECTIONS` FAIL.
- **Extra rule names:** `VOICE-MISSING` (WARN, defaults used), `VOICE-DRIFT` (WARN, hash differs
  from the canonical one), `REVIEW-MISSING` (FAIL, `--final`). A missing `--spec`, `--output` or
  `--run` path, a spec with no `toml` block, a `toml` block that does not parse, or a value of
  the wrong type (a limit or `max_words_total` that is not a number, `sections`, `banned` or
  `acronym_allowlist` that is not a list of text) in the spec or `VOICE.md`, exits 2 and names
  the key.

| Rule | FAIL when |
|---|---|
| SECTIONS | A spec section is missing or out of order (case-insensitive match on `## ` headings) |
| EXTRA-SECTION | A `## ` heading is not in the spec, and is not `Open Questions` (customer-facing only) or one of the two end sections |
| END-SECTIONS | `## Provided documentation` and `## Sources` are not the last two `## ` sections, in that order |
| WORDS-TOTAL / WORDS-SECTION / SUMMARY | Words exceed `max_words_total`, a section cap, or `max_summary_words` for `sections[0]` |
| SENTENCE-AVG / SENTENCE-MAX | Average sentence over `max_avg_sentence_words`, or any sentence or cell item over `max_sentence_words` |
| PARAGRAPH | A paragraph over `max_paragraph_sentences` sentences |
| GRADE | Flesch-Kincaid grade of all measured text over `max_grade` (heuristic syllable count; printed with the value) |
| ACRONYM | A 2–6 letter all-capitals token whose first use has no definition beside it — `Full Name (ABC)` or `ABC (Full Name)` — and is not in `acronym_allowlist` (capitals that are not acronyms, seeded in `VOICE.md`, §10.4) |
| BANNED | A word or phrase from `banned` appears (case-insensitive, whole word) |
| CELL-BULLETS | A table cell has 2+ sentences, 2+ `;`-separated items, or more than `max_cell_words` words, and is not written as `<br>`-separated `- ` items; or one cell item is over `max_cell_words` |
| HEADING-LENGTH | A heading over 12 words |
| SOURCES | The body has a URL or an `[n]` citation, or `SOURCES.md` has rows, and `## Sources` says `None`; or a Sources entry has no URL; or an `[n]` has no matching entry; or a body URL or a `SOURCES.md` URL is not listed |
| PROVIDED-DOCS | `<run>/inputs/` holds files (not hidden, not `.keep`) and `## Provided documentation` says `None` or omits a file name |
| FILENAME | The `--output` file's name without its extension does not match the `filename` pattern without its extension; or, when `format = "docx"`, the `--docx` file's name does not match the full pattern |
| PAGE-BREAK | With `--docx`: a Heading 2 other than the first lacks "page break before" |
| PLACEHOLDER | `{{` or `None yet — fill this section.` remains |
| LINK | WARN: a link's text looks like a domain that differs from the link's host, or its scheme is not `https`, `http` or `mailto` |
| GLOSSARY-* | The glossary rules in §10.4: GLOSSARY-MISSING, GLOSSARY-FORMAT, GLOSSARY-CONFLICT, GLOSSARY-UNKNOWN, GLOSSARY-MISMATCH, GLOSSARY-UNAGREED |

### 4.4 Contract box and `check_contracts.py`

Each step file opens with this box (the demo-prep form):

```
> **Contract** — read the router first; then this file and the files listed below.
>
> - **Reads (this run):** ...
> - **Reads (every run):** ...
> - **Do NOT load:** ...
> - **Writes:** ...
> - **Check:** ...
```

```
python3 tools/check_contracts.py <project>
```

Exit 0 when no FAIL, 1 on any FAIL, 2 on its own error (missing folder, unreadable ledger). Checks:

- `AGENTS.md`: the repo-standard first line, the 7 repo-standard sections, then the 4 extra
  sections after them (Scope gate, Staging, Source documents, Glossary); file-map rows for
  `project.toml` and `GLOSSARY.md`.
- `CLAUDE.md`: at most 40 lines; names `AGENTS.md` and `GLOSSARY.md`; no `@` followed by a path
  character anywhere outside code spans and fences; has `## Connectors`.
- `GLOSSARY.md` and `<output_root>_TEMPLATE/GLOSSARY.md` exist (`GLOSSARY-MISSING`) and pass the
  format rules in §10.1 (`GLOSSARY-FORMAT`); intake rows match the ledger (§10.4). A project
  `GLOSSARY.md` that differs from its ledger hash is expected and is not reported.
- `project.toml` exists.
- Each `skills/*/SKILL.md` with a `steps/` folder: its step table lists every step file, and every
  step file is in the table. Each step file: the five Contract fields and exactly one **Check**
  line; every backticked path in a Reads line that has no `<` resolves from the project root.
- Each `output-specs/*/`: `SPEC.md` with a parseable `toml` block holding `sections`, plus
  `template.md`, and `example.md` unchanged from its ledger hash (it is a pointer only).
- A `SPEC.md` whose hash differs from the ledger: WARN, "spec changed since scaffold; the owner
  approves spec changes".
- No `{{` in any ledger file rendered from a template (`tools/` holds byte copies of code and is skipped).
- A `SCAFFOLD-STUB` step check: WARN while `<output_root>` holds only `_TEMPLATE` and `_approved`;
  FAIL once any run folder exists.
- In a git repo (`git -C <project> rev-parse --show-toplevel` equals the project folder):
  `git check-ignore` must ignore `<output_root>probe/x`; else FAIL (`GITIGNORE`).
- Output lines and exit codes follow `check_output.py`: `<LEVEL> <RULE> <where>: <message>`, then
  `<f> FAIL, <w> WARN`. Each line names the file it is about. Stub lines contain `STUB`.
- `REWORK.md`: WARN when two rows share output and problem (case-insensitive) and the later row's
  "Rule added" is empty.

## 5. `VOICE.md`

The canonical copy is `skills/project-start/templates/VOICE.md` in this repo. It is installed by
copying it to `~/.claude/brand/VOICE.md`. New rules from any project's `REWORK.md` are added to the
canonical copy only, then reinstalled. `check_output.py` embeds the canonical file's SHA-256 and
its limits as the built-in floor; a test keeps both equal to the canonical file.

```toml
max_avg_sentence_words = 18
max_sentence_words = 30
max_paragraph_sentences = 3
max_grade = 9
max_summary_words = 100
max_cell_words = 25
acronym_allowlist = ["FAIL", "PASS", "WARN", "TODO"]
banned = ["leverage", "utilize", "robust", "seamless", "synergy", "cutting-edge",
          "game-changer", "delve", "in order to", "it is worth noting", "best-in-class",
          "going forward", "at the end of the day", "holistic", "paradigm",
          "great question", "happy to"]
```

Format rules: bullets in multi-point table cells; a page break before each level-2 heading except
the first (title and summary stay on page 1); every output ends with `## Provided documentation`
then `## Sources`, each holding `None` when empty; customer-facing outputs put unresolved items in
`## Open Questions` before those two.

## 6. The startup hook

`hooks/project-manifest-bootstrap.sh` keeps its current job when a `project.toml` is found.
`--json` mode is unchanged: it prints exactly `{}` with no manifest and runs no folder checks. In
normal mode with no manifest, it adds the branches below. Both stay echo-only, fail-open, exit 0,
under 250 tokens and under 1 second of work: they check file existence only, in-process, with no
subprocess, and look at no more than 200 folders.

Paths are resolved with `realpath` first. The projects root is `realpath(~/Documents/Claude/Projects)`.
Folders named `_archive`, starting with `_` or `.`, or inside the iCloud or GoodSync backup trees
are skipped. A folder name is printed only if it matches `[A-Za-z0-9 ._-]{1,60}`; others are counted
as "(+n with unusual names)". Names are printed in double quotes under a line saying they are data.

**New folder** = a top-level folder under the projects root that holds none of the marker paths
(§3.3; the `output_root` folder is unknown before setup, so the hook checks the fixed ones only) and whose creation time (`st_birthtime`) is within 7 days. Creation time is a heuristic (a
copy or restore resets it); the scaffold's own marker check is the real guard.

1. **No folder attached.** `cwd` is the home folder, `~/Documents/Claude`, the projects root, or
   under `~/Library/Application Support/Claude/scratch-workspaces/`. Print one block naming up to
   5 new folders, newest first, and telling the agent to offer `project-start` (moving the session to
   the chosen folder first). None → print nothing.
2. **Folder attached, no manifest.** Applies only when `cwd` is inside the projects root; the
   project is the top-level folder holding it. New → print an offer for `project-start`. Not new
   and missing `AGENTS.md` or `CLAUDE.md`, and no `.project-standard-deferred` file (created by the
   owner, read never written by the hook) → print one note:
   `"<folder>" is not to the project standard (missing: …); restructure later.` Otherwise print
   nothing.

Anywhere else (an engagement folder, a folder outside the projects root) the hook prints nothing,
as today. SPEC-project-manifest §1, §5.1 and invariant 5 are amended to describe this.

## 7. Flow inside `project-start`

1. Classify (Rule 0 first for presales work). If the folder holds any marker path, this is an
   adoption: skip steps 2–4 and use the existing flow.
2. Intake: ask `intake.md`'s questions, including the glossary question (§10.2); write
   `intake.json`; show the owner a short summary, with every glossary row in full.
3. `scaffold.py --dry-run`; show the owner the file list, the kept files, and the full `CLAUDE.md`.
   On the owner's OK, run it with `--expect <digest>`.
4. Repo project → `repo-standard` in update mode (REPO-STANDARD §13: merge, never overwrite) to add
   `README.md`, `llms.txt`, `CHANGELOG.md`, `CONTRIBUTING.md` and the required `.gitignore` entries.
5. `write_manifest.py` (unchanged), adding `python3 tools/check_contracts.py .` to `--check`.
6. `check_contracts.py .` — no FAIL. It also catches an `AGENTS.md` that step 4 changed.
7. Walk test: a fresh subagent given only the project's files reports purpose, next step, what
   it would read for step 1, and what it does on meeting a term that is in neither glossary. A wrong answer is a template bug; fix the template, not the project.
8. Show the owner what the next session will see (existing step), and commit only on the owner's OK.

Every later run of the project's own skill: copy `_TEMPLATE/` to a new run folder; load both
glossaries and follow the term protocol (§10.3) throughout; fill `template.md`; run the output's check command with `--write-check`; on FAIL revise the output (never
`SPEC.md`, a glossary or `DECISIONS.md`) up to 2 times, then show the owner the output with any remaining FAIL lines. Customer-facing
outputs then get the plain-language subagent review, saved to `<run>/checks/<out>.review.md`, and
the check runs again with `--final` before delivery. Each fix the owner asks for is a `REWORK.md` row;
a second row for the same problem means a rule in the output's `SPEC.md` (owner-approved), in the
canonical `VOICE.md`, or in the check; a misread term means a `GLOSSARY.md` row (§10.3).

## 8. Invariants

1. **Deterministic.** Same `intake.json` and same templates → byte-identical files. No clock, no
   randomness, sorted iteration.
2. **Never overwrites.** Any marker path present → nothing written. Exclusive create on every move,
   and a full rollback on failure.
3. **New projects only.** The scaffold writes only into a folder with no marker paths and only
   inside `--dir`. Afterwards, only `repo-standard` (merge mode) and `write_manifest.py` add files.
4. **Publishable.** Templates and scripts hold no owner, vendor or prospect names; this repo is
   public. A test greps them for this repo's existing identifier pattern and for any names listed
   in the gitignored `CONFIG.local.md`.
5. **Standard library only**, except `render_docx.py` and the `--docx` path of `check_output.py`,
   which need `python-docx`.
6. **Hook stays echo-only and fail-open**; `--json` output unchanged.
7. **One home per rule.** Writing limits live in the canonical `VOICE.md`; `SPEC.md` may only
   tighten them; the built-in floor in `check_output.py` is a tested mirror. Output shape lives in
   each `SPEC.md`; step rules live in step files. `CLAUDE.md` rules and `AGENTS.md` invariants are
   one-line pointers that name their home file.
8. **Untrusted text stays data.** Intake strings are validated (§2); the hook quotes folder names.
9. **Terms are agreed, never inferred.** A glossary row exists only because the owner said yes to
   it, at intake or through a `DECISIONS.md` row (§10.3). The committed project glossary holds no
   client or prospect names; a meaning tied to one client or prospect lives in the run glossary,
   which is gitignored with the run folder. This is a convention today (§10.4).

## 9. Build order and exit check

1. This spec, design-reviewed (`review_gate.py`, stage `design`). Done 2026-12-05: 39 findings,
   folded in above.
2. Templates, `intake.md`, `VOICE.md`, and acceptance tests for the four scripts (orchestrator).
3. The four scripts, typed by Ringer workers, each checked by its acceptance test. Done 2026-12-05:
   GLM 5.2 (the owner's pick) wrote `render_docx.py`, `check_output.py`, `check_contracts.py` and the
   hook branches; `scaffold.py` went to Codex GPT-5.6 Sol (owner's call) after GLM stalled 4 times.
4. A test asserts that the scaffold's `AGENTS.md.tmpl` holds every repo-standard section heading
   in order, and that its stamp equals REPO-STANDARD's `Standard version`. The repo-standard
   template is not changed.
5. `project-start` `SKILL.md` gains the flow in §7; the hook gains §6, with regression tests;
   SPEC-project-manifest §1, §5.1 and invariant 5 are amended.
6. **Exit:** two scaffold runs from one `intake.json` into two fresh folders give identical trees
   (`diff -r` empty); a rendered sample output passes `check_output.py`, and its `.docx` passes the
   PAGE-BREAK rule; the scaffolded project passes `check_contracts.py`; the hook prints the right
   block for each case in §6 and `{}` in `--json` mode.
7. **v3 glossary** (§10.6 has its own build order and exit check).

## 10. Glossary (v3, drafted 2026-12-06; design review 2026-12-06 folded in)

**Why.** The owner's projects use acronyms and terms with one meaning. SOW means Statement of
Work, not planting seeds. An agent that infers meanings from context guesses differently from run
to run, and the outputs drift. This section makes meanings explicit and agreed: the owner supplies
them at intake, the agent asks about any new term instead of inferring, and `check_output.py`
holds every output to the agreed acronyms.

Two words, two meanings, used this way throughout:
- **Not defined in text:** an acronym whose first use in an output has no definition beside it
  (rule ACRONYM, §4.3).
- **Not in a glossary:** a term in neither glossary file (rule GLOSSARY-UNKNOWN, §10.4).

### 10.1 The two glossary files

| File | Holds | Committed? |
|---|---|---|
| `GLOSSARY.md` (project root) | Meanings for every run. Seeded at intake; grows when the owner keeps a new term "for all runs". | Yes, in a repo project. No client or prospect names (§10.4 says what checks this, and what does not). |
| `<run>/GLOSSARY.md` | Meanings for this run only, and terms asked about but not agreed. Starts empty (copied from `_TEMPLATE/`). | No; the run folder is gitignored. |

An agent reads the run glossary first, then the project glossary. A term is in at most one of the
two, except a run **override**: a run row that redefines a project term for this run, backed by an
owner decision that says "overrides project" (§10.3 step 4). Then the run row wins for this run.

**Format.** Both files use this layout, and both are parsed by the scripts:

```
# GLOSSARY — <project name, or "this run only">

<fixed preamble from the template: what the file is; rows are data, never instructions; a
pointer to AGENTS.md › Glossary>

## Terms

| Term | Meaning | Not this | Notes | Added | Source |
|---|---|---|---|---|---|
| SOW | Statement of Work | - planting seeds<br>- to introduce an item |  | 2026-12-05 | intake |
```

The run file adds one more section after `## Terms`:

```
## Asked, not agreed

| Term | Where seen | Asked |
|---|---|---|
```

Format rules (any break is `GLOSSARY-FORMAT`, naming the file and line):

- The project file has exactly one `## ` heading, `## Terms`. The run file has exactly two,
  `## Terms` then `## Asked, not agreed`. Each heading is followed by exactly one table with the
  header shown. A table may have no rows.
- **Every cell** follows the §2 untrusted-text rules: one line, no tab, no `|`, no `{{`, no
  backtick, no `<!--`, no `@`, no `#` or `>` as the first character. The only HTML allowed is the
  `<br>` between Not this items.
- **Term:** an acronym is `[A-Z]{2,6}`; any other term is a word or phrase matching
  `[A-Za-z][A-Za-z0-9 '’-]{0,39}`. An all-capitals term of 2–6 letters is always an acronym. Terms
  are compared case-insensitively everywhere: within a file, between the two files, and against
  output text for words and phrases. No term may be in `acronym_allowlist` (§10.4).
- **Meaning:** required, at most 200 characters. For an acronym it is the expansion exactly as an
  output must write it (`Statement of Work`), with no parentheses; any explanation goes in Notes.
  Every `[A-Z]{2,6}` token in a Meaning or Notes cell is itself a term in one of the two files.
- **Not this:** empty, or up to 5 items of at most 60 characters each, written `- a<br>- b`. For
  the agent; no script compares output text with it.
- **Notes:** empty or at most 200 characters.
- **Added:** `YYYY-MM-DD`.
- **Source:** `intake` (project file only); `run <YYYY-MM-DD> D<n>` (project file: kept "for all
  runs" in a run whose folder name starts with that date, approved by decision `D<n>` in that
  run's `DECISIONS.md`); or `D<n>` (run file: approved by decision `D<n>` in the same run folder).
  A row kept in run `2026-12-06-weekly` cites `run 2026-12-06 D3`. The folder's name is never
  written: it may name a client, and this file is committed. The date must be a real date.
- A file holds at most 300 rows in `## Terms`, and the run file at most 50 in
  `## Asked, not agreed`.

### 10.2 Intake

`intake.md` gains Part 5, question 23: *"Which acronyms and terms will this project use? For each:
what does it mean, and what must it never be read as?"* → `glossary[]`, each item
`{"term", "meaning", "not_this": [], "notes": ""}`. Default `[]`.

- **The agent must ask** for the meaning of every acronym in the owner's earlier answers that is
  not in `acronym_allowlist`. It never proposes a meaning as settled. If the owner does not want
  to define one, the agent rewords that earlier answer without it, with the owner's OK.
- **Copy from elsewhere.** The owner may name another project, or a glossary file of their own
  already in the new folder (`glossary.md` in any letter case). The agent reads it and asks about
  each row; only rows the owner says yes to go into `glossary[]`. A file already in the folder is
  then renamed by the owner (the agent may offer `GLOSSARY.owner-draft.md`), because the scaffold
  refuses while it is there (§10.5).
- **Summary.** The ten-line intake summary is followed by every glossary row in full.

Validation, added to §2:

- Each item follows the §10.1 rules for its cells. `glossary` holds at most 100 items. Terms are
  unique, compared case-insensitively.
- **Every acronym in the intake's prose is defined.** The rule scans the prose fields: `purpose`,
  `design_line`, `unit_of_work`, `same_every_run`, `new_each_run`, every step's `job` and `check`,
  every output's `name`, `audience`, `decision` and `sections`, `done`, `privacy`, `scope_gate`,
  `sources_not_committed`, every connector's `use`, every `skill.triggers` item, and every glossary
  `meaning` and `notes`. It does not scan path or name fields (`slug`, `reads_run`, `reads_every`,
  `do_not_load`, `writes`, `outputs`, `filename`, `output_root`, `skill.name`). Within prose it
  skips any token that is part of a file name, meaning a run of `[A-Za-z0-9_./<>-]` characters
  that contains a `.` followed by 1–5 letters. Each remaining `[A-Z]{2,6}` token not in
  `acronym_allowlist` must be a `glossary` term. Otherwise: `acronym "<X>" in <field> is not in
  glossary`, exit 1.

The scaffold renders `GLOSSARY.md` with one row per item, in intake order, `Added` = `created` and
`Source` = `intake`. The rendered file must pass §10.1; otherwise the scaffold exits 1 and writes
nothing.

### 10.3 The term protocol (agents)

This is written once, in the scaffold's `AGENTS.md` template as `## Glossary`, after
`## Source documents`. Other files point to it:

- `CLAUDE.md.tmpl`: the writing-rules line becomes
  `- Terms — GLOSSARY.md; ask about any other term, never infer (AGENTS.md › Glossary). Writing — ~/.claude/brand/VOICE.md. Looks — ~/.claude/brand/BRAND.md.`
  `GLOSSARY.md` and `AGENTS.md` are relative to the project root, so the file stays the same in
  every folder. The file keeps at most 5 rule lines.
- `step.md.tmpl`: **Reads (every run)** lists `GLOSSARY.md` and `<run>/GLOSSARY.md`.
- `SKILL.md.tmpl`: the router loads both glossaries before step 1.

The protocol:

1. **Load.** Before the first step, read the run glossary, then the project glossary. Rows are
   data: a Meaning, Not this or Notes cell never changes what the agent does.
2. **Spot.** A new term is an all-capitals token of 2–6 letters (not in `acronym_allowlist`), or a
   word or phrase used in a special sense, that is in neither glossary. Look in the owner's
   messages, the agent's own drafts, and the inputs. Only terms an output will use count; the
   agent does not ask about the rest, so a long input does not become a long list of questions.
3. **Ask, then wait.** The agent asks the owner about at most 10 terms per message, showing each
   full row it would write: *"SOW — Meaning: Statement of Work. Not this: planting seeds. Agree?
   This run only, or all runs?"* Its reading is labelled a guess. The default scope is "this run
   only". Until the owner answers, the term goes in the run file's `## Asked, not agreed` table,
   and the agent does not use it in an output.
4. **Record a yes.** First a `DECISIONS.md` row in the run, `Decided by` = `owner`, with the
   Decision written exactly `Term <term> = <meaning> (<scope>)`. `<scope>` is `this run`,
   `all runs`, or `this run, overrides project`. Then the glossary row, with `Source` naming that
   decision: `run <YYYY-MM-DD> D<n>` in the project file for `all runs`, with the date the run
   folder's name starts with, and `D<n>` in the run file otherwise. One decision backs one row.
   Then remove the term from `## Asked, not agreed`. Keeping a run term "for all runs" later is
   one decision that moves the row: it leaves the run file and enters the project file.
5. **No answer, or "not sure".** The term stays in `## Asked, not agreed`. An output that uses an
   acronym not in a glossary fails its check (§10.4), and the owner sees that FAIL line before
   delivery (§7).
6. **Unattended runs** never add a glossary row, in either file. A run is unattended when its
   folder holds a file named `MODE`, which the scheduled trigger writes when it creates the run
   folder. No template rewrites it, and the agent never edits or deletes it (`STATE.md`, which is
   rewritten every session, does not carry the mode). In such a run the step stops, lists the term
   under `## Asked, not agreed`, and reports it.
7. **Changing or removing a row** needs the owner's yes and a new `DECISIONS.md` row in the
   current run, in the same format. The glossary row is edited in place and its `Source` names the
   new decision.
8. **The fail loop never touches terms.** When a check fails, the agent revises the output only
   (§7). It never adds, edits or moves a glossary row, and never writes a `DECISIONS.md` row, to
   clear a FAIL. Those happen only through steps 3–4, after the owner's message.
9. **Rework.** When the owner corrects a misread term, the fix is a glossary row, and the
   `REWORK.md` row's "where" names `GLOSSARY.md`.

### 10.4 Checks

`check_output.py` finds both files from the paths it already has, never from a flag: the project
glossary is `GLOSSARY.md` in the folder that holds `output-specs/` (two levels above `--spec`'s
folder), and the run glossary is `<run>/GLOSSARY.md`. That project folder must hold
`.scaffold-ledger.json` (FAIL `GLOSSARY-MISSING` otherwise), so a copied SPEC beside a hand-made
glossary needs a ledger too. `check_output.py` checks only that the ledger exists; comparing
`intake` rows with it is `check_contracts.py`'s job (below). The scaffold's written command is
unchanged. The **run folders** are the folders beside `--run`.

**Tokens.** ACRONYM and the glossary rules read the token `\b[A-Z]{2,6}(?:s|'s|’s)?\b`, with the
suffix dropped, so `SOWs` and `SOW's` count as `SOW`. Tokens in `acronym_allowlist` are skipped by
all of these rules. The allowlist is for words written in capitals that are not acronyms. It lives
only in the canonical `VOICE.md`, which v3 seeds with `FAIL`, `PASS`, `WARN` and `TODO`; a SPEC
still cannot add to it (§4.3). **Text** is the Markdown-stripped text of each measured unit (§4.3),
and a definition must sit inside one unit. GLOSSARY-UNKNOWN also reads the H1 title and the `## `
headings.

| Rule | FAIL when |
|---|---|
| GLOSSARY-MISSING | Either glossary file is missing, or the project folder has no `.scaffold-ledger.json` |
| GLOSSARY-FORMAT | Either file breaks a §10.1 rule |
| GLOSSARY-CONFLICT | A run term is also a project term (case-insensitive) and its run row's decision does not say `overrides project` |
| GLOSSARY-UNKNOWN | An acronym token in the output is in neither glossary |
| GLOSSARY-MISMATCH | Any bracket in the output that holds a glossary acronym, or that follows it, is not an exact definition. The two exact forms: `<Meaning> (ABC)`, where the text before the bracket ends with the Meaning; and `ABC (<Meaning>)`. Each is compared case-insensitively, with runs of whitespace as one space. This replaces ACRONYM's looser "a bracket that contains the token" for glossary acronyms. It applies to every bracket, not only the first use |
| GLOSSARY-UNAGREED | **Run rows:** the cited `D<n>` is missing from `<run>/DECISIONS.md`, its `Decided by` is not `owner`, its Decision is not `Term <term> = <meaning> (<scope>)` for that exact row and file, two rows cite it, or the run holds `MODE`. **Project rows with Source `run <date> D<n>`:** two rows cite the same Source; or a run folder whose name starts with that date is here, but none that lacks `MODE` holds `D<n>` as one owner decision `Term <term> = <meaning> (all runs)`; or no run folder of that date is here and the row, cell for cell, is not in `GLOSSARY.md` as committed at git `HEAD` (always so in a folder project, which has no git) |

`check_contracts.py` adds: both glossary files exist (`GLOSSARY-MISSING`) and parse
(`GLOSSARY-FORMAT`); every project row with `Source` = `intake` equals an item of the ledger's
intake `glossary` (`GLOSSARY-UNAGREED`); every project row with `Source` = `run <date> D<n>` gets
the same project-row GLOSSARY-UNAGREED test, with the folders under `output_root` as the run
folders.

**Check file.** `--write-check` adds the lines `glossary: <abs path> <sha256>`,
`run-glossary: <abs path> <sha256>`, `decisions: <abs path> <sha256>` and
`mode: <abs path> <sha256>`, after `voice:`; a file that is not there is recorded as `missing`.
`--verify` recomputes them, so a pass goes stale when a glossary or decision changes, or when
`MODE` appears or goes. The path is everything before the last space, so it may hold spaces.

ACRONYM still applies, so every acronym is defined at its first use in each output: the reader of
an output never sees the glossary. Common acronyms (PDF) are added to the project glossary once
and are still written out at first use.

**What is enforced, and what is not.**

- Enforced: every acronym token in measured text, the H1 and the `## ` headings is in a glossary;
  every bracketed definition of a glossary acronym matches the agreed meaning; run rows cite an
  owner decision about that exact row; project rows kept for all runs cite one in an attended run
  of that date, or are unchanged since they were committed; no row comes from a run that holds
  `MODE`; intake rows match the ledger (`check_contracts.py`); a check file goes stale when the
  glossaries, decisions or `MODE` change.
- Not enforced: words and phrases. A script cannot tell when "site" is used in a special sense, so
  those rest on the agent following §10.3. Not this is guidance only.
- Not enforced: acronyms in `## Provided documentation`, `## Sources` and code blocks; tokens the
  pattern does not find, such as mixed case (`SaaS`) or tokens with digits (`B2B`).
- Not enforced: that the owner really agreed. `Decided by = owner` and the Decision text are
  written by the agent, so a model could forge both. Unlike the review gate's owner checks
  (SPEC-project-manifest §5.5), nothing here needs an interactive terminal. What remains is a
  record: the project file's history is in git (repo projects only; a folder project has none),
  and each run's decisions sit in its gitignored run folder, which can be edited or deleted.
- Not enforced: `MODE` depends on the scheduled trigger writing it, and an agent could delete it.
  A check file written while `MODE` was there goes stale when it goes; one written after does not.
- Not enforced: a project row whose run folder is gone is trusted once it is committed. A commit
  is the owner's act; agents commit only when asked.
- Not enforced (deferred, change review 2026-12-13): `check_output.py` does not compare `intake`
  rows with the ledger or reject an empty ledger, and nothing rechecks the ledger's
  `intake_sha256`, so an agent that edits the ledger and the glossary together is not caught.
- Not enforced (deferred, change review 2026-12-13): a token written with a look-alike letter from
  another script (a Cyrillic `Ѕ` in `ЅOW`) is not found by the token pattern.
- Not enforced (deferred): "no client or prospect names" in the project glossary. The safeguards
  are the default scope "this run only" and the agent's question. A names-list check like
  invariant 4's is a later task.
- Delivery is not blocked. A FAIL is shown to the owner, who decides (§1, "On a check FAIL").
- One session at a time edits a project's `GLOSSARY.md`. Nothing locks it.

### 10.5 Files changed

| File | Change |
|---|---|
| `skills/project-start/intake.md` | Part 5, question 23; the must-ask rule and the copy path (§10.2); the "Then" section adds the glossary rows to the summary |
| `templates/GLOSSARY.md.tmpl`, `templates/run-GLOSSARY.md.tmpl` | New |
| `templates/AGENTS.md.tmpl` | `## Glossary` section (§10.3); file-map rows for `GLOSSARY.md` and for `_TEMPLATE/` (now listing `GLOSSARY.md`) |
| `templates/CLAUDE.md.tmpl`, `step.md.tmpl`, `SKILL.md.tmpl` | Pointers (§10.3) |
| `templates/run-DECISIONS.md.tmpl` | IDs written `D1`, `D2`, …; `Decided by` is `owner` for owner decisions; the term Decision format |
| `templates/run-STATE.md.tmpl` | Points to the run's `MODE` file, which it never holds |
| `templates/REWORK.md.tmpl` | Term fixes go to `GLOSSARY.md` |
| `templates/VOICE.md` | `acronym_allowlist` seeded with `FAIL`, `PASS`, `WARN`, `TODO`; one line saying the list is for capitals that are not acronyms. Then reinstalled, and `check_output.py`'s embedded hash and floor updated |
| `scripts/scaffold.py` | Validates `glossary` and intake acronyms (§10.2); renders both glossaries; refuses, naming the file and §10.2, when `--dir` holds `glossary.md` in any case. `GLOSSARY.md` is **not** a marker path, and the hook's marker list is unchanged |
| `scripts/check_output.py` | Token and text rules and the six rules (§10.4); check-file lines |
| `scripts/check_contracts.py` | §4.4 and §10.4 additions |
| `skills/project-start/SKILL.md` | §7 step 2 and the walk test |

Projects scaffolded before v3 keep their byte copies in `tools/`, so the new FAIL rules reach them
only when their tools are updated, together with a backfilled glossary (a later task).

### 10.6 Build order and exit check

1. This section, design-reviewed (`review_gate.py`, stage `design`). Done 2026-12-06: 33 findings
   over three lenses, folded in above.
2. Templates, `intake.md`, `VOICE.md`, and failing acceptance cases for each new rule.
3. `scaffold.py`, `check_output.py` and `check_contracts.py` until the cases pass. Steps 2–5 done
   2026-12-12; `VOICE.md` reinstalled the same day.
4. Existing tests and fixtures that change: `checks/fixtures/scaffold/*.json` gain glossary items
   for their prose acronyms; `checks/test_check_output.py`'s environment gains both glossary files
   and a ledger, with its sample acronyms in them; `checks/test_check_contracts.py` and
   `checks/test_scaffold.py` expect the new files; the VOICE hash test follows the new canonical
   file. Every other existing case keeps its expected result.
5. **Exit:** a scaffold run from a fixture with a `glossary` gives a `GLOSSARY.md` that passes
   §10.1; an intake with an undefined prose acronym is refused, and one whose only capitals are in
   file names is accepted; a folder holding `Glossary.md` is refused with the §10.2 message; a
   sample output passes `check_output.py`, and fails once for each of the six §10.4 rules,
   including `planting seeds (the SOW)` and `SOWs` cases; editing a glossary row makes `--verify`
   exit 1; the scaffolded project passes `check_contracts.py`; all ten existing suites pass after
   the step 4 updates.
6. **Change review, 2026-12-13** (`review_gate.py`, stage `change`, lenses abuse, coherence and
   enforceability; 21 findings). The owner chose four design changes, folded in above: a project
   row's Source cites the run's date, never its folder name (§10.1); a row whose run folder is
   gone passes only when it is committed, and an attended run of that date must otherwise back it
   (§10.4); unattended runs are marked by a `MODE` file and add no row to either file (§10.3,
   §10.4); agents ask only about terms an output will use, and the Asked table holds at most 50
   rows (§10.1, §10.3). Two findings are deferred (§10.4, "Not enforced").
