# BUILD-PLAN.md — AI Orchestration Layer

**Date:** 2026-07-15 · **Status:** Phase 1 COMPLETE (2026-07-22) · Phase 2 CALIBRATING (rubric v2 + owner-verdict wiring 2026-07-31; agreement still unmeasured until verdicts accumulate) · Phase 2.5 INSTALLED (2026-07-24) · Phase 2.6 policy built (2026-07-24), exit criteria open · Phase 4 attention-layer pilot live (2026-07-27), Mission Control extracted to its own repo (2026-07-28) · Ringer revived and nudge hooks removed (2026-10-25) · Project lifecycle + traveling-PM decisions locked (2026-10-25) · Project manifest built (2026-10-25); memory-first gate installed, manifest exit check passed (2026-10-25)
**Sources:** Ringer guide (Nate B. Jones), harness anatomy (Claire Vo / Claude Agent SDK), loop-of-loops, 4 Patterns, steer-vs-dispatch Run Spec.

---

## The stack (target state)

The four architecture shapes are layers, not competitors. Build bottom-up, router last.

```
Layer 4  CHIEF OF AGENTS (router)          ← deferred until scoreboard has data
         Classifies incoming work, routes to a loop, harness, or swarm.
         Routing comes from Ringer's per-model pass-rate scoreboard, not intuition.

Layer 3  HARNESSES (one per recurring job)  ← Phase 3
         Claude Agent SDK. Fixed stages, opinionated adapters, tool policies,
         artifact store. First harness: presales gap-analysis pipeline.

Layer 2  LOOPS (recurring jobs w/ memory)   ← partially exists today
         Scheduled tasks upgraded to loop specs: trigger, sources, memory,
         safe actions, stop points, record. Thin attention layer on top.
         Research & briefings live here.

Layer 1  RINGER (batch dispatch + eval log) ← Phase 1, now
         Frontier model writes specs & reviews; cheap parallel workers
         implement; checks verify. The eval log is the compounding asset.

Layer 0  EXISTING FOUNDATION
         Knowledge base (memory) · Claude Code/Cowork (orchestrator seat) ·
         Skills · Scheduled tasks
```

**Workload mapping:** code/repo work → Ringer swarms · presales deliverables → harness (calls Ringer for parallelizable sub-work) · research & briefings → loops.

## Decisions made (2026-07-15)

1. First workloads: research & briefings, presales deliverables, code/repo work.
2. Build order: Ringer first, on code work only — the novel part (judge checks) ships on proven plumbing.
3. Verification for non-code work: LLM-as-judge rubric with mandatory shadow-mode calibration before gating.
4. Token reality: frontier plan caps are hit regularly → cheap lanes (OpenRouter via OpenCode) have real ROI. Frontier budget reserved for specs + review.
5. Router deferred: a router with nothing to route to is meta-work. Built when the scoreboard answers "which model owns which task type" from verified history.

## Decisions made (2026-10-25) — project lifecycle and the traveling PM

The question: how do memory, skills, instructions, Ringer, the task board and harnesses start working
together when a project starts, and stay together across sessions? The flow is drawn in
[`docs/architecture-flow.html`](docs/architecture-flow.html) and in the README.

