# VOICE.md — how every output reads

Canonical copy: `skills/project-start/templates/VOICE.md` in the AI-orchestration-layer repo.
Installed copy: `~/.claude/brand/VOICE.md`, beside `BRAND.md`. `BRAND.md` covers how outputs look.
This file covers how they read. `tools/check_output.py` reads the `toml` block below. A project's
output `SPEC.md` may tighten these limits, never loosen them. New rules from any project's
`REWORK.md` go into the canonical copy only, then it is reinstalled.

## Writing rules

1. **Answer first.** The conclusion or answer is the first sentence of the output and of each section.
2. **Short sentences.** One idea each. Average 18 words or fewer. None over 30.
3. **Short paragraphs.** Three sentences at most.
4. **Plain words.** Reading level at grade 9 or below. Use the word a reader would use.
5. **Define every acronym** at first use, with no exceptions: `Field Service Management (FSM)`.
   Use the agreed meaning: the run's `GLOSSARY.md` first, then the project's. `acronym_allowlist` below is only for words
   written in capitals that are not acronyms, such as FAIL; it never holds an acronym.
6. **No filler or jargon.** The banned list below fails the check.
7. **Summary** of 100 words or fewer when the output has one.
8. **Label guesses.** Internal outputs say "Assumption: …". Customer-facing outputs use
   `## Open Questions`.

## Format rules

1. **Bullets in table cells.** A cell with several points, explanations or examples lists them as
   bullets. In Markdown write `- point one<br>- point two`. Never wrap a long sentence in a cell.
2. **Page break per section.** Each level-2 heading (`##`) starts a new page, except the first. The
   title and summary stay on page 1. Applies to Word and PDF.
3. **Provided documentation.** Every output ends with `## Provided documentation`: file name, date
   or version, and what it was used for. It says `None` when no documents were supplied.
4. **Sources.** Then `## Sources`: title, publisher, date and link for each outside source. Citations
   in the text use `[n]`, matching the entry number. It says `None` when no outside source was used.
5. **Open Questions.** Customer-facing outputs put unresolved items in `## Open Questions`, just
   before Provided documentation. Internal outputs label guesses "Assumption: …" instead.

## Limits the check reads

```toml
max_avg_sentence_words = 18
max_sentence_words = 30
max_paragraph_sentences = 3
max_grade = 9
max_summary_words = 100
max_cell_words = 25
acronym_allowlist = ["FAIL", "PASS", "WARN", "TODO"]
banned = [
  "leverage", "utilize", "robust", "seamless", "synergy", "cutting-edge", "game-changer",
  "delve", "in order to", "it is worth noting", "best-in-class", "going forward",
  "at the end of the day", "holistic", "paradigm", "great question", "happy to",
]
```
