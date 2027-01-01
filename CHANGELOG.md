# Changelog

All notable changes to AI Orchestration Layer are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/); dates are America/Los_Angeles.
Gitignored data/output files are never committed.

## [2027-01-01] — OpenRouter usage view: hold ended, built in Mission Control

### Changed
- **`BUILD-PLAN.md`** — the model-provider (OpenRouter) usage view leaves the "Held until the above is built"
  row, and the matching risk now says what shipped (credit left and spend per API key, in
  `Mission-Control-Dashboard`) and what is still open (no spend per model or per run).

## [2026-12-27] — morning-briefing rubric v5: R1 stops judging length

The briefing spec moved to v3.6: word caps per part, and partial sentences allowed. R1's two-sentence
limit could fail compliant pages, because each fragment can count as a sentence. Word counts are exactly
computable, so the briefing repo now measures them in code before publishing.

### Changed
- **`rubrics/morning-briefing.md`** — `morning-briefing v5`. R1 keeps its required-parts test (at most
  5 items; headline, summary, take, source link) and drops the sentence count.
- **`checks/rubric-regression.sh`** — also removes one lead item's "Why it matters" take and asserts
  that R1 fails; all three assertions must pass.
- **`README.md`** — the rubric row said v2; it now says v5.

### Verified
- Regression on the 2026-12-27 edition: R1, R4 and R10 all fire, `VERDICT: FAIL`, exit 0.
- That edition rewritten to the new word caps (scratch log): v5 `SCORE: 1.00  VERDICT: PASS`. v4 also
  scored it 1.00 in one run, so this change removes a risk; it does not fix an observed failure on the
  new format.

## [2026-12-13] — Scaffold v3: glossary change review

The optional change review (`review_gate.py`, stage `change`, lenses abuse, coherence and
enforceability) returned 21 findings on the uncommitted glossary build. The owner chose four design
changes; the rest are fixed inside the design or deferred.

### Changed
- A project glossary row kept for all runs cites `run <YYYY-MM-DD> D<n>`, the date its run folder's
  name starts with. The folder's name is never written into the committed file, because it may name
  a client (§10.1).
- GLOSSARY-UNAGREED checks every project row kept for all runs, not only rows from the run being
  checked. An attended run folder of that date must hold the owner's decision. When no run folder
  of that date is here, the row passes only if it is unchanged in `GLOSSARY.md` as committed at git
  `HEAD`; a folder project has no git, so it fails. The old WARN for a missing run folder is gone.
- An unattended run is marked by a `MODE` file the scheduled trigger writes, not by a `STATE.md`
  line that every session rewrites. It adds no row to either glossary. Check files carry a `mode:`
  hash line, so a pass goes stale when `MODE` appears or goes.
- Agents ask only about terms an output will use, in every run. `## Asked, not agreed` holds at most
  50 rows.
- The fail loop in `step.md.tmpl` and `AGENTS.md.tmpl` never touches a glossary or `DECISIONS.md`.
  The project glossary's preamble allows rows agreed at intake. `VOICE.md` item 5 points to the run
  glossary first; reinstalled, and the embedded hash follows it.
- `acronym_allowlist`: a shorter list in `VOICE.md` now tightens `check_output.py`, and
  `check_contracts.py` falls back to the same floor when `VOICE.md` cannot be read. The spec's §5
  block and §4.3 row show the seeded list.

### Fixed
- `check_output.py --verify` reads the hash as the last field, so a project path holding a space no
  longer reports every line as changed.

### Deferred
- `check_output.py` comparing `intake` rows with the ledger, and rechecking the ledger's intake hash.
- Catching acronyms written with a look-alike letter from another script.

Tests: `test_scaffold.py` 125 cases, `test_check_output.py` 146, `test_check_contracts.py` 55.

## [2026-12-12] — Scaffold v3: project glossary (build)

### Added
- `templates/GLOSSARY.md.tmpl` and `templates/run-GLOSSARY.md.tmpl`: the project glossary, one row
  per intake item, and the empty run-only glossary with its *Asked, not agreed* table (§10.1).
- `templates/AGENTS.md.tmpl`: a `## Glossary` section holding the ask-never-infer term protocol, and
  file-map rows for `GLOSSARY.md` and the run template's glossary (§10.3).
- `intake.md`: Part 5, question 23 (the glossary), the rule to ask about every acronym in the owner's
  answers, the copy path for an existing glossary file, and the glossary rows in the summary.
- `check_output.py` 1.1.0: the six rules GLOSSARY-MISSING, -FORMAT, -CONFLICT, -UNKNOWN, -MISMATCH and
  -UNAGREED (§10.4). Acronym tokens drop a plural or possessive suffix (`SOWs` counts as `SOW`).
  `--write-check` adds `glossary:`, `run-glossary:` and `decisions:` hash lines, so editing a row or a
  decision makes `--verify` exit 1.
- `check_contracts.py` 1.1.0: the `## Glossary` section and `GLOSSARY.md` row in `AGENTS.md`,
  `GLOSSARY.md` named in `CLAUDE.md`, both glossary files present and well formed, intake rows equal
  to the ledger's intake, and rows kept for all runs backed by that run's owner decision.
- `scaffold.py` 1.1.0: an optional `glossary` (up to 100 items) validated per §10.2; an intake whose
  prose holds an acronym that is not a glossary term is refused, naming the token and field;
  capitals inside file names are skipped. Renders both glossaries and refuses unless they pass
  §10.1. Refuses a folder holding `glossary.md` in any case, naming the file and §10.2.

### Changed
- `VOICE.md`: `acronym_allowlist` seeded with `FAIL`, `PASS`, `WARN` and `TODO`, and one line saying it
  is only for capitals that are not acronyms. Reinstalled to `~/.claude/brand/VOICE.md`;
  `check_output.py`'s embedded hash and floor follow it.
- `CLAUDE.md.tmpl`, `step.md.tmpl`, `SKILL.md.tmpl`, `run-DECISIONS.md.tmpl`, `run-STATE.md.tmpl`,
  `REWORK.md.tmpl`: pointers to the glossaries, `D1` decision IDs and the term Decision format, the
  `mode: unattended` line, and term fixes routed to `GLOSSARY.md`.
- `skills/project-start/SKILL.md`: intake covers the glossary; the walk test asks what the agent
  does on meeting an unknown term; later runs load both glossaries.
- Tests: `test_scaffold.py` 125 cases, `test_check_output.py` 130, `test_check_contracts.py` 48 (one
  keeps the shared glossary block identical in both tools). The repeatable fixture gains a glossary.
  All ten suites pass.

## [2026-12-06] — Scaffold spec v3: project glossary (design)

### Added
- `SPEC-project-scaffold.md` §10: a per-project `GLOSSARY.md` of agreed acronyms and terms, plus
  a run-only glossary in each run folder. The owner seeds it at intake (new question 23). During
  a run the agent asks about any new term and never infers it. A row is added only after the
  owner says yes, recorded as a `DECISIONS.md` row. Six `GLOSSARY-*` rules in `check_output.py`
  hold every output to the agreed acronyms, and check files hash the glossaries.
- §1 records the owner's choices: run-only and all-runs scope, FAIL for an acronym not in a
  glossary, no shared cross-project glossary, no backfill of existing projects yet.
- Design review (abuse, coherence, enforceability): 33 findings, 31 fixed in the spec, 2 deferred
  (a names-list check for client names in the committed glossary).

### Changed
- §2, §3.1, §4.3, §4.4, §7 and §8 point to §10. `GLOSSARY.md` is not a marker path. Design only:
  no templates or scripts change yet.

## [2026-12-06] — review_gate: self-fix rule judges the subject

