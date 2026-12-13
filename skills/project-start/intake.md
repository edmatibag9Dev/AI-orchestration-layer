# Intake — the fixed questions for a new project

Ask these in order, two or three at a time. Use the owner's words. Write the answers to
`intake.json` in the session's scratch folder, never inside the project. The scaffold reads only
that file, so the same answers always give the same project.

Do not invent an answer. If the owner skips a question, ask once more; if still blank, use the
default shown and say so in the summary.

## Part 1 — the project

| # | Question | JSON field | Default |
|---|---|---|---|
| 1 | What is the project called? | `name`, `slug` (kebab-case of the name) | — |
| 2 | In two or three sentences: what does it produce, and for whom? | `purpose` | — |
| 3 | The whole flow in one line? | `design_line` | — |
| 4 | Will it be a git repo, or a plain folder? | `kind` (`repo` or `folder`) | `repo` |
| 5 | Is the work done once, or repeated (one run per prospect, week, report…)? | `tier` (`one-off` or `repeatable`) | — |

## Part 2 — one run (repeatable only)

| # | Question | JSON field |
|---|---|---|
| 6 | What is one unit of work? | `unit_of_work` |
| 7 | List the steps of one run, start to finish. For each: its job, what it reads, what it writes, and how you know it is done. | `steps[]` (`slug`, `job`, `reads_run`, `reads_every`, `do_not_load`, `writes`, `check`) |
| 8 | What stays the same every run? What is new each run? | `same_every_run`, `new_each_run` |
| 9 | What phrases should start the run? | `skill.name`, `skill.triggers[]` |
| 10 | Where do run folders go? | `output_root` (default `deliverables/`) |

## Part 3 — outputs (ask for each output)

| # | Question | JSON field |
|---|---|---|
| 11 | What is the output called, and what format: Markdown, Word or HTML? | `outputs[].name`, `slug`, `format` |
| 12 | Who reads it, and what decision do they make from it? | `audience`, `decision` |
| 13 | Does it go to a customer or anyone outside your team? | `customer_facing` |
| 14 | Which sections, in order? | `sections[]` (first one is the summary unless the owner says otherwise) |
| 15 | How long at most, in total and for any section? | `max_words_total`, `section_max_words` |
| 16 | File-name pattern? | `filename` (`{date}` = YYYY-MM-DD, `{n}` = a number) |
| 17 | Do you have an example you like? | Note it; it becomes `example.md` after the first approved run. |

## Part 4 — rules

| # | Question | JSON field |
|---|---|---|
| 18 | Which connectors does it use, and for what? | `connectors[]` (`name`, `use`) |
| 19 | What does "done" mean? | `done[]` |
| 20 | What must never be committed or shared? | `privacy[]` |
| 21 | Does it have sibling projects whose work it must not do? Name them and their outputs. | `scope_gate` (empty if none) |
| 22 | Where do source documents live, and are they kept out of git? | `sources_not_committed` |

## Part 5 — terms

| # | Question | JSON field | Default |
|---|---|---|---|
| 23 | Which acronyms and terms will this project use? For each: what does it mean, and what must it never be read as? | `glossary[]` (`term`, `meaning`, `not_this[]`, `notes`) | `[]` |

- **Ask about every acronym** in the owner's earlier answers that is not in `acronym_allowlist`
  (`templates/VOICE.md`, installed as `~/.claude/brand/VOICE.md`). Never offer a meaning as settled: label your reading a guess and
  ask. If the owner does not want to define one, reword that earlier answer without it, with
  their OK. The scaffold refuses an intake whose prose holds an acronym that is not a glossary term.
- **One item per term.** `term`: an acronym of 2–6 capitals, or a word or phrase. `meaning`: for an
  acronym, its expansion exactly as an output must write it (`Statement of Work`), with no brackets;
  explanations go in `notes`. `not_this`: up to 5 short readings it must never have. Terms are
  unique, ignoring case. At most 100 items.
- **Copy from elsewhere.** The owner may name another project's glossary, or a glossary file of
  their own already in the new folder (`glossary.md` in any letter case). Read it and ask about each
  row; only rows the owner says yes to go into `glossary[]`. Ask the owner to rename a file already
  in the folder (offer `GLOSSARY.owner-draft.md`): the scaffold refuses while it is there.
- No client or prospect names: the project glossary is committed. A meaning tied to one client is
  added later, in that run's own glossary.

`created` is today's date, written once by the agent. The scaffold never reads the clock.

## Then

Show the owner a ten-line summary of the answers, then every glossary row in full. On their OK, run
`scaffold.py --answers intake.json --dir <project> --dry-run`, show the file list, and run it for
real only after a second OK.
