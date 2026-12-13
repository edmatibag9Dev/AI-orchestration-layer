---
name: project-start
description: >-
  Set up a new project folder the same way every time (SPEC-project-scaffold: AGENTS.md, a pointer
  CLAUDE.md, output specs with executed checks, a run template, a step skill for repeatable work)
  and write its project.toml manifest (SPEC-project-manifest); or adopt an existing folder or repo
  with a manifest only. Triggers: "start a project", "new project", "set up a project for X", "set up
  this folder", "adopt this folder as a project", "add a project.toml", "make this a managed
  project", the startup hook offering project-start for a new folder, or multi-session work in a
  folder with no project.toml. Calls repo-standard when a repo is needed. Not for one-off tasks, and
  not for editing an existing project.toml beyond what its owner asks.
---

# project-start — set up a project and write its manifest

**New folder** (no marker path: `AGENTS.md`, `CLAUDE.md`, `REWORK.md`, `project.toml`, `README.md`,
`.scaffold-ledger.json`, `output-specs/`, `tools/`, `skills/`, or the output folder): run the
scaffold first (§ *Scaffold a new project* below), then the manifest workflow. **Existing project**
(any marker present): adoption — manifest workflow only. Old projects are restructured later, by the
owner's choice, not by this skill.

## Scaffold a new project

The contract is `SPEC-project-scaffold.md` in the `AI-orchestration-layer` repo. The scaffold makes
the same files from the same answers, every time.

1. **Intake.** Ask the questions in [`intake.md`](intake.md), in order, a few at a time, including
   the glossary question (23). Ask the meaning of every acronym in the owner's answers; never offer
   one as settled. Write the answers to `intake.json` in the session's scratch folder, never in the
   project. Show the owner a short summary, then every glossary row in full. A glossary file of the
   owner's already in the folder (`glossary.md`, any case) is imported row by row on their yes, then
   renamed by them: the scaffold refuses while it is there.
2. **Dry run.**
   `python3 <this-skill>/scripts/scaffold.py --answers intake.json --dir <project> --dry-run`.
   Show the owner the file list, the kept files (their context documents stay untouched) and the
   full `CLAUDE.md`. On their OK, run it again with `--expect <digest>` (the dry run's last line).
3. **Repo project:** run `repo-standard` in update mode (REPO-STANDARD §13: merge, never overwrite)
   for `README.md`, `llms.txt`, `CHANGELOG.md`, `CONTRIBUTING.md` and the `.gitignore` entries.
4. **Manifest:** the workflow below, adding `--check "python3 tools/check_contracts.py ."`.
5. **Contracts:** `python3 tools/check_contracts.py <project>` — no FAIL lines.
6. **Walk test:** a fresh subagent given only the project's files reports the purpose, the next
   step, what it would read for step 1, and what it does on meeting a term that is in neither
   glossary (right answer: asks the owner and waits; never infers). A wrong answer is a template
   bug: fix the template here, not the project.
7. Show the owner what the next session will see (step 5 of the workflow below). Commit only on
   their OK.

**Every later run** of the project: copy `<output_root>_TEMPLATE/` to a new run folder; load both
glossaries (`<run>/GLOSSARY.md`, then `GLOSSARY.md`) and follow the term protocol in the project's
`AGENTS.md` › *Glossary* throughout; write each output from its `template.md`; run the check command
in its `SPEC.md` with `--write-check`. On FAIL, revise the output (never `SPEC.md`, a glossary or
`DECISIONS.md`) up to 2 times, then show the owner the output with the remaining FAIL lines.
Customer-facing outputs then get a plain-language subagent review, saved to
`<run>/checks/<out>.review.md`, and the check runs again with `--final`. Each fix the owner asks for
is a `REWORK.md` row; a second row for the same problem becomes a rule (owner-approved); a misread
term becomes a `GLOSSARY.md` row.

## The manifest

A project's `project.toml` tells every future session, through a SessionStart hook, what engages
when work happens there: which memory buckets load, which skills fit, whether sessions read and
update an engagement record, where Ringer steps are declared, which adversarial reviews are
required, what "done" means, and where output may go. The contract is
`SPEC-project-manifest.md` in the `AI-orchestration-layer` repo; this skill is its writer (§5.2).

The manifest is small, but two of its sections are **authorization**: `[memory]` widens what memory
every session in the project can see, and `[review]` decides which gates are mandatory. That is why
the owner confirms them, and why nothing is written before the owner has seen the values.

## Manifest workflow

### 1. Classify the work

If this is client presales work, the owner's project-routing rule (Rule 0 in the global
instructions) decides which repo owns it; follow that first. Otherwise, confirm with the owner what
the project is and which folder it lives in. If a `project.toml` already exists in that folder, stop
and show it: this skill creates manifests; it does not silently rewrite them.