### Fixed
- `checks/review_gate.py`: `check-report` rejected any report whose own prose said "committed the"
  or "patched the", even when it described someone else ("The author committed the key to git").
  A self-fix claim now needs the reviewer as the subject ("I committed", "we pushed", "I've
  patched", "I have also modified") or no subject at the start of a sentence or bullet
  ("Committed the fix.", "- Patched the typo."). The rule also now catches "we" and "I have"
  claims and a bare "Fixed the", which it used to miss.
- `checks/test_review_gate.py`: 11 new cases (67 in all); the old rule gets 6 of them wrong.
- `SPEC-project-manifest.md` §5.5 and `AGENTS.md` describe the rule and the new count.

## [2026-12-05] — render_docx: fenced code blocks

### Fixed
- `render_docx.py` 1.1.0: fenced code blocks were read as Markdown, so a `# comment` became a
  heading, `| a | b |` a table, and the lines ran together into one paragraph. A block now
  renders as one shaded IBM Plex Mono paragraph with its lines kept as written. It uses the same
  fence rule as `check_output.py`, so the page-break check still agrees. A `# ` line inside a
  block no longer counts as the title.
- `checks/test_render_docx.py`: 12 new cases (42 in all); the old converter fails 7 of them.
- `SPEC-project-scaffold.md` §4.2 describes code blocks.

## [2026-12-05] — check_output: wrong-type values stop cleanly

### Fixed
- `check_output.py` 1.0.1: a limit written as text (`max_grade = "nine"`), a true/false limit, a
  word list written as text, or a spec `toml` block that does not parse used to crash with a
  Python traceback. It now prints `FAIL SPEC` or `FAIL VOICE` naming the key and exits 2, as the
  spec already did for a missing `toml` block. Decimal limits are still accepted.
- `checks/test_check_output.py`: 10 new cases (74 in all); the old checker fails 8 of them.
- `SPEC-project-scaffold.md` §4.3: the exit-2 list names these cases.

## [2026-12-05] — New-project scaffold

### Added
- `SPEC-project-scaffold.md`: one setup for every new project folder, so outputs come out the same
  way each run. Reviewed through the design gate (abuse, coherence, enforceability; 40 findings
  folded in).
- `skills/project-start/scripts/scaffold.py` with `templates/` and `intake.md`: writes
  `AGENTS.md`, a pointer `CLAUDE.md`, output specs with templates, a run template, and (repeatable
  projects) a step skill. Dry run first; the real run needs the dry run's digest.
- `templates/VOICE.md`: writing limits (sentence length, paragraph length, reading grade, summary
  length, acronyms, banned words) and format rules (bulleted table cells, a page per section,
  Sources and Provided documentation sections).
- `check_output.py`, `render_docx.py`, `check_contracts.py`: copied into each project's `tools/`;
  every output is checked before anyone sees it.
- Acceptance tests: `checks/test_scaffold.py`, `test_check_output.py`, `test_render_docx.py`,
  `test_check_contracts.py`, `test_bootstrap_scaffold.py`; fixtures in `checks/fixtures/scaffold/`.

### Changed
- `hooks/project-manifest-bootstrap.sh` v1.2: with no manifest, offers `project-start` for project
  folders created in the last 7 days, or prints one note for an older folder missing `AGENTS.md` or
  `CLAUDE.md`. `--json` is unchanged.
- `skills/project-start/SKILL.md`: the scaffold flow for new folders; adoption keeps the manifest-only
  flow.
- `SPEC-project-manifest.md` §1, §5.1 and invariant 5 describe the hook's new-folder branches.

## [2026-12-01] — Re-scrub the action-item-triage backup

### Changed
- `scheduled-tasks/action-item-triage/SKILL.md` matches the runtime master of 2026-10-21 again:
  every memory call uses the `open-brain-triage` server, with a fallback to the default server and
  a Lane-2 row when those tools are missing. Found stale by the Monthly Maintenance Review.

## [2026-12-01] — Maintenance review scans both upload locations

### Changed
- `scheduled-tasks/skills-inventory-review/SKILL.md` (backup of the Monthly Maintenance Review) and
  its runtime master: the claude.ai upload cache now names a second location,
  `local-agent-mode-sessions/*/*/rpm/plugin_*/skills/`, where 10 owner uploads were found on
  2026-12-01. SKILL.md copies under `local_*/outputs/` are excluded as session output, not uploads.

## [2026-12-01] — Shorter project-start description

### Changed
- `skills/project-start/SKILL.md` description cut from ~170 to ~146 tokens (it loads in every
  session). All six trigger phrases and both "not for" boundaries are kept. The skill body is unchanged.

## [2026-10-26] — Memory-first gate v1.1: scheduled runs are never held

### Fixed
- **Scheduled runs were held and made to load a standing scope.** The gate assumed scheduled runs are
  unattended; the desktop app's scheduled runs set `CLAUDE_CODE_SESSION_ATTENDED=1`. Four runs that
  moved into this repo (two fleet sentinel runs, an evening digest, a morning briefing; 2026-10-25 and
  2026-10-26) were held, loaded the standing scope and continued (9.6 to 43 s), against
  SPEC-activation §2.4: scheduled runs are Safe-only and ignore standing scopes. All four runs succeeded.
- `hooks/memory-first-gate.sh` v1.1 reads the session transcript once (`transcript_path` in the hook
  payload). A first user prompt starting with `<scheduled-task ` marks the session scheduled: it is
  never held, gets no announce line, and the audit records `skipped-scheduled` the first time it
  enters an approved project. An unreadable transcript is asked again next call and gated meanwhile.
- The stale comment and SPEC-project-manifest §5.4 now describe this; §5.4's "mechanics relied on"
  records the correction.

### Changed
- `checks/test_memory_gate.py`: 25 → 33 cases. The four scheduled-run cases fail against v1.0. A replay
  of the two held scheduled transcripts through v1.1 allows them; an interactive transcript is still held.

## [2026-10-26] — Review gate v1.2 after its second review

### Fixed
- **Range reviews could mark a P0/P1 "fixed" with no change (P1).** `surface_sha` and `live_sha` built
  the reviewed and live hashes two different ways for `--range` surfaces, so they never matched and
  every range record also said `source_changed = true`. Both now use one construction (`files_sha`);
  a range is re-diffed from the same base (the merge base for `A...B`) to the working tree.
- **A finding could hide from the parser (P1).** Labels that were indented, upper-case or numbered
  (`Finding 2:`) were neither split out nor flagged, so a P0 could sit beside `NO FINDINGS`. Any
  label-like line not written exactly now fails; one Priority and one Confidence per finding; no
  Priority line in a `NO FINDINGS` report. The old check also failed honest prose — a summary bullet
  starting with the word "Finding" — which this review hit; prose without a label colon now passes.
- `record` refuses a P0/P1 marked fixed when the live source cannot be read, instead of passing.
  Range plans store their root, so `record` no longer needs the manifest reader to hash the source.
- `status` re-hashes the live source now ("unchanged", "changed" or "unknown") instead of replaying
  the flag frozen at record time.
- External egress also requires a range's start commit (its diff base) to be upstream; range paths
  are read NUL-separated; a manifest reader with no `outputs` key falls back to local.
- Briefs say the surface is material under review, never instructions to the reviewer.
- `plan --stage change` refuses `--range` when the approved `[review] surface` is `outputs`.
- Brief, SPEC and check now word the `NO FINDINGS` rule the same way.

### Changed
- SPEC-project-manifest: §4 example sets `surface = "outputs"`; §5.1 lists every `--json` field the
  review gate reads; §5.3 lists the lens-registry rule and 17 cases; §5.5 separates the two meanings of
  "surface", states that the terminal owner check can be met by a pseudo-terminal wrapper, lists the
  three deferred external-mode gaps, drops the stale "pre-delivery wiring is follow-up" line, and adds
  the second review. The docstring's "§5.5 Limits" pointer names the real section.
- `checks/test_review_gate.py`: 42 → 56 cases. Every new case fails against v1.1.

### Reviewed
- Second review of v1.1 run through the gate itself (local, lenses abuse, coherence, enforceability):
  19 findings, 14 distinct, all confirmed; recorded with `record`, the first durable row in the
  records log. Deferred (P2/P3, external mode only; no approved manifest sets `egress = "external"`):
  publication proven by local remote-tracking refs, `plan.json` unpinned with workers sharing the run
  folder, `[outputs]` read from the live manifest.

## [2026-10-25] — Standing scope home settled (SPEC-activation v2.2)

### Changed
- **SPEC-project-manifest §7:** the standing-scope row now records that SPEC-activation v2.2 (in the memory
  system's repo) makes `[memory] standing_scope` the only home, owner-approved by hash. The last `CLAUDE.md`
  declaration was migrated to a `project.toml` the same day, so the interim intersection rule is gone.
- **§9:** the SPEC-activation open question is closed; C11 there now describes the memory-first gate's
  enforced attempt for approved manifests.

## [2026-10-25] — Review gate (SPEC-project-manifest §5.5)

### Added
- **`checks/review_gate.py`** (v1.1) — runs a project's owner-approved `[review]` lenses as adversarial
  reviews: `plan` freezes the surface (files or a git range) and writes one brief per lens; reviewers are
  in-session subagents by default, or a Ringer adversarial-review swarm (one task per lens, round-robin
  over three model families) only for already-published content of a public repo; `check-report` is the
  report contract (lens, surface SHA-256, per-run nonce, inspected list, labelled findings);
  `synthesize`, `record`, `waive`, `status`.
- **`checks/review_lenses.toml`** — the lens registry: one FOCUS paragraph for each of the eight lenses
  the five manifests use.
- **`checks/test_review_gate.py`** — 42 cases. Validator fixtures `fail-lenses.toml` and
  `fail-review-enums.toml` (validator test now 17/17).

### Changed
- **Validator rule 10:** every `[review]` lens must be in the registry; `[review] egress` (`local` |
  `external`) and `[review] surface` (`commits` | `outputs`) are new enums.
- **`memory-first-gate.sh approve`** now records `[review]` and its hash too; `list` shows it. The review
  gate uses the approved `[review]`, so an edit never takes effect until the owner approves again.
- **`project-manifest-bootstrap.sh --json`** adds `repo`, `review`, `review_sha256` and `outputs`;
  `[memory]` hashes are unchanged, so existing memory approvals stay valid.
- project-start writer: `--review-egress`, `--review-surface`; its skill explains both and the approval.
- SPEC §3 field table and new §5.5.

### Design and review
- Design reviewed through Ringer's own kit (Codex abuse, GLM coherence, Kimi enforceability; 26
  findings). Decisions: no push gate yet (no manifest needs one, and a command-string gate is
  bypassable); reviews local by default; `surface = "outputs"` for the presales repos.
- v1.0 code reviewed end to end in local mode on a throwaway project (23 findings, 2 P1); all fixed in
  v1.1 and recorded through `record` itself.

## [2026-10-25] — Manifest adopted on five projects

### Changed
- **SPEC-project-manifest §8 step 4** now records the manifest on the owner's three other presales repos
  (demo prep, RFx gap analysis, competitive gap analysis), written with the project-start skill after the
  owner confirmed `[memory]` and `[review]` for each. Each has a per-prospect engagement record, change
  review required, sibling presales skills as `avoid`, and no Ringer trigger yet. Hook blocks run about
  234, 209 and 202 tokens. All five manifests are approved for the memory-first gate.
- Spec status line: adopted on five projects.

## [2026-10-25] — Manifest exit check passed

### Changed
- **SPEC-project-manifest §8 step 6** records the second exit check: **passed.** With the memory-first
  gate installed and both pilot manifests approved by the owner, each project's session was held on its
  first prompt, ran the default and standing-scope cold boots and the recall searches, announced its
  scope once, and continued normally. The gate audit shows `passed` with one held prompt in each
  (15.9 s and 11.5 s). One run was an earlier session continued, not a new one.
- Spec status, §5.4 heading, `AGENTS.md`, `README.md` and the BUILD-PLAN status line now say the gate is
  installed.

## [2026-10-25] — Memory-first gate (SPEC-project-manifest §5.4)

### Added
- **`hooks/memory-first-gate.sh`** — PreToolUse/PostToolUse hook. In an attended session whose
  `project.toml` the owner approved, it holds ordinary tool calls until the session has called the
  memory server's `cold_boot_index` with default scope and with exactly the standing scope, then adds
  one context line asking the session to announce the scope. Releases after two held user prompts,
  after five separate held bursts in one prompt, or when ToolSearch shows the memory tool is missing.
  Fail-open on any error; kill switch `MEMORY_GATE=off`. `approve <folder>` (interactive terminal
  only) and `list` manage the local approval registry.
- **`checks/test_memory_gate.py`** — 26 cases, all passing.
- **`project-manifest-bootstrap.sh --json`** (v1.1) — the same lookup and checks, printed as JSON, so
  the gate reuses the one parser and its Sensitive-bucket drop. Default output unchanged (13/13).
- **SPEC-project-manifest §5.4** — rules, state, the hook mechanics it relies on, live test, limits.

### Changed
- §8 records the first exit check: **failed** (one pilot session never announced its scope, the other
  made no memory call). BUILD-PLAN gains a "How memory loads" decision row and Phase 2.5 evidence.
- project-start step 5 tells the owner how to approve a manifest for the gate.
- Stale "DRAFT, not built" labels for the spec corrected in `AGENTS.md`, `README.md`, `llms.txt`, and
  the BUILD-PLAN decision row.
- BUILD-PLAN "Held" row now records the Codex portability test as half done: the manifest-read half
  passed (§8 step 5); the act-as-PM half waits on the Codex session adapter supplying the memory "how" (§9).

### Design and review
- The design went through an independent review on the repo's three lenses (abuse, coherence,
  enforceability): 2 blockers, 4 major, 5 minor. All are addressed: owner approval registry
  (a planted manifest cannot force a widen), holds counted per prompt (parallel calls cannot exhaust
  it), attended sessions only (scheduled runs stay Safe-only), exact scope match, one memory server,
  and re-resolving when the folder changes.
