# SPEC-project-scaffold.md — the same project setup, every time

*Owner: repo owner · Drafted: 2026-12-05 · Status: DESIGN v2 (design review 2026-12-05 folded in)*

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
| `AGENTS.md` | The repo-standard 7 sections, then 3 sections from the owner's demo-prep project after section 7: Scope gate, Staging, Source documents | REPO-STANDARD §3 puts repo-specific sections after section 7. The 3 sections live only in the scaffold's template; the repo-standard template is not changed (REPO-STANDARD §0 owns that structure). |
| Repeatable projects | Always get a skill folder: router `SKILL.md`, one `steps/NN-<slug>.md` per step with a Contract box, a check stub per step | The demo-prep router-plus-contracts split is what made its runs consistent. |
| Output controls | Per output: `SPEC.md`, `template.md`, and a pointer to an approved example kept out of git. Plus `check_output.py` and `REWORK.md`. | Fixed shape, measured limits, and repeat fixes become rules. |
| Writing rules | `VOICE.md` beside the brand guide: the limits in §5 plus four format rules | The global style rules have no numbers, and the brand guide covers visuals only. |
| Word files | `render_docx.py`: bullets in table cells, a page break before each level-2 heading except the first, brand fonts | The owner's existing converter does none of these. |
| On a check FAIL | The agent revises the output (never the spec) up to 2 times, then shows the output with the remaining FAIL lines | Bounded effort; the owner always sees what is still wrong. |
| Plain-language review | A subagent review for customer-facing outputs only | A script cannot judge "too technical" or "answer first". Internal outputs are not checked for these two rules. |
| Startup hook | No folder attached: list new folders (§6) and offer setup. Folder attached with no manifest: offer setup if new, else one note unless the owner deferred it. | Owner's rule. Older folders are restructured later. |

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
  "sources_not_committed": "Source files stay in each run's inputs/ folder, which is gitignored."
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
  most 20 items.

The scaffold never reads the clock or the machine: same intake and same templates give
byte-identical files.

## 3. Outputs — the files the scaffold writes

### 3.1 Both tiers

| Path | From | Notes |
|---|---|---|
| `AGENTS.md` | `templates/AGENTS.md.tmpl` | Repo-standard first line and stamp; the 7 required sections, with a `project.toml` row in the file map; then `## Scope gate`, `## Staging`, `## Source documents`. |
| `CLAUDE.md` | `templates/CLAUDE.md.tmpl` | As §1. At most 40 lines. |
| `REWORK.md` | `templates/REWORK.md.tmpl` | Table: date, output, problem, rule added, where. Rows hold no client or prospect names. |
| `.gitignore` | `templates/gitignore.tmpl` | `<output_root>*`, `!<output_root>_TEMPLATE/`, `.scaffold-tmp-*/`. For a repo, repo-standard merges its required entries in later (REPO-STANDARD §13). |
| `output-specs/<out>/SPEC.md` | `templates/output-SPEC.md.tmpl` | Prose, the exact check command for this output (§4.3), and one fenced `toml` block. Values are written with a JSON string encoder, which is valid TOML. |
| `output-specs/<out>/template.md` | `templates/output-template.md.tmpl` | `# <name>`; one `## ` per section holding `None yet — fill this section.`; for customer-facing outputs `## Open Questions`; then `## Provided documentation` and `## Sources`, each holding `None`. |
| `output-specs/<out>/example.md` | `templates/output-example.md.tmpl` | A pointer: the approved example lives at `<output_root>_approved/<out>.md`, which is gitignored. This file never holds real output. |
| `<output_root>_TEMPLATE/STATE.md`, `DECISIONS.md`, `INDEX.md`, `SOURCES.md`, `inputs/.keep`, `checks/.keep` | `templates/run-*.tmpl` | The blank run folder. `SOURCES.md` is the sources log: every outside source used, one row each. |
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
`--docx`); `spec: …`; `voice: …` (only when the file exists); `args: <JSON list>`; then the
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
| ACRONYM | A 2–6 letter all-capitals token whose first use has no definition beside it — `Full Name (ABC)` or `ABC (Full Name)` — and is not in `acronym_allowlist` (empty by default) |
| BANNED | A word or phrase from `banned` appears (case-insensitive, whole word) |
| CELL-BULLETS | A table cell has 2+ sentences, 2+ `;`-separated items, or more than `max_cell_words` words, and is not written as `<br>`-separated `- ` items; or one cell item is over `max_cell_words` |
| HEADING-LENGTH | A heading over 12 words |
| SOURCES | The body has a URL or an `[n]` citation, or `SOURCES.md` has rows, and `## Sources` says `None`; or a Sources entry has no URL; or an `[n]` has no matching entry; or a body URL or a `SOURCES.md` URL is not listed |
| PROVIDED-DOCS | `<run>/inputs/` holds files (not hidden, not `.keep`) and `## Provided documentation` says `None` or omits a file name |
| FILENAME | The `--output` file's name without its extension does not match the `filename` pattern without its extension; or, when `format = "docx"`, the `--docx` file's name does not match the full pattern |
| PAGE-BREAK | With `--docx`: a Heading 2 other than the first lacks "page break before" |
| PLACEHOLDER | `{{` or `None yet — fill this section.` remains |
| LINK | WARN: a link's text looks like a domain that differs from the link's host, or its scheme is not `https`, `http` or `mailto` |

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

- `AGENTS.md`: the repo-standard first line, the 7 repo-standard sections, then the 3 extra
  sections after them; a file-map row for `project.toml`.
- `CLAUDE.md`: at most 40 lines; names `AGENTS.md`; no `@` followed by a path character anywhere
  outside code spans and fences; has `## Connectors`.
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
acronym_allowlist = []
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
2. Intake: ask `intake.md`'s questions; write `intake.json`; show the owner a short summary.
3. `scaffold.py --dry-run`; show the owner the file list, the kept files, and the full `CLAUDE.md`.
   On the owner's OK, run it with `--expect <digest>`.
4. Repo project → `repo-standard` in update mode (REPO-STANDARD §13: merge, never overwrite) to add
   `README.md`, `llms.txt`, `CHANGELOG.md`, `CONTRIBUTING.md` and the required `.gitignore` entries.
5. `write_manifest.py` (unchanged), adding `python3 tools/check_contracts.py .` to `--check`.
6. `check_contracts.py .` — no FAIL. It also catches an `AGENTS.md` that step 4 changed.
7. Walk test: a fresh subagent given only the project's files reports purpose, next step, and what
   it would read for step 1. A wrong answer is a template bug; fix the template, not the project.
8. Show the owner what the next session will see (existing step), and commit only on the owner's OK.

Every later run of the project's own skill: copy `_TEMPLATE/` to a new run folder; fill
`template.md`; run the output's check command with `--write-check`; on FAIL revise the output (never
`SPEC.md`) up to 2 times, then show the owner the output with any remaining FAIL lines. Customer-facing
outputs then get the plain-language subagent review, saved to `<run>/checks/<out>.review.md`, and
the check runs again with `--final` before delivery. Each fix the owner asks for is a `REWORK.md` row;
a second row for the same problem means a rule in the output's `SPEC.md` (owner-approved), in the
canonical `VOICE.md`, or in the check.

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