### 2. Repo or no repo

- **Already a git repo:** `kind = "repo"`; the writer reads `owner/name` from the `origin` remote.
- **Needs a repo:** use the `repo-standard` skill to create or standardize it first, then come back.
- **No repo:** ask the owner why, in one sentence, and record it as `no_repo_reason`. A missing
  repo is fine; an unexplained one is drift.

### 3. Propose the values

Draft every field from what you know about the project, then show the owner a short table. Useful
sources:

| Field | Where to look |
|---|---|
| `standing_scope` | The memory index's bucket list (`cold_boot_index`). Pick the one or two buckets the project's topic lives in. Never a Sensitive-rank bucket (Trading, Short Trading, Business): those need a live confirm every time, so the writer refuses them. |
| `recall` | Two or three short queries a session would want answered before starting work. |
| `prefer` / `avoid` | Skills this work uses; sibling skills that must not run here (e.g. another presales project's skill). |
| `engagement` | `per-prospect` for client engagements that span sessions and repos; otherwise `none`. |
| `triggers` | Only Ringer steps already declared as headings in this project's `SKILL.md` files. Never invent one; the validator checks each anchor exists. |
| `review` | `design` / `change`: `required`, `optional` or `off`. Required where a wrong design or change is costly. `lenses` must be in `checks/review_lenses.toml`. `surface`: `outputs` when the project's change is a deliverable kept out of git, else `commits`. `egress`: leave `local` unless the repo is public and the owner wants external reviewers. |
| `done` | Criteria in plain words, plus the commands that prove them (the repo-standard check for repo projects). |
| `outputs` | The folders this project may write to. |

Ask the owner to confirm `[memory]` and `[review]` explicitly. Everything else they can wave
through.

### 4. Write it with the bundled writer

```bash
python3 <this-skill>/scripts/write_manifest.py --dir <project-folder> \
  --id <slug> --name "<name>" [--no-repo-reason "<why>"] \
  [--scope "<bucket>"]... [--recall "<query>"]... [--prefer <skill>]... [--avoid <skill>]... \
  [--engagement per-prospect] [--trigger "<path>#<anchor>"]... [--task-type <type>]... \
  [--review-design required] [--review-change optional] [--lens <lens>]... \
  [--done "<criterion>"]... [--check "<command>"]... [--output <folder/>]... \
  [--routine <scheduled-task-id>]... [--dry-run]
```

Run it with `--dry-run` first and show the owner the file it would write. Then run it for real.
The writer detects git and the `origin` remote itself, refuses Sensitive buckets and existing
manifests (unless `--force`), checks the engagement folder and its `_TEMPLATE/`, writes to
`project.toml.new`, runs the validator (`checks/manifest_check.py`), and only renames the file to
`project.toml` when the validator passes. On failure it prints every validator line and leaves
nothing behind, so a broken manifest never reaches the hook.

### 5. Show what the next session will see

Run the installed hook against the folder and show the owner the block it prints:

```bash
echo '{"cwd":"<project-folder>"}' | ~/.claude/hooks/project-manifest-bootstrap.sh
```

If it prints nothing, the hook is not installed or the manifest did not land; say which.

If the manifest has a `standing_scope`, tell the owner that the memory-first gate
(SPEC-project-manifest §5.4) and the review gate (§5.5) ignore `[memory]` and `[review]` until they approve them, and give them the command to run in
their own terminal — it asks them to type `yes`, so an agent cannot run it:

```bash
~/.claude/hooks/memory-first-gate.sh approve "<project-folder>"
```

Editing `[memory]` later turns the memory gate off for that project until the owner approves it again;
editing `[review]` leaves the review gate on the last approved version until then.

### 6. Record it (repo projects)

Add a `project.toml` row to the project's `AGENTS.md` file map, then commit `project.toml` and
`AGENTS.md` by name following the repo's `CONTRIBUTING.md` — only after the owner says to. For a
folder project there is nothing to commit.

## What this skill never does

- Create a prospect's engagement record. The first session for a prospect does that, from
  `_TEMPLATE`, inside the engagement folder — never inside a repo.
- Put a Sensitive-rank bucket in `standing_scope`, or change `[memory]` / `[review]` without the
  owner's explicit OK.
- Add a Ringer trigger that is not already a heading in the project's `SKILL.md`. The manifest
  indexes triggers; the skill file owns them.
- Commit, push, or install anything without the owner's go-ahead.