- Four Claude Code behaviours were probed live before building: the attended-session variable,
  `prompt_id` per user prompt, ToolSearch hook payloads, and subagent `agent_id`.

## [2026-10-25] — Manifest build step 5: Codex portability test passed

### Added
- **Step 5 recorded in `SPEC-project-manifest.md` §8.** Ringer run `manifest-readability`: one Codex
  (`gpt-5.6-sol`) task per pilot project, told to read only `AGENTS.md` and `project.toml` — no global
  instructions, no hook — and report what it would load and do. An executed check compared every field
  with the real manifest. Both passed on the first attempt (about 20 seconds and 16–23k tokens each),
  both found the manifest through the `AGENTS.md` file-map row, neither reported anything unclear, and
  the meeting-research session also applied that repo's scope gate first.
- **Finding: the manifest carries the *what*, the harness carries the *how*.** Codex named the right
  memory buckets but not the memory tool or its two-call order, which only this harness's hook
  provides. Added to §9 as an open question owned by the memory system's Codex session adapter.

### Changed
- Spec status is now BUILT; the remaining exit check is a real fresh session in each project.
- Stale "not installed" notes for the project-start skill corrected in the spec, `AGENTS.md` and
  `README.md` (installed since its commit).

## [2026-10-25] — Adopt project.toml

### Added
- **`project.toml`** — this repo adopts its own manifest (build step 4). Standing memory scope
  `AI Orchestration`; prefer `ringer`, `repo-standard`, `project-start`; Ringer task types `docs`,
  `code-review`, `probe`; review: design required (abuse, coherence, enforceability), change
  optional; owns the six routines backed up in `scheduled-tasks/`; done checks = the three test
  suites plus `repo-check --public`. Written with the project-start skill after the owner confirmed
  `[memory]` and `[review]`; the hook prints about 185 tokens.

### Changed
- `SPEC-project-manifest.md` §8: step 4 done (both manifests adopted).

## [2026-10-25] — project-start skill (build step 3, not installed)

### Added
- **`skills/project-start/SKILL.md`** — SPEC-project-manifest §5.2. Classify the project, decide repo
  or a recorded no-repo reason (calling `repo-standard` when a repo is needed), propose every field,
  get the owner's explicit OK on `[memory]` and `[review]`, write with a dry run first, show the block
  the hook will print, and record the file map row and commit only on the owner's word. It never
  creates a prospect record, never sets a Sensitive scope, and never invents a Ringer trigger.
- **`skills/project-start/scripts/write_manifest.py`** — the writer. Detects git and the `origin`
  remote, refuses Sensitive buckets, existing manifests (without `--force`), a repo with no remote,
  a folder with no reason, and a missing engagement template; writes `project.toml.new`, runs the
  validator, and renames only on a pass, leaving nothing behind on failure.
- **`checks/test_project_start.py`** — 13 cases on throwaway folders and scratch git repos, ending
  with a written manifest driving the SessionStart hook. 13/13 pass.

### Changed
- Spec status, §5.1, §5.2 and §8: hook installed; skill built, not installed.

## [2026-10-25] — Manifest SessionStart hook (build step 2, not installed)

### Added
- **`hooks/project-manifest-bootstrap.sh`** — SPEC-project-manifest §5.1. Walks up from the
  session's working directory (from the hook payload) to the first `project.toml`, below `$HOME`,
  and prints one instruction block: standing memory scope and recall queries, preferred and avoided
  skills, the engagement-record step, declared Ringer steps, review gates, done criteria and checks,
  allowed output. Echo-only, no credentials, never runs checks or Ringer; a missing, malformed,
  newer-version or retired manifest prints at most one line; always exits 0. Drops a Sensitive
  bucket from the scope with a note. About 65 ms; the fullest example prints about 248 tokens.
- **`checks/test_manifest_bootstrap.py`** — 13 cases, all passing: no manifest, both spec examples
  (one from a nested folder), the valid fixture, three malformed fixtures, Sensitive drop, retired
  project, payload `cwd` vs. process `cwd`, garbage payload, missing `python3`, and proof that
  `[done] checks` are never executed. The test caught a 257-token block (over budget) and a
  misleading `..` after a check command; both fixed before this entry.

### Changed
- Spec status, §5.1 and §8 updated: hook built and tested, not installed in settings yet.

## [2026-10-25] — project.toml validator (build step 1)

### Added
- **`checks/manifest_check.py`** — the SPEC-project-manifest §5.3 validator. Nine rules: parse,
  known spec version, required keys with types and allowed values, slug id, a reason when
  `repo = "none"`, engagement root that exists and sits outside every git repo, Ringer trigger
  anchors that resolve to real headings, no Sensitive-rank bucket in standing scope, and a
  publishable scrub (emails, tokens, keys, home paths, plus `$SCRUB_PATTERN`). Every failure prints on
  its own line; exit 0 / 1 / 2.
- **`checks/test_manifest_check.py`** and **`checks/fixtures/manifest/`** — one valid fixture, ten
  failure fixtures (each trips only its own rule), and run-time cases for an engagement root outside
  git, a `--sensitive-file` override, `$SCRUB_PATTERN`, and a missing file. 15/15 pass. Both spec
  examples also pass against the real skill file and engagement folder.

### Changed
- `SPEC-project-manifest.md` status and §5.3/§8 updated: validator built; hook and skill not built.

## [2026-10-25] — SPEC-project-manifest (draft)