| Decision | Choice | Why |
|---|---|---|
| What the project manager (PM) is | An **engagement record**, not a long-running session. Every fresh session reads it at the start and writes back at the end, in whichever repo owns its step. It persists until the engagement is marked done or stopped. | Real engagements run 2–3 weeks across two or more repos. A long session loses detail to compaction, is tied to one folder and one agent, and loses anything not written down. The owner was already doing this by hand (an index file plus handoff files per session). |
| Where the record lives | `~/Documents/Claude/Engagements/<prospect-slug>/ENGAGEMENT.md` (template in `_TEMPLATE/`). A neutral folder outside every repo. **Never in git.** Pointers to repo outputs only, never deliverables. | Prospect material starts at step 0 (meeting research). The owner's project-routing rule forbids writing one project's output into another's folder; a neutral record of pointers keeps that rule intact while giving every session the same "start here". |
| Project manifest | A separate `project.toml` next to `AGENTS.md`. Non-repo projects get one too and record `repo = "none"` with the reason. Spec: `SPEC-project-manifest.md` (built 2026-10-25: validator, SessionStart hook, project-start skill, adopted on two projects, Codex portability test passed). | A separate file is portable to any agent (Codex, a local model). A missing repo becomes a recorded decision instead of drift. |
| How memory loads (added after the first exit check) | A **memory-first gate** (SPEC-project-manifest §5.4): in an attended session whose manifest the owner approved, ordinary tool calls are held until the default and standing-scope cold boots have run. It enforces the attempt, never the result, and releases after two held prompts or when the memory server is missing. | The first exit check (2026-10-25) failed: one pilot session never announced its scope and the other made no memory call at all. Printed instructions are skipped when the task does not itself need memory. |
| When Ringer is used | A task goes to a swarm only if it passes four tests: independent, checkable by a script, doable from a written brief, and its data is allowed to leave the machine. The trigger is a **step declared in the project's own `SKILL.md`**, never a hook. | The nudge hooks fired 97 times between 2026-07-24 and 2026-10-25 and no run followed. Nudges arrive mid-task, when switching costs more than finishing. A declared step costs zero tokens until it is reached. |
| First real workloads, in order | (1) meeting-research per-source verification (built 2026-10-25), (2) demo-data files, (3) the RFx harness on the next real RFx. | Meeting research runs on every engagement and already had an independent, checkable, per-source shape. Demo work happens sometimes; RFx less often. |
| What may leave the machine | Public source URLs, participant names and titles, organisation names, and plain questions about public facts. Never notes, intake answers, RFP text, deal strategy, or why a claim matters. | Owner's explicit, scoped approval. Enforced by construction: the manifest builder copies only URLs and questions into worker specs. |
| Agent seats | PM seat: Claude Code today, portable because the state lives in files. Workers: Codex, GLM, Kimi through Ringer. Reviewers: a different model family from the author. Local-model lane: none yet; its first use would be content that must not leave the machine. | Hooks, skills and session capture run in Claude Code today; the Codex session adapter is still a pilot. Worker numbers come from the eval log, not preference. |
| Held until the above is built | Versioning the global instruction files; task-board vs Mission Control consolidation; a Codex-as-PM portability test — **read half passed 2026-10-25** (SPEC-project-manifest §8 step 5: a Codex session given only `AGENTS.md` and `project.toml` reproduced every manifest field and found it through the file map); the **act-as-PM half stays open** — Codex names the memory buckets but has no instruction for the memory tool or its call order, so a Codex session cannot run an engagement step end to end until its session adapter supplies that (§9). | Owner's sequencing call. The model-provider (OpenRouter) usage view was on this list until 2027-01-01, when the owner ended its hold and it shipped in Mission Control. |

## Phase 1 — Ringer on code work (weeks 1–2)

Goal: proven plumbing + eval log accumulating.