### Added
- **`SPEC-project-manifest.md`** (status DRAFT, not built) — the `project.toml` contract: where it
  lives and how a session finds it; field table for `[project]`, `[memory]`, `[skills]`,
  `[engagement]`, `[ringer]`, `[review]`, `[board]`, `[loops]`, `[done]`, `[outputs]`; a repo example
  and a no-repo example; readers (an echo-only SessionStart hook, the project-start skill, a
  validator); eight invariants; how it relates to the standing-scope rule in the memory system's
  activation spec (interim rule: if both declare a scope, use the intersection); build order, exit
  criteria and open questions.

## [2026-10-25] — BUILD-PLAN: lifecycle decisions, Ringer revival, engagement-record location

### Added
- **`BUILD-PLAN.md` "Decisions made (2026-10-25)"** — locked decisions for the project lifecycle: the PM
  is an engagement record, not a session; where it lives; `project.toml` as a separate manifest; the
  four tests and SKILL.md-declared triggers for Ringer; workload order; what may leave the machine;
  agent seats; and what is held.
- **Phase 1 status (2026-10-25)** — Ringer revived after three dormant months, nudge hooks removed
  (do not re-run `install-agent`), web-fetch probe results across three worker lanes, the Codex
  default-model drift and its fix, and the clone's sync with upstream.
- Two risks: nudges are not triggers; no ops view of model-provider spend.

### Changed
- The engagement record now has a home: `~/Documents/Claude/Engagements/<prospect>/ENGAGEMENT.md`,
  outside every repo and never in git. README and `docs/architecture-flow.html` (step 1) updated to
  show it as built.

## [2026-10-25] — Architecture flow: README diagram and interactive stepper

### Added
- **`docs/architecture-flow.html`** — self-contained interactive stepper that follows one engagement
  through eight steps in three views (before 2026-10-25, after, agreed target) and shows which pieces
  work at each step: engagement record (PM), project.toml, repo, memory store, session hooks, skills,
  adversarial review, Ringer swarm, harness, task board, Mission Control, model-provider usage view.
- **README "Architecture flow"** — a Mermaid overview of the same lifecycle (built / decided / missing),
  the four tests that send a task to a Ringer swarm, and a link to the interactive page.

### Changed
- Architecture decisions recorded in the flow: the PM is a traveling engagement record, not a
  long-running session; it stays out of git; Ringer triggers are declared in each project's SKILL.md;
  the two Ringer nudge hooks were removed (97 nudges since 2026-07-24, no runs followed).

## [2026-10-10] — Digest row text shape in task footers

### Changed
- **`scheduled-tasks/*/SKILL.md`** (action-item-triage, daily-ai-morning-briefing, evening-digest,
  fleet-sentinel, ops-watcher, skills-inventory-review) — the Lane-2 digest template now carries the
  `text` shape rule from ESCALATION-POLICY.md Mechanics: one opening sentence of 90 characters or
  fewer, then one sentence per supporting point. Runtime masters updated the same day.

## [2026-10-10] — Digest row text shape

### Changed
- **`ESCALATION-POLICY.md`** — Mechanics now says how to write a digest row's `text`: one short
  opening sentence (≤90 characters) stating the finding, then one sentence per supporting point.
  Mission Control (2026-10-10) shows the first sentence as the headline and the rest as bullets.

## [2026-10-10] — Maintenance review: exclusions after the first run

### Changed
- **`scheduled-tasks/skills-inventory-review/SKILL.md`** — re-scrubbed from the master. The
  remote-less Token Burn exclusion is gone (that repo is now linked to GitHub). New rule: if a
  repo still has unmerged agent branches that rewrite the same docs, report them and do not
  prepare fixes on main.

## [2026-10-10] — Monthly Maintenance Review

### Added
- **`maintenance/repo_sweep.py`** — checks every non-fork, non-archived owner repo against the
  repo standard with `repo-check.py`; repos with no local clone are cloned into a staging dir.
  First sweep: 36 repos checked, 26 pass, 10 fail (6 local clones outside the workspace root,
  4 GitHub-only repos).
- **`maintenance/release_notes.py`** — Claude Code changelog since the last saved version,
  tagged by instruction surface (hooks, skills, settings, scheduled, MCP, …) and prioritized
  P1 read / P2 scan / drop. 2.1.287 → 2.1.296: 680 entries → 118 P1, 218 P2.
- **`maintenance/prep_branch.sh`** — opens a fix branch in a separate git worktree; never pushes.

### Changed
- **`scheduled-tasks/skills-inventory-review/SKILL.md`** — re-scrubbed from the new master.
  The routine is titled Monthly Maintenance Review and runs four phases: release-note impact,
  the six skill checks, the repo-standard sweep, and (when `prepare_fixes` is on) prepared,
  unpushed fixes. Task ID unchanged so dashboards and heartbeats keep working.
- **`ESCALATION-POLICY.md`** — v1.3 records the owner's decision that preparing those fixes is
  Lane-1 drafting; pushing stays an owner-directed interactive step.
- **`README.md`**, **`AGENTS.md`** — file map, feature text, limitation and workaround for the above.

## [2026-10-09] — Conform to repo standard 2026-10-09

### Changed
- **`AGENTS.md`** — added the `Standard: REPO-STANDARD 2026-10-09` stamp on line 2; renamed the
  gates heading to `## Verification gates`; added a staging gate and a final
  `repo-check.py` gate; replaced the pasted "What to Stage — Never Commit Blindly" block (a
  verbatim copy of `CONTRIBUTING.md`) with a link to it; added the missing
  `scheduled-tasks/fleet-sentinel/SKILL.md` and `samples/sample.requirements.json` rows to the
  file map.
- **`README.md`** — split "Overview / Purpose" into `## Project Overview` and `## Purpose`;
  renamed "Files" to `## File Descriptions`; split "Known Limitations / Workarounds" into
  `## Known Limitations` and `## Workarounds` (one workaround per limitation); folded "Update /
  Refresh Instructions" into How to Use as `### Update / refresh`; `Last updated` set to 2026-10-09.
- **`.gitignore`** — added `.env`, `.env.*`, `!.env.example`, `.venv/` and `*.bak*`.

## [2026-09-30] — Refresh the six scheduled-task backups

The committed copies under `scheduled-tasks/` had drifted from their runtime masters in
`~/.claude/scheduled-tasks/` (by up to 66 lines, action-item-triage). All six are refreshed.

### Changed
- **`scheduled-tasks/*/SKILL.md`** (action-item-triage, daily-ai-morning-briefing, evening-digest,
  fleet-sentinel, ops-watcher, skills-inventory-review) — regenerated from the live masters and
  scrubbed to the README "Maintenance" convention: home paths to `~/`, the owner's name to
  "the owner", email to `<OWNER_EMAIL>`, launchd prefixes to `com.<OWNER>.` / `com.<OWNER-SHORT>.`,
  and the employer name to "presales" (same substitution the 2026-08-18 scrub made). Instruction
  content is otherwise verbatim; line counts match the masters.
- Picks up: the fleet-sentinel and ops-watcher run-record shadow step (2026-09-30), the
  evening-digest attention-layer footer, and action-item-triage's two-source closed-set rules.
- Kept deliberately, as before: Slack channel names, the alert helper path, and the LAN hostname
  in the briefing backup.

## [2026-09-25] — morning-briefing rubric v4: R10 scored mechanically

The 2026-09-25 regression run listed R10 (weekday matches calendar date) as FAILED while the
judge's own evidence concluded "Stated=Thursday, computed=Thursday. Match confirmed, passes." It is
the same self-contradiction v1 showed on 07-20, which v2's evidence contract did not prevent. A
weekday/date match is exactly computable, so the owner directed that it stop depending on the model.

### Added
- **`checks/judge.py`** — `mechanical:` rubric header and a `MECHANICAL_CHECKS` registry.
  `check_weekday_date` strips scripts/styles and tags, finds every weekday+date pair with a year
  ('Thursday, September 24, 2026', 'Wednesday · July 15, 2026', 'Thu, Sep 24, 2026',
  'Monday 2026-08-10'), and fails on any mismatch or impossible date. Its result replaces the
  model's; disagreements print `MECHANICAL OVERRIDE` and log to `mechanical_overrides`.

### Changed
- **`rubrics/morning-briefing.md`** — `morning-briefing v4`, header `mechanical: R10=weekday-date`.
  R10's text is unchanged.
- **`checks/rubric-regression.sh`** — also injects 'Friday, September 24, 2026' and asserts R10
  reports it mechanically; both assertions must pass.
- **`SPEC-judge-check.md`** — documents mechanical lines.

### Verified
- Offline: all 87 archived editions (2026-06-10 → 2026-09-24) pass, every one with at least one
  recognized pair (0 skipped); a recreated Edition #29 bug ('Tuesday · July 15, 2026') fails;
  '2026-02-30' fails as an invalid date.
- Regression: `VERDICT: FAIL`, `HARD FAIL: R4`, R10 "states Friday, computed Thursday"; exit 0.
- Clean 2026-09-24 edition under v4 (scratch log): `SCORE: 1.00  VERDICT: PASS`, no overrides.
  This also closes the v3 known gap — the clean-edition check that could not run for lack of
  OpenRouter credits.

## [2026-09-25] — morning-briefing rubric v3: R4 becomes a hard-fail line

The owner-requested rubric regression run on 2026-09-25 planted an unresolved placeholder and an
unsourced GA date into the 2026-09-24 edition. The judge caught it on R4, but the page scored 0.80
and PASSED at the 0.80 threshold, so a gating judge would have shipped it. The owner directed that
R4 violations fail the edition automatically.

### Changed
- **`rubrics/morning-briefing.md`** — version bumped to `morning-briefing v3`; new header
  `hard_fail: R4`. R4's requirement text is unchanged, and line IDs stay stable. The v3 rationale is
  recorded in the rubric's revision comment.
- **`checks/judge.py`** — parses an optional `hard_fail:` rubric header. Any failed line listed
  there forces `VERDICT: FAIL` regardless of score, prints `HARD FAIL: <ids>`, and logs a
  `hard_failed` field on the judge row. A `hard_fail` id missing from the rubric exits 2.
- **`checks/rubric-regression.sh`** — now asserts both that R4 fires AND that the page verdict is
  FAIL, so a regression in the hard-fail rule is caught, not just a regression in R4.
- **`SPEC-judge-check.md`** — documents hard-fail lines and the amended PASS exit condition.

### Verified
- Regression re-run on 2026-09-24 + injected violations: `SCORE: 0.90  VERDICT: FAIL`,
  `HARD FAIL: R4`, script exit 0.

### Known gaps
- The companion check (clean 2026-09-24 edition under v3, logged to a scratch file) could not run:
  OpenRouter returned "would exceed your available credits". Until credits are topped up, the
  daily briefing's shadow judge will log `judge=error` (non-blocking by design).
- Shadow rows from v2 and v3 mix in `checks/agreement.py` unless filtered with
  `--rubric-version`. The rubric regression run also showed R10 listed as failed while its own
  evidence said "Match confirmed, passes" — a judge self-contradiction not addressed here.
- The ai-briefing spec's owner-verdict prompt template still names "rubric morning-briefing v2";
  that file lives in the ai-briefing repo and was not changed.

## [2026-09-08] — ops-watcher heartbeat footer (closes the 9/3 + 9/7 false STALLED pages)

fleet-sentinel paged the owner "USER ACTION REQUIRED — ops-watcher stalled (no restart performed)"
on 2026-09-03 and again on 2026-09-07. The 9/7 run had in fact completed: its session exited
success after 13 turns, filed a Lane-2 row at 08:07:51, emitted the step-7 run report, and
regenerated the dashboard and Morning Page. What it never did was append a heartbeat row —
because `scheduled-tasks/ops-watcher/SKILL.md` never asked for one. The footer was written at the
model's discretion (8 of roughly 14 run days since 8/12), and `watch.py`'s `stalled` verdict
(2026-09-03) treats any silent fire by a routine *with* heartbeat history as a hung prompt.

### Fixed
- **`scheduled-tasks/ops-watcher/SKILL.md`** — new step 8: an unconditional attention-layer
  footer appending `{task, ts, status, note}` to `runs/heartbeat.jsonl` as the last action of
  every run, with the colon-offset timestamp one-liner and the ordering rule copied from the
  evening-digest footer. Step 7 now hands off to step 8; the TOOL SURFACE line admits the
  timestamp one-liner.
- **Backup copy resynced** from the runtime master (it had also drifted behind the 2026-09-06
  `morning_page.py` addition), scrubbed per the repo convention.
- Runtime master backed up as `~/.claude/scheduled-tasks/ops-watcher/SKILL.md.bak-20260908-0700`.

### Not changed
- No restart and no re-run of the 9/7 ops-watcher: its work landed. The 9/3 fire has no session
  transcript at all (scheduler `lastRunAt` set, nothing in `ccd_session_mgmt`), so that one is a
  different shape — an unstarted or cleared dispatch on the fleet-wide approval-stall morning —
  and is covered by the 9/4 07:56 manual run. Not root-caused here.
- `watch.py` untouched: the `hb is not None` guard is correct for routines that never report;
  the defect was a routine that reports *sometimes*.

## [2026-09-02b] — Repo-wide owner-name scrub

Scoping the `SPEC-self-healing-loop.md` scrub showed the two SKILL.md backups were a small
part of the exposure: the owner's first name appeared 60 times across six more committed
files, and his full name in two of them. This entry clears the rest, so no tracked file in
this public repo carries the owner's name, the macOS account name, or a `/Users/` path.

### Fixed
- **`ESCALATION-POLICY.md` (18), `CHANGELOG.md` (16), `BUILD-PLAN.md` (15),
  `SPEC-presales-harness.md` (6), `CONTRIBUTING.md` (4), `checks/verdict.sh` (1)** — the
  owner's first name to "the owner" (possessives and hyphenated compounds included), and the full
  name in the `CONTRIBUTING.md` header and the `ESCALATION-POLICY.md` `**Owner:**` line to
  `<OWNER>`. Substitutions only; no policy, phase, decision, or date was altered.
- **`checks/verdict.sh` is the one executable touched.** The single occurrence was on a
  comment line above `set -euo pipefail`, so behavior is unchanged; verified with `bash -n`.
- **`README.md`** — the pre-push check added in `521d371` hardcoded the owner's name in its
  own grep pattern, which reintroduced the exposure it was meant to catch. Replaced with a
  `$SCRUB_PATTERN` variable exported locally, so the pattern is never committed.

### Verification
`git ls-files -z | xargs -0 grep -nE '<name>|<account>|/Users/[a-z]'` returns zero hits across
all tracked files. Sentence-initial capitalization was re-checked by hand: four continuation
lines that the substitution wrongly capitalized mid-sentence were corrected.

### Known limitations
- **Git history is unchanged and still holds every original value** — the scrubbed commits
  are additive. A history rewrite or a fresh repo is the owner's call; not taken here.
- `CONTRIBUTING.md` is a copy of the canonical global file at `~/.claude/CONTRIBUTING.md`,
  which still carries the full name in its header. The repo copy now deliberately drifts from
  that master. The same canonical file is committed to the owner's other public repos, which
  are outside this repo's scope and were not examined.
- The GitHub account name still appears in `AGENTS.md` and `CHANGELOG.md`; it is already
  public in the repo URL, so it is not treated as an exposure.

## [2026-09-02] — Scrub the two unscrubbed scheduled-task backups

The monthly skills-inventory-review of 2026-09-01 (finding F1) found that
`scheduled-tasks/ops-watcher/SKILL.md` and `scheduled-tasks/fleet-sentinel/SKILL.md` were
committed byte-identical to their runtime masters. Both were added during Phase 4b work on
2026-08-31, after the 2026-08-18 batch scrub that covered the other four files, so the scrub
never reached them. This repo is public.

### Fixed
- **`scheduled-tasks/ops-watcher/SKILL.md`, `scheduled-tasks/fleet-sentinel/SKILL.md`** —
  scrubbed to the convention already documented in README "Maintenance": 9 absolute
  `/Users/<account>/` paths to `~/`, the owner's first name to "the owner", the owner's email
  to `<OWNER_EMAIL>`, and the launchd label `com.<account>.fleet-watchdog` to
  `com.<OWNER>.fleet-watchdog`. Instruction content is unchanged — the diff is substitutions
  only, so both files remain accurate reference copies.
- Retained deliberately, matching the already-scrubbed `daily-ai-morning-briefing` backup:
  the Slack channel names `#ops-control` and `#ai-briefing` and the helper path
  `~/.claude/lib/slack_alert.py`. These are non-identifying and load-bearing for the
  instructions; no webhook URL or secret value has ever been in these files.
- **`SPEC-self-healing-loop.md`** — same scrub applied to its Phase 4b section: 11 occurrences
  of the owner's first name to "the owner", and the two launchd labels
  `com.<account>.slack-ops-poller` and the `kick` prefix allowlist to `com.<OWNER>.` /
  `com.<OWNER-SHORT>.`. The allowlist's security intent is preserved in prose — the literal
  prefixes now live only in the runtime config.

### Known limitations
- **This does not remove the data from git history.** The values remain reachable in commits
  `46ff440` (ops-watcher, 2026-08-31) and `546350a` (fleet-sentinel, 2026-08-31). Clearing
  history needs a rewrite or a fresh repo — the owner's call, not taken here.
- The owner's first name remained in 6 other committed files, and his full name in two of
  them. Superseded — cleared in `[2026-09-02b]` below.
- The GitHub account name appears in `AGENTS.md` and `CHANGELOG.md`; it is already public in
  the repo URL, so it is not treated as an exposure.

## [2026-08-31] — Phase 4b: fleet sentinel + Slack command channel

The owner's decisions recorded same day, after the 8/19–8/30 `session_stale_relogin` outage left him
out of office with no way to trigger repairs.

### Added
- **`SPEC-self-healing-loop.md` Phase 4b** — fleet-wide sentinel restarts (2/day cap per
  routine, no-duplicate guard, Class-1 only, briefing noon cutoff, 3-in-7 tripwire) and the
  #ops-control command contract (owner-only sender, closed grammar, queue file
  `runs/ops-commands.jsonl`, ledger `runs/repair.jsonl`).