- Clone `github.com/NateBJones-Projects/ringer`, run `./ringer.py demo`.
- Wire the OpenRouter lane (OpenCode CLI, small prepaid credit; key stays in OpenCode's auth store). Prove with a one-task manifest.
- First real manifest: 2–4 independent repo/tooling tasks from the actual backlog. Lint before running.
- `./ringer.py install-agent` so the orchestrating agent reaches for Ringer on swarm-shaped work.
- **Exit criteria:** one real swarm, all tasks verified by executed checks, results reviewed in Ringside, eval rows in the JSONL.
- **Kill signal:** two weeks without a genuine swarm-shaped batch → the code workload is thinner than assumed; rebalance toward Phases 2–3. Do not invent demo tasks.
- **Status (2026-07-15): plumbing proven, both lanes live.** Ringer cloned (`~/Documents/Claude/ringer`), config installed, demo verified in Ringside. Setup finding: the demo initially failed 0/3 because Codex CLI 0.139.0 predates its own default model (`gpt-5.6-sol` rejects older CLIs) — fixed by the CLI's self-updater (→0.144.4); keep worker CLIs current. OpenRouter lane wired (OpenCode 1.18.2 via Homebrew, Seatbelt wrapper from the Ringer clone, default `z-ai/glm-5.2`) and proven with a one-task manifest: executed check PASS on attempt 1, 9,480 tokens, ≈$0.012. Grok lane declined (no plan). Spec-craft lesson from the demo itself: a spec ending "…containing exactly: alpha ready." sometimes gets the trailing period written into the artifact — the executed check caught it every time; keep literal content on its own line or in delimiters. **Remaining for exit:** first real 2–4-task manifest from the backlog, reviewed in Ringside; `./ringer.py install-agent`.
- **Status (2026-07-22): PHASE 1 COMPLETE — exit criteria met.** `install-agent` run (skill + hooks live). Two real swarms from the genuine backlog, all verified by executed checks, reviewed in Ringside:
  - `repo-backlog-sweep` (4 tasks, Codex + GLM): regenerated ai-task-manager's drifted AGENTS.md file map (pushed); root-caused the token-dashboard usage-breakdown bug — `run-all.sh` never invoked `ingest-usage.mjs`; a sandbox reproduction proved the ingester itself works (fix shipped + verified end-to-end same day); audited all 25 active repos' AGENTS.md file maps against their real trees — 21 of 25 drifted.
  - `agents-drift-fix` (20 tasks, 15 GLM / 5 Codex): regenerated every drifted File map to the `Path | Committed? | Purpose` standard. 16 first-try, 4 retry-rescued, 0 final failures; all 20 pushed.
  - Eval log at 46 rows across 4 task types. First real routing evidence — docs work: GLM 5.2 0.76 first-try at ~23k tokens/task (~1–2¢), Codex 0.83 first-try at ~78k tokens. Recurring worker failure mode both models share: attempt 1 occasionally produces *no output file*; executed checks caught it every time.
  - Check-craft lessons: scope path extraction to the table's Path column (backticked prose in other columns caused a false FAIL); have workers write deliverables in their own task dir and let the check copy into the target repo — sidesteps sandbox write restrictions on every engine.
- **Status (2026-10-25): REVIVED after three dormant months; nudge hooks REMOVED.** The kill signal above fired in practice: no swarm ran from 2026-07-24 to 2026-10-25, while the two hooks `install-agent` added (PostToolUse Edit|Write after 8+ edits, PreToolUse Bash on direct model calls) fired 97 times with no run following. Both hooks were removed from the global settings; the Ringer skill stays. **Do not re-run `./ringer.py install-agent`** — it writes the hooks back. Triggers are now declared steps in project skills (see Decisions made 2026-10-25).
  - Web-fetch probe (`worker-web-fetch-probe`): Codex, GLM 5.2 and Kimi K2.7 each fetched a public HTML page and a PDF; an executed check re-downloaded both and confirmed every quote verbatim. Codex first failed before doing any work: its CLI config had drifted to a default model the plan rejects; fixed by setting the default back to `gpt-5.6-sol` (and pinning per task in manifests). Kimi's one retry was a check bug: `pdftotext -layout` split a real quote on a two-column page; checks now accept a quote found in either reading-order or layout extraction.
  - The local Ringer clone was synced with upstream (31 commits, including the Ringside redesign); local commits are model notes and a shorter skill description, never pushed.
  - First production use: per-source verification in the meeting-research skill now runs as a Ringer swarm (manifest builder + quote-in-source check in that skill's repo). First live run waits for the next engagement.

Guardrails inherited from Ringer: stdin closed, sandbox explicit, verification executes the artifact, raw logs only. Worktree footgun: checks copy deliverables out before exit 0.

## Phase 2 — LLM-judge check pattern (weeks 3–5)

Goal: extend the check contract to judgment work without trusting an unverified judge. Interface in `SPEC-judge-check.md`.

- Judge check = script sending artifact + rubric to a judge model; exit 0/1; prints the failing rubric line.
- Judge ≠ producer, ever. One rubric per deliverable type. Failure output feeds the retry.
- **Shadow mode (2–3 weeks):** judge scores everything, owner still reviews everything, agreement logged per artifact. Judge gates internal work only after graduation; overrides keep being logged after graduation.
- **Graduation conditions (AMENDED 2026-07-31 — the rate alone is not a gate).** All four must hold,
  measured by `checks/agreement.py`:
  1. Judge/owner agreement **≥80%**.
  2. Sample of **≥10 paired artifacts** (both a judge row and an owner verdict).
  3. **≥2 pairs carrying a FAIL on either side** — the divergence-opportunity condition.
  4. `checks/rubric-regression.sh` passes on the current rubric version.
  Why 3 exists: the 2026-07-31 backfill scored **100% over 12 pairs in which every value on both sides
  was PASS**. A judge hardcoded to print PASS scores identically on that set, so the rate carried no
  information about the failure mode that actually matters. All-PASS agreement shows only that the judge
  produces no false FAILs on accepted work; the false-PASS rate stays unmeasured until the owner rejects
  something the judge passed, or the judge fails something the owner accepts. A gate that a constant
  function can pass is not a gate — `agreement.py` reports that state as DEGENERATE, never as MEETS.
- Budget note: judging is frontier-quality work and eats plan budget — correct per the thesis, but realized savings < the pitch. Track in the token dashboard.
- **Status (2026-07-22): STARTED — judge live in shadow mode.** `checks/judge.py` implements SPEC-judge-check exactly (exit 0/1/2, mandatory FAILED LINES, `--shadow` always-0 + append-only `runs/judge-shadow.jsonl`, `--owner-verdict` for agreement rows). First rubric: `rubrics/morning-briefing.md` v1 (10 lines from briefing editorial spec v2.5). Judge = GLM 5.2 via OpenCode (judge ≠ producer: briefing is Claude-produced; key stays in OpenCode's auth store). Calibration on the 4 archived editions (07-19..07-22): scores 1.00 / 0.90 / 0.90 / 0.90, all shadow-PASS. Signal quality on day one: one real catch (07-22 has bare unlinked tickers in take bodies — verified true, violates the briefing spec), one rubric-wording gap (R4 conflates content phrases like "GA unconfirmed" with publication-date hedges — revision candidate per invariant 6), one judge inconsistency (R10 marked fail with evidence that says pass — logged, this is what shadow mode measures). Probe lesson recorded: judge.py must run check-side (orchestrator), never inside a sandboxed worker — worker sandboxes cannot append the shadow log, and the script now exits 2 loudly in that case.
- **Status (2026-07-31): RUBRIC v2 + OWNER-VERDICT WIRING.** Nine days of shadow data reviewed (12 rows,
  07-19..07-30, 8 consecutive live days). **The finding that mattered was not in the scores: zero owner
  verdicts had ever been logged.** `--owner-verdict` existed from day one but was never surfaced where the owner
  reads the artifact, so the agreement rate — the only output shadow mode exists to produce — was
  *unmeasurable*, not merely below gate. Judge scores alone are not calibration evidence, and 8 clean days
  read as progress while measuring nothing. Fixed: `checks/verdict.sh` (two-word verdict),
  `checks/agreement.py` (agreement rate, disagreements labelled false-pass/false-fail, per-line override
  counts, unpaired backlog), and a mandatory verdict prompt in the briefing pipeline's step 10.
  Rubric v2 shipped alongside: R4 rewritten (4 false positives — it contradicted the briefing spec's own
  honest-hedging requirement), R10 given an evidence contract, R1 **tightened** — its 07-28 failure was a
  genuine catch (7- and 6-sentence summaries vs a 2-sentence spec), so softening it would have Goodharted
  the rubric. Re-score confirms: all R4 false positives cleared, R1 now also catches the 07-30 drift v1
  missed. A synthetic-violation regression (`checks/rubric-regression.sh`) produced the judge's **first FAIL
  verdict in 17 runs** (0.70), proving the revision removed noise without removing teeth.
  **Producer-side finding (filed Lane 2, not fixed here):** exec summaries have drifted past the spec's
  2-sentence rule on most editions — a briefing-pipeline issue, and exactly the kind of thing an
  uncalibrated judge lets through silently.
  **Backfill logged by the owner the same day:** 12 owner verdicts, all PASS, in a single batch — pairing 12/12 at
  **100% agreement**, which surfaced the flaw in the original gate and produced the amended graduation
  conditions above. Recorded as a baseline, not as evidence of calibration.
  **Remaining for exit:** live daily verdicts that could diverge (≥2 pairs with a FAIL on either side), the
  ≥80% rate holding over 2–3 weeks of those, and a passing `rubric-regression.sh` — only then does the judge
  gate internal work, and only internal work.

## Phase 2.5 — Globalize read-side bootstrap (before Phase 3; ~1 session)

Slotted 2026-07-24. Gap: agents only consult Open Brain when the owner directs them — the read-side
adapter SPEC-activation §4 (C11) designed is installed solely in the AI-Memory-System project
CLAUDE.md; global sessions start memory-blind. Design lives in the AI-Memory-System repo; this
item is the install/sequencing home.

- Three-layer recall stack (agreed 2026-07-24): (A) deterministic session-start cold-boot
  globally, (B) Tier-1 live-retrieval skill unchanged for mid-session recall — explicitly NOT
  per-prompt retrieval (noise/latency; honest-expectations clause), (C) Tier-2 manifest as
  fixed stage 0 of every recurring task and Phase-3 harness.
- Cross-agent rule: Ringer workers never read Open Brain; the orchestrator assembles context
  into worker specs. Direct non-Claude readers remain a memory-system Phase 4 feature.
- Mechanism for (A) — DECIDED 2026-07-24: **B1** — SessionStart hook injects the cold-boot
  *instruction*; the model makes the gated MCP call itself. No credentials in the hook, one
  server-side enforcement point (scope gate + activation_audit) preserved, firing measurable.
  One-line global CLAUDE.md backstop for surfaces where hooks don't run. B2 (hook curls the
  Edge Function directly, key in macOS Keychain) is the escalation path only if measured
  firing rate < 95% — taken with a mini-eval, not pre-emptively.
- **Status (2026-07-24): INSTALLED.** Canonical script `AI-Memory-System/hooks/coldboot-bootstrap.sh`
  (v1.0) → installed at `~/.claude/hooks/`, wired as a second SessionStart hook in
  `~/.claude/settings.json` (10s timeout; echo-only, fail-open by construction). Backstop line
  added to global CLAUDE.md. `cold_boot_index` verified live from this session (default scope,
  sub-second, 722 activatable rows indexed).
- Exit criteria: new ad-hoc session calls `cold_boot_index` unprompted; firing rate ≥95%
  measured from `activation_audit` after ~2 weeks; 5s timeout fail-open honored.
- **Evidence (2026-10-25):** of two fresh sessions in manifest projects, one made the default
  cold-boot call and one made none, so the printed instruction alone does not meet the bar. For
  projects with an approved manifest the memory-first gate (SPEC-project-manifest §5.4) now enforces
  the call; its local `audit.jsonl` adds firing data. Sessions without a manifest still rely on the
  printed instruction.

## Phase 2.6 — Escalation policy + sampling plan (before Phase 3; ~1 session)

Slotted 2026-07-24 (adversarial review). Gap: owner attention is the scarcest resource in the
system and the only one not instrumented — every agent re-derives when to interrupt the owner, and
review is all-or-nothing (review-everything now, review-nothing after judge graduation).

- **One decision-rights contract**, versioned here as `ESCALATION-POLICY.md`, classifying every
  decision an agent can hit into four lanes:
  1. **Auto-proceed + log** — reversible, in-spec, covered by an executed check.
  2. **Batch to digest** — noteworthy, not blocking; lands as a digest line, never an interrupt.
  3. **Block-and-ask** — scope changes, irreversible or outward-facing actions, spend above threshold.
  4. **Never automate** — permanent human gates (prospect-facing sends, financial actions, phase starts).
- **Sampling plan** replaces review-everything after judge graduation: audit N% of *passing*
  artifacts, escalate the rate when a sample fails, decay it when clean. Counters Goodhart on
  executed checks — quality dimensions not encoded in the check otherwise degrade silently.
- **Eval-log amendment (effective immediately):** every reviewed failure gets tagged
  `fault: spec | worker | check`, so the flywheel can separate ambiguous specs from weak models
  from broken checks. Without attribution the scoreboard can't compound.
- **Metric:** owner-interrupts per build, tracked alongside tokens — trending down without
  under-asking incidents.
- The policy is an input to every Phase-3 harness spec and every scheduled-task prompt:
  enforced by manifest/harness design (agents read it at dispatch), not by model memory.
- **Exit criteria:** policy file committed; the four lanes referenced from ≥1 live manifest and
  ≥1 scheduled task; sampling active on the first post-graduation judge workload; `fault` field
  appearing in new eval rows.
- **Status (2026-07-24): POLICY BUILT — `ESCALATION-POLICY.md` v1.1 committed.** Parameters set
  by the owner ($5/objective gate, evening Slack digest, 20%→5% sampling, all-outbound Lane 3).
  Hardened same-day by a 3-lens adversarial Ringer swarm (Codex abuse / GLM coherence / Kimi
  K2.7 enforceability — Kimi's first audition, first-try pass): 31 findings, confirmed ones
  folded into v1.1, incl. two P1 spec-contradictions (Lane-3 scope-widening line vs
  SPEC-activation's silent standing scopes; Class-2 repairs → Lane 2, not 3). **Wiring
  (2026-07-24, the owner's Lane-3 yes):** new `evening-digest` scheduled task (daily 7:05 PM) owns the
  Lane-2 mechanics — reads `runs/digest.jsonl`, severity-gates, delivers the single Slack
  message to the owner, marks expiring/stale, Sunday interrupt+sampling rollup; references the policy
  by path (scheduled-task exit criterion MET). Digest seeded with 3 standing items.
  **Remaining for exit:** policy reference in the next live manifest; sampling activates at
  first judge graduation; the owner to click "Run now" once on `evening-digest` to prestage tool
  permissions (the Phase-4a lesson).

## Phase 3 — Presales harness (weeks 6+)

- Claude Agent SDK. Candidate: gap-analysis pipeline (intake requirements → requirement matrix → ratings → internal + external docs).
- Opinionated adapters (exact fields per stage), draft-only tool policies, artifact store for cross-run memory.
- Parallelizable stages dispatch through Ringer manifests with judge checks.
- Permanent human gate on anything prospect-facing, regardless of judge score.
- Build the harness *with* the agent so the agent can maintain it (Pattern 3).
- **Requirement (added 2026-07-24) — integration gate:** a final stage merges all passing tasks
  and executes the *system-level* check (full suite / end-to-end run) before the build counts as
  done. Task-level exit 0 is not build-level proof; worktree merge conflicts surface here, not at
  delivery.
- **Requirement (added 2026-07-24) — security lint:** the default check template for any worker
  code that gets committed includes a mechanical secrets/dependency scan.
- **Context stage (added 2026-07-24, per Phase 2.5):** stage 0 of every harness is a Tier-2
  Open Brain manifest; workers never read the Brain — the orchestrator injects context.
- **Status (2026-07-31): DESIGNED — `SPEC-presales-harness.md`.** Two scope decisions taken with
  the owner: (a) build a **vertical slice — stage 3 (RAG rating) only**, the one genuinely
  parallelizable stage, rather than all five at once; (b) the harness **calls** the existing
  `<vendor>-rfp-gap-analysis` skill, which stays canonical for rating rules and prospect-facing
  rules — one place to edit when a rule changes. Runtime decision **re-validated, not inherited**:
  Managed Agents was evaluated as the alternative (it would supply harness *and* deployment, plus
  rubric-graded Outcomes and server-enforced tool gates) and rejected because prospect RFPs are
  confidential client material and the whole pipeline is local; the Agent SDK runs in-process on
  the owner's Mac. Key design result: the skill's central doctrine — *overstatement is failure* — becomes
  an **executed check** (`rate_check.py` resolves every Green/Amber citation verbatim against the
  library and rejects prospect documents as capability evidence), which is the actual argument for
  putting this stage under Ringer. Judge stays advisory (ungraduated); both human gates are file
  tokens that are never model-inferred. Stage 3 is also the first workload to write the Phase-2.6
  `fault:` field.
- **Status (2026-07-31): SLICE BUILT.** `harness/run.py` (prepare → merge → fault),
  `checks/rate_check.py` (six rules, verbatim citation resolution over .md/.txt/.docx), and
  `checks/matrix_check.py` (integration gate). Verified against the **real** capability library:
  clean fixture exits 0; the violation fixture fires all six rules distinctly, including a
  fabricated billing claim — the exact overstatement the rulings file warns against. The human gate
  blocks with exit 2 until a person writes the token. A missing batch fails the post-merge coverage
  gate, and the driver refuses to call the build done. Generated manifest lints clean.
  Two real bugs were found and fixed by testing rather than by reading: the .docx extractor matched
  `<w:tbl>`/`<w:tcPr>` as text (raw XML leaked into citation matching), and docx run boundaries can
  drop spaces (a correctly-copied quote could fail for a reason that isn't hallucination — now a
  whitespace-insensitive retry).
  **Note for future agents:** the slice deliberately does **not** use the Claude Agent SDK. Stage
  3's model calls happen inside Ringer workers, which already provide sandbox and executed checks.
  The SDK earns its place at stages 1/2/4/5, which need model turns with `can_use_tool` policies.
  **Remaining for exit:** run one real prospect analysis through it end-to-end (needs a live deal
  and an engine pick at first dispatch), exercise a gate rejection, and answer the honest question
  in the spec's exit criteria — is the matrix *better*, or only more instrumented? If only
  instrumented, stop rather than expand.

## Phase 4 — Loops upgrade + router (later)

- Rewrite scheduled tasks as loop specs (trigger, sources, memory, safe actions, stop points, record, handoffs) with an attention-layer summary: ran clean / changed / repaired / needs judgment / stopped on failed check.
- Chief-of-Agents router built only once `./ringer.py models` has real per-task-type history.
- **(added 2026-07-24) Attention layer upgraded to a proposal queue:** the system maintains the
  backlog (capstone open-items, repo TODOs, standing flags) and proposes next swarm manifests
  with cost estimates; the owner approves a queue instead of initiating every build. Inverts intake —
  arguably the router's real MVP.
- **(added 2026-07-24) Routing economics:** extend the scoreboard to **cost per verified pass**
  (pass rate per dollar, queryable from existing eval rows), and track interactive-session vs
  headless-run spend — moving workloads to headless + digest + exception escalation is the
  single biggest token lever available.
- **Status (2026-07-27): ATTENTION-LAYER PILOT LIVE (pulled forward, the owner's Lane-3 yes).**
  Trigger: The owner had no unified view of routine health — per-run Slack notifications only, and a
  silently-missed run was invisible. Shipped: `ops-watcher` scheduled task (daily 8:04 AM) +
  deterministic health engine `ops/watch.py` + generated `mission-control.html` dashboard.
  The engine computes per-routine health (OK / in-window / MISSED / disabled) from cron
  schedule vs `lastRunAt` — no notification parsing as primary signal — plus digest-queue
  aging; the watcher routes per ESCALATION-POLICY.md severity gate (urgent → one Slack DM;
  noteworthy → Lane-2 digest rows delivered by evening-digest; healthy days → dashboard
  update only, no ping). Loop-spec rewrite, proposal queue, and router remain open.

### Phase 4a — Self-healing scheduled jobs (sentinel/repair loop) — can pilot after Phase 1

Goal: a scheduled job that errors gets diagnosed and fixed by an agent, unattended; the owner sees only what the agent could not safely fix.

- **Wrapper per job:** run → on failure capture raw error/logs → repair agent diagnoses → classify:
  - **Class 1 (environmental/transient):** timeout, expired auth, source format drift, path/dependency breakage → agent applies fix from a bounded fix policy, re-runs, verifies against the job's own check, logs the repair. No human.
  - **Class 2 (spec/logic):** anything that changes what the job *does* → never auto-fixed; stop and file one attention-layer line.
- **Invariants:**
  1. The job's check/success definition is **read-only to the repair agent** — it may fix the job, never the test (agents will otherwise redefine success to clear the error).
  2. Every repair appends to a repair log (what broke, what was changed, proof the check passed) — no silent self-correction.
  3. Same job repaired ≥N times in a window → escalate anyway: recurring repair means the spec is broken, not the environment.
- **Dependencies:** mechanical jobs (data pulls, dashboards, token tracking) need only Phase 1 check discipline — pilot one job ~week 3. Judgment jobs (briefings) need Phase 2 judge checks before the repair agent can verify its own fixes.
- **Exit criteria:** one scheduled job runs 4 consecutive weeks where every failure was either auto-repaired-and-verified or correctly escalated — zero failures the owner had to diagnose himself.
- **Status: PILOT LIVE (2026-07-15).** The daily token-dashboard refresh job was hardened with the Repair Protocol (upstream-ingest kickstart, bounded fetch retries, append-only repair log, 3-in-7-days tripwire) and a 7:20 PM sentinel task now verifies the run landed and re-executes it if not. Interface documented in `SPEC-self-healing-loop.md`. Root-cause finding from transcript archaeology: the most common "needs manual restart" failure was runs stalling on unapproved tool permissions — fixed by one-time permission prestaging, not by repair logic.

## Risks & open questions

- Judge false-pass rate unknown until shadow mode ends — judge never gates external work.
- Review-cost economics: a swarm producing 7 artifacts creates 7 review burdens. Every manifest answers "how much review am I willing to spend?" before running.
- Infrastructure without workload: Phase 1 exit criteria require real backlog tasks.
- Nudges are not triggers (learned 2026-10-25): advice injected mid-task is read and ignored. A tool gets used when a workflow step declares it, at planning time, not when a hook suggests it.
- Ops view of model-provider spend: **built 2027-01-01** in Mission Control (`openrouter_usage.py` in `Mission-Control-Dashboard`, commit `3ed1e05`). It shows OpenRouter credit left and spend per API key, with an amber low-credit warning. Still open: it does not show spend per model or per run, and systems that share a key share one row.
- Compounding check: in 6 months the system should know which models own which task types, which spec styles pass first-try, and which rubric lines get overridden. If those aren't accumulating, it's a tool, not infrastructure.
- Lock-in: architecture is portable, tools are not. Ringer, the SDK, and OpenRouter are current implementations, not the architecture.

## Success metrics

- Phase 1: ≥1 real swarm/week; first-try pass rate visible; frontier tokens on mechanical work trending down.
- Phase 2: judge/owner agreement measured over a sample that could have disagreed — ≥80% across ≥10 pairs with ≥2 divergence opportunities, plus a passing rubric regression, before gating internal work.
- Phase 2.5: bootstrap firing rate ≥95% from `activation_audit` (~2 weeks of data).
- Phase 2.6: owner-interrupts per build measured and trending down; sampled-audit failure rate low and stable.
- Phase 3: gap-analysis cycle time vs. baseline; zero re-explaining of job setup per run.
- Standing: plan-cap hits on mechanical work down; review time per accepted artifact down.
- Standing (added 2026-07-24): cost per verified pass per model × task type visible; share of work run headless vs. interactive trending up.