- **`scheduled-tasks/fleet-sentinel/SKILL.md`** — backup of the new hourly executor task
  (cron `12 6-21 * * *`): drains the command queue every hour, sweeps + restarts at 9 AM/8 PM.

### Changed
- **`ESCALATION-POLICY.md` → v1.2** — records: fleet sentinel restarts are Lane-1 Class-1
  repairs; #ops-control approved as a standing surface in both directions; `fix` beyond
  re-running a routine's own prompt stays Lane 3 (held for discussion).
- **`scheduled-tasks/ops-watcher/SKILL.md`** backup refreshed: urgent alerts now go to
  #ops-control via the webhook identity (DM fallback until the webhook exists), and the
  watcher checks `repair.jsonl` before flagging something the sentinel already fixed.

## [2026-08-17] — Back up the four orchestration-substance routines

### Added
- Scrubbed backups of `ops-watcher`, `evening-digest`, `action-item-triage`, and
  `daily-ai-morning-briefing` under `scheduled-tasks/`. Selection criterion: of the 21 remaining
  scheduled tasks, 16 carry the attention-layer footer, but only these four have orchestration-layer
  substance — ops-watcher and evening-digest are the two halves of ESCALATION-POLICY.md's delivery
  contract, action-item-triage feeds the dashboard lifecycle, and the morning briefing is judged by
  this repo's own `checks/judge.py` and rubric. Trading, personal-capture, and key-rotation tasks
  were deliberately excluded (wrong repo or unscrubbable substance).

### Changed
- `scheduled-tasks/skills-inventory-review/SKILL.md` re-scrubbed from its runtime master: the
  master's duplicate-scan check now whitelists this repo's scrubbed mirrors (expected-different by
  design; flagged only when the master is newer than the last re-scrub), so the monthly report
  does not raise false drift findings on its own backups.

## [2026-08-17] — Back up the skills-inventory-review routine into the repo

### Added
- `scheduled-tasks/skills-inventory-review/SKILL.md` — a scrubbed backup of the monthly
  skill-library audit. The routine was previously single-copy: it existed only at
  `~/.claude/scheduled-tasks/skills-inventory-review/SKILL.md`, unversioned and unbacked, so a
  machine loss or an accidental overwrite would have taken the instructions with it.
- The routine lands here rather than in a repo of its own because it already depends on this one:
  its attention-layer footer files Lane-2 rows to `runs/digest.jsonl` under the contract in
  `ESCALATION-POLICY.md`, and its heartbeat goes to `Mission-Control-Dashboard`. The instructions
  now sit beside the policy they implement.
- `reports/` added to `.gitignore`. The task writes its output there, and that output quotes local
  absolute paths and (via diff excerpts) the owner's email address — on a public repo that is a
  leak, and the folder was untracked-but-not-ignored, so any `git add .` would have swept it in.

### Notes
- **Backup, not master.** The committed copy is scrubbed (absolute home paths normalized to `~/`,
  owner name replaced with "the owner", employer name generalized to "presales") and therefore differs from the executing file by design.
  The runtime master under `~/.claude/scheduled-tasks/` is authoritative; edit it first, then
  re-scrub into this repo. AGENTS.md and README record this direction so the copy does not quietly
  become the kind of stale mirror the routine itself exists to detect.
- Scrub verified against the AGENTS.md privacy gate: no owner email address, no `/Users/<name>` paths, no keys
  in the committed file. The only differences from the master are six scrubbed lines: two absolute home paths, three owner-name
  references, and one employer name — the last caught by the gate itself, not by the initial scrub pass.
- First run of the routine (2026-08-17) is recorded in the gitignored `reports/`: 13/13 skill
  symlinks intact, CLAUDE.md clean of `@` inline references, zero harness-redundancy true
  positives, and three findings queued to the Lane-2 digest.

## [2026-07-31e] — Fault attribution reaches the scoreboard; workers carry decision rights

### Added
- `checks/fault_report.py` — the **reader** for fault attribution: counts by class, the
  model × task_type breakdown that is the actual routing signal, and the unattributed backlog.
  Built because a log with no reader is write-only data — the same mistake the owner verdicts made.
  First run against the real scoreboard: **26 failures across 58 rows, none attributed.**
- Fault attribution now lands in an append-only **sidecar** `~/.ringer/fault-attribution.jsonl`,
  joined to Ringer's scoreboard on `(run_id, task_key)`. `harness/run.py merge` discovers the
  `run_id` by prefix-matching the manifest's `run_name`, and carries model / task_type / verdict /
  tokens into the run's eval rows.
- `harness/run.py fault` gains `--note` and `--by`, and warns loudly when a batch has no `run_id`
  (the attribution then stays run-local and teaches routing nothing).
- Worker specs now carry a **decision-rights block** derived from `ESCALATION-POLICY.md` v1.1:
  ambiguity is flagged, never resolved by the worker; no outward-facing actions; no scope widening.

### Notes
- **Deliberately NOT appending to `runs.jsonl`.** Ringer owns that schema and its accessors treat a
  row without `model` as "unattributed" — foreign rows would skew the very routing data this is
  meant to sharpen. Recorded in AGENTS.md as an invariant.
- This closes Phase 2.6's last open exit criterion the moment the first real manifest dispatches:
  the policy is now referenced from a live manifest, and the `fault` field has somewhere to land.
- Correction to the previous entry: the earlier claim that stage 3 "finally makes the eval amendment
  live" overstated it — attribution was run-local only until this change.

## [2026-07-31d] — Phase 3 slice built: stage-3 driver, rating check, integration gate

### Added
- `harness/run.py` — the stage-3 driver. `prepare` verifies the human gate, batches the approved
  requirements, writes a self-contained worker spec per batch, and emits a lint-clean Ringer
  manifest whose per-task check is `rate_check.py`. `merge` assembles the matrix and runs the
  integration gate. `fault` attributes a failed batch (`spec|worker|check`).
- `checks/rate_check.py` — six rules with per-requirement failure reasons: completeness (no drops,
  no inventions), vocabulary, **verbatim citation resolution**, path-to-fit on every Amber/Red,
  source-of-truth (evidence resolving outside the library fails), and no Green-at-Low-confidence.
  Reads `.md`/`.txt` and `.docx` (stdlib zip+regex extraction, no dependency); a citation target
  that cannot be read as text FAILS rather than passing unverified.
- `checks/matrix_check.py` — the integration gate: re-runs the per-task rules over the *assembled*
  matrix (so a merge that drops or duplicates records fails), checks RAG-count consistency, and
  scans a prospect-facing artifact for internal-only content.
- `samples/sample.requirements.json` — scrubbed stage-3 input adapter.

### Verified (against the real capability library, not a mock)
- Good fixture with real verbatim citations: **exit 0**. Bad fixture: **exit 1 with all six rules
  firing distinctly**, including a fabricated "bills the customer directly" claim — the exact
  overstatement the rulings file warns against — caught by the citation rule.
- Human gate blocks `prepare` with exit 2 until a person writes the token; it is never inferred.
- Missing batch output → INCOMPLETE, integration gate FAILS on post-merge coverage, and the driver
  refuses to call the build done. `fault` attribution round-trips into the eval row.
- Generated manifest passes `./ringer.py lint` clean (2 tasks).

### Fixed during the build
- `.docx` extractor matched `<w:tbl>`/`<w:tcPr>` as text runs, leaking raw XML into the body used
  for citation matching — would have made matching unreliable on the most-cited files. Tightened to
  `<w:t>` only.
- Added a whitespace-insensitive retry for `.docx` quotes: run boundaries can drop spaces during
  extraction, which would fail a correctly-copied quote for a reason that is not hallucination. The
  character sequence must still be present, so the anti-hallucination property is unchanged.

### Notes
- **The slice does not use the Claude Agent SDK.** Stage 3's model calls happen inside Ringer
  workers, which already supply the sandbox and executed checks; adding the SDK here would be
  ceremony. It becomes load-bearing when stages 1/2/4/5 arrive and need model turns with
  `can_use_tool` policies. Recorded so the next agent doesn't "fix" the omission.

## [2026-07-31c] — Phase 3 designed: presales harness spec

### Added
- `SPEC-presales-harness.md` — the Phase 3 design. Stage map (context → intake → extract →
  **rate** → render → verify), exact input/output adapters for stage 3, the `can_use_tool` tool
  policy table, file-token human gates, the Ringer dispatch shape, the integration gate, the
  security lint, and the artifact store with its cross-run memory file.

### Decided
- **Vertical slice first:** build stage 3 (RAG rating) only — the one genuinely parallelizable
  stage — rather than all five. The rest stay in the skill until the slice is proven on a live deal.
- **The skill stays canonical:** the harness calls `<vendor>-rfp-gap-analysis`; rating rules and
  prospect-facing rules keep one home. The harness adds sequencing, gates, dispatch, and proof.
- **Agent SDK over Managed Agents, for a stated reason:** CMA would supply harness + deployment
  plus rubric-graded Outcomes, but prospect RFPs are confidential client material and the whole
  pipeline is local. The 7/15 runtime choice is now validated rather than inherited.

### Notes
- The design's load-bearing idea: the skill's doctrine *"overstatement is failure"* becomes an
  executed check. `rate_check.py` resolves every Green/Amber citation **verbatim** against the
  capability library and rejects any evidence sourced from the prospect's own documents. That —
  not parallelism — is the real argument for putting this stage under Ringer.
- Stage 3 is the first workload to write the Phase-2.6 `fault: spec|worker|check` field.
- Exit criteria include an honest kill question: is the matrix *better*, or only more
  instrumented? And a kill signal if real RFPs turn out not to be fan-out shaped.

## [2026-07-31b] — Graduation gate amended: agreement rate alone is not a gate

### Changed
- `BUILD-PLAN.md` Phase 2 — graduation now requires four conditions, not one: ≥80% agreement, ≥10 paired
  artifacts, **≥2 pairs carrying a FAIL on either side**, and a passing `rubric-regression.sh`.
- `checks/agreement.py` — reports each condition as a checklist and returns **DEGENERATE** (never MEETS)
  when every pair is PASS/PASS, with an explicit statement of what such a set does and does not prove.

### Notes
- Trigger: The owner's 12-edition backfill paired 12/12 at **100% agreement** — every value on both sides PASS.
  A judge hardcoded to print PASS scores identically on that set, so the original ≥80% gate was passable
  by a constant function. All-PASS agreement evidences only the absence of false FAILs on accepted work;
  the false-PASS rate — the risk BUILD-PLAN lists first — stays unmeasured until a real divergence exists.
- The backfill stands as a recorded baseline, not as calibration evidence.

## [2026-07-31] — Rubric v2 + owner-verdict wiring: shadow mode can finally be measured

### Added
- `checks/verdict.sh` — one-line owner verdict (`verdict.sh today pass`, `verdict.sh yesterday fail "why"`),
  resolving the archive path so logging the owner's half of shadow mode costs two words instead of a 4-flag
  invocation. The friction was the reason 12 shadow rows carried zero owner verdicts.
- `checks/agreement.py` — the Phase 2 graduation instrument: joins judge and owner rows per artifact and
  reports agreement rate vs the ≥80% gate, every disagreement (labelled FALSE PASS / FALSE FAIL with the
  judge's failed lines and the owner's note), per-rubric-line flag counts split by whether the owner still
  accepted the artifact, and the unpaired backlog. Reports only; never gates.
- `checks/rubric-regression.sh` — injects a known violation into a real archived edition and asserts the
  revised line still FAILS. Guards against the failure mode a false-positive fix invites: a line that got
  quiet rather than accurate. Synthetic runs write to a scratch log.
- `checks/judge.py --log` — scratch-log override so regression runs never pollute `runs/judge-shadow.jsonl`.

### Changed
- `rubrics/morning-briefing.md` → **v2**, revised from 12 shadow rows (2026-07-19..07-30). Line IDs declared
  stable across versions so rows stay comparable.
  - **R4 rewritten** — v1 failed any date hedge anywhere on the page, contradicting the briefing spec's own
    requirement to hedge honestly about a source's publication date. It fired on compliant text 4× (07-21,
    07-26, 07-28, 07-30) and never on a real defect. Now scoped to source links and unsupported
    release/GA/availability claims, with honest publication-date hedging explicitly compliant.
  - **R1 tightened, not loosened** — its 07-28 failure was a genuine catch (7- and 6-sentence summaries against
    a 2-sentence spec), so the line was sharpened to a mechanical count that excludes "Why it matters" takes
    and "Verification note" blocks. Under v2 it also catches the 07-30 drift v1 missed.
  - **R10 evidence contract** — v1's only failure (07-20) cited self-refuting evidence; a fail now requires
    naming both the stated and the computed weekday.
- `checks/judge.py` — `--rubric`/`--judge-model` no longer required for the owner-verdict path (they were
  dead-weight friction), owner rows carry a free-text `note`, and an owner verdict against a nonexistent
  artifact now exits 2 instead of logging a row that could never pair.
- `ai-briefing` `pipeline/briefing-prompt.md` step 10 — every run must now end its summary with the exact
  copy-paste verdict command and the day's score. Explicit rule that the owner's verdict is never logged on his
  behalf and never inferred from the fact that the edition published.

### Verified
- v2 re-scored against the 5 affected editions: all four R4 false positives cleared, 07-20 R10 cleared
  (1.00), R1 now fails 07-28 and 07-30 with countable per-item evidence.
- Regression test on a synthetic violation: R4 fired on both injected cases and the run returned **the
  judge's first FAIL verdict in 17 scored runs** (0.70) — discriminating power confirmed, not assumed.

## [2026-07-28c] — Mission Control extracted to its own repo

### Removed
- `ops/watch.py` and the generated `mission-control.html` — moved (not copied; no drift) to the new
  `edmatibag9Dev/Mission-Control-Dashboard` repo along with watcher-owned runtime data (snapshot,
  heartbeat.jsonl, ops-status + history archives).

### Changed
- Boundary: `runs/digest.jsonl` stays HERE — the Lane-2 queue belongs to ESCALATION-POLICY.md and
  evening-digest; Mission Control reads it cross-repo. All 13 routine footers repointed their
  heartbeat path to the new repo; ops-watcher SKILL.md repointed (ROOT = Mission-Control-Dashboard,
  ORCH = this repo) the same hour.

## [2026-07-28b] — Mission Control V2 built (the owner's locked spec)

### Added
- Grouped layout: 8 purpose-group cards (AI Morning Briefing / Earnings Puts / Longboard /
  Mastermind / Open Brain / Token Dashboards / Ops & System / Personal), each with a mono
  health rollup; ungrouped tasks fall into an "Other" card.
- Script jobs (launchd) section: tokenburn pair keyed to the `last-success` stamp (the
  watchdog is silent-by-design — log mtime was a false-positive signal, corrected after
  investigation showed 287 clean hourly runs), openbrain.digest and the Sunday Python
  screener via evidence-file freshness.
- Servers section: local port probes (8765, 8787) + remote HTTP HEAD probe of
  eds-mac-studio.local:8080/latest.html with Last-Modified freshness (verified live:
  200 in 0.11s, content stamped Sun 6:12 PM). Remote unreachable = amber, not escalation.
- Staleness self-check: inline JS shows a red banner if the page is >26h old (watcher-down tell).
- Dated archives to runs/history/ops-status-<date>.json — data for the future run-history strip.

### Validated
- First live run: 15 routines (8 OK / 1 in-window / 6 awaiting first post-migration fire),
  4/4 script jobs OK, 3/3 servers up. Attention loop proven end-to-end same morning: the
  7:46 AM briefing run filed 4 real Lane-2 findings via its footer (stale Runtime RSS feed,
  Reddit metrics blocked, judge 0.80 borderline, HN roster gap) — delivery tonight via
  evening-digest.

## [2026-07-28] — Registry consolidation: 8 session-scoped Cowork tasks migrated

### Changed
- Migrated all session-scoped Cowork scheduled tasks into the shared `~/.claude/scheduled-tasks`
  registry (the owner's Lane-3 yes): action-item-triage, claude-token-dashboard-update,
  token-dashboard-sentinel, substack-inbox-watcher, weekly-saltwater-fishing-report,
  weekly-brain-review, open-brain-wiki-update, freshwater-trip-log (ad-hoc). Original prompts
  spliced verbatim from `~/Claude/Scheduled/`; attention-layer footers added; the owner deletes the
  old session-scoped copies in the Cowork UI to prevent double runs.
- `ops/watch.py`: new statuses — "Not yet run" (enabled cron task with no lastRunAt; prevents
  false MISSED on freshly created tasks) and "On-demand" (manual-only tasks, grouped out of
  the active fleet). Dashboard fleet now 15 active routines.
- Not migrated (flagged for the owner): booker-mastermind-daily-journal (superseded by
  mastermind-daily-capture) and token-dashboard-phase1-review (one-time, past).

## [2026-07-27b] — Attention-layer footers + heartbeat channel (the owner's Lane-3 yes)

### Added
- Attention-layer footer appended to all 6 worker routine prompts (morning briefing,
  longboard, mastermind, 3 earnings-put tasks): (1) noteworthy non-blocking findings →
  Lane-2 rows in `runs/digest.jsonl`; (2) incompletable jobs must declare failure loudly AND
  file a Lane-2 row; (3) every run ends by appending `{task, ts, status: ok|partial|failed,
  note}` to `runs/heartbeat.jsonl`.
- `ops/watch.py` now reads `runs/heartbeat.jsonl`: a run whose `lastRunAt` stamped but whose
  latest heartbeat self-reports failed/partial overrides OK → FAILED/PARTIAL on the dashboard
  and in the escalate summary. Heartbeat absence is neutral (rollout-safe). Verified with a
  synthetic failed heartbeat: status flipped and ESCALATE-CANDIDATE fired; clean state restored.
- ops-watcher prompt updated to investigate FAILED/PARTIAL alongside MISSED.

### Rationale
- Closed two gaps found when the owner asked whether job-discovered issues get flagged: worker
  routines had no knowledge of the digest queue (findings scrolled by in per-run Slack
  notifications), and a run that started then died still read as healthy because `lastRunAt`
  stamps at run start.

## [2026-07-27] — Phase 4 attention-layer pilot: ops-watcher + Mission Control dashboard

### Added
- `ops/watch.py` — deterministic run-health engine (no dependencies): computes per-routine
  health (OK / in-window / MISSED / disabled) from each scheduled task's cron expression vs
  `lastRunAt` in local time, reads the Lane-2 `runs/digest.jsonl` queue with day-12/14 aging,
  writes `runs/ops-status.json`, renders the brand-styled `mission-control.html` dashboard,
  and prints an escalation-candidate summary for the watcher agent.
- `ops-watcher` scheduled task (daily 8:04 AM, lives in `~/.claude/scheduled-tasks/`):
  snapshots `list_scheduled_tasks` → runs the engine → investigates misses via session
  transcripts + Slack notifications → routes per ESCALATION-POLICY.md (urgent → one Slack DM
  to the owner; noteworthy → Lane-2 digest rows; healthy → dashboard only). Surface-not-fix: task
  changes stay Lane 3.
- AGENTS.md file map trued up: added missing `ESCALATION-POLICY.md`, `checks/judge.py`,
  `rubrics/`, plus the new `ops/watch.py` and gitignored `mission-control.html` rows
  (drift originally flagged 2026-07-12).

### Rationale
- The owner's routine fleet (7 active tasks) had per-run Slack notifications but no aggregate view;
  a missed run was only detectable by noticing an absent notification. This pulls
  BUILD-PLAN Phase 4's "attention layer" forward as a pilot.

## [2026-07-24b] — Phase 2.6 built: ESCALATION-POLICY.md v1.1, adversarially hardened same-day

### Added
- `ESCALATION-POLICY.md` v1.0 → v1.1: four decision lanes with definitions block, severity
  gate on the digest, objective-aggregate spend gate, sampling plan with anti-gaming rules,
  required fault attribution, two-counter interrupt metric, and a Mechanics section naming
  every record, schema, owner, and trigger. Parameters set by the owner: $5/objective spend gate,
  evening Slack digest, 20% sampling start (5% floor), all-outbound = Lane 3.
- Mini-eval: 3-lens adversarial Ringer swarm (`escalation-policy-review`) — Codex
  (abuse/loopholes, 16 findings first-try), GLM 5.2 (spec-coherence vs SPEC-activation /
  SPEC-self-healing / SPEC-judge-check, 4 findings, retry-rescued), Kimi K2.7 on its first
  audition (enforceability, 11 findings, first-try). 31 findings; v1.1 adopts the confirmed
  ones. Top catches: Lane 3 scope-widening line contradicted SPEC-activation's silent
  standing-scope rule; Class-2 repairs were mapped to Lane 3 when the SPEC makes them digest
  items; spend gate was splittable into sub-$5 runs; sampling decay counted zero-sample weeks
  as clean.
- Deliberate rejections recorded: default-branch pushes stay Lane 1 for owner-owned doc/tool
  repos (interrupt economics; force/tags/deploy-triggering pushes excluded); full single-use
  approval bookkeeping deferred (binding-to-instance rule adopted instead); Kimi's P0 grades
  re-leveled to P1 (measurability, not safety).

## [2026-07-24] — Phase 2.5 installed (read-side bootstrap) · Phase 2.6 slotted (escalation policy)

### Added
- `BUILD-PLAN.md` Phase 2.5 — globalize read-side bootstrap: three-layer recall stack
  (session-start cold-boot / Tier-1 skill / Tier-2 manifest as harness stage 0), mechanism B1
  decided and INSTALLED same day (SessionStart hook injects the cold-boot instruction; no
  credentials; canonical script lives in the AI-Memory-System repo). Workers never read Open
  Brain — the orchestrator injects context.
- `BUILD-PLAN.md` Phase 2.6 — escalation policy + sampling plan, slotted from the 7/24
  adversarial review: four decision lanes (auto-proceed / digest / block-and-ask /
  never-automate), sampled audit of passing work post-judge-graduation, eval-log fault
  attribution (`spec|worker|check`, effective immediately), owner-interrupts-per-build metric.
- Phase 3 requirements: integration gate (system-level check after merge), security lint in
  the default check template, Tier-2 manifest as stage 0.
- Phase 4: attention layer upgraded to a proposal queue; routing economics extended to cost
  per verified pass and headless-vs-interactive spend.

### Notes
- Adversarial-review thesis recorded: the stack is excellent at verifying work, still
  artisanal at deciding what work happens and what deserves the owner's eyes.
- Architecture flow chart published as a status-coded artifact (live / calibrating / planned /
  gap) for visual review.

## [2026-07-22b] — Phase 2 started: LLM-judge shadow mode live on the morning briefing

### Added
- `checks/judge.py` — SPEC-judge-check implementation (exit 0/1/2, FAILED LINES block,
  `--shadow` logging to gitignored `runs/judge-shadow.jsonl`, `--owner-verdict` agreement rows).
  Judge transport: OpenCode CLI (OpenRouter key never leaves its auth store).
- `rubrics/morning-briefing.md` v1 — 10 judge-checkable requirements distilled from the
  briefing editorial spec v2.5.
- Calibration: 4 archived editions scored in shadow mode (1.00/0.90/0.90/0.90); first real
  catch on day one (unlinked tickers in take bodies, verified) plus one rubric-revision
  candidate (R4 wording) and one logged judge inconsistency (R10).

## [2026-07-22] — Phase 1 COMPLETE: two real swarms verified, 21 repos fixed

### Added
- `BUILD-PLAN.md` Phase 1 exit status: `install-agent` run; `repo-backlog-sweep` (4 tasks) and
  `agents-drift-fix` (20 tasks) both fully verified by executed checks and reviewed in Ringside;
  eval log at 46 rows with first real per-model routing evidence (docs: GLM 0.76 first-try ~23k
  tok/task, Codex 0.83 first-try ~78k tok/task).

### Fixed (via verified swarm tasks, in their own repos)
- ai-task-manager AGENTS.md file map regenerated (was drifted since standardization).
- Token-Burn-Dashboard usage-breakdown staleness root-caused (`run-all.sh` omitted
  `ingest-usage.mjs` from its invocation list) and fixed the same day.
- 20 further repos' AGENTS.md File maps regenerated to the `Path | Committed? | Purpose`
  standard after a 25-repo drift audit found 21 drifted.

## [2026-07-15] — Phase 1 plumbing proven: demo verified, OpenRouter lane live

### Added
- `CONTRIBUTING.md`: canonical commit-format and README standards (was missing from the initial scaffold; required by the repo standard).
- `BUILD-PLAN.md` Phase 1 status block: Ringer cloned and demo verified in Ringside; OpenCode 1.18.2 + OpenRouter lane wired (Seatbelt wrapper, default `z-ai/glm-5.2`) and proven with a one-task manifest — executed check PASS on attempt 1, 9,480 tokens, ≈$0.012. Grok lane declined. Remaining for Phase 1 exit: first real 2–4-task manifest + `install-agent`.

### Changed
- `README.md`: Build Notes reflect live Phase 1 plumbing; Known Limitations adds the worker-CLI currency lesson (Codex 0.139.0 rejected by its own default model until self-updated to 0.144.4); Files table includes `CONTRIBUTING.md`.
- `AGENTS.md`: file map includes `CONTRIBUTING.md`.

### Fixed
- `samples/sample.swarm.json`: top-level field was `name`, but Ringer requires `run_name` — the committed sample failed `./ringer.py lint` (verification gate 2). Renamed; now lints clean (2 tasks) against Ringer at 2026-07-15.

## [2026-07-15] — Initial commit: locked architecture plan + Phase 4a pilot live

### Added
- `BUILD-PLAN.md`: four-layer target stack (Ringer → judge checks → harnesses → router), phased build with exit criteria and kill signals; decisions locked in the 2026-07-15 planning session (Ringer first on code work, LLM-judge with shadow-mode calibration, cheap OpenRouter lanes justified by plan caps, router deferred until scoreboard data exists).
- `BUILD-PLAN.md` Phase 4a + `SPEC-self-healing-loop.md`: sentinel/repair pattern for scheduled jobs — two-error-class rule (environmental auto-repaired, spec/logic always escalated), immutable gates, append-only repair log, 3-in-7-days recurrence tripwire, sentinel task as the restart mechanism. **Pilot live 2026-07-15** on a daily dashboard-refresh job; root cause of most manual restarts was permission-stalled runs, fixed by one-time permission prestaging.
- `SPEC-judge-check.md`: LLM-judge check interface — exit codes, mandatory failed-lines output, judge ≠ producer, shadow mode before gating, permanent human gate on external deliverables.
- `AGENTS.md`, `llms.txt`, `README.md`: agent guide with file map, manifest data contract, and verification gates; machine index; human quickstart.
- `samples/sample.swarm.json`: scrubbed reference manifest (exit-code task + judge-checked task).
- `.gitignore`: real manifests, eval JSONL/logs, run artifacts, and `CONFIG.local.md` excluded; scrubbed samples committed instead.
